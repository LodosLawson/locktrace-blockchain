"""
LockTrace Native Acceleration Bridge (Python <-> Rust / PyO3)
==============================================================
Dual-Engine Architecture:
- If `locktrace_rs` (compiled Rust native extension) is present:
    routes cryptographic, Merkle, and PoW calculations directly to native Rust.
- If `locktrace_rs` is not compiled/available:
    seamlessly falls back to optimized Python OpenSSL implementations with zero downtime.
"""

import re
import json
import secrets
import hashlib
import threading
from typing import Tuple, List, Optional

_HAS_NATIVE_RUST = False
_RUST_CORE = None

try:
    import locktrace_rs
    _HAS_NATIVE_RUST = True
    _RUST_CORE = locktrace_rs
except Exception:
    _HAS_NATIVE_RUST = False
    _RUST_CORE = None


def is_rust_accelerated() -> bool:
    """Returns True if the native Rust engine is loaded and active."""
    return _HAS_NATIVE_RUST and _RUST_CORE is not None


def get_engine_status() -> dict:
    """Returns real-time status of the cryptographic execution engine."""
    if is_rust_accelerated():
        return {
            "engine": "Rust Native (PyO3 / SIMD Accelerated)",
            "version": getattr(_RUST_CORE, "__version__", "2.8.0"),
            "accelerated": True,
        }
    return {
        "engine": "Python OpenSSL (Constant-Time SECP256k1 Fallback)",
        "version": "Standard",
        "accelerated": False,
    }


# ── Cryptography Bridge ───────────────────────────────────────────
def fast_public_key_to_address(public_key_hex: str) -> Optional[str]:
    """Derives BCT address using Rust native engine or Python OpenSSL fallback."""
    if is_rust_accelerated():
        try:
            # If Rust engine returns None/empty, key is invalid; do NOT fall back to Python!
            res = _RUST_CORE.public_key_to_address(public_key_hex)
            return res if res else None
        except Exception:
            return None

    # Python Fallback
    try:
        from core.wallet import public_key_to_address as py_addr
        res = py_addr(public_key_hex)
        return res if res else None
    except Exception:
        return None


def fast_verify_signature(public_key_hex: str, message: str, signature_hex: str) -> bool:
    """Verifies SECP256k1 Low-S signature using Rust native engine or Python OpenSSL fallback."""
    if is_rust_accelerated():
        try:
            return bool(_RUST_CORE.verify_signature(public_key_hex, message, signature_hex))
        except Exception:
            pass

    from core.wallet import verify_signature as py_verify
    return py_verify(public_key_hex, message, signature_hex)


def fast_batch_verify_signatures(items: List[Tuple[str, str, str]]) -> List[bool]:
    """
    Batch verifies multiple SECP256k1 signatures in parallel across all CPU cores.
    Uses native Rust Rayon parallel iterator if available, or Python OpenSSL fallback.
    """
    if is_rust_accelerated():
        try:
            return list(_RUST_CORE.batch_verify_signatures(items))
        except Exception:
            pass

    from core.wallet import verify_signature as py_verify
    return [py_verify(pub, data, sig) for (pub, data, sig) in items]


HEX_64_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
MAX_SPV_DEPTH = 32
MAX_MERKLE_LEAVES = 50_000


def fast_verify_spv_proof(
    target_hash: str,
    merkle_root: str,
    proof_steps: List[Tuple[str, str]],
    tx_count: Optional[int] = None,
) -> bool:
    """Verifies SPV Merkle inclusion proof in microseconds using Rust engine or Python fallback."""
    t_clean = (target_hash or "").strip().lower()
    r_clean = (merkle_root or "").strip().lower()

    if not HEX_64_PATTERN.match(t_clean) or not HEX_64_PATTERN.match(r_clean):
        return False

    # Empty blocks have a root of 64 zeros and contain no transactions.
    # An all-zero hash is also not a valid transaction hash.
    empty_sentinel = "0" * 64
    if r_clean == empty_sentinel or t_clean == empty_sentinel:
        return False

    if not proof_steps:
        # Empty proof is ONLY valid for a single-transaction block (tx_count == 1)
        if tx_count is not None and int(tx_count) != 1:
            return False
        return t_clean == r_clean

    # DoS protection: prevent unbounded proof steps
    if len(proof_steps) > MAX_SPV_DEPTH:
        return False

    clean_steps: List[Tuple[str, str]] = []
    for direction, sibling in proof_steps:
        d = str(direction).strip().lower()
        s = str(sibling).strip().lower()
        if d not in ("left", "right") or not HEX_64_PATTERN.match(s):
            return False
        clean_steps.append((d, s))

    if is_rust_accelerated():
        try:
            return bool(_RUST_CORE.verify_spv_proof(t_clean, r_clean, clean_steps))
        except Exception:
            pass

    current = t_clean
    for d, sib in clean_steps:
        # Enforce solitary leaf direction: duplicated odd leaf must be on the right
        if sib == current and d != "right":
            return False
        if d == "left":
            combined = (sib + current).encode("utf-8")
        else:
            combined = (current + sib).encode("utf-8")
        current = hashlib.sha256(combined).hexdigest()

    return current == r_clean


# ── Merkle Tree Bridge ────────────────────────────────────────────
def fast_compute_merkle_root(tx_hashes: List[str]) -> str:
    """Computes SHA-256 Merkle root using Rust native engine or Python fallback (CVE-2012-2459 protected)."""
    if not tx_hashes:
        return "0" * 64
    if len(tx_hashes) > MAX_MERKLE_LEAVES:
        raise ValueError(f"compute_merkle_root limit exceeded: {len(tx_hashes)} > {MAX_MERKLE_LEAVES}")

    clean_hashes = [str(h).strip().lower() for h in tx_hashes]
    if any(not HEX_64_PATTERN.match(h) for h in clean_hashes):
        raise ValueError("Invalid transaction hash format in Merkle tree")

    # CVE-2012-2459: Block must not contain duplicate transaction hashes
    if len(clean_hashes) != len(set(clean_hashes)):
        raise ValueError("CVE-2012-2459: Duplicate transaction hashes in block")

    if is_rust_accelerated():
        try:
            return _RUST_CORE.compute_merkle_root(clean_hashes)
        except ValueError:
            raise
        except Exception:
            pass

    level = clean_hashes
    while len(level) > 1:
        next_level = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else level[i]
            combined = (left + right).encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level

    return level[0]


# ── PoW Mining Bridge ─────────────────────────────────────────────
def fast_solve_pow(
    candidate: dict,
    target_difficulty: int,
    max_nonces: int = 1_000_000,
    start_nonce: int = 0
) -> Tuple[bool, int, str, float]:
    """
    Parallel PoW mining using Rust native multi-threaded engine or CPU/GPU fallback.
    Immune to magic nonce splitting DoS (LT-POW-01) and redundant chunk re-computation (BUG-01).
    Supports start_nonce parameter to avoid re-scanning identical nonce ranges (AUD14-03).
    """
    try:
        target_diff = int(target_difficulty)
        if target_diff < 1 or target_diff > 64:
            return False, 0, "", 0.0
    except Exception:
        return False, 0, "", 0.0
    max_n = max(1, int(max_nonces))
    s_nonce = max(0, int(start_nonce))
    if is_rust_accelerated():
        try:
            blk_ver = int(candidate.get("version", 2) or 2)
            if blk_ver >= 2 and all(k in candidate for k in ("index", "merkle_root", "previous_hash", "timestamp")):
                dummy = {
                    "version": blk_ver,
                    "index": int(candidate["index"]),
                    "merkle_root": str(candidate["merkle_root"]),
                    "previous_hash": str(candidate["previous_hash"]),
                    "timestamp": candidate["timestamp"],
                    "miner": str(candidate.get("miner", "Genesis-Validator")),
                    "nonce": 0,
                }
            else:
                dummy = dict(candidate)
            sentinel = f"__BCT_NONCE_{secrets.token_hex(16)}__"
            dummy["nonce"] = sentinel
            serialized = json.dumps(dummy, sort_keys=True, allow_nan=False)
            target_token = f'"nonce": "{sentinel}"'
            token_pos = serialized.find(target_token)
            if token_pos != -1:
                prefix = serialized[:token_pos + len('"nonce": ')]
                suffix = serialized[token_pos + len(target_token):]
                # Bound each native Rust FFI call to <= 1,000,000 nonces to prevent Rayon pool starvation
                chunk_cap = 1_000_000
                scanned = 0
                last_hr = 0.0
                while scanned < max_n:
                    batch = min(chunk_cap, max_n - scanned)
                    ok, nonce, h, hr = _RUST_CORE.solve_pow(prefix, suffix, target_diff, batch, s_nonce + scanned)
                    last_hr = float(hr)
                    if ok:
                        return True, int(nonce), str(h), last_hr
                    scanned += batch
                return False, 0, "", last_hr
        except Exception:
            pass

    # AUD12-07 & AUD14-03: Use singleton shared miner engine with start_nonce support
    miner = get_shared_miner_engine()
    return miner.solve_pow(candidate, target_diff, max_n, start_nonce=s_nonce)


_SHARED_MINER = None
_SHARED_MINER_LOCK = threading.Lock()


def get_shared_miner_engine():
    """Returns singleton instance of LockTraceMinerEngine, eliminating driver re-init overhead."""
    global _SHARED_MINER
    if _SHARED_MINER is None:
        with _SHARED_MINER_LOCK:
            if _SHARED_MINER is None:
                from core.gpu_miner import LockTraceMinerEngine
                _SHARED_MINER = LockTraceMinerEngine(preferred_engine="auto")
    return _SHARED_MINER


# ── Hybrid Safe Batch SHA-256, Human-Challenge PoW & Chain-Link Verifier ──
def fast_batch_sha256_hex(payloads: List[str]) -> List[str]:
    """
    Parallel SHA-256 hex hashing for pre-serialized canonical payloads.
    Python retains canonical serialization SSOT -> zero cross-language consensus drift.
    """
    if not payloads:
        return []
    if is_rust_accelerated() and hasattr(_RUST_CORE, "batch_sha256_hex"):
        try:
            return list(_RUST_CORE.batch_sha256_hex(payloads))
        except Exception:
            pass
    return [hashlib.sha256(str(p).encode("utf-8")).hexdigest() for p in payloads]


def fast_verify_human_challenge_pow(challenge_prefix: str, nonce: str, difficulty_bits: int) -> bool:
    """
    Zero-allocation leading-zero-bit check for SHA-256(f"{challenge_prefix}:{nonce}").
    Delegates to Rust native engine when active, with identical Python fallback.
    """
    try:
        bits = int(difficulty_bits)
        if not challenge_prefix or not nonce or bits < 1 or bits > 32:
            return False
        if len(str(challenge_prefix)) > 256 or len(str(nonce)) > 128:
            return False
    except Exception:
        return False

    if is_rust_accelerated() and hasattr(_RUST_CORE, "verify_human_challenge_pow"):
        try:
            return bool(_RUST_CORE.verify_human_challenge_pow(str(challenge_prefix), str(nonce), bits))
        except Exception:
            pass

    digest = hashlib.sha256(f"{challenge_prefix}:{nonce}".encode("utf-8")).digest()
    full_bytes = bits // 8
    rem_bits = bits % 8
    if any(b != 0 for b in digest[:full_bytes]):
        return False
    if rem_bits > 0:
        mask = (0xFF << (8 - rem_bits)) & 0xFF
        if (digest[full_bytes] & mask) != 0:
            return False
    return True


def fast_verify_chain_links(blocks: List[Tuple[int, str, str, str, List[str], int]]) -> Tuple[bool, str]:
    """
    Pure cryptographic chain-linkage, PoW leading-zero, and Merkle-root batch verifier.
    Each tuple: (block_index, expected_hash, previous_hash, declared_merkle_root, tx_hashes, min_leading_zeros).
    Zero economic/business rules duplicated in Rust.
    """
    if not blocks:
        return True, "Empty chain slice verified."
    if is_rust_accelerated() and hasattr(_RUST_CORE, "verify_chain_links_batch"):
        try:
            ok, msg = _RUST_CORE.verify_chain_links_batch(blocks)
            return bool(ok), str(msg)
        except Exception:
            pass

    # Identical pure-Python fallback
    for i in range(1, len(blocks)):
        prev = blocks[i - 1]
        curr = blocks[i]
        if int(curr[0]) != int(prev[0]) + 1:
            return False, f"Block index discontinuity: {prev[0]} followed by {curr[0]}"
        if str(curr[2]).lower() != str(prev[1]).lower():
            return False, f"Broken previous_hash link at block #{curr[0]}"

    for idx, hash_hex, _prev_hash, merkle_hex, tx_hashes, min_zeros in blocks:
        h = str(hash_hex or "").lower()
        if len(h) != 64 or not all(c in "0123456789abcdef" for c in h):
            return False, f"Invalid 64-char hex block hash at block #{idx}"
        if int(idx) > 0 and int(min_zeros) > 0:
            req = min(int(min_zeros), 64)
            if not h.startswith("0" * req):
                return False, f"Block #{idx} hash does not meet {req} leading-zero PoW target"
        if not tx_hashes:
            if str(merkle_hex or "").lower() != ("0" * 64):
                return False, f"Non-zero merkle root for empty block #{idx}"
        else:
            if not merkle_hex:
                return False, f"Missing merkle root for non-empty block #{idx}"
            try:
                calc = fast_compute_merkle_root(tx_hashes)
            except ValueError as e:
                return False, f"Merkle root error at block #{idx}: {e}"
            if calc.lower() != str(merkle_hex).lower():
                return False, f"Merkle root mismatch at block #{idx}"
    return True, f"Verified {len(blocks)} blocks cryptographically."

