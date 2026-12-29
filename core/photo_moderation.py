# -*- coding: utf-8 -*-
"""
LockTrace photo rules
=====================
Automatic rules for photo uploads on the node that checks them. No human review. Photos, penalties and
reports are blockchain transactions; this file only keeps rejections and fingerprints in `photo_rules.db`.

- Any sign of pornographic content: the photo is rejected and never stored.
  Limits measured 2026-12-21: 1 of 240 everyday photos and 14 of 163 swimwear or
  shirtless photos were rejected wrongly.
- Blood or gore: published blurred, viewers can choose to open it.
- The first FREE_REJECTIONS rejections of a wallet cost nothing. After that the photo fee is
  charged and uploads pause: 15 minutes, then 1 day for each further rejection in 30 days.
- Rejected photos leave only a fingerprint. A similar photo is not rejected for
  the similarity alone, it is checked against stricter limits.
"""

import json
import os
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

# Limits for the model scores (0..1). Lower = stricter.
SEXUAL_FULL_LIMIT = 0.5
SEXUAL_CROP_LIMIT = 0.9
SIMILAR_FULL_LIMIT = 0.2
SIMILAR_CROP_LIMIT = 0.6
GORE_BLUR_LIMIT = 0.5

FREE_REJECTIONS = 5
FIRST_PAUSE_SECONDS = 15 * 60
NEXT_PAUSE_SECONDS = 24 * 3600
PENALTY_WINDOW_SECONDS = 30 * 24 * 3600
SIMILAR_MAX_BITS = 10
MAX_FINGERPRINTS = 20000

DEFAULT_AI_URL = "http://127.0.0.1:8791"
AI_TIMEOUT_SECONDS = 15.0

_FINGERPRINT_RE = re.compile(r"^[0-9a-f]{16}$")

REJECT_MESSAGE = (
    "Photo not published. The automatic check found content that is not allowed, such as pornography. "
    "Please do not upload this photo or a similar one again."
)


class PhotoCheckUnavailable(RuntimeError):
    """The photo check did not run. The photo must not be published."""


class PhotoCheckInvalid(ValueError):
    """The file is not a photo that can be checked."""


class PhotoCheckClient:
    """Talks to core/photo_ai_service.py on this machine only."""

    def __init__(self, url: Optional[str] = None):
        base = (url or os.environ.get("BCT_PHOTO_AI_URL", "") or DEFAULT_AI_URL).strip().rstrip("/")
        parsed = urlparse(base)
        if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("BCT_PHOTO_AI_URL must be a local address: photos must not leave this server.")
        self.url = base
        # Bounded so slow checks cannot occupy every web worker thread.
        self._slots = threading.BoundedSemaphore(2)
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def check(self, raw_image: bytes) -> Dict[str, Any]:
        if not self._slots.acquire(blocking=False):
            raise PhotoCheckUnavailable("busy")
        try:
            headers = {"Content-Type": "application/octet-stream"}
            token = os.environ.get("PHOTO_AI_TOKEN", "").strip()
            if token:
                headers["X-Photo-AI-Token"] = token
            req = urllib.request.Request(
                self.url + "/check", data=raw_image, headers=headers, method="POST"
            )
            with self._opener.open(req, timeout=AI_TIMEOUT_SECONDS) as resp:
                result = json.loads(resp.read(65536))
            for key in ("sexual_full", "sexual_crop", "gore_full"):
                score = float(result[key])
                if not 0.0 <= score <= 1.0:
                    raise ValueError("score out of range")
                result[key] = score
            result["size"] = [int(v) for v in result["size"]]
            prints = result["fingerprints"]
            if not prints or not all(_FINGERPRINT_RE.match(str(p)) for p in prints):
                raise ValueError("invalid fingerprint")
            return result
        except urllib.error.HTTPError as exc:
            try:
                if exc.code == 422:
                    raise PhotoCheckInvalid("This file is not a supported still photo.") from exc
                raise PhotoCheckUnavailable("error") from exc
            finally:
                try:
                    exc.close()
                except Exception:
                    pass
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise PhotoCheckUnavailable("error") from exc
        finally:
            self._slots.release()


def decide(result: Dict[str, Any], similar_to_rejected: bool) -> str:
    """Returns 'reject', 'blur' or 'publish'."""
    full = SIMILAR_FULL_LIMIT if similar_to_rejected else SEXUAL_FULL_LIMIT
    crop = SIMILAR_CROP_LIMIT if similar_to_rejected else SEXUAL_CROP_LIMIT
    if result["sexual_full"] >= full or result["sexual_crop"] >= crop:
        return "reject"
    return "blur" if result["gore_full"] >= GORE_BLUR_LIMIT else "publish"


def _is_flat(fp: int) -> bool:
    """Near-empty fingerprints (plain color images) would match unrelated photos."""
    return not 12 <= bin(fp).count("1") <= 52


class PhotoRulesStore:
    def __init__(self, db_path: str):
        self.db_path = os.path.abspath(db_path)
        self._lock = threading.RLock()
        self._fingerprints = set()
        with self._lock, self._session() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS photo_rejections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wallet TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    paused_until REAL NOT NULL DEFAULT 0,
                    fee_bct REAL NOT NULL DEFAULT 0,
                    fee_returned INTEGER NOT NULL DEFAULT 1
                );
                CREATE INDEX IF NOT EXISTS idx_photo_rejections_wallet ON photo_rejections(wallet, created_at);
                CREATE TABLE IF NOT EXISTS photo_fingerprints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    media_id TEXT UNIQUE NOT NULL,
                    fingerprint TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )
            rows = conn.execute("SELECT fingerprint FROM photo_fingerprints;").fetchall()
            for r in rows:
                try:
                    self._fingerprints.add(int(r["fingerprint"], 16))
                except (ValueError, TypeError):
                    pass

    def _session(self) -> "_Session":
        return _Session(self.db_path)

    # ── Penalties ──────────────────────────────────────────────────
    def paused_seconds(self, wallet: str, now: Optional[float] = None) -> int:
        now = time.time() if now is None else now
        with self._lock, self._session() as conn:
            row = conn.execute("SELECT MAX(paused_until) AS t FROM photo_rejections WHERE wallet = ?;", (wallet,)).fetchone()
        return max(0, int((row["t"] or 0) - now + 0.999))

    def escalate_pause(self, wallet: str, pause_seconds: int = NEXT_PAUSE_SECONDS, now: Optional[float] = None) -> int:
        """Applies at least `pause_seconds` (default 24h) pause, e.g. when a penalty charge fails."""
        now = time.time() if now is None else now
        until = now + pause_seconds
        with self._lock, self._session() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            row = conn.execute(
                "SELECT id, paused_until FROM photo_rejections WHERE wallet = ? ORDER BY id DESC LIMIT 1;",
                (wallet,),
            ).fetchone()
            if row is not None:
                new_until = max(float(row["paused_until"] or 0.0), until)
                conn.execute(
                    "UPDATE photo_rejections SET paused_until = ?, fee_returned = 1 WHERE id = ?;",
                    (new_until, row["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO photo_rejections (wallet, created_at, paused_until, fee_bct, fee_returned) VALUES (?, ?, ?, 0, 1);",
                    (wallet, now, until),
                )
        return pause_seconds

    def record_rejection(
        self, wallet: str, media_id: str, fingerprint: str, fee_bct: float = 0.0, now: Optional[float] = None
    ) -> Dict[str, Any]:
        now = time.time() if now is None else now
        with self._lock, self._session() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            total = conn.execute("SELECT COUNT(*) AS c FROM photo_rejections WHERE wallet = ?;", (wallet,)).fetchone()["c"] + 1
            pause = 0
            if total > FREE_REJECTIONS:
                recent = conn.execute(
                    "SELECT COUNT(*) AS c FROM photo_rejections WHERE wallet = ? AND paused_until > 0 AND created_at >= ?;",
                    (wallet, now - PENALTY_WINDOW_SECONDS),
                ).fetchone()["c"]
                pause = NEXT_PAUSE_SECONDS if recent else FIRST_PAUSE_SECONDS
            conn.execute(
                "INSERT INTO photo_rejections (wallet, created_at, paused_until, fee_bct, fee_returned) VALUES (?, ?, ?, ?, ?);",
                (wallet, now, now + pause if pause else 0, fee_bct, 0 if pause else 1),
            )
            conn.execute(
                "INSERT OR IGNORE INTO photo_fingerprints (media_id, fingerprint, created_at) VALUES (?, ?, ?);",
                (media_id, fingerprint, now),
            )
            deleted = conn.execute(
                "DELETE FROM photo_fingerprints WHERE id <= (SELECT MAX(id) FROM photo_fingerprints) - ?;", (MAX_FINGERPRINTS,)
            ).rowcount
            if deleted > 0:
                rows = conn.execute("SELECT fingerprint FROM photo_fingerprints;").fetchall()
                self._fingerprints = {int(r["fingerprint"], 16) for r in rows}
            else:
                self._fingerprints.add(int(fingerprint, 16))
        return {
            "rejections": total,
            "free_left": max(0, FREE_REJECTIONS - total),
            "pause_seconds": pause,
            "fee_bct": fee_bct,
            "fee_returned": not pause,
        }

    # ── Similarity ─────────────────────────────────────────────────
    def is_similar_to_rejected(self, fingerprints: List[str]) -> bool:
        wanted = [v for v in (int(f, 16) for f in fingerprints) if not _is_flat(v)]
        if not wanted:
            return False
        with self._lock:
            cached = tuple(self._fingerprints)
        return any(bin(fp ^ v).count("1") <= SIMILAR_MAX_BITS for fp in cached for v in wanted)


class _Session:
    """One short SQLite connection: commits on success, rolls back on error, always closes."""

    def __init__(self, db_path: str):
        self._path = db_path

    def __enter__(self) -> sqlite3.Connection:
        self._conn = sqlite3.connect(self._path, timeout=15.0, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA busy_timeout=15000;")
        return self._conn

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self._conn.in_transaction:
                if exc_type:
                    self._conn.rollback()
                else:
                    self._conn.commit()
        finally:
            self._conn.close()


def rejection_message(outcome: Dict[str, Any]) -> str:
    if outcome["pause_seconds"]:
        pause = "1 day" if outcome["pause_seconds"] >= NEXT_PAUSE_SECONDS else "15 minutes"
        fee = "" if outcome["fee_returned"] else f" The photo fee of {outcome['fee_bct']:.2f} BCT was charged."
        return REJECT_MESSAGE + fee + f" Your photo uploads are paused for {pause}."
    if outcome["free_left"]:
        return REJECT_MESSAGE + f" No fee was charged. Rejections left without a penalty: {outcome['free_left']}."
    return REJECT_MESSAGE + (
        " No fee was charged this time. You have used all penalty-free rejections: from the next rejection on, "
        "the photo fee is charged and your photo uploads are paused."
    )
