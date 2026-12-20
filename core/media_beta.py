# -*- coding: utf-8 -*-
"""
LockTrace On-Chain Media Protocol — Isolated BETA Sandbox Engine
================================================================
Implements the binary photo envelope validator, Zip-Bomb-safe Deflate-Raw
decoder, 20-byte chunking inspector, tiered demo pricing (60 / 120 / 256 KB),
and an isolated SQLite BLOB store (`media_beta.db`) that NEVER writes to
`blockchain.db`, mempool, or live BCT balances.

Wire format (1-Byte Ultra-Minimal Envelope):
  Byte 0:
    0x01 = Raw AVIF   | 0x81 = AVIF + Deflate-Raw
    0x02 = Raw WebP   | 0x82 = WebP + Deflate-Raw
    0x03 = Raw JPEG   | 0x83 = JPEG + Deflate-Raw
  Byte 1..N: Compressed image payload (or Deflate-Raw stream).
  (0-byte headerless raw mode is also recognized when Deflate is unused.)
"""

import hashlib
import json
import os
import re
import sqlite3
import struct
import threading
import time
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ── Protocol Constants (SSOT for Beta Sandbox) ────────────────────
MIN_ENVELOPE_BYTES = 12
MAX_ORIGINAL_UPLOAD_BYTES = 5 * 1024 * 1024          # 5 MB client source cap
MAX_INFLATED_BYTES = 6 * 1024 * 1024                 # 6 MB Zip-Bomb protection ceiling
DAILY_GLOBAL_PHOTO_LIMIT = 1000                      # Rolling 24h global quota (demo)
BLOCK_MEDIA_SLOTS = 3                                # Dual-lane: max photos per block
BLOCK_HTTP_CAP_BYTES = 1 * 1024 * 1024               # 1 MB current HTTP/P2P cap
DEFAULT_CHUNK_SIZE_BYTES = 32 * 1024                 # 32 KB tx chunk simulation
CHUNK_HEADER_BYTES = 20                              # 16B MediaID + 2B idx + 2B total
MAX_BETA_STORAGE_BYTES = 120 * 1024 * 1024           # 120 MB VPS disk safety cap
MAX_BETA_ITEMS = 600                                 # Hard item ceiling with FIFO eviction
MAX_IMAGE_EDGE_PX = 4096                             # Anti-Pixel-Flood max single edge
MAX_IMAGE_PIXELS = 4_194_304                         # Anti-Pixel-Flood max total pixels (~4.19 MP)

# Envelope flags
DEFLATE_FLAG = 0x80
CODEC_AVIF = 0x01
CODEC_WEBP = 0x02
CODEC_JPEG = 0x03

CODEC_META: Dict[int, Dict[str, str]] = {
    CODEC_AVIF: {"name": "avif", "mime": "image/avif", "label": "AVIF"},
    CODEC_WEBP: {"name": "webp", "mime": "image/webp", "label": "WebP"},
    CODEC_JPEG: {"name": "jpeg", "mime": "image/jpeg", "label": "JPEG"},
}

VALID_ENVELOPE_HEADERS = {
    0x01, 0x02, 0x03,
    0x81, 0x82, 0x83,
}

# Tiered Demo / Beta Pricing (60 KB / 120 KB / 256 KB)
MEDIA_TIERS: Dict[str, Dict[str, Any]] = {
    "tier_60": {
        "id": "tier_60",
        "label": "60 KB · Compact",
        "max_kb": 60,
        "max_bytes": 60 * 1024,
        "demo_fee_bct": 25.0,
        "description": "Fastest sync & lowest 10-year chain footprint",
    },
    "tier_120": {
        "id": "tier_120",
        "label": "120 KB · Standard",
        "max_kb": 120,
        "max_bytes": 120 * 1024,
        "demo_fee_bct": 150.0,
        "description": "Default balanced visual quality & chain budget",
    },
    "tier_256": {
        "id": "tier_256",
        "label": "256 KB · High Detail",
        "max_kb": 256,
        "max_bytes": 256 * 1024,
        "demo_fee_bct": 1000.0,
        "description": "High-detail archival tier with premium fee gate",
    },
}

MAX_TIER_BYTES = max(t["max_bytes"] for t in MEDIA_TIERS.values())

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
_TAG_RE = re.compile(r"^[a-zA-Z0-9_]{1,24}$")
_MEDIA_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_BCT_ADDR_RE = re.compile(r"^BCT[0-9a-fA-F]{40}$")


# ── Magic-Byte, Pixel-Flood & Envelope Validation (Node Consensus Spec §5) ──
def detect_raw_codec(raw: bytes) -> Optional[int]:
    """Identify image codec strictly from magic bytes (AVIF / WebP / JPEG)."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 16:
        return None
    # JPEG: FF D8 FF followed by a valid JPEG marker byte (>= 0xC0)
    if raw[0:3] == b"\xff\xd8\xff" and raw[3] >= 0xC0:
        return CODEC_JPEG
    # WebP: RIFF....WEBPVP8 (VP8 , VP8L, VP8X)
    if raw[0:4] == b"RIFF" and raw[8:12] == b"WEBP" and raw[12:15] == b"VP8":
        return CODEC_WEBP
    # AVIF: ISO BMFF ftyp box with avif or avis brand
    if raw[4:8] == b"ftyp":
        major = raw[8:12]
        if major in (b"avif", b"avis"):
            return CODEC_AVIF
        # Check compatible brands within the ftyp box header (bounded to first 64 bytes)
        box_size = int.from_bytes(raw[0:4], "big")
        if 16 <= box_size <= 128:
            compat_end = min(len(raw), box_size, 64)
            compat = raw[16:compat_end]
            for off in range(0, len(compat) - 3, 4):
                if compat[off:off + 4] in (b"avif", b"avis"):
                    return CODEC_AVIF
    return None


def extract_image_dimensions(raw: bytes, codec_id: int) -> Optional[Tuple[int, int]]:
    """
    Pure-stdlib binary dimension extractor for Pixel-Flood / Decompression Bomb defense.
    Parses JPEG SOF markers, WebP VP8 / VP8L / VP8X headers, and AVIF ispe boxes.
    """
    n = len(raw)
    if codec_id == CODEC_JPEG:
        pos = 2
        while pos + 4 <= n:
            if raw[pos] != 0xFF:
                break
            while pos < n and raw[pos] == 0xFF:
                pos += 1
            if pos >= n:
                break
            marker = raw[pos]
            pos += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if marker == 0xDA:  # SOS
                break
            if pos + 2 > n:
                break
            seg_len = int.from_bytes(raw[pos:pos + 2], "big")
            if seg_len < 2 or pos + seg_len > n:
                break
            if (0xC0 <= marker <= 0xCF) and marker not in (0xC4, 0xC8, 0xCC):
                if pos + 7 <= n:
                    h = int.from_bytes(raw[pos + 3:pos + 5], "big")
                    w = int.from_bytes(raw[pos + 5:pos + 7], "big")
                    return (w, h)
                return None
            pos += seg_len
        return None

    if codec_id == CODEC_WEBP and n >= 30:
        chunk_id = raw[12:16]
        if chunk_id == b"VP8X" and n >= 30:
            w = 1 + int.from_bytes(raw[24:27], "little")
            h = 1 + int.from_bytes(raw[27:30], "little")
            return (w, h)
        if chunk_id == b"VP8 " and n >= 30:
            # Keyframe signature 0x9D 0x01 0x2A at offset 23..26
            if raw[23:26] == b"\x9d\x01\x2a":
                w = int.from_bytes(raw[26:28], "little") & 0x3FFF
                h = int.from_bytes(raw[28:30], "little") & 0x3FFF
                return (w, h)
            return None
        if chunk_id == b"VP8L" and n >= 25:
            if raw[20] == 0x2F:
                bits = int.from_bytes(raw[21:25], "little")
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                return (w, h)
            return None
        return None

    if codec_id == CODEC_AVIF:
        # Bounded scan for ISO BMFF 'ispe' (Image Spatial Extents) property box
        scan_limit = min(n, 65536)
        idx = raw.find(b"ispe", 0, scan_limit)
        while idx != -1:
            if idx >= 4 and idx + 16 <= n:
                box_size = int.from_bytes(raw[idx - 4:idx], "big")
                if box_size == 20:
                    w = int.from_bytes(raw[idx + 8:idx + 12], "big")
                    h = int.from_bytes(raw[idx + 12:idx + 16], "big")
                    return (w, h)
            idx = raw.find(b"ispe", idx + 4, scan_limit)
        return None

    return None


def inflate_raw_bounded(data: bytes, max_bytes: int = MAX_INFLATED_BYTES) -> Tuple[bool, str, bytes]:
    """
    Zip-Bomb-safe Deflate-Raw decompression with strict output ceiling.
    Streams decompression in chunks so an attacker cannot allocate unbounded RAM.
    """
    if not data:
        return False, "Empty Deflate-Raw payload.", b""
    try:
        decomp = zlib.decompressobj(-zlib.MAX_WBITS)
        out_chunks: List[bytes] = []
        total = 0
        chunk_step = 65536
        view = memoryview(data)
        pos = 0
        while pos < len(view):
            piece = view[pos:pos + chunk_step]
            pos += chunk_step
            inflated = decomp.decompress(piece, max_bytes - total + 1)
            total += len(inflated)
            if total > max_bytes:
                return False, f"Zip-Bomb guard triggered: inflated payload exceeds {max_bytes} bytes.", b""
            if inflated:
                out_chunks.append(inflated)
            while decomp.unconsumed_tail:
                inflated = decomp.decompress(decomp.unconsumed_tail, max_bytes - total + 1)
                total += len(inflated)
                if total > max_bytes:
                    return False, f"Zip-Bomb guard triggered: inflated payload exceeds {max_bytes} bytes.", b""
                if inflated:
                    out_chunks.append(inflated)
        tail = decomp.flush(max_bytes - total + 1)
        total += len(tail)
        if total > max_bytes:
            return False, f"Zip-Bomb guard triggered: inflated payload exceeds {max_bytes} bytes.", b""
        if tail:
            out_chunks.append(tail)
        if not decomp.eof:
            return False, "Truncated or incomplete Deflate-Raw stream.", b""
        if decomp.unused_data:
            return False, "Trailing garbage bytes after Deflate-Raw stream.", b""
        return True, "OK", b"".join(out_chunks)
    except zlib.error as exc:
        return False, f"Invalid Deflate-Raw stream: {exc}", b""


def validate_media_envelope(
    envelope: bytes,
    max_bytes: int = MAX_TIER_BYTES,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Enforces all 5 blockchain node validation & security rules:
      1. Total envelope size within [12, max_bytes]
      2. Valid 1-byte envelope header (0x01..0x03 / 0x81..0x83) or valid 0-byte raw magic
      3. Zip-Bomb-safe Deflate-Raw inflation (max 6 MB) if 0x80 bit is set
      4. Decompressed raw image magic-bytes match declared codec exactly
      5. Rejects mismatched or garbage payloads
    """
    if not isinstance(envelope, (bytes, bytearray)):
        return False, "Envelope must be raw binary bytes.", {}
    env_bytes = bytes(envelope)
    env_len = len(env_bytes)

    if env_len < MIN_ENVELOPE_BYTES:
        return False, f"Media payload too small ({env_len} bytes; min {MIN_ENVELOPE_BYTES}).", {}
    if env_len > max_bytes:
        return False, f"Media payload exceeds tier limit ({env_len} > {max_bytes} bytes).", {}

    first_byte = env_bytes[0]
    header_mode = "1-byte"
    deflate_used = False
    declared_codec: Optional[int] = None
    payload_body: bytes = b""

    if first_byte in VALID_ENVELOPE_HEADERS:
        deflate_used = bool(first_byte & DEFLATE_FLAG)
        declared_codec = first_byte & 0x7F
        payload_body = env_bytes[1:]
    else:
        # 0-byte headerless raw mode (only when Deflate is not used)
        raw_guess = detect_raw_codec(env_bytes)
        if raw_guess is None:
            return False, f"Invalid envelope header byte (0x{first_byte:02x}) and unrecognized raw magic.", {}
        header_mode = "0-byte"
        deflate_used = False
        declared_codec = raw_guess
        payload_body = env_bytes

    if len(payload_body) < MIN_ENVELOPE_BYTES - 1:
        return False, "Media payload body is too short.", {}

    if deflate_used:
        ok, msg, raw_image = inflate_raw_bounded(payload_body, MAX_INFLATED_BYTES)
        if not ok:
            return False, msg, {}
    else:
        raw_image = payload_body

    actual_codec = detect_raw_codec(raw_image)
    if actual_codec is None:
        return False, "Decoded payload does not contain valid AVIF, WebP, or JPEG magic bytes.", {}
    if actual_codec != declared_codec:
        decl_name = CODEC_META.get(declared_codec, {}).get("name", "unknown")
        act_name = CODEC_META.get(actual_codec, {}).get("name", "unknown")
        return False, f"Codec mismatch: envelope declared '{decl_name}' but magic bytes are '{act_name}'.", {}

    dims = extract_image_dimensions(raw_image, actual_codec)
    parsed_w, parsed_h = 0, 0
    if dims is not None:
        parsed_w, parsed_h = dims
        if (
            parsed_w < 1 or parsed_h < 1
            or parsed_w > MAX_IMAGE_EDGE_PX or parsed_h > MAX_IMAGE_EDGE_PX
            or (parsed_w * parsed_h) > MAX_IMAGE_PIXELS
        ):
            return (
                False,
                f"Pixel-Flood guard triggered: image dimensions {parsed_w}x{parsed_h} exceed protocol bounds.",
                {},
            )

    envelope_sha256 = hashlib.sha256(env_bytes).hexdigest()
    media_id = envelope_sha256[:32]  # 16 bytes (32 hex chars) per Chunking Protocol §4
    codec_info = CODEC_META[actual_codec]

    return True, "OK", {
        "media_id": media_id,
        "envelope_sha256": envelope_sha256,
        "header_mode": header_mode,
        "envelope_byte": first_byte if header_mode == "1-byte" else None,
        "envelope_byte_hex": f"0x{first_byte:02x}" if header_mode == "1-byte" else "0-byte",
        "codec_id": actual_codec,
        "codec": codec_info["name"],
        "mime": codec_info["mime"],
        "deflate_used": deflate_used,
        "envelope_bytes": env_len,
        "raw_bytes": len(raw_image),
        "parsed_width": parsed_w,
        "parsed_height": parsed_h,
        "header_hex": env_bytes[:48].hex(),
        "raw_magic_hex": raw_image[:16].hex(),
    }


def chunk_envelope(envelope: bytes, chunk_size: int = DEFAULT_CHUNK_SIZE_BYTES) -> List[bytes]:
    """
    Splits a binary envelope into 20-byte-header chunks (Spec §4):
      [0..15]  MediaID (first 16 bytes of SHA-256 of full envelope)
      [16..17] Chunk index (uint16 big-endian)
      [18..19] Total chunks (uint16 big-endian)
      [20..N]  Chunk slice
    """
    if chunk_size <= CHUNK_HEADER_BYTES:
        raise ValueError("chunk_size must exceed 20-byte header.")
    payload_per_chunk = chunk_size - CHUNK_HEADER_BYTES
    media_id_bytes = hashlib.sha256(envelope).digest()[:16]
    total_chunks = max(1, (len(envelope) + payload_per_chunk - 1) // payload_per_chunk)
    if total_chunks > 65535:
        raise ValueError("Envelope requires more than uint16 max chunks.")
    chunks: List[bytes] = []
    for idx in range(total_chunks):
        start = idx * payload_per_chunk
        part = envelope[start:start + payload_per_chunk]
        hdr = media_id_bytes + struct.pack(">HH", idx, total_chunks)
        chunks.append(hdr + part)
    return chunks


def reassemble_chunks(chunks: List[bytes]) -> Tuple[bool, str, bytes]:
    """Reassembles out-of-order 20-byte-header chunks and verifies MediaID integrity."""
    if not chunks:
        return False, "No chunks provided.", b""
    seen: Dict[int, bytes] = {}
    expected_id: Optional[bytes] = None
    expected_total: Optional[int] = None
    for ch in chunks:
        if len(ch) <= CHUNK_HEADER_BYTES:
            return False, "Malformed chunk (too short).", b""
        mid = ch[:16]
        idx, total = struct.unpack(">HH", ch[16:20])
        if total == 0 or idx >= total:
            return False, "Invalid chunk index or total count.", b""
        if expected_id is None:
            expected_id = mid
            expected_total = total
        elif mid != expected_id or total != expected_total:
            return False, "Chunk MediaID or total_chunks mismatch.", b""
        seen[idx] = ch[20:]
    if expected_total is None or len(seen) != expected_total:
        return False, f"Missing chunks ({len(seen)}/{expected_total}).", b""
    combined = b"".join(seen[i] for i in range(expected_total))
    if hashlib.sha256(combined).digest()[:16] != expected_id:
        return False, "Reassembled envelope MediaID hash mismatch.", b""
    return True, "OK", combined


def compute_surge_multiplier(daily_count: int, daily_limit: int = DAILY_GLOBAL_PHOTO_LIMIT) -> float:
    """
    Dynamic congestion fee multiplier:
      - <= 70% of daily limit: 1.0x
      - 70%..100%: 1.5x
      - > 100% (above daily_limit): doubles every +250 photos (capped at 16x for demo)
    """
    if daily_count < int(daily_limit * 0.70):
        return 1.0
    if daily_count < daily_limit:
        return 1.5
    over = daily_count - daily_limit
    steps = (over // 250) + 1
    return float(min(16, 2 ** steps))


def sanitize_caption(raw: Any) -> str:
    text = _CONTROL_CHARS_RE.sub("", str(raw or "")).strip()
    return text[:280]


def sanitize_tags(raw: Any) -> List[str]:
    if isinstance(raw, list):
        items = raw
    else:
        items = re.split(r"[\s,]+", str(raw or ""))
    clean: List[str] = []
    seen = set()
    for item in items:
        t = str(item or "").strip().lstrip("#").lstrip("$")
        if not t or not _TAG_RE.match(t):
            continue
        low = t.lower()
        if low not in seen:
            seen.add(low)
            clean.append(f"#{t}")
        if len(clean) >= 5:
            break
    return clean


def sanitize_author(raw: Any) -> str:
    # Unauthenticated BETA sandbox: never allow unverified impersonation of real BCT wallet addresses
    return "BETA-GUEST"


# ── Isolated Beta SQLite BLOB Store (Zero Blockchain Touch) ───────
class BetaMediaStore:
    """
    Dedicated off-chain SQLite store for BETA photo tests on VPS.
    Stores raw binary envelopes in a BLOB column (zero Base64 bloat).
    Enforces a strict disk ceiling with automatic FIFO eviction.
    """

    def __init__(self, db_path: str):
        self.db_path = os.path.abspath(db_path)
        self._lock = threading.RLock()
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA journal_size_limit=16777216;")
        return conn

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS beta_media (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        media_id TEXT UNIQUE NOT NULL,
                        envelope_sha256 TEXT NOT NULL,
                        author TEXT NOT NULL,
                        caption TEXT NOT NULL DEFAULT '',
                        tags_json TEXT NOT NULL DEFAULT '[]',
                        tier_id TEXT NOT NULL,
                        demo_fee_bct REAL NOT NULL,
                        surge_multiplier REAL NOT NULL DEFAULT 1.0,
                        codec TEXT NOT NULL,
                        mime TEXT NOT NULL,
                        header_mode TEXT NOT NULL,
                        envelope_byte_hex TEXT NOT NULL,
                        deflate_used INTEGER NOT NULL DEFAULT 0,
                        envelope_bytes INTEGER NOT NULL,
                        raw_bytes INTEGER NOT NULL,
                        original_bytes INTEGER NOT NULL DEFAULT 0,
                        width INTEGER NOT NULL DEFAULT 0,
                        height INTEGER NOT NULL DEFAULT 0,
                        quality INTEGER NOT NULL DEFAULT 0,
                        header_hex TEXT NOT NULL DEFAULT '',
                        raw_magic_hex TEXT NOT NULL DEFAULT '',
                        chunk_count_32k INTEGER NOT NULL DEFAULT 1,
                        first_chunk_hdr_hex TEXT NOT NULL DEFAULT '',
                        envelope_blob BLOB NOT NULL,
                        created_at REAL NOT NULL
                    );
                    """
                )
                conn.execute("CREATE INDEX IF NOT EXISTS idx_beta_media_created ON beta_media(created_at DESC);")
                conn.commit()
            finally:
                conn.close()

    def _enforce_disk_cap(self, conn: sqlite3.Connection) -> None:
        """Keep VPS beta storage strictly bounded (FIFO eviction of oldest rows)."""
        row = conn.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(envelope_bytes), 0) AS tot FROM beta_media;").fetchone()
        cnt = int(row["cnt"] or 0)
        tot = int(row["tot"] or 0)
        while cnt > MAX_BETA_ITEMS or tot > MAX_BETA_STORAGE_BYTES:
            oldest = conn.execute("SELECT id, envelope_bytes FROM beta_media ORDER BY id ASC LIMIT 1;").fetchone()
            if not oldest:
                break
            conn.execute("DELETE FROM beta_media WHERE id = ?;", (int(oldest["id"]),))
            cnt -= 1
            tot -= int(oldest["envelope_bytes"] or 0)

    def get_daily_count(self) -> int:
        cutoff = time.time() - 86400.0
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT COUNT(*) AS cnt FROM beta_media WHERE created_at >= ?;", (cutoff,)).fetchone()
                return int(row["cnt"] or 0)
            finally:
                conn.close()

    def save_photo(
        self,
        envelope: bytes,
        tier_id: str,
        caption: str = "",
        tags: Any = None,
        author: str = "",
        original_bytes: int = 0,
        width: int = 0,
        height: int = 0,
        quality: int = 0,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        tier = MEDIA_TIERS.get(str(tier_id or "").strip())
        if not tier:
            return False, "Invalid tier_id. Choose tier_60, tier_120, or tier_256.", None

        ok, msg, info = validate_media_envelope(envelope, max_bytes=tier["max_bytes"])
        if not ok:
            return False, msg, None

        clean_caption = sanitize_caption(caption)
        clean_tags = sanitize_tags(tags)
        clean_author = sanitize_author(author)
        orig_b = max(0, min(MAX_ORIGINAL_UPLOAD_BYTES, int(original_bytes or 0)))
        w_px = int(info.get("parsed_width") or 0) or max(0, min(MAX_IMAGE_EDGE_PX, int(width or 0)))
        h_px = int(info.get("parsed_height") or 0) or max(0, min(MAX_IMAGE_EDGE_PX, int(height or 0)))
        q_val = max(0, min(100, int(quality or 0)))

        chunks_32k = chunk_envelope(envelope, DEFAULT_CHUNK_SIZE_BYTES)
        first_chunk_hdr_hex = chunks_32k[0][:CHUNK_HEADER_BYTES].hex() if chunks_32k else ""

        now = time.time()
        with self._lock:
            conn = self._connect()
            try:
                cutoff = now - 86400.0
                daily_cnt = int(
                    conn.execute("SELECT COUNT(*) AS cnt FROM beta_media WHERE created_at >= ?;", (cutoff,)).fetchone()["cnt"] or 0
                )
                surge = compute_surge_multiplier(daily_cnt)
                effective_fee = round(float(tier["demo_fee_bct"]) * surge, 4)

                # Deduplicate identical envelope bytes cleanly
                existing = conn.execute(
                    "SELECT * FROM beta_media WHERE media_id = ?;", (info["media_id"],)
                ).fetchone()
                if existing:
                    return True, "Photo already exists in BETA sandbox (deduplicated by MediaID).", self._row_to_meta(existing)

                conn.execute(
                    """
                    INSERT INTO beta_media (
                        media_id, envelope_sha256, author, caption, tags_json,
                        tier_id, demo_fee_bct, surge_multiplier,
                        codec, mime, header_mode, envelope_byte_hex, deflate_used,
                        envelope_bytes, raw_bytes, original_bytes,
                        width, height, quality,
                        header_hex, raw_magic_hex, chunk_count_32k, first_chunk_hdr_hex,
                        envelope_blob, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        info["media_id"],
                        info["envelope_sha256"],
                        clean_author,
                        clean_caption,
                        json.dumps(clean_tags),
                        tier["id"],
                        effective_fee,
                        surge,
                        info["codec"],
                        info["mime"],
                        info["header_mode"],
                        info["envelope_byte_hex"],
                        1 if info["deflate_used"] else 0,
                        info["envelope_bytes"],
                        info["raw_bytes"],
                        orig_b,
                        w_px,
                        h_px,
                        q_val,
                        info["header_hex"],
                        info["raw_magic_hex"],
                        len(chunks_32k),
                        first_chunk_hdr_hex,
                        sqlite3.Binary(bytes(envelope)),
                        now,
                    ),
                )
                self._enforce_disk_cap(conn)
                conn.commit()
                saved = conn.execute("SELECT * FROM beta_media WHERE media_id = ?;", (info["media_id"],)).fetchone()
                return True, "Stored in isolated BETA sandbox (off-chain).", self._row_to_meta(saved)
            finally:
                conn.close()

    def list_items(self, limit: int = 30, offset: int = 0) -> List[Dict[str, Any]]:
        lim = max(1, min(100, int(limit or 30)))
        off = max(0, int(offset or 0))
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT
                        media_id, envelope_sha256, author, caption, tags_json,
                        tier_id, demo_fee_bct, surge_multiplier,
                        codec, mime, header_mode, envelope_byte_hex, deflate_used,
                        envelope_bytes, raw_bytes, original_bytes,
                        width, height, quality,
                        header_hex, raw_magic_hex, chunk_count_32k, first_chunk_hdr_hex,
                        created_at
                    FROM beta_media
                    ORDER BY created_at DESC, id DESC
                    LIMIT ? OFFSET ?;
                    """,
                    (lim, off),
                ).fetchall()
                return [self._row_to_meta(r) for r in rows]
            finally:
                conn.close()

    def get_blob(self, media_id: str) -> Optional[Tuple[bytes, Dict[str, Any]]]:
        clean_id = str(media_id or "").strip().lower()
        if not _MEDIA_ID_RE.match(clean_id):
            return None
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM beta_media WHERE media_id = ?;", (clean_id,)).fetchone()
                if not row:
                    return None
                return bytes(row["envelope_blob"]), self._row_to_meta(row)
            finally:
                conn.close()

    def get_analytics(self, chain_blocks: int = 0) -> Dict[str, Any]:
        now = time.time()
        cutoff_24h = now - 86400.0
        with self._lock:
            conn = self._connect()
            try:
                totals = conn.execute(
                    """
                    SELECT
                        COUNT(*) AS total_items,
                        COALESCE(SUM(envelope_bytes), 0) AS total_envelope_bytes,
                        COALESCE(SUM(original_bytes), 0) AS total_original_bytes,
                        COALESCE(AVG(envelope_bytes), 0) AS avg_envelope_bytes
                    FROM beta_media;
                    """
                ).fetchone()
                daily_cnt = int(
                    conn.execute("SELECT COUNT(*) AS cnt FROM beta_media WHERE created_at >= ?;", (cutoff_24h,)).fetchone()["cnt"] or 0
                )
                tier_rows = conn.execute(
                    "SELECT tier_id, COUNT(*) AS cnt, COALESCE(SUM(envelope_bytes), 0) AS total_bytes FROM beta_media GROUP BY tier_id;"
                ).fetchall()
                codec_rows = conn.execute(
                    "SELECT codec, COUNT(*) AS cnt FROM beta_media GROUP BY codec;"
                ).fetchall()
            finally:
                conn.close()

        tier_breakdown = {tid: {"count": 0, "total_bytes": 0} for tid in MEDIA_TIERS}
        for r in tier_rows:
            tid = str(r["tier_id"])
            if tid in tier_breakdown:
                tier_breakdown[tid] = {"count": int(r["cnt"] or 0), "total_bytes": int(r["total_bytes"] or 0)}

        codec_breakdown = {c["name"]: 0 for c in CODEC_META.values()}
        for r in codec_rows:
            c = str(r["codec"])
            codec_breakdown[c] = int(r["cnt"] or 0)

        surge = compute_surge_multiplier(daily_cnt)
        # 10-year projections (3,650 days) at 1,000 photos/day global cap
        days_10y = 3650
        projections_10y_gb = {
            "text_only_moderate_gb": 3600.0,
            "daily_1000_tier_60_gb": round((DAILY_GLOBAL_PHOTO_LIMIT * days_10y * 60 * 1024) / 1e9, 1),
            "daily_1000_tier_120_gb": round((DAILY_GLOBAL_PHOTO_LIMIT * days_10y * 120 * 1024) / 1e9, 1),
            "daily_1000_tier_256_gb": round((DAILY_GLOBAL_PHOTO_LIMIT * days_10y * 256 * 1024) / 1e9, 1),
        }

        return {
            "beta_sandbox": True,
            "writes_to_blockchain": False,
            "live_chain_blocks": int(chain_blocks or 0),
            "daily_limit": DAILY_GLOBAL_PHOTO_LIMIT,
            "daily_count": daily_cnt,
            "daily_remaining": max(0, DAILY_GLOBAL_PHOTO_LIMIT - daily_cnt),
            "surge_multiplier": surge,
            "block_media_slots": BLOCK_MEDIA_SLOTS,
            "block_http_cap_bytes": BLOCK_HTTP_CAP_BYTES,
            "total_items": int(totals["total_items"] or 0),
            "total_envelope_bytes": int(totals["total_envelope_bytes"] or 0),
            "total_original_bytes": int(totals["total_original_bytes"] or 0),
            "avg_envelope_bytes": int(round(float(totals["avg_envelope_bytes"] or 0))),
            "storage_cap_bytes": MAX_BETA_STORAGE_BYTES,
            "tiers": [
                {
                    **t,
                    "effective_demo_fee_bct": round(float(t["demo_fee_bct"]) * surge, 4),
                    "count": tier_breakdown[t["id"]]["count"],
                    "total_bytes": tier_breakdown[t["id"]]["total_bytes"],
                }
                for t in MEDIA_TIERS.values()
            ],
            "codecs": codec_breakdown,
            "projections_10y_gb": projections_10y_gb,
        }

    @staticmethod
    def _row_to_meta(row: sqlite3.Row) -> Dict[str, Any]:
        try:
            tags = json.loads(row["tags_json"] or "[]")
            if not isinstance(tags, list):
                tags = []
        except Exception:
            tags = []
        env_b = int(row["envelope_bytes"] or 0)
        orig_b = int(row["original_bytes"] or 0)
        savings_pct = round((1.0 - (env_b / orig_b)) * 100.0, 1) if orig_b > 0 else 0.0
        # Simulated on-chain tx metadata overhead (text + tags + 80B media_ref, zero Base64)
        text_overhead = 920 + len((row["caption"] or "").encode("utf-8")) + len(" ".join(tags).encode("utf-8"))
        simulated_total_tx_bytes = text_overhead + env_b
        return {
            "media_id": str(row["media_id"]),
            "envelope_sha256": str(row["envelope_sha256"]),
            "author": str(row["author"]),
            "caption": str(row["caption"]),
            "tags": tags,
            "tier_id": str(row["tier_id"]),
            "demo_fee_bct": float(row["demo_fee_bct"]),
            "surge_multiplier": float(row["surge_multiplier"]),
            "codec": str(row["codec"]),
            "mime": str(row["mime"]),
            "header_mode": str(row["header_mode"]),
            "envelope_byte_hex": str(row["envelope_byte_hex"]),
            "deflate_used": bool(row["deflate_used"]),
            "envelope_bytes": env_b,
            "raw_bytes": int(row["raw_bytes"] or 0),
            "original_bytes": orig_b,
            "savings_pct": savings_pct,
            "width": int(row["width"] or 0),
            "height": int(row["height"] or 0),
            "quality": int(row["quality"] or 0),
            "header_hex": str(row["header_hex"] or ""),
            "raw_magic_hex": str(row["raw_magic_hex"] or ""),
            "chunk_count_32k": int(row["chunk_count_32k"] or 1),
            "first_chunk_hdr_hex": str(row["first_chunk_hdr_hex"] or ""),
            "simulated_text_tx_bytes": text_overhead,
            "simulated_total_tx_bytes": simulated_total_tx_bytes,
            "blob_url": f"/api/v1/media-beta/items/{row['media_id']}/blob",
            "created_at": float(row["created_at"]),
            "beta_sandbox": True,
            "on_chain": False,
        }
