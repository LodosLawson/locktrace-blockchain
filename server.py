from __future__ import annotations
"""
BlockChainT - Hardened & Transparent API Server
===============================================
Universal Explorer Endpoints, Cryptographic Signature Verification,
Thread-Safe Rate Limiting & High-Resiliency Transaction Processing.
"""

import os
import re
import sys
import json
import math
import time
import hashlib
import hmac
import inspect
import logging
from logging.handlers import RotatingFileHandler
import secrets
import threading
import urllib.parse
import urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Optional, Tuple, Dict, Set, List, Any

from flask import Flask, request, jsonify, g, send_file, send_from_directory, Response, has_request_context
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(__file__))
from config import Config
from core.account_archive import AccountArchive
from core.blockchain import (
    Blockchain,
    TREASURY_ADDRESS,
    TOTAL_SUPPLY,
    BLOCK_REWARD,
    MINER_FEE_SHARE,
    RELEASE_AUTHORITY_ADDRESS,
    RELEASE_AUTHORITY_PUBKEY,
    is_valid_bct_address,
    verify_frontend_manifest,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    MIN_OBSERVER_STAKE,
    MAX_OBSERVER_STAKE,
    MIN_VALIDATOR_STAKE,
)
from core.wallet import (
    public_key_to_address,
    verify_signature,
    normalize_bct_address,
)
from core.bridge import BridgeManager, BRIDGE_VAULT_ADDRESS, WBCT_OFFICIAL_CONTRACT, verify_evm_burn_receipt, is_transient_bridge_error

bridge_manager = BridgeManager(getattr(Config, "DB_PATH", "blockchain.db"))

app = Flask(__name__, template_folder="templates", static_folder="frontend", static_url_path="")
app.config.from_object(Config)
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB strict JSON body cap

CORS(app, resources={r"/api/*": {"origins": Config.CORS_ORIGINS or "*"}})


class _RequestIdLogFilter(logging.Filter):
    """Injects the current Flask request_id (or '-') into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.request_id = getattr(g, "request_id", "-") if has_request_context() else "-"
        except Exception:
            record.request_id = "-"
        return True


# Logging with rotation and request_id correlation
os.makedirs("logs", exist_ok=True)
_req_id_filter = _RequestIdLogFilter()
_stream_handler = logging.StreamHandler()
_stream_handler.addFilter(_req_id_filter)
_file_handler = RotatingFileHandler(
    Config.LOG_FILE,
    maxBytes=20 * 1024 * 1024,
    backupCount=5,
    encoding="utf-8",
)
_file_handler.addFilter(_req_id_filter)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [req=%(request_id)s] %(message)s",
    handlers=[_stream_handler, _file_handler],
)
logger = logging.getLogger("LockTrace")
logger.addFilter(_req_id_filter)

_TELEMETRY_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="telemetry-refresh")

try:
    from core.push_service import PushNotificationService
    push_service = PushNotificationService(db_path=getattr(Config, "DB_PATH", "blockchain.db"))
    logger.info("Web Push Notification Service attached to server.")
except Exception as _pse:
    logger.warning(f"Could not initialize PushNotificationService: {_pse}")
    push_service = None

blockchain = Blockchain(auto_mine=True)
logger.info(f"LockTrace Initialized: {len(blockchain.chain)} blocks, {len(blockchain.wallets)} wallets")

EVM_ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
SAFE_CHAIN_RE = re.compile(r"^[a-zA-Z0-9_-]{1,32}$")
SAFE_TX_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,128}$")
_FORBIDDEN_TITLE_CHARS_RE = re.compile(
    r"[\x00-\x1f\x7f<>\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]"
)


# ── Thread-Safe Sliding Window Rate Limiter & Replay Cache ───
class SlidingWindowRateLimiter:
    MAX_BUCKETS = 25000
    MAX_SIG_CACHE = 50000

    def __init__(self):
        self._lock = threading.Lock()
        self._buckets = {}
        self._used_signatures = {}
        self._action_cooldowns = {}
        self._last_cleanup = time.time()

    def _cleanup_if_needed(self, now: float, force: bool = False):
        if not force and (now - self._last_cleanup < 120):
            return
        self._last_cleanup = now
        stale_keys = [k for k, dq in self._buckets.items() if not dq or (now - dq[-1] > 3600)]
        for k in stale_keys:
            self._buckets.pop(k, None)
        if len(self._buckets) > self.MAX_BUCKETS:
            excess = len(self._buckets) - self.MAX_BUCKETS
            for k in list(self._buckets.keys())[:excess]:
                self._buckets.pop(k, None)
        expired_sigs = [s for s, exp in self._used_signatures.items() if now > exp]
        for s in expired_sigs:
            self._used_signatures.pop(s, None)
        if len(self._used_signatures) > self.MAX_SIG_CACHE:
            excess_s = len(self._used_signatures) - self.MAX_SIG_CACHE
            for s in list(self._used_signatures.keys())[:excess_s]:
                self._used_signatures.pop(s, None)
        stale_cds = [k for k, ts in self._action_cooldowns.items() if (now - ts) > 3600]
        for k in stale_cds:
            self._action_cooldowns.pop(k, None)
        if len(self._action_cooldowns) > self.MAX_BUCKETS:
            excess_cd = len(self._action_cooldowns) - self.MAX_BUCKETS
            for k in list(self._action_cooldowns.keys())[:excess_cd]:
                self._action_cooldowns.pop(k, None)

    def allow(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.time()
        with self._lock:
            self._cleanup_if_needed(now, force=(len(self._buckets) > self.MAX_BUCKETS))
            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq
            cutoff = now - window_seconds
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= limit:
                return False
            dq.append(now)
            return True

    def register_signature_once(self, sig_hex: str, ttl_seconds: int = 600) -> bool:
        """Returns True if signature has not been seen inside replay window (case- & 0x-normalized)."""
        clean = (sig_hex or "").strip()
        if clean.startswith("0x") or clean.startswith("0X"):
            clean = clean[2:]
        clean = clean.lower()
        now = time.time()
        with self._lock:
            self._cleanup_if_needed(now, force=(len(self._used_signatures) > self.MAX_SIG_CACHE))
            exp = self._used_signatures.get(clean)
            if exp and now <= exp:
                return False
            self._used_signatures[clean] = now + ttl_seconds
            return True

    def check_action_cooldown(self, wallet: str, action_type: str, cooldown_seconds: int) -> Tuple[bool, float]:
        """
        Enforces per-wallet anti-spam & race-condition cooldown intervals.
        Returns: (allowed: bool, remaining_seconds: float)
        """
        if not wallet or cooldown_seconds <= 0:
            return True, 0.0
        now = time.time()
        key = f"{wallet.strip().lower()}:{action_type}"
        with self._lock:
            if not hasattr(self, "_action_cooldowns"):
                self._action_cooldowns = {}
            self._cleanup_if_needed(now, force=(len(self._action_cooldowns) > self.MAX_BUCKETS))
            last_ts = self._action_cooldowns.get(key, 0.0)
            elapsed = now - last_ts
            if elapsed < cooldown_seconds:
                remaining = round(cooldown_seconds - elapsed, 1)
                return False, max(0.1, remaining)
            self._action_cooldowns[key] = now
            return True, 0.0


rate_limiter = SlidingWindowRateLimiter()


TRUSTED_LOCAL_PROXIES = {"127.0.0.1", "::1", "localhost"}


def get_client_ip() -> str:
    """
    Resolve client IP safely.
    Only trusts proxy headers (X-Real-IP / rightmost X-Forwarded-For) if incoming connection
    originates from a trusted local reverse-proxy (e.g., Nginx on 127.0.0.1).
    Prevents leftmost X-Forwarded-For IP spoofing and rate limit bypasses.
    """
    remote = (request.remote_addr or "127.0.0.1").strip()
    if remote in TRUSTED_LOCAL_PROXIES:
        real_ip = request.headers.get("X-Real-IP", "").strip()
        if real_ip:
            return real_ip[:64]
        fwd = request.headers.get("X-Forwarded-For", "").strip()
        if fwd:
            # Use rightmost proxy-appended IP, never client-controlled leftmost entry
            return fwd.split(",")[-1].strip()[:64]
    return remote[:64]


def check_rate_limit(scope: str, limit: int, window_seconds: int = 60) -> bool:
    ip = _normalize_rate_limit_ip(get_client_ip())
    return rate_limiter.allow(f"{scope}:{ip}", limit, window_seconds)


def get_json_object() -> dict:
    """Safely parses JSON request body and guarantees a dict (prevents AttributeError on JSON list/scalar)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def check_wallet_cooldown(wallet: str, action: str) -> Optional[Tuple[bool, str, int]]:
    """Enforces action-specific rate limiting per user wallet."""
    cd_sec = getattr(Config, "ACTION_COOLDOWNS", {}).get(action, 0)
    if cd_sec <= 0 or not wallet:
        return None
    ok, remain = rate_limiter.check_action_cooldown(wallet, action, cd_sec)
    if not ok:
        action_names = {
            "transfer": "Transfer",
            "space_post": "Post publication",
            "space_like": "Like",
            "space_comment": "Comment",
            "space_follow": "Follow",
            "space_royalty_transfer": "Royalty transfer",
            "space_royalty_transfer_all": "Bulk royalty transfer",
            "bns_register": "Domain registration",
            "bns_set_primary": "Primary domain update",
            "bns_set_price": "Domain price update",
            "bns_offer": "Domain offer",
            "bns_cancel_offer": "Domain offer cancellation",
            "room_create": "Room creation",
            "room_set_avatar": "Room avatar seal",
            "room_transfer": "Room transfer",
            "room_topic": "Topic creation",
            "room_reply": "Topic reply",
            "room_upvote": "Topic upvote",
            "validator_stake": "Collateral staking",
            "validator_unstake": "Collateral unstaking",
        }
        name = action_names.get(action, action)
        return False, f"Cooldown active for {name}. Please try again in {remain:.0f} seconds.", 429
    return None


def safe_float(val, default: Optional[float] = None) -> Optional[float]:
    if isinstance(val, bool):
        return default
    try:
        num = float(val)
        if not math.isfinite(num):
            return default
        return num
    except (ValueError, TypeError):
        return default


def safe_int(val, default: int = 0, min_val: Optional[int] = None, max_val: Optional[int] = None) -> int:
    if isinstance(val, bool):
        num = default
    else:
        try:
            num = int(val)
        except (ValueError, TypeError, OverflowError):
            num = default
    if min_val is not None:
        num = max(min_val, num)
    if max_val is not None:
        num = min(max_val, num)
    return num


def parse_bool(val, default: bool = False) -> bool:
    """Safely parses boolean values from JSON/string inputs (prevents bool('false') == True)."""
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        s = val.strip().lower()
        if s in ("false", "0", "no", "off", ""):
            return False
        if s in ("true", "1", "yes", "on"):
            return True
        return False
    return bool(val)


def resolve_authenticated_action(data: dict, expected_address: str, canonical_payload: str, require_nonce: bool = True):
    """
    Cryptographically authenticate a state-changing wallet action.
    Supports:
      1) Custodial-assisted signing via 12-word `mnemonic` or 64-hex `private_key` (Disabled in non-custodial mode)
      2) Non-custodial client-side ECDSA signing via `public_key`, `signature`, `timestamp`, and strictly enforced `nonce`
    Returns: (ok: bool, status_code: int, error_msg: str, signature: str, public_key: str, signed_payload: str)
    """
    raw_expected = (expected_address or "").strip()
    clean_expected = normalize_bct_address(raw_expected)
    if not is_valid_bct_address(clean_expected) or clean_expected.upper() in (TREASURY_ADDRESS, "GENESIS_VAULT"):
        return False, 400, "Invalid wallet address format.", "", "", ""

    if blockchain.is_wallet_burned(clean_expected):
        return False, 403, "This wallet has been permanently burned and closed on-chain.", "", "", ""

    mnemonic_phrase = str(data.get("mnemonic", "") or "").strip()
    private_key_hex = str(data.get("private_key", "") or "").strip()
    client_sig = str(data.get("signature", "") or "").strip()
    client_pub = str(data.get("public_key", "") or "").strip()
    client_ts = data.get("timestamp")

    # Path 1: Mnemonic or Private Key directly sent over network is strictly rejected (Zero-Custodial Security)
    if mnemonic_phrase or private_key_hex:
        return (
            False,
            400,
            "Direct transmission of mnemonic phrases or private keys is strictly disabled for security. "
            "LockTrace is 100% non-custodial; all state actions must be cryptographically signed on the client device.",
            "",
            "",
            ""
        )

    # Path 2: Client-side ECDSA signature (Non-custodial mode)
    if client_sig:
        with blockchain.lock:
            blockchain._load_state(sweep_overdue=False)
            pub_hex = client_pub or blockchain.wallets.get(clean_expected, {}).get("public_key", "")
        if not pub_hex:
            return False, 401, "public_key is required for signature verification.", "", "", ""

        if public_key_to_address(pub_hex) != clean_expected:
            return False, 403, "Public key does not match wallet address!", "", "", ""

        # LT-03 Fix: Mandatory Nonce Validation for Replay Attack Prevention
        client_nonce = data.get("nonce")
        expected_nonce = blockchain.get_account_nonce(clean_expected)
        if client_nonce is None:
            if require_nonce:
                return False, 400, f"Missing transaction nonce. Nonce is strictly required for replay protection (Current: {expected_nonce}).", "", "", ""
        else:
            if safe_int(client_nonce, default=-1) != expected_nonce:
                return False, 409, f"Invalid transaction nonce. Expected: {expected_nonce}, got: {client_nonce}", "", "", ""

        raw_candidates = canonical_payload if isinstance(canonical_payload, (list, tuple)) else [canonical_payload]
        candidates = list(raw_candidates)
        if raw_expected != clean_expected:
            for c in raw_candidates:
                norm_c = c.replace(raw_expected, clean_expected)
                if norm_c not in candidates:
                    candidates.append(norm_c)

        signed_payload = ""
        verified_ok = False
        if client_ts is None:
            return False, 401, "Signature timestamp is required to prevent replay attacks.", "", "", ""
        ts_val = safe_float(client_ts)
        if ts_val is None or abs(time.time() - ts_val) > 300:
            return False, 401, "Signature timestamp expired or invalid.", "", "", ""

        for cand in candidates:
            cand_signed = f"{cand}:{client_ts}:{expected_nonce}" if client_nonce is not None else f"{cand}:{client_ts}"
            if verify_signature(pub_hex, cand_signed, client_sig):
                signed_payload = cand_signed
                verified_ok = True
                break

        if not verified_ok:
            return False, 403, "Invalid ECDSA digital signature!", "", "", ""

        if not rate_limiter.register_signature_once(client_sig):
            return False, 409, "Replay signature rejected.", "", "", ""

        if (require_nonce or client_nonce is not None) and hasattr(blockchain, "_pending_auth_nonces"):
            norm_sig = client_sig[2:].lower() if client_sig.startswith(("0x", "0X")) else client_sig.lower()
            now_nonce_ts = time.time()
            with blockchain.lock:
                ts_map = getattr(blockchain, "_pending_auth_nonce_ts", None)
                if ts_map is None:
                    ts_map = {}
                    blockchain._pending_auth_nonce_ts = ts_map
                # TTL-prune stale auth nonces older than 600s
                if ts_map and (len(blockchain._pending_auth_nonces) > 256):
                    cutoff_ts = now_nonce_ts - 600.0
                    stale_sigs = [k for k, t in list(ts_map.items()) if t < cutoff_ts]
                    for k_old in stale_sigs:
                        blockchain._pending_auth_nonces.pop(k_old, None)
                        ts_map.pop(k_old, None)
                if len(blockchain._pending_auth_nonces) > 10000:
                    # Evict oldest half instead of wiping all in-flight nonces
                    drop_n = len(blockchain._pending_auth_nonces) // 2
                    for k_old in list(blockchain._pending_auth_nonces.keys())[:drop_n]:
                        blockchain._pending_auth_nonces.pop(k_old, None)
                        ts_map.pop(k_old, None)
                blockchain._pending_auth_nonces[norm_sig] = expected_nonce
                ts_map[norm_sig] = now_nonce_ts

        return True, 200, "", client_sig, pub_hex, signed_payload

    return False, 401, "Wallet signature authentication is required for this action.", "", "", ""


# ── Adaptive Abuse Shield (Automatic Auto-Jail for Auth Fuzzers & Scanners) ──
_ABUSE_SHIELD_LOCK = threading.Lock()
_ABUSE_AUTH_HITS: dict = {}     # ip -> [timestamps of 401/403/409]
_ABUSE_SCAN_HITS: dict = {}     # ip -> [timestamps of 404/405]
_ABUSE_RL_HITS: dict = {}       # ip -> [timestamps of 429]
_ABUSE_JAIL_UNTIL: dict = {}    # ip -> epoch expiry timestamp
_ABUSE_WHITELIST = {"127.0.0.1", "::1", "localhost"}

# Dynamic Tor Exit Node POST Shield (reloaded automatically from data/tor_exits.txt)
_TOR_EXIT_LOCK = threading.Lock()
_TOR_EXIT_SET: set = set()
_TOR_EXIT_MTIME: float = 0.0
_TOR_EXIT_LAST_CHECK: float = 0.0
_TOR_EXIT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tor_exits.txt")


def _is_tor_exit_ip(ip: str) -> bool:
    """Returns True if IP is in the cached official Tor bulk exit list (auto-reloads every 60s)."""
    global _TOR_EXIT_SET, _TOR_EXIT_MTIME, _TOR_EXIT_LAST_CHECK
    if not ip or ip in _ABUSE_WHITELIST:
        return False
    now = time.time()
    if now - _TOR_EXIT_LAST_CHECK > 60.0:
        with _TOR_EXIT_LOCK:
            if now - _TOR_EXIT_LAST_CHECK > 60.0:
                _TOR_EXIT_LAST_CHECK = now
                try:
                    if os.path.exists(_TOR_EXIT_FILE):
                        mt = os.path.getmtime(_TOR_EXIT_FILE)
                        if mt != _TOR_EXIT_MTIME:
                            with open(_TOR_EXIT_FILE, "r", encoding="utf-8", errors="ignore") as f:
                                loaded = {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
                            _TOR_EXIT_SET = loaded
                            _TOR_EXIT_MTIME = mt
                except Exception:
                    pass
    exit_set = _TOR_EXIT_SET
    norm_ip = _normalize_rate_limit_ip(ip)
    raw_clean = (ip or "").strip()
    return (raw_clean in exit_set) or (norm_ip in exit_set)


def _normalize_rate_limit_ip(ip: str) -> str:
    """Normalizes IPv6 client addresses to /64 prefix to prevent interface-ID rotation bypasses."""
    raw = (ip or "").strip()
    # IPv4 literals are already canonical or fall back to their original
    # text. Only IPv6 addresses need prefix grouping or mapped-IP handling.
    if ":" not in raw or raw in _ABUSE_WHITELIST:
        return raw
    try:
        import ipaddress as _ipaddr
        obj = _ipaddr.ip_address(raw)
        if isinstance(obj, _ipaddr.IPv6Address):
            if obj.ipv4_mapped:
                return str(obj.ipv4_mapped)
            net = _ipaddr.IPv6Network(f"{raw}/64", strict=False)
            return f"v6:{net.network_address}/64"
        return str(obj)
    except Exception:
        return raw


def _prune_bounded_dict(d: dict, max_entries: int, is_expired_fn) -> None:
    """Prunes expired entries first, then evicts only oldest excess entries (never .clear())."""
    if len(d) <= max_entries:
        return
    expired = [k for k, v in list(d.items()) if is_expired_fn(v)]
    for k in expired:
        d.pop(k, None)
    if len(d) > max_entries:
        target = max(1, int(max_entries * 0.9))
        excess = len(d) - target
        for k in list(d.keys())[:excess]:
            d.pop(k, None)


def _is_ip_jailed(ip: str) -> float:
    """Returns remaining jail seconds if IP is currently auto-jailed, else 0.0."""
    if not ip or ip in _ABUSE_WHITELIST:
        return 0.0
    norm_ip = _normalize_rate_limit_ip(ip)
    now = time.time()
    with _ABUSE_SHIELD_LOCK:
        exp = _ABUSE_JAIL_UNTIL.get(norm_ip, 0.0)
        if exp > now:
            return exp - now
        if exp:
            _ABUSE_JAIL_UNTIL.pop(norm_ip, None)
    return 0.0


def _record_abuse_signal(ip: str, status_code: int):
    """Automatically jails IPs exhibiting automated auth fuzzing, rate-limit hammering, or endpoint scanning."""
    if not ip or ip in _ABUSE_WHITELIST:
        return
    if status_code not in (401, 403, 404, 405, 429):
        return
    norm_ip = _normalize_rate_limit_ip(ip)
    now = time.time()
    cutoff = now - 60.0
    with _ABUSE_SHIELD_LOCK:
        # Bounded memory protection without wiping active jail records
        _prune_bounded_dict(_ABUSE_AUTH_HITS, 10000, lambda arr: not arr or arr[-1] <= cutoff)
        _prune_bounded_dict(_ABUSE_SCAN_HITS, 10000, lambda arr: not arr or arr[-1] <= cutoff)
        _prune_bounded_dict(_ABUSE_RL_HITS, 10000, lambda arr: not arr or arr[-1] <= cutoff)
        _prune_bounded_dict(_ABUSE_JAIL_UNTIL, 10000, lambda exp: exp <= now)

        if status_code in (401, 403):
            hits = [t for t in _ABUSE_AUTH_HITS.get(norm_ip, []) if t > cutoff]
            hits.append(now)
            _ABUSE_AUTH_HITS[norm_ip] = hits
            if len(hits) >= 10:
                _ABUSE_JAIL_UNTIL[norm_ip] = now + 900.0  # 15 min auto-jail
                _ABUSE_AUTH_HITS.pop(norm_ip, None)
                logger.warning(f"[ABUSE_SHIELD] Auto-jailed IP {norm_ip} for 15m ({len(hits)} auth failures in 60s)")
        elif status_code == 429:
            hits = [t for t in _ABUSE_RL_HITS.get(norm_ip, []) if t > cutoff]
            hits.append(now)
            _ABUSE_RL_HITS[norm_ip] = hits
            if len(hits) >= 8:
                _ABUSE_JAIL_UNTIL[norm_ip] = now + 900.0  # 15 min auto-jail
                _ABUSE_RL_HITS.pop(norm_ip, None)
                logger.warning(f"[ABUSE_SHIELD] Auto-jailed IP {norm_ip} for 15m ({len(hits)} rate-limit violations in 60s)")
        elif status_code in (404, 405):
            hits = [t for t in _ABUSE_SCAN_HITS.get(norm_ip, []) if t > cutoff]
            hits.append(now)
            _ABUSE_SCAN_HITS[norm_ip] = hits
            if len(hits) >= 30:
                _ABUSE_JAIL_UNTIL[norm_ip] = now + 600.0  # 10 min auto-jail
                _ABUSE_SCAN_HITS.pop(norm_ip, None)
                logger.warning(f"[ABUSE_SHIELD] Auto-jailed scanner IP {norm_ip} for 10m ({len(hits)} 404/405 hits in 60s)")


@app.before_request
def before_request():
    g.start_time = time.time()
    g.request_id = secrets.token_hex(8)
    if request.method != "OPTIONS" and request.path.startswith(("/api/", "/p2p/")):
        ip = get_client_ip()
        remain = _is_ip_jailed(ip)
        if remain > 0:
            return api_response(
                False,
                message=f"Automated abuse/fuzzing detected. Access temporarily suspended for {int(remain)}s.",
                status=429,
            )
        if request.method == "POST" and _is_tor_exit_ip(ip):
            return api_response(
                False,
                message="Write requests from anonymous Tor exit nodes are restricted for anti-spam security.",
                status=403,
            )
        # Photos have their own, higher limit: one page can show many of them.
        is_photo = request.path.startswith("/api/v1/photos/")
        if request.method == "GET" and request.path.startswith("/api/v1/") and request.path != "/api/v1/health" and not is_photo:
            if not check_rate_limit("api_v1_global_get", limit=300, window_seconds=60):
                return api_response(
                    False,
                    message="Global API query rate limit exceeded (300/min). Please slow down.",
                    status=429,
                )


@app.after_request
def after_request(response):
    if request.path.startswith(("/api/", "/p2p/")):
        # Do not penalize retryable 409 conflicts or legitimate entity-not-found 404s on matched routes (O6 hardening)
        is_matched_route_404 = (response.status_code == 404 and request.url_rule is not None)
        if response.status_code != 409 and not is_matched_route_404:
            _record_abuse_signal(get_client_ip(), response.status_code)
    duration = time.time() - getattr(g, "start_time", time.time())
    response.headers["X-Request-ID"] = getattr(g, "request_id", "unknown")
    response.headers["X-Response-Time"] = f"{duration:.4f}s"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=(self)"
    # LT-04 Hardening: Comprehensive Content-Security-Policy (XSS & Key Exfiltration Defense)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'sha256-I7zjeCcUc1iTCL8ukxNaTdiuhSXqKxLNntrYbsweb88=' 'sha256-IOZmA0qB5niB6EmEQW2tp8fWMeqBbArIVaSHnlXgleI='; script-src-attr 'none'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: https: blob:; "
        "connect-src 'self' https://bloctag.space https://www.bloctag.space https://locktrace.space https://www.locktrace.space https://basescan.org https://mainnet.base.org https://base-rpc.publicnode.com https://*.api.cx.metamask.io wss://*.api.cx.metamask.io https://api.coinbase.com https://api.geckoterminal.com https://api.dexscreener.com http://127.0.0.1:* http://localhost:*; "
        "frame-src 'self' https://dexscreener.com https://*.dexscreener.com https://www.geckoterminal.com https://geckoterminal.com; "
        "object-src 'none'; "
        "frame-ancestors 'self'; "
        "base-uri 'self'; "
        "form-action 'self';"
    )
    if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"
    origin = request.headers.get("Origin", "")
    allowed = [o.strip() for o in (Config.CORS_ORIGINS or []) if o.strip()]
    origin_allowed = bool(origin and (not allowed or "*" in allowed or origin in allowed))
    if origin_allowed:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers.add("Vary", "Origin")
        if is_local_or_lan_request():
            response.headers["Access-Control-Allow-Private-Network"] = "true"
    elif not origin and "Access-Control-Allow-Origin" not in response.headers:
        response.headers["Access-Control-Allow-Origin"] = allowed[0] if allowed else "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key, ngrok-skip-browser-warning"
    return response


def api_response(success: bool, data=None, message=None, status=200, **extra):
    # Security Guard (CWE-209): Prevent information exposure through exceptions
    safe_message = message
    if isinstance(message, BaseException):
        safe_message = "An internal processing error occurred."
    elif safe_message is not None:
        clean_msg = str(safe_message)
        if any(term in clean_msg for term in ("Traceback (most recent call last)", "Exception:", "Error:", "PermissionError")):
            safe_message = "An error occurred while processing the request."
        else:
            safe_message = clean_msg

    body = {
        "success": bool(success),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "request_id": getattr(g, "request_id", None),
    }
    if data is not None and not isinstance(data, BaseException):
        body["data"] = data
    if safe_message:
        body["message"] = str(safe_message)
    for k, v in extra.items():
        if not isinstance(v, BaseException):
            body[k] = v
    return jsonify(body), status


from core.uiv2_integrity import release_status

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
_FRONTEND_INTEGRITY_CACHE: Tuple[Optional[tuple], Optional[dict]] = (None, None)
_FRONTEND_INTEGRITY_LOCK = threading.Lock()


def _inspect_local_frontend_integrity() -> dict:
    """
    Verify local frontend/index.html & sw.js SHA-256 checksums + ECDSA Release Authority signature.
    Uses stat-based (mtime_ns, size) memoization to eliminate redundant 750KB disk reads & ECDSA math
    under high concurrency while detecting any file modification on disk in O(1) time.
    """
    global _FRONTEND_INTEGRITY_CACHE
    index_path = os.path.join(ROOT_DIR, "frontend", "index.html")
    sw_path = os.path.join(ROOT_DIR, "frontend", "sw.js")
    manifest_path = os.path.join(ROOT_DIR, "frontend", "integrity.json")

    if not os.path.exists(index_path) or not os.path.exists(manifest_path):
        return {
            "verified": False,
            "reason": "⛔ WARNING: This frontend file has been modified or tampered with! Execution blocked. (integrity.json missing)",
        }

    try:
        ix_stat = os.stat(index_path)
        mf_stat = os.stat(manifest_path)
        sw_stat = os.stat(sw_path) if os.path.exists(sw_path) else None
        stat_key = (
            ix_stat.st_mtime_ns,
            ix_stat.st_size,
            mf_stat.st_mtime_ns,
            mf_stat.st_size,
            sw_stat.st_mtime_ns if sw_stat else 0,
            sw_stat.st_size if sw_stat else 0,
            bool(Config.DEBUG or os.environ.get("BCT_DEV_MODE", "false").lower() == "true"),
        )
        cached_key, cached_res = _FRONTEND_INTEGRITY_CACHE
        if cached_key == stat_key and cached_res is not None:
            return cached_res

        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
        with open(index_path, "rb") as ix:
            index_bytes = ix.read().replace(b"\r\n", b"\n")
        actual_index_sha = hashlib.sha256(index_bytes).hexdigest()

        actual_sw_sha = ""
        sw_bytes = b""
        if sw_stat is not None:
            with open(sw_path, "rb") as sf:
                sw_bytes = sf.read().replace(b"\r\n", b"\n")
            actual_sw_sha = hashlib.sha256(sw_bytes).hexdigest()

        dev_mode = Config.DEBUG or getattr(Config, "DEV_MODE", False) or os.environ.get("BCT_DEV_MODE", "false").lower() == "true"
        expected_index_sha = str(manifest.get("index_html_sha256", "")).lower()
        expected_sw_sha = str(manifest.get("sw_js_sha256", "")).lower()

        if dev_mode:
            manifest_dev = dict(manifest)
            manifest_dev["index_html_sha256"] = actual_index_sha
            manifest_dev["expected_index_sha256"] = actual_index_sha
            manifest_dev["version"] = manifest.get("version", Config.PROTOCOL_VERSION)
            manifest_dev["dev_mode"] = True
            res = {
                "verified": True,
                "dev_mode": True,
                "manifest": manifest_dev,
                "index_bytes": index_bytes,
                "sw_bytes": sw_bytes,
                "actual_index_sha256": actual_index_sha,
                "expected_index_sha256": actual_index_sha,
                "actual_sw_sha256": actual_sw_sha,
            }
            with _FRONTEND_INTEGRITY_LOCK:
                _FRONTEND_INTEGRITY_CACHE = (stat_key, res)
            return res

        sig_ok, sig_msg = verify_frontend_manifest(manifest)
        if not sig_ok:
            res = {
                "verified": False,
                "reason": f"⛔ WARNING: This frontend file has been modified or tampered with! Execution blocked. ({sig_msg})",
                "actual_index_sha256": actual_index_sha,
            }
            with _FRONTEND_INTEGRITY_LOCK:
                _FRONTEND_INTEGRITY_CACHE = (stat_key, res)
            return res

        if actual_index_sha != expected_index_sha:
            if dev_mode:
                res = {
                    "verified": True,
                    "dev_mode": True,
                    "manifest": manifest,
                    "index_bytes": index_bytes,
                    "actual_index_sha256": actual_index_sha,
                    "actual_sw_sha256": actual_sw_sha,
                }
            else:
                res = {
                    "verified": False,
                    "reason": "⛔ WARNING: This frontend file has been modified or tampered with! Execution blocked.",
                    "expected_index_sha256": expected_index_sha,
                    "actual_index_sha256": actual_index_sha,
                    "index_bytes": index_bytes,
                    "manifest": manifest,
                }
            with _FRONTEND_INTEGRITY_LOCK:
                _FRONTEND_INTEGRITY_CACHE = (stat_key, res)
            return res

        if expected_sw_sha and actual_sw_sha and actual_sw_sha != expected_sw_sha:
            res = {
                "verified": False,
                "reason": "⛔ WARNING: Service Worker (sw.js) has been modified or tampered with! Execution blocked.",
                "expected_sw_sha256": expected_sw_sha,
                "actual_sw_sha256": actual_sw_sha,
                "index_bytes": index_bytes,
                "manifest": manifest,
            }
            with _FRONTEND_INTEGRITY_LOCK:
                _FRONTEND_INTEGRITY_CACHE = (stat_key, res)
            return res

        res = {
            "verified": True,
            "manifest": manifest,
            "index_bytes": index_bytes,
            "sw_bytes": sw_bytes,
            "actual_index_sha256": actual_index_sha,
            "actual_sw_sha256": actual_sw_sha,
        }
        with _FRONTEND_INTEGRITY_LOCK:
            _FRONTEND_INTEGRITY_CACHE = (stat_key, res)
        return res
    except Exception as exc:
        logger.warning(f"Frontend integrity inspection error: {exc}")
        return {
            "verified": False,
            "reason": "⛔ WARNING: This frontend file has been modified or tampered with! Execution blocked.",
        }


def _bootstrap_onchain_frontend_seal():
    check = _inspect_local_frontend_integrity()
    if check.get("verified") and check.get("manifest"):
        ok, msg, sealed = blockchain.seal_frontend_release(check["manifest"])
        if ok and sealed:
            logger.info(
                f"Frontend Integrity Sealed On-Chain: v{sealed.get('version')} "
                f"SHA256={sealed.get('index_html_sha256', '')[:16]}... Block=#{sealed.get('block_index')}"
            )
    else:
        logger.warning(f"Frontend Integrity Check Alert: {check.get('reason')}")


_bootstrap_onchain_frontend_seal()


def is_local_or_lan_request() -> bool:
    """Returns True ONLY if direct socket remote_addr is loopback/LAN (never trusts proxy headers) or explicit BCT_DEV_MODE."""
    if Config.DEBUG or getattr(Config, "DEV_MODE", False) or os.environ.get("BCT_DEV_MODE", "false").lower() == "true":
        return True
    # Never trust X-Forwarded-For / X-Real-IP for security bypasses; if behind local Nginx with proxy headers, treat as external
    if request.headers.get("X-Real-IP") or request.headers.get("X-Forwarded-For"):
        return False
    client_ip = (request.remote_addr or "").strip().lower()
    if client_ip in ("127.0.0.1", "::1", "localhost"):
        return True
    if client_ip.startswith("192.168.") or client_ip.startswith("10."):
        return True
    if client_ip.startswith("172."):
        parts = client_ip.split(".")
        if len(parts) >= 2 and parts[1].isdigit() and 16 <= int(parts[1]) <= 31:
            return True
    return False


def _serve_verified_frontend_response():
    check = _inspect_local_frontend_integrity()
    is_dev = is_local_or_lan_request()

    if not check.get("verified") and not is_dev:
        warn_html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Security Lock - LockTrace</title>
        <style>body{{background:#131315;color:#ffb4ab;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:24px;}}
        .card{{max-width:620px;background:#1f1f21;border:1px solid #93000a;border-radius:16px;padding:32px;box-shadow:0 20px 50px rgba(0,0,0,0.6);}}
        code{{display:block;background:#0e0e10;color:#e5e1e4;padding:12px;border-radius:8px;margin-top:12px;word-break:break-all;font-size:12px;}}</style></head>
        <body><div class="card"><h2>⛔ WARNING: This frontend file has been modified or tampered with! Execution blocked.</h2>
        <p style="color:#e5e1e4;line-height:1.6;">LockTrace SHA-256 Checksum and ECDSA Release Signature verification failed. Interface loading blocked for wallet security.</p>
        <code>Expected SHA-256: {check.get('expected_index_sha256', 'Unknown')}<br>Actual SHA-256: {check.get('actual_index_sha256', 'Invalid')}</code></div></body></html>"""
        return Response(warn_html, status=403, mimetype="text/html")

    index_bytes = check.get("index_bytes")
    if not index_bytes:
        index_path = os.path.join(ROOT_DIR, "frontend", "index.html")
        if os.path.exists(index_path):
            with open(index_path, "rb") as ix:
                index_bytes = ix.read().replace(b"\r\n", b"\n")
        else:
            index_bytes = b""

    manifest = check.get("manifest") or {}
    resp = Response(index_bytes, status=200, mimetype="text/html; charset=utf-8")
    resp.headers["X-Frontend-SHA256"] = check.get("actual_index_sha256", "")
    resp.headers["X-Frontend-IPFS-CID"] = manifest.get("ipfs_cid_v1", "")
    resp.headers["X-Frontend-Signature"] = manifest.get("signature", "")
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp


@app.errorhandler(404)
def handle_404(_err):
    if request.path.startswith("/api/"):
        return api_response(False, message="API endpoint not found.", status=404)
    return _serve_verified_frontend_response()


@app.errorhandler(405)
def handle_405(_err):
    return api_response(False, message="HTTP method not supported for this endpoint.", status=405)


@app.errorhandler(413)
def handle_413(_err):
    return api_response(False, message="Request payload too large (Maximum 1 MB).", status=413)


@app.errorhandler(500)
def handle_500(err):
    logger.error(f"Unhandled server error [{getattr(g, 'request_id', '-')}]: {err}")
    return api_response(False, message="An unexpected server error occurred.", status=500)


@app.route("/whitepaper.pdf", methods=["GET"])
@app.route("/docs/whitepaper.pdf", methods=["GET"])
@app.route("/docs/LockTrace_Whitepaper.pdf", methods=["GET"])
@app.route("/LockTrace_Whitepaper.pdf", methods=["GET"])
def serve_whitepaper_pdf():
    pdf_path = os.path.join(ROOT_DIR, "docs", "LockTrace_Whitepaper.pdf")
    if not os.path.exists(pdf_path):
        pdf_path = os.path.join(ROOT_DIR, "LockTrace_Whitepaper.pdf")
    if os.path.exists(pdf_path):
        return send_file(pdf_path, mimetype="application/pdf", as_attachment=False)
    return api_response(False, message="Whitepaper PDF not found.", status=404)


# ── Web Shell Entrypoint (Cryptographically Verified) ────────
@app.route("/", methods=["GET"])
@app.route("/index.html", methods=["GET"])
def index_page():
    return _serve_verified_frontend_response()


@app.route("/post/<post_id>", methods=["GET"])
@app.route("/p/<post_id>", methods=["GET"])
@app.route("/profile/<path:profile_id>", methods=["GET"])
@app.route("/room/<room_id>", methods=["GET"])
@app.route("/rooms/<room_id>", methods=["GET"])
@app.route("/topic/<topic_id>", methods=["GET"])
@app.route("/topics/<topic_id>", methods=["GET"])
def shared_post_page(post_id: str = "", profile_id: str = "", room_id: str = "", topic_id: str = ""):
    return _serve_verified_frontend_response()


@app.route("/manifest.json", methods=["GET"])
def serve_manifest():
    return send_from_directory(os.path.join(ROOT_DIR, "frontend"), "manifest.json", mimetype="application/manifest+json")


@app.route("/node_integrity.json", methods=["GET"])
def serve_node_integrity():
    """v2.27.0: Serves Release Authority-signed node_runner.py SHA-256 manifest for community node verification."""
    node_manifest = os.path.join(ROOT_DIR, "frontend", "node_integrity.json")
    if not os.path.exists(node_manifest):
        return api_response(False, message="Official node_integrity.json manifest not yet published.", status=404)
    resp = send_from_directory(os.path.join(ROOT_DIR, "frontend"), "node_integrity.json", mimetype="application/json")
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.route("/sw.js", methods=["GET"])
def serve_service_worker():
    # LT-06 Hardening: Cryptographically verify sw.js and serve directly from verified in-memory buffer (TOCTOU guard)
    check = _inspect_local_frontend_integrity()
    is_dev = is_local_or_lan_request()
    if not check.get("verified") and not is_dev:
        return Response("/* 403 Security Lock: Service Worker integrity check failed */", status=403, mimetype="application/javascript")
    sw_bytes = check.get("sw_bytes")
    if not sw_bytes:
        sw_path = os.path.join(ROOT_DIR, "frontend", "sw.js")
        if os.path.exists(sw_path):
            with open(sw_path, "rb") as f:
                sw_bytes = f.read()
        else:
            return Response("/* 404 Service Worker not found */", status=404, mimetype="application/javascript")
    resp = Response(sw_bytes, mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/"
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.route("/icons/<path:filename>", methods=["GET"])
def serve_icons(filename):
    return send_from_directory(os.path.join(ROOT_DIR, "frontend", "icons"), filename)


@app.route("/avatars/<path:filename>", methods=["GET"])
def serve_avatars(filename):
    resp = send_from_directory(os.path.join(ROOT_DIR, "frontend", "avatars"), filename)
    resp.headers["Cache-Control"] = "public, max-age=604800, immutable"
    return resp


# ── UI v2 (Stitch v2 Ultra-Simple Web / Android / iOS PWA) ───
def _uiv2_tamper_lock_response():
    """Fail-closed 403 guard for UI v2 assets when release manifest verification fails outside dev/LAN."""
    if is_local_or_lan_request():
        return None
    if release_status(ROOT_DIR, Config.PROTOCOL_VERSION, RELEASE_AUTHORITY_PUBKEY):
        return None
    return Response(
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Security Lock - LockTrace UI v2</title></head>"
        "<body style='background:#131315;color:#ffb4ab;font-family:system-ui,sans-serif;padding:32px;'>"
        "<h2>WARNING: UI v2 release integrity check failed. Execution blocked.</h2></body></html>",
        status=403,
        mimetype="text/html; charset=utf-8",
    )


@app.route("/uiv2", methods=["GET"])
@app.route("/uiv2/", methods=["GET"])
def serve_uiv2_index():
    uiv2_dir = os.path.join(ROOT_DIR, "uiv2")
    if not os.path.exists(os.path.join(uiv2_dir, "index.html")):
        return api_response(False, message="UI v2 not installed.", status=404)
    lock_resp = _uiv2_tamper_lock_response()
    if lock_resp is not None:
        return lock_resp
    resp = send_from_directory(uiv2_dir, "index.html", mimetype="text/html")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/uiv2/manifest.json", methods=["GET"])
def serve_uiv2_manifest():
    return send_from_directory(os.path.join(ROOT_DIR, "uiv2"), "manifest.json", mimetype="application/manifest+json")


@app.route("/uiv2/sw.js", methods=["GET"])
def serve_uiv2_sw():
    lock_resp = _uiv2_tamper_lock_response()
    if lock_resp is not None:
        return Response("/* 403 Security Lock: UI v2 Service Worker integrity check failed */", status=403, mimetype="application/javascript")
    resp = send_from_directory(os.path.join(ROOT_DIR, "uiv2"), "sw.js", mimetype="application/javascript")
    resp.headers["Service-Worker-Allowed"] = "/uiv2/"
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.route("/uiv2/<path:filename>", methods=["GET"])
def serve_uiv2_assets(filename):
    uiv2_dir = os.path.join(ROOT_DIR, "uiv2")
    if filename == "integrity.json":
        resp = send_from_directory(uiv2_dir, filename, mimetype="application/json")
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return resp
    lock_resp = _uiv2_tamper_lock_response()
    if lock_resp is not None:
        return lock_resp
    resp = send_from_directory(uiv2_dir, filename)
    if request.args.get("v") and filename not in ("integrity.json", "sw.js"):
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp


_IOS_MOBILECONFIG_ICON_CACHE: Optional[bytes] = None


def _load_ios_webclip_icon() -> bytes:
    global _IOS_MOBILECONFIG_ICON_CACHE
    if _IOS_MOBILECONFIG_ICON_CACHE is not None:
        return _IOS_MOBILECONFIG_ICON_CACHE
    for rel in ("apple-touch-icon.png", "icon-192.png"):
        path = os.path.join(ROOT_DIR, "frontend", "icons", rel)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                _IOS_MOBILECONFIG_ICON_CACHE = f.read()
            return _IOS_MOBILECONFIG_ICON_CACHE
    _IOS_MOBILECONFIG_ICON_CACHE = b""
    return b""


@app.route("/download/bloctag.mobileconfig", methods=["GET"])
def download_ios_mobileconfig():
    """Serve an Apple Web Clip (.mobileconfig) profile for 1-tap iPhone Home Screen install."""
    if not check_rate_limit("ios_profile_dl", limit=60, window_seconds=60):
        return api_response(False, message="Too many download requests. Please slow down.", status=429)
    import plistlib

    host = (request.host or "").split(":")[0].strip().lower()
    target_url = (
        "https://bloctag.space/uiv2/"
        if host in ("bloctag.space", "www.bloctag.space")
        else "https://locktrace.space/uiv2/"
    )
    webclip: Dict[str, Any] = {
        "PayloadType": "com.apple.webClip.managed",
        "PayloadVersion": 1,
        "PayloadIdentifier": "space.locktrace.bloctag.webclip",
        "PayloadUUID": "F1E2D3C4-B5A6-4978-8765-43210FEDCBA9",
        "PayloadDisplayName": "BlocTag",
        "PayloadDescription": "Adds BlocTag by LockTrace to your Home Screen.",
        "Label": "BlocTag",
        "URL": target_url,
        "FullScreen": True,
        "IsRemovable": True,
        "Precomposed": True,
        "IgnoreManifestScope": False,
    }
    icon_bytes = _load_ios_webclip_icon()
    if icon_bytes:
        webclip["Icon"] = icon_bytes

    profile = {
        "PayloadType": "Configuration",
        "PayloadVersion": 1,
        "PayloadIdentifier": "space.locktrace.bloctag.webclip.profile",
        "PayloadUUID": "A1B2C3D4-5E6F-4A7B-8C9D-0E1F2A3B4C5D",
        "PayloadDisplayName": "BlocTag by LockTrace",
        "PayloadOrganization": "LockTrace",
        "PayloadDescription": "Installs the full-screen BlocTag app icon on your iPhone Home Screen.",
        "PayloadContent": [webclip],
    }
    xml_bytes = plistlib.dumps(profile, fmt=plistlib.FMT_XML)
    resp = Response(xml_bytes, mimetype="application/x-apple-aspen-config")
    resp.headers["Content-Disposition"] = 'attachment; filename="BlocTag.mobileconfig"'
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.route("/api/v1/frontend/integrity", methods=["GET"])
def api_frontend_integrity():
    check = _inspect_local_frontend_integrity()
    onchain = blockchain.get_latest_frontend_release()
    manifest = check.get("manifest") or onchain or {}
    is_dev = bool(check.get("dev_mode")) or is_local_or_lan_request()
    actual_sha = check.get("actual_index_sha256") or manifest.get("index_html_sha256", "")
    expected_sha = actual_sha if is_dev else manifest.get("index_html_sha256", "")
    return api_response(True, data={
        "verified": bool(check.get("verified") or is_dev),
        "dev_mode": is_dev,
        "version": manifest.get("version", Config.PROTOCOL_VERSION),
        "released_at": manifest.get("released_at", ""),
        "authority_address": RELEASE_AUTHORITY_ADDRESS,
        "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
        "index_html_sha256": actual_sha,
        "expected_index_sha256": expected_sha,
        "sw_js_sha256": check.get("actual_sw_sha256") or manifest.get("sw_js_sha256", ""),
        "ipfs_cid_v1": manifest.get("ipfs_cid_v1", ""),
        "signature": manifest.get("signature", ""),
        "onchain_anchor": onchain,
        "warning": None if (check.get("verified") or is_dev) else check.get("reason"),
    })


# ── Web Push Notifications (Off-Site PWA & Mobile Alerts) ──────
@app.route("/api/v1/notifications/vapid-key", methods=["GET"])
def api_notifications_vapid_key():
    """Returns the server VAPID public key for browser pushManager.subscribe()."""
    if not push_service:
        return api_response(False, message="Web Push service not available on this node", status=503)
    pub = push_service.get_public_key()
    if not pub:
        return api_response(False, message="VAPID key not configured", status=503)
    return api_response(True, data={"public_key": pub})


@app.route("/api/v1/notifications/subscribe", methods=["POST"])
def api_notifications_subscribe():
    """
    Cryptographically binds a device Web Push subscription to a BCT wallet address.
    Requires SECP256k1 ECDSA signature proof of wallet ownership.
    """
    if not push_service:
        return api_response(False, message="Web Push service not available on this node", status=503)

    if not check_rate_limit("push_sub", limit=20, window_seconds=60):
        return api_response(False, message="Too many subscription attempts. Please wait.", status=429)

    data = get_json_object()
    wallet_address = str(data.get("wallet_address", "") or "").strip()
    public_key = str(data.get("public_key", "") or "").strip()
    subscription = data.get("subscription")
    signature = str(data.get("signature", "") or "").strip()
    timestamp = safe_float(data.get("timestamp")) or 0.0
    user_agent = str(data.get("user_agent", "") or request.headers.get("User-Agent", ""))[:120]

    if not wallet_address or not public_key or not subscription or not signature:
        return api_response(False, message="Missing required fields: wallet_address, public_key, subscription, signature", status=400)

    ok, msg = push_service.subscribe(
        wallet_address=wallet_address,
        public_key=public_key,
        subscription=subscription,
        timestamp=timestamp,
        signature=signature,
        user_agent=user_agent
    )
    if ok:
        return api_response(True, message=msg, status=201)
    return api_response(False, message=msg, status=401)


@app.route("/api/v1/notifications/unsubscribe", methods=["POST"])
def api_notifications_unsubscribe():
    """Removes a push subscription by endpoint (AUD17-07: Requires ECDSA signature or subscription auth secret)."""
    if not push_service:
        return api_response(False, message="Web Push service not available on this node", status=503)
    if not check_rate_limit("push_unsub", limit=10, window_seconds=60):
        return api_response(False, message="Too many unsubscribe attempts. Please wait.", status=429)
    data = get_json_object()
    endpoint = str(data.get("endpoint", "") or "").strip()
    if not endpoint or len(endpoint) > 512:
        return api_response(False, message="Valid endpoint (<= 512 chars) is required", status=400)

    wallet_address = str(data.get("wallet_address", "") or "").strip()
    public_key = str(data.get("public_key", "") or "").strip()
    signature = str(data.get("signature", "") or "").strip()
    timestamp = safe_float(data.get("timestamp")) or 0.0
    sub_obj = data.get("subscription") if isinstance(data.get("subscription"), dict) else {}
    keys_obj = sub_obj.get("keys") if isinstance(sub_obj.get("keys"), dict) else {}
    auth_secret = str(data.get("auth", "") or keys_obj.get("auth", "") or "").strip()

    ok, msg = push_service.unsubscribe_authenticated(
        endpoint=endpoint,
        wallet_address=wallet_address,
        public_key=public_key,
        signature=signature,
        timestamp=timestamp,
        auth_secret=auth_secret,
    )
    if not ok:
        return api_response(False, message=msg, status=401)
    return api_response(True, message=msg)


@app.route("/api/v1/notifications/preferences", methods=["GET", "POST"])
def api_notifications_preferences():
    """Reads or updates per-category Web Push notification preferences (default: likes/comments/follows ON; staking/transfers/system OFF)."""
    if not push_service:
        return api_response(False, message="Web Push service not available on this node", status=503)

    if request.method == "GET":
        wallet_address = normalize_bct_address(str(request.args.get("wallet", "") or "").strip())
        if not wallet_address or not is_valid_bct_address(wallet_address):
            return api_response(False, message="Valid BCT wallet address required.", status=400)
        return api_response(True, data={"wallet_address": wallet_address, "preferences": push_service.get_preferences(wallet_address)})

    if not check_rate_limit("push_prefs", limit=20, window_seconds=60):
        return api_response(False, message="Rate limit exceeded.", status=429)

    data = get_json_object()
    wallet_address = str(data.get("wallet_address", "") or "").strip()
    public_key = str(data.get("public_key", "") or "").strip()
    signature = str(data.get("signature", "") or "").strip()
    timestamp = safe_float(data.get("timestamp"), default=0.0) or 0.0
    prefs = data.get("preferences") or {}

    ok, msg, saved = push_service.set_preferences(
        wallet_address=wallet_address,
        public_key=public_key,
        prefs_input=prefs,
        timestamp=timestamp,
        signature=signature,
    )
    if not ok:
        return api_response(False, message=msg, status=401 if "signature" in msg.lower() or "key" in msg.lower() else 400)
    return api_response(True, message=msg, data={"wallet_address": normalize_bct_address(wallet_address), "preferences": saved})


@app.route("/api/v1/notifications/test-push", methods=["POST"])
def api_notifications_test_push():
    """
    Sends a test Web Push notification to all registered devices of the caller's wallet via APNs/Google Push.
    Requires SECP256k1 ECDSA wallet ownership proof (PUSH_TEST:<wallet>:<timestamp>) to prevent unauthorized push spam.
    """
    if not push_service:
        return api_response(False, message="Web Push service not available on this node", status=503)

    if not check_rate_limit("push_test", limit=5, window_seconds=60):
        return api_response(False, message="Rate limit exceeded for test push. Please wait.", status=429)

    data = get_json_object()
    wallet_address = normalize_bct_address(str(data.get("wallet_address", "") or "").strip())
    if not wallet_address or not is_valid_bct_address(wallet_address):
        return api_response(False, message="Valid BCT wallet address required.", status=400)

    public_key = str(data.get("public_key", "") or "").strip()
    signature = str(data.get("signature", "") or "").strip()
    raw_ts = data.get("timestamp")
    ts_val = safe_float(raw_ts, default=0.0) or 0.0
    if not public_key or not signature or ts_val <= 0:
        return api_response(False, message="Cryptographic wallet signature (public_key, signature, timestamp) required for test push.", status=401)
    if abs(time.time() - ts_val) > 300:
        return api_response(False, message="Test push signature expired. Please retry.", status=401)
    derived_addr = normalize_bct_address(public_key_to_address(public_key) or "")
    if derived_addr != wallet_address:
        return api_response(False, message="Public key does not match wallet address.", status=401)
    ts_str = str(raw_ts).strip()
    canonical_payload = f"PUSH_TEST:{wallet_address}:{ts_str}"
    if not verify_signature(public_key, canonical_payload, signature):
        if not verify_signature(public_key, f"PUSH_TEST:{wallet_address}:{int(ts_val)}", signature):
            return api_response(False, message="Invalid ECDSA signature for test push.", status=401)
    if not rate_limiter.register_signature_once(signature, ttl_seconds=600):
        return api_response(False, message="Replay detected: test push signature already used.", status=409)

    if not rate_limiter.allow(f"push_test_wallet:{wallet_address}", limit=2, window_seconds=60):
        return api_response(False, message="Rate limit exceeded for this wallet. Please wait 1 minute.", status=429)

    subs = push_service.get_subscriptions_for_wallet(wallet_address)
    if not subs:
        return api_response(False, message="No registered push devices found for this wallet. Please tap Enable in Notification Settings.", status=404)

    push_service.send_push_to_wallet(
        wallet_address,
        title="🔔 LockTrace Web Push Test",
        body="Success! Delivered to your device via Apple APNs / Google Push with cryptographic verification active.",
        url="/#cuzdanim",
        category="test"
    )
    return api_response(True, message=f"Test push dispatched to {len(subs)} registered device(s).", data={"device_count": len(subs)})


# ── Health & Stats ───────────────────────────────────────────
_stats_cache = {"key": None, "ts": 0.0, "data": None}
_stats_cache_lock = threading.Lock()


_health_solvency_cache = {
    "key": None,
    "ts": 0.0,
    "ok": True,
    "neg": [],
    "chain_ok": True,
    "historical_only": False,
}
_health_solvency_lock = threading.Lock()


def _current_chain_weak_etag() -> str:
    tip_hash = blockchain.chain[-1].hash[:16] if blockchain.chain else "empty"
    mempool_len = len(blockchain.pending_transactions)
    return f'W/"{tip_hash}:{mempool_len}"'


def _check_weak_etag(etag: str) -> Optional[Response]:
    inm = request.headers.get("If-None-Match", "").strip()
    if not inm:
        return None
    candidates = [c.strip() for c in inm.split(",") if c.strip()]
    if "*" in candidates or etag in candidates or etag.removeprefix("W/") in [c.removeprefix("W/") for c in candidates]:
        resp = Response("", status=304)
        resp.headers["ETag"] = etag
        resp.headers["Cache-Control"] = "no-cache"
        return resp
    return None


def _allow_telemetry_force_refresh(last_ts: float, min_cooldown: float = 15.0) -> bool:
    if is_local_or_lan_request() or _require_admin_api_key():
        return True
    return (time.time() - float(last_ts or 0.0)) >= min_cooldown


@app.route("/api/v1/health", methods=["GET"])
def api_health():
    client_ip = get_client_ip()
    if client_ip not in ("127.0.0.1", "::1", "localhost"):
        if not check_rate_limit("api_v1_health", limit=120, window_seconds=60):
            return api_response(False, message="Health probe rate limit exceeded (120/min).", status=429)
    check = _inspect_local_frontend_integrity()
    tip_key = (len(blockchain.chain), blockchain.chain[-1].hash if blockchain.chain else "")
    now_h = time.time()
    with _health_solvency_lock:
        if _health_solvency_cache["key"] == tip_key and (now_h - _health_solvency_cache["ts"]) < 8.0:
            sol_ok = _health_solvency_cache["ok"]
            historical_only = _health_solvency_cache.get("historical_only", False)
            chain_ok = _health_solvency_cache.get("chain_ok", True)
        else:
            # Only the exact documented pre-V4 ledger discrepancy is advisory.
            with blockchain.lock:
                sol_ok, _sol_neg = blockchain.check_solvency_quick()
                legacy = "BCTa3cf1fe94acd83ea39b247665ccb8fcee080cb44"
                historical_only = (not sol_ok and _sol_neg == [legacy] and
                                   blockchain._confirmed_units_map.get(legacy) == -98_996_800_000)
            chain_ok = blockchain.is_chain_valid()
            _health_solvency_cache["historical_only"] = historical_only
            _health_solvency_cache["chain_ok"] = chain_ok
            _health_solvency_cache["key"] = tip_key
            _health_solvency_cache["ts"] = now_h
            _health_solvency_cache["ok"] = sol_ok
            _health_solvency_cache["neg"] = _sol_neg
    return api_response(True, data={
        "status": "healthy" if (chain_ok and sol_ok) else "degraded",
        "version": Config.PROTOCOL_VERSION,
        "network": "mainnet",
        "storage_engine": "sqlite-wal",
        "consensus": "pow-v2-merkle-quorum",
        "merkle_enabled": True,
        "non_custodial_signing": True,
        "multi_node_p2p": True,
        "frontend_verified": bool(check.get("verified")),
        "frontend_dev_mode": bool(check.get("dev_mode")),
        "frontend_sha256": check.get("actual_index_sha256", ""),
        "uiv2_verified": release_status(ROOT_DIR, Config.PROTOCOL_VERSION, RELEASE_AUTHORITY_PUBKEY),
        "chain_valid": chain_ok,
        "solvency_ok": sol_ok,
        "historical_solvency_only": historical_only,
    })


@app.route("/api/v1/stats", methods=["GET"])
def api_stats():
    etag = _current_chain_weak_etag()
    not_modified = _check_weak_etag(etag)
    if not_modified is not None:
        return not_modified

    now = time.time()
    cache_key = (
        getattr(blockchain, "_loaded_revision", 0),
        len(blockchain.chain),
        len(blockchain.pending_transactions),
    )
    with _stats_cache_lock:
        if (
            _stats_cache["data"] is not None
            and _stats_cache["key"] == cache_key
            and (now - _stats_cache["ts"]) < 3.0
        ):
            resp, status = api_response(True, data=_stats_cache["data"])
            resp.headers["ETag"] = etag
            resp.headers["Cache-Control"] = "no-cache"
            return resp, status
    stats_data = blockchain.get_stats()
    new_key = (
        getattr(blockchain, "_loaded_revision", 0),
        len(blockchain.chain),
        len(blockchain.pending_transactions),
    )
    with _stats_cache_lock:
        _stats_cache["key"] = new_key
        _stats_cache["ts"] = time.time()
        _stats_cache["data"] = stats_data
    etag = _current_chain_weak_etag()
    resp, status = api_response(True, data=stats_data)
    resp.headers["ETag"] = etag
    resp.headers["Cache-Control"] = "no-cache"
    return resp, status


# ── Live / Cached DEX & Uniswap Market Price ───────────────────
_market_price_cache = {
    "price_usd": float(getattr(Config, "BCT_PRICE_USD", 0.01)),
    "last_fetched": 0.0,
    "price_available": False,
    "dex": "Uniswap (Base)",
    "pair": "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28",
    "token": "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28"
}


_market_price_lock = threading.Lock()


def _refresh_market_price_locked() -> None:
    try:
        now = time.time()
        fetched_ok = False
        token_addr = getattr(Config, "WBCT_CONTRACT_ADDRESS", "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28")
        # 1. Primary source: DexScreener Token API (automatically discovers active Base pool & pairAddress)
        try:
            ds_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_addr}"
            req_ds = urllib.request.Request(ds_url, headers={"User-Agent": "LockTrace/2.11"})
            with urllib.request.urlopen(req_ds, timeout=3.5) as resp_ds:
                ds_data = json.loads(resp_ds.read().decode())
                pairs = [p for p in (ds_data.get("pairs") or []) if p.get("chainId") == "base" and p.get("priceUsd")]
                if not pairs:
                    pairs = [p for p in (ds_data.get("pairs") or []) if p.get("priceUsd")]
                if pairs:
                    p_usd = float(pairs[0]["priceUsd"])
                    if p_usd > 0:
                        _market_price_cache["price_usd"] = p_usd
                        _market_price_cache["pair"] = pairs[0].get("pairAddress") or token_addr
                        _market_price_cache["dex"] = pairs[0].get("dexId", "Uniswap (Base)")
                        _market_price_cache["last_fetched"] = now
                        fetched_ok = True
        except Exception:
            pass

        # 2. Secondary fallback: GeckoTerminal Token API for Base
        if not fetched_ok:
            try:
                url = f"https://api.geckoterminal.com/api/v2/networks/base/tokens/{token_addr}"
                req = urllib.request.Request(url, headers={"User-Agent": "LockTrace/2.11"})
                with urllib.request.urlopen(req, timeout=3.5) as resp:
                    data = json.loads(resp.read().decode())
                    p_usd = float(data.get("data", {}).get("attributes", {}).get("price_usd", 0.0) or 0.0)
                    if p_usd > 0:
                        _market_price_cache["price_usd"] = p_usd
                        _market_price_cache["last_fetched"] = now
                        fetched_ok = True
            except Exception:
                pass

        _market_price_cache["price_available"] = fetched_ok
        if not fetched_ok:
            _market_price_cache["last_fetched"] = now
    finally:
        _market_price_lock.release()


@app.route("/api/v1/market/price", methods=["GET"])
def api_market_price():
    """Returns cached/live Uniswap v3/v4 wBCT market price on Base (CORS & CSP safe)."""
    now = time.time()
    last_fetched = _market_price_cache.get("last_fetched", 0.0)
    if (now - last_fetched) > 30.0 and _market_price_lock.acquire(blocking=False):
        if last_fetched > 0.0:
            # Stale-while-revalidate: serve cached price immediately and refresh in background
            try:
                _TELEMETRY_EXECUTOR.submit(_refresh_market_price_locked)
            except Exception:
                _market_price_lock.release()
        else:
            _refresh_market_price_locked()

    return api_response(True, data=dict(_market_price_cache))


# ── Market Maker & Protocol Bot Wallets Registry & Transparency ────
BOT_WALLETS = {
    "0xee1a47900eabb02add2f6eb6008bc403eeee72dc": {
        "address": "0xEe1A47900eabB02aDD2F6Eb6008BC403EEee72dC",
        "name": "Bot Node Alpha",
        "role": "AMM Basket Engine v2.0 (BTC+ETH+XRP • Primary Node)",
        "chain_id": 8453,
        "chain_name": "Base Mainnet",
        "engine_version": "v2.0",
        "index_basket": "BTC + ETH + XRP",
        "beta_multiplier": 2.5,
        "split_mode": "Dynamic 1–3 Wallet Split",
        "status": "Active",
        "operational_state": "v2.0 Basket Rotation (BTC+ETH+XRP)",
        "pair": "wBCT / USDC (%0.9 Fee, Tick 90)",
        "pool_id": "0xf38d2770459e2c4b5fa14af657c8726f1e96242af36d75ba4db1e57a911a9139",
        "universal_router": "0xd6145b2D3F379919E8CdEda7B97e37c4b2Ca9c40",
        "execution_window_sec": 300,
        "min_delta_pct": 0.15,
        "max_impact_cap_pct": 4.00,
        "policy": "Autonomous Handover as organic volume scales",
        "last_active": "Live On-Chain"
    },
    "0x431e2760a64211dabc3a42d8cfb27032fc71b41b": {
        "address": "0x431E2760a64211DAbc3A42d8cfB27032fC71B41B",
        "name": "Bot Node Beta",
        "role": "AMM Basket Engine v2.0 (BTC+ETH+XRP • Split Node)",
        "chain_id": 8453,
        "chain_name": "Base Mainnet",
        "engine_version": "v2.0",
        "index_basket": "BTC + ETH + XRP",
        "beta_multiplier": 2.5,
        "split_mode": "Dynamic 1–3 Wallet Split",
        "status": "Active",
        "operational_state": "v2.0 Basket Rotation (BTC+ETH+XRP)",
        "pair": "wBCT / USDC (%0.9 Fee, Tick 90)",
        "pool_id": "0xf38d2770459e2c4b5fa14af657c8726f1e96242af36d75ba4db1e57a911a9139",
        "universal_router": "0xd6145b2D3F379919E8CdEda7B97e37c4b2Ca9c40",
        "execution_window_sec": 300,
        "min_delta_pct": 0.15,
        "max_impact_cap_pct": 4.00,
        "policy": "Autonomous Handover as organic volume scales",
        "last_active": "Live On-Chain"
    },
    "0xe625870281b2f54635db1585f1c8610ae9b6f04b": {
        "address": "0xE625870281B2F54635DB1585F1C8610ae9b6F04B",
        "name": "Bot Node Gamma",
        "role": "AMM Basket Engine v2.0 (BTC+ETH+XRP • Depth Node)",
        "chain_id": 8453,
        "chain_name": "Base Mainnet",
        "engine_version": "v2.0",
        "index_basket": "BTC + ETH + XRP",
        "beta_multiplier": 2.5,
        "split_mode": "Dynamic 1–3 Wallet Split",
        "status": "Active",
        "operational_state": "v2.0 Basket Rotation (BTC+ETH+XRP)",
        "pair": "wBCT / USDC (%0.9 Fee, Tick 90)",
        "pool_id": "0xf38d2770459e2c4b5fa14af657c8726f1e96242af36d75ba4db1e57a911a9139",
        "universal_router": "0xd6145b2D3F379919E8CdEda7B97e37c4b2Ca9c40",
        "execution_window_sec": 300,
        "min_delta_pct": 0.15,
        "max_impact_cap_pct": 4.00,
        "policy": "Autonomous Handover as organic volume scales",
        "last_active": "Live On-Chain"
    }
}

_bot_wallets_telemetry_cache = {"data": None, "timestamp": 0.0}
_bot_wallets_telemetry_lock = threading.Lock()
_eth_usd_price_cache = {"price": 0.0, "timestamp": 0.0}
_eth_usd_price_lock = threading.Lock()


def _refresh_eth_usd_price_locked() -> float:
    try:
        now = time.time()
        for url, kind in (
            ("https://api.coinbase.com/v2/prices/ETH-USD/spot", "cb"),
            ("https://api.binance.com/api/v3/ticker/price?symbol=ETHUSDT", "bn"),
        ):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "LockTrace-Explorer/2.22"})
                with urllib.request.urlopen(req, timeout=2.5) as resp:
                    obj = json.loads(resp.read().decode("utf-8"))
                    p = float(obj["data"]["amount"]) if kind == "cb" else float(obj["price"])
                    if p > 0:
                        _eth_usd_price_cache["price"] = p
                        _eth_usd_price_cache["timestamp"] = now
                        return p
            except Exception:
                continue
        return _eth_usd_price_cache["price"]
    finally:
        _eth_usd_price_lock.release()


def _get_cached_eth_usd_price() -> float:
    now = time.time()
    cached_price = _eth_usd_price_cache["price"]
    if cached_price > 0 and (now - _eth_usd_price_cache["timestamp"] < 120):
        return cached_price
    if not _eth_usd_price_lock.acquire(blocking=False):
        return _eth_usd_price_cache["price"]
    if cached_price > 0:
        try:
            _TELEMETRY_EXECUTOR.submit(_refresh_eth_usd_price_locked)
        except Exception:
            _eth_usd_price_lock.release()
        return cached_price
    return _refresh_eth_usd_price_locked()


def _fetch_bot_wallets_telemetry_locked(ttl: int) -> dict:
    global _bot_wallets_telemetry_cache
    try:
        now = time.time()
        if _bot_wallets_telemetry_cache["data"] and (now - _bot_wallets_telemetry_cache["timestamp"] < ttl):
            return _bot_wallets_telemetry_cache["data"]

        base_rpc = getattr(Config, "BASE_RPC_URL", "https://mainnet.base.org")
        usdc_contract = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
        wbct_contract = getattr(Config, "WBCT_CONTRACT_ADDRESS", "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28")
        eth_price = _get_cached_eth_usd_price()

        bot_list = list(BOT_WALLETS.values())
        rpc_batch = []
        for idx, b in enumerate(bot_list):
            addr = b["address"]
            padded = addr.lower().replace("0x", "").rjust(64, "0")
            call_data = "0x70a08231" + padded
            base_id = idx * 3
            rpc_batch.append({"jsonrpc": "2.0", "id": base_id + 1, "method": "eth_getBalance", "params": [addr, "latest"]})
            rpc_batch.append({"jsonrpc": "2.0", "id": base_id + 2, "method": "eth_call", "params": [{"to": usdc_contract, "data": call_data}, "latest"]})
            rpc_batch.append({"jsonrpc": "2.0", "id": base_id + 3, "method": "eth_call", "params": [{"to": wbct_contract, "data": call_data}, "latest"]})

        rpc_results = {}
        try:
            req = urllib.request.Request(
                base_rpc,
                data=json.dumps(rpc_batch).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "LockTrace-Explorer/2.22"},
            )
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                parsed = json.loads(resp.read().decode("utf-8"))
                if isinstance(parsed, list):
                    for item in parsed:
                        if isinstance(item, dict) and "id" in item and "result" in item:
                            rpc_results[int(item["id"])] = item["result"]
        except Exception as e:
            logger.warning(f"Failed to batch-query bot wallet balances: {e}")
            if _bot_wallets_telemetry_cache["data"]:
                return _bot_wallets_telemetry_cache["data"]

        enriched = []
        total_eth = 0.0
        total_usdc = 0.0
        total_wbct = 0.0
        for idx, b in enumerate(bot_list):
            base_id = idx * 3
            eth_hex = rpc_results.get(base_id + 1, "0x0")
            usdc_hex = rpc_results.get(base_id + 2, "0x0")
            wbct_hex = rpc_results.get(base_id + 3, "0x0")

            eth_bal = round(int(eth_hex, 16) / 1e18, 6) if eth_hex and eth_hex != "0x" else 0.0
            usdc_bal = round(int(usdc_hex, 16) / 1e6, 4) if usdc_hex and usdc_hex != "0x" else 0.0
            wbct_bal = round(int(wbct_hex, 16) / 1e18, 2) if wbct_hex and wbct_hex != "0x" else 0.0
            eth_usd = round(eth_bal * eth_price, 2) if eth_price > 0 else 0.0
            gas_ok = eth_bal >= 0.000003

            total_eth += eth_bal
            total_usdc += usdc_bal
            total_wbct += wbct_bal

            entry = dict(b)
            entry["eth_balance"] = eth_bal
            entry["eth_formatted"] = f"{eth_bal:.6f} ETH"
            entry["eth_usd"] = eth_usd
            entry["usdc_balance"] = usdc_bal
            entry["usdc_formatted"] = f"${usdc_bal:.4f}"
            entry["wbct_balance"] = wbct_bal
            entry["wbct_formatted"] = f"{wbct_bal:.2f} wBCT"
            entry["gas_ok"] = gas_ok
            entry["gas_status"] = "Active" if gas_ok else "Low Gas"
            entry["basescan_url"] = f"https://basescan.org/address/{b['address']}"
            enriched.append(entry)

        result = {
            "wallets": enriched,
            "count": len(enriched),
            "engine_version": "v2.0 (BTC+ETH+XRP Basket)",
            "eth_price_usd": round(eth_price, 2),
            "totals": {
                "eth": round(total_eth, 6),
                "eth_usd": round(total_eth * eth_price, 2) if eth_price > 0 else 0.0,
                "usdc": round(total_usdc, 4),
                "wbct": round(total_wbct, 2),
            },
            "updated_at": now,
        }
        _bot_wallets_telemetry_cache = {"data": result, "timestamp": now}
        return result
    finally:
        _bot_wallets_telemetry_lock.release()


def get_live_bot_wallets_telemetry(force_refresh: bool = False) -> dict:
    """Fetches live Base Mainnet ETH, USDC, and wBCT balances for all protocol bot wallets in a single RPC batch."""
    now = time.time()
    ttl = 10 if force_refresh else 25
    cached = _bot_wallets_telemetry_cache["data"]
    if cached and (now - _bot_wallets_telemetry_cache["timestamp"] < ttl):
        return cached

    if not _bot_wallets_telemetry_lock.acquire(blocking=False):
        if cached:
            return cached
        _bot_wallets_telemetry_lock.acquire()

    # Stale-while-revalidate: serve cached telemetry immediately and refresh in background unless forced
    if cached and not force_refresh:
        try:
            _TELEMETRY_EXECUTOR.submit(_fetch_bot_wallets_telemetry_locked, ttl)
        except Exception:
            _bot_wallets_telemetry_lock.release()
        return cached

    return _fetch_bot_wallets_telemetry_locked(ttl)


@app.route("/api/v1/market/bot-wallets", methods=["GET"])
def api_market_bot_wallets():
    """Returns live on-chain Base Mainnet balances for official AMM bot wallets + Bridge Relayer."""
    wants_refresh = request.args.get("refresh", "").lower() in ("1", "true")
    force_bots = wants_refresh and _allow_telemetry_force_refresh(_bot_wallets_telemetry_cache.get("timestamp", 0.0))
    force_relayer = wants_refresh and _allow_telemetry_force_refresh(_relayer_status_cache.get("timestamp", 0.0))
    telemetry = dict(get_live_bot_wallets_telemetry(force_refresh=force_bots))
    telemetry["relayer"] = get_relayer_public_status(force_refresh=force_relayer)
    return api_response(True, data=telemetry)


@app.route("/api/v1/market/bot-wallet/<address>", methods=["GET"])
def api_market_bot_wallet_detail(address):
    """Returns live on-chain balances and v2.0 specs for a specific protocol bot wallet."""
    addr_clean = str(address or "").strip().lower()
    if addr_clean not in BOT_WALLETS:
        return api_response(False, message="Bot wallet not found", code="NOT_FOUND", status=404)

    wants_refresh = request.args.get("refresh", "").lower() in ("1", "true")
    force = wants_refresh and _allow_telemetry_force_refresh(_bot_wallets_telemetry_cache.get("timestamp", 0.0))
    telemetry = get_live_bot_wallets_telemetry(force_refresh=force)
    for w in telemetry.get("wallets", []):
        if w["address"].lower() == addr_clean:
            return api_response(True, data=w)
    return api_response(False, message="Bot wallet not found", code="NOT_FOUND", status=404)


# ── Wallet Mnemonic Preview & Creation ───────────────────────
@app.route("/api/v1/wallet/mnemonic-preview", methods=["GET"])
def api_mnemonic_preview():
    """Disabled for strict non-custodial security (D2): mnemonics must be generated exclusively client-side."""
    return api_response(
        False,
        message="Server-side mnemonic generation is disabled. Generate BIP-39 phrases locally in the client wallet.",
        code="NON_CUSTODIAL_DISABLED",
        status=410,
    )


# ── Anti-Abuse Human Challenge (Adaptive API PoW + Cloudflare Turnstile Hook + 1-Bonus/IP/24h) ──
_HUMAN_CHALLENGE_LOCK = threading.Lock()
_USED_HUMAN_CHALLENGES: Dict[str, float] = {}
_WALLET_BONUS_IP_HISTORY: Dict[str, List[float]] = {}
_WALLET_CREATE_IP_HISTORY: Dict[str, List[float]] = {}


def _count_leading_zero_bits(digest: bytes) -> int:
    bits = 0
    for b in digest:
        if b == 0:
            bits += 8
        else:
            bits += 8 - b.bit_length()
            break
    return bits


def _sign_human_challenge(challenge_id: str, salt: str, difficulty_bits: int, expires_at: int, ip: str) -> str:
    norm_ip = _normalize_rate_limit_ip(ip)
    msg = f"LT_HUMAN_CHAL:{challenge_id}:{salt}:{difficulty_bits}:{expires_at}:{norm_ip}".encode("utf-8")
    return hmac.new(str(Config.SECRET_KEY).encode("utf-8"), msg, hashlib.sha256).hexdigest()


def _prune_ip_window(history: Dict[str, List[float]], ip: str, window_sec: float = 86400.0) -> List[float]:
    now = time.time()
    recent = [t for t in history.get(ip, []) if (now - t) < window_sec]
    if recent:
        history[ip] = recent
    else:
        history.pop(ip, None)
    return recent


def _verify_turnstile_token(token: str, ip: str) -> Tuple[bool, str]:
    secret = getattr(Config, "TURNSTILE_SECRET_KEY", "")
    if not secret:
        return True, ""
    if not token:
        return False, "Human verification (Cloudflare Turnstile) is required."
    try:
        payload = urllib.parse.urlencode({
            "secret": secret,
            "response": token,
            "remoteip": ip,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            res = json.loads(resp.read().decode("utf-8"))
        if res.get("success"):
            return True, ""
        return False, "Human verification failed. Please retry."
    except Exception as e:
        logger.warning(f"Turnstile verification error: {e}")
        return False, "Human verification service unavailable. Please retry."


def _verify_human_proof(data: dict, ip: str) -> Tuple[bool, str]:
    # 1. Optional Cloudflare Turnstile enforcement when TURNSTILE_SECRET_KEY is configured
    if getattr(Config, "TURNSTILE_SECRET_KEY", ""):
        ts_ok, ts_err = _verify_turnstile_token(str(data.get("cf_turnstile_token") or "").strip(), ip)
        if not ts_ok:
            return False, ts_err

    # 2. Mandatory single-use HMAC-signed Adaptive SHA-256 PoW Challenge (blocks direct API bots)
    chal = data.get("human_challenge")
    nonce_raw = data.get("human_nonce")
    if not isinstance(chal, dict) or nonce_raw is None:
        return False, "Human verification challenge required. Please create wallets via the official interface or solve /api/v1/auth/human-challenge."

    challenge_id = str(chal.get("challenge_id") or "").strip()
    salt = str(chal.get("salt") or "").strip()
    sig = str(chal.get("sig") or "").strip()
    try:
        difficulty_bits = int(chal.get("difficulty_bits", 0))
        expires_at = int(chal.get("expires_at", 0))
        nonce_str = str(nonce_raw).strip()
    except Exception:
        return False, "Malformed human verification challenge."

    now = int(time.time())
    if not challenge_id or not salt or not sig or difficulty_bits < 12 or difficulty_bits > 24:
        return False, "Invalid human verification challenge parameters."
    if now > expires_at:
        return False, "Human verification challenge expired. Please try again."

    expected_sig = _sign_human_challenge(challenge_id, salt, difficulty_bits, expires_at, ip)
    if not hmac.compare_digest(sig, expected_sig):
        return False, "Invalid human verification challenge signature or IP mismatch."

    from core.native_bridge import fast_verify_human_challenge_pow
    if not fast_verify_human_challenge_pow(f"{challenge_id}:{salt}", nonce_str, difficulty_bits):
        return False, "Human verification proof-of-work did not meet required difficulty."

    with _HUMAN_CHALLENGE_LOCK:
        _prune_bounded_dict(_USED_HUMAN_CHALLENGES, 50000, lambda exp: exp < now)
        prev_exp = _USED_HUMAN_CHALLENGES.get(challenge_id)
        if prev_exp is not None:
            if prev_exp >= now:
                return False, "Human verification challenge has already been used."
            _USED_HUMAN_CHALLENGES.pop(challenge_id, None)
        _USED_HUMAN_CHALLENGES[challenge_id] = float(expires_at)
    return True, ""


@app.route("/api/v1/auth/human-challenge", methods=["GET"])
def api_get_human_challenge():
    """Issues a single-use HMAC-signed adaptive PoW challenge for anti-bot wallet creation."""
    if not check_rate_limit("human_challenge", limit=30, window_seconds=60):
        return api_response(False, message="Too many verification challenge requests. Please wait.", status=429)
    ip = get_client_ip()
    norm_ip = _normalize_rate_limit_ip(ip)
    with _HUMAN_CHALLENGE_LOCK:
        recent_creates = len(_prune_ip_window(_WALLET_CREATE_IP_HISTORY, norm_ip, 86400.0))
    # Adaptive difficulty: effortless for normal humans (14 bits ~0.1s), progressively harder for rapid multi-account bursts
    if recent_creates < 2:
        diff_bits = 14
    elif recent_creates < 5:
        diff_bits = 17
    else:
        diff_bits = 19
    challenge_id = secrets.token_hex(12)
    salt = secrets.token_hex(16)
    expires_at = int(time.time()) + 180
    sig = _sign_human_challenge(challenge_id, salt, diff_bits, expires_at, ip)
    return api_response(True, data={
        "challenge_id": challenge_id,
        "salt": salt,
        "difficulty_bits": diff_bits,
        "expires_at": expires_at,
        "sig": sig,
        "turnstile_site_key": getattr(Config, "TURNSTILE_SITE_KEY", ""),
    })


@app.route("/api/v1/wallet/create", methods=["POST"])
def api_create_wallet():
    if not check_rate_limit("wallet_create_min", limit=5, window_seconds=60) or not check_rate_limit("wallet_create_hr", limit=20, window_seconds=3600):
        return api_response(False, message="Wallet creation rate limit reached. Please try again later.", status=429)

    data = get_json_object()
    ip = get_client_ip()

    # Enforce API-level human verification (blocks blind direct-API bot scripts)
    proof_ok, proof_err = _verify_human_proof(data, ip)
    if not proof_ok:
        logger.warning(f"[ANTI-BOT] Rejected /wallet/create from {ip}: {proof_err}")
        return api_response(False, message=proof_err, status=403)

    client_address = str(data.get("address", "") or "").strip()
    client_pubkey = str(data.get("public_key", "") or "").strip()
    provided_mnemonic = str(data.get("mnemonic", "") or "").strip()

    try:
        # Zero-Knowledge Non-Custodial Key Registration ONLY (secrets never leave browser/client device)
        if client_address and client_pubkey and not provided_mnemonic:
            if public_key_to_address(client_pubkey) != client_address:
                return api_response(False, message="Public key does not match wallet address.", status=400)

            # Anti-Sybil Welcome Bonus Cap: Atomically reserve IP/64 slot inside lock BEFORE register_wallet() (prevents TOCTOU & IPv6 rotation)
            max_bonus_24h = max(0, int(getattr(Config, "WELCOME_BONUS_MAX_PER_IP_24H", 1)))
            now_reserve = time.time()
            norm_ip = _normalize_rate_limit_ip(ip)
            cutoff_24h = now_reserve - 86400.0
            with _HUMAN_CHALLENGE_LOCK:
                _prune_bounded_dict(_WALLET_BONUS_IP_HISTORY, 20000, lambda arr: not arr or arr[-1] <= cutoff_24h)
                _prune_bounded_dict(_WALLET_CREATE_IP_HISTORY, 20000, lambda arr: not arr or arr[-1] <= cutoff_24h)
                bonus_recent = _prune_ip_window(_WALLET_BONUS_IP_HISTORY, norm_ip, 86400.0)
                allow_bonus = (len(bonus_recent) < max_bonus_24h) and (not _is_tor_exit_ip(ip))
                if allow_bonus:
                    _WALLET_BONUS_IP_HISTORY.setdefault(norm_ip, []).append(now_reserve)

            existed_before = client_address in blockchain.wallets
            bal_before = blockchain.get_balance(client_address)
            success, message = blockchain.register_wallet(client_address, client_pubkey, grant_welcome_bonus=allow_bonus)
            if success:
                bal_after = blockchain.get_balance(client_address)
                bonus_actually_granted = bool(allow_bonus and (not existed_before) and (bal_after > bal_before))
                with _HUMAN_CHALLENGE_LOCK:
                    _WALLET_CREATE_IP_HISTORY.setdefault(norm_ip, []).append(time.time())
                final_msg = message if bonus_actually_granted else (message if existed_before else "Wallet registered! Free 1.00 BCT welcome bonus is limited to 1 per IP every 24h to prevent abuse.")
                logger.info(f"Non-Custodial Account Registered: {client_address} (ip={norm_ip}, bonus={bonus_actually_granted})")
                return api_response(True, message=final_msg, data={
                    "address": client_address,
                    "public_key": client_pubkey,
                    "balance": bal_after,
                    "nonce": blockchain.get_account_nonce(client_address),
                    "welcome_bonus_granted": bonus_actually_granted,
                }, status=201)
            if allow_bonus:
                with _HUMAN_CHALLENGE_LOCK:
                    arr = _WALLET_BONUS_IP_HISTORY.get(norm_ip)
                    if arr and now_reserve in arr:
                        arr.remove(now_reserve)
            return api_response(False, message=message, status=400)

        # Custodial server-side key generation is strictly disabled for security (LT-SEC-01)
        return api_response(
            False,
            message="Server-side key generation is permanently disabled for security. All wallets must be generated client-side using non-custodial cryptography (address and public_key required).",
            status=400
        )
    except Exception as e:
        logger.error(f"Account creation exception: {e}")
        return api_response(False, message="An error occurred while creating wallet.", status=500)


# ── Wallet Import ────────────────────────────────────────────
@app.route("/api/v1/wallet/import", methods=["POST"])
def api_import_wallet():
    if not check_rate_limit("wallet_import", limit=15, window_seconds=60):
        return api_response(False, message="Too many import attempts. Please wait 1 minute.", status=429)

    data = get_json_object()
    client_address = normalize_bct_address(str(data.get("address", "") or "").strip())
    client_pubkey = str(data.get("public_key", "") or "").strip()
    mnemonic_phrase = str(data.get("mnemonic", "") or "").strip()
    private_key_hex = str(data.get("private_key", "") or "").strip()

    try:
        # Zero-Knowledge Client-Side Key Import (secrets stay in browser! Read-only for unknown addresses)
        if client_address and client_pubkey and not mnemonic_phrase and not private_key_hex:
            if public_key_to_address(client_pubkey) != client_address:
                return api_response(False, message="Public key does not match wallet address.", status=400)
            if blockchain.is_wallet_burned(client_address):
                return api_response(False, message="This wallet has been permanently burned and closed on-chain.", status=403)
            # Read-only verification: do NOT mutate state or bloat wallets table for unknown addresses
            return api_response(True, message="Wallet successfully verified and connected!", data={
                "address": client_address,
                "public_key": client_pubkey,
                "balance": blockchain.get_balance(client_address),
                "nonce": blockchain.get_account_nonce(client_address),
                "exists": client_address in blockchain.wallets,
            })

        # Direct transmission of credentials over network is strictly rejected
        return api_response(
            False,
            message="Direct transmission of private keys or recovery mnemonics to the server is disabled for security. Wallets must be restored client-side on your device (address and public_key required).",
            status=400
        )
    except Exception as e:
        logger.warning(f"Wallet restoration failed: {e}")
        return api_response(False, message="Wallet could not be registered.", status=400)


# ── Balance ──────────────────────────────────────────────────
@app.route("/api/v1/balance/<address>", methods=["GET"])
def api_balance(address):
    clean_addr = normalize_bct_address(address)
    if not is_valid_bct_address(clean_addr):
        return api_response(False, message="Invalid address syntax", status=400)

    try:
        snapshot = blockchain.get_balance_snapshot(clean_addr)
    except RuntimeError:
        logger.exception("Unable to refresh balance")
        return api_response(False, message="Balance temporarily unavailable.", status=503)
    return api_response(True, data=snapshot)


@app.route("/api/v1/wallet/burn", methods=["POST"])
def api_wallet_burn():
    """
    Permanently and irreversibly burns/closes a wallet on-chain.
    Absorbs remaining liquid BCT balance back to protocol reserve and permanently
    locks out all future transactions/signatures from or to this address.
    """
    if not check_rate_limit("wallet_burn", limit=5, window_seconds=60):
        return api_response(False, message="Too many wallet burn requests. Please wait.", status=429)

    data = get_json_object()
    address = str(data.get("address") or "").strip()
    if not address:
        return api_response(False, message="Field 'address' is required.", status=400)

    canonical = f"WALLET_BURN:{address}:PERMANENT_IRREVERSIBLE_DESTROY"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, address, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.burn_wallet(
        address=address,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.warning(f"WALLET PERMANENTLY BURNED ON-CHAIN: {address} (absorbed {result.get('absorbed_amount', 0)} BCT)")
    return api_response(True, message=message, data=result, status=200)


# ── Wire Transfer (Cryptographically Verified) ───────────────
@app.route("/api/v1/transaction", methods=["POST"])
def api_transaction():
    if not check_rate_limit("tx_submit", limit=30, window_seconds=60):
        return api_response(False, message="Too many transfer requests. Please wait a moment.", status=429)

    data = get_json_object()
    sender = str(data.get("sender", "") or "").strip()
    receiver = str(data.get("receiver", "") or "").strip()
    amount_raw = data.get("amount")

    if not sender or not receiver or amount_raw is None:
        return api_response(False, message="Missing required fields: sender, receiver, amount", status=400)

    # BNS Handle Auto-Resolution (.bct domain support)
    raw_receiver = receiver
    if receiver.lower().endswith(".bct"):
        bns_res = blockchain.bns_lookup(receiver)
        if bns_res and bns_res.get("owner"):
            receiver = bns_res["owner"]
            logger.info(f"BNS Resolved: '{raw_receiver}' -> {receiver}")
        else:
            return api_response(False, message=f"BNS handle '{raw_receiver}' is not registered or cannot be resolved.", status=404)

    amount = safe_float(amount_raw)
    if amount is None or amount <= 0:
        return api_response(False, message="A valid and positive amount must be entered.", status=400)

    if amount < Config.MIN_TRANSACTION:
        return api_response(False, message=f"Minimum Layer-1 transfer limit is {Config.MIN_TRANSACTION:g} BCT (temporary anti-spam limit; will be adjusted in the future).", status=400)

    if amount > Config.MAX_TRANSACTION:
        return api_response(False, message=f"Maximum single transfer limit is {Config.MAX_TRANSACTION:,.0f} BCT.", status=400)

    amount = round(amount, 8)
    amt_str_trim = f"{amount:.8f}".rstrip("0").rstrip(".") or "0"
    norm_receiver = normalize_bct_address(receiver)
    is_bridge_vault_tx = (norm_receiver == BRIDGE_VAULT_ADDRESS)

    raw_evm = str(data.get("evm_address", "") or "").strip()
    clean_evm = ""
    if raw_evm:
        if not EVM_ADDRESS_RE.match(raw_evm):
            return api_response(False, message="Invalid EVM destination address (0x + 40 hex chars required).", status=400)
        clean_evm = raw_evm.lower()
        if is_bridge_vault_tx and clean_evm in (
            "0x0000000000000000000000000000000000000000",
            str(WBCT_OFFICIAL_CONTRACT or "").strip().lower(),
        ):
            return api_response(
                False,
                message="Invalid EVM destination address (zero address or wBCT token contract not allowed).",
                status=400,
            )

    base_variants = [
        f"TX:{Config.NETWORK_NAME}:{sender}:{receiver}:{amt_str_trim}",
        f"TX:{Config.NETWORK_NAME}:{sender}:{receiver}:{amount}",
        f"TX:{Config.NETWORK_NAME}:{sender}:{receiver}:{amount:.8f}",
        f"{sender}{receiver}{amount}",
        f"{sender}{receiver}{amt_str_trim}",
        f"{sender}{receiver}{amount:.8f}",
        f"{sender}{receiver}{amount_raw}",
    ]
    if clean_evm:
        # v2.37.0: an EVM destination is only valid on a bridge-vault lock, and ONLY signature variants that
        # commit to the EVM address are accepted (base variants would leave the destination unauthenticated).
        if not is_bridge_vault_tx:
            return api_response(
                False,
                message="evm_address is only allowed on transfers to the official Bridge Vault.",
                status=400,
            )
        evm_variants = []
        for evm_tag in dict.fromkeys([clean_evm, raw_evm]):
            for v in base_variants:
                evm_variants.append(f"{v}:{evm_tag}")
        canonical_variants = list(dict.fromkeys(evm_variants))
    else:
        canonical_variants = list(dict.fromkeys(base_variants))
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, sender, canonical_variants, require_nonce=True
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(sender, "transfer")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    tx_kwargs = {
        "sender": sender,
        "receiver": receiver,
        "amount": amount,
        "signature": signature,
        "public_key": pub_key,
        "signed_payload": signed_payload,
    }
    if clean_evm and is_bridge_vault_tx:
        try:
            sig_params = inspect.signature(blockchain.create_transaction).parameters
            if "extra_data" in sig_params or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig_params.values()
            ):
                tx_kwargs["extra_data"] = {"evm_address": clean_evm}
        except (ValueError, TypeError):
            pass

    try:
        success, message, tx_info = blockchain.create_transaction(**tx_kwargs)
    except TypeError:
        tx_kwargs.pop("extra_data", None)
        success, message, tx_info = blockchain.create_transaction(**tx_kwargs)

    if success:
        is_mempool_tx = (tx_info or {}).get("status") == "mempool"
        logger.info(f"Transaction {'Broadcast (Mempool)' if is_mempool_tx else 'Confirmed'}: {tx_info['tx_hash'][:16]} {sender[:8]}->{receiver[:8]} {amount} BCT")
        if push_service and receiver:
            try:
                push_service.send_push_to_wallet(
                    receiver,
                    title=(f"⏳ +{amount:.4f} BCT Incoming Transfer (Pending)" if is_mempool_tx else f"🎉 +{amount:.4f} BCT Received!"),
                    body=(f"Transfer from {sender[:8]}... entered the mempool, awaiting block confirmation." if is_mempool_tx else f"Transfer from {sender[:8]}... has been confirmed in your wallet."),
                    url="/#cuzdanim",
                    category="transfer"
                )
            except Exception as _p_err:
                logger.debug(f"Push dispatch error: {_p_err}")
        return api_response(True, message=message, data=tx_info, status=201)

    logger.warning(f"Transaction Declined: {message}")
    return api_response(False, message=message, status=400)


# ── Universal Explorer Endpoints ─────────────────────────────
def _explorer_account_role(addr: str) -> Tuple[str, bool]:
    """Return human-readable role label and system-vault flag for an address."""
    from core.blockchain import BURN_ADDRESS, LOST_KEY_TEST_WALLETS
    if addr == BURN_ADDRESS:
        return "Protocol Burn Vault", True
    if addr in (TREASURY_ADDRESS, "GENESIS_VAULT"):
        return "Genesis Treasury Vault", True
    if addr == BRIDGE_VAULT_ADDRESS:
        return "W-BCT Bridge Lock Vault", True
    if addr == VALIDATOR_STAKE_VAULT_ADDRESS:
        return "PoS Validator Stake Vault", True
    if addr in LOST_KEY_TEST_WALLETS:
        return "Burned Test Wallet", True
    return "On-Chain Account", False


def _build_explorer_account_summary(addr: str, primary_handle: str = "", preloaded_history: list = None) -> dict:
    """Build normalized account summary object for strict Explorer search results."""
    bal = blockchain.get_balance(addr)
    pct = round((bal / TOTAL_SUPPLY * 100), 4) if TOTAL_SUPPLY > 0 else 0.0
    history = preloaded_history if preloaded_history is not None else blockchain.get_wallet_transactions(addr)
    with blockchain.lock:
        blockchain._load_state()
        blockchain._ensure_ledger_index()
        all_handles = [h for h, rec in blockchain.bns_records.items() if rec.get("owner") == addr]
        rev = blockchain.bns_reverse.get(addr, "")
        indexed_tx_cnt = int(blockchain._tx_counts_map.get(addr, 0) or 0)
    handle = primary_handle or rev or (all_handles[0] if all_handles else "")
    tx_count = max(len(history), indexed_tx_cnt)
    role, is_system_vault = _explorer_account_role(addr)
    return {
        "address": addr,
        "handle": handle,
        "all_handles": all_handles,
        "balance": bal,
        "supply_pct": pct,
        "transaction_count": tx_count,
        "role": role,
        "is_system_vault": is_system_vault,
    }


def _build_explorer_account_summaries_batch(
    addrs: List[str],
    handles_by_addr: Optional[Dict[str, str]] = None,
    histories_by_addr: Optional[Dict[str, list]] = None,
) -> List[dict]:
    """Batch-build normalized account summaries under a single blockchain.lock acquisition."""
    if not addrs:
        return []
    handles_by_addr = handles_by_addr or {}
    histories_by_addr = histories_by_addr or {}
    addr_set = set(addrs)
    all_handles_map: Dict[str, List[str]] = {a: [] for a in addr_set}
    rev_map: Dict[str, str] = {}
    indexed_tx_cnt_map: Dict[str, int] = {}
    balances_map: Dict[str, float] = {}

    with blockchain.lock:
        blockchain._load_state()
        blockchain._ensure_ledger_index()
        for h, rec in blockchain.bns_records.items():
            owner = rec.get("owner")
            if owner in addr_set:
                all_handles_map[owner].append(h)
        for a in addr_set:
            rev_map[a] = blockchain.bns_reverse.get(a, "")
            indexed_tx_cnt_map[a] = int(blockchain._tx_counts_map.get(a, 0) or 0)

    for a in addr_set:
        balances_map[a] = blockchain.get_balance(a)

    results = []
    for addr in addrs:
        bal = balances_map.get(addr, 0.0)
        pct = round((bal / TOTAL_SUPPLY * 100), 4) if TOTAL_SUPPLY > 0 else 0.0
        history = histories_by_addr.get(addr)
        if history is None:
            history = blockchain.get_wallet_transactions(addr)
        all_handles = all_handles_map.get(addr, [])
        rev = rev_map.get(addr, "")
        handle = handles_by_addr.get(addr, "") or rev or (all_handles[0] if all_handles else "")
        tx_count = max(len(history), indexed_tx_cnt_map.get(addr, 0))
        role, is_system_vault = _explorer_account_role(addr)
        results.append({
            "address": addr,
            "handle": handle,
            "all_handles": all_handles,
            "balance": bal,
            "supply_pct": pct,
            "transaction_count": tx_count,
            "role": role,
            "is_system_vault": is_system_vault,
        })
    return results


def _block_summary_from_obj(blk, match_reason: str = "") -> dict:
    """Build compact block metadata dict for Explorer search result listings."""
    return {
        "index": blk.index,
        "version": blk.version,
        "hash": blk.hash,
        "previous_hash": blk.previous_hash,
        "merkle_root": blk.merkle_root,
        "timestamp": blk.timestamp,
        "nonce": blk.nonce,
        "miner": blk.miner,
        "attestations_count": getattr(blk, "attestations_count", 0),
        "finalized": getattr(blk, "finalized", False),
        "transaction_count": len(blk.transactions),
        "match_reason": match_reason,
    }


def _collect_blocks_for_addresses_and_txs(target_addrs: set, txs: list, limit: int = 50) -> Tuple[list, int]:
    """Collect distinct blocks that were mined by target_addrs or contain matched transactions."""
    reasons_by_idx: Dict[int, Set[str]] = {}
    for tx in txs:
        bidx = tx.get("block_index")
        if bidx is not None:
            reasons_by_idx.setdefault(int(bidx), set()).add("tx")

    used_sqlite_miner_query = False
    if target_addrs:
        storage = blockchain._get_storage() if hasattr(blockchain, "_get_storage") else None
        if storage is not None:
            try:
                addr_list = list(target_addrs)
                placeholders = ",".join("?" for _ in addr_list)
                conn = storage._connect()
                rows = conn.execute(
                    f"SELECT block_index FROM blocks WHERE miner IN ({placeholders})",
                    addr_list,
                ).fetchall()
                for row in rows:
                    reasons_by_idx.setdefault(int(row[0]), set()).add("mined")
                used_sqlite_miner_query = True
            except Exception:
                used_sqlite_miner_query = False

    with blockchain.lock:
        blockchain._load_state()
        chain_len = len(blockchain.chain)
        if target_addrs and not used_sqlite_miner_query:
            for blk in blockchain.chain:
                if blk.miner in target_addrs:
                    reasons_by_idx.setdefault(blk.index, set()).add("mined")

        sorted_indices = sorted((i for i in reasons_by_idx.keys() if 0 <= i < chain_len), reverse=True)
        total_count = len(sorted_indices)
        summaries = []
        for idx in sorted_indices[:limit]:
            blk = blockchain.chain[idx]
            reasons = sorted(reasons_by_idx[idx])
            summaries.append(_block_summary_from_obj(blk, match_reason="+".join(reasons)))
    return summaries, total_count


@app.route("/api/v1/explorer/search", methods=["GET"])
def api_explorer_search():
    """Universal search across Blocks, Transactions, BNS Handles, and Addresses."""
    if not check_rate_limit("explorer_search", limit=45, window_seconds=60):
        return api_response(False, message="Too many search requests. Please wait.", status=429)
    q = request.args.get("q", "").strip()[:128]
    if not q:
        return api_response(False, message="Search query cannot be empty", status=400)

    q_clean = q.lstrip("#").lstrip("@").strip()

    # 1. Exact Block lookup (index or full hash)
    block = blockchain.get_block_by_index_or_hash(q) or (blockchain.get_block_by_index_or_hash(q_clean) if q_clean else None)
    if block:
        b_txs = []
        participant_addrs = []
        seen_addrs = set()
        if block.get("miner") and is_valid_bct_address(block["miner"]):
            seen_addrs.add(block["miner"])
            participant_addrs.append(block["miner"])
        for raw_tx in block.get("transactions", []):
            tx_copy = dict(raw_tx)
            tx_copy["block_index"] = block.get("index")
            tx_copy["block_hash"] = block.get("hash")
            tx_copy["status"] = "confirmed"
            b_txs.append(tx_copy)
            for key in ("sender", "receiver", "recipient"):
                cand = tx_copy.get(key)
                if cand and is_valid_bct_address(cand) and cand not in seen_addrs and len(participant_addrs) < 15:
                    seen_addrs.add(cand)
                    participant_addrs.append(cand)
        matched_accounts = _build_explorer_account_summaries_batch(participant_addrs)
        return api_response(True, data={
            "type": "block",
            "query": q,
            "result": block,
            "matched_accounts": matched_accounts,
            "matched_transactions": b_txs,
            "matched_blocks": [block],
            "total_tx_count": len(b_txs),
            "total_block_count": 1,
        })

    # 2. Exact Transaction lookup (or >=8 char hex tx hash prefix)
    tx = blockchain.get_tx_by_hash(q) or (blockchain.get_tx_by_hash(q_clean) if q_clean else None)
    if tx:
        related_addrs = []
        seen = set()
        for key in ("sender", "receiver", "recipient"):
            cand = tx.get(key)
            if cand and is_valid_bct_address(cand) and cand not in seen:
                seen.add(cand)
                related_addrs.append(cand)
        matched_accounts = _build_explorer_account_summaries_batch(related_addrs)
        matched_blocks = []
        if tx.get("block_index") is not None:
            blk = blockchain.get_block_by_index_or_hash(str(tx["block_index"]))
            if blk:
                matched_blocks.append(blk)
        return api_response(True, data={
            "type": "transaction",
            "query": q,
            "result": tx,
            "matched_accounts": matched_accounts,
            "matched_transactions": [tx],
            "matched_blocks": matched_blocks,
            "total_tx_count": 1,
            "total_block_count": len(matched_blocks),
        })

    # 3. BNS handle lookup (exact `@satoshi` / `satoshi.bct`)
    clean_handle = (q_clean or q).lower()
    bns_cand = clean_handle if clean_handle.endswith(".bct") else f"{clean_handle}.bct"
    resolved_addr = ""
    matched_bns = ""
    with blockchain.lock:
        blockchain._load_state()
        if bns_cand in blockchain.bns_records:
            cand_owner = blockchain.bns_records[bns_cand].get("owner", "")
            if cand_owner and is_valid_bct_address(cand_owner):
                resolved_addr = cand_owner
                matched_bns = bns_cand

    candidate_addr = q_clean if is_valid_bct_address(q_clean) else (q if is_valid_bct_address(q) else "")
    if not resolved_addr and candidate_addr:
        # Preserve canonical stored casing if found in ledger/wallets, else trimmed input
        resolved_addr = candidate_addr
        with blockchain.lock:
            blockchain._load_state()
            cand_low = candidate_addr.lower()
            for known in list(blockchain.wallets.keys()) + list(blockchain.bns_reverse.keys()):
                if known.lower() == cand_low:
                    resolved_addr = known
                    break

    if resolved_addr:
        history = blockchain.get_wallet_transactions(resolved_addr)
        acct = _build_explorer_account_summary(resolved_addr, primary_handle=matched_bns, preloaded_history=history)
        blocks_list, total_blocks = _collect_blocks_for_addresses_and_txs({resolved_addr}, history, limit=50)
        return api_response(True, data={
            "type": "address",
            "query": q,
            "result": {
                "address": acct["address"],
                "handle": acct["handle"],
                "all_handles": acct["all_handles"],
                "balance": acct["balance"],
                "supply_pct": acct["supply_pct"],
                "role": acct["role"],
                "transaction_count": acct["transaction_count"],
                "transactions": history[:100],
            },
            "matched_accounts": [acct],
            "matched_transactions": history[:100],
            "matched_blocks": blocks_list,
            "total_tx_count": acct["transaction_count"],
            "total_block_count": total_blocks,
        })

    # 4. Partial BNS handle substring or BCT address prefix match
    q_low = (q_clean or q).lower()
    matched_addr_handles: Dict[str, str] = {}
    with blockchain.lock:
        blockchain._load_state()
        if len(clean_handle) >= 2 and not q_low.startswith("bct"):
            for h_name, rec in blockchain.bns_records.items():
                if clean_handle in h_name.lower():
                    owner = rec.get("owner", "")
                    if owner and is_valid_bct_address(owner) and owner not in matched_addr_handles:
                        matched_addr_handles[owner] = h_name
                        if len(matched_addr_handles) >= 12:
                            break
        elif q_low.startswith("bct") and len(q_low) >= 7:
            blockchain._ensure_ledger_index()
            cand_pool = set(blockchain.wallets.keys()) | set(blockchain.bns_reverse.keys()) | set(blockchain._tx_counts_map.keys())
            for cand in cand_pool:
                if cand.lower().startswith(q_low) and is_valid_bct_address(cand):
                    matched_addr_handles[cand] = blockchain.bns_reverse.get(cand, "")
                    if len(matched_addr_handles) >= 12:
                        break

    if matched_addr_handles:
        ordered_addrs = list(matched_addr_handles.keys())
        histories_by_addr: Dict[str, list] = {}
        combined_txs = []
        seen_hashes = set()
        for idx, m_addr in enumerate(ordered_addrs):
            h_list = blockchain.get_wallet_transactions(m_addr)
            histories_by_addr[m_addr] = h_list
            if idx < 5:
                for t in h_list[:40]:
                    th = t.get("tx_hash") or t.get("hash") or ""
                    if th and th in seen_hashes:
                        continue
                    if th:
                        seen_hashes.add(th)
                    combined_txs.append(t)
        accounts = _build_explorer_account_summaries_batch(
            ordered_addrs,
            handles_by_addr=matched_addr_handles,
            histories_by_addr=histories_by_addr,
        )
        combined_txs.sort(key=lambda t: float(t.get("timestamp") or 0), reverse=True)
        blocks_list, total_blocks = _collect_blocks_for_addresses_and_txs(set(ordered_addrs), combined_txs, limit=40)
        primary = accounts[0]
        primary_history = histories_by_addr.get(primary["address"], [])
        return api_response(True, data={
            "type": "address",
            "query": q,
            "result": {
                "address": primary["address"],
                "handle": primary["handle"],
                "all_handles": primary["all_handles"],
                "balance": primary["balance"],
                "supply_pct": primary["supply_pct"],
                "role": primary["role"],
                "transaction_count": primary["transaction_count"],
                "transactions": primary_history[:100],
            },
            "matched_accounts": accounts,
            "matched_transactions": combined_txs[:100],
            "matched_blocks": blocks_list,
            "total_tx_count": len(combined_txs),
            "total_block_count": total_blocks,
        })

    # 5. Partial hex Transaction Hash prefix (>= 8 hex chars)
    if len(q) >= 8 and all(c in "0123456789abcdefABCDEF" for c in q):
        prefix_matches = []
        prefix_addrs = []
        seen_pa = set()
        prefix_blocks = {}
        with blockchain.lock:
            blockchain._load_state()
            for pending in reversed(blockchain.pending_transactions):
                if pending.hash().lower().startswith(q_low):
                    td = pending.to_dict()
                    td["block_index"] = None
                    td["block_hash"] = "MEMPOOL"
                    td["status"] = "mempool"
                    prefix_matches.append(td)
                    if len(prefix_matches) >= 20:
                        break

        if len(prefix_matches) < 20:
            needed = 20 - len(prefix_matches)
            sqlite_rows = None
            storage = blockchain._get_storage() if hasattr(blockchain, "_get_storage") else None
            if storage is not None:
                try:
                    upper_bound = q_low[:-1] + chr(ord(q_low[-1]) + 1)
                    conn = storage._connect()
                    sqlite_rows = conn.execute(
                        "SELECT tx_hash, block_index FROM tx_lookup WHERE tx_hash >= ? AND tx_hash < ? ORDER BY block_index DESC LIMIT ?",
                        (q_low, upper_bound, needed),
                    ).fetchall()
                except Exception:
                    sqlite_rows = None

            with blockchain.lock:
                blockchain._load_state()
                chain_len = len(blockchain.chain)
                if sqlite_rows is not None:
                    for row in sqlite_rows:
                        txh_match = str(row[0]).lower()
                        b_idx = int(row[1])
                        if 0 <= b_idx < chain_len:
                            blk = blockchain.chain[b_idx]
                            for btx in blk.transactions:
                                if btx.hash().lower() == txh_match:
                                    td = btx.to_dict()
                                    td["block_index"] = blk.index
                                    td["block_hash"] = blk.hash
                                    td["status"] = "confirmed"
                                    prefix_matches.append(td)
                                    prefix_blocks[blk.index] = _block_summary_from_obj(blk, match_reason="tx")
                                    break
                else:
                    scanned_blocks = 0
                    for blk in reversed(blockchain.chain):
                        scanned_blocks += 1
                        if scanned_blocks > 2000:
                            break
                        for btx in blk.transactions:
                            if btx.hash().lower().startswith(q_low):
                                td = btx.to_dict()
                                td["block_index"] = blk.index
                                td["block_hash"] = blk.hash
                                td["status"] = "confirmed"
                                prefix_matches.append(td)
                                prefix_blocks[blk.index] = _block_summary_from_obj(blk, match_reason="tx")
                                if len(prefix_matches) >= 20:
                                    break
                        if len(prefix_matches) >= 20:
                            break
        if prefix_matches:
            for mtx in prefix_matches:
                for k in ("sender", "receiver", "recipient"):
                    c_addr = mtx.get(k)
                    if c_addr and is_valid_bct_address(c_addr) and c_addr not in seen_pa and len(prefix_addrs) < 15:
                        seen_pa.add(c_addr)
                        prefix_addrs.append(c_addr)
            matched_accounts = _build_explorer_account_summaries_batch(prefix_addrs)
            sorted_blks = [prefix_blocks[idx] for idx in sorted(prefix_blocks.keys(), reverse=True)]
            return api_response(True, data={
                "type": "transaction",
                "query": q,
                "result": prefix_matches[0],
                "matched_accounts": matched_accounts,
                "matched_transactions": prefix_matches,
                "matched_blocks": sorted_blks,
                "total_tx_count": len(prefix_matches),
                "total_block_count": len(sorted_blks),
            })

    return api_response(False, message="No block, transaction, or wallet found matching search criteria.", status=404)


@app.route("/api/v1/explorer/block/<query>", methods=["GET"])
def api_explorer_block(query):
    clean_q = (query or "").strip()[:128]
    block = blockchain.get_block_by_index_or_hash(clean_q)
    if block:
        node_meta = None
        miner_addr = block.get("miner", "")
        is_slashed = miner_addr in blockchain.slashed_validators
        block["miner_is_slashed"] = is_slashed
        if is_slashed:
            node_meta = {
                "node_id": "slashed-malicious-actor",
                "name": f"⛔ Slashed Miner ({miner_addr[:10]}...{miner_addr[-4:]})",
                "location": "Expelled from Network (Slashed)",
                "role": "Slashed Validator (Protocol Violation / Equivocation)",
                "version": "Slashed",
                "status": "slashed",
                "is_slashed": True
            }
        else:
            with blockchain.lock:
                nodes_snap = list(blockchain.nodes.values())
            for n in nodes_snap:
                if miner_addr and (n.get("miner_address") == miner_addr or n.get("endpoint") == miner_addr or n.get("node_id") == miner_addr):
                    node_meta = {
                        "node_id": n.get("node_id"),
                        "name": n.get("name"),
                        "location": n.get("location"),
                        "role": n.get("role"),
                        "version": n.get("version"),
                        "status": n.get("status", "online"),
                        "is_slashed": False
                    }
                    break
            if not node_meta:
                if miner_addr in ("Genesis-Validator", "GENESIS", ""):
                    node_meta = {
                        "node_id": "node-stockholm-validator-01",
                        "name": "LockTrace Genesis Validator #1",
                        "location": "Stockholm, Sweden (Oracle Cloud)",
                        "role": "Core PoW Archival Validator",
                        "version": Config.PROTOCOL_VERSION,
                        "status": "online",
                        "is_slashed": False
                    }
                else:
                    node_meta = {
                        "node_id": "community-miner",
                        "name": f"Topluluk Madencisi ({miner_addr[:10]}...{miner_addr[-4:]})",
                        "location": "Community PoW",
                        "role": "Community Miner",
                        "version": Config.PROTOCOL_VERSION,
                        "status": "unknown",
                        "is_slashed": False
                    }
        block["validator_node"] = node_meta
        resp, status = api_response(True, data=block)
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp, status
    return api_response(False, message="Block not found", status=404)


@app.route("/api/v1/nodes/download", methods=["GET"])
@app.route("/node_runner.py", methods=["GET"])
def api_download_node():
    """Serves the node_runner.py daemon for direct download via curl/wget/browser."""
    script_path = os.path.join(os.path.dirname(__file__), "node_runner.py")
    if os.path.exists(script_path):
        return send_file(script_path, mimetype="text/x-python", as_attachment=False)
    return api_response(False, message="Node runner script not found", status=404)


@app.route("/api/v1/explorer/tx/<tx_hash>", methods=["GET"])
def api_explorer_tx(tx_hash):
    tx = blockchain.get_tx_by_hash((tx_hash or "").strip()[:128])
    if tx:
        resp, status = api_response(True, data=tx)
        if str(tx.get("status", "")).lower() == "confirmed" and tx.get("block_index") is not None:
            resp.headers["Cache-Control"] = "public, max-age=300"
        return resp, status
    return api_response(False, message="Transaction not found", status=404)


@app.route("/api/v1/explorer/merkle-proof/<tx_hash>", methods=["GET"])
def api_explorer_merkle_proof(tx_hash):
    """Generates and cryptographically verifies SPV Merkle proof for a confirmed transaction."""
    proof_data = blockchain.get_merkle_proof((tx_hash or "").strip()[:128])
    if proof_data:
        return api_response(True, data=proof_data)
    return api_response(False, message="Transaction or Merkle proof not found.", status=404)


@app.route("/api/v1/explorer/holders", methods=["GET"])
@app.route("/api/v1/holders", methods=["GET"])
def api_explorer_holders():
    """Returns paginated rich list of all accounts holding native BCT."""
    if not check_rate_limit("explorer_holders", limit=45, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait.", status=429)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    limit = safe_int(request.args.get("limit", 10), default=10, min_val=1, max_val=50)
    data = blockchain.get_holders(page=page, limit=limit)
    return api_response(True, data=data)


@app.route("/api/v1/transactions/latest", methods=["GET"])
@app.route("/api/v1/transactions", methods=["GET"])
def api_latest_transactions():
    limit = safe_int(request.args.get("limit", 10), default=10, min_val=1, max_val=100)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    page_txs, total = blockchain.get_paginated_transactions(page=page, limit=limit)
    total_pages = max(1, (total + limit - 1) // limit)
    page = min(page, total_pages)
    return api_response(True, data={
        "transactions": page_txs,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1
    })


_account_archive = AccountArchive()


@app.route("/api/v1/archive/<address>", methods=["GET"])
def api_account_archive(address):
    if not check_rate_limit("account_archive", limit=30, window_seconds=60):
        return api_response(False, message="Archive request limit exceeded.", status=429)
    kind = request.args.get("kind", "balances")
    if kind not in ("balances", "unlocks") or not is_valid_bct_address(address):
        return api_response(False, message="Invalid account or archive category.", status=400)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    try:
        data = _account_archive.page(blockchain, normalize_bct_address(address), kind, page, 50,
                                     request.args.get("tip", ""))
    except ValueError:
        return api_response(False, message="Full archive unavailable or changed. Reload the history.", status=409)
    return api_response(True, data=data)


@app.route("/api/v1/transactions/<address>", methods=["GET"])
def api_wallet_transactions(address):
    clean = address.strip()
    if clean.lower() == "latest":
        return api_latest_transactions()
    if not is_valid_bct_address(clean):
        return api_response(False, message="Invalid address syntax", status=400)
    txs = blockchain.get_wallet_transactions(clean)
    total = len(txs)
    limit = safe_int(request.args.get("limit", 100), default=100, min_val=1, max_val=500)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    start_idx = (page - 1) * limit
    page_txs = txs[start_idx:start_idx + limit]
    return api_response(True, data={
        "transactions": page_txs,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": max(1, (total + limit - 1) // limit),
        "address": clean
    })


@app.route("/api/v1/blocks/latest", methods=["GET"])
@app.route("/api/v1/blocks", methods=["GET"])
def api_latest_blocks():
    count_param = request.args.get("count")
    limit_param = request.args.get("limit")
    limit_val = count_param if count_param is not None and limit_param is None else (limit_param or 10)
    limit = safe_int(limit_val, default=10, min_val=1, max_val=100)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)

    with blockchain.lock:
        blockchain._load_state()
        total_blocks = len(blockchain.chain)
        total_pages = max(1, (total_blocks + limit - 1) // limit)
        page = min(page, total_pages)
        start_idx = (page - 1) * limit
        end_idx = start_idx + limit
        # Slice backwards in O(limit) without copying the full chain
        slice_end = max(0, total_blocks - start_idx)
        slice_start = max(0, total_blocks - end_idx)
        page_blocks = []
        for b in reversed(blockchain.chain[slice_start:slice_end]):
            bd = b.to_dict()
            bd["miner_is_slashed"] = bool(b.miner and b.miner in blockchain.slashed_validators)
            page_blocks.append(bd)

    return api_response(True, data={
        "blocks": page_blocks,
        "total": total_blocks,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1
    })


@app.route("/api/v1/chain/range", methods=["GET"])
def api_chain_range():
    """Incremental archival chain sync endpoint for decentralized peer nodes."""
    if not check_rate_limit("chain_range", limit=120, window_seconds=60):
        return api_response(False, message="Chain range sync rate limit exceeded.", status=429)
    start = safe_int(request.args.get("start", 0), default=0, min_val=0)
    limit = safe_int(request.args.get("limit", 100), default=100, min_val=1, max_val=200)
    return api_response(True, data=blockchain.get_chain_range(start=start, limit=limit))


@app.route("/api/v1/snapshot/latest", methods=["GET"])
def api_get_latest_snapshot():
    """
    v2.7.0 Decentralized State Snapshot Sync endpoint.
    Returns a cryptographically audited state root over sorted balances, nonces, and BNS domains.
    Allows new nodes to fast-sync their ledger in seconds and verify only the latest 1,000 blocks.
    """
    # AUD17-02: Enforce rate limit to prevent heavy state snapshot serialization DoS
    if not check_rate_limit("snapshot_latest", limit=10, window_seconds=60):
        return api_response(False, message="Snapshot rate limit exceeded. Please wait.", status=429)
    snapshot = blockchain.get_state_snapshot()
    return api_response(True, message="Verified state snapshot ready.", data=snapshot)


@app.route("/p2p/gossip/compact_block", methods=["POST"])
def api_p2p_gossip_compact_block():
    """
    v2.6.0 P2P Compact Block Relay endpoint.
    Accepts compact block header + prefilled coinbase and short IDs, reconstructing
    the full block from local mempool without transmitting redundant transaction bytes.
    """
    if not check_rate_limit("p2p_compact_gossip", limit=60, window_seconds=60):
        return api_response(False, message="Compact block gossip rate limit exceeded.", status=429)

    payload = get_json_object()
    compact_data = payload.get("compact_block") or {}
    header = compact_data.get("header") or {}

    if not header or "hash" not in header or "merkle_root" not in header:
        return api_response(False, message="Malformed compact block header.", status=400)

    # Reconstruct from local pending mempool
    ok, msg, reconstructed_block, missing = blockchain.reconstruct_compact_block(compact_data)
    if not ok:
        if missing:
            return api_response(False, message="Missing transactions for compact block.", data={"missing_indices": missing, "header_hash": header.get("hash")}, status=206)
        return api_response(False, message=msg, status=400)

    # AUD17-04: Forward miner public_key and signature from gossip payload (or header) to consensus engine
    miner_pub = str(payload.get("public_key", "") or header.get("public_key", "") or "").strip()
    miner_sig = str(payload.get("signature", "") or header.get("signature", "") or "").strip()
    reported_hr = safe_float(payload.get("hashrate_hs", 0.0), default=0.0) or 0.0

    # Submit reconstructed block to consensus engine
    submit_ok, submit_msg, receipt = blockchain.submit_mined_block(
        block_data=reconstructed_block,
        node_id=str(payload.get("node_id", "") or "P2P-Peer"),
        public_key=miner_pub,
        signature=miner_sig,
        reported_hashrate=reported_hr
    )
    if not submit_ok:
        return api_response(False, message=submit_msg, data=receipt, status=400)

    return api_response(True, message="Compact block reconstructed and sealed.", data=receipt, status=201)


@app.route("/p2p/getblocktxn", methods=["POST"])
def api_p2p_getblocktxn():
    """
    v2.6.0 Compact Block transaction responder.
    Supplies the exact missing transactions requested by a peer node to complete block assembly.
    """
    # AUD17-01: Rate limit, bound indices count (<= 200), deduplicate, and safely parse integers
    if not check_rate_limit("p2p_getblocktxn", limit=60, window_seconds=60):
        return api_response(False, message="Block transaction request rate limit exceeded.", status=429)

    payload = get_json_object()
    block_hash = str(payload.get("block_hash", "")).strip().lower()
    indices = payload.get("indices", [])
    if not block_hash or not isinstance(indices, list) or len(indices) == 0:
        return api_response(False, message="Invalid block transaction query.", status=400)
    if len(indices) > 200:
        return api_response(False, message="Maximum 200 transaction indices allowed per request.", status=400)

    blk_dict = blockchain.get_block_by_index_or_hash(block_hash)
    if not blk_dict:
        return api_response(False, message="Block not found.", status=404)

    txs = blk_dict.get("transactions", [])
    requested_txs = []
    seen_indices = set()
    for idx in indices:
        if isinstance(idx, bool):
            return api_response(False, message="Invalid transaction index type.", status=400)
        try:
            idx_int = int(idx)
        except (ValueError, TypeError):
            return api_response(False, message="Invalid transaction index format.", status=400)
        if idx_int in seen_indices:
            continue
        seen_indices.add(idx_int)
        if 0 <= idx_int < len(txs):
            requested_txs.append({"index": idx_int, "tx": txs[idx_int]})

    return api_response(True, data={"block_hash": block_hash, "transactions": requested_txs})


# ── Decentralized Network Nodes & P2P Consensus Endpoints ─────
@app.route("/api/v1/nodes", methods=["GET"])
def api_get_nodes():
    """List all registered network nodes with uptime, attestations, rewards, and health."""
    nodes = blockchain.get_nodes()
    online_count = sum(1 for n in nodes if n.get("status") == "online")
    verified_count = sum(1 for n in nodes if n.get("status") == "online" and (n.get("auth_verified") or n.get("is_genesis")))
    return api_response(True, data={
        "total_nodes": len(nodes),
        "online_nodes": online_count,
        "verified_nodes": verified_count,
        "reward_model": {
            "proposer_share": round(getattr(Config, "REWARD_MINER_PERCENT", 50) / 100.0, 2),
            "validator_pool_share": round(getattr(Config, "REWARD_VALIDATOR_PERCENT", 40) / 100.0, 2),
            "observer_pool_share": round(getattr(Config, "REWARD_OBSERVER_PERCENT", 10) / 100.0, 2),
        },
        "nodes": nodes,
    })


@app.route("/api/v1/peers", methods=["GET"])
def api_get_peers():
    """Returns active P2P peer endpoints for node-to-node mesh discovery."""
    nodes = blockchain.get_nodes()
    peers = [
        {
            "node_id": n.get("node_id"),
            "name": n.get("name"),
            "endpoint": n.get("endpoint"),
            "location": n.get("location"),
            "block_height": n.get("block_height", 0),
            "attested_height": n.get("attested_height", -1),
            "auth_verified": bool(n.get("auth_verified") or n.get("is_genesis")),
            "is_genesis": bool(n.get("is_genesis")),
        }
        for n in nodes
        if n.get("status") == "online" and str(n.get("endpoint", "")).startswith("http")
    ]
    return api_response(True, data={"peers": peers, "count": len(peers)})


@app.route("/api/v1/nodes/register", methods=["POST"])
def api_register_node():
    """Register or announce a community node into the decentralized network (with optional ECDSA ownership proof)."""
    if not check_rate_limit("node_register", limit=25, window_seconds=60):
        return api_response(False, message="Too many node registration requests.", status=429)

    data = get_json_object()
    node_id = str(data.get("node_id", "") or "").strip()
    name = str(data.get("name", "") or "").strip()
    endpoint = str(data.get("endpoint", "") or "").strip()
    role = str(data.get("role", "Community Validator Peer") or "Community Validator Peer").strip()
    location = str(data.get("location", "Decentralized") or "Decentralized").strip()
    miner_address = str(data.get("miner_address", "") or "").strip()
    block_height = safe_int(data.get("block_height", 0), default=0, min_val=0)
    version = str(data.get("version", Config.PROTOCOL_VERSION) or Config.PROTOCOL_VERSION).strip()
    pub_key = str(data.get("public_key", "") or "").strip()
    sig = str(data.get("signature", "") or "").strip()
    raw_ts = data.get("timestamp")
    ts_val = safe_float(raw_ts) if raw_ts is not None else None
    ts_exact = str(raw_ts).strip() if ts_val is not None else None
    hashrate_hs = safe_float(data.get("hashrate_hs", 0.0), default=0.0) or 0.0

    if miner_address and not is_valid_bct_address(miner_address):
        return api_response(False, message="Invalid miner wallet address format.", status=400)

    if not node_id:
        node_id = f"node-{secrets.token_hex(4)}"

    try:
        node_info = blockchain.register_or_ping_node(
            node_id=node_id,
            name=name,
            endpoint=endpoint,
            role=role,
            location=location,
            miner_address=miner_address,
            block_height=block_height,
            version=version,
            public_key=pub_key,
            signature=sig,
            timestamp=ts_exact,
            hashrate_hs=hashrate_hs,
            client_ip=get_client_ip(),
            require_auth_for_new=True,
        )
    except PermissionError as pe:
        logger.warning(f"Node registration rejected: {pe}")
        return api_response(False, message="Node authentication failed: valid ECDSA signature matching miner_address is required.", status=403)
    logger.info(f"Node Registered / Heartbeat: {node_info['name']} [{node_info['node_id']}] (verified={node_info.get('auth_verified')})")
    return api_response(True, message="Node registered successfully in LockTrace network", data=node_info, status=201)


@app.route("/api/v1/nodes/ping", methods=["POST"])
def api_ping_node():
    """Authenticated heartbeat endpoint for connected peer nodes."""
    if not check_rate_limit("node_ping", limit=45, window_seconds=60):
        return api_response(False, message="Rate limit exceeded", status=429)

    data = get_json_object()
    node_id = str(data.get("node_id", "") or "").strip()
    if not node_id:
        return api_response(False, message="Node ID required", status=400)

    miner_addr = str(data.get("miner_address", "") or "").strip()
    if miner_addr and not is_valid_bct_address(miner_addr):
        miner_addr = ""

    pub_key = str(data.get("public_key", "") or "").strip()
    sig = str(data.get("signature", "") or "").strip()
    raw_ts = data.get("timestamp")
    ts_val = safe_float(raw_ts) if raw_ts is not None else None
    ts_exact = str(raw_ts).strip() if ts_val is not None else None
    hashrate_hs = safe_float(data.get("hashrate_hs", 0.0), default=0.0) or 0.0

    # Security: Prevent anonymous/forged ghost-node registration via /nodes/ping.
    clean_node_id = re.sub(r'[^a-zA-Z0-9._-]', '', node_id)[:64]
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        known_node = bool(clean_node_id and clean_node_id in blockchain.nodes)
    if not known_node and not (pub_key and sig and ts_exact):
        return api_response(
            False,
            message="Unknown node_id. Please register via /api/v1/nodes/register with ECDSA authentication first.",
            status=404,
        )

    try:
        blockchain.register_or_ping_node(
            node_id=clean_node_id or node_id,
            block_height=safe_int(data.get("block_height", len(blockchain.chain)), default=len(blockchain.chain), min_val=0),
            miner_address=miner_addr,
            public_key=pub_key,
            signature=sig,
            timestamp=ts_exact,
            hashrate_hs=hashrate_hs,
            client_ip=get_client_ip(),
            require_auth_for_new=True,
        )
    except PermissionError as pe:
        logger.warning(f"Node ping rejected: {pe}")
        return api_response(False, message="Node authentication failed: Node ID is registered to another cryptographic key.", status=403)
    return api_response(True, message="Pong", data={
        "node_id": node_id[:64],
        "status": "online",
        "network_height": len(blockchain.chain),
        "pending_mempool": len(blockchain.pending_transactions),
    })


@app.route("/api/v1/nodes/attest", methods=["POST"])
def api_attest_block():
    """Cryptographic ECDSA block attestation from peer validator nodes (unlocks 40% Active Validator Quorum Pool)."""
    if not check_rate_limit("node_attest", limit=60, window_seconds=60):
        return api_response(False, message="Attestation rate limit exceeded", status=429)

    data = get_json_object()
    node_id = str(data.get("node_id", "") or "").strip()
    miner_address = str(data.get("miner_address", "") or "").strip()
    block_index = safe_int(data.get("block_index", -1), default=-1)
    block_hash = str(data.get("block_hash", "") or "").strip()
    pub_key = str(data.get("public_key", "") or "").strip()
    sig = str(data.get("signature", "") or "").strip()
    raw_ts = data.get("timestamp")
    ts = safe_float(raw_ts)

    if ts is None:
        return api_response(False, message="Valid timestamp is required.", status=400)
    ts_exact = str(raw_ts).strip()
    norm_pub = pub_key[2:] if pub_key.lower().startswith("0x") else pub_key
    norm_sig = sig[2:] if sig.lower().startswith("0x") else sig
    if not (len(norm_pub) == 128 and all(c in "0123456789abcdefABCDEF" for c in norm_pub)):
        return api_response(False, message="Valid 128-hex public_key is required.", status=400)
    if not (len(norm_sig) == 128 and all(c in "0123456789abcdefABCDEF" for c in norm_sig)):
        return api_response(False, message="Valid 128-hex ECDSA signature is required.", status=400)

    # Verify ECDSA signature BEFORE burning it in the replay cache (prevents pre-auth replay poisoning)
    clean_nid = re.sub(r'[^a-zA-Z0-9._-]', '', node_id)[:64]
    attest_msg_legacy = f"ATTEST:{clean_nid}:{block_index}:{block_hash.lower()}:{ts_exact}"
    att_net, att_gen16 = blockchain._chain_attest_context()
    attest_ok = False
    if att_gen16:
        attest_msg_chain = f"ATTEST:{att_net}:{att_gen16}:{clean_nid}:{block_index}:{block_hash.lower()}:{ts_exact}"
        attest_ok = verify_signature(pub_key, attest_msg_chain, sig)
    if not attest_ok:
        attest_ok = verify_signature(pub_key, attest_msg_legacy, sig)
    if not attest_ok:
        return api_response(False, message="Invalid ECDSA attestation signature!", status=403)
    if not rate_limiter.register_signature_once(sig):
        return api_response(False, message="Replay verification signature rejected.", status=409)

    ok, msg, res = blockchain.attest_block(
        node_id=node_id,
        miner_address=miner_address,
        block_index=block_index,
        block_hash=block_hash,
        public_key=pub_key,
        signature=sig,
        timestamp=ts_exact,
        client_ip=get_client_ip(),
    )
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=200)


# ── Validator Staking & Collateral Vault Endpoints ───────────
@app.route("/api/v1/validator/stake", methods=["POST"])
def api_validator_stake():
    """Lock 1,000+ BCT collateral into VALIDATOR_STAKE_VAULT to become an active consensus validator."""
    # AUD17-06: Enforce rate limit on validator staking endpoint
    if not check_rate_limit("validator_stake", limit=15, window_seconds=60):
        return api_response(False, message="Too many validator stake requests. Please wait.", status=429)
    data = get_json_object()
    sender = str(data.get("sender", "") or "").strip()
    amount_raw = data.get("amount")
    amount = safe_float(amount_raw, default=0.0)

    if not sender or amount_raw is None:
        return api_response(False, message="Sender and amount are required.", status=400)
    cur_staked_now = blockchain.get_validator_stake(sender)
    if cur_staked_now < MIN_OBSERVER_STAKE and round(cur_staked_now + amount, 8) < MIN_OBSERVER_STAKE:
        return api_response(
            False,
            message=f"Minimum stakeable collateral is {MIN_OBSERVER_STAKE:.2f} BCT (10% Observer pool). Active Validator Quorum pool (40%) requires at least {MIN_VALIDATOR_STAKE:.2f} BCT.",
            status=400
        )
    if amount <= 0 or (cur_staked_now >= MIN_OBSERVER_STAKE and amount < 1.0):
        return api_response(False, message="Additional stake amount must be at least 1.00 BCT.", status=400)
    if round(cur_staked_now + amount, 8) > MAX_OBSERVER_STAKE:
        rem_cap = max(0.0, round(MAX_OBSERVER_STAKE - cur_staked_now, 8))
        return api_response(
            False,
            message=f"Maximum total collateral per wallet is {MAX_OBSERVER_STAKE:,.2f} BCT (Remaining limit: {rem_cap:,.2f} BCT).",
            status=400
        )

    amount = round(amount, 8)
    amt_str_trim = f"{amount:.8f}".rstrip("0").rstrip(".") or "0"
    amt_int = str(int(amount)) if amount.is_integer() else str(amount)
    acct_nonce = blockchain.get_account_nonce(sender)

    canonical_variants = list(dict.fromkeys([
        f"VALIDATOR_STAKE:{sender}:{amount}:{acct_nonce}",
        f"VALIDATOR_STAKE:{sender}:{amt_str_trim}:{acct_nonce}",
        f"VALIDATOR_STAKE:{sender}:{amt_int}:{acct_nonce}",
        f"VALIDATOR_STAKE:{sender}:{amount}",
        f"VALIDATOR_STAKE:{sender}:{amt_str_trim}",
        f"VALIDATOR_STAKE:{sender}:{amt_int}",
        f"VALIDATOR_STAKE:{sender}:{amount:.8f}",
    ]))

    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, sender, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(sender, "validator_stake")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    ok, msg, res = blockchain.execute_validator_stake(
        sender=sender,
        amount_bct=amount,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload
    )
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=200)


@app.route("/api/v1/validator/unstake", methods=["POST"])
def api_validator_unstake():
    """Unlock staked BCT collateral from VALIDATOR_STAKE_VAULT back to the validator."""
    # AUD17-06: Enforce rate limit on validator unstaking endpoint
    if not check_rate_limit("validator_unstake", limit=15, window_seconds=60):
        return api_response(False, message="Too many validator unstake requests. Please wait.", status=429)
    data = get_json_object()
    sender = str(data.get("sender", "") or "").strip()
    amount_raw = data.get("amount")
    amount = safe_float(amount_raw, default=0.0)

    if not sender or amount_raw is None:
        return api_response(False, message="Sender and amount are required.", status=400)
    if amount <= 0:
        return api_response(False, message="Valid unstake amount is required.", status=400)

    amount = round(amount, 8)
    amt_str_trim = f"{amount:.8f}".rstrip("0").rstrip(".") or "0"
    amt_int = str(int(amount)) if amount.is_integer() else str(amount)
    acct_nonce = blockchain.get_account_nonce(sender)

    canonical_variants = list(dict.fromkeys([
        f"VALIDATOR_UNSTAKE:{sender}:{amount}:{acct_nonce}",
        f"VALIDATOR_UNSTAKE:{sender}:{amt_str_trim}:{acct_nonce}",
        f"VALIDATOR_UNSTAKE:{sender}:{amt_int}:{acct_nonce}",
        f"VALIDATOR_UNSTAKE:{sender}:{amount}",
        f"VALIDATOR_UNSTAKE:{sender}:{amt_str_trim}",
        f"VALIDATOR_UNSTAKE:{sender}:{amt_int}",
        f"{VALIDATOR_STAKE_VAULT_ADDRESS}{sender}{amount}",
        f"{VALIDATOR_STAKE_VAULT_ADDRESS}{sender}{amt_str_trim}",
        f"{VALIDATOR_STAKE_VAULT_ADDRESS}{sender}{amt_int}",
        f"VALIDATOR_UNSTAKE:{sender}:{amount:.8f}",
    ]))

    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, sender, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(sender, "validator_unstake")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    ok, msg, res = blockchain.execute_validator_unstake(
        sender=sender,
        amount_bct=amount,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload
    )
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=200)



@app.route("/api/v1/validator/telemetry/<address>", methods=["GET"])
def api_validator_telemetry(address):
    """Returns remote node telemetry, on-chain stake, and attestation stats for a validator wallet."""
    if not check_rate_limit("validator_telemetry", limit=60, window_seconds=60):
        return api_response(False, message="Too many telemetry requests.", status=429)

    clean = (address or "").strip()
    if not is_valid_bct_address(clean):
        return api_response(False, message="Invalid wallet address format.", status=400)

    telemetry = blockchain.get_validator_telemetry(clean)
    return api_response(True, data=telemetry, status=200)

@app.route("/api/v1/validator/stake/<address>", methods=["GET"])
def api_validator_get_stake(address):
    """Query current on-chain staked collateral, validator status, and voting weight."""
    clean = str(address or "").strip()
    staked = blockchain.get_validator_stake(clean)
    bal = blockchain.get_balance(clean)
    is_eligible_val = staked >= MIN_VALIDATOR_STAKE
    is_eligible_obs = staked >= MIN_OBSERVER_STAKE
    from core.blockchain import STAKE_LOCKUP_SECONDS, normalize_bct_address
    last_stake_ts = float(getattr(blockchain, "_confirmed_stake_timestamps", {}).get(normalize_bct_address(clean), 0.0) or 0.0)
    unlock_at = (last_stake_ts + STAKE_LOCKUP_SECONDS) if (staked > 0 and last_stake_ts > 0) else 0.0
    return api_response(True, data={
        "address": clean,
        "staked_amount": staked,
        "wallet_balance": bal,
        "min_observer_stake": MIN_OBSERVER_STAKE,
        "min_validator_stake": MIN_VALIDATOR_STAKE,
        "max_stake": MAX_OBSERVER_STAKE,
        "lockup_seconds": STAKE_LOCKUP_SECONDS,
        "unlock_at": unlock_at,
        "is_eligible": is_eligible_val or is_eligible_obs,
        "is_eligible_validator": is_eligible_val,
        "is_eligible_observer": is_eligible_obs,
        "is_vault_staked": staked >= MIN_OBSERVER_STAKE,
        "stake_vault_address": VALIDATOR_STAKE_VAULT_ADDRESS,
    })


@app.route("/api/v1/staking/participants", methods=["GET"])
@app.route("/api/v1/validator/stakes", methods=["GET"])
def api_staking_participants():
    """Returns full registry of active validators and passive observer stakers."""
    if not check_rate_limit("staking_participants", limit=60, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait.", status=429)

    stakers = blockchain.get_all_stakers()
    active_validators = [s for s in stakers if s["tier"] == "active_validator"]
    observers = [s for s in stakers if s["tier"] == "observer"]
    inactive_vals = [s for s in stakers if s["tier"] == "inactive_validator"]
    slashed = [s for s in stakers if s["tier"] == "slashed"]
    total_staked = sum(s["staked_amount"] for s in stakers if not s["is_slashed"])
    vault_total_bct = round(float(blockchain.get_balance(VALIDATOR_STAKE_VAULT_ADDRESS)), 4)
    forfeited_vault_bct = max(0.0, round(vault_total_bct - total_staked, 4))

    return api_response(True, data={
        "total_stakers": len(stakers),
        "total_staked_bct": round(total_staked, 4),
        "forfeited_vault_bct": forfeited_vault_bct,
        "vault_total_bct": vault_total_bct,
        "active_validators_count": len(active_validators),
        "inactive_validators_count": len(inactive_vals),
        "observers_count": len(observers),
        "slashed_count": len(slashed),
        "model": "50% PoW Proposer / 40% Active Validator Quorum / 10% Observer Pool",
        "stakers": stakers,
        "stake_vault_address": VALIDATOR_STAKE_VAULT_ADDRESS,
    }, status=200)


# ── Mining, PoW Block Templates & Multi-Node Reward Endpoints ─
@app.route("/api/v1/mining/job", methods=["GET"])
def api_mining_job():
    """Provides current mining difficulty, pending fees, and 50/40/10 consensus reward pool metrics."""
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        pending_count = len(blockchain.pending_transactions)
        pending_fees = sum(tx.fee for tx in blockchain.pending_transactions if tx.tx_type == "transfer")
        space_fees = sum(tx.fee for tx in blockchain.pending_transactions if tx.tx_type in ("space_post", "space_like", "space_comment", "room_topic", "room_reply", "room_upvote"))
        miner_cut = round(pending_fees * MINER_FEE_SHARE + space_fees, 8)
        block_index = len(blockchain.chain)
        prev_hash = blockchain.chain[-1].hash if blockchain.chain else "0" * 64
        difficulty = blockchain.get_current_difficulty()
        active_vals = len(blockchain.get_eligible_validators("", block_index))

    total_pool = round(BLOCK_REWARD + miner_cut, 8) if pending_count > 0 else 0.0
    miner_pct = int(getattr(Config, "REWARD_MINER_PERCENT", 50))
    val_pct = int(getattr(Config, "REWARD_VALIDATOR_PERCENT", 40))
    obs_pct = int(getattr(Config, "REWARD_OBSERVER_PERCENT", 10))
    v4_h = int(getattr(Config, "V4_CONSENSUS_HEIGHT", 2000))
    if block_index >= v4_h:
        v4_base = int(getattr(Config, "V4_PROPOSER_BASE_PERCENT", 45))
        v4_bonus = int(getattr(Config, "V4_PROPOSER_ATTESTATION_BONUS_PERCENT", 5))
        proposer_pct = (v4_base + v4_bonus) if active_vals > 0 else v4_base
    else:
        proposer_pct = miner_pct if active_vals > 0 else (miner_pct + val_pct)
    return api_response(True, data={
        "block_index": block_index,
        "previous_hash": prev_hash,
        "difficulty": difficulty,
        "pending_transactions": pending_count,
        "block_subsidy": BLOCK_REWARD if pending_count > 0 else 0.0,
        "pending_fees": round(pending_fees + space_fees, 8),
        "potential_reward_pool": total_pool,
        "proposer_share_pct": proposer_pct,
        "validator_pool_share_pct": val_pct if active_vals > 0 else 0,
        "observer_pool_share_pct": obs_pct,
        "eligible_validators": active_vals,
    })


@app.route("/api/v1/mining/template", methods=["GET"])
def api_mining_template():
    """Returns a deterministic v2 PoW block template (`getblocktemplate`) for external CPU/GPU miners."""
    if not check_rate_limit("mining_template", limit=60, window_seconds=60):
        return api_response(False, message="Mining template rate limit exceeded.", status=429)

    miner_address = str(request.args.get("miner_address", "") or "").strip()
    node_id = str(request.args.get("node_id", "") or "").strip()
    ok, msg, tpl = blockchain.build_mining_template(miner_address=miner_address, node_id=node_id)
    if not ok and (tpl is None or not tpl.get("empty")):
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=tpl)


@app.route("/api/v1/mining/submit", methods=["POST"])
def api_mining_submit():
    """Verifies and appends an externally mined Proof-of-Work block (`submitblock`) and distributes 70/30 rewards."""
    if not check_rate_limit("mining_submit", limit=30, window_seconds=60):
        return api_response(False, message="Block submission rate limit exceeded.", status=429)

    data = get_json_object()
    block_data = data.get("block") if isinstance(data.get("block"), dict) else {}
    node_id = str(data.get("node_id", "") or "").strip()
    pub_key = str(data.get("public_key", "") or "").strip()
    sig = str(data.get("signature", "") or "").strip()
    hashrate_hs = safe_float(data.get("hashrate_hs", 0.0), default=0.0) or 0.0

    norm_pub = pub_key[2:] if pub_key.lower().startswith("0x") else pub_key
    norm_sig = sig[2:] if sig.lower().startswith("0x") else sig
    if not (len(norm_pub) == 128 and all(c in "0123456789abcdefABCDEF" for c in norm_pub)):
        return api_response(False, message="Valid 128-hex public_key is required.", status=400)
    if not (len(norm_sig) == 128 and all(c in "0123456789abcdefABCDEF" for c in norm_sig)):
        return api_response(False, message="Valid 128-hex ECDSA signature is required.", status=400)

    # Verify ECDSA signature BEFORE burning in replay cache (prevents pre-auth replay cache pollution)
    blk_hash_cand = str(block_data.get("hash", "") or "").strip().lower()
    blk_idx_cand = block_data.get("index")
    blk_nonce_cand = block_data.get("nonce")
    blk_miner_cand = normalize_bct_address(str(block_data.get("miner", "") or "").strip())
    submit_msg = f"SUBMIT_BLOCK:{blk_idx_cand}:{blk_hash_cand}:{blk_nonce_cand}:{blk_miner_cand}"
    if not verify_signature(pub_key, submit_msg, sig):
        return api_response(False, message="Invalid block proposer ECDSA signature!", status=403)
    if not rate_limiter.register_signature_once(sig):
        return api_response(False, message="Replay block signature rejected.", status=409)

    ok, msg, receipt = blockchain.submit_mined_block(
        block_data=block_data,
        node_id=node_id,
        public_key=pub_key,
        signature=sig,
        reported_hashrate=hashrate_hs,
    )
    if not ok:
        status_code = 409 if (receipt and receipt.get("stale")) else 400
        return api_response(False, message=msg, data=receipt, status=status_code)

    logger.info(
        f"External PoW Block #{receipt['block_index']} sealed by {receipt['miner_address'][:10]}... "
        f"(Proposer: +{receipt['miner_reward']} BCT | Validator Pool: +{receipt['validator_pool_reward']} BCT)"
    )
    return api_response(True, message=msg, data=receipt, status=201)


@app.route("/api/v1/mine", methods=["POST"])
def api_mine_block():
    """
    Disabled synchronous server-side mining endpoint to prevent CPU exhaustion and Denial-of-Service.
    Decentralized PoW mining must be executed via `/api/v1/mining/template` and `/api/v1/mining/submit`
    or directly via `node_runner.py`.
    """
    return api_response(
        False,
        message=(
            "Server-side synchronous mining is disabled to prevent CPU DoS. "
            "Please use '/api/v1/mining/template' and '/api/v1/mining/submit' endpoints "
            "or 'python node_runner.py' standalone miner."
        ),
        status=403
    )


# ══════════════════════════════════════════════════════
# 🪐 BlocTag (On-Chain Decentralized Social Feed)
# ══════════════════════════════════════════════════════

@app.route("/api/v1/space/feed", methods=["GET"])
def api_space_feed():
    """Returns on-chain space thoughts feed with likes, comments, offset pagination, and algorithmic sorting."""
    limit = safe_int(request.args.get("limit", 50), default=50, min_val=1, max_val=100)
    offset = safe_int(request.args.get("offset", 0), default=0, min_val=0, max_val=100000)
    feed_type = str(request.args.get("feed_type", "for_you") or "for_you").lower().strip()
    if feed_type not in ("for_you", "latest", "trending"):
        feed_type = "for_you"
    tag = str(request.args.get("tag", "") or "").strip()
    author = str(request.args.get("author", "") or "").strip()
    query = request.args.get("q", "").strip()
    try:
        start = int(request.args.get("from_ts", 0))
        end = int(request.args.get("to_ts", 253402300800))
        if len(query) > 120 or not 0 <= start < end <= 253402300800:
            raise ValueError
    except ValueError:
        return api_response(False, message="Invalid search or date range.", status=400)
    etag = _current_chain_weak_etag()
    not_modified = _check_weak_etag(etag)
    if not_modified is not None:
        return not_modified
    page = blockchain.get_space_feed_page(limit=limit, offset=offset, feed_type=feed_type,
                                          tag=tag, author=author, query=query, start=start, end=end)
    resp, status = api_response(True, data={
        "posts": page["posts"],
        "count": len(page["posts"]),
        "total": page["total"],
        "offset": page["offset"],
        "limit": page["limit"],
        "has_more": page["has_more"],
        "feed_type": feed_type,
        "filter_tag": tag,
        "search_supported": True,
    })
    resp.headers["ETag"] = _current_chain_weak_etag()
    resp.headers["Cache-Control"] = "no-cache"
    return resp, status


@app.route("/api/v1/space/trending_tags", methods=["GET"])
def api_space_trending_tags():
    """Returns top trending hashtags (#) and cashtags ($) across BlocTag."""
    limit = safe_int(request.args.get("limit", 15), default=15, min_val=1, max_val=50)
    data = blockchain.get_space_trending_tags(top_n=limit)
    return api_response(True, data=data)


@app.route("/api/v1/space/post/<post_id>", methods=["GET"])
def api_space_get_post(post_id):
    post = blockchain.get_space_post((post_id or "")[:64])
    if post:
        return api_response(True, data=post)
    return api_response(False, message="Post not found", status=404)


@app.route("/api/v1/space/post", methods=["POST"])
def api_space_create_post():
    """
    Publishes an immutable on-chain thought (Requires cryptographic wallet authentication).
    Cost: 0.10 BCT (80% returns to Treasury Vault, 20% validator fee).
    """
    if not check_rate_limit("space_post", limit=15, window_seconds=60):
        return api_response(False, message="Posting too fast. Please wait a moment.", status=429)

    data = get_json_object()
    author = str(data.get("author", "") or "").strip()
    content = str(data.get("content", "") or "").strip()

    if not author:
        return api_response(False, message="Author wallet address is required", status=400)
    if not content:
        return api_response(False, message="Post content cannot be empty", status=400)

    bns_name = str(data.get("bns_name", "") or "").strip()
    if bns_name:
        canonical = [
            f"SPACE_POST:{author}:{bns_name}:{content}",
            f"SPACE_POST:{author}:{content}:{bns_name}",
        ]
        if not re.match(r"^post_[0-9a-f]{12,}$", content, re.IGNORECASE):
            canonical.append(f"{author}:{content}:{bns_name}")
    else:
        canonical = [f"SPACE_POST:{author}:{content}"]
        # Allow legacy unprefixed post signature only when content cannot collide with a post_id (prevents cross-action replay)
        if not re.match(r"^post_[0-9a-f]{12,}$", content, re.IGNORECASE):
            canonical.append(f"{author}:{content}")
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, author, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(author, "space_post")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.create_space_post(
        author=author,
        content=content,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        bns_name=bns_name,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Space Post Created: by {author[:8]}... (0.10 BCT)")
    if push_service:
        try:
            # O23 Hardening: cap mentions per post to 5 and use fixed anti-phishing template
            tagged_users = blockchain.resolve_tagged_wallets(content)[:5]
            seen_targets = set()
            for item in tagged_users:
                target_w = item["wallet"]
                if target_w and target_w != author and target_w not in seen_targets:
                    seen_targets.add(target_w)
                    display_sender = f"@{bns_name}" if bns_name else f"{author[:8]}..."
                    push_service.send_push_to_wallet(
                        target_w,
                        title="💬 Space Mention",
                        body=f"{display_sender} mentioned you in a Space post.",
                        url="/#space",
                        category="comments"
                    )
        except Exception as _s_err:
            logger.debug(f"Space mention push error: {_s_err}")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/space/like", methods=["POST"])
def api_space_like():
    """
    Likes an on-chain thought (Requires cryptographic wallet authentication).
    Cost: 0.01 BCT (20% to tweet author, 70% to Treasury, 10% validator fee).
    """
    if not check_rate_limit("space_like", limit=60, window_seconds=60):
        return api_response(False, message="Liking too fast. Please wait a moment.", status=429)

    data = get_json_object()
    liker = str(data.get("liker", "") or "").strip()
    post_id = str(data.get("post_id", "") or "").strip()

    if not liker or not post_id:
        return api_response(False, message="Fields 'liker' and 'post_id' are required.", status=400)

    canonical = [f"SPACE_LIKE:{liker}:{post_id}", f"{liker}:{post_id}"]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, liker, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(liker, "space_like")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.like_space_post(
        liker=liker,
        post_id=post_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Space Post Liked: {post_id} by {liker[:8]}...")
    if push_service:
        try:
            parent_post = blockchain.space_posts.get(post_id)
            if parent_post and parent_post.get("author") and parent_post["author"] != liker:
                push_service.send_push_to_wallet(
                    parent_post["author"],
                    title="❤️ Your Post Was Liked!",
                    body=f"{liker[:8]}... liked your Space post (+0.002 BCT royalty).",
                    url="/#space",
                    category="likes"
                )
        except Exception as _l_err:
            logger.debug(f"Space like push error: {_l_err}")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/space/comment", methods=["POST"])
def api_space_comment():
    """
    Comments on an on-chain thought (Requires cryptographic wallet authentication).
    Cost: 0.02 BCT (20% to tweet author, 70% to Treasury, 10% validator fee).
    """
    if not check_rate_limit("space_comment", limit=20, window_seconds=60):
        return api_response(False, message="Commenting too fast. Please wait a moment.", status=429)

    data = get_json_object()
    commenter = str(data.get("commenter", "") or "").strip()
    post_id = str(data.get("post_id", "") or "").strip()
    content = str(data.get("content", "") or "").strip()

    if not commenter or not post_id or not content:
        return api_response(False, message="Fields 'commenter', 'post_id', and 'content' are required.", status=400)

    bns_name = str(data.get("bns_name", "") or "").strip()
    if bns_name:
        canonical = [
            f"SPACE_COMMENT:{commenter}:{post_id}:{bns_name}:{content}",
            f"SPACE_COMMENT:{commenter}:{post_id}:{content}:{bns_name}",
            f"{commenter}:{post_id}:{content}:{bns_name}",
        ]
    else:
        canonical = [f"SPACE_COMMENT:{commenter}:{post_id}:{content}", f"{commenter}:{post_id}:{content}"]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, commenter, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(commenter, "space_comment")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.comment_space_post(
        commenter=commenter,
        post_id=post_id,
        content=content,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        bns_name=bns_name,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Space Comment Added: {post_id} by {commenter[:8]}...")
    if push_service:
        try:
            parent_post = blockchain.space_posts.get(post_id)
            snippet = content[:65].replace('"', "'")
            display_commenter = f"@{bns_name}" if bns_name else f"{commenter[:8]}..."

            # 1. Notify the original author of the post (if commenter != post author)
            if parent_post and parent_post.get("author") and parent_post["author"] != commenter:
                push_service.send_push_to_wallet(
                    parent_post["author"],
                    title="💬 New Comment on Your Post!",
                    body=f"{display_commenter}: \"{snippet}...\"",
                    url="/#space",
                    category="comments"
                )

            # 2. Notify anyone tagged with # or @ in the comment (O23: max 5 unique mentions + fixed anti-phishing template)
            tagged_users = blockchain.resolve_tagged_wallets(content)[:5]
            seen_comment_tags = set()
            for item in tagged_users:
                target_w = item["wallet"]
                if target_w and target_w != commenter and target_w not in seen_comment_tags and (not parent_post or target_w != parent_post.get("author")):
                    seen_comment_tags.add(target_w)
                    push_service.send_push_to_wallet(
                        target_w,
                        title="💬 Comment Mention",
                        body=f"{display_commenter} mentioned you in a Space comment.",
                        url="/#space",
                        category="comments"
                    )
        except Exception as _c_err:
            logger.debug(f"Space comment push error: {_c_err}")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/space/follow", methods=["POST"])
def api_space_follow():
    """
    Follows an on-chain creator or address (Requires cryptographic wallet authentication).
    Cost: 1.00 BCT (50% to creator, 30% to miner/validator fee pool, 20% to Treasury).
    """
    if not check_rate_limit("space_follow", limit=20, window_seconds=60):
        return api_response(False, message="Following too fast. Please wait a moment.", status=429)

    data = get_json_object()
    follower = str(data.get("follower", "") or "").strip()
    target = str(data.get("target", "") or "").strip()

    if not follower or not target:
        return api_response(False, message="Fields 'follower' and 'target' are required.", status=400)

    canonical = f"follow:{follower}:{target}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, follower, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(follower, "space_follow")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.follow_creator(
        follower=follower,
        target=target,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Creator Followed: {target[:8]}... by {follower[:8]}... (1.00 BCT)")
    if push_service:
        try:
            push_service.send_push_to_wallet(
                target,
                title="🌟 You Have a New Follower!",
                body=f"{follower[:8]}... started following you (+0.50 BCT earned).",
                url="/#space",
                category="follows"
            )
        except Exception as _f_err:
            logger.debug(f"Space follow push error: {_f_err}")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/space/suggested-voices", methods=["GET"])
def api_space_suggested_voices():
    """
    Returns verified on-chain creator accounts for the Suggested Voices sidebar.
    """
    viewer = str(request.args.get("viewer", "") or "").strip()
    limit = safe_int(request.args.get("limit", 5), default=5, min_val=1, max_val=20)

    voices = blockchain.get_suggested_voices(viewer_address=viewer, limit=limit)
    return api_response(True, message="Suggested voices retrieved", data={"voices": voices})


@app.route("/api/v1/profile/<path:query>", methods=["GET"])
def api_get_user_profile(query: str):
    """
    Returns public non-custodial creator profile, social metrics, BNS handles,
    recent posts, and transaction ledger for an address or .bct handle.
    """
    clean_query = str(query or "").strip().lstrip("#").lstrip("@").strip()
    if not clean_query:
        return api_response(False, message="Profile query parameter required", status=400)

    profile = blockchain.get_user_profile(clean_query)
    if not profile:
        return api_response(False, message="User profile or address not found", status=404)

    return api_response(True, data=profile)


# ══════════════════════════════════════════════════════
# 🎨 ON-CHAIN SOULBOUND PROFILE AVATARS (Bonding Curve + Color Variants)
# ══════════════════════════════════════════════════════

@app.route("/api/v1/avatars/catalog", methods=["GET"])
def api_avatars_catalog():
    """
    Returns extensible avatar collections, base artworks with canonical default IDs,
    live default-variant pricing, curated colors, tokenomics rules, and (optionally)
    the viewer's owned & currently equipped avatars.
    """
    address = str(request.args.get("address", "") or "").strip()
    data = blockchain.get_avatar_catalog_state(address=address)
    return api_response(True, data=data)


@app.route("/api/v1/avatars/price", methods=["GET"])
def api_avatars_price():
    """
    Computes exact live bonding-curve price & revenue split for a (base_id, bg_color) variant.
    Any unminted Variant ID opens at 0.10 BCT and rises +25% per mint.
    """
    base_id = str(request.args.get("base_id", "") or "").strip()
    bg_color = str(request.args.get("bg_color", "#FFFFFF") or "#FFFFFF").strip()
    address = str(request.args.get("address", "") or "").strip()

    ok, msg, quote = blockchain.get_avatar_variant_quote(base_id=base_id, bg_color=bg_color, address=address)
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=quote)


@app.route("/api/v1/avatars/mint", methods=["POST"])
def api_avatars_mint():
    """
    Mints a Soulbound (non-transferable, non-sellable) profile avatar variant on-chain.
    Requires cryptographic ECDSA wallet authentication.
    """
    if not check_rate_limit("avatar_mint", limit=15, window_seconds=60):
        return api_response(False, message="Too many avatar mint requests. Please wait a moment.", status=429)

    data = get_json_object()
    buyer = str(data.get("buyer", "") or "").strip()
    base_id = str(data.get("base_id", "") or "").strip().upper()
    bg_color = str(data.get("bg_color", "#FFFFFF") or "#FFFFFF").strip().upper()
    if bg_color and not bg_color.startswith("#"):
        bg_color = "#" + bg_color
    raw_max_price = data.get("max_price", None)
    max_price = None
    if raw_max_price is not None and str(raw_max_price).strip() != "":
        if isinstance(raw_max_price, bool):
            return api_response(False, message="Field 'max_price' must be a positive finite number.", status=400)
        max_price = safe_float(raw_max_price)
        if max_price is None or max_price <= 0:
            return api_response(False, message="Field 'max_price' must be a positive finite number.", status=400)
    auto_equip = parse_bool(data.get("auto_equip"), default=True)

    if not buyer or not base_id:
        return api_response(False, message="Fields 'buyer' and 'base_id' are required.", status=400)

    from core.avatar_catalog import make_variant_id
    variant_id = make_variant_id(base_id, bg_color)
    if not variant_id:
        return api_response(False, message="Invalid 'base_id' or hex 'bg_color' (#RRGGBB).", status=400)

    canonical = f"AVATAR_MINT:{buyer}:{variant_id}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, buyer, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(buyer, "avatar_mint")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.mint_avatar(
        buyer=buyer,
        base_id=base_id,
        bg_color=bg_color,
        max_price=max_price,
        auto_equip=auto_equip,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Avatar Minted: {variant_id} by {buyer[:10]}... for {result.get('price')} BCT")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/avatars/equip", methods=["POST"])
def api_avatars_equip():
    """
    Equips an owned Soulbound avatar on the user's profile, or removes it when `variant_id` is empty.
    Zero cost, cryptographically signed on-chain transaction.
    """
    if not check_rate_limit("avatar_equip", limit=30, window_seconds=60):
        return api_response(False, message="Too many avatar equip requests. Please wait a moment.", status=429)

    data = get_json_object()
    owner = str(data.get("owner", "") or "").strip()
    variant_id = str(data.get("variant_id", "") or "").strip().upper()

    if not owner:
        return api_response(False, message="Field 'owner' is required.", status=400)

    canonical = f"AVATAR_EQUIP:{owner}:{variant_id}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, owner, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.equip_avatar(
        owner=owner,
        variant_id=variant_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Avatar Equip Updated: {owner[:10]}... -> '{variant_id or 'NONE'}'")
    return api_response(True, message=message, data=result, status=200)


# ══════════════════════════════════════════════════════
# 🏛️ PROTOCOL ROOMS (Reddit-Style Public On-Chain Spaces)
# ══════════════════════════════════════════════════════

@app.route("/api/v1/rooms", methods=["GET"])
def api_rooms_list():
    """Lists all public on-chain Protocol Rooms with live topic/reply metrics and pricing."""
    limit = safe_int(request.args.get("limit", 50), default=50, min_val=1, max_val=100)
    sort_by = str(request.args.get("sort", "active") or "active").lower().strip()
    if sort_by not in ("active", "newest", "topics"):
        sort_by = "active"
    query = str(request.args.get("q", "") or "").strip()[:64]
    data = blockchain.list_rooms(limit=limit, sort_by=sort_by, query=query)
    return api_response(True, data=data)


@app.route("/api/v1/rooms/quote", methods=["GET"])
def api_rooms_quote():
    """Returns live availability, canonical Special ID (RM-XXXXXXXX), and tiered BCT fee quote."""
    raw_name = str(request.args.get("name", "") or "")
    if _FORBIDDEN_TITLE_CHARS_RE.search(raw_name):
        return api_response(False, message="Room name cannot contain control characters or HTML angle brackets (<, >).", status=400)
    name = raw_name.strip()
    has_avatar = str(request.args.get("has_avatar", "false") or "").lower() in ("1", "true", "yes")
    if not name:
        return api_response(False, message="Room name is required.", status=400)
    ok, msg, quote = blockchain.get_room_create_quote(name=name, has_avatar=has_avatar)
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=quote)


@app.route("/api/v1/rooms", methods=["POST"])
def api_rooms_create():
    """
    Creates a public on-chain Protocol Room with a unique Special ID, description,
    and optional one-time immutable avatar.
    """
    if not check_rate_limit("room_create", limit=10, window_seconds=60):
        return api_response(False, message="Too many room creation requests. Please wait a moment.", status=429)

    data = get_json_object()
    creator = str(data.get("creator", "") or "").strip()
    raw_name = str(data.get("name", "") or "")
    if _FORBIDDEN_TITLE_CHARS_RE.search(raw_name):
        return api_response(False, message="Room name cannot contain control characters or HTML angle brackets (<, >).", status=400)
    name = raw_name.strip()
    description = str(data.get("description", "") or "").strip()
    avatar_base_id = str(data.get("avatar_base_id", "") or "").strip().upper()
    avatar_bg_color = str(data.get("avatar_bg_color", "#FFFFFF") or "#FFFFFF").strip().upper()
    bns_name = str(data.get("bns_name", "") or "").strip()

    if not creator or not name or not description:
        return api_response(False, message="Fields 'creator', 'name', and 'description' are required.", status=400)

    from core.rooms_engine import validate_room_name, validate_room_description, validate_room_avatar_spec
    ok_n, clean_name_or_err, slug, _rid = validate_room_name(name)
    if not ok_n:
        return api_response(False, message=clean_name_or_err, status=400)
    ok_d, clean_desc_or_err = validate_room_description(description)
    if not ok_d:
        return api_response(False, message=clean_desc_or_err, status=400)
    ok_av, av_err, variant_id, _av_meta = validate_room_avatar_spec(avatar_base_id, avatar_bg_color)
    if not ok_av:
        return api_response(False, message=av_err, status=400)

    av_tag = variant_id or "NONE"
    canonical = [
        f"ROOM_CREATE:{creator}:{slug}:{description}:{av_tag}",
        f"ROOM_CREATE:{creator}:{slug}:{clean_desc_or_err}:{av_tag}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, creator, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(creator, "room_create")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.create_room(
        creator=creator,
        name=name,
        description=description,
        avatar_base_id=avatar_base_id,
        avatar_bg_color=avatar_bg_color,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        bns_name=bns_name,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Protocol Room Created: {result.get('room_id')} '{result.get('name')}' by {creator[:10]}... ({result.get('cost')} BCT)")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/rooms/<room_id>", methods=["GET"])
def api_rooms_get_detail(room_id):
    """Returns a single Protocol Room with its Reddit-style Topics sorted by hot/new/top."""
    sort_by = str(request.args.get("sort", "hot") or "hot").lower().strip()
    if sort_by not in ("hot", "new", "top"):
        sort_by = "hot"
    limit = safe_int(request.args.get("limit", 50), default=50, min_val=1, max_val=100)
    detail = blockchain.get_room_detail((room_id or "")[:64], sort_by=sort_by, limit=limit)
    if not detail:
        return api_response(False, message="Protocol room not found.", status=404)
    return api_response(True, data=detail)


@app.route("/api/v1/rooms/<room_id>/verify", methods=["POST"])
def api_rooms_verify(room_id):
    """
    Developer / Release Authority only: sets or revokes the verified badge on a room.
    """
    if not check_rate_limit("rooms_verify", limit=15, window_seconds=60):
        return api_response(False, message="Too many room verification requests.", status=429)
    data = get_json_object()
    authority = str(data.get("authority", "") or "").strip()
    verified = parse_bool(data.get("verified"), default=True)

    from core.blockchain import RELEASE_AUTHORITY_ADDRESS
    if authority != RELEASE_AUTHORITY_ADDRESS:
        return api_response(False, message="Unauthorized: Only the release authority can verify rooms.", status=403)

    rid = str(room_id or "").strip().upper()[:32]
    canonical = f"ROOM_VERIFY:{authority}:{rid}:{str(verified).lower()}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, authority, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.verify_protocol_room(
        authority_address=authority,
        room_id=rid,
        verified=verified,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/rooms/<room_id>/avatar", methods=["POST"])
def api_rooms_set_avatar(room_id):
    """
    One-time permanent avatar seal for a Room created without an avatar.
    Creator-only. Once sealed on-chain, it can NEVER be modified.
    """
    if not check_rate_limit("room_set_avatar", limit=10, window_seconds=60):
        return api_response(False, message="Too many avatar seal requests. Please wait.", status=429)

    data = get_json_object()
    creator = str(data.get("creator", "") or "").strip()
    avatar_base_id = str(data.get("avatar_base_id", "") or "").strip().upper()
    avatar_bg_color = str(data.get("avatar_bg_color", "#FFFFFF") or "#FFFFFF").strip().upper()
    if avatar_bg_color and not avatar_bg_color.startswith("#"):
        avatar_bg_color = "#" + avatar_bg_color

    if not creator or not avatar_base_id:
        return api_response(False, message="Fields 'creator' and 'avatar_base_id' are required.", status=400)

    from core.avatar_catalog import make_variant_id
    variant_id = make_variant_id(avatar_base_id, avatar_bg_color)
    if not variant_id:
        return api_response(False, message="Invalid 'avatar_base_id' or hex 'avatar_bg_color' (#RRGGBB).", status=400)

    rid = str(room_id or "").strip().upper()[:32]
    canonical = f"ROOM_AVATAR:{creator}:{rid}:{variant_id}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, creator, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(creator, "room_set_avatar")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.set_room_avatar(
        creator=creator,
        room_id=rid,
        avatar_base_id=avatar_base_id,
        avatar_bg_color=avatar_bg_color,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Room Avatar Permanently Sealed: {rid} -> {variant_id} by {creator[:10]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/space/post/<post_id>/royalty/transfer", methods=["POST"])
def api_space_post_royalty_transfer(post_id):
    """
    Transfers future Space post royalty rights (likes & comments author cut)
    to another BCT address or .bct handle (0.50 BCT, max 3 transfers / 365 days).
    """
    if not check_rate_limit("space_royalty_transfer", limit=10, window_seconds=60):
        return api_response(False, message="Too many royalty transfer requests. Please wait.", status=429)

    data = get_json_object()
    from_address = str(data.get("from_address") or data.get("holder") or data.get("author") or "").strip()
    to_address = str(data.get("to_address") or "").strip()

    if not from_address or not to_address:
        return api_response(False, message="Fields 'from_address' and 'to_address' are required.", status=400)

    pid = str(post_id or "").strip()[:64]
    from core.blockchain import normalize_bct_address, is_valid_bct_address
    resolved_to = normalize_bct_address(to_address)
    if not is_valid_bct_address(resolved_to):
        norm_bns = blockchain._normalize_bns_name(to_address.lstrip("@"))
        bns_rec = blockchain.bns_lookup(norm_bns)
        if bns_rec and is_valid_bct_address(bns_rec.get("owner", "")):
            resolved_to = normalize_bct_address(bns_rec["owner"])

    canonical = [
        f"POST_ROYALTY_TRANSFER:{from_address}:{pid}:{resolved_to}",
        f"POST_ROYALTY_TRANSFER:{from_address}:{pid}:{to_address}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, from_address, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(from_address, "space_royalty_transfer")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.propose_asset_transfer(
        asset_type="post_royalty",
        asset_id=pid,
        from_address=from_address,
        to_address=to_address,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(
        f"Space Post Royalty Transfer Proposed: {pid} from {from_address[:10]}... -> {result.get('to_address', '')[:10]}... (awaiting recipient approval)"
    )
    if push_service and result and result.get("to_address") and result.get("to_address") != from_address:
        try:
            push_service.send_push_to_wallet(
                result["to_address"],
                title="📩 Royalty Transfer Awaiting Your Approval!",
                body=f"Transfer proposal received for {result.get('asset_label', pid)}. Approve or reject it in Your Account.",
                url="/#space",
                category="transfers",
            )
        except Exception:
            pass
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/space/royalty/bulk-preview/<address>", methods=["GET"])
def api_space_royalty_bulk_preview(address):
    """Returns count of eligible & 3/3-limited Space posts for bulk royalty transfer (1,000 BCT)."""
    if not check_rate_limit("space_royalty_preview", limit=30, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait.", status=429)
    preview = blockchain.get_bulk_royalty_transfer_preview(address)
    return api_response(True, data=preview, status=200)


@app.route("/api/v1/space/royalty/transfer-all", methods=["POST"])
def api_space_post_royalty_transfer_all():
    """
    Transfers royalty rights of ALL eligible Space posts held by the signer to a new
    BCT address or .bct handle in a single atomic transaction (1,000 BCT; per-post 3/365d limit).
    """
    if not check_rate_limit("space_royalty_transfer_all", limit=5, window_seconds=60):
        return api_response(False, message="Too many bulk royalty transfer requests. Please wait.", status=429)

    data = get_json_object()
    from_address = str(data.get("from_address") or data.get("holder") or data.get("author") or "").strip()
    to_address = str(data.get("to_address") or "").strip()

    if not from_address or not to_address:
        return api_response(False, message="Fields 'from_address' and 'to_address' are required.", status=400)

    from core.blockchain import normalize_bct_address, is_valid_bct_address
    resolved_to = normalize_bct_address(to_address)
    if not is_valid_bct_address(resolved_to):
        norm_bns = blockchain._normalize_bns_name(to_address.lstrip("@"))
        bns_rec = blockchain.bns_lookup(norm_bns)
        if bns_rec and is_valid_bct_address(bns_rec.get("owner", "")):
            resolved_to = normalize_bct_address(bns_rec["owner"])

    canonical = [
        f"POST_ROYALTY_TRANSFER_ALL:{from_address}:{resolved_to}",
        f"POST_ROYALTY_TRANSFER_ALL:{from_address}:{to_address}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, from_address, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(from_address, "space_royalty_transfer_all")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.propose_asset_transfer(
        asset_type="post_royalty_all",
        asset_id="ALL",
        from_address=from_address,
        to_address=to_address,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(
        f"Bulk Space Post Royalty Transfer Proposed: from {from_address[:10]}... -> {result.get('to_address', '')[:10]}... (awaiting recipient approval)"
    )
    if push_service and result and result.get("to_address") and result.get("to_address") != from_address:
        try:
            push_service.send_push_to_wallet(
                result["to_address"],
                title="📩 Bulk Royalty Transfer Awaiting Your Approval!",
                body=f"Your approval is required for {result.get('asset_label', 'Bulk Royalty Transfer')}. Approve or reject it in Your Account.",
                url="/#space",
                category="transfers",
            )
        except Exception:
            pass
    return api_response(True, message=message, data=result, status=200)


# ── 2-Step Recipient-Consent Asset Transfer Endpoints (v2.17.0) ──
@app.route("/api/v1/transfers/pending/<address>", methods=["GET"])
def api_asset_transfers_pending(address):
    """Lists pending incoming & outgoing consent-gated asset transfer proposals for a wallet."""
    if not check_rate_limit("asset_transfer_list", limit=60, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait.", status=429)
    data = blockchain.get_pending_asset_transfers(address)
    return api_response(True, data=data, status=200)


@app.route("/api/v1/transfers/<proposal_id>/accept", methods=["POST"])
def api_asset_transfer_accept(proposal_id):
    """Recipient explicitly accepts and signs an incoming .bct / Room / Royalty transfer proposal."""
    if not check_rate_limit("asset_transfer_accept", limit=15, window_seconds=60):
        return api_response(False, message="Too many accept requests. Please wait.", status=429)
    data = get_json_object()
    recipient = str(data.get("recipient") or data.get("address") or data.get("to_address") or "").strip()
    if not recipient:
        return api_response(False, message="Field 'recipient' is required.", status=400)
    pid = str(proposal_id or "").strip()[:48]
    canonical = f"ASSET_TRANSFER_ACCEPT:{recipient}:{pid}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, recipient, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    ok, msg, res = blockchain.accept_asset_transfer(
        proposal_id=pid,
        recipient_address=recipient,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not ok:
        return api_response(False, message=msg, status=400)

    prop = (res or {}).get("proposal") or {}
    if push_service and prop.get("from_address"):
        try:
            push_service.send_push_to_wallet(
                prop["from_address"],
                title="✅ Transfer Proposal Approved!",
                body=f"Your transfer of {prop.get('asset_label', pid)} was approved by the recipient and recorded on-chain.",
                url="/#space",
                category="transfers",
            )
        except Exception:
            pass
    return api_response(True, message=msg, data=res, status=200)


@app.route("/api/v1/transfers/<proposal_id>/reject", methods=["POST"])
def api_asset_transfer_reject(proposal_id):
    """Recipient explicitly rejects an unwanted incoming transfer proposal (0 fee charged)."""
    if not check_rate_limit("asset_transfer_reject", limit=20, window_seconds=60):
        return api_response(False, message="Too many reject requests. Please wait.", status=429)
    data = get_json_object()
    recipient = str(data.get("recipient") or data.get("address") or data.get("to_address") or "").strip()
    if not recipient:
        return api_response(False, message="Field 'recipient' is required.", status=400)
    pid = str(proposal_id or "").strip()[:48]
    canonical = f"ASSET_TRANSFER_REJECT:{recipient}:{pid}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, recipient, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    ok, msg, res = blockchain.reject_asset_transfer(
        proposal_id=pid,
        recipient_address=recipient,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=200)


@app.route("/api/v1/transfers/<proposal_id>/cancel", methods=["POST"])
def api_asset_transfer_cancel(proposal_id):
    """Sender cancels their own still-pending transfer proposal."""
    if not check_rate_limit("asset_transfer_cancel", limit=20, window_seconds=60):
        return api_response(False, message="Too many cancel requests. Please wait.", status=429)
    data = get_json_object()
    sender = str(data.get("sender") or data.get("address") or data.get("from_address") or "").strip()
    if not sender:
        return api_response(False, message="Field 'sender' is required.", status=400)
    pid = str(proposal_id or "").strip()[:48]
    canonical = f"ASSET_TRANSFER_CANCEL:{sender}:{pid}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, sender, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    ok, msg, res = blockchain.cancel_asset_transfer(
        proposal_id=pid,
        sender_address=sender,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=200)


@app.route("/api/v1/rooms/<room_id>/transfer", methods=["POST"])
def api_rooms_transfer(room_id):
    """
    Transfers ownership of a Protocol Room (and all future creator royalties)
    to a new BCT address or .bct handle (0.50 BCT).
    """
    if not check_rate_limit("room_transfer", limit=10, window_seconds=60):
        return api_response(False, message="Too many room transfer requests. Please wait.", status=429)

    data = get_json_object()
    from_address = str(data.get("from_address") or data.get("creator") or "").strip()
    to_address = str(data.get("to_address") or "").strip()

    if not from_address or not to_address:
        return api_response(False, message="Fields 'from_address' and 'to_address' are required.", status=400)

    rid = str(room_id or "").strip().upper()[:32]
    # Support signing with either raw input (.bct handle or BCT address) or resolved BCT address
    from core.blockchain import normalize_bct_address, is_valid_bct_address
    resolved_to = normalize_bct_address(to_address)
    if not is_valid_bct_address(resolved_to):
        norm_bns = blockchain._normalize_bns_name(to_address.lstrip("@"))
        bns_rec = blockchain.bns_lookup(norm_bns)
        if bns_rec and is_valid_bct_address(bns_rec.get("owner", "")):
            resolved_to = normalize_bct_address(bns_rec["owner"])

    canonical = [
        f"ROOM_TRANSFER:{from_address}:{rid}:{resolved_to}",
        f"ROOM_TRANSFER:{from_address}:{rid}:{to_address}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, from_address, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(from_address, "room_transfer")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.propose_asset_transfer(
        asset_type="room",
        asset_id=rid,
        from_address=from_address,
        to_address=to_address,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Protocol Room Transfer Proposed: {rid} from {from_address[:10]}... -> {result.get('to_address', '')[:10]}... (awaiting recipient approval)")
    if push_service and result and result.get("to_address") and result.get("to_address") != from_address:
        try:
            push_service.send_push_to_wallet(
                result["to_address"],
                title="📩 Room Transfer Awaiting Your Approval!",
                body=f"Ownership transfer requested for {result.get('asset_label', rid)}. Approve or reject it in Your Account.",
                url="/#rooms",
                category="transfers",
            )
        except Exception:
            pass
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/rooms/<room_id>/topics", methods=["POST"])
def api_rooms_create_topic(room_id):
    """Opens a new Reddit-style Topic ('Mevzu') inside a Protocol Room (0.25 BCT)."""
    if not check_rate_limit("room_topic", limit=15, window_seconds=60):
        return api_response(False, message="Posting topics too fast. Please wait.", status=429)

    data = get_json_object()
    author = str(data.get("author", "") or "").strip()
    raw_title = str(data.get("title", "") or "")
    if _FORBIDDEN_TITLE_CHARS_RE.search(raw_title):
        return api_response(False, message="Topic title cannot contain control characters or HTML angle brackets (<, >).", status=400)
    title = raw_title.strip()
    content = str(data.get("content", "") or "").strip()
    bns_name = str(data.get("bns_name", "") or "").strip()

    if not author or not title or not content:
        return api_response(False, message="Fields 'author', 'title', and 'content' are required.", status=400)

    from core.rooms_engine import validate_topic_fields
    ok_tf, clean_title, clean_content = validate_topic_fields(title, content)
    if not ok_tf:
        return api_response(False, message=clean_title, status=400)

    rid = str(room_id or "").strip().upper()[:32]
    canonical = (
        [f"ROOM_TOPIC:{author}:{rid}:{clean_title}:{clean_content}", f"ROOM_TOPIC:{author}:{rid}:{clean_title}:{clean_content}:{bns_name}"]
        if bns_name
        else f"ROOM_TOPIC:{author}:{rid}:{clean_title}:{clean_content}"
    )
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, author, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(author, "room_topic")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.create_room_topic(
        author=author,
        room_id=rid,
        title=title,
        content=content,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        bns_name=bns_name,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Room Topic Created: {result.get('topic_id')} in {rid} by {author[:10]}...")
    if push_service:
        try:
            room_obj = blockchain.rooms.get(rid)
            display_author = f"@{bns_name}" if bns_name else f"{author[:8]}..."
            snippet = title[:65].replace('"', "'")
            notified = {author}
            if room_obj and room_obj.get("creator") and room_obj["creator"] not in notified:
                notified.add(room_obj["creator"])
                push_service.send_push_to_wallet(
                    room_obj["creator"],
                    title=f"🏛️ {room_obj.get('name', rid)}: New Topic!",
                    body=f"{display_author}: \"{snippet}\"",
                    url="/#rooms",
                    category="comments",
                )
            # O23 Hardening: cap mentions to 5 and use fixed anti-phishing template (no raw attacker text)
            for item in blockchain.resolve_tagged_wallets(f"{title} {content}")[:5]:
                tw = item.get("wallet")
                if tw and tw not in notified:
                    notified.add(tw)
                    push_service.send_push_to_wallet(
                        tw,
                        title="📢 Room Topic Mention",
                        body=f"{display_author} mentioned you in a Protocol Room topic.",
                        url="/#rooms",
                        category="comments",
                    )
        except Exception as _rt_err:
            logger.debug(f"Room topic push error: {_rt_err}")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/rooms/topics/<topic_id>", methods=["GET"])
def api_rooms_get_topic(topic_id):
    """Returns full Topic details and all nested Replies/Tweets under it."""
    detail = blockchain.get_room_topic_detail((topic_id or "")[:64])
    if not detail:
        return api_response(False, message="Topic not found.", status=404)
    return api_response(True, data=detail)


@app.route("/api/v1/rooms/topics/<topic_id>/replies", methods=["POST"])
def api_rooms_create_reply(topic_id):
    """Posts a tweet/reply under a Topic in a Protocol Room (0.05 BCT)."""
    if not check_rate_limit("room_reply", limit=30, window_seconds=60):
        return api_response(False, message="Replying too fast. Please wait.", status=429)

    data = get_json_object()
    author = str(data.get("author", "") or "").strip()
    content = str(data.get("content", "") or "").strip()
    parent_reply_id = str(data.get("parent_reply_id", "") or "").strip()[:32]
    bns_name = str(data.get("bns_name", "") or "").strip()

    if not author or not content:
        return api_response(False, message="Fields 'author' and 'content' are required.", status=400)

    from core.rooms_engine import validate_reply_content
    ok_rc, clean_content = validate_reply_content(content)
    if not ok_rc:
        return api_response(False, message=clean_content, status=400)

    tid = str(topic_id or "").strip()[:64]
    base_rep_canon = f"ROOM_REPLY:{author}:{tid}:{clean_content}:{parent_reply_id}" if parent_reply_id else f"ROOM_REPLY:{author}:{tid}:{clean_content}"
    canonical = [base_rep_canon, f"{base_rep_canon}:{bns_name}"] if bns_name else base_rep_canon
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, author, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(author, "room_reply")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.create_room_reply(
        author=author,
        topic_id=tid,
        content=content,
        parent_reply_id=parent_reply_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        bns_name=bns_name,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"Room Reply Created: {result.get('reply_id')} on {tid} by {author[:10]}...")
    if push_service:
        try:
            topic_obj = blockchain.room_topics.get(tid)
            room_obj = blockchain.rooms.get(topic_obj["room_id"]) if topic_obj else None
            display_author = f"@{bns_name}" if bns_name else f"{author[:8]}..."
            snippet = content[:65].replace('"', "'")
            notified = {author}
            if topic_obj and parent_reply_id:
                parent_rep = next((r for r in (topic_obj.get("replies") or []) if r.get("reply_id") == parent_reply_id), None)
                if parent_rep and parent_rep.get("author") and parent_rep["author"] not in notified:
                    notified.add(parent_rep["author"])
                    push_service.send_push_to_wallet(
                        parent_rep["author"],
                        title="↩️ New Reply to Your Room Comment!",
                        body=f"{display_author}: \"{snippet}\"",
                        url="/#rooms",
                        category="comments",
                    )
            if topic_obj and topic_obj.get("author") and topic_obj["author"] not in notified:
                notified.add(topic_obj["author"])
                push_service.send_push_to_wallet(
                    topic_obj["author"],
                    title="💬 New Reply on Your Topic!",
                    body=f"{display_author}: \"{snippet}\"",
                    url="/#rooms",
                    category="comments",
                )
            # O23 Hardening: cap mentions to 5 and use fixed anti-phishing template
            for item in blockchain.resolve_tagged_wallets(content)[:5]:
                tw = item.get("wallet")
                if tw and tw not in notified:
                    notified.add(tw)
                    push_service.send_push_to_wallet(
                        tw,
                        title="📢 Room Reply Mention",
                        body=f"{display_author} mentioned you in a Protocol Room reply.",
                        url="/#rooms",
                        category="comments",
                    )
            if room_obj and room_obj.get("creator") and room_obj["creator"] not in notified:
                notified.add(room_obj["creator"])
                push_service.send_push_to_wallet(
                    room_obj["creator"],
                    title=f"🏛️ {room_obj.get('name', '')}: New Discussion!",
                    body=f"{display_author}: \"{snippet}\"",
                    url="/#rooms",
                    category="comments",
                )
        except Exception as _rr_err:
            logger.debug(f"Room reply push error: {_rr_err}")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/rooms/topics/<topic_id>/upvote", methods=["POST"])
def api_rooms_upvote_topic(topic_id):
    """Upvotes a Topic inside a Protocol Room (0.01 BCT)."""
    if not check_rate_limit("room_upvote", limit=60, window_seconds=60):
        return api_response(False, message="Upvoting too fast. Please wait.", status=429)

    data = get_json_object()
    voter = str(data.get("voter", "") or "").strip()
    if not voter:
        return api_response(False, message="Field 'voter' is required.", status=400)

    tid = str(topic_id or "").strip()[:64]
    canonical = f"ROOM_UPVOTE:{voter}:{tid}"
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, voter, canonical
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.upvote_room_topic(
        voter=voter,
        topic_id=tid,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    if push_service:
        try:
            topic_obj = blockchain.room_topics.get(tid)
            if topic_obj and topic_obj.get("author") and topic_obj["author"] != voter:
                push_service.send_push_to_wallet(
                    topic_obj["author"],
                    title="⬆️ Your Topic Was Upvoted!",
                    body=f"{voter[:8]}... upvoted your topic: \"{str(topic_obj.get('title', ''))[:50]}\"",
                    url="/#rooms",
                    category="likes",
                )
        except Exception:
            pass
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/rooms/notifications/<address>", methods=["GET"])
def api_rooms_notifications(address):
    """Returns recent on-chain Protocol Rooms notifications (replies, mentions, topics, transfers) for a wallet."""
    if not check_rate_limit("rooms_notifications", limit=30, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait.", status=429)
    limit = safe_int(request.args.get("limit", 30), default=30, min_val=1, max_val=60)
    items = blockchain.get_room_notifications_for_wallet(address, limit=limit)
    return api_response(True, data={"notifications": items, "count": len(items)})


# ══════════════════════════════════════════════════════
# 🏷️ BNS (LockTrace Name Service — .bct Domain & Handle Protocol)
# ══════════════════════════════════════════════════════

@app.route("/api/v1/bns/check/<name>", methods=["GET"])
def api_bns_check(name):
    """Checks availability and pricing tiers for a .bct domain/handle."""
    res = blockchain.bns_check_available(name)
    return api_response(True, data=res)


@app.route("/api/v1/bns/lookup/<query>", methods=["GET"])
def api_bns_lookup(query):
    """Bi-directional resolution: .bct handle -> address or address -> primary .bct handle."""
    res = blockchain.bns_lookup(query)
    if not res:
        return api_response(False, message=f"No BNS record found for query: '{query}'", status=404)
    return api_response(True, data=res)


@app.route("/api/v1/bns/names", methods=["GET"])
def api_bns_list_names():
    """Returns registered .bct names with optional filter for secondary marketplace items."""
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    limit = safe_int(request.args.get("limit", 50), default=50, min_val=1, max_val=100)
    for_sale = request.args.get("for_sale", "").lower() in ("true", "1", "yes")
    res = blockchain.get_all_bns_names(page=page, limit=limit, for_sale_only=for_sale)
    return api_response(True, data=res)


@app.route("/api/v1/bns/analytics", methods=["GET"])
def api_bns_analytics():
    """Returns ecosystem-wide analytics, pricing timeline, treasury fees, and trade records."""
    if not check_rate_limit("bns_analytics", limit=60, window_seconds=60):
        return api_response(False, message="BNS analytics rate limit exceeded.", status=429)
    data = blockchain.get_bns_analytics()
    return api_response(True, data=data)


@app.route("/api/v1/bns/history/<name>", methods=["GET"])
def api_bns_history(name):
    """Returns price and trade history datapoints for a specific .bct handle."""
    data = blockchain.get_bns_history(name)
    if not data:
        return api_response(False, message=f"Handle '{name}' not found", status=404)
    return api_response(True, data=data)


@app.route("/api/v1/bns/register", methods=["POST"])
def api_bns_register():
    """
    Registers a new .bct handle on-chain.
    Tokenomics:
      - 20% of cost returns to circulating supply (miner/validator fee pool).
      - 80% returns directly to the Protocol Treasury Vault pool (Hazine havuzuna geri aktarım).
    """
    if not check_rate_limit("bns_reg", limit=10, window_seconds=60):
        return api_response(False, message="Too many registration requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    owner = str(data.get("owner", "") or "").strip()

    if not name or not owner:
        return api_response(False, message="Both 'name' and 'owner' address are required.", status=400)

    pricing = blockchain.get_bns_pricing(name)
    if not pricing["valid"]:
        return api_response(False, message=pricing.get("tier", "Invalid name length (3-24 characters required)."), status=400)

    full_name = pricing["name"]
    cost = pricing["cost"]
    canonical_variants = [
        f"BNS_REGISTER:{full_name}:{owner}:{cost}",
        f"BNS_REGISTER:{full_name}:{owner}:{int(cost)}",
        f"BNS_REGISTER:{full_name}:{owner}:{cost:.1f}",
        f"BNS_REGISTER:{full_name}:{owner}:{cost:.2f}",
        f"BNS_REGISTER:{name}:{owner}:{cost}",
        f"BNS_REGISTER:{name}:{owner}:{int(cost)}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, owner, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(owner, "bns_register")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.bns_register(
        name=name,
        owner=owner,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Registered: '{full_name}' by {owner[:8]}... (Cost: {pricing['cost']} BCT)")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/bns/transfer", methods=["POST"])
def api_bns_transfer():
    """Transfers ownership of a .bct handle to another BCT wallet address."""
    if not check_rate_limit("bns_transfer", limit=10, window_seconds=60):
        return api_response(False, message="Too many transfer requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    current_owner = str(data.get("from_address", "") or "").strip()
    to_address = str(data.get("to_address", "") or "").strip()

    if not name or not current_owner or not to_address:
        return api_response(False, message="Fields 'name', 'from_address', and 'to_address' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    canonical_variants = [
        f"BNS_TRANSFER:{norm}:{current_owner}:{to_address}",
        f"BNS_TRANSFER:{name}:{current_owner}:{to_address}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, current_owner, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.propose_asset_transfer(
        asset_type="bns",
        asset_id=name,
        from_address=current_owner,
        to_address=to_address,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Transfer Proposed: '{norm}' from {current_owner[:8]}... to {result.get('to_address', '')[:8]}... (awaiting recipient approval)")
    if push_service and result and result.get("to_address") and result.get("to_address") != current_owner:
        try:
            push_service.send_push_to_wallet(
                result["to_address"],
                title="📩 .bct Domain Transfer Awaiting Your Approval!",
                body=f"Transfer requested for @{norm}. Approve or reject it in Your Account.",
                url="/#space",
                category="transfers",
            )
        except Exception:
            pass
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/market/list", methods=["POST"])
def api_bns_market_list():
    """Lists or unlists a .bct handle on the secondary marketplace."""
    if not check_rate_limit("bns_list", limit=15, window_seconds=60):
        return api_response(False, message="Too many listing requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    owner = str(data.get("owner", "") or "").strip()
    price = safe_float(data.get("price", 0.0), default=0.0)

    if not name or not owner:
        return api_response(False, message="Fields 'name' and 'owner' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    price_val = max(0.0, round(float(price), 4))
    canonical_variants = [
        f"BNS_SET_PRICE:{norm}:{owner}:{price_val}",
        f"BNS_SET_PRICE:{norm}:{owner}:{price_val:.1f}",
        f"BNS_SET_PRICE:{norm}:{owner}:{price_val:.2f}",
        f"BNS_SET_PRICE:{name}:{owner}:{price_val}",
    ]
    if float(price_val).is_integer():
        canonical_variants.insert(1, f"BNS_SET_PRICE:{norm}:{owner}:{int(price_val)}")
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, owner, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(owner, "bns_set_price")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.bns_set_price(
        name=name,
        owner=owner,
        price_bct=price_val,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Market Price Set: '{norm}' price={price_val} BCT by {owner[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/market/buy", methods=["POST"])
def api_bns_market_buy():
    """Purchases a listed .bct handle from the secondary marketplace."""
    if not check_rate_limit("bns_buy", limit=15, window_seconds=60):
        return api_response(False, message="Too many purchase requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    buyer = str(data.get("buyer", "") or "").strip()

    if not name or not buyer:
        return api_response(False, message="Fields 'name' and 'buyer' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    rec = blockchain.bns_lookup(norm)
    if not rec or not rec.get("owner"):
        return api_response(False, message=f"Name '{norm}' is not registered.", status=404)

    seller = rec.get("owner")
    sale_price = rec.get("sale_price", 0.0)
    if sale_price <= 0:
        return api_response(False, message=f"'{norm}' is not listed for sale.", status=400)

    canonical_variants = [
        f"BNS_BUY:{norm}:{buyer}:{seller}:{sale_price}",
        f"BNS_BUY:{norm}:{buyer}:{seller}:{sale_price:.1f}",
        f"BNS_BUY:{norm}:{buyer}:{seller}:{sale_price:.2f}",
        f"BNS_BUY:{name}:{buyer}:{seller}:{sale_price}",
    ]
    # D1 Hardening: only allow integer string variant when sale_price is an exact integer
    if float(sale_price).is_integer():
        canonical_variants.append(f"BNS_BUY:{norm}:{buyer}:{seller}:{int(sale_price)}")
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, buyer, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.bns_buy(
        name=name,
        buyer=buyer,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        expected_price=sale_price,
        expected_seller=seller,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Market Purchased: '{norm}' by {buyer[:8]}... for {sale_price} BCT from {seller[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/set-primary", methods=["POST"])
def api_bns_set_primary():
    """Sets a registered .bct handle as the primary handle for an owner address."""
    if not check_rate_limit("bns_set_primary", limit=15, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    owner = str(data.get("owner", "") or "").strip()

    if not name or not owner:
        return api_response(False, message="Fields 'name' and 'owner' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    canonical_variants = [
        f"BNS_SET_PRIMARY:{norm}:{owner}",
        f"BNS_SET_PRIMARY:{name}:{owner}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, owner, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(owner, "bns_set_primary")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.bns_set_primary(
        name=name,
        owner=owner,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Set Primary: '{norm}' by {owner[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/validators/slash-evidence", methods=["POST"])
def api_submit_slash_evidence():
    """
    Permissionless on-chain equivocation fraud-proof endpoint (v2.32.0 / Audit #4).
    Accepts two conflicting signed attestations by the same validator at the same block height,
    verifies both ECDSA signatures, and enqueues an on-chain validator_slash transaction.
    """
    if not check_rate_limit("slash_evidence", limit=15, window_seconds=60):
        return api_response(False, message="Too many slash evidence submissions.", status=429)
    data = get_json_object()
    slashed_val = str(data.get("slashed_validator", "") or "").strip()
    pub_key = str(data.get("public_key", "") or "").strip()
    raw_b_idx = data.get("block_index", -1)
    if isinstance(raw_b_idx, bool):
        return api_response(False, message="Invalid block_index.", status=400)
    try:
        b_idx = int(raw_b_idx)
    except (TypeError, ValueError, OverflowError):
        return api_response(False, message="Invalid block_index.", status=400)
    ev_a = data.get("evidence_a")
    ev_b = data.get("evidence_b")
    if not slashed_val or not pub_key or b_idx < 0 or not isinstance(ev_a, dict) or not isinstance(ev_b, dict):
        return api_response(False, message="Fields 'slashed_validator', 'public_key', 'block_index', 'evidence_a', and 'evidence_b' are required.", status=400)

    ok, msg, res = blockchain.submit_slash_evidence(slashed_val, pub_key, b_idx, ev_a, ev_b)
    if not ok:
        return api_response(False, message=msg, status=400)
    return api_response(True, message=msg, data=res, status=201)


@app.route("/api/v1/bns/offer", methods=["POST"])
def api_bns_offer():
    """
    Submits a non-custodial offer/bid for any registered .bct handle.
    Signed by bidder: BNS_OFFER:{name}:{bidder}:{amount}
    """
    if not check_rate_limit("bns_offer", limit=15, window_seconds=60):
        return api_response(False, message="Too many offer requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    bidder = str(data.get("bidder", "") or "").strip()
    raw_amt = safe_float(data.get("amount"))
    if raw_amt is None or raw_amt < 0.1:
        return api_response(False, message="Fields 'name', 'bidder', and 'amount' (>= 0.10 BCT) are required.", status=400)
    amount = round(raw_amt, 4)

    if not name or not bidder:
        return api_response(False, message="Fields 'name', 'bidder', and positive 'amount' are required.", status=400)

    ttl_raw = data.get("ttl_seconds")
    ttl_seconds = None
    if ttl_raw is not None and str(ttl_raw).strip() != "":
        if isinstance(ttl_raw, bool):
            return api_response(False, message="Field 'ttl_seconds' must be an integer.", status=400)
        try:
            ttl_seconds = int(ttl_raw)
        except (ValueError, TypeError, OverflowError):
            return api_response(False, message="Field 'ttl_seconds' must be an integer.", status=400)
        max_offer_ttl = int(getattr(Config, "BNS_OFFER_MAX_TTL_SECONDS", 30 * 86400))
        ttl_seconds = max(300, min(ttl_seconds, max_offer_ttl))

    norm = blockchain._normalize_bns_name(name)
    amt_forms = [f"{amount}", f"{amount:.1f}", f"{amount:.2f}"]
    if amount == int(amount):
        amt_forms.insert(1, str(int(amount)))
    canonical_variants = []
    for nm in dict.fromkeys([norm, name]):
        for af in dict.fromkeys(amt_forms):
            canonical_variants.append(f"BNS_OFFER:{nm}:{bidder}:{af}")
            if ttl_seconds is not None:
                canonical_variants.append(f"BNS_OFFER:{nm}:{bidder}:{af}:{ttl_seconds}")
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, bidder, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(bidder, "bns_offer")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.bns_make_offer(
        name=norm,
        bidder=bidder,
        amount_bct=amount,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
        ttl_seconds=ttl_seconds,
    )
    if not success:
        return api_response(False, message=message, status=400)

    # Web push notification to domain owner
    owner = (result or {}).get("owner", "")
    if push_service and owner:
        try:
            push_service.send_push_to_wallet(
                owner,
                title=f"🏷️ New Offer for @{norm}!",
                body=f"{bidder[:8]}... submitted an offer of {amount:.2f} BCT for @{norm}.",
                url="/#bns",
                category="bns_offer"
            )
        except Exception as _p_err:
            logger.debug(f"Push dispatch error on bns offer: {_p_err}")

    logger.info(f"BNS Offer: {bidder[:8]}... offered {amount} BCT for '@{norm}'")
    return api_response(True, message=message, data=result, status=201)


@app.route("/api/v1/bns/offer/accept", methods=["POST"])
def api_bns_offer_accept():
    """
    Domain owner accepts an active offer.
    Signed by domain owner: BNS_ACCEPT_OFFER:{name}:{owner}:{offer_id}:{bidder}:{amount}
    """
    if not check_rate_limit("bns_offer_accept", limit=15, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    owner = str(data.get("owner", "") or "").strip()
    offer_id = str(data.get("offer_id", "") or "").strip()

    if not name or not owner or not offer_id:
        return api_response(False, message="Fields 'name', 'owner', and 'offer_id' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        rec = blockchain.bns_records.get(norm, {})
        offers = rec.get("offers", {}) if isinstance(rec, dict) else {}
        target_offer = dict(offers.get(offer_id, {})) if isinstance(offers, dict) and isinstance(offers.get(offer_id), dict) else {}
    bidder = target_offer.get("bidder", "")
    offer_amount = target_offer.get("amount", 0.0)

    canonical_variants = [
        f"BNS_ACCEPT_OFFER:{norm}:{owner}:{offer_id}:{bidder}:{offer_amount}",
        f"BNS_ACCEPT_OFFER:{norm}:{owner}:{offer_id}:{bidder}:{offer_amount:.1f}",
        f"BNS_ACCEPT_OFFER:{norm}:{owner}:{offer_id}:{bidder}:{offer_amount:.2f}",
        f"BNS_ACCEPT_OFFER:{name}:{owner}:{offer_id}:{bidder}:{offer_amount}",
        f"BNS_ACCEPT_OFFER:{norm}:{owner}:{offer_id}",
        f"BNS_ACCEPT_OFFER:{name}:{owner}:{offer_id}",
    ]
    if float(offer_amount).is_integer():
        canonical_variants.insert(1, f"BNS_ACCEPT_OFFER:{norm}:{owner}:{offer_id}:{bidder}:{int(offer_amount)}")
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, owner, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.bns_accept_offer(
        name=norm,
        owner=owner,
        offer_id=offer_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    # Web push notification to bidder whose offer was accepted
    if push_service and bidder:
        try:
            push_service.send_push_to_wallet(
                bidder,
                title=f"🎉 Your Offer for @{norm} Was Accepted!",
                body=f"Congratulations! Your offer for @{norm} was accepted and transferred to your wallet.",
                url="/#bns",
                category="bns_offer"
            )
        except Exception as _p_err:
            logger.debug(f"Push dispatch error on bns accept: {_p_err}")

    logger.info(f"BNS Offer Accepted: '{norm}' by owner {owner[:8]}... -> new owner {bidder[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/offer/cancel", methods=["POST"])
def api_bns_offer_cancel():
    """
    Cancels or rejects an active offer.
    Callable by bidder (cancel) or owner (reject).
    Signed by actor: BNS_CANCEL_OFFER:{name}:{actor}:{offer_id}
    """
    if not check_rate_limit("bns_offer_cancel", limit=20, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    actor = str(data.get("actor", "") or "").strip()
    offer_id = str(data.get("offer_id", "") or "").strip()

    if not name or not actor or not offer_id:
        return api_response(False, message="Fields 'name', 'actor', and 'offer_id' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        rec = blockchain.bns_records.get(norm, {})
        owner = rec.get("owner", "") if isinstance(rec, dict) else ""
        offers = rec.get("offers", {}) if isinstance(rec, dict) else {}
        target_offer = dict(offers.get(offer_id, {})) if isinstance(offers, dict) and isinstance(offers.get(offer_id), dict) else {}
    bidder = target_offer.get("bidder", "")

    canonical_variants = [
        f"BNS_CANCEL_OFFER:{norm}:{actor}:{offer_id}",
        f"BNS_CANCEL_OFFER:{name}:{actor}:{offer_id}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, actor, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    cd_err = check_wallet_cooldown(actor, "bns_cancel_offer")
    if cd_err:
        return api_response(cd_err[0], message=cd_err[1], status=cd_err[2])

    success, message, result = blockchain.bns_cancel_offer(
        name=norm,
        actor=actor,
        offer_id=offer_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    # If domain owner rejected the offer, notify bidder
    if actor == owner and push_service and bidder:
        try:
            push_service.send_push_to_wallet(
                bidder,
                title=f"❌ Your Offer for @{norm} Was Declined",
                body=f"The domain owner declined your offer for @{norm}.",
                url="/#bns",
                category="bns_offer"
            )
        except Exception as _p_err:
            logger.debug(f"Push dispatch error on bns reject: {_p_err}")

    logger.info(f"BNS Offer Cancelled/Rejected: '{norm}' offer {offer_id} by {actor[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/offer/expire", methods=["POST"])
def api_bns_offer_expire():
    """
    Reclaims escrowed BCT from an expired BNS offer (zero protocol fee).
    Callable by bidder or domain owner once expires_at has elapsed.
    Signed by actor: BNS_EXPIRE_OFFER:{name}:{actor}:{offer_id}
    """
    if not check_rate_limit("bns_offer_expire", limit=20, window_seconds=60):
        return api_response(False, message="Too many requests. Please wait a moment.", status=429)

    data = get_json_object()
    name = str(data.get("name", "") or "").strip()
    actor = str(data.get("actor", "") or "").strip()
    offer_id = str(data.get("offer_id", "") or "").strip()

    if not name or not actor or not offer_id:
        return api_response(False, message="Fields 'name', 'actor', and 'offer_id' are required.", status=400)

    norm = blockchain._normalize_bns_name(name)
    canonical_variants = [
        f"BNS_EXPIRE_OFFER:{norm}:{actor}:{offer_id}",
        f"BNS_EXPIRE_OFFER:{name}:{actor}:{offer_id}",
    ]
    auth_ok, auth_status, auth_err, signature, pub_key, signed_payload = resolve_authenticated_action(
        data, actor, canonical_variants
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    success, message, result = blockchain.bns_expire_offer(
        name=norm,
        actor=actor,
        offer_id=offer_id,
        signature=signature,
        public_key=pub_key,
        signed_payload=signed_payload,
    )
    if not success:
        return api_response(False, message=message, status=400)

    logger.info(f"BNS Offer Expired & Refunded: '{norm}' offer {offer_id} by {actor[:8]}...")
    return api_response(True, message=message, data=result, status=200)


@app.route("/api/v1/bns/offers/<name>", methods=["GET"])
def api_bns_get_domain_offers(name):
    """Returns all active and historical offers for a specific .bct domain name."""
    norm = blockchain._normalize_bns_name(name)
    data = blockchain.bns_get_offers(name=norm)
    return api_response(True, data=data)


@app.route("/api/v1/bns/my-offers/<address>", methods=["GET"])
def api_bns_get_my_offers(address):
    """Returns all received and sent offers for a specific wallet address."""
    clean_addr = str(address or "").strip()
    data = blockchain.bns_get_offers(address=clean_addr)
    return api_response(True, data=data)


# ══════════════════════════════════════════════════════
# 💱 Fiat On-Ramp & Buy/Sell Coin Trading (Disabled / Protected)
# ══════════════════════════════════════════════════════

@app.route("/api/v1/trade/config", methods=["GET"])
def api_trade_config():
    """Returns public trade parameters."""
    rates = {
        "USD": Config.BCT_PER_USD,
        "EUR": round(Config.BCT_PER_USD * 1.08, 4),
        "TRY": round(Config.BCT_PER_USD / 34.0, 4),
    }
    return api_response(True, data={
        "bct_per_usd": Config.BCT_PER_USD,
        "bct_price_usd": Config.BCT_PRICE_USD,
        "min_buy_usd": Config.MIN_BUY_USD,
        "max_buy_usd": Config.MAX_BUY_USD,
        "supported_currencies": ["USD", "EUR", "TRY"],
        "rates": rates,
    })


@app.route("/api/v1/trade/buy", methods=["POST"])
def api_trade_buy():
    # Permanently disabled; if ever re-enabled, MUST enforce resolve_authenticated_action() first.
    return api_response(False, message="Fiat trade endpoints are permanently disabled.", status=410)


@app.route("/api/v1/trade/sell", methods=["POST"])
def api_trade_sell():
    # Permanently disabled; if ever re-enabled, MUST enforce resolve_authenticated_action() first.
    return api_response(False, message="Fiat trade endpoints are permanently disabled.", status=410)


_trade_orders_presence_lock = threading.Lock()
_trade_orders_presence_cache: Dict[str, Any] = {"key": None, "has_orders": None, "checked_at": 0.0}


@app.route("/api/v1/trade/orders/<address>", methods=["GET"])
def api_trade_orders(address: str):
    """Returns buy & sell order history for a specific wallet address."""
    clean_addr = normalize_bct_address(address)
    if not is_valid_bct_address(clean_addr):
        return api_response(False, message="Invalid address syntax", status=400)

    storage = blockchain._get_storage() if hasattr(blockchain, "_get_storage") else None
    if storage is not None:
        cache_key = (id(blockchain), str(getattr(storage, "db_path", "")))
        now_ts = time.time()
        with _trade_orders_presence_lock:
            if (
                _trade_orders_presence_cache.get("key") == cache_key
                and _trade_orders_presence_cache.get("has_orders") is False
                and (now_ts - float(_trade_orders_presence_cache.get("checked_at", 0.0))) < 300.0
            ):
                return api_response(True, data={"address": clean_addr, "orders": []})
        try:
            conn = storage._connect()
            try:
                any_row = conn.execute(
                    "SELECT 1 FROM tx_lookup WHERE tx_type IN ('fiat_buy', 'token_sell') LIMIT 1;"
                ).fetchone()
                if any_row is None:
                    with _trade_orders_presence_lock:
                        _trade_orders_presence_cache.update({
                            "key": cache_key,
                            "has_orders": False,
                            "checked_at": now_ts,
                        })
                    return api_response(True, data={"address": clean_addr, "orders": []})
                addr_blocks = [
                    int(r["block_index"])
                    for r in conn.execute(
                        "SELECT DISTINCT block_index FROM tx_lookup "
                        "WHERE (sender = ? OR recipient = ?) AND tx_type IN ('fiat_buy', 'token_sell') "
                        "ORDER BY block_index DESC LIMIT 200;",
                        (clean_addr, clean_addr),
                    ).fetchall()
                ]
            finally:
                conn.close()
            if not addr_blocks:
                return api_response(True, data={"address": clean_addr, "orders": []})
            orders = []
            with blockchain.lock:
                blockchain._load_state(sweep_overdue=False)
                for b_idx in addr_blocks:
                    if 0 <= b_idx < len(blockchain.chain):
                        b = blockchain.chain[b_idx]
                        for tx in b.transactions:
                            if (tx.sender == clean_addr or tx.receiver == clean_addr) and tx.tx_type in ("fiat_buy", "token_sell"):
                                orders.append({
                                    "tx_hash": tx.hash(),
                                    "block_index": b.index,
                                    "type": tx.tx_type,
                                    "amount": tx.amount,
                                    "fee": tx.fee,
                                    "timestamp": tx.timestamp,
                                    "signature": tx.signature,
                                })
                                if len(orders) >= 200:
                                    break
                    if len(orders) >= 200:
                        break
            return api_response(True, data={"address": clean_addr, "orders": orders})
        except Exception:
            pass

    orders = []
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        for b in reversed(blockchain.chain):
            for tx in b.transactions:
                if (tx.sender == clean_addr or tx.receiver == clean_addr) and tx.tx_type in ("fiat_buy", "token_sell"):
                    orders.append({
                        "tx_hash": tx.hash(),
                        "block_index": b.index,
                        "type": tx.tx_type,
                        "amount": tx.amount,
                        "fee": tx.fee,
                        "timestamp": tx.timestamp,
                        "signature": tx.signature,
                    })
                    if len(orders) >= 200:
                        break
            if len(orders) >= 200:
                break
    return api_response(True, data={"address": clean_addr, "orders": orders})


# ══════════════════════════════════════════════════════
# 🔐 Admin API Key Guard
# ══════════════════════════════════════════════════════

def _require_admin_api_key() -> bool:
    provided = request.headers.get("X-API-Key", "").strip()
    if not provided or not Config.ADMIN_API_KEY:
        return False
    return secrets.compare_digest(provided, Config.ADMIN_API_KEY)


# ── Cross-Chain Bridge Endpoints (LockTrace L1 <-> EVM wBCT) ─────────────
_relayer_status_cache = {"data": None, "timestamp": 0}
_relayer_status_lock = threading.Lock()

def _fetch_relayer_public_status_locked(relayer_ttl: int) -> Dict[str, Any]:
    global _relayer_status_cache
    try:
        now = time.time()
        if _relayer_status_cache["data"] and (now - _relayer_status_cache["timestamp"] < relayer_ttl):
            return _relayer_status_cache["data"]

        relayer_address = (
            os.environ.get("RELAYER_PUBLIC_ADDRESS", "").strip()
            or "0x66eDD7782830b5f95d2c8EbDcdfF266646eA4ED3"
        )

        bal_eth = 0.0
        bal_wei = 0
        quorum_required = None
        active_relayer_count = None
        try:
            base_rpc = getattr(Config, "BASE_RPC_URL", "https://mainnet.base.org")
            wbct_addr = getattr(Config, "WBCT_CONTRACT_ADDRESS", "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28")
            batch_payload = json.dumps([
                {"jsonrpc": "2.0", "method": "eth_getBalance", "params": [relayer_address, "latest"], "id": 1},
                {"jsonrpc": "2.0", "method": "eth_call", "params": [{"to": wbct_addr, "data": "0x99c1aadc"}, "latest"], "id": 2},
                {"jsonrpc": "2.0", "method": "eth_call", "params": [{"to": wbct_addr, "data": "0x68de8612"}, "latest"], "id": 3},
            ]).encode("utf-8")
            req = urllib.request.Request(
                base_rpc,
                data=batch_payload,
                headers={"Content-Type": "application/json", "User-Agent": "LockTrace-Explorer/1.0"}
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                res_list = json.loads(resp.read().decode("utf-8"))
                if isinstance(res_list, dict):
                    res_list = [res_list]
                by_id = {item.get("id"): item for item in res_list if isinstance(item, dict)}
                hex_bal = (by_id.get(1) or {}).get("result", "0x0")
                if isinstance(hex_bal, str) and hex_bal.startswith("0x"):
                    bal_wei = int(hex_bal, 16)
                    bal_eth = bal_wei / 1e18
                hex_q = (by_id.get(2) or {}).get("result")
                if isinstance(hex_q, str) and hex_q.startswith("0x") and len(hex_q) > 2:
                    quorum_required = int(hex_q, 16)
                hex_a = (by_id.get(3) or {}).get("result")
                if isinstance(hex_a, str) and hex_a.startswith("0x") and len(hex_a) > 2:
                    active_relayer_count = int(hex_a, 16)
        except Exception as e:
            logger.warning(f"Failed to query relayer balance: {e}")
            if _relayer_status_cache["data"]:
                return _relayer_status_cache["data"]

        eth_usd_price = _get_cached_eth_usd_price()
        bal_usd = round(bal_eth * eth_usd_price, 2) if eth_usd_price > 0 else 0.0
        is_operational = bal_eth >= 0.000001
        quorum_mode = (
            f"{quorum_required}-of-{active_relayer_count}"
            if (quorum_required is not None and active_relayer_count is not None)
            else None
        )
        status_data = {
            "relayer_address": relayer_address,
            "balance_eth": float(bal_eth),
            "balance_usd": bal_usd,
            "balance_usd_formatted": f"${bal_usd:.2f}" if eth_usd_price > 0 else "",
            "balance_wei": bal_wei,
            "balance_formatted": f"{bal_eth:.6f} ETH",
            "is_operational": is_operational,
            "status_label": "Operational" if is_operational else "Low Gas (Funding Required)",
            "quorum_required": quorum_required,
            "active_relayer_count": active_relayer_count,
            "quorum_mode": quorum_mode,
            "chain_id": 8453,
            "chain_name": "Base Mainnet",
            "basescan_url": f"https://basescan.org/address/{relayer_address}",
            "updated_at": now
        }
        _relayer_status_cache = {"data": status_data, "timestamp": now}
        return status_data
    finally:
        _relayer_status_lock.release()


def get_relayer_public_status(force_refresh: bool = False) -> Dict[str, Any]:
    now = time.time()
    cached = _relayer_status_cache["data"]
    if not force_refresh and cached and (now - _relayer_status_cache["timestamp"] < 10):
        return cached

    if not _relayer_status_lock.acquire(blocking=False):
        if cached:
            return cached
        _relayer_status_lock.acquire()

    relayer_ttl = 10 if force_refresh else 15
    if cached and not force_refresh:
        try:
            _TELEMETRY_EXECUTOR.submit(_fetch_relayer_public_status_locked, relayer_ttl)
        except Exception:
            _relayer_status_lock.release()
        return cached

    return _fetch_relayer_public_status_locked(relayer_ttl)


@app.route("/api/v1/bridge/config", methods=["GET"])
def api_bridge_config():
    cfg = bridge_manager.get_bridge_config()
    cfg["relayer"] = get_relayer_public_status()
    return api_response(True, data=cfg)


@app.route("/api/v1/bridge/relayer", methods=["GET"])
def api_bridge_relayer():
    wants_refresh = request.args.get("refresh", "").lower() in ("1", "true")
    force = wants_refresh and _allow_telemetry_force_refresh(_relayer_status_cache.get("timestamp", 0.0))
    return api_response(True, data=get_relayer_public_status(force_refresh=force))


def _validate_mempool_lock_tx(tx_hash: str, expected_sender: str = "") -> Tuple[bool, str]:
    """
    Read-only check: if `tx_hash` is still pending in the mempool it must be a transfer to the official
    BRIDGE_VAULT_ADDRESS from `expected_sender`. NEVER mutates the transaction (hash/extra_data are immutable
    after admission; the EVM destination is authenticated by the owner-signed bridge order instead).
    """
    clean_hash = (tx_hash or "").strip().lower()
    if not clean_hash:
        return True, ""
    clean_sender = normalize_bct_address(expected_sender) if expected_sender else ""
    with blockchain.lock:
        blockchain._load_state(sweep_overdue=False)
        for tx in list(getattr(blockchain, "pending_transactions", [])):
            if tx.hash().lower() != clean_hash:
                continue
            if normalize_bct_address(tx.receiver) != BRIDGE_VAULT_ADDRESS:
                return False, f"Transaction recipient must be the official Bridge Vault ({BRIDGE_VAULT_ADDRESS})."
            if clean_sender and normalize_bct_address(tx.sender) != clean_sender:
                return False, "Transaction sender does not match the bridge order BCT wallet address."
            return True, ""
    return True, ""


def _verify_l1_bridge_lock_tx(
    tx_hash_l1: str,
    expected_sender: str,
    expected_amount: float,
    allow_mempool: bool = False,
    expected_evm_address: str = "",
) -> Tuple[bool, str]:
    """
    Cryptographically verifies that a LockTrace Layer-1 transaction genuinely transferred
    `expected_amount` BCT from `expected_sender` to `BRIDGE_VAULT_ADDRESS`.
    Prevents forged L1_TO_EVM bridge confirmations.
    """
    clean_hash = (tx_hash_l1 or "").strip().lower()
    if not clean_hash or len(clean_hash) != 64:
        return False, "Invalid Layer-1 transaction hash format (64 hex chars required)."

    tx_obj = blockchain.get_tx_by_hash(clean_hash)
    if not tx_obj:
        return False, "Layer-1 lock transaction not found on LockTrace blockchain or mempool."

    tx_status = str(tx_obj.get("status", "")).lower()
    if allow_mempool:
        if tx_status not in ("confirmed", "mempool"):
            return False, "Layer-1 lock transaction status is invalid."
    elif tx_status != "confirmed" or tx_obj.get("block_index") is None:
        return False, "Layer-1 lock transaction is still unconfirmed in mempool. Please wait for block confirmation."

    if str(tx_obj.get("tx_type", "")) != "transfer":
        return False, "Referenced Layer-1 transaction is not a standard BCT transfer."

    receiver = str(tx_obj.get("receiver") or tx_obj.get("recipient") or "").strip()
    if receiver != BRIDGE_VAULT_ADDRESS:
        return False, f"Transaction recipient must be the official Bridge Vault ({BRIDGE_VAULT_ADDRESS})."

    sender = str(tx_obj.get("sender") or "").strip()
    if expected_sender and sender.lower() != expected_sender.strip().lower():
        return False, "Transaction sender does not match the bridge order BCT wallet address."

    from decimal import Decimal as _D
    _q = _D("0.00000001")
    actual_amount = float(tx_obj.get("amount") or 0.0)
    if _D(str(actual_amount)).quantize(_q) != _D(str(float(expected_amount))).quantize(_q):
        return False, f"Locked amount mismatch: expected {expected_amount:.8f} BCT, found {actual_amount:.8f} BCT."

    clean_exp_evm = (expected_evm_address or "").strip().lower()
    if clean_exp_evm:
        tx_extra = tx_obj.get("extra_data") if isinstance(tx_obj.get("extra_data"), dict) else {}
        onchain_evm = str(tx_extra.get("evm_address") or "").strip().lower()
        if onchain_evm and EVM_ADDRESS_RE.match(onchain_evm) and onchain_evm != clean_exp_evm:
            return False, f"Layer-1 lock transaction is already bound to a different EVM destination ({onchain_evm})."

    return True, "Verified"


@app.route("/api/v1/bridge/order", methods=["POST"])
def api_bridge_create_order():
    if not check_rate_limit("bridge_create", limit=15, window_seconds=60):
        return api_response(False, message="Too many bridge requests. Please wait.", status=429)

    payload = get_json_object()
    direction = str(payload.get("direction", "L1_TO_EVM")).strip().upper()
    bct_address = str(payload.get("bct_address", "")).strip()
    if bct_address.upper().startswith("BCT") and len(bct_address) == 43:
        bct_address = "BCT" + bct_address[3:].lower()
    evm_address = str(payload.get("evm_address", "")).strip()
    chain = str(payload.get("chain", "base")).strip().lower() or "base"
    if chain != "base":
        return api_response(False, message=f"Unsupported or inactive bridge chain '{chain}'. Only 'base' (Base Mainnet) is currently active.", status=400)
    tx_hash_l1 = str(payload.get("tx_hash_l1", "")).strip().lower()
    tx_hash_evm = str(payload.get("tx_hash_evm", "")).strip().lower()

    amount_bct = safe_float(payload.get("amount"))
    if amount_bct is None or amount_bct <= 0:
        return api_response(False, message="Invalid transfer amount.", status=400)

    # F-10: orders are bound to the wallet owner's signature (BCT address + EVM destination + amount + chain)
    order_canonical = f"BRIDGE_ORDER:{direction}:{bct_address}:{evm_address.lower()}:{amount_bct:.8f}:{chain}"
    ok_auth, auth_status, auth_err, order_sig, order_pub, order_signed = resolve_authenticated_action(payload, bct_address, order_canonical)
    if not ok_auth:
        return api_response(False, message=auth_err or "Wallet signature required to create bridge orders.", status=auth_status)

    l1_confirmed = False
    if direction == "L1_TO_EVM" and tx_hash_l1:
        ok_lock, lock_err = _verify_l1_bridge_lock_tx(
            tx_hash_l1, bct_address, amount_bct, allow_mempool=True, expected_evm_address=evm_address
        )
        if not ok_lock:
            return api_response(False, message=lock_err, status=400)
        tx_obj_chk = blockchain.get_tx_by_hash(tx_hash_l1)
        l1_confirmed = bool(tx_obj_chk and str(tx_obj_chk.get("status", "")).lower() == "confirmed")
        if not l1_confirmed:
            ok_mp, mp_err = _validate_mempool_lock_tx(tx_hash_l1, expected_sender=bct_address)
            if not ok_mp:
                return api_response(False, message=mp_err, status=400)
    elif direction == "EVM_TO_L1" and tx_hash_evm:
        return api_response(False, message="EVM burn claims must be submitted via /api/v1/bridge/claim_burn for on-chain Base verification.", status=400)

    result = bridge_manager.create_bridge_order(
        direction=direction,
        bct_address=bct_address,
        evm_address=evm_address,
        amount_bct=amount_bct,
        chain=chain,
        tx_hash_l1=tx_hash_l1,
        tx_hash_evm=tx_hash_evm,
        l1_confirmed=l1_confirmed,
        order_payload=order_signed,
        order_signature=order_sig,
        order_pubkey=order_pub,
    )

    if not result.get("success"):
        return api_response(False, message=result.get("error", "Bridge order creation failed"), status=400)

    if tx_hash_l1 and isinstance(result.get("data"), dict):
        result["data"].setdefault("tx_hash_l1", tx_hash_l1)

    logger.info(f"Cross-Chain Bridge Order Created: {result['data']['bridge_id']} [{direction}] {amount_bct} BCT -> {evm_address}")
    return api_response(True, data=result["data"], status=201)


@app.route("/api/v1/bridge/status/<bridge_id>", methods=["GET"])
def api_bridge_get_status(bridge_id: str):
    if not check_rate_limit("bridge_status", limit=60, window_seconds=60):
        return api_response(False, message="Bridge status query rate limit exceeded.", status=429)
    clean_id = (bridge_id or "").strip()
    st = bridge_manager.get_bridge_status(clean_id)
    if not st:
        return api_response(False, message="Bridge transaction not found.", status=404)
    safe_st = dict(st)
    safe_st.pop("error_message", None)
    return api_response(True, data=safe_st)


@app.route("/api/v1/bridge/history/<address>", methods=["GET"])
def api_bridge_get_history(address: str):
    if not check_rate_limit("bridge_history", limit=60, window_seconds=60):
        return api_response(False, message="Bridge history query rate limit exceeded.", status=429)
    clean_addr = (address or "").strip()
    if not clean_addr:
        return api_response(False, message="Address required.", status=400)
    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    limit = safe_int(request.args.get("limit", 20), default=20, min_val=1, max_val=100)
    history, total = bridge_manager.history_page(clean_addr, page, limit,
                                                  request.args.get("status", ""), request.args.get("direction", ""))
    safe_history = []
    for item in history:
        d = dict(item)
        d.pop("error_message", None)
        safe_history.append(d)
    return api_response(True, data={"orders": safe_history, "total": total, "page": page,
                                   "total_pages": max(1, (total + limit - 1) // limit)})


@app.route("/api/v1/bridge/base-transactions", methods=["GET"])
def api_bridge_base_transactions():
    """
    Returns verified Base L2 wBCT transactions and bridge activities so users
    can inspect Base activity directly within LockTrace Explorer without navigating to BaseScan.
    """
    if not check_rate_limit("bridge_base_txs", limit=60, window_seconds=60):
        return api_response(False, message="Bridge transactions query rate limit exceeded.", status=429)
    limit = safe_int(request.args.get("limit", 50), default=50, min_val=1, max_val=200)
    filter_addr = str(request.args.get("address", "")).strip().lower()

    page = safe_int(request.args.get("page", 1), default=1, min_val=1, max_val=100000)
    raw_txs, total = bridge_manager.history_page(filter_addr, page, limit)

    contract_addr = bridge_manager.get_bridge_config().get("wbct_contract_address", Config.WBCT_CONTRACT_ADDRESS)
    formatted_txs = []

    for tx in raw_txs:
        evm_hash = str(tx.get("tx_hash_evm") or "").strip()
        if evm_hash and not evm_hash.startswith("0x") and len(evm_hash) == 64:
            evm_hash = f"0x{evm_hash}"

        direction = tx.get("direction", "L1_TO_EVM")
        event_type = "Base wBCT Mint (Bridge In)" if direction == "L1_TO_EVM" else "Base wBCT Burn (Unlock to L1)"

        formatted_txs.append({
            "bridge_id": tx.get("bridge_id"),
            "direction": direction,
            "event_type": event_type,
            "status": tx.get("status"),
            "bct_address": tx.get("bct_address"),
            "evm_address": tx.get("evm_address"),
            "chain": tx.get("chain", "base"),
            "amount": float(tx.get("amount_bct", 0.0)),
            "fee": float(tx.get("fee_bct", 0.0) or 0.0),
            "net_amount": float(tx.get("net_amount", 0.0) or 0.0),
            "tx_hash_l1": tx.get("tx_hash_l1"),
            "tx_hash_evm": evm_hash if evm_hash else None,
            "basescan_tx_url": f"https://basescan.org/tx/{evm_hash}" if evm_hash and evm_hash.startswith("0x") else None,
            "basescan_token_url": f"https://basescan.org/token/{contract_addr}",
            "contract_address": contract_addr,
            "created_at": tx.get("created_at"),
            "updated_at": tx.get("updated_at")
        })

    return api_response(True, data={
        "transactions": formatted_txs,
        "total": total, "page": page, "total_pages": max(1, (total + limit - 1) // limit),
        "contract_address": contract_addr,
        "chain_id": 8453,
        "chain_name": "Base Mainnet",
        "basescan_contract_url": f"https://basescan.org/token/{contract_addr}",
        "relayer": get_relayer_public_status()
    })


@app.route("/api/v1/bridge/confirm", methods=["POST"])
def api_bridge_confirm():
    if not check_rate_limit("bridge_confirm", limit=20, window_seconds=60):
        return api_response(False, message="Too many bridge confirmation requests. Please wait.", status=429)

    payload = get_json_object()
    bridge_id = str(payload.get("bridge_id", "")).strip()
    tx_hash = str(payload.get("tx_hash", "")).strip().lower()
    if not bridge_id or not tx_hash:
        return api_response(False, message="bridge_id and tx_hash are required.", status=400)

    order = bridge_manager.get_bridge_status(bridge_id)
    if not order:
        return api_response(False, message="Bridge transaction not found.", status=404)
    if str(order.get("direction", "")).upper() != "L1_TO_EVM":
        return api_response(False, message="Only L1_TO_EVM orders can be confirmed with an L1 lock hash.", status=400)
    if str(order.get("status", "")).upper() != "PENDING":
        return api_response(False, message=f"Bridge order is already {order.get('status')}.", status=400)

    order_bct_addr = normalize_bct_address(str(order.get("bct_address", "")))
    confirm_canonical = [
        f"BRIDGE_CONFIRM:{bridge_id}:{tx_hash}",
        f"BRIDGE_CONFIRM:{tx_hash}",
    ]
    auth_ok, auth_status, auth_err, _sig, _pub, _signed = resolve_authenticated_action(
        payload, order_bct_addr, confirm_canonical, require_nonce=False
    )
    if not auth_ok:
        return api_response(False, message=auth_err or "Wallet signature required to confirm bridge order.", status=auth_status)

    order_evm = str(order.get("evm_address", "") or "").strip().lower()
    ok_lock, lock_err = _verify_l1_bridge_lock_tx(
        tx_hash_l1=tx_hash,
        expected_sender=order_bct_addr,
        expected_amount=float(order.get("amount_bct", 0.0)),
        expected_evm_address=order_evm,
    )
    if not ok_lock:
        return api_response(False, message=lock_err, status=400)

    res = bridge_manager.confirm_l1_lock(bridge_id, tx_hash)
    if not res.get("success"):
        return api_response(False, message=res.get("error", "Verification failed"), status=400)
    return api_response(True, data=res)


@app.route("/api/v1/bridge/resume-held", methods=["POST"])
def api_bridge_resume_held():
    """
    Allows the authenticated L1 wallet owner to cryptographically sign and resume
    a HELD legacy L1_TO_EVM bridge order (e.g. created before owner-signature storage),
    binding (bct_address, evm_address, amount_bct, chain) so the relayer can mint safely.
    """
    if not check_rate_limit("bridge_resume_held", limit=10, window_seconds=60):
        return api_response(False, message="Too many bridge resume requests. Please wait.", status=429)

    payload = get_json_object()
    bridge_id = str(payload.get("bridge_id", "") or "").strip()
    if not bridge_id:
        return api_response(False, message="bridge_id is required.", status=400)

    order = bridge_manager.get_bridge_status(bridge_id)
    if not order:
        return api_response(False, message="Bridge transaction not found.", status=404)
    if str(order.get("direction", "")).upper() != "L1_TO_EVM":
        return api_response(False, message="Only L1_TO_EVM orders can be resumed.", status=400)
    if str(order.get("status", "")).upper() != "HELD":
        return api_response(False, message=f"Bridge order is not HELD (status: {order.get('status')}).", status=400)

    order_bct_addr = normalize_bct_address(str(order.get("bct_address", "") or ""))
    order_evm = str(order.get("evm_address", "") or "").strip().lower()
    order_chain = str(order.get("chain", "base") or "base").strip()
    order_amt = float(order.get("amount_bct", 0.0) or 0.0)
    tx_hash_l1 = str(order.get("tx_hash_l1", "") or "").strip().lower()
    if not order_bct_addr or not re.fullmatch(r"0x[0-9a-f]{40}", order_evm) or order_amt <= 0 or not tx_hash_l1:
        return api_response(False, message="Held order metadata is incomplete.", status=400)

    order_canonical = f"BRIDGE_ORDER:L1_TO_EVM:{order_bct_addr}:{order_evm}:{order_amt:.8f}:{order_chain}"
    ok_auth, auth_status, auth_err, order_sig, order_pub, order_signed = resolve_authenticated_action(
        payload, order_bct_addr, order_canonical
    )
    if not ok_auth:
        return api_response(False, message=auth_err or "Owner wallet signature required to resume held order.", status=auth_status)

    ok_lock, lock_err = _verify_l1_bridge_lock_tx(
        tx_hash_l1=tx_hash_l1,
        expected_sender=order_bct_addr,
        expected_amount=order_amt,
        allow_mempool=True,
        expected_evm_address=order_evm,
    )
    if not ok_lock:
        return api_response(False, message=lock_err, status=400)

    tx_obj_chk = blockchain.get_tx_by_hash(tx_hash_l1)
    l1_confirmed = bool(tx_obj_chk and str(tx_obj_chk.get("status", "")).lower() == "confirmed")

    res = bridge_manager.resume_held_order(
        bridge_id=bridge_id,
        order_payload=order_signed,
        order_signature=order_sig,
        order_pubkey=order_pub,
        l1_confirmed=l1_confirmed,
    )
    if not res.get("success"):
        return api_response(False, message=res.get("error", "Unable to resume held order."), status=400)
    return api_response(True, message="Bridge order signed and queued for automatic minting.", data=res)


_BRIDGE_CLAIM_LOCK = threading.Lock()
_BRIDGE_CLAIMS_IN_FLIGHT = set()
_BRIDGE_CLAIM_SEMAPHORE = threading.BoundedSemaphore(3)  # O5: prevent RPC verification from starving all gunicorn threads
_BRIDGE_CLAIM_NEG_CACHE: Dict[str, Tuple[float, str]] = {}  # evm_tx_hash -> (expires_at, reason)


@app.route("/api/v1/bridge/claim_burn", methods=["POST"])
def api_bridge_claim_burn():
    """
    Called after a user burns wBCT on Base Mainnet via `burnToBridge`.
    Verifies parameters and executes immediate 1:1 unlock on LockTrace Layer-1.
    """
    claim_ip = get_client_ip()
    claim_limit = 60 if claim_ip in ("127.0.0.1", "::1", "localhost") else 6
    if not check_rate_limit("bridge_claim_burn", limit=claim_limit, window_seconds=60):
        return api_response(False, message="Too many unlock requests. Please wait.", status=429)

    payload = get_json_object()
    evm_tx_hash = str(payload.get("evm_tx_hash", "")).strip().lower()
    bct_address = str(payload.get("bct_address", "")).strip()
    if bct_address.upper().startswith("BCT") and len(bct_address) == 43:
        bct_address = "BCT" + bct_address[3:].lower()
    evm_sender = str(payload.get("evm_sender", "")).strip().lower()
    safe_sender = evm_sender if (evm_sender.startswith("0x") and len(evm_sender) == 42) else "0x0000000000000000000000000000000000000000"

    amount_bct = safe_float(payload.get("amount"))
    if amount_bct is None or amount_bct <= 0:
        return api_response(False, message="Invalid transfer amount.", status=400)

    if not evm_tx_hash or not evm_tx_hash.startswith("0x") or len(evm_tx_hash) != 66:
        return api_response(False, message="Invalid Base EVM transaction hash (0x... 66 characters required).", status=400)

    if not (bct_address.startswith("BCT") and len(bct_address) == 43) or not re.match(r"^BCT[0-9a-fA-F]{40}$", bct_address) or re.match(r"^BCT0{40}$", bct_address, re.IGNORECASE):
        return api_response(False, message="Invalid or reserved LockTrace BCT recipient address.", status=400)

    if blockchain.is_wallet_burned(bct_address):
        return api_response(False, message="Recipient wallet has been permanently burned and cannot receive bridge unlocks.", status=403)

    if amount_bct < 1.0:
        return api_response(False, message="Minimum EVM->L1 bridge burn amount is 1.00 BCT.", status=400)

    raw_log_idx = payload.get("evm_log_index")
    req_log_idx = None
    if raw_log_idx is not None and str(raw_log_idx).strip() != "":
        if isinstance(raw_log_idx, bool):
            return api_response(False, message="Invalid evm_log_index (non-negative integer required).", status=400)
        try:
            req_log_idx = max(0, int(raw_log_idx))
        except (TypeError, ValueError, OverflowError):
            return api_response(False, message="Invalid evm_log_index (non-negative integer required).", status=400)

    claim_key = (evm_tx_hash, req_log_idx if req_log_idx is not None else 0)
    flight_key = (evm_tx_hash, req_log_idx)
    neg_cache_key = (evm_tx_hash, req_log_idx, bct_address.lower(), f"{amount_bct:.8f}")
    now_ts = time.time()
    # Concurrency Lock + Tuple-Scoped Negative Cache (prevents unauthenticated griefing across recipients/amounts)
    with _BRIDGE_CLAIM_LOCK:
        neg_entry = _BRIDGE_CLAIM_NEG_CACHE.get(neg_cache_key)
        if neg_entry and neg_entry[0] > now_ts:
            return api_response(False, message=neg_entry[1], status=400)
        _prune_bounded_dict(_BRIDGE_CLAIM_NEG_CACHE, 2000, lambda entry: entry[0] <= now_ts)
        in_flight_conflict = (
            claim_key in _BRIDGE_CLAIMS_IN_FLIGHT
            or flight_key in _BRIDGE_CLAIMS_IN_FLIGHT
            or (evm_tx_hash, None) in _BRIDGE_CLAIMS_IN_FLIGHT
            or (req_log_idx is None and any(k[0] == evm_tx_hash for k in _BRIDGE_CLAIMS_IN_FLIGHT))
        )
        if in_flight_conflict:
            return api_response(False, message="This EVM burn transaction is currently being processed.", status=409)
        _BRIDGE_CLAIMS_IN_FLIGHT.add(claim_key)
        _BRIDGE_CLAIMS_IN_FLIGHT.add(flight_key)

    acquired_sem = _BRIDGE_CLAIM_SEMAPHORE.acquire(blocking=False)
    if not acquired_sem:
        with _BRIDGE_CLAIM_LOCK:
            _BRIDGE_CLAIMS_IN_FLIGHT.discard(claim_key)
            _BRIDGE_CLAIMS_IN_FLIGHT.discard(flight_key)
        return api_response(
            False,
            message="Bridge verification queue is busy. Please retry in a few seconds.",
            status=503,
        )

    try:
        # 1. Cryptographic On-Chain Verification on Base Mainnet BEFORE writing to DB (prevents front-running DB poisoning)
        verified, v_msg, event_data = verify_evm_burn_receipt(
            evm_tx_hash=evm_tx_hash,
            expected_recipient=bct_address,
            expected_amount=amount_bct,
            wbct_contract=Config.WBCT_CONTRACT_ADDRESS,
            rpc_url=Config.BASE_RPC_URL,
            expected_log_index=req_log_idx,
        )
        resolved_log_idx = (
            int(event_data["log_index"])
            if isinstance(event_data, dict) and event_data.get("log_index") is not None
            else (req_log_idx if req_log_idx is not None else 0)
        )

        # 0. O(1) indexed check if this (evm_tx_hash, resolved_log_idx) has already been unlocked on-chain
        with blockchain.lock:
            blockchain._load_state(sweep_overdue=False)
            already_done, _already_mempool = blockchain.has_bridge_unlock(evm_tx_hash, resolved_log_idx)
        if already_done:
            with bridge_manager._get_connection() as conn:
                conn.execute(
                    "UPDATE bridge_transactions SET status = 'COMPLETED', updated_at = ? "
                    "WHERE lower(tx_hash_evm) = lower(?) AND COALESCE(evm_log_index, 0) = ? AND direction = 'EVM_TO_L1'",
                    (time.time(), evm_tx_hash, resolved_log_idx),
                )
            return api_response(True, data={
                "already_unlocked": True,
                "evm_tx_hash": evm_tx_hash,
                "evm_log_index": resolved_log_idx,
                "recipient": bct_address,
                "message": "This EVM burn transaction has already been unlocked on LockTrace."
            }, status=200)

        if not verified:
            if event_data.get("network_error"):
                # Fail-closed: NEVER unlock L1 funds without cryptographic on-chain Base receipt verification
                return api_response(False, data={"retryable": True}, message=f"Base RPC temporarily unreachable ({v_msg}). Please retry shortly.", status=503)
            elif is_transient_bridge_error(v_msg) or "confirmation" in v_msg.lower() or event_data.get("confirmations") is not None:
                # Only persist PENDING order when the Base BurnedToBridge log itself was decoded & verified
                bridge_id = ""
                if (
                    event_data.get("confirmations") is not None
                    and event_data.get("recipient")
                    and event_data.get("amount_bct")
                ):
                    verified_rec = normalize_bct_address(str(event_data["recipient"]))
                    verified_amt = float(event_data["amount_bct"])
                    verified_snd = str(event_data.get("sender") or safe_sender).strip().lower()
                    order_res = bridge_manager.create_bridge_order(
                        direction="EVM_TO_L1",
                        bct_address=verified_rec,
                        evm_address=verified_snd,
                        amount_bct=verified_amt,
                        chain="base",
                        tx_hash_evm=evm_tx_hash,
                        allow_verified_burn_override=True,
                        evm_log_index=resolved_log_idx,
                    )
                    bridge_id = order_res.get("data", {}).get("bridge_id", "") if order_res.get("success") else ""
                    if bridge_id:
                        with bridge_manager._get_connection() as conn:
                            conn.execute(
                                "UPDATE bridge_transactions SET status = 'PENDING', error_message = ?, updated_at = ? WHERE bridge_id = ?",
                                (f"Awaiting Base confirmations: {v_msg}", time.time(), bridge_id)
                            )
                return api_response(False, data={
                    "retryable": True,
                    "bridge_id": bridge_id,
                    "confirmations": event_data.get("confirmations", 0),
                    "required": event_data.get("required", 12)
                }, message=f"Awaiting Base confirmations ({v_msg}). Your transaction has been recorded and will be completed automatically by the relayer.", status=409)
            else:
                err_msg = f"Burn could not be verified on Base Mainnet: {v_msg}"
                with _BRIDGE_CLAIM_LOCK:
                    _BRIDGE_CLAIM_NEG_CACHE[neg_cache_key] = (time.time() + 15.0, err_msg)
                return api_response(False, message=err_msg, status=400)
        else:
            verified_sender = str(event_data.get("sender") or "").strip().lower()
            if verified_sender.startswith("0x") and len(verified_sender) == 42:
                safe_sender = verified_sender
            if event_data.get("recipient"):
                bct_address = normalize_bct_address(str(event_data["recipient"]))
            if event_data.get("amount_bct"):
                amount_bct = float(event_data["amount_bct"])

        # 2. Register verified order in bridge_manager (keyed by (tx_hash_evm, resolved_log_idx))
        order_res = bridge_manager.create_bridge_order(
            direction="EVM_TO_L1",
            bct_address=bct_address,
            evm_address=safe_sender,
            amount_bct=amount_bct,
            chain="base",
            tx_hash_evm=evm_tx_hash,
            allow_verified_burn_override=True,
            evm_log_index=resolved_log_idx,
        )
        bridge_id = order_res.get("data", {}).get("bridge_id", "") if order_res.get("success") else ""

        # 3. Execute on-chain Layer-1 unlock (transfers BCT to user and seals block)
        ok, msg, tx_data = blockchain.execute_bridge_unlock(
            recipient_address=bct_address,
            amount_bct=amount_bct,
            evm_tx_hash=evm_tx_hash,
            evm_sender=safe_sender,
            evm_log_index=resolved_log_idx,
        )

        if not ok:
            if "daha önce" in msg or "already" in msg:
                if bridge_id:
                    bridge_manager.complete_bridge(bridge_id, tx_hash_evm=evm_tx_hash)
                return api_response(True, data={
                    "already_unlocked": True,
                    "evm_tx_hash": evm_tx_hash,
                    "message": msg
                }, status=200)
            elif is_transient_bridge_error(msg):
                # F-08: pending / mempool / reserve / RPC conditions are retryable, never FAILED
                return api_response(False, message=msg, status=409)
            else:
                if bridge_id:
                    with bridge_manager._get_connection() as conn:
                        conn.execute("UPDATE bridge_transactions SET status = 'FAILED', error_message = ?, updated_at = ? WHERE bridge_id = ?", (msg, time.time(), bridge_id))
                return api_response(False, message=msg, status=400)

        # 4. Mark bridge order as completed in bridge database (including L1 unlock tx hash)
        if bridge_id:
            bridge_manager.complete_bridge(
                bridge_id,
                tx_hash_evm=evm_tx_hash,
                tx_hash_l1=(tx_data or {}).get("tx_hash", ""),
            )

        logger.info(f"Cross-Chain Bridge EVM->L1 Unlock Successful: {amount_bct} BCT to {bct_address} (EVM Tx: {evm_tx_hash})")
        return api_response(True, data={
            "bridge_id": bridge_id,
            "l1_tx_hash": tx_data.get("tx_hash"),
            "evm_tx_hash": evm_tx_hash,
            "recipient": bct_address,
            "amount": amount_bct,
            "block_index": tx_data.get("block_index"),
            "new_balance": tx_data.get("new_balance"),
            "message": msg
        }, status=200)
    finally:
        if acquired_sem:
            _BRIDGE_CLAIM_SEMAPHORE.release()
        with _BRIDGE_CLAIM_LOCK:
            _BRIDGE_CLAIMS_IN_FLIGHT.discard(claim_key)
            _BRIDGE_CLAIMS_IN_FLIGHT.discard(flight_key)



# ══════════════════════════════════════════════════════════════════════
# ON-CHAIN PHOTOS
# ══════════════════════════════════════════════════════════════════════
import core.consensus_rules as _photo_consensus
from core.blockchain import _USER_TEXT_FORBIDDEN_RE as _PHOTO_TEXT_FORBIDDEN_RE
from core.photo_format import CODEC_NAMES, PhotoFormatError, describe_photo, detect_raw_codec
from core.photo_gate import PhotoGate
from core.photo_moderation import (
    FREE_REJECTIONS as _PHOTO_FREE_REJECTIONS,
    PhotoCheckClient,
    PhotoCheckInvalid,
    PhotoCheckUnavailable,
    PhotoRulesStore,
    decide as decide_photo,
    rejection_message as photo_rejection_message,
)

_PHOTO_LOCK = threading.Lock()
_PHOTO_INFLIGHT_LOCK = threading.Lock()
_photo_inflight_wallets: set = set()
_PHOTO_RULES: Optional[PhotoRulesStore] = None
_PHOTO_CHECK: Optional[PhotoCheckClient] = None
_PHOTO_GATE: Tuple[bool, Optional[PhotoGate]] = (False, None)
_PHOTO_ID_RE = re.compile(r"[0-9a-f]{64}")
_WITHHELD_CACHE_KEY: Tuple[str, int, int] = ("", -1, -1)
_WITHHELD_CACHE_IDS: frozenset = frozenset()


def _get_photo_rules() -> PhotoRulesStore:
    global _PHOTO_RULES
    db_path = os.path.join(blockchain._get_active_data_dir(), "photo_rules.db")
    with _PHOTO_LOCK:
        if _PHOTO_RULES is None or _PHOTO_RULES.db_path != os.path.abspath(db_path):
            _PHOTO_RULES = PhotoRulesStore(db_path)
        return _PHOTO_RULES


def _get_photo_check() -> PhotoCheckClient:
    global _PHOTO_CHECK
    with _PHOTO_LOCK:
        if _PHOTO_CHECK is None:
            _PHOTO_CHECK = PhotoCheckClient()
        return _PHOTO_CHECK


def _get_photo_gate() -> Optional[PhotoGate]:
    """This node's photo check key, if it has one that the blockchain rules accept."""
    global _PHOTO_GATE
    with _PHOTO_LOCK:
        if not _PHOTO_GATE[0]:
            try:
                _PHOTO_GATE = (True, PhotoGate.from_env())
            except (OSError, ValueError) as exc:
                logger.error(f"[PHOTO] The photo check key cannot be read: {type(exc).__name__}")
                _PHOTO_GATE = (True, None)
        gate = _PHOTO_GATE[1]
    return gate if gate is not None and gate.public_key in _photo_consensus.CR_PHOTO_GATE_KEYS else None


def _photo_network() -> str:
    return _photo_consensus.CR_PARAMS["network_name"]


def _photo_is_withheld(media_id: str) -> bool:
    """Photos this operator refuses to serve, one id per line. The blockchain itself is not changed."""
    global _WITHHELD_CACHE_KEY, _WITHHELD_CACHE_IDS
    path = os.path.join(blockchain._get_active_data_dir(), "withheld_photos.txt")
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
    except OSError:
        with _PHOTO_LOCK:
            _WITHHELD_CACHE_KEY = (path, -1, -1)
            _WITHHELD_CACHE_IDS = frozenset()
        return False
    with _PHOTO_LOCK:
        if _WITHHELD_CACHE_KEY == key:
            return media_id in _WITHHELD_CACHE_IDS
    try:
        with open(path, "r", encoding="ascii", errors="ignore") as f:
            ids = frozenset(
                line.split("#")[0].strip().lower()
                for line in f
                if line.split("#")[0].strip()
            )
    except OSError:
        return False
    with _PHOTO_LOCK:
        _WITHHELD_CACHE_KEY = key
        _WITHHELD_CACHE_IDS = ids
    return media_id in ids


@app.route("/api/v1/photos/config", methods=["GET"])
def api_photo_config():
    """Prices and limits of on-chain photos, and whether uploads are open."""
    if not check_rate_limit("photo_config", limit=120, window_seconds=60):
        return api_response(False, message="Too many requests. Please slow down.", status=429)
    params = _photo_consensus.CR_PARAMS
    height, start = len(blockchain.chain), int(Config.SOCIAL_SPLIT_HEIGHT)
    return api_response(True, data={
        "open": height >= start and _get_photo_gate() is not None,
        "new_split_active": height >= start,
        "network": _photo_network(),
        "post_fee_bct": params["space_post_fee"],
        "fee_per_kb_bct": 1.0,
        "like_fee_bct": params["photo_like_fee"],
        "comment_fee_bct": params["photo_comment_fee"],
        "report_fee_bct": params["photo_report_fee"],
        "max_bytes": _photo_consensus.CR_PHOTO_MAX_BYTES,
        "free_rejections": _PHOTO_FREE_REJECTIONS,
        "reports_to_blur": _photo_consensus.CR_PHOTO_REPORTS_TO_BLUR,
    })


@app.route("/api/v1/photos", methods=["POST"])
def api_photo_publish():
    """
    Checks a photo and puts it in the queue for the next block. Multipart form: `photo` (JPEG or WebP),
    `author`, `content`, `bns_name`, and the wallet signature over the text built by cr_photo_payload().
    The same signature pays the photo fee if the photo is refused after the free rejections.
    """
    if not check_rate_limit("photo_publish_min", limit=6, window_seconds=60):
        return api_response(False, message="Too many photos. Please wait a minute.", status=429)
    if not check_rate_limit("photo_publish_hour", limit=60, window_seconds=3600):
        return api_response(False, message="Hourly photo limit reached. Please try again later.", status=429)
    gate = _get_photo_gate()
    if gate is None or len(blockchain.chain) < int(Config.SOCIAL_SPLIT_HEIGHT):
        return api_response(False, data={"code": "photos_closed"}, message="Photo publishing is not open yet.", status=503)

    upload = request.files.get("photo")
    if upload is None:
        return api_response(False, message="Choose a photo first.", status=400)
    image = upload.read(_photo_consensus.CR_PHOTO_MAX_BYTES + 1)
    try:
        media = describe_photo(image, hashlib.sha256(image).hexdigest())
    except PhotoFormatError as exc:
        return api_response(False, message=str(exc), status=400)
    author = normalize_bct_address(str(request.form.get("author", "")).strip())
    # Browsers send line breaks in form fields as CRLF; the wallet signed them as LF.
    content = str(request.form.get("content", "")).replace("\r\n", "\n").strip()
    bns_name = str(request.form.get("bns_name", "")).strip().lower()
    if len(content) > 280:
        return api_response(False, message="The caption can be at most 280 characters.", status=400)
    if _PHOTO_TEXT_FORBIDDEN_RE.search(content):
        return api_response(False, message="Post text contains forbidden control or invisible characters.", status=400)
    if "\n" in bns_name or "\r" in bns_name:
        return api_response(False, message="Invalid handle format.", status=400)

    payload = _photo_consensus.cr_photo_payload(
        _photo_network(), author, media, _photo_consensus.cr_photo_text_hash(content, bns_name)
    )
    auth_ok, auth_status, auth_err, signature, public_key, signed_payload = resolve_authenticated_action(
        request.form.to_dict(), author, payload
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)

    with _PHOTO_INFLIGHT_LOCK:
        if author in _photo_inflight_wallets:
            return api_response(
                False,
                message="Another photo upload is already in progress for this wallet.",
                status=429,
            )
        _photo_inflight_wallets.add(author)
    try:
        rules = _get_photo_rules()
        paused = rules.paused_seconds(author)
        if paused:
            minutes = max(1, (paused + 59) // 60)
            wait = f"{minutes} minute(s)" if minutes < 120 else f"{(minutes + 59) // 60} hours"
            return api_response(
                False,
                data={"code": "photo_uploads_paused", "pause_seconds": paused},
                message=f"Your photo uploads are paused. Please try again in {wait}.",
                status=423,  # not 429: repeated 429 answers block the whole IP address
            )
        cost = _photo_consensus.cr_photo_amount_units(media["bytes"]) / 100_000_000
        if blockchain.get_balance(author) < cost:
            return api_response(False, message=f"Insufficient balance! This photo costs {cost:.2f} BCT.", status=400)

        try:
            check = _get_photo_check().check(image)
        except PhotoCheckInvalid as exc:
            return api_response(False, message=str(exc), status=400)
        except PhotoCheckUnavailable:
            return api_response(
                False,
                data={"code": "photo_check_unavailable"},
                message="The photo check is not available right now. Your photo was not published and nothing was charged. Please try again later.",
                status=503,
            )
        if check["size"] != [media["w"], media["h"]]:
            return api_response(False, message="The photo is damaged: its real size differs from its description.", status=400)
        verdict = decide_photo(check, rules.is_similar_to_rejected(check["fingerprints"]))
        if verdict == "reject":
            outcome = rules.record_rejection(author, media["id"], check["fingerprints"][0], fee_bct=cost)
            if not outcome["fee_returned"]:
                charged, charge_err, _ = blockchain.charge_photo_penalty(
                    author, media, gate.sign("reject", signed_payload, signature), signature, public_key, signed_payload
                )
                if not charged:
                    logger.warning(f"[PHOTO] Penalty not charged to {author[:10]}...: {charge_err}")
                    outcome["fee_returned"] = True
                    escalated = rules.escalate_pause(author)
                    outcome["pause_seconds"] = max(int(outcome.get("pause_seconds") or 0), escalated)
            return api_response(
                False, data={"code": "photo_rejected", **outcome}, message=photo_rejection_message(outcome), status=422
            )

        ok, message, result = blockchain.publish_space_photo(
            author, image, media, content, bns_name, gate.sign(verdict, signed_payload, signature),
            signature, public_key, signed_payload,
        )
        return api_response(ok, data=result, message=message, status=201 if ok else 400)
    finally:
        with _PHOTO_INFLIGHT_LOCK:
            _photo_inflight_wallets.discard(author)


@app.route("/api/v1/photos/<media_id>", methods=["GET"])
def api_photo_bytes(media_id: str):
    """The photo exactly as it is stored in the blockchain."""
    if not _PHOTO_ID_RE.fullmatch(media_id):
        return api_response(False, message="Photo not found.", status=404)
    if not check_rate_limit("photo_read", limit=600, window_seconds=60):
        return api_response(False, message="Too many requests. Please slow down.", status=429)
    if _photo_is_withheld(media_id):
        return api_response(False, message="This node does not serve this photo.", status=451)
    if request.if_none_match.contains(media_id):
        return Response(status=304)
    image, confirmed = blockchain.get_photo_bytes(media_id)
    if image is None:
        return api_response(False, message="Photo not found.", status=404)
    resp = Response(image, mimetype=f"image/{CODEC_NAMES.get(detect_raw_codec(image), 'jpeg')}")
    resp.set_etag(media_id)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable" if confirmed else "no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.route("/api/v1/photos/<post_id>/report", methods=["POST"])
def api_photo_report(post_id: str):
    """Reports a photo for 2 BCT. Reports from 3 wallets blur it; reports never delete it."""
    if not check_rate_limit("photo_report", limit=10, window_seconds=60):
        return api_response(False, message="Too many reports. Please slow down.", status=429)
    data = get_json_object()
    reporter = normalize_bct_address(str(data.get("reporter", "") or "").strip())
    auth_ok, auth_status, auth_err, signature, public_key, signed_payload = resolve_authenticated_action(
        data, reporter, f"PHOTO_REPORT:{_photo_network()}:{reporter}:{post_id}"
    )
    if not auth_ok:
        return api_response(False, message=auth_err, status=auth_status)
    ok, message, result = blockchain.report_space_photo(reporter, post_id, signature, public_key, signed_payload)
    return api_response(ok, data=result, message=message, status=200 if ok else 400)


if __name__ == "__main__":
    # D4 Hardening: never bind Werkzeug debugger to 0.0.0.0 when DEBUG is enabled
    run_host = "127.0.0.1" if Config.DEBUG else Config.HOST
    app.run(host=run_host, port=Config.PORT, debug=Config.DEBUG)
