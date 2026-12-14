"""
LockTrace (BCT) - Cryptographically Hardened Web Push Notification Engine
===========================================================================
Implements RFC 8291 & RFC 8292 (VAPID / Web Push Protocol) for off-site
real-time native mobile PWA & desktop notifications with zero security loopholes.

Security Invariants:
1. Non-Custodial Cryptographic Registration:
   Only the valid private key holder of a BCT address can register or revoke
   a push notification subscription. Verified via SECP256k1 ECDSA signatures.
2. Zero Key or Secret Leaks:
   VAPID private key is protected with 0600 file permissions and never leaves
   the server. Only benign, public ledger facts (e.g. "+X BCT Received") are pushed.
3. End-to-End Encryption in Transit:
   Payloads are encrypted with Curve P-256 ECDH + AES-128-GCM before reaching Google/Apple.
4. Auto-Pruning & DoS Resistance:
   Max 5 active devices per wallet. Expired tokens (HTTP 404/410) are purged immediately.
"""

import os
import re
import math
import time
import json
import sqlite3
import hashlib
import secrets
import logging
import threading
import ipaddress
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Optional, Tuple, List
from urllib.parse import urlparse

from core.wallet import verify_signature, public_key_to_address, normalize_bct_address

logger = logging.getLogger("LockTrace.Push")

ALLOWED_PUSH_DOMAINS = (
    "fcm.googleapis.com",
    "android.googleapis.com",
    ".push.apple.com",
    ".push.services.mozilla.com",
    "updates.push.services.mozilla.com",
    ".notify.windows.com",
    ".wns.windows.com",
    ".push.brave.com",
)


def is_safe_push_endpoint(endpoint: str) -> bool:
    """
    Validates Web Push endpoint against SSRF (Server-Side Request Forgery).
    Strictly enforces:
    1. Scheme must be HTTPS.
    2. Hostname must NOT be an IP address (disallowing loopback, RFC1918, link-local, cloud metadata).
    3. Hostname must match authorized browser push notification gateways.
    """
    if not endpoint or not isinstance(endpoint, str):
        return False
    raw = endpoint.strip()
    # Reject backslashes, whitespace, and control characters (prevents urlparse vs HTTP client host-confusion SSRF)
    if "\\" in raw or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in raw):
        return False
    try:
        parsed = urlparse(raw)
        if parsed.scheme.lower() != "https" or not parsed.netloc:
            return False
        if parsed.username or parsed.password or "@" in parsed.netloc:
            return False
        if parsed.port not in (None, 443):
            return False
        hostname = (parsed.hostname or "").lower().rstrip(".")
        if not hostname or not re.fullmatch(r"[a-z0-9.-]+", hostname) or ".." in hostname:
            return False
        # Disallow raw IP addresses (prevents 127.0.0.1, 169.254.169.254, ::1, etc.)
        try:
            ipaddress.ip_address(hostname)
            return False
        except ValueError:
            pass
        # Disallow localhost, local domains
        if hostname in ("localhost",) or hostname.endswith((".local", ".internal", ".localhost", ".onion")):
            return False
        # Check against allowed browser push gateways
        for allowed in ALLOWED_PUSH_DOMAINS:
            if allowed.startswith("."):
                if hostname.endswith(allowed) or hostname == allowed[1:]:
                    return True
            elif hostname == allowed:
                return True
        return False
    except Exception:
        return False

# Try to import pywebpush & py_vapid; graceful fallback if offline/mock
try:
    from pywebpush import webpush, WebPushException
    from py_vapid import Vapid
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    HAS_WEBPUSH = True
except ImportError:
    HAS_WEBPUSH = False
    logger.warning("pywebpush or cryptography not available in this Python environment.")


DEFAULT_VAPID_CLAIM = "mailto:contact@bloctag.space"

DEFAULT_PUSH_PREFS: Dict[str, bool] = {
    "likes": True,
    "comments": True,
    "follows": True,
    "staking": False,
    "transfers": False,
    "system": False,
}

PUSH_CATEGORY_COOLDOWNS: Dict[str, float] = {
    "likes": 60.0,      # Coalesce bursts of likes to max 1 OS push per 60s
    "comments": 15.0,
    "follows": 15.0,
    "staking": 300.0,   # Coalesce staking/mining reward pushes to max 1 per 5 min
    "transfers": 15.0,
    "system": 60.0,
}


def normalize_push_category(raw_category: str) -> str:
    c = str(raw_category or "system").strip().lower()
    if c in ("like", "likes", "space_like", "room_upvote"):
        return "likes"
    if c in ("comment", "comments", "space", "space_comment", "room_reply", "room_topic", "mention", "mentions"):
        return "comments"
    if c in ("follow", "follows", "space_follow", "transfer_proposal", "asset_transfer", "request", "requests"):
        return "follows"
    if c in ("staking", "stake", "reward", "rewards", "validator_reward", "observer_reward", "mining_reward", "attestation_reward"):
        return "staking"
    if c in ("transfer", "transfers", "tips", "bns", "bns_buy", "bns_offer", "bridge"):
        return "transfers"
    if c == "test":
        return "test"
    return "system"


class PushNotificationService:
    def __init__(self, db_path: str = "blockchain.db", vapid_key_dir: Optional[str] = None):
        self.db_path = db_path
        self.lock = threading.RLock()
        self._last_push_sent: Dict[Tuple[str, str], float] = {}
        self._used_push_sigs: Dict[str, float] = {}

        # Locate VAPID key
        self.vapid_dir = vapid_key_dir or os.environ.get("BCT_VAPID_KEY_DIR", "").strip() or os.path.expanduser("~/.locktrace")
        os.makedirs(self.vapid_dir, exist_ok=True)
        self.vapid_key_path = os.path.join(self.vapid_dir, "vapid_private.pem")

        self.vapid_obj = None
        self.vapid_public_b64 = ""
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="LockTracePush")
        self._init_vapid_keys()
        self._init_db()

    def _consume_push_sig(self, clean_sig: str, signed_ts: Optional[float] = None) -> bool:
        """Single-use signature replay guard (TTL strictly exceeds ±300s timestamp window) across subscribe/unsubscribe/preferences."""
        norm_sig = clean_sig[2:].lower() if clean_sig.startswith(("0x", "0X")) else clean_sig.lower()
        now_t = time.time()
        exp_t = now_t + 620.0
        if signed_ts is not None:
            try:
                exp_t = max(exp_t, float(signed_ts) + 320.0)
            except Exception:
                pass
        with self.lock:
            if len(self._used_push_sigs) > 5000:
                self._used_push_sigs = {k: v for k, v in self._used_push_sigs.items() if v > now_t}
            if norm_sig in self._used_push_sigs and self._used_push_sigs[norm_sig] > now_t:
                return False
            self._used_push_sigs[norm_sig] = exp_t
            return True

    def _init_db(self):
        """Create push_subscriptions and push_preferences tables with indices in SQLite WAL."""
        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                cur = conn.cursor()
                cur.execute("PRAGMA journal_mode=WAL;")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS push_subscriptions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        wallet_address TEXT NOT NULL,
                        endpoint TEXT NOT NULL UNIQUE,
                        p256dh TEXT NOT NULL,
                        auth TEXT NOT NULL,
                        user_agent TEXT DEFAULT '',
                        created_at REAL NOT NULL,
                        last_used REAL NOT NULL
                    );
                """)
                cur.execute("CREATE INDEX IF NOT EXISTS idx_push_wallet ON push_subscriptions(wallet_address);")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS push_preferences (
                        wallet_address TEXT PRIMARY KEY,
                        prefs_json TEXT NOT NULL,
                        updated_at REAL NOT NULL
                    );
                """)
                conn.commit()
            except Exception as e:
                logger.error(f"Error initializing push database: {e}")
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def _init_vapid_keys(self):
        """Load or create persistent VAPID SECP256R1 keypair."""
        if not HAS_WEBPUSH:
            return

        try:
            if os.path.exists(self.vapid_key_path):
                self.vapid_obj = Vapid.from_file(self.vapid_key_path)
            else:
                self.vapid_obj = Vapid()
                self.vapid_obj.generate_keys()
                # Atomic 0600 key file creation to prevent world-readable window on POSIX hosts
                tmp_path = f"{self.vapid_key_path}.tmp.{os.getpid()}"
                try:
                    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    os.close(fd)
                    self.vapid_obj.save_key(tmp_path)
                    try:
                        os.chmod(tmp_path, 0o600)
                    except Exception:
                        pass
                    os.replace(tmp_path, self.vapid_key_path)
                finally:
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except Exception:
                            pass
                try:
                    os.chmod(self.vapid_key_path, 0o600)
                except Exception:
                    pass

            # Export uncompressed public key to URL-safe base64 string
            raw_pub = self.vapid_obj.public_key.public_bytes(
                encoding=Encoding.X962,
                format=PublicFormat.UncompressedPoint
            )
            import base64
            self.vapid_public_b64 = base64.urlsafe_b64encode(raw_pub).rstrip(b'=').decode('utf-8')
            logger.info("VAPID Push Service initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to load/generate VAPID keys: {e}")

    def get_public_key(self) -> str:
        """Returns the public VAPID key for browser pushManager.subscribe()."""
        return self.vapid_public_b64

    def subscribe(
        self,
        wallet_address: str,
        public_key: str,
        subscription: Dict[str, Any],
        timestamp: float,
        signature: str,
        user_agent: str = ""
    ) -> Tuple[bool, str]:
        """
        Cryptographically registers an off-site Web Push subscription for a BCT wallet.
        Enforces SECP256k1 signature validation to prevent subscription spoofing.
        """
        clean_addr = normalize_bct_address(wallet_address)
        clean_pub = (public_key or "").strip()
        clean_sig = (signature or "").strip()

        if not clean_addr.startswith("BCT") or len(clean_addr) != 43:
            return False, "Invalid BCT wallet address."

        # 1. Verify that public key derives to the exact wallet address
        derived = public_key_to_address(clean_pub)
        if not derived or derived != clean_addr:
            return False, "Public key does not match the provided BCT wallet address."

        # 2. Verify timestamp window (300 seconds freshness)
        now = time.time()
        try:
            ts = float(timestamp)
            if not math.isfinite(ts) or abs(now - ts) > 300:
                return False, "Signature timestamp expired or skewed (> 300s difference)."
        except Exception:
            return False, "Invalid timestamp format."

        # 3. Validate subscription structure
        if not isinstance(subscription, dict):
            return False, "Subscription must be an object."

        endpoint = str(subscription.get("endpoint", "")).strip()
        keys = subscription.get("keys", {}) or {}
        p256dh = str(keys.get("p256dh", "")).strip()
        auth = str(keys.get("auth", "")).strip()

        if not endpoint or not p256dh or not auth:
            return False, "Missing endpoint, p256dh, or auth in push subscription."

        # AUD12-04: Length bounding against database bloat and memory DoS attacks
        if len(endpoint) > 512:
            return False, "Push endpoint exceeds maximum allowed length (512 characters)."
        if len(p256dh) < 16 or len(p256dh) > 128:
            return False, "Invalid p256dh key length (must be between 16 and 128 characters)."
        if len(auth) < 8 or len(auth) > 64:
            return False, "Invalid auth secret length (must be between 8 and 64 characters)."

        # Verify secure HTTPS and authorized push gateway (SSRF Protection)
        if not is_safe_push_endpoint(endpoint):
            return False, "Push endpoint must be an authorized HTTPS browser push notification gateway (SSRF protection enforced)."

        # 4. Cryptographic Proof of Ownership (SECP256k1 Signature)
        endpoint_hash = hashlib.sha256(endpoint.encode("utf-8")).hexdigest()
        auth_msg = f"LOCKTRACE_PUSH_SUB:{clean_addr}:{endpoint_hash}:{int(ts)}"

        if not verify_signature(clean_pub, auth_msg, clean_sig):
            return False, "Cryptographic SECP256k1 signature verification failed!"
        if not self._consume_push_sig(clean_sig):
            return False, "Replay push subscription signature rejected."

        # 5. Commit to database with FIFO device capping (max 5 devices per wallet)
        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                cur = conn.cursor()

                # Clean up existing count for this wallet only if registering a brand new device
                cur.execute(
                    "SELECT id, endpoint FROM push_subscriptions WHERE wallet_address = ? ORDER BY created_at ASC",
                    (clean_addr,)
                )
                existing = cur.fetchall()
                existing_endpoints = {r[1] for r in existing}
                if endpoint not in existing_endpoints and len(existing) >= 5:
                    oldest_id = existing[0][0]
                    cur.execute("DELETE FROM push_subscriptions WHERE id = ?", (oldest_id,))

                # Ownership guard: Prevent hijacking an existing push endpoint bound to another wallet
                cur.execute(
                    "SELECT wallet_address, auth FROM push_subscriptions WHERE endpoint = ?",
                    (endpoint,)
                )
                conflict_row = cur.fetchone()
                if conflict_row:
                    existing_owner = normalize_bct_address(str(conflict_row[0] or ""))
                    existing_auth = str(conflict_row[1] or "")
                    if existing_owner != clean_addr and not secrets.compare_digest(existing_auth, auth):
                        return False, "This push endpoint is already bound to another wallet."

                # Upsert current subscription
                cur.execute("""
                    INSERT INTO push_subscriptions 
                        (wallet_address, endpoint, p256dh, auth, user_agent, created_at, last_used)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(endpoint) DO UPDATE SET
                        wallet_address = excluded.wallet_address,
                        p256dh = excluded.p256dh,
                        auth = excluded.auth,
                        user_agent = excluded.user_agent,
                        last_used = excluded.last_used;
                """, (clean_addr, endpoint, p256dh, auth, (user_agent or "")[:120], now, now))

                conn.commit()
                logger.info(f"Subscribed push device for {clean_addr[:10]}... (endpoint: {endpoint[:32]}...)")
                return True, "Push notifications subscribed successfully."
            except Exception as e:
                logger.error(f"Failed to save push subscription: {e}")
                return False, "Database error occurred while saving push subscription."
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def unsubscribe(self, endpoint: str) -> bool:
        """Removes a push subscription by endpoint (internal dead-endpoint cleanup)."""
        clean_ep = (endpoint or "").strip()
        if not clean_ep or len(clean_ep) > 512:
            return False
        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                cur = conn.cursor()
                cur.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (clean_ep,))
                conn.commit()
                return True
            except Exception as e:
                logger.error(f"Failed to unsubscribe push: {e}")
                return False
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def unsubscribe_authenticated(
        self,
        endpoint: str,
        wallet_address: str = "",
        public_key: str = "",
        signature: str = "",
        timestamp: float = 0.0,
        auth_secret: str = "",
    ) -> Tuple[bool, str]:
        """
        AUD17-07: Authenticated push unsubscription.
        Requires either a valid SECP256k1 wallet signature over LOCKTRACE_PUSH_UNSUB
        or the device's matching Web Push `auth` secret key.
        """
        clean_ep = (endpoint or "").strip()
        if not clean_ep or len(clean_ep) > 512:
            return False, "Invalid push endpoint."

        clean_addr = normalize_bct_address(wallet_address)
        clean_pub = (public_key or "").strip()
        clean_sig = (signature or "").strip()
        clean_auth = (auth_secret or "").strip()

        sig_verified = False
        if clean_addr and clean_pub and clean_sig:
            derived = public_key_to_address(clean_pub)
            if not derived or derived != clean_addr:
                return False, "Public key does not match wallet address."
            now = time.time()
            try:
                ts = float(timestamp)
                if not math.isfinite(ts) or abs(now - ts) > 300:
                    return False, "Signature timestamp expired (> 300s)."
            except Exception:
                return False, "Invalid timestamp."
            ep_hash = hashlib.sha256(clean_ep.encode("utf-8")).hexdigest()
            auth_msg = f"LOCKTRACE_PUSH_UNSUB:{clean_addr}:{ep_hash}:{int(ts)}"
            if not verify_signature(clean_pub, auth_msg, clean_sig):
                return False, "Invalid ECDSA unsubscribe signature."
            if not self._consume_push_sig(clean_sig):
                return False, "Replay push unsubscribe signature rejected."
            sig_verified = True

        if not sig_verified and not clean_auth:
            return False, "Authentication required: provide wallet ECDSA signature or push auth secret."

        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                cur = conn.cursor()
                cur.execute(
                    "SELECT wallet_address, auth FROM push_subscriptions WHERE endpoint = ?",
                    (clean_ep,)
                )
                row = cur.fetchone()
                if not row:
                    return False, "Subscription not found."
                db_wallet, db_auth = row[0], row[1]
                if sig_verified:
                    if normalize_bct_address(str(db_wallet or "")) != clean_addr:
                        return False, "Endpoint does not belong to this wallet."
                else:
                    if not secrets.compare_digest(str(db_auth), str(clean_auth)):
                        return False, "Invalid push subscription auth secret."

                cur.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (clean_ep,))
                conn.commit()
                return True, "Unsubscribed successfully."
            except Exception as e:
                logger.error(f"Failed in authenticated unsubscribe: {e}")
                return False, "Database error during unsubscribe."
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def get_subscriptions_for_wallet(self, wallet_address: str) -> List[Dict[str, Any]]:
        """Retrieve all active push subscriptions for a wallet."""
        clean_addr = normalize_bct_address((wallet_address or "").strip())
        if not clean_addr:
            return []
        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                cur.execute(
                    "SELECT endpoint, p256dh, auth FROM push_subscriptions WHERE wallet_address = ?",
                    (clean_addr,)
                )
                rows = cur.fetchall()
                return [
                    {
                        "endpoint": r["endpoint"],
                        "keys": {
                            "p256dh": r["p256dh"],
                            "auth": r["auth"]
                        }
                    }
                    for r in rows
                ]
            except Exception as e:
                logger.error(f"Failed to query push subscriptions: {e}")
                return []
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def get_preferences(self, wallet_address: str) -> Dict[str, bool]:
        """Returns per-category push preferences for a wallet (defaults: likes/comments/follows ON, others OFF)."""
        clean_addr = normalize_bct_address((wallet_address or "").strip())
        prefs = dict(DEFAULT_PUSH_PREFS)
        if not clean_addr:
            return prefs
        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                cur = conn.cursor()
                cur.execute("SELECT prefs_json FROM push_preferences WHERE wallet_address = ?", (clean_addr,))
                row = cur.fetchone()
                if row and row[0]:
                    stored = json.loads(row[0])
                    if isinstance(stored, dict):
                        for k in DEFAULT_PUSH_PREFS:
                            if k in stored:
                                prefs[k] = bool(stored[k])
            except Exception as e:
                logger.debug(f"Failed to read push preferences: {e}")
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass
        return prefs

    def set_preferences(
        self,
        wallet_address: str,
        public_key: str,
        prefs_input: Dict[str, Any],
        timestamp: float,
        signature: str,
    ) -> Tuple[bool, str, Dict[str, bool]]:
        """Cryptographically updates per-category notification preferences for a wallet."""
        clean_addr = normalize_bct_address((wallet_address or "").strip())
        clean_pub = (public_key or "").strip()
        clean_sig = (signature or "").strip()
        if not clean_addr or not (clean_addr.startswith("BCT") and len(clean_addr) == 43):
            return False, "Invalid wallet address.", dict(DEFAULT_PUSH_PREFS)
        if not clean_pub or not clean_sig:
            return False, "Cryptographic wallet signature required.", dict(DEFAULT_PUSH_PREFS)
        if public_key_to_address(clean_pub) != clean_addr:
            return False, "Public key does not match wallet address.", dict(DEFAULT_PUSH_PREFS)
        try:
            ts = float(timestamp)
            if not math.isfinite(ts) or abs(time.time() - ts) > 300:
                return False, "Preference update timestamp expired.", dict(DEFAULT_PUSH_PREFS)
        except Exception:
            return False, "Invalid timestamp.", dict(DEFAULT_PUSH_PREFS)

        sanitized = dict(DEFAULT_PUSH_PREFS)
        if isinstance(prefs_input, dict):
            for k in DEFAULT_PUSH_PREFS:
                if k in prefs_input:
                    sanitized[k] = bool(prefs_input[k])

        # Support both prefs-bound signature (standard & JS compact JSON) and backward-compatible timestamp signature, with single-use replay protection
        prefs_hash_std = hashlib.sha256(json.dumps(sanitized, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        prefs_hash_compact = hashlib.sha256(
            json.dumps(sanitized, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()[:16]
        auth_msg_bound_std = f"LOCKTRACE_PUSH_PREFS:{clean_addr}:{prefs_hash_std}:{int(ts)}"
        auth_msg_bound_compact = f"LOCKTRACE_PUSH_PREFS:{clean_addr}:{prefs_hash_compact}:{int(ts)}"
        auth_msg_legacy = f"LOCKTRACE_PUSH_PREFS:{clean_addr}:{int(ts)}"
        if not (
            verify_signature(clean_pub, auth_msg_bound_compact, clean_sig)
            or verify_signature(clean_pub, auth_msg_bound_std, clean_sig)
            or verify_signature(clean_pub, auth_msg_legacy, clean_sig)
        ):
            return False, "Invalid ECDSA signature.", dict(DEFAULT_PUSH_PREFS)

        if not self._consume_push_sig(clean_sig, signed_ts=ts):
            return False, "Replay push preference signature rejected.", dict(DEFAULT_PUSH_PREFS)

        with self.lock:
            conn = None
            try:
                conn = sqlite3.connect(self.db_path, timeout=10.0)
                with conn:
                    conn.execute(
                        """
                        INSERT INTO push_preferences (wallet_address, prefs_json, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(wallet_address) DO UPDATE SET
                            prefs_json = excluded.prefs_json,
                            updated_at = excluded.updated_at;
                        """,
                        (clean_addr, json.dumps(sanitized), time.time()),
                    )
                return True, "Notification preferences updated.", sanitized
            except Exception as e:
                logger.error(f"Failed to persist push preferences: {e}")
                return False, "Database error saving preferences.", sanitized
            finally:
                if conn:
                    try:
                        conn.close()
                    except Exception:
                        pass

    def send_push_to_wallet(
        self,
        wallet_address: str,
        title: str,
        body: str,
        url: str = "/#cuzdanim",
        category: str = "transfers"
    ):
        """Asynchronously dispatches a Web Push payload honoring per-category user preferences & anti-spam coalescing."""
        if not HAS_WEBPUSH or not self.vapid_obj:
            return

        clean_addr = normalize_bct_address((wallet_address or "").strip())
        if not clean_addr:
            return

        norm_cat = normalize_push_category(category)
        if norm_cat != "test":
            prefs = self.get_preferences(clean_addr)
            if not prefs.get(norm_cat, False):
                return
            now = time.time()
            cooldown = PUSH_CATEGORY_COOLDOWNS.get(norm_cat, 15.0)
            with self.lock:
                if len(self._last_push_sent) > 20000:
                    self._last_push_sent.clear()
                last_ts = self._last_push_sent.get((clean_addr, norm_cat), 0.0)
                if (now - last_ts) < cooldown:
                    return
                self._last_push_sent[(clean_addr, norm_cat)] = now

        subs = self.get_subscriptions_for_wallet(clean_addr)
        if not subs:
            return

        # Coalesce noisy categories (likes, staking) into a single replaceable OS notification tag
        if norm_cat in ("likes", "staking"):
            push_tag = f"locktrace-{norm_cat}"
        else:
            push_tag = f"locktrace-{norm_cat}-{int(time.time())}"

        payload = {
            "title": title[:80],
            "body": body[:180],
            "url": url[:120],
            "category": norm_cat[:24],
            "timestamp": time.time(),
            "tag": push_tag
        }

        # AUD12-04: Run dispatch in a bounded thread pool executor to eliminate thread exhaustion DoS
        try:
            self._executor.submit(self._dispatch_push_worker, subs, payload)
        except Exception as e:
            logger.error(f"Failed to submit push task to thread pool executor: {e}")

    def _dispatch_push_worker(self, subscriptions: List[Dict[str, Any]], payload: Dict[str, Any]):
        """Worker executing RFC 8291 payload encryption and HTTP POST to push gateways."""
        data_str = json.dumps(payload)

        for sub in subscriptions:
            endpoint = sub.get("endpoint", "")
            if not is_safe_push_endpoint(endpoint):
                logger.warning(f"Skipping dispatch to disallowed push endpoint (SSRF blocked): {endpoint}")
                continue
            try:
                # Fresh vapid_claims per recipient prevents pywebpush in-place 'aud' mutation across FCM/APNs
                webpush(
                    subscription_info=sub,
                    data=data_str,
                    vapid_private_key=self.vapid_key_path,
                    vapid_claims={"sub": DEFAULT_VAPID_CLAIM},
                    timeout=8
                )
            except WebPushException as ex:
                status_code = getattr(ex.response, "status_code", None) if ex.response else None
                # HTTP 404 or 410 indicates the client revoked permission or uninstalled PWA
                if status_code in (404, 410):
                    logger.info(f"Purging dead push endpoint ({status_code}): {endpoint[:32]}...")
                    self.unsubscribe(endpoint)
                else:
                    logger.warning(f"Push delivery notice ({status_code}): {ex}")
            except Exception as e:
                logger.debug(f"WebPush dispatch exception: {e}")

