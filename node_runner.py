#!/usr/bin/env python3
"""
LockTrace Blockchain - Decentralized P2P Validator, PoW Miner & Verified Web Server (v2.40.0)
============================================================================================
Run your own independent archival validator, Proof-of-Work miner (Rust Rayon / Multi-Worker CPU),
and cryptographically verified decentralized Web Wallet on Linux, macOS, or Windows with
ZERO external Python package dependencies!

Key Capabilities:
  1. SHA-256 Checksum & ECDSA Release Signature Guard for Frontend Integrity.
  2. Local & Server Decentralized Web Hosting (`--local`, `--server`, `--open`).
  3. Hybrid GPU (OpenCL / NVIDIA / AMD / Intel) & Multi-Worker CPU PoW Miner (`--miner-engine`).
  4. v2.6.0 P2P Compact Block Relay (~90% bandwidth reduction).
  5. v2.7.0 Decentralized State Snapshot Sync (warp sync with verified state root).
  6. v2.9.4 Native Rust Acceleration Engine & Multi-Layer Hardening.

Usage:
    # Local Mode (Accessible only on your computer at http://127.0.0.1:5050)
    python node_runner.py --local --open

    # Server Mode (Accessible across LAN / Internet at http://0.0.0.0:5050)
    python node_runner.py --server --port 5050

    # Verify Frontend SHA-256 & ECDSA Signature Only
    python node_runner.py --verify-frontend
"""

import argparse
import hashlib
import hmac
import http.client
import ctypes
import ipaddress
import json
import logging
import math
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

logger = logging.getLogger("LockTraceNode")

DEFAULT_SEED = "https://www.locktrace.space"
FALLBACK_SEED = "https://locktrace.space"
MAINNET_GENESIS_HASH = "000f37c14b84937c84c1787755dae58a6db697aedc8636379595b55330743dd4"
VERSION = "2.40.0"

# ═════════════════════════════════════════════════════════════════════
# HIGH-PERFORMANCE MINING ENGINE (OPENCL GPU & MULTI-WORKER CPU)
# ═════════════════════════════════════════════════════════════════════
class LockTraceMinerEngine:
    def __init__(self, preferred_engine: str = "auto", device_id: int = 0):
        self.preferred_engine = preferred_engine.lower()
        self.device_id = device_id
        self.gpu_device_name = ""
        self.gpu_platform_name = ""
        self.gpu_ready = False
        self._cl = None
        self._cl_platform = None
        self._cl_device = None
        self._init_hardware()

    def _init_hardware(self):
        if self.preferred_engine == "cpu":
            return
        try:
            cl_lib = None
            if os.name == "nt":
                try:
                    cl_lib = ctypes.windll.OpenCL
                except Exception:
                    cl_lib = None
            else:
                for lib_name in ["libOpenCL.so.1", "libOpenCL.so"]:
                    try:
                        cl_lib = ctypes.CDLL(lib_name)
                        break
                    except Exception:
                        continue

            if cl_lib is None:
                return

            self._cl = cl_lib
            num_platforms = ctypes.c_uint32()
            self._cl.clGetPlatformIDs(0, None, ctypes.byref(num_platforms))
            if num_platforms.value == 0:
                return

            platforms = (ctypes.c_void_p * num_platforms.value)()
            self._cl.clGetPlatformIDs(num_platforms.value, platforms, None)
            self._cl_platform = platforms[0]

            name_buf = ctypes.create_string_buffer(1024)
            self._cl.clGetPlatformInfo.argtypes = [
                ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p
            ]
            self._cl.clGetPlatformInfo(self._cl_platform, 0x0902, 1024, name_buf, None)
            self.gpu_platform_name = name_buf.value.decode("utf-8", errors="ignore").strip()

            num_devices = ctypes.c_uint32()
            self._cl.clGetDeviceIDs.argtypes = [
                ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint32,
                ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_uint32)
            ]
            CL_DEVICE_TYPE_ALL = 0xFFFFFFFF
            err = self._cl.clGetDeviceIDs(
                self._cl_platform, CL_DEVICE_TYPE_ALL, 0, None, ctypes.byref(num_devices)
            )
            if err != 0 or num_devices.value == 0:
                return

            dev_count = int(num_devices.value)
            devices = (ctypes.c_void_p * dev_count)()
            err = self._cl.clGetDeviceIDs(
                self._cl_platform, CL_DEVICE_TYPE_ALL, dev_count, devices, None
            )
            if err != 0:
                return

            dev_idx = min(max(0, int(self.device_id)), dev_count - 1)
            self._cl_device = devices[dev_idx]

            dev_buf = ctypes.create_string_buffer(1024)
            self._cl.clGetDeviceInfo.argtypes = [
                ctypes.c_void_p, ctypes.c_uint32, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p
            ]
            self._cl.clGetDeviceInfo(self._cl_device, 0x102B, 1024, dev_buf, None)
            self.gpu_device_name = dev_buf.value.decode("utf-8", errors="ignore").strip()
            self.gpu_ready = True
        except Exception:
            self.gpu_ready = False

    def get_engine_info(self) -> dict:
        cpu_count = os.cpu_count() or 4
        try:
            from core.native_bridge import is_rust_accelerated
            if is_rust_accelerated():
                return {
                    "active_engine": f"Rust Rayon Parallel Core ({cpu_count} Threads)",
                    "device_name": "SIMD/Rayon Native Accelerated Core",
                    "platform": sys.platform,
                    "gpu_available": self.gpu_ready,
                    "opencl_kernel_active": False,
                }
        except Exception:
            pass
        if self.gpu_ready and self.preferred_engine != "cpu":
            return {
                "active_engine": f"CPU Multi-Worker ({cpu_count} Threads | OpenCL Device Detected)",
                "device_name": self.gpu_device_name,
                "platform": self.gpu_platform_name,
                "gpu_available": True,
                "opencl_kernel_active": False,
            }
        return {
            "active_engine": f"CPU Multi-Worker ({cpu_count} Threads)",
            "device_name": "Host Processor",
            "platform": sys.platform,
            "gpu_available": self.gpu_ready,
            "opencl_kernel_active": False,
        }

    def solve_pow(
        self,
        block_candidate: dict,
        target_difficulty: int,
        max_nonces: int = 1_000_000,
        stop_event: threading.Event = None,
        start_nonce: int = 0
    ) -> tuple:
        try:
            target_diff = int(target_difficulty)
            if target_diff < 1 or target_diff > 64:
                return False, 0, "", 0.0
        except Exception:
            return False, 0, "", 0.0

        # Build canonical v2 header-only payload for PoW (matches core/blockchain.py Block._header_hash)
        ver = int(block_candidate.get("version", 2))
        if ver >= 2:
            dummy = {
                "version": ver,
                "index": int(block_candidate["index"]),
                "merkle_root": str(block_candidate["merkle_root"]),
                "previous_hash": str(block_candidate["previous_hash"]),
                "timestamp": block_candidate["timestamp"],
                "miner": str(block_candidate.get("miner") or ""),
                "nonce": 0,
            }
        else:
            dummy = dict(block_candidate)
        sentinel = f"__LOCKTRACE_NONCE_{secrets.token_hex(16)}__"
        dummy["nonce"] = sentinel
        serialized = json.dumps(dummy, sort_keys=True)
        target_token = f'"nonce": "{sentinel}"'
        token_pos = serialized.find(target_token)
        if token_pos == -1:
            return False, 0, "", 0.0

        prefix = serialized[:token_pos + len('"nonce": ')]
        suffix = serialized[token_pos + len(target_token):]
        target_prefix = "0" * target_diff

        s_nonce = max(0, int(start_nonce))
        max_n = max(1, int(max_nonces))
        t_start = time.perf_counter()

        # 1. Native Rust Rayon acceleration when core.native_bridge is available
        try:
            from core.native_bridge import is_rust_accelerated, _RUST_CORE
            if is_rust_accelerated() and _RUST_CORE is not None:
                chunk_size = 200_000
                scanned = 0
                last_hr = 0.0
                while scanned < max_n:
                    if stop_event and stop_event.is_set():
                        break
                    batch = min(chunk_size, max_n - scanned)
                    ok, nonce, h, hr = _RUST_CORE.solve_pow(prefix, suffix, target_diff, batch, s_nonce + scanned)
                    last_hr = float(hr)
                    if ok:
                        return True, int(nonce), str(h), last_hr
                    scanned += batch
                return False, 0, "", last_hr
        except Exception:
            pass

        # 2. Multi-Worker CPU Pool fallback (Zero external dependencies)
        workers = max(1, min(os.cpu_count() or 4, 16))
        end_nonce = s_nonce + max_n
        chunk_size = max(10_000, min(50_000, (max_n + workers - 1) // workers))
        found_flag = threading.Event()
        result_box = {"nonce": -1, "hash": ""}
        hashes_lock = threading.Lock()
        total_hashes = [0]
        base_sha = hashlib.sha256(prefix.encode("utf-8"))
        suffix_bytes = suffix.encode("utf-8")

        def _worker(w_start: int, w_end: int):
            local_count = 0
            for n in range(w_start, w_end):
                if found_flag.is_set() or (stop_event and stop_event.is_set()):
                    break
                h_ctx = base_sha.copy()
                h_ctx.update(str(n).encode("ascii"))
                h_ctx.update(suffix_bytes)
                h_hex = h_ctx.hexdigest()
                local_count += 1
                if h_hex.startswith(target_prefix):
                    with hashes_lock:
                        if not found_flag.is_set():
                            found_flag.set()
                            result_box["nonce"] = n
                            result_box["hash"] = h_hex
                    break
            with hashes_lock:
                total_hashes[0] += local_count

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = []
            for base in range(s_nonce, end_nonce, chunk_size):
                if found_flag.is_set() or (stop_event and stop_event.is_set()):
                    break
                futures.append(pool.submit(_worker, base, min(base + chunk_size, end_nonce)))
            for f in futures:
                f.result()

        elapsed = max(0.0001, time.perf_counter() - t_start)
        hashrate = round(total_hashes[0] / elapsed, 2)
        if result_box["hash"]:
            return True, result_box["nonce"], result_box["hash"], hashrate
        return False, 0, "", hashrate

ATOMIC_UNIT = 100_000_000
TOTAL_SUPPLY = 1_000_000_000_000.0
TREASURY_ADDRESS = "BCT_HAZINE_0000000000000000000000000000000000000000"
BRIDGE_VAULT_ADDRESS = "BCT_BRIDGE_VAULT_000000000000000000000000000000000"
VALIDATOR_STAKE_VAULT_ADDRESS = "BCT_STAKE_VAULT_00000000000000000000000000000000"
BNS_ESCROW_VAULT_ADDRESS = "BCT_BNS_ESCROW_0000000000000000000000000000000"
BLOCK_REWARD = 0.05
POW_HARDENING_HEIGHT = 1304
V3_CONSENSUS_HEIGHT = int(os.environ.get("BCT_V3_CONSENSUS_HEIGHT", "1500"))
V4_CONSENSUS_HEIGHT = int(os.environ.get("BCT_V4_CONSENSUS_HEIGHT", "2000"))  # v2.38.0: must match config.py
# Mainnet blocks sealed before today's checks existed (docs/SOLVENCY_ANOMALY_NOTE.md). Each one is accepted only
# with exactly this hash, so a full sync from genesis can pass them. Never add newer blocks here.
HISTORICAL_BLOCKS = {
    367: "000dfcd6a5f6894fa1ca80bc6c36e2d9a73b323d8fb09704933f6d2b1c1ccfd1",
    368: "0003f0ffffb079d4559f0e36077c56003743c798f566d7e029c9fb2e5a329874",
    369: "000787b8235717f5c94b69269a20428bbee742b98a561849f3d839ccf827f6fc",
    376: "000abddd88db72a9a318573f6989137c0f9ac722da35d0ba10612ff1ac9be8d0",
    441: "000630a68425476acbc774905f0692cdd001d814271974d99777f27c8c8855f3",
    451: "000180963938e29fb7c474640c6eb14f2a4c56348f64903135f968f8edd79d23",
    454: "0005d6bbe4799d00ba8e02e57370bf8424ab220186ab488f10d2e9f189f4ad4f",
    459: "000e849dace5190a7a57f29ce7e7e0f73d891506b2cfc5ea92f8880366781c57",
    462: "000c77c19754d5080ad4e9227558953d883309727dacb4dfcc2280108ee11799",
    466: "0004446bf66aa9d94bbf1c1351c0fd35245cc0c290058265804d51323c8726e9",
    467: "000ba8b5448802f8d5c5a2a4a2255361feb17acd5e7c5353acd5608df3f88634",
    468: "000a77eea1e8e0cea7a470003b44cc0b4ba67543d3fc7e9fa8b4808e79316d41",
    470: "0007dcf12004b2b27d051e19daae78883063c648730ae91c9880f95ad2dbba3f",
    472: "00017230cf6901807a317382fa185bc033529dfbd00bc28ddb62b1e54a813ac0",
    478: "00072292f30baa99b556a26febba3e16953273ecdcd5f241a5db5c7290b9aeff",
    479: "0005765e3139acf4283627c521d861f83af164b3967f55fbededd7515c4eca34",
    480: "000d4ce4c958a50d6dba5ce5bf7ad1474ec0727a8a062ad79168b96430b8288f",
    489: "000bc639c4bf3921976fc570bdd2666cdcd3edc759118550dbdaf16312348b8e",
    588: "00f5d8a46babd6a5e8968989b5484144b8e801d6a2899496c19eba21e92b995b",
    589: "00d33e029a6ff30cb0ac1e066d8416a7418a8d82c64a2dc104a942ca0be0e95b",
    1379: "0000bf667579a944711d9b64f7296ddfe2da49532c1093979f19ebf10557e58a",
}
SOCIAL_SPLIT_HEIGHT = int(os.environ.get("BCT_SOCIAL_SPLIT_HEIGHT", "1509"))  # must match config.py
V4_OBSERVER_EPOCH_BLOCKS = 100
V4_OBSERVER_MIN_EPOCH_BLOCKS = 10
V4_ATTESTATION_WINDOW_BLOCKS = 3
V4_SOLO_VALIDATOR_START_PERCENT = 40
V4_SOLO_VALIDATOR_MIN_PERCENT = 25
V4_SOLO_VALIDATOR_WEEK_BLOCKS = 30240
V4_PROPOSER_BASE_PERCENT = 45
V4_PROPOSER_ATTESTATION_BONUS_PERCENT = 5
MIN_VALIDATOR_STAKE = 1000.0
ALLOW_AUTONOMOUS_MINING = os.environ.get("LOCKTRACE_ALLOW_AUTONOMOUS_MINING", "0") == "1"
HARDENED_BASE_DIFFICULTY = 5
HARDENED_MIN_DIFFICULTY = 4
MAX_DIFFICULTY = 8
MIN_TRANSACTION = 3.0
MAX_TRANSACTION = 10_000_000.0
MAX_BLOCK_TRANSACTIONS = 5_000

# Official Immutable LockTrace Frontend Release Signing Trust Anchor (SECP256k1 Public Key)
RELEASE_AUTHORITY_ADDRESS = "BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080"
RELEASE_AUTHORITY_PUBKEY = (
    "5e3686d4e64119cc049dd966e57150a04db4160a335610c8740748ba618c0023"
    "21a5882ed90bfd5597bc144a7c4926369aec9b89070d3d337819d6626c67a150"
)

TAMPER_WARNING_TEXT = '⛔ "WARNING: This frontend file has been modified or tampered with! Execution blocked."'

# Slashed malicious actor blacklist (Equivocation & Dust-Mining Exploitation)
SLASHED_MALICIOUS_VALIDATORS = {
    "bct3a5f3ce88254c92f1daa43caa96c3bb0e2ca163b",
    "bct35d240a88e37513fdd4f07e93363adb7f24c5b39",
    "bctdc88fceb46881c318efa5e6ffc333eee931a8fbd",
    "bcta482e0a97003f22f15afddb234cc8deb93bb1e0a",
    "bct4a9207a5be60786264cc0653aba1a8568c91f5a0",
}


def _to_units(val: float) -> int:
    return int((Decimal(str(val)) * ATOMIC_UNIT).to_integral_value(rounding=ROUND_HALF_UP))


def _is_valid_bct_address(addr: str) -> bool:
    if not addr or not isinstance(addr, str):
        return False
    clean = addr.strip()
    up = clean.upper()
    if up in (TREASURY_ADDRESS, "GENESIS_VAULT", BRIDGE_VAULT_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS, BNS_ESCROW_VAULT_ADDRESS):
        return True
    return up.startswith("BCT") and len(clean) == 43 and all(c in "0123456789abcdefABCDEF" for c in clean[3:])


def _normalize_bct_address(addr: str) -> str:
    if not addr or not isinstance(addr, str):
        return ""
    clean = addr.strip()
    up = clean.upper()
    if up in (TREASURY_ADDRESS, "GENESIS_VAULT", BRIDGE_VAULT_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS, BNS_ESCROW_VAULT_ADDRESS):
        return up
    if len(clean) == 43 and clean[:3].upper() == "BCT" and all(c in "0123456789abcdefABCDEF" for c in clean[3:]):
        return "BCT" + clean[3:].lower()
    return clean


# >>> LOCKTRACE-SHARED-CONSENSUS-RULES BEGIN >>>
import hashlib as _cr_hashlib
import json as _cr_json
import math as _cr_math
import re as _cr_re
from decimal import Decimal as _CRDecimal, ROUND_HALF_UP as _CR_ROUND_HALF_UP

CR_TREASURY = "BCT_HAZINE_0000000000000000000000000000000000000000"
CR_BRIDGE_VAULT = "BCT_BRIDGE_VAULT_000000000000000000000000000000000"
CR_STAKE_VAULT = "BCT_STAKE_VAULT_00000000000000000000000000000000"
CR_ESCROW_VAULT = "BCT_BNS_ESCROW_0000000000000000000000000000000"
CR_PROTECTED_VAULTS = frozenset({CR_BRIDGE_VAULT, CR_STAKE_VAULT, CR_ESCROW_VAULT})

# Protocol constants (defaults mirror config.py). Consensus amounts are fixed protocol rules.
CR_PARAMS = {
    "network_name": "mainnet",
    "fee_percent": 0.01,
    "min_transfer_fee": 0.001,
    "space_post_fee": 0.10,
    "space_like_fee": 0.01,
    "space_comment_fee": 0.02,
    "space_follow_fee": 1.00,
    "post_royalty_transfer_fee": 0.50,
    "post_royalty_bulk_fee": 1000.0,
    "room_create_fees": (50.0, 25.0, 10.0),
    "room_avatar_seal_fee": 2.00,
    "room_transfer_fee": 0.50,
    "room_topic_fee": 0.25,
    "room_reply_fee": 0.05,
    "room_upvote_fee": 0.01,
    "bns_fees": (100.0, 50.0, 10.0),
    "bns_transfer_fee": 0.50,
    "bns_set_price_fee": 0.05,
    "bns_set_primary_fee": 0.05,
    "bns_cancel_offer_fee": 0.01,
    "bns_offer_fee": 0.05,
    "avatar_equip_fee": 0.20,
    "avatar_swap_fee": 0.40,
    "photo_report_fee": 2.00,
    "photo_like_fee": 0.05,
    "photo_comment_fee": 0.07,
}

CR_USER_TX_PREFIXES = {
    "space_post": ("SPACE_POST:",),
    "space_photo": ("SPACE_PHOTO:",),
    "photo_penalty": ("SPACE_PHOTO:",),
    "photo_report": ("PHOTO_REPORT:",),
    "space_like": ("SPACE_LIKE:",),
    "space_comment": ("SPACE_COMMENT:",),
    "space_follow": ("SPACE_FOLLOW:", "FOLLOW:"),
    "space_royalty_transfer": ("SPACE_ROYALTY_TRANSFER:", "POST_ROYALTY_TRANSFER:"),
    "space_royalty_transfer_all": ("SPACE_ROYALTY_TRANSFER_ALL:", "POST_ROYALTY_TRANSFER_ALL:"),
    "bns_register": ("BNS_REGISTER:", "BNS_REG:"),
    "bns_transfer": ("BNS_TRANSFER:",),
    "bns_set_price": ("BNS_SET_PRICE:", "BNS_PRICE:"),
    "bns_buy": ("BNS_BUY:",),
    "bns_set_primary": ("BNS_SET_PRIMARY:",),
    "bns_offer": ("BNS_OFFER:",),
    "bns_cancel_offer": ("BNS_CANCEL_OFFER:",),
    "bns_accept_offer": ("BNS_ACCEPT_OFFER:",),
    "bns_expire_offer": ("BNS_EXPIRE_OFFER:",),
    "room_create": ("ROOM_CREATE:",),
    "room_set_avatar": ("ROOM_SET_AVATAR:", "ROOM_AVATAR:"),
    "room_transfer": ("ROOM_TRANSFER:",),
    "room_topic": ("ROOM_TOPIC:",),
    "room_reply": ("ROOM_REPLY:",),
    "room_upvote": ("ROOM_UPVOTE:",),
    "room_verify": ("ROOM_VERIFY:",),
    "avatar_mint": ("AVATAR_MINT:",),
    "avatar_equip": ("AVATAR_EQUIP:",),
    "validator_stake": ("VALIDATOR_STAKE:",),
    "validator_unstake": ("VALIDATOR_UNSTAKE:",),
    "wallet_burn": ("WALLET_BURN:", "BURN_WALLET:"),
}

CR_TREASURY_RECEIVER_TYPES = frozenset({
    "space_post", "space_photo", "photo_penalty", "photo_report",
    "space_like", "space_comment", "space_follow",
    "space_royalty_transfer", "space_royalty_transfer_all",
    "bns_register", "bns_transfer", "bns_set_price", "bns_set_primary", "bns_cancel_offer",
    "room_create", "room_set_avatar", "room_transfer", "room_topic", "room_reply", "room_upvote", "room_verify",
    "avatar_mint", "avatar_equip", "wallet_burn",
})


# ---------------- On-chain photos (valid from SOCIAL_SPLIT_HEIGHT) ----------------
CR_PHOTO_TYPES = frozenset({"space_photo", "photo_penalty", "photo_report"})
# Public keys of the nodes whose photo check is accepted. Empty: no photo can be published.
CR_PHOTO_GATE_KEYS = (
    "9c40df8dd3e932bcc6004f05b1d28c6875fe39c4e1d4960cf154863fdb01eaee46a962c2626500415c4faf613772c1f54debf5a9191615b5a00efe2a5e5ebc34",  # main node, locktrace.space
)
CR_PHOTO_POST_PREFIX = "photo_"  # reserved: text posts cannot use it
CR_PHOTO_CODECS = frozenset({"avif", "webp", "jpeg"})
CR_PHOTO_MAX_BYTES = 256 * 1024
CR_PHOTO_MAX_PIXELS = 3_000_000
CR_PHOTO_MAX_EDGE = 2560
CR_PHOTO_BLOCK_MAX_COUNT = 3
CR_PHOTO_BLOCK_MAX_BYTES = 800 * 1024
CR_PHOTO_REPORTS_TO_BLUR = 3
_CR_HEX64 = _cr_re.compile(r"[0-9a-f]{64}")
_CR_SIGN_TAIL = _cr_re.compile(r"[0-9]{1,16}(\.[0-9]{1,9})?:[0-9]{1,12}")  # timestamp:account nonce


def cr_photo_media(extra):
    """The validated `media` reference of a photo transaction, or None."""
    media = extra.get("media") if isinstance(extra, dict) else None
    if not isinstance(media, dict) or set(media) != {"id", "bytes", "codec", "w", "h"}:
        return None
    if not isinstance(media["id"], str) or not _CR_HEX64.fullmatch(media["id"]):
        return None
    if any(type(media[k]) is not int for k in ("bytes", "w", "h")) or media["codec"] not in tuple(CR_PHOTO_CODECS):
        return None
    if not 0 < media["bytes"] <= CR_PHOTO_MAX_BYTES:
        return None
    if not (0 < media["w"] <= CR_PHOTO_MAX_EDGE and 0 < media["h"] <= CR_PHOTO_MAX_EDGE):
        return None
    return media if media["w"] * media["h"] <= CR_PHOTO_MAX_PIXELS else None


def cr_photo_amount_units(size_bytes) -> int:
    """0.10 BCT plus 1 BCT per started KB."""
    return cr_units(CR_PARAMS["space_post_fee"]) + ((int(size_bytes) + 1023) // 1024) * 100000000


def cr_photo_text_hash(content, bns_name="") -> str:
    return _cr_hashlib.sha256(f"{bns_name}\n{content}".encode("utf-8", "surrogatepass")).hexdigest()


def cr_photo_payload(network, author, media, text_hash) -> str:
    """What the author signs, followed by ":timestamp:nonce". The same signature backs either the photo or, if it is refused, the penalty."""
    amt_u = cr_photo_amount_units(media["bytes"])
    amount = f"{amt_u // 100000000}.{amt_u % 100000000:08d}"
    photo = f"{media['id']}:{media['bytes']}:{media['codec']}:{media['w']}x{media['h']}"
    return f"SPACE_PHOTO:{network}:{author}:{photo}:{amount}:{text_hash}"


def cr_is_photo_post(post_id) -> bool:
    return str(post_id or "").strip().startswith(CR_PHOTO_POST_PREFIX)


def cr_social_fee(tx_type, post_id="") -> float:
    """Price of a like or comment: photos cost more than text posts."""
    kind = {"space_like": "like", "space_comment": "comment"}[tx_type]
    return CR_PARAMS[("photo_" if cr_is_photo_post(post_id) else "space_") + kind + "_fee"]


def cr_photo_post_id(signed_payload) -> str:
    return CR_PHOTO_POST_PREFIX + _cr_hashlib.sha256(str(signed_payload).encode("utf-8", "surrogatepass")).hexdigest()[:32]


def cr_photo_gate_message(network, verdict, signed_payload, signature) -> str:
    """What a gate node signs: its verdict on exactly one signed upload."""
    sig = str(signature or "").strip().lower()
    sig = sig[2:] if sig.startswith("0x") else sig
    digest = _cr_hashlib.sha256(f"{signed_payload}:{sig}".encode("utf-8", "surrogatepass")).hexdigest()
    return f"PHOTO_GATE:{network}:{verdict}:{digest}"


def _cr_photo_binding_ok(tt, sender, amt_u, spl, ex, net) -> bool:
    parts = spl.split(":")
    tail = ":".join(parts[-2:])
    if not _CR_SIGN_TAIL.fullmatch(tail):
        return False
    if tt == "photo_report":
        post_id = ex.get("post_id")
        return (
            isinstance(post_id, str) and amt_u == cr_units(CR_PARAMS["photo_report_fee"])
            and spl == f"PHOTO_REPORT:{net}:{sender}:{post_id}:{tail}"
        )
    media = cr_photo_media(ex)
    if media is None or len(parts) != 11 or amt_u != cr_photo_amount_units(media["bytes"]):
        return False
    text_hash = parts[8]
    if tt == "space_photo":
        content, bns_name = ex.get("content"), ex.get("bns_name", "")
        if not isinstance(content, str) or len(content) > 280 or not isinstance(bns_name, str) or "\n" in bns_name:
            return False
        if text_hash != cr_photo_text_hash(content, bns_name) or ex.get("post_id") != cr_photo_post_id(spl):
            return False
        if cr_norm(ex.get("author", "")) != sender:
            return False
    elif not _CR_HEX64.fullmatch(text_hash) or "content" in ex or "post_id" in ex:
        return False
    return spl == cr_photo_payload(net, sender, media, text_hash) + ":" + tail


def cr_photo_tx_allowed(tx_type, extra, signature, block_index, active_height, verify_fn, network_name=None) -> bool:
    """Height gate for photo transactions, and the signed verdict of an allowed gate node."""
    if tx_type not in CR_PHOTO_TYPES:
        return True
    if int(block_index) < int(active_height):
        return False
    if tx_type == "photo_report":
        return True
    ex = extra if isinstance(extra, dict) else {}
    gate = ex.get("gate")
    if not isinstance(gate, dict) or set(gate) != {"verdict", "key", "sig"}:
        return False
    if gate["verdict"] not in (("publish", "blur") if tx_type == "space_photo" else ("reject",)):
        return False
    if gate["key"] not in CR_PHOTO_GATE_KEYS or not isinstance(gate["sig"], str):
        return False
    net = str(network_name if network_name is not None else CR_PARAMS["network_name"]).strip().lower() or "mainnet"
    return bool(verify_fn(gate["key"], cr_photo_gate_message(net, gate["verdict"], ex.get("signed_payload"), signature), gate["sig"]))


def cr_photo_block_fits(count, total_bytes) -> bool:
    return count <= CR_PHOTO_BLOCK_MAX_COUNT and total_bytes <= CR_PHOTO_BLOCK_MAX_BYTES


def cr_units(val) -> int:
    return int((_CRDecimal(str(val)) * _CRDecimal(100000000)).to_integral_value(rounding=_CR_ROUND_HALF_UP))


def cr_norm(addr) -> str:
    if not addr or not isinstance(addr, str):
        return ""
    clean = addr.strip()
    if len(clean) == 43 and clean[:3].upper() == "BCT" and all(c in "0123456789abcdefABCDEF" for c in clean[3:]):
        return "BCT" + clean[3:].lower()
    upper = clean.upper()
    if upper in ("GENESIS", "GENESIS_VAULT") or upper.startswith((
        "BCT_HAZINE_", "BCT_TREASURY_", "BCT_BURN_", "BCT_BRIDGE_VAULT_", "BCT_STAKE_VAULT_", "BCT_BNS_ESCROW_",
    )):
        return upper
    return clean


def cr_is_user_addr(addr) -> bool:
    a = cr_norm(addr)
    return len(a) == 43 and a.startswith("BCT") and all(c in "0123456789abcdef" for c in a[3:])


def cr_bns_key(name) -> str:
    s = str(name or "").strip().lower()
    while s.startswith("@"):
        s = s[1:]
    if s.endswith(".bct"):
        s = s[:-4]
    return s


def cr_num_units(tok):
    """Strict decimal token -> atomic units, or None (rejects '1e1', '.5', '+1', 'NaN')."""
    t = str(tok if tok is not None else "").strip()
    if not _cr_re.fullmatch(r"\d+(\.\d+)?", t):
        return None
    return cr_units(t)


def cr_field_bound(spl: str, value) -> bool:
    """True if `value` appears in the signed payload as one or more whole ':'-delimited fields."""
    v = str(value if value is not None else "")
    if v == "":
        return False
    return (":" + v + ":") in (str(spl) + ":")


def cr_parse_amount(val):
    if isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not _cr_math.isfinite(f) or f < 0:
        return None
    return f


def cr_validate_social_cuts(tx_type, amount, fee, extra=None, receiver="") -> bool:
    """Fixed protocol amounts on social/room actions and atomic conservation of all cut fields."""
    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False
    amt_u = cr_units(amt_f)
    fee_u = cr_units(fee_f)
    tt = str(tx_type or "transfer").strip().lower()
    ex = extra if isinstance(extra, dict) else {}
    is_sender_pays = (tt == "transfer" and ex.get("fee_mode") == "sender_pays")
    if not is_sender_pays and fee_u > amt_u:
        return False

    def _cut(key):
        if key not in ex or ex[key] is None:
            return 0
        f = cr_parse_amount(ex[key])
        return None if f is None else cr_units(f)

    t_cut = _cut("treasury_cut")
    a_cut = _cut("author_cut")
    c_cut = _cut("creator_cut")
    rc_cut = _cut("room_creator_cut")
    ta_cut = _cut("topic_author_cut")
    if None in (t_cut, a_cut, c_cut, rc_cut, ta_cut):
        return False
    norm_rec = cr_norm(receiver) if receiver else ""
    P = CR_PARAMS

    fixed = {
        "space_post": P["space_post_fee"],
        "space_like": P["space_like_fee"],
        "space_comment": P["space_comment_fee"],
        "space_follow": P["space_follow_fee"],
        "room_topic": P["room_topic_fee"],
        "room_reply": P["room_reply_fee"],
        "room_upvote": P["room_upvote_fee"],
    }
    if tt in fixed:
        # The photo price is only a candidate here; the caller checks it against the block height.
        photo_price = tt in ("space_like", "space_comment") and amt_u == cr_units(cr_social_fee(tt, ex.get("post_id")))
        if amt_u != cr_units(fixed[tt]) and not photo_price:
            return False
        if receiver and norm_rec != CR_TREASURY:
            return False
    if tt == "space_post" or tt in CR_PHOTO_TYPES:
        return (fee_u + t_cut) <= amt_u
    if tt in ("space_like", "space_comment", "room_upvote"):
        return a_cut <= (amt_u - fee_u) and (fee_u + a_cut + t_cut) <= amt_u
    if tt == "space_follow":
        return c_cut <= (amt_u - fee_u) and (fee_u + c_cut + t_cut) <= amt_u
    if tt == "room_topic":
        return (fee_u + rc_cut + t_cut) <= amt_u
    if tt == "room_reply":
        return (fee_u + ta_cut + rc_cut + t_cut) <= amt_u
    if tt in ("space_royalty_transfer", "space_royalty_transfer_all", "room_create", "room_set_avatar",
              "room_transfer", "bns_register", "bns_transfer", "avatar_mint", "avatar_equip"):
        return (fee_u + t_cut) <= amt_u
    return True


# Fee split from SOCIAL_SPLIT_HEIGHT: (block reward pool %, treasury %, royalty owner %).
CR_SPLIT_V2 = {
    "space_post": (50, 50, 0),
    "space_photo": (50, 50, 0),
    "photo_penalty": (50, 50, 0),
    "photo_report": (50, 50, 0),
    "space_like": (20, 0, 80),
    "space_comment": (20, 0, 80),
}


def cr_split_v2_units(tx_type, amount):
    """Exact (pool fee, treasury cut, royalty cut) in atomic units, or None for types without a v2 split."""
    pct = CR_SPLIT_V2.get(str(tx_type or ""))
    if pct is None:
        return None
    amt_u = cr_units(amount)
    pool_u = (amt_u * pct[0]) // 100
    royalty_u = (amt_u * pct[2]) // 100
    return pool_u, amt_u - pool_u - royalty_u, royalty_u


def cr_validate_split_v2(tx_type, amount, fee, extra=None) -> bool:
    """From SOCIAL_SPLIT_HEIGHT the price, the fee and every cut must equal the protocol rules exactly."""
    if str(tx_type or "") not in CR_SPLIT_V2:
        return True
    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False
    ex = extra if isinstance(extra, dict) else {}
    if tx_type in ("space_like", "space_comment") and cr_units(amt_f) != cr_units(cr_social_fee(tx_type, ex.get("post_id"))):
        return False
    pool_u, treasury_u, royalty_u = cr_split_v2_units(tx_type, amt_f)
    expected = {
        "treasury_cut": treasury_u, "author_cut": royalty_u,
        "creator_cut": 0, "room_creator_cut": 0, "topic_author_cut": 0,
    }
    for key, want_u in expected.items():
        val = 0.0 if ex.get(key) is None else cr_parse_amount(ex.get(key))
        if val is None or cr_units(val) != want_u:
            return False
    return cr_units(fee_f) == pool_u


def cr_v4_reward_units(pool_u, split_fee_u, proposer_pct, validator_pct):
    """
    (block producer, validators, observers) shares of a V4 block's reward pool.
    `split_fee_u` is the part of the pool paid by CR_SPLIT_V2 actions. It is shared 40/40/20, so a post pays
    50% treasury, 40% node runners (20% producer, 20% validators) and 10% observers of the whole fee.
    The rest of the pool keeps the V4 percentages. Shares nobody earned stay in the treasury.
    """
    base_u = pool_u - split_fee_u
    return (
        (base_u * proposer_pct) // 100 + (split_fee_u * 40) // 100,
        (base_u * validator_pct) // 100 + (split_fee_u * validator_pct) // 100,
        (base_u * 10) // 100 + (split_fee_u * 20) // 100,
    )


def cr_royalty_target_ok(paid_to, owner, owner_burned, partial) -> bool:
    """From SOCIAL_SPLIT_HEIGHT royalties go to the on-chain owner; to the treasury only if that wallet is closed."""
    paid = cr_norm(paid_to or "")
    if owner is None:
        return bool(partial)
    if owner_burned:
        return paid == CR_TREASURY
    return paid == owner or bool(partial and paid == CR_TREASURY)


def cr_verify_payload_binding(tx_type, sender, receiver, amount, fee, signed_pl, extra=None, network_name=None) -> bool:
    """
    Binds a user transaction's ECDSA-signed payload to every value- or state-moving field of the
    transaction: tx_type (domain prefix), signer, receiver, exact atomic amount, protocol fee,
    network id, and the extra_data fields that the ledger / BNS / room / social state machines
    execute (names, offer ids, recipients, prices, content, variants). Any field that is executed
    but not committed to by the signature MUST be validated against chain state by the caller.
    """
    spl = str(signed_pl or "").strip()
    if not spl:
        return False
    spl_up = spl.upper()
    spl_low = spl.lower()
    tt = str(tx_type or "").strip()
    if tt != tt.lower() or not tt:
        return False
    ex = extra if isinstance(extra, dict) else {}
    P = CR_PARAMS
    net = str(network_name if network_name is not None else P["network_name"]).strip().lower() or "mainnet"

    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False

    if tt == "transfer":
        if any(spl_up.startswith(p) for pfx in CR_USER_TX_PREFIXES.values() for p in pfx):
            return False
    else:
        allowed = CR_USER_TX_PREFIXES.get(tt)
        if not allowed or not any(spl_up.startswith(p) for p in allowed):
            return False

    norm_snd = cr_norm(sender)
    norm_rec = cr_norm(receiver)
    if not cr_validate_social_cuts(tt, amt_f, fee_f, ex, norm_rec):
        return False

    if tt == "validator_unstake":
        expected_signer = norm_rec
    elif tt == "bns_expire_offer":
        expected_signer = cr_norm(ex.get("actor", ""))
    else:
        expected_signer = norm_snd
    if not expected_signer or expected_signer.lower() not in spl_low:
        return False

    tx_amt_u = cr_units(amt_f)
    tx_fee_u = cr_units(fee_f)
    parts = spl.split(":")

    # ---------------- Native transfers ----------------
    if tt == "transfer":
        if tx_amt_u <= 0 or not norm_rec or norm_rec == norm_snd or norm_rec.lower() not in spl_low:
            return False
        # Every native transfer is created with fee_mode="sender_pays" (fee added on top of amount);
        # requiring it prevents a block producer from silently shifting the fee onto the receiver.
        fee_mode = ex.get("fee_mode")
        if fee_mode != "sender_pays":
            return False
        expected_fee_u = 0 if norm_rec == CR_BRIDGE_VAULT else cr_units(
            max(P["min_transfer_fee"], round(amt_f * P["fee_percent"], 8))
        )
        if tx_fee_u != expected_fee_u:
            return False
        evm_x = ex.get("evm_address")
        if evm_x is not None and evm_x != "":
            if norm_rec != CR_BRIDGE_VAULT or not cr_field_bound(spl_low, str(evm_x).strip().lower()):
                return False
        parsed_amt_u = None
        if spl.startswith("{") and spl.endswith("}"):
            try:
                jobj = _cr_json.loads(spl)
            except Exception:
                return False
            if not isinstance(jobj, dict) or "amount" not in jobj:
                return False
            j_amt = cr_parse_amount(jobj.get("amount"))
            if j_amt is None:
                return False
            parsed_amt_u = cr_units(j_amt)
            if cr_norm(jobj.get("sender", "")) != norm_snd or cr_norm(jobj.get("receiver", "")) != norm_rec:
                return False
            if "fee_mode" in jobj and jobj.get("fee_mode") != "sender_pays":
                return False
            if "fee" in jobj:
                j_fee = cr_parse_amount(jobj.get("fee"))
                if j_fee is None or cr_units(j_fee) != tx_fee_u:
                    return False
            for nk in ("network", "chain", "network_name"):
                if nk in jobj and str(jobj.get(nk) or "").strip().lower() != net:
                    return False
        elif len(parts) >= 5 and parts[0].upper() == "TX":
            if parts[1].strip().lower() != net:
                return False
            if cr_norm(parts[2]) != norm_snd or cr_norm(parts[3]) != norm_rec:
                return False
            parsed_amt_u = cr_num_units(parts[4])
        elif len(parts) >= 4 and parts[0].upper() == "TRANSFER":
            if cr_norm(parts[1]) != norm_snd or cr_norm(parts[2]) != norm_rec:
                return False
            parsed_amt_u = cr_num_units(parts[3])
        elif len(parts) >= 3 and cr_is_user_addr(parts[0]) and cr_norm(parts[1]) == norm_rec:
            if cr_norm(parts[0]) != norm_snd:
                return False
            parsed_amt_u = cr_num_units(parts[2])
        else:
            snd_rec = (norm_snd + norm_rec).lower()
            if snd_rec and spl_low.startswith(snd_rec):
                rest = spl[len(snd_rec):].split(":", 1)[0].strip()
                parsed_amt_u = cr_num_units(rest)
        if parsed_amt_u is None or parsed_amt_u != tx_amt_u:
            return False
        return True

    # ---------------- Non-transfer user actions ----------------
    if tx_fee_u > tx_amt_u:
        return False
    if tt in CR_TREASURY_RECEIVER_TYPES and norm_rec != CR_TREASURY:
        return False

    if tt in CR_PHOTO_TYPES:
        return _cr_photo_binding_ok(tt, norm_snd, tx_amt_u, spl, ex, net)

    def _tok(i):
        return parts[i].strip() if len(parts) > i else ""

    def _amt_tok(i):
        return cr_num_units(_tok(i))

    def _addr_or_handle_matches(tok, resolved_addr) -> bool:
        # A raw BCT address token must equal the executed address exactly. A handle token
        # (e.g. "@bob.bct") is resolved against chain state by the stateful validator.
        if cr_is_user_addr(tok):
            return cr_norm(tok) == cr_norm(resolved_addr)
        return bool(tok) and cr_is_user_addr(resolved_addr)

    def _name_bound(idx) -> bool:
        nm = ex.get("name")
        return bool(nm) and cr_bns_key(_tok(idx)) == cr_bns_key(nm)

    if tt == "space_post":
        if cr_norm(_tok(1)) != norm_snd:
            return False
        content = ex.get("content")
        if content is None or not cr_field_bound(spl, content):
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
    elif tt == "space_like":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        if ex.get("liker") and cr_norm(ex.get("liker")) != norm_snd:
            return False
    elif tt == "space_comment":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        content = ex.get("content")
        if content is None or not cr_field_bound(spl, content):
            return False
        if ex.get("commenter") and cr_norm(ex.get("commenter")) != norm_snd:
            return False
    elif tt == "space_follow":
        target_addr = cr_norm(ex.get("target", ""))
        if not (cr_is_user_addr(target_addr) or target_addr == CR_TREASURY):
            return False
        if cr_norm(_tok(1)) != norm_snd or cr_norm(_tok(2)) != target_addr:
            return False
        royalty_rec = cr_norm(ex.get("royalty_recipient") or target_addr)
        if royalty_rec not in (target_addr, CR_TREASURY):
            return False
    elif tt == "space_royalty_transfer":
        if tx_amt_u != cr_units(P["post_royalty_transfer_fee"]):
            return False
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        if cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "space_royalty_transfer_all":
        if tx_amt_u != cr_units(P["post_royalty_bulk_fee"]):
            return False
        if cr_norm(_tok(1)) != norm_snd or cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(2), ex.get("to_address", "")):
            return False
    elif tt == "room_create":
        valid_totals = {cr_units(v) for v in P["room_create_fees"]} | {
            cr_units(float(v) + P["room_avatar_seal_fee"]) for v in P["room_create_fees"]
        }
        if tx_amt_u not in valid_totals or cr_norm(_tok(1)) != norm_snd:
            return False
        if ex.get("creator") and cr_norm(ex.get("creator")) != norm_snd:
            return False
    elif tt == "room_set_avatar":
        if tx_amt_u != cr_units(P["room_avatar_seal_fee"]) or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if not ex.get("avatar_variant_id") or not cr_field_bound(spl, ex.get("avatar_variant_id")):
            return False
    elif tt == "room_transfer":
        if tx_amt_u != cr_units(P["room_transfer_fee"]) or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "room_topic":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
        for fk in ("title", "content"):
            fv = ex.get(fk)
            if fv not in (None, "") and not cr_field_bound(spl, fv):
                return False
    elif tt == "room_reply":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("topic_id") or _tok(2) != str(ex.get("topic_id")).strip():
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
        fv = ex.get("content")
        if fv not in (None, "") and not cr_field_bound(spl, fv):
            return False
    elif tt == "room_upvote":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("topic_id") or _tok(2) != str(ex.get("topic_id")).strip():
            return False
        if ex.get("voter") and cr_norm(ex.get("voter")) != norm_snd:
            return False
    elif tt == "room_verify":
        if tx_amt_u != 0 or tx_fee_u != 0:
            return False
    elif tt == "bns_register":
        if tx_amt_u not in {cr_units(v) for v in P["bns_fees"]} or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
        if len(parts) >= 4 and _amt_tok(3) is not None and _amt_tok(3) != tx_amt_u:
            return False
    elif tt == "bns_transfer":
        if tx_amt_u != cr_units(P["bns_transfer_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "bns_set_price":
        if tx_amt_u != cr_units(P["bns_set_price_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
        price_u = cr_parse_amount(ex.get("price"))
        if price_u is None or _amt_tok(3) is None or _amt_tok(3) != cr_units(price_u):
            return False
    elif tt == "bns_set_primary":
        if tx_amt_u != cr_units(P["bns_set_primary_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
    elif tt == "bns_cancel_offer":
        if tx_amt_u != cr_units(P["bns_cancel_offer_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
        if cr_norm(ex.get("actor") or norm_snd) != norm_snd:
            return False
    elif tt == "bns_buy":
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd or cr_norm(_tok(3)) != norm_rec:
            return False
        if _amt_tok(4) is None or _amt_tok(4) != tx_amt_u or tx_amt_u <= 0:
            return False
        if cr_norm(ex.get("seller") or norm_rec) != norm_rec or cr_norm(ex.get("buyer") or norm_snd) != norm_snd:
            return False
        if ex.get("price") is not None:
            pr = cr_parse_amount(ex.get("price"))
            if pr is None or cr_units(pr) != tx_amt_u:
                return False
        exp_fee = min(tx_amt_u, cr_units(max(0.001, round(amt_f * P["fee_percent"], 8))))
        if tx_fee_u != exp_fee:
            return False
    elif tt == "bns_offer":
        if ex.get("escrowed"):
            if norm_rec != CR_ESCROW_VAULT:
                return False
            of = cr_parse_amount(ex.get("offer_fee", P["bns_offer_fee"]))
            if of is None or cr_units(of) != cr_units(P["bns_offer_fee"]):
                return False
        elif norm_rec not in (CR_ESCROW_VAULT, CR_TREASURY):
            return False
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd:
            return False
        if _amt_tok(3) is None or _amt_tok(3) != tx_amt_u or tx_amt_u < cr_units(0.1):
            return False
        if cr_norm(ex.get("bidder") or norm_snd) != norm_snd:
            return False
        if ex.get("amount") is not None:
            oa = cr_parse_amount(ex.get("amount"))
            if oa is None or cr_units(oa) != tx_amt_u:
                return False
    elif tt == "bns_accept_offer":
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd or tx_amt_u <= 0:
            return False
        if not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
        if cr_norm(ex.get("seller") or norm_snd) != norm_snd or cr_norm(ex.get("bidder") or norm_rec) != norm_rec:
            return False
        if len(parts) >= 6:
            if cr_norm(_tok(4)) != norm_rec or _amt_tok(5) is None or _amt_tok(5) != tx_amt_u:
                return False
        if ex.get("amount") is not None:
            aa = cr_parse_amount(ex.get("amount"))
            if aa is None or cr_units(aa) != tx_amt_u:
                return False
        exp_fee = min(tx_amt_u, cr_units(max(0.001, round(amt_f * P["fee_percent"], 8))))
        if tx_fee_u != exp_fee:
            return False
    elif tt == "bns_expire_offer":
        if norm_snd != CR_ESCROW_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if not _name_bound(1) or cr_norm(_tok(2)) != expected_signer:
            return False
        if not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
    elif tt == "avatar_mint":
        if tx_amt_u <= 0 or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("variant_id") or _tok(2) != str(ex.get("variant_id")).strip():
            return False
        if ex.get("price") is not None:
            mp = cr_parse_amount(ex.get("price"))
            if mp is None or cr_units(mp) != tx_amt_u:
                return False
    elif tt == "avatar_equip":
        if tx_amt_u not in {cr_units(P["avatar_equip_fee"]), cr_units(P["avatar_swap_fee"])}:
            return False
        if cr_norm(_tok(1)) != norm_snd:
            return False
        vid = ex.get("variant_id")
        if vid not in (None, "") and _tok(2) != str(vid).strip():
            return False
    elif tt == "validator_stake":
        if norm_rec != CR_STAKE_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if cr_norm(_tok(1)) != norm_snd or _amt_tok(2) is None or _amt_tok(2) != tx_amt_u:
            return False
    elif tt == "validator_unstake":
        if norm_snd != CR_STAKE_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if cr_norm(_tok(1)) != norm_rec or _amt_tok(2) is None or _amt_tok(2) != tx_amt_u:
            return False
    elif tt == "wallet_burn":
        if tx_fee_u != 0 or cr_norm(_tok(1)) != norm_snd:
            return False
    else:
        return False
    return True
# <<< LOCKTRACE-SHARED-CONSENSUS-RULES END <<<

CR_PARAMS["network_name"] = os.environ.get("BCT_NETWORK", "mainnet").strip().lower() or "mainnet"


def _photo_content_type(data) -> str:
    """Content type of a photo from its first bytes, or '' if it is not a supported photo."""
    head = (data or b"")[:12]
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:] == b"WEBP":
        return "image/webp"
    return "image/avif" if head[4:8] == b"ftyp" else ""


def _is_safe_api_proxy_path(path: str) -> bool:
    """Only plain, already-normalized /api/v1/... paths may be relayed upstream (no traversal or encoding tricks)."""
    if not isinstance(path, str) or not path.startswith("/api/v1/") or len(path) > 256:
        return False
    if "%" in path or "\\" in path or "//" in path:
        return False
    if any(seg in (".", "..") for seg in path.split("/")):
        return False
    return re.fullmatch(r"/api/v1/[A-Za-z0-9._~:@!$&'()*+,;=/-]+", path) is not None


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# =====================================================================
# 1. ZERO-DEPENDENCY PURE-PYTHON SECP256k1 ECDSA & MERKLE PRIMITIVES
# =====================================================================
class PureSecp256k1:
    """Pure-Python deterministic SECP256k1 key derivation, ECDSA-SHA256 signing & verification."""

    P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
    N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
    GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8

    @classmethod
    def is_on_curve(cls, pt) -> bool:
        if pt is None:
            return False
        x, y = pt
        if not (0 < x < cls.P and 0 < y < cls.P):
            return False
        return (y * y) % cls.P == (x * x * x + 7) % cls.P

    @classmethod
    def point_add(cls, p1, p2):
        if p1 is None:
            return p2
        if p2 is None:
            return p1
        x1, y1 = p1
        x2, y2 = p2
        if x1 == x2 and y1 != y2:
            return None
        if x1 == x2:
            lam = (3 * x1 * x1 * pow(2 * y1, -1, cls.P)) % cls.P
        else:
            lam = ((y2 - y1) * pow((x2 - x1) % cls.P, -1, cls.P)) % cls.P
        x3 = (lam * lam - x1 - x2) % cls.P
        y3 = (lam * (x1 - x3) - y1) % cls.P
        return (x3, y3)

    @classmethod
    def point_mul(cls, k: int, pt=None):
        if pt is None:
            pt = (cls.GX, cls.GY)
        result = None
        addend = pt
        scalar = k % cls.N
        while scalar > 0:
            if scalar & 1:
                result = cls.point_add(result, addend)
            addend = cls.point_add(addend, addend)
            scalar >>= 1
        return result

    @classmethod
    def _normalize_pubkey_hex(cls, pub_hex: str) -> str:
        clean = (pub_hex or "").strip()
        if clean.lower().startswith("0x"):
            clean = clean[2:]
        if len(clean) == 130 and clean.startswith("04"):
            clean = clean[2:]
        elif len(clean) == 66 and clean[:2] in ("02", "03"):
            x = int(clean[2:], 16)
            if x >= cls.P:
                return ""
            rhs = (pow(x, 3, cls.P) + 7) % cls.P
            y = pow(rhs, (cls.P + 1) // 4, cls.P)
            if (y * y) % cls.P != rhs:
                return ""
            want_odd = clean[:2] == "03"
            if (y & 1) != (1 if want_odd else 0):
                y = cls.P - y
            clean = f"{x:064x}{y:064x}"
        return clean if len(clean) == 128 else ""

    @classmethod
    def public_key_to_address(cls, pub_hex: str) -> str:
        try:
            clean = cls._normalize_pubkey_hex(pub_hex)
            if len(clean) != 128:
                return ""
            px = int(clean[:64], 16)
            py = int(clean[64:], 16)
            if not cls.is_on_curve((px, py)):
                return ""
            pub_bytes = bytes.fromhex(clean)
            first_hash = hashlib.sha256(pub_bytes).hexdigest()
            second_hash = hashlib.sha256(first_hash.encode("utf-8")).hexdigest()
            return f"BCT{second_hash[:40]}"
        except Exception:
            return ""

    @classmethod
    def generate_keypair(cls, private_key_hex: str = "") -> dict:
        if private_key_hex:
            d = int(private_key_hex.strip(), 16)
            if d <= 0 or d >= cls.N:
                raise ValueError("Private key out of SECP256k1 bounds (must satisfy 1 <= d < N)")
        else:
            d = secrets.randbelow(cls.N - 1) + 1
        priv_hex = f"{d:064x}"
        px, py = cls.point_mul(d)
        pub_hex = f"{px:064x}{py:064x}"
        address = cls.public_key_to_address(pub_hex)
        return {
            "address": address,
            "public_key": pub_hex,
            "private_key": priv_hex,
        }

    @classmethod
    def sign_sha256(cls, private_key_hex: str, message: str) -> str:
        """RFC 6979 Section 3.2 (HMAC-SHA256) deterministic SECP256k1 ECDSA signing with canonical Low-S."""
        clean_priv = private_key_hex.strip()
        d = int(clean_priv, 16)
        if d <= 0 or d >= cls.N:
            raise ValueError("Private key out of SECP256k1 bounds")
        msg_bytes = message.encode("utf-8")
        h1 = hashlib.sha256(msg_bytes).digest()
        z = int.from_bytes(h1, "big")
        # RFC 6979 int2octets(x) and bits2octets(h1) for 256-bit SECP256k1
        x_octets = d.to_bytes(32, "big")
        h1_octets = (z % cls.N).to_bytes(32, "big")

        v = b"\x01" * 32
        k_key = b"\x00" * 32
        k_key = hmac.new(k_key, v + b"\x00" + x_octets + h1_octets, hashlib.sha256).digest()
        v = hmac.new(k_key, v, hashlib.sha256).digest()
        k_key = hmac.new(k_key, v + b"\x01" + x_octets + h1_octets, hashlib.sha256).digest()
        v = hmac.new(k_key, v, hashlib.sha256).digest()

        for _ in range(64):
            v = hmac.new(k_key, v, hashlib.sha256).digest()
            k = int.from_bytes(v, "big")
            if 1 <= k < cls.N:
                pt = cls.point_mul(k)
                if pt is not None:
                    r = pt[0] % cls.N
                    if r != 0:
                        s = (pow(k, -1, cls.N) * (z + r * d)) % cls.N
                        if s != 0:
                            if s > cls.N // 2:
                                s = cls.N - s
                            return f"{r:064x}{s:064x}"
            k_key = hmac.new(k_key, v + b"\x00", hashlib.sha256).digest()
            v = hmac.new(k_key, v, hashlib.sha256).digest()
        raise RuntimeError("Failed to generate RFC 6979 deterministic ECDSA signature")

    @classmethod
    def verify_sha256(cls, pub_hex: str, message: str, sig_hex: str) -> bool:
        try:
            clean_pub = cls._normalize_pubkey_hex(pub_hex)
            clean_sig = (sig_hex or "").strip()
            if clean_sig.lower().startswith("0x"):
                clean_sig = clean_sig[2:]
            if len(clean_pub) != 128 or len(clean_sig) != 128:
                return False

            px = int(clean_pub[:64], 16)
            py = int(clean_pub[64:], 16)
            if not cls.is_on_curve((px, py)):
                return False

            r = int(clean_sig[:64], 16)
            s = int(clean_sig[64:], 16)
            if not (1 <= r < cls.N and 1 <= s <= cls.N // 2):
                return False

            z = int.from_bytes(hashlib.sha256(message.encode("utf-8")).digest(), "big") % cls.N
            w = pow(s, -1, cls.N)
            u1 = (z * w) % cls.N
            u2 = (r * w) % cls.N
            pt = cls.point_add(cls.point_mul(u1), cls.point_mul(u2, (px, py)))
            if pt is None:
                return False
            return (pt[0] % cls.N) == r
        except Exception:
            return False


def compute_merkle_root(tx_hashes: list) -> str:
    """Canonical binary SHA-256 Merkle root verification for archival peer nodes."""
    if not tx_hashes:
        return "0" * 64
    clean_hashes = [str(h).strip().lower() for h in tx_hashes]
    if any(len(h) != 64 or not all(c in "0123456789abcdef" for c in h) for h in clean_hashes):
        raise ValueError("Invalid transaction hash format in Merkle tree")
    if len(clean_hashes) != len(set(clean_hashes)):
        raise ValueError("CVE-2012-2459: Duplicate transaction hashes in block")
    level = clean_hashes
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}{level[i + 1]}".encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]


def compute_merkle_proof_steps(tx_hashes: list, target_hash: str):
    target = (target_hash or "").strip().lower()
    clean_hashes = [str(h).strip().lower() for h in tx_hashes]
    if len(target) != 64 or not all(c in "0123456789abcdef" for c in target):
        return None
    if any(len(h) != 64 or not all(c in "0123456789abcdef" for c in h) for h in clean_hashes):
        return None
    if len(clean_hashes) != len(set(clean_hashes)):
        return None
    if target not in clean_hashes:
        return None
    idx = clean_hashes.index(target)
    level = clean_hashes
    proof = []
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        is_right = (idx % 2 == 1)
        sib_idx = idx - 1 if is_right else idx + 1
        proof.append({
            "position": "left" if is_right else "right",
            "hash": level[sib_idx],
        })
        next_level = []
        for i in range(0, len(level), 2):
            combined = f"{level[i]}{level[i + 1]}".encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
        idx //= 2
    return proof


def calculate_tx_hash_dict(tx: dict, include_signature: bool = False) -> str:
    d = {
        "sender": tx["sender"],
        "receiver": tx["receiver"],
        "amount": float(tx["amount"]),
        "fee": float(tx.get("fee", 0.0)),
        "timestamp": tx["timestamp"],
        "tx_type": tx.get("tx_type", "transfer"),
    }
    if include_signature:
        d["signature"] = str(tx.get("signature", ""))
    if tx.get("extra_data"):
        d["extra_data"] = tx["extra_data"]
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode("utf-8")).hexdigest()


def calculate_block_hash_dict(blk: dict) -> str:
    """Computes exact v1 or v2 block SHA-256 hash matching core/blockchain.py (supports both header-only v2 and legacy full-body v2)."""
    ver = int(blk.get("version", 1))
    stored_hash = str(blk.get("hash") or "").lower()
    if ver >= 2:
        header_payload = {
            "version": ver,
            "index": int(blk["index"]),
            "merkle_root": str(blk["merkle_root"]),
            "previous_hash": str(blk["previous_hash"]),
            "timestamp": blk["timestamp"],
            "miner": str(blk.get("miner") or ""),
            "nonce": int(blk["nonce"]),
        }
        h_header = hashlib.sha256(json.dumps(header_payload, sort_keys=True).encode("utf-8")).hexdigest()
        if not stored_hash or h_header == stored_hash or int(blk["index"]) > 884:
            return h_header
        payload = {
            "index": int(blk["index"]),
            "version": ver,
            "merkle_root": str(blk["merkle_root"]),
            "miner": str(blk.get("miner") or ""),
            "transactions": blk["transactions"],
            "previous_hash": str(blk["previous_hash"]),
            "timestamp": blk["timestamp"],
            "nonce": int(blk["nonce"]),
        }
    else:
        payload = {
            "index": int(blk["index"]),
            "transactions": blk["transactions"],
            "previous_hash": str(blk["previous_hash"]),
            "timestamp": blk["timestamp"],
            "nonce": int(blk["nonce"]),
        }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_signed_frontend_manifest(manifest: dict) -> tuple:
    """Verify ECDSA SECP256k1 signature of `integrity.json` against RELEASE_AUTHORITY_PUBKEY."""
    if not isinstance(manifest, dict):
        return False, "Invalid manifest structure"
    ver = str(manifest.get("version", "")).strip()
    idx_sha = str(manifest.get("index_html_sha256", "")).strip().lower()
    sw_sha = str(manifest.get("sw_js_sha256", "")).strip().lower()
    cid = str(manifest.get("ipfs_cid_v1", "")).strip()
    pub = str(manifest.get("authority_public_key", "")).strip().lower()
    sig = str(manifest.get("signature", "")).strip()

    if not ver or len(idx_sha) != 64 or not cid or not sig:
        return False, "Missing SHA-256 checksum or release signature"
    if pub != RELEASE_AUTHORITY_PUBKEY.lower():
        return False, "Release Authority public key mismatch"
    if PureSecp256k1.public_key_to_address(pub) != RELEASE_AUTHORITY_ADDRESS:
        return False, "Release Authority address verification failed"

    canonical = f"LOCKTRACE_FRONTEND_RELEASE:{ver}:{idx_sha}:{sw_sha}:{cid}"
    if not PureSecp256k1.verify_sha256(RELEASE_AUTHORITY_PUBKEY, canonical, sig):
        return False, "Invalid ECDSA release signature!"
    return True, "Verified"


# =====================================================================
# 2. DECENTRALIZED P2P NODE, POW MINER & VERIFIED WEB WALLET SERVER
# =====================================================================
class LockTraceNode:
    def __init__(
        self,
        name: str = "",
        seed_url: str = DEFAULT_SEED,
        location: str = "",
        role: str = "Community Validator Peer",
        wallet: str = "",
        private_key: str = "",
        port: int = 5050,
        host: str = "0.0.0.0",
        public_endpoint: str = "",
        data_dir: str = "",
        enable_web: bool = True,
        open_browser: bool = False,
        dev_mode: bool = False,
        miner_engine: str = "auto",
        sync_mode: str = "full",
    ):
        self.dev_mode = bool(dev_mode)
        self.miner_engine_type = str(miner_engine or "auto").lower()
        self.sync_mode = str(sync_mode or "full").lower()
        self.miner_engine = LockTraceMinerEngine(preferred_engine=self.miner_engine_type, device_id=0)
        self.miner_engine_info = self.miner_engine.get_engine_info()
        self.snapshot_height = 0
        self.snapshot_state_root = ""
        self.snapshot_balances: dict = {}
        self.snapshot_nonces: dict = {}
        self.home_dir = data_dir or os.path.join(os.path.expanduser("~"), ".locktrace")
        self.data_dir = os.path.join(self.home_dir, "node_data")
        os.makedirs(self.data_dir, exist_ok=True)

        self.name = name or f"Node-{socket.gethostname()[:14]}"
        self.seed_url = seed_url.rstrip("/")
        self.location = location or "Decentralized"
        self.role = role or "Community Validator Peer"
        self.is_observer_only = str(self.role or "").strip().lower() == "observer"
        self.host = host
        self.server_mode = str(host or "").strip() not in ("127.0.0.1", "localhost", "::1")
        self._persist_lock = threading.Lock()
        self.port = int(port)
        self.public_endpoint = public_endpoint.rstrip("/") if public_endpoint else ""
        self.enable_web = bool(enable_web)
        self.open_browser = bool(open_browser)
        self.lan_ip = _detect_lan_ip()

        self.chain_lock = threading.RLock()
        self.chain_by_index: dict = {}
        self.known_peers: dict = {}
        self.used_client_sigs: dict = {}
        self.local_mempool_by_short_id: dict = {}
        self.local_height = 0
        self.network_height = 0
        self.synced = False
        self.integrity_ok = True
        self.last_attested_index = -1
        self._attest_backoff_tip = -1
        self._attest_status_note = ""
        self._ledger_units: dict = {}
        self._ledger_nonces: dict = {}
        self._ledger_exists: set = set()
        self._ledger_sigs: set = set()
        self._ledger_cache_snap_h: int = -1
        self._ledger_cache_len: int = -1
        self._ledger_cache_max_idx: int = -1
        self._ledger_cache_tip_hash: str = ""
        self._last_persist_ts: float = 0.0
        self._persist_dirty: bool = False

        self.frontend_dir = self._resolve_frontend_dir()
        self.frontend_verified = False
        self.frontend_status_msg = "Checking..."
        self.frontend_manifest: dict = {}

        self.blocks_mined = 0
        self.blocks_attested = 0
        self.proposer_rewards = 0.0
        self.validator_rewards = 0.0
        self.wallet_balance = 0.0
        self.last_hashrate_hs = 0.0
        self._running = True
        self._p2p_server = None

        self.node_id = self._load_or_create_node_id()
        self.payout_address = _normalize_bct_address(wallet) if (wallet and _is_valid_bct_address(wallet)) else ""
        self.keys = self._init_miner_keys(private_key=private_key)
        self.wallet_address = self.payout_address or self.keys["address"]
        self._load_local_chain()

    def _resolve_frontend_dir(self) -> str:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.join(script_dir, "frontend"),
            os.path.join(os.getcwd(), "frontend"),
        ]
        for c in candidates:
            if os.path.isdir(c) and os.path.exists(os.path.join(c, "index.html")):
                return c
        cache_dir = os.path.join(self.home_dir, "frontend_cache")
        os.makedirs(cache_dir, exist_ok=True)
        return cache_dir

    def get_onchain_frontend_anchor(self) -> dict:
        """Scan verified archival chain from tip backwards for the latest sealed `frontend_release` tx."""
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys(), reverse=True):
                blk = self.chain_by_index[idx]
                for tx in reversed(blk.get("transactions", [])):
                    if tx.get("tx_type") == "frontend_release" and isinstance(tx.get("extra_data"), dict):
                        ed = tx["extra_data"]
                        ok, _ = verify_signed_frontend_manifest(ed)
                        if ok:
                            out = dict(ed)
                            out["block_index"] = blk.get("index")
                            out["block_hash"] = blk.get("hash")
                            out["tx_hash"] = tx.get("tx_hash", "")
                            return out
        return {}

    def _bootstrap_remote_frontend_if_missing(self) -> bool:
        """If standalone node_runner.py has no local frontend/, fetch & verify from seed/peers."""
        index_path = os.path.join(self.frontend_dir, "index.html")
        manifest_path = os.path.join(self.frontend_dir, "integrity.json")
        if os.path.exists(index_path) and os.path.exists(manifest_path):
            return True

        # Do NOT overwrite an existing local repo's frontend/ if only integrity.json was deleted (that is tampering!)
        if os.path.exists(index_path) and not os.path.exists(manifest_path):
            return False

        # SSRF Redirect Guard + bounded read for frontend bootstrap fetches
        class _BootstrapNoRedirect(urllib.request.HTTPRedirectHandler):
            def _block(self, req_obj, fp, code, msg, hdrs):
                raise urllib.error.HTTPError(req_obj.full_url, code, "Redirect blocked by SSRF defense", hdrs, fp)
            http_error_301 = _block
            http_error_302 = _block
            http_error_303 = _block
            http_error_307 = _block
            http_error_308 = _block

        _MAX_FRONTEND_BYTES = 4 * 1024 * 1024
        safe_opener = urllib.request.build_opener(_BootstrapNoRedirect())

        sources = [self.seed_url, FALLBACK_SEED] + [
            str(p.get("endpoint", "")).rstrip("/")
            for p in list(self.known_peers.values())[:5]
            if str(p.get("endpoint", "")).startswith("http")
        ]
        for base in sources:
            if not base or not self._is_safe_peer_endpoint(base):
                continue
            try:
                int_res = self.request("/api/v1/frontend/integrity", base_url=base, timeout=6.0)
                manifest = int_res.get("data") if int_res.get("success") else None
                if not manifest:
                    continue
                ok, _ = verify_signed_frontend_manifest(manifest)
                if not ok:
                    continue

                req = urllib.request.Request(f"{base}/index.html", headers={"User-Agent": f"LockTrace-Node/{VERSION}"})
                with safe_opener.open(req, timeout=8.0) as resp:
                    raw_html = resp.read(_MAX_FRONTEND_BYTES + 1)
                    if len(raw_html) > _MAX_FRONTEND_BYTES:
                        continue
                    raw_html = raw_html.replace(b"\r\n", b"\n")

                if hashlib.sha256(raw_html).hexdigest() != str(manifest["index_html_sha256"]).lower():
                    continue  # Remote node served tampered HTML! Reject immediately!

                # Save verified files into frontend_cache
                os.makedirs(self.frontend_dir, exist_ok=True)
                with open(index_path, "wb") as f:
                    f.write(raw_html)
                clean_manifest = {
                    "version": manifest["version"],
                    "released_at": manifest.get("released_at", ""),
                    "authority_address": RELEASE_AUTHORITY_ADDRESS,
                    "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
                    "index_html_sha256": str(manifest["index_html_sha256"]).lower(),
                    "sw_js_sha256": str(manifest.get("sw_js_sha256", "")).lower(),
                    "ipfs_cid_v1": manifest["ipfs_cid_v1"],
                    "canonical_payload": f"LOCKTRACE_FRONTEND_RELEASE:{manifest['version']}:{str(manifest['index_html_sha256']).lower()}:{str(manifest.get('sw_js_sha256', '')).lower()}:{manifest['ipfs_cid_v1']}",
                    "signature": manifest["signature"],
                }
                with open(manifest_path, "w", encoding="utf-8") as f:
                    json.dump(clean_manifest, f, indent=2)

                # Optionally fetch sw.js & manifest.json if valid (bounded + no-redirect)
                for extra_file in ("sw.js", "manifest.json"):
                    try:
                        r2 = urllib.request.Request(f"{base}/{extra_file}", headers={"User-Agent": f"LockTrace-Node/{VERSION}"})
                        with safe_opener.open(r2, timeout=5.0) as resp2:
                            b2 = resp2.read(512 * 1024 + 1)
                            if len(b2) > 512 * 1024:
                                continue
                            b2 = b2.replace(b"\r\n", b"\n")
                        if extra_file == "sw.js" and clean_manifest["sw_js_sha256"]:
                            if hashlib.sha256(b2).hexdigest() != clean_manifest["sw_js_sha256"]:
                                continue
                        if extra_file == "manifest.json":
                            # Validate JSON structure before writing untrusted manifest
                            m_parsed = json.loads(b2.decode("utf-8"))
                            if not isinstance(m_parsed, dict):
                                continue
                        with open(os.path.join(self.frontend_dir, extra_file), "wb") as ef:
                            ef.write(b2)
                    except Exception:
                        pass
                return True
            except Exception:
                continue
        return False

    def verify_frontend_integrity(self, allow_bootstrap: bool = False) -> dict:
        """
        Cryptographically verifies `frontend/index.html` and `sw.js` SHA-256 checksums + ECDSA Release Signature.
        Refuses execution if a single byte has been modified!
        """
        if allow_bootstrap:
            self._bootstrap_remote_frontend_if_missing()

        index_path = os.path.join(self.frontend_dir, "index.html")
        sw_path = os.path.join(self.frontend_dir, "sw.js")
        manifest_path = os.path.join(self.frontend_dir, "integrity.json")
        onchain = self.get_onchain_frontend_anchor()

        if not os.path.exists(index_path):
            self.frontend_verified = False
            self.frontend_status_msg = "Frontend file (index.html) not found."
            return {"verified": False, "reason": self.frontend_status_msg}

        try:
            with open(index_path, "rb") as f:
                index_bytes = f.read().replace(b"\r\n", b"\n")
            actual_index_sha = hashlib.sha256(index_bytes).hexdigest()

            actual_sw_sha = ""
            if os.path.exists(sw_path):
                with open(sw_path, "rb") as sf:
                    actual_sw_sha = hashlib.sha256(sf.read().replace(b"\r\n", b"\n")).hexdigest()

            if getattr(self, "dev_mode", False):
                self.frontend_verified = True
                self.frontend_status_msg = "Developer Mode Active - Signature check bypassed"
                return {
                    "verified": True,
                    "dev_mode": True,
                    "actual_index_sha256": actual_index_sha,
                    "index_bytes": index_bytes,
                    "manifest": {"version": "dev-mode", "index_html_sha256": actual_index_sha, "signature": "dev"}
                }

            manifest = None
            if os.path.exists(manifest_path):
                with open(manifest_path, "r", encoding="utf-8") as mf:
                    manifest = json.load(mf)
            elif onchain:
                manifest = onchain

            if not manifest:
                self.frontend_verified = False
                self.frontend_status_msg = TAMPER_WARNING_TEXT
                return {
                    "verified": False,
                    "reason": f"{TAMPER_WARNING_TEXT} (integrity.json missing or removed)",
                    "actual_index_sha256": actual_index_sha,
                }

            sig_ok, sig_err = verify_signed_frontend_manifest(manifest)
            if not sig_ok:
                self.frontend_verified = False
                self.frontend_status_msg = TAMPER_WARNING_TEXT
                return {
                    "verified": False,
                    "reason": f"{TAMPER_WARNING_TEXT} ({sig_err})",
                    "actual_index_sha256": actual_index_sha,
                }

            expected_index_sha = str(manifest.get("index_html_sha256", "")).lower()
            expected_sw_sha = str(manifest.get("sw_js_sha256", "")).lower()

            if actual_index_sha != expected_index_sha:
                if self.dev_mode:
                    self.frontend_verified = True
                    self.frontend_status_msg = "Development mode: Frontend served locally."
                    return {
                        "verified": True,
                        "dev_mode": True,
                        "manifest": manifest,
                        "actual_index_sha256": actual_index_sha,
                    }
                self.frontend_verified = False
                self.frontend_status_msg = TAMPER_WARNING_TEXT
                return {
                    "verified": False,
                    "reason": TAMPER_WARNING_TEXT,
                    "expected_index_sha256": expected_index_sha,
                    "actual_index_sha256": actual_index_sha,
                }

            if expected_sw_sha and actual_sw_sha and actual_sw_sha != expected_sw_sha:
                self.frontend_verified = False
                self.frontend_status_msg = TAMPER_WARNING_TEXT
                return {
                    "verified": False,
                    "reason": f"{TAMPER_WARNING_TEXT} (sw.js checksum mismatch)",
                    "expected_sw_sha256": expected_sw_sha,
                    "actual_sw_sha256": actual_sw_sha,
                }

            self.frontend_verified = True
            self.frontend_manifest = manifest
            self.frontend_status_msg = f"VERIFIED v{manifest.get('version')} (SHA256: {actual_index_sha[:16]}...)"
            return {
                "verified": True,
                "manifest": manifest,
                "onchain_anchor": onchain or None,
                "index_bytes": index_bytes,
                "actual_index_sha256": actual_index_sha,
                "actual_sw_sha256": actual_sw_sha,
            }
        except Exception as exc:
            self.frontend_verified = False
            self.frontend_status_msg = TAMPER_WARNING_TEXT
            logger.warning(f"Frontend integrity check failed: {exc}")
            return {"verified": False, "reason": TAMPER_WARNING_TEXT}

    def _load_or_create_node_id(self) -> str:
        id_file = os.path.join(self.home_dir, "node_identity.json")
        if os.path.exists(id_file):
            try:
                with open(id_file, "r", encoding="utf-8") as f:
                    nid = json.load(f).get("node_id", "")
                    if nid:
                        return nid
            except Exception:
                pass
        nid = f"node-{socket.gethostname().lower()[:10]}-{secrets.token_hex(3)}"
        nid = "".join(c for c in nid if c.isalnum() or c in "._-")[:48]
        with open(id_file, "w", encoding="utf-8") as f:
            json.dump({"node_id": nid, "created_at": time.time()}, f, indent=2)
        return nid

    def _init_miner_keys(self, private_key: str = "") -> dict:
        wallet_file = os.path.join(self.home_dir, "miner_wallet.json")
        def _lock_wallet_perms(path: str):
            try:
                os.chmod(path, 0o600)
            except Exception:
                pass
        def _write_wallet_secure(path: str, payload: dict):
            raw = json.dumps(payload, indent=2).encode("utf-8")
            if os.name != "nt":
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(raw)
            else:
                with open(path, "wb") as f:
                    f.write(raw)
            _lock_wallet_perms(path)

        env_key = os.environ.get("LOCKTRACE_NODE_PRIVATE_KEY", "").strip()
        effective_key = (private_key or env_key).strip()
        if effective_key:
            kp = PureSecp256k1.generate_keypair(private_key_hex=effective_key)
            _write_wallet_secure(wallet_file, kp)
            return kp

        if os.path.exists(wallet_file):
            try:
                _lock_wallet_perms(wallet_file)
                with open(wallet_file, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if saved.get("private_key"):
                    kp = PureSecp256k1.generate_keypair(private_key_hex=saved["private_key"])
                    kp["mnemonic"] = saved.get("mnemonic", "")
                    return kp
            except Exception:
                pass

        kp = PureSecp256k1.generate_keypair()
        _write_wallet_secure(wallet_file, kp)
        print("\n" + "=" * 72)
        print(" [NON-CUSTODIAL KEYGEN] Local SECP256k1 Validator Keypair Created!")
        print(f" Validator Node Key: {kp['address']}")
        print(f" Key Vault Path    : {wallet_file}")
        print("=" * 72 + "\n")
        return kp

    def _sign_auth(self, message: str) -> str:
        priv = self.keys.get("private_key", "")
        if not priv:
            return ""
        return PureSecp256k1.sign_sha256(priv, message)

    def _endpoint_url(self) -> str:
        if self.public_endpoint:
            return self.public_endpoint
        bind_ip = "127.0.0.1" if self.host == "127.0.0.1" else self.lan_ip
        return f"http://{bind_ip}:{self.port}"

    @staticmethod
    def _is_safe_ip_obj(ip_obj, allow_local: bool) -> bool:
        """
        Validates an ipaddress IPv4/IPv6 object against SSRF bypass ranges,
        including deprecated IPv4-compatible IPv6 (::127.0.0.1), 6to4, Teredo,
        NAT64, link-local, private, multicast, and non-global addresses.
        """
        if isinstance(ip_obj, ipaddress.IPv6Address):
            if ip_obj.ipv4_mapped is not None:
                ip_obj = ip_obj.ipv4_mapped
            elif int(ip_obj) < (1 << 32):
                # :: (0) is unspecified; ::1 (1) is loopback; 1 < int < 2^32 are IPv4-compatible IPv6 (e.g. ::127.0.0.1)
                return allow_local and int(ip_obj) == 1
            elif ip_obj.sixtofour is not None or ip_obj.teredo is not None:
                return False
            elif (
                ip_obj in ipaddress.IPv6Network("64:ff9b::/96")
                or ip_obj in ipaddress.IPv6Network("64:ff9b:1::/48")
            ):
                return False
        if ip_obj.is_loopback:
            return allow_local and not (ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_unspecified)
        if (
            ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
            or ip_obj.is_reserved
            or ip_obj.is_private
            or not ip_obj.is_global
        ):
            return False
        return True

    @staticmethod
    def _resolve_safe_peer_endpoint_candidates(url: str):
        """
        Validates a peer endpoint URL and resolves DNS ONCE, returning
        (scheme, host, port, validated_ips) with any path/query/fragment stripped.
        Prevents DNS-rebinding TOCTOU SSRF and path-injection attacks.
        """
        if not url or not isinstance(url, str):
            return None
        raw = url.strip()
        if "\\" in raw or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in raw):
            return None
        try:
            parsed = urllib.parse.urlparse(raw)
            scheme = parsed.scheme.lower()
            if scheme not in ("http", "https") or not parsed.hostname:
                return None
            if parsed.username or parsed.password or "@" in (parsed.netloc or ""):
                return None
            allow_local = os.environ.get("ALLOW_LOCAL_PEERS", "0") == "1"
            host = parsed.hostname.lower().rstrip(".")
            if "%" in host:
                return None
            port = parsed.port or (443 if scheme == "https" else 80)
            if port < 1 or port > 65535:
                return None
            if host in ("localhost", "127.0.0.1", "::1"):
                if not allow_local:
                    return None
                fallback_ip = "::1" if host == "::1" else "127.0.0.1"
                loopback_ips = []
                try:
                    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
                    for info in infos:
                        ip_str = str(info[4][0])
                        if "%" in ip_str:
                            continue
                        ip_obj = ipaddress.ip_address(ip_str)
                        if LockTraceNode._is_safe_ip_obj(ip_obj, allow_local=True) and ip_obj.is_loopback:
                            if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
                                ip_obj = ip_obj.ipv4_mapped
                            norm_ip = str(ip_obj)
                            if norm_ip not in loopback_ips:
                                loopback_ips.append(norm_ip)
                except Exception:
                    pass
                if not loopback_ips:
                    loopback_ips = [fallback_ip]
                elif host == "localhost" and "127.0.0.1" in loopback_ips:
                    loopback_ips = ["127.0.0.1"] + [x for x in loopback_ips if x != "127.0.0.1"]
                return (scheme, host, port, loopback_ips)

            try:
                lit_obj = ipaddress.ip_address(host)
            except ValueError:
                lit_obj = None
            if lit_obj is not None:
                if not LockTraceNode._is_safe_ip_obj(lit_obj, allow_local=allow_local):
                    return None
                if isinstance(lit_obj, ipaddress.IPv6Address) and lit_obj.ipv4_mapped is not None:
                    lit_obj = lit_obj.ipv4_mapped
                return (scheme, host, port, [str(lit_obj)])

            infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
            if not infos:
                return None
            chosen_ip = None
            for info in infos:
                ip_str = str(info[4][0])
                if "%" in ip_str:
                    return None
                ip_obj = ipaddress.ip_address(ip_str)
                if not LockTraceNode._is_safe_ip_obj(ip_obj, allow_local=allow_local):
                    return None
                if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
                    ip_obj = ip_obj.ipv4_mapped
                if chosen_ip is None:
                    chosen_ip = str(ip_obj)
            return (scheme, host, port, [chosen_ip]) if chosen_ip else None
        except Exception:
            return None

    @staticmethod
    def _resolve_safe_peer_endpoint(url: str):
        """
        Validates a peer endpoint URL and resolves DNS ONCE, returning
        (scheme, host, port, pinned_ip) with any path/query/fragment stripped.
        Prevents DNS-rebinding TOCTOU SSRF and path-injection attacks.
        """
        res = LockTraceNode._resolve_safe_peer_endpoint_candidates(url)
        if not res:
            return None
        scheme, host, port, ips = res
        return (scheme, host, port, ips[0])

    @staticmethod
    def _is_safe_peer_endpoint(url: str) -> bool:
        return LockTraceNode._resolve_safe_peer_endpoint(url) is not None

    def request(self, endpoint: str, data: dict = None, method: str = "GET", base_url: str = "", timeout: float = 8.0,
                raw_body: bytes = None, content_type: str = "application/json", binary: bool = False):
        """JSON answer as a dict. With `binary`, the answer's bytes, or None on any error."""
        _MAX_P2P_RESP_BYTES = CR_PHOTO_MAX_BYTES if binary else 10 * 1024 * 1024
        body = raw_body if raw_body is not None else json.dumps(data).encode("utf-8") if data is not None else None

        def _answer(raw_bytes: bytes):
            return raw_bytes if binary else json.loads(raw_bytes.decode("utf-8"))

        result = self._send_request(endpoint, body, method, base_url, timeout, content_type, _MAX_P2P_RESP_BYTES, _answer)
        return result if not binary or isinstance(result, bytes) else None

    def _send_request(self, endpoint, body, method, base_url, timeout, content_type, _MAX_P2P_RESP_BYTES, _answer):
        req_path = endpoint if endpoint.startswith("/") else ("/" + endpoint)

        # SSRF Redirect Guard: Block 3xx redirects to prevent malicious peers from redirecting to internal IPs
        class _SafeNoRedirectHandler(urllib.request.HTTPRedirectHandler):
            def _block_redirect(self, req_obj, fp, code, msg, hdrs):
                raise urllib.error.HTTPError(req_obj.full_url, code, "Redirect blocked by SSRF defense", hdrs, fp)
            http_error_301 = _block_redirect
            http_error_302 = _block_redirect
            http_error_303 = _block_redirect
            http_error_307 = _block_redirect
            http_error_308 = _block_redirect

        if base_url:
            resolved = self._resolve_safe_peer_endpoint_candidates(base_url)
            if not resolved:
                return {"success": False, "message": "Peer endpoint blocked by SSRF defense", "_blocked": True}
            scheme, host, port, connect_ips = resolved
            default_port = 443 if scheme == "https" else 80
            host_bracketed = f"[{host}]" if ":" in host else host
            host_hdr = host_bracketed if port == default_port else f"{host_bracketed}:{port}"
            url = f"{scheme}://{host_hdr}{req_path}"
            headers = {
                "Host": host_hdr,
                "User-Agent": f"LockTrace-Node/{VERSION}",
                "Content-Type": content_type,
                "Connection": "close",
            }
            req = urllib.request.Request(url, data=body, headers=headers, method=method)

            class _PinnedHTTPConnection(http.client.HTTPConnection):
                def connect(self_conn):
                    last_err = None
                    for cand_ip in connect_ips:
                        try:
                            self_conn.sock = socket.create_connection(
                                (cand_ip, port), self_conn.timeout, self_conn.source_address
                            )
                            return
                        except OSError as exc:
                            last_err = exc
                    if last_err is not None:
                        raise last_err

            class _PinnedHTTPSConnection(http.client.HTTPSConnection):
                def connect(self_conn):
                    last_err = None
                    for cand_ip in connect_ips:
                        try:
                            raw_sock = socket.create_connection(
                                (cand_ip, port), self_conn.timeout, self_conn.source_address
                            )
                            self_conn.sock = self_conn._context.wrap_socket(raw_sock, server_hostname=host)
                            return
                        except OSError as exc:
                            last_err = exc
                    if last_err is not None:
                        raise last_err

            class _PinnedHTTPHandler(urllib.request.HTTPHandler):
                def do_open(self_h, http_class, req_obj, **http_conn_args):
                    return super().do_open(_PinnedHTTPConnection, req_obj, **http_conn_args)

            class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
                def do_open(self_h, http_class, req_obj, **http_conn_args):
                    return super().do_open(_PinnedHTTPSConnection, req_obj, **http_conn_args)

            opener = urllib.request.build_opener(
                _PinnedHTTPHandler(),
                _PinnedHTTPSHandler(),
                _SafeNoRedirectHandler(),
                urllib.request.ProxyHandler({}),
            )
            try:
                with opener.open(req, timeout=timeout) as resp:
                    raw_bytes = resp.read(_MAX_P2P_RESP_BYTES + 1)
                    if len(raw_bytes) > _MAX_P2P_RESP_BYTES:
                        return {"success": False, "message": "Response size limit exceeded", "_blocked": True}
                    return _answer(raw_bytes)
            except urllib.error.HTTPError as he:
                try:
                    if he.code in (301, 302, 303, 307, 308):
                        return {"success": False, "message": "Redirect blocked by SSRF defense", "_blocked": True, "_http_code": he.code}
                    try:
                        parsed = json.loads(he.read(256 * 1024).decode("utf-8"))
                        if isinstance(parsed, dict):
                            parsed.setdefault("_http_code", he.code)
                            return parsed
                    except Exception:
                        pass
                    return {"success": False, "message": f"HTTP {he.code}", "_http_code": he.code}
                finally:
                    try:
                        he.close()
                    except Exception:
                        pass
            except urllib.error.URLError as ue:
                return {"success": False, "message": str(ue.reason), "_offline": True}
            except Exception as e:
                return {"success": False, "message": str(e)}

        target_base = self.seed_url.rstrip("/")
        url = f"{target_base}{req_path}"
        headers = {"User-Agent": f"LockTrace-Node/{VERSION}", "Content-Type": content_type}
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        is_local = "127.0.0.1" in target_base or "localhost" in target_base

        handlers = [_SafeNoRedirectHandler()]
        if is_local:
            handlers.append(urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(*handlers)
        try:
            with opener.open(req, timeout=timeout) as resp:
                raw_bytes = resp.read(_MAX_P2P_RESP_BYTES + 1)
                if len(raw_bytes) > _MAX_P2P_RESP_BYTES:
                    return {"success": False, "message": "Response size limit exceeded", "_blocked": True}
                return _answer(raw_bytes)
        except urllib.error.HTTPError as he:
            try:
                if he.code in (301, 302, 303, 307, 308):
                    return {"success": False, "message": "Redirect blocked by SSRF defense", "_blocked": True, "_http_code": he.code}
                try:
                    parsed = json.loads(he.read(256 * 1024).decode("utf-8"))
                    if isinstance(parsed, dict):
                        parsed.setdefault("_http_code", he.code)
                        return parsed
                except Exception:
                    pass
                return {"success": False, "message": f"HTTP {he.code}", "_http_code": he.code}
            finally:
                try:
                    he.close()
                except Exception:
                    pass
        except urllib.error.URLError:
            if not is_local and not base_url and self.seed_url != FALLBACK_SEED:
                alt_req = urllib.request.Request(f"{FALLBACK_SEED}{req_path}", data=body, headers=headers, method=method)
                try:
                    with opener.open(alt_req, timeout=timeout) as resp:
                        raw_alt = resp.read(_MAX_P2P_RESP_BYTES + 1)
                        if len(raw_alt) > _MAX_P2P_RESP_BYTES:
                            return {"success": False, "message": "Response size limit exceeded", "_blocked": True}
                        return _answer(raw_alt)
                except Exception as e:
                    logger.debug(f"Fallback seed request failed: {e}")
                    return {"success": False, "message": "Connection to fallback seed failed", "_offline": True}
            return {"success": False, "message": "Connection failed", "_offline": True}
        except Exception as e:
            logger.debug(f"P2P request failed: {e}")
            return {"success": False, "message": "Network request failed", "_offline": True}

    # =================================================================
    # 3. LOCAL ARCHIVAL LEDGER QUERIES & AUTONOMOUS SURVIVAL MINING
    # =================================================================
    _LOCAL_FEE_BEARING_TYPES = frozenset((
        "transfer", "space_post", "space_photo", "photo_penalty", "photo_report", "space_like", "space_comment", "space_follow",
        "space_royalty_transfer", "space_royalty_transfer_all",
        "bns_register", "bns_transfer", "bns_set_price", "bns_buy", "bns_accept_offer",
        "bns_set_primary", "bns_offer", "bns_cancel_offer",
        "avatar_mint", "avatar_equip",
        "room_create", "room_set_avatar", "room_transfer", "room_topic", "room_reply", "room_upvote",
        "room_verify",
    ))
    _LOCAL_NET_CREDIT_TYPES = frozenset((
        "transfer", "space_post", "space_photo", "photo_penalty", "photo_report", "space_royalty_transfer", "space_royalty_transfer_all",
        "bns_register", "bns_buy", "bns_set_price", "bns_set_primary", "bns_offer", "bns_cancel_offer",
        "validator_stake", "validator_unstake",
        "avatar_mint", "avatar_equip",
        "room_create", "room_set_avatar", "room_transfer", "room_verify",
    ))

    def _apply_block_to_local_ledger_cache(self, blk: dict) -> None:
        units_map = self._ledger_units
        nonces_map = self._ledger_nonces
        exists_set = self._ledger_exists
        sigs_set = self._ledger_sigs
        fee_bearing = self._LOCAL_FEE_BEARING_TYPES
        net_credit_types = self._LOCAL_NET_CREDIT_TYPES

        for tx in blk.get("transactions", []):
            sig_raw = str(tx.get("signature", "") or "").strip().lower()
            if sig_raw.startswith("0x"):
                sig_raw = sig_raw[2:]
            if sig_raw:
                sigs_set.add(sig_raw)

            sender = _normalize_bct_address(str(tx.get("sender", "")))
            receiver = _normalize_bct_address(str(tx.get("receiver", "")))
            tx_type = tx.get("tx_type", "transfer")
            amt_u = _to_units(tx.get("amount", 0.0))
            fee_u = _to_units(tx.get("fee", 0.0))
            extra = tx.get("extra_data") or {}
            sig_str = str(tx.get("signature", "") or "")

            if tx_type == "wallet_burn":
                if receiver:
                    exists_set.add(receiver)
                    units_map[receiver] = units_map.get(receiver, 0) + amt_u
                if sender:
                    exists_set.add(sender)
                    units_map[sender] = 0
                    nonces_map[sender] = nonces_map.get(sender, 0) + 1
                continue

            if tx_type == "bns_offer" and extra.get("escrowed"):
                offer_cost_u = _to_units(extra.get("offer_fee", 0.05))
                if sender:
                    exists_set.add(sender)
                    units_map[sender] = units_map.get(sender, 0) - (amt_u + offer_cost_u)
                    nonces_map[sender] = nonces_map.get(sender, 0) + 1
                if receiver:
                    exists_set.add(receiver)
                    units_map[receiver] = units_map.get(receiver, 0) + amt_u
                if offer_cost_u > 0:
                    units_map[TREASURY_ADDRESS] = units_map.get(TREASURY_ADDRESS, 0) + offer_cost_u
                continue

            if tx_type == "bns_expire_offer":
                actor_addr = _normalize_bct_address(str(extra.get("actor", "")))
                if receiver:
                    exists_set.add(receiver)
                    units_map[receiver] = units_map.get(receiver, 0) + amt_u
                if sender:
                    exists_set.add(sender)
                    units_map[sender] = units_map.get(sender, 0) - amt_u
                if actor_addr:
                    exists_set.add(actor_addr)
                    nonces_map[actor_addr] = nonces_map.get(actor_addr, 0) + 1
                continue

            if tx_type == "bns_accept_offer":
                if extra and extra.get("seller") and sender == _normalize_bct_address(str(extra.get("seller"))):
                    if extra.get("escrowed"):
                        units_map[BNS_ESCROW_VAULT_ADDRESS] = units_map.get(BNS_ESCROW_VAULT_ADDRESS, 0) - amt_u
                    elif receiver:
                        exists_set.add(receiver)
                        units_map[receiver] = units_map.get(receiver, 0) - amt_u
                    if sender:
                        exists_set.add(sender)
                        units_map[sender] = units_map.get(sender, 0) + (amt_u - fee_u)
                        nonces_map[sender] = nonces_map.get(sender, 0) + 1
                    if fee_u > 0:
                        units_map[TREASURY_ADDRESS] = units_map.get(TREASURY_ADDRESS, 0) + fee_u
                    for ref in (extra.get("escrow_refunds") or []):
                        if isinstance(ref, dict):
                            r_amt_u = _to_units(ref.get("amount", 0.0))
                            if r_amt_u <= 0:
                                continue
                            units_map[BNS_ESCROW_VAULT_ADDRESS] = units_map.get(BNS_ESCROW_VAULT_ADDRESS, 0) - r_amt_u
                            r_bidder = _normalize_bct_address(str(ref.get("bidder", "")))
                            if r_bidder:
                                exists_set.add(r_bidder)
                                units_map[r_bidder] = units_map.get(r_bidder, 0) + r_amt_u
                continue

            if receiver:
                exists_set.add(receiver)
                if tx_type == "transfer" and extra.get("fee_mode") == "sender_pays":
                    units_map[receiver] = units_map.get(receiver, 0) + amt_u
                elif tx_type in net_credit_types:
                    units_map[receiver] = units_map.get(receiver, 0) + (amt_u - fee_u)
                elif tx_type == "bns_transfer":
                    if receiver == TREASURY_ADDRESS:
                        units_map[receiver] = units_map.get(receiver, 0) + (amt_u - fee_u)
                elif tx_type in ("space_like", "space_comment", "space_follow", "room_topic", "room_reply", "room_upvote"):
                    units_map[receiver] = units_map.get(receiver, 0) + _to_units(extra.get("treasury_cut", 0.0))
                else:
                    units_map[receiver] = units_map.get(receiver, 0) + amt_u
                if tx_type == "validator_unstake" and sig_str and not sig_str.startswith("UNSTAKE_RELEASE_"):
                    nonces_map[receiver] = nonces_map.get(receiver, 0) + 1

            if tx_type == "bns_transfer" and receiver != TREASURY_ADDRESS:
                units_map[TREASURY_ADDRESS] = units_map.get(TREASURY_ADDRESS, 0) + (amt_u - fee_u)

            if sender:
                exists_set.add(sender)
                if tx_type == "transfer" and extra.get("fee_mode") == "sender_pays":
                    units_map[sender] = units_map.get(sender, 0) - (amt_u + fee_u)
                else:
                    units_map[sender] = units_map.get(sender, 0) - amt_u
                if not (tx_type == "validator_unstake" and sig_str and not sig_str.startswith("UNSTAKE_RELEASE_")):
                    nonces_map[sender] = nonces_map.get(sender, 0) + 1

            if tx_type in ("space_like", "space_comment"):
                roy_target = _normalize_bct_address(str(extra.get("royalty_recipient") or extra.get("author") or ""))
                if roy_target:
                    exists_set.add(roy_target)
                    units_map[roy_target] = units_map.get(roy_target, 0) + _to_units(extra.get("author_cut", 0.0))
            elif tx_type == "space_follow":
                follow_target = _normalize_bct_address(str(extra.get("royalty_recipient") or extra.get("target") or ""))
                if follow_target:
                    exists_set.add(follow_target)
                    units_map[follow_target] = units_map.get(follow_target, 0) + _to_units(extra.get("creator_cut", 0.0))
            elif tx_type in ("room_topic", "room_reply", "room_upvote"):
                rc_addr = _normalize_bct_address(str(extra.get("room_creator_royalty_recipient") or extra.get("room_creator") or ""))
                if rc_addr:
                    exists_set.add(rc_addr)
                    units_map[rc_addr] = units_map.get(rc_addr, 0) + _to_units(extra.get("room_creator_cut", 0.0))
                ta_addr = _normalize_bct_address(str(extra.get("topic_author_royalty_recipient") or extra.get("topic_author") or ""))
                if ta_addr:
                    exists_set.add(ta_addr)
                    units_map[ta_addr] = units_map.get(ta_addr, 0) + _to_units(extra.get("topic_author_cut", 0.0))
                au_addr = _normalize_bct_address(str(extra.get("royalty_recipient") or extra.get("author_royalty_recipient") or extra.get("author") or ""))
                if au_addr and tx_type == "room_upvote":
                    exists_set.add(au_addr)
                    units_map[au_addr] = units_map.get(au_addr, 0) + _to_units(extra.get("author_cut", 0.0))

            if tx_type == "bns_cancel_offer" and extra.get("escrowed"):
                r_u = _to_units(extra.get("refund_amount", 0.0))
                if r_u > 0:
                    r_bid = _normalize_bct_address(str(extra.get("refund_bidder", ""))) or TREASURY_ADDRESS
                    units_map[BNS_ESCROW_VAULT_ADDRESS] = units_map.get(BNS_ESCROW_VAULT_ADDRESS, 0) - r_u
                    exists_set.add(r_bid)
                    units_map[r_bid] = units_map.get(r_bid, 0) + r_u
            elif tx_type in ("bns_buy", "bns_transfer") and isinstance(extra.get("escrow_refunds"), list):
                for ref in extra.get("escrow_refunds") or []:
                    if not isinstance(ref, dict):
                        continue
                    r_u = _to_units(ref.get("amount", 0.0))
                    if r_u <= 0:
                        continue
                    r_bid = _normalize_bct_address(str(ref.get("bidder", ""))) or TREASURY_ADDRESS
                    units_map[BNS_ESCROW_VAULT_ADDRESS] = units_map.get(BNS_ESCROW_VAULT_ADDRESS, 0) - r_u
                    exists_set.add(r_bid)
                    units_map[r_bid] = units_map.get(r_bid, 0) + r_u

            if tx_type in fee_bearing and fee_u > 0:
                units_map[TREASURY_ADDRESS] = units_map.get(TREASURY_ADDRESS, 0) + fee_u

    def _ensure_local_ledger_cache(self) -> None:
        """Maintains an incremental balance/nonce/used-sig cache under self.chain_lock, invalidated on tip/reorg/snapshot changes."""
        if not hasattr(self, "_ledger_cache_len"):
            self._ledger_units = {}
            self._ledger_nonces = {}
            self._ledger_exists = set()
            self._ledger_sigs = set()
            self._ledger_cache_snap_h = -1
            self._ledger_cache_len = -1
            self._ledger_cache_max_idx = -1
            self._ledger_cache_tip_hash = ""
        cur_len = len(self.chain_by_index)
        cur_max = max(self.chain_by_index.keys()) if cur_len else -1
        cur_tip_h = str(self.chain_by_index[cur_max].get("hash", "")) if cur_max >= 0 else ""
        snap_h = int(self.snapshot_height) if (self.snapshot_height > 0 and self.snapshot_balances) else 0

        if (
            cur_len == self._ledger_cache_len
            and cur_max == self._ledger_cache_max_idx
            and cur_tip_h == self._ledger_cache_tip_hash
            and snap_h == self._ledger_cache_snap_h
        ):
            return

        # Fast incremental path: contiguous append onto the previously cached tip
        if (
            snap_h == self._ledger_cache_snap_h
            and self._ledger_cache_len >= 0
            and cur_len > self._ledger_cache_len
            and self._ledger_cache_max_idx >= 0
            and self._ledger_cache_max_idx in self.chain_by_index
            and str(self.chain_by_index[self._ledger_cache_max_idx].get("hash", "")) == self._ledger_cache_tip_hash
            and (cur_len - self._ledger_cache_len) == (cur_max - self._ledger_cache_max_idx)
        ):
            all_present = True
            for idx in range(self._ledger_cache_max_idx + 1, cur_max + 1):
                if idx not in self.chain_by_index:
                    all_present = False
                    break
            if all_present:
                start_idx = snap_h + 1 if snap_h > 0 else 0
                for idx in range(self._ledger_cache_max_idx + 1, cur_max + 1):
                    if idx >= start_idx:
                        self._apply_block_to_local_ledger_cache(self.chain_by_index[idx])
                self._ledger_cache_len = cur_len
                self._ledger_cache_max_idx = cur_max
                self._ledger_cache_tip_hash = cur_tip_h
                return

        # Full rebuild (initial load, reorg, or snapshot change)
        self._ledger_units = {}
        self._ledger_nonces = {}
        self._ledger_exists = set()
        self._ledger_sigs = set()
        start_idx = 0
        if snap_h > 0:
            start_idx = snap_h + 1
            for addr, u_val in self.snapshot_balances.items():
                self._ledger_units[addr] = int(u_val)
                self._ledger_exists.add(addr)
            for addr, n_val in self.snapshot_nonces.items():
                self._ledger_nonces[addr] = int(n_val)
                self._ledger_exists.add(addr)

        for idx in sorted(self.chain_by_index.keys()):
            blk = self.chain_by_index[idx]
            if idx < start_idx:
                for tx in blk.get("transactions", []):
                    sig_raw = str(tx.get("signature", "") or "").strip().lower()
                    if sig_raw.startswith("0x"):
                        sig_raw = sig_raw[2:]
                    if sig_raw:
                        self._ledger_sigs.add(sig_raw)
                continue
            self._apply_block_to_local_ledger_cache(blk)

        self._ledger_cache_snap_h = snap_h
        self._ledger_cache_len = cur_len
        self._ledger_cache_max_idx = cur_max
        self._ledger_cache_tip_hash = cur_tip_h

    def local_calc_balance_and_nonce(self, address: str) -> tuple:
        clean_addr = _normalize_bct_address((address or "").strip())
        with self.chain_lock:
            self._ensure_local_ledger_cache()
            units = int(self._ledger_units.get(clean_addr, 0))
            nonce = int(self._ledger_nonces.get(clean_addr, 0))
            exists = (clean_addr in self._ledger_exists) or (clean_addr in (TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS))

        bal = max(0.0, round(units / ATOMIC_UNIT, 8)) if clean_addr not in (TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS) else round(units / ATOMIC_UNIT, 8)
        return bal, nonce, exists

    def local_wallet_transactions(self, address: str, limit: int = 100) -> list:
        clean_addr = (address or "").strip()
        txs = []
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys(), reverse=True):
                blk = self.chain_by_index[idx]
                for tx in reversed(blk.get("transactions", [])):
                    extra = tx.get("extra_data") or {}
                    is_royalty = (
                        tx.get("tx_type") in ("space_like", "space_comment")
                        and extra.get("author") == clean_addr
                        and tx.get("sender") != clean_addr
                    )
                    if tx.get("sender") == clean_addr or tx.get("receiver") == clean_addr or is_royalty:
                        item = dict(tx)
                        item["block_index"] = blk.get("index")
                        item["status"] = "confirmed"
                        txs.append(item)
                        if len(txs) >= limit:
                            return txs
        return txs

    def local_latest_transactions(self, limit: int = 15) -> list:
        out = []
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys(), reverse=True):
                blk = self.chain_by_index[idx]
                for tx in reversed(blk.get("transactions", [])):
                    item = dict(tx)
                    item["block_index"] = blk.get("index")
                    item["status"] = "confirmed"
                    out.append(item)
                    if len(out) >= limit:
                        return out
        return out

    def local_latest_blocks(self, count: int = 10) -> list:
        with self.chain_lock:
            keys = sorted(self.chain_by_index.keys(), reverse=True)[:count]
            return [self.chain_by_index[k] for k in keys]

    def local_stats(self) -> dict:
        treasury_bal, _, _ = self.local_calc_balance_and_nonce(TREASURY_ADDRESS)
        vault_bal, _, _ = self.local_calc_balance_and_nonce(BRIDGE_VAULT_ADDRESS)
        wallets_seen = set()
        tx_count = 0
        tip_hash = ""
        tip_merkle = ""
        with self.chain_lock:
            if self.chain_by_index:
                tip_idx = max(self.chain_by_index.keys())
                tip = self.chain_by_index[tip_idx]
                tip_hash = tip.get("hash", "")
                tip_merkle = tip.get("merkle_root", "")
            for blk in self.chain_by_index.values():
                for tx in blk.get("transactions", []):
                    tx_count += 1
                    for a in (tx.get("sender", ""), tx.get("receiver", "")):
                        if a.startswith("BCT") and a not in (TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS):
                            wallets_seen.add(a)
        circulating = max(0.0, round(TOTAL_SUPPLY - treasury_bal - vault_bal, 8))
        total_unlocked = round(circulating + vault_bal, 8)
        return {
            "total_blocks": self.local_height,
            "total_transactions": tx_count,
            "pending_transactions": 0,
            "total_wallets": len(wallets_seen),
            "total_supply": TOTAL_SUPPLY,
            "total_supply_formatted": f"{TOTAL_SUPPLY:,.0f}",
            "treasury_balance": treasury_bal,
            "treasury_formatted": f"{treasury_bal:,.8f}",
            "bridge_vault_locked": vault_bal,
            "bridge_vault_formatted": f"{vault_bal:,.8f}",
            "circulating_supply": circulating,
            "circulating_formatted": f"{circulating:,.8f}",
            "total_unlocked_supply": total_unlocked,
            "total_unlocked_formatted": f"{total_unlocked:,.8f}",
            "difficulty": 3,
            "consensus": "pow-v2-merkle-quorum",
            "chain_valid": self.integrity_ok,
            "latest_block_hash": tip_hash,
            "latest_merkle_root": tip_merkle,
            "served_by_node": self.node_id,
        }

    def local_space_posts(self) -> dict:
        records, reverse = self.local_bns_state()
        posts = {}
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys()):
                blk = self.chain_by_index[idx]
                for tx in blk.get("transactions", []):
                    tt = tx.get("tx_type")
                    ed = tx.get("extra_data") or {}
                    sender = tx.get("sender", "")
                    if tt in ("space_post", "space_photo") and ed.get("post_id"):
                        pid = ed["post_id"]
                        author_bns = ""
                        if "bns_name" in ed:
                            raw_bns = str(ed.get("bns_name") or "").strip().lower()
                            if raw_bns.startswith("@"):
                                raw_bns = raw_bns[1:]
                            if raw_bns in ("anonymous", "anon"):
                                author_bns = "anonymous"
                            elif raw_bns and raw_bns not in ("none", "false", "address", "public"):
                                norm = raw_bns if raw_bns.endswith(".bct") else f"{raw_bns}.bct"
                                if records.get(norm, {}).get("owner") == sender:
                                    author_bns = norm
                        if not author_bns:
                            author_bns = reverse.get(sender, "")
                        is_anon = (author_bns == "anonymous" or bool(ed.get("is_anonymous")))
                        posts[pid] = {
                            "post_id": pid,
                            "author": sender,
                            "author_bns": author_bns,
                            "is_anonymous": is_anon,
                            "content": ed.get("content", ""),
                            "timestamp": tx.get("timestamp"),
                            "tx_hash": tx.get("tx_hash", ""),
                            "block_index": blk.get("index"),
                            "status": "confirmed",
                            "likes": [],
                            "likes_count": 0,
                            "comments": [],
                            "comments_count": 0,
                            "author_earnings": 0.0,
                        }
                        if tt == "space_photo":
                            posts[pid].update(
                                media=dict(ed.get("media") or {}),
                                reporters=[],
                                blurred=(ed.get("gate") or {}).get("verdict") == "blur",
                            )
                    elif tt == "photo_report" and ed.get("post_id") in posts:
                        pid = ed["post_id"]
                        photo = posts[pid]
                        if "media" in photo and sender not in photo["reporters"]:
                            photo["reporters"].append(sender)
                            photo["blurred"] = photo["blurred"] or len(photo["reporters"]) >= CR_PHOTO_REPORTS_TO_BLUR
                    elif tt == "space_like" and ed.get("post_id") in posts:
                        pid = ed["post_id"]
                        liker = sender
                        if liker not in posts[pid]["likes"]:
                            posts[pid]["likes"].append(liker)
                            posts[pid]["likes_count"] += 1
                            posts[pid]["author_earnings"] = round(
                                posts[pid]["author_earnings"] + float(ed.get("author_cut", 0.002)), 8
                            )
                    elif tt == "space_comment" and ed.get("post_id") in posts:
                        pid = ed["post_id"]
                        cmt_bns = ""
                        if "bns_name" in ed:
                            raw_bns = str(ed.get("bns_name") or "").strip().lower()
                            if raw_bns in ("anonymous", "anon"):
                                cmt_bns = "anonymous"
                            elif raw_bns:
                                norm = raw_bns if raw_bns.endswith(".bct") else f"{raw_bns}.bct"
                                if records.get(norm, {}).get("owner") == sender:
                                    cmt_bns = norm
                        if not cmt_bns:
                            cmt_bns = reverse.get(sender, "")
                        is_anon_cmt = (cmt_bns == "anonymous" or bool(ed.get("is_anonymous")))
                        posts[pid]["comments"].append({
                            "comment_id": ed.get("comment_id", ""),
                            "commenter": sender,
                            "commenter_bns": cmt_bns,
                            "is_anonymous": is_anon_cmt,
                            "content": ed.get("content", ""),
                            "timestamp": tx.get("timestamp"),
                            "tx_hash": tx.get("tx_hash", ""),
                            "status": "confirmed",
                        })
                        posts[pid]["comments_count"] += 1
                        posts[pid]["author_earnings"] = round(
                            posts[pid]["author_earnings"] + float(ed.get("author_cut", 0.004)), 8
                        )
        return posts

    def local_holders(self, page: int = 1, limit: int = 10) -> dict:
        """Computes rich list of accounts holding BCT from archival chain using exact atomic-unit replay."""
        addrs: set = set()
        with self.chain_lock:
            if self.snapshot_height > 0 and self.snapshot_balances:
                addrs.update(_normalize_bct_address(a) for a in self.snapshot_balances.keys())
            for blk in self.chain_by_index.values():
                for tx in blk.get("transactions", []):
                    for k in ("sender", "receiver"):
                        v = _normalize_bct_address(str(tx.get(k, "") or ""))
                        if v.startswith("BCT"):
                            addrs.add(v)
                    ed = tx.get("extra_data") if isinstance(tx.get("extra_data"), dict) else {}
                    for ek in ("author", "royalty_recipient", "target", "room_creator", "topic_author",
                               "room_creator_royalty_recipient", "topic_author_royalty_recipient", "refund_bidder"):
                        ev = _normalize_bct_address(str(ed.get(ek, "") or ""))
                        if ev.startswith("BCT"):
                            addrs.add(ev)
                    for ref in (ed.get("escrow_refunds") or []) if isinstance(ed.get("escrow_refunds"), list) else []:
                        if isinstance(ref, dict):
                            rb = _normalize_bct_address(str(ref.get("bidder", "") or ""))
                            if rb.startswith("BCT"):
                                addrs.add(rb)
        excluded_vaults = {TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS, BNS_ESCROW_VAULT_ADDRESS}
        balances: Dict[str, float] = {}
        for addr in addrs:
            if addr.startswith("BCT") and addr not in excluded_vaults:
                bal, _, _ = self.local_calc_balance_and_nonce(addr)
                if bal > 0.000001:
                    balances[addr] = bal

        records, reverse = self.local_bns_state()
        holders = []
        for addr, bal in balances.items():
            if addr.startswith("BCT") and addr not in excluded_vaults and bal > 0.000001:
                holders.append({
                    "address": addr,
                    "balance": round(bal, 8),
                    "primary_name": reverse.get(addr, ""),
                })
        holders.sort(key=lambda x: x["balance"], reverse=True)
        total = len(holders)
        total_pages = max(1, (total + limit - 1) // limit)
        page = min(page, total_pages)
        start = (page - 1) * limit
        page_items = holders[start:start + limit]
        for idx, item in enumerate(page_items, start=start + 1):
            item["rank"] = idx
        return {
            "holders": page_items,
            "total_holders": total,
            "page": page,
            "limit": limit,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        }

    def local_bns_state(self) -> tuple:
        """
        Derives all BNS records and reverse primary mappings deterministically from archival blocks.
        """
        records = {}
        reverse = {}
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys()):
                blk = self.chain_by_index[idx]
                for tx in blk.get("transactions", []):
                    tt = tx.get("tx_type")
                    ed = tx.get("extra_data", {}) or {}
                    sender = tx.get("sender")
                    if tt == "bns_register":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        owner = sender
                        records[name] = {
                            "name": name,
                            "owner": owner,
                            "sale_price": 0.0,
                            "registered_at": tx.get("timestamp"),
                            "registered_block": blk.get("index"),
                            "renewal_due": tx.get("timestamp", 0) + (365 * 86400),
                            "transfer_count": 0,
                        }
                        if owner not in reverse:
                            reverse[owner] = name
                    elif tt == "bns_transfer":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        to_addr = str(ed.get("to_address") or "").strip()
                        if name in records and to_addr:
                            old_owner = records[name]["owner"]
                            records[name]["owner"] = to_addr
                            records[name]["transfer_count"] = records[name].get("transfer_count", 0) + 1
                            if reverse.get(old_owner) == name:
                                remaining = [n for n, r in records.items() if r.get("owner") == old_owner]
                                reverse[old_owner] = remaining[0] if remaining else ""
                            if to_addr not in reverse:
                                reverse[to_addr] = name
                    elif tt == "bns_set_price":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        if name in records:
                            records[name]["sale_price"] = max(0.0, float(ed.get("price", ed.get("price_bct", 0.0)) or 0.0))
                    elif tt == "bns_buy":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        buyer = str(ed.get("buyer") or sender or "").strip()
                        if name in records and buyer:
                            old_owner = records[name]["owner"]
                            records[name]["owner"] = buyer
                            records[name]["sale_price"] = 0.0
                            records[name]["transfer_count"] = records[name].get("transfer_count", 0) + 1
                            if reverse.get(old_owner) == name:
                                remaining = [n for n, r in records.items() if r.get("owner") == old_owner]
                                reverse[old_owner] = remaining[0] if remaining else ""
                            if buyer not in reverse:
                                reverse[buyer] = name
                    elif tt == "bns_accept_offer":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        bidder = str(ed.get("bidder") or tx.get("receiver") or "").strip()
                        if name in records and bidder:
                            old_owner = records[name]["owner"]
                            records[name]["owner"] = bidder
                            records[name]["sale_price"] = 0.0
                            records[name]["transfer_count"] = records[name].get("transfer_count", 0) + 1
                            if reverse.get(old_owner) == name:
                                remaining = [n for n, r in records.items() if r.get("owner") == old_owner]
                                reverse[old_owner] = remaining[0] if remaining else ""
                            if bidder not in reverse:
                                reverse[bidder] = name
                    elif tt == "bns_set_primary":
                        name = str(ed.get("name") or "").strip().lower()
                        if not name.endswith(".bct"):
                            name = f"{name}.bct"
                        owner = sender
                        if name in records and records[name]["owner"] == owner:
                            reverse[owner] = name
        return records, reverse

    def local_bns_lookup(self, query: str) -> Optional[dict]:
        clean = (query or "").strip().lower()
        if clean.startswith("@"):
            clean = clean[1:]
        records, reverse = self.local_bns_state()
        if _is_valid_bct_address(query.strip()):
            addr = query.strip()
            primary = reverse.get(addr, "")
            owned = [n for n, r in records.items() if r.get("owner") == addr]
            if not primary and owned:
                primary = owned[0]
            return {
                "address": addr,
                "primary_name": primary,
                "owned_names": owned,
                "names_count": len(owned)
            }
        if not clean.endswith(".bct"):
            clean = f"{clean}.bct"
        if clean in records:
            return dict(records[clean])
        return None

    def local_merkle_proof(self, tx_hash: str):
        target = (tx_hash or "").strip().lower()
        with self.chain_lock:
            for idx in sorted(self.chain_by_index.keys(), reverse=True):
                blk = self.chain_by_index[idx]
                txs = blk.get("transactions", [])
                blk_ver = int(blk.get("version", 2) or 2)
                hashes = [
                    calculate_tx_hash_dict(t, include_signature=(blk_ver >= 3)).lower()
                    for t in txs
                ]
                if target in hashes:
                    steps = compute_merkle_proof_steps(hashes, target)
                    root = blk.get("merkle_root") or compute_merkle_root(hashes)
                    return {
                        "tx_hash": target,
                        "block_index": blk.get("index"),
                        "block_hash": blk.get("hash"),
                        "block_version": blk.get("version", 2),
                        "merkle_root": root,
                        "transaction_count": len(hashes),
                        "proof": steps or [],
                        "verified": True,
                    }
        return None

    def _verify_client_action_sig(self, data: dict, sender: str, canonical_variants: list) -> tuple:
        if not _is_valid_bct_address(sender) or sender.upper() in (TREASURY_ADDRESS, "GENESIS_VAULT"):
            return False, "Invalid sender wallet address."
        sig = str(data.get("signature", "") or "").strip()
        pub = str(data.get("public_key", "") or "").strip()
        ts = data.get("timestamp")
        if not sig or not pub:
            return False, "Non-custodial ECDSA signature and public_key are required."
        if PureSecp256k1.public_key_to_address(pub) != sender:
            return False, "Public key does not match wallet address!"

        now_ts = time.time()
        norm_sig = sig[2:].lower() if sig.startswith(("0x", "0X")) else sig.lower()
        with self.chain_lock:
            # Prune expired signatures to prevent unbounded memory growth (DoS)
            if len(self.used_client_sigs) > 2000:
                cutoff = now_ts - 600.0
                self.used_client_sigs = {k: v for k, v in self.used_client_sigs.items() if v > cutoff}
            if norm_sig in self.used_client_sigs and now_ts - self.used_client_sigs[norm_sig] < 600:
                return False, "Replay signature rejected."

        _, expected_nonce, _ = self.local_calc_balance_and_nonce(sender)
        client_nonce = data.get("nonce")
        if client_nonce is None and ts is None:
            return False, "Replay protection requires a valid nonce or timestamp."
        if client_nonce is not None:
            try:
                if int(client_nonce) != expected_nonce:
                    return False, f"Invalid transaction nonce. Expected: {expected_nonce}"
            except (TypeError, ValueError):
                return False, "Invalid transaction nonce format."

        if ts is not None:
            try:
                ts_f = float(ts)
                if not math.isfinite(ts_f) or abs(now_ts - ts_f) > 300:
                    return False, "Signature timestamp expired."
            except (TypeError, ValueError):
                return False, "Invalid signature timestamp format."

        for cand in canonical_variants:
            if ts is not None:
                msg = f"{cand}:{ts}:{expected_nonce}" if client_nonce is not None else f"{cand}:{ts}"
            else:
                msg = f"{cand}:{expected_nonce}"
            if PureSecp256k1.verify_sha256(pub, msg, sig):
                with self.chain_lock:
                    self.used_client_sigs[norm_sig] = now_ts
                self._last_verified_client_proof = (pub, msg)
                return True, ""
        return False, "Invalid ECDSA digital signature!"

    def _mine_autonomous_p2p_block(self, user_tx: dict) -> dict:
        """
        Autonomous Survival Mode: If central seed is offline, this node mines a real SHA-256 PoW v2
        Merkle block locally on CPU, appends to local archival chain, and gossips to all P2P peers!
        """
        with self.chain_lock:
            prev_idx = max(self.chain_by_index.keys()) if self.chain_by_index else -1
            prev_hash = self.chain_by_index[prev_idx]["hash"] if prev_idx >= 0 else "0" * 64
            new_idx = prev_idx + 1

        now_ts = time.time()
        blk_ver = 3 if new_idx >= V3_CONSENSUS_HEIGHT else 2
        if blk_ver >= 3 and str(user_tx.get("tx_type", "")) not in ("reward", "mining_reward", "validator_reward", "observer_reward"):
            proof = getattr(self, "_last_verified_client_proof", None)
            if proof:
                ex_d = user_tx.setdefault("extra_data", {})
                if isinstance(ex_d, dict):
                    ex_d.setdefault("public_key", proof[0])
                    ex_d.setdefault("signed_payload", proof[1])
        user_tx["tx_hash"] = calculate_tx_hash_dict(user_tx, include_signature=False)
        txs = [user_tx]

        # Compute proposer reward matching V4/SOCIAL_SPLIT consensus rules when new_idx >= V4_CONSENSUS_HEIGHT
        treasury_bal, _, _ = self.local_calc_balance_and_nonce(TREASURY_ADDRESS)
        if new_idx >= V4_CONSENSUS_HEIGHT:
            non_sub = {
                "frontend_release", "reward", "validator_stake", "validator_unstake",
                "validator_slash", "bns_expire_offer", "mining_reward", "validator_reward",
                "observer_reward", "genesis", "bridge_unlock",
            }
            cm = _normalize_bct_address(self.wallet_address or "")
            u_tt = str(user_tx.get("tx_type", ""))
            u_fee_f = float(user_tx.get("fee", 0.0) or 0.0)
            u_fee_u = _to_units(u_fee_f)
            u_snd = _normalize_bct_address(str(user_tx.get("sender", "")))
            u_rcv = _normalize_bct_address(str(user_tx.get("receiver", "")))
            is_gen = (
                (not cm or (u_snd != cm and u_rcv != cm))
                and u_tt not in non_sub
                and u_fee_f > 0
                and not (u_snd and u_snd == u_rcv)
            )
            t_fees = u_fee_u if u_tt in ("transfer", "bns_buy", "bns_accept_offer") else 0
            s_fees = u_fee_u if u_tt in (
                "space_post", "space_photo", "photo_penalty", "photo_report", "space_like", "space_comment", "space_follow",
                "space_royalty_transfer", "space_royalty_transfer_all",
                "bns_register", "bns_transfer", "bns_set_price", "bns_set_primary", "bns_offer", "bns_cancel_offer",
                "avatar_mint", "avatar_equip",
                "room_create", "room_set_avatar", "room_transfer", "room_topic", "room_reply", "room_upvote",
            ) else 0
            pool_u = (_to_units(BLOCK_REWARD) if is_gen else 0) + (t_fees // 2) + s_fees
            split_fee_u = u_fee_u if (new_idx >= SOCIAL_SPLIT_HEIGHT and u_tt in CR_SPLIT_V2) else 0
            proposer_u, _, _ = cr_v4_reward_units(pool_u, split_fee_u, V4_PROPOSER_BASE_PERCENT, 0)
            reward_amt = round(proposer_u / ATOMIC_UNIT, 8)
        else:
            reward_amt = round(BLOCK_REWARD + round(float(user_tx.get("fee", 0.0)) * 0.5, 8), 8)
        if reward_amt > 0 and treasury_bal >= reward_amt and self.wallet_address.startswith("BCT"):
            rew_tx = {
                "sender": TREASURY_ADDRESS,
                "receiver": self.wallet_address,
                "amount": reward_amt,
                "fee": 0.0,
                "net_amount": reward_amt,
                "signature": f"autonomous_pow_reward_{new_idx}",
                "timestamp": now_ts,
                "tx_type": "mining_reward",
            }
            rew_tx["tx_hash"] = calculate_tx_hash_dict(rew_tx, include_signature=False)
            txs.append(rew_tx)

        req_diff = HARDENED_BASE_DIFFICULTY if new_idx >= POW_HARDENING_HEIGHT else 3
        merkle = compute_merkle_root([calculate_tx_hash_dict(t, include_signature=(blk_ver >= 3)) for t in txs])
        candidate = {
            "index": new_idx,
            "version": blk_ver,
            "merkle_root": merkle,
            "miner": self.wallet_address,
            "transactions": txs,
            "previous_hash": prev_hash,
            "timestamp": now_ts,
            "nonce": 0,
        }
        start_n = 0
        while True:
            ok, winning_nonce, solved_hash, _ = self.miner_engine.solve_pow(
                candidate, target_difficulty=req_diff, max_nonces=2_000_000, start_nonce=start_n
            )
            if ok and solved_hash:
                candidate["nonce"] = winning_nonce
                candidate["hash"] = solved_hash
                break
            start_n += 2_000_000

        if not self._verify_and_store_blocks([candidate]):
            raise RuntimeError(f"Autonomous block #{new_idx} failed local consensus verification")
        self.blocks_mined += 1
        self.gossip_block_to_peers(candidate)
        return candidate

    def _local_social_split(self, tx_type: str, amount: float, legacy: tuple) -> tuple:
        """(pool fee, treasury cut, royalty cut) in BCT for a transaction sealed in the next local block."""
        with self.chain_lock:
            next_idx = max(self.chain_by_index.keys(), default=-1) + 1
        if next_idx < SOCIAL_SPLIT_HEIGHT:
            return legacy
        return tuple(u / ATOMIC_UNIT for u in cr_split_v2_units(tx_type, amount))

    def _local_royalty_recipient(self, post_id: str, author: str) -> str:
        """Current royalty owner of a post, or the treasury if that wallet is closed."""
        with self.chain_lock:
            next_idx = max(self.chain_by_index.keys(), default=-1) + 1
        st = self._v3_scan_state(next_idx)
        owner = st["post_owner"].get(str(post_id)) or _normalize_bct_address(author)
        return TREASURY_ADDRESS if owner in st["burned"] else owner

    def handle_decentralized_write(self, path: str, payload: dict) -> tuple:
        """
        Relays write operations to seed/peers if reachable; if the central seed is down,
        executes & mines autonomously on the P2P network!
        """
        # 1. Try primary seed / online peer relay first for global mempool coordination
        upstream = self.request(path, data=payload, method="POST", timeout=6.0)
        if upstream.get("success"):
            # Sync immediately so our local archival ledger reflects the new block
            threading.Thread(target=self.sync_chain, daemon=True).start()
            return 200, upstream
        if not upstream.get("_offline"):
            # Valid business-logic rejection from online seed (e.g. insufficient balance)
            return int(upstream.get("_http_code", 400)), upstream

        # Try known online P2P peers before falling back to solo autonomous PoW block creation
        for peer in list(self.known_peers.values())[:3]:
            ep = str(peer.get("endpoint", "")).rstrip("/")
            if ep.startswith("http"):
                p_res = self.request(path, data=payload, method="POST", base_url=ep, timeout=4.5)
                if p_res.get("success"):
                    threading.Thread(target=self.sync_chain, daemon=True).start()
                    return 200, p_res

        # 2. AUTONOMOUS SURVIVAL MODE
        # Read-only /wallet/import is always safe offline (never mines blocks or mints rewards)
        if path == "/api/v1/wallet/import":
            addr = _normalize_bct_address(str(payload.get("address", "")).strip())
            pub = str(payload.get("public_key", "")).strip()
            if addr and pub and PureSecp256k1.public_key_to_address(pub) == addr:
                bal, nonce, _ = self.local_calc_balance_and_nonce(addr)
                return 200, {
                    "success": True,
                    "message": "Wallet imported and verified on local P2P node.",
                    "data": {"address": addr, "public_key": pub, "balance": bal, "nonce": nonce},
                }
            return 400, {"success": False, "message": "Invalid public key or wallet address."}

        autonomous_allowed = ALLOW_AUTONOMOUS_MINING or os.environ.get("LOCKTRACE_ALLOW_AUTONOMOUS_MINING", "0") == "1"

        if path == "/api/v1/wallet/create":
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            addr = _normalize_bct_address(str(payload.get("address", "")).strip())
            pub = str(payload.get("public_key", "")).strip()
            if addr and pub and PureSecp256k1.public_key_to_address(pub) == addr:
                bal, nonce, _ = self.local_calc_balance_and_nonce(addr)
                has_welcome = any(
                    _normalize_bct_address(t.get("receiver", "")) == addr and t.get("tx_type") == "reward"
                    for b in self.chain_by_index.values()
                    for t in b.get("transactions", [])
                )
                last_grant = getattr(self, "_last_autonomous_welcome_ts", 0.0)
                can_grant_now = (time.time() - last_grant) >= 3600.0
                if not has_welcome and can_grant_now and self.local_calc_balance_and_nonce(TREASURY_ADDRESS)[0] >= 1.0:
                    welcome_tx = {
                        "sender": TREASURY_ADDRESS,
                        "receiver": addr,
                        "amount": 1.0,
                        "fee": 0.0,
                        "net_amount": 1.0,
                        "signature": f"autonomous_welcome_{int(time.time())}_{addr}",
                        "timestamp": time.time(),
                        "tx_type": "reward",
                        "extra_data": {"purpose": "genesis_welcome_grant"}
                    }
                    self._mine_autonomous_p2p_block(welcome_tx)
                    self._last_autonomous_welcome_ts = time.time()
                    bal, nonce, _ = self.local_calc_balance_and_nonce(addr)
                return 200, {
                    "success": True,
                    "message": "Wallet verified on local P2P node.",
                    "data": {"address": addr, "public_key": pub, "balance": bal, "nonce": nonce},
                }
            return 400, {"success": False, "message": "Invalid public key or wallet address."}

        if path == "/api/v1/transaction":
            raw_sender = str(payload.get("sender", "")).strip()
            raw_receiver = str(payload.get("receiver", "")).strip()
            sender = _normalize_bct_address(raw_sender)
            receiver = _normalize_bct_address(raw_receiver)
            try:
                raw_amt = float(payload.get("amount", 0.0))
            except (TypeError, ValueError):
                return 400, {"success": False, "message": "Invalid transfer amount."}
            if not math.isfinite(raw_amt):
                return 400, {"success": False, "message": "Transfer amount must be finite."}
            amount = round(raw_amt, 8)
            min_tx = MIN_TRANSACTION
            max_tx = MAX_TRANSACTION
            min_fee = 0.001
            if amount < min_tx:
                return 400, {"success": False, "message": f"Minimum transfer limit is {min_tx} BCT to prevent network dust spam."}
            if amount > max_tx:
                return 400, {"success": False, "message": f"Maximum single transfer limit is {max_tx:,.0f} BCT."}
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            if sender == receiver or not _is_valid_bct_address(receiver):
                return 400, {"success": False, "message": "Invalid recipient address or amount."}
            if receiver.upper() in (TREASURY_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS, "GENESIS_VAULT", "GENESIS"):
                return 400, {"success": False, "message": "Direct transfers to system vault addresses are disabled."}
            amt_trim = f"{amount:.8f}".rstrip("0").rstrip(".") or "0"
            variants = [
                f"TX:mainnet:{sender}:{receiver}:{amt_trim}",
                f"TX:mainnet:{sender}:{receiver}:{amount}",
                f"TX:mainnet:{sender}:{receiver}:{amount:.8f}",
                f"{raw_sender}{raw_receiver}{amount}",
                f"{raw_sender}{raw_receiver}{amt_trim}",
                f"{raw_sender}{raw_receiver}{amount:.8f}",
                f"{sender}{receiver}{amount}",
                f"{sender}{receiver}{amt_trim}",
                f"{sender}{receiver}{amount:.8f}",
            ]
            ok, err = self._verify_client_action_sig(payload, sender, variants)
            if not ok:
                return 403, {"success": False, "message": err}
            fee = max(min_fee, round(amount * 0.01, 8))
            total_required = round(amount + fee, 8)
            bal, _, _ = self.local_calc_balance_and_nonce(sender)
            if bal < total_required:
                return 400, {"success": False, "message": f"Insufficient balance ({bal:.4f} BCT; required {total_required:.4f} BCT including fee)."}
            tx = {
                "sender": sender,
                "receiver": receiver,
                "amount": amount,
                "fee": fee,
                "net_amount": amount,
                "signature": payload["signature"],
                "timestamp": time.time(),
                "tx_type": "transfer",
                "extra_data": {"fee_mode": "sender_pays"},
            }
            blk = self._mine_autonomous_p2p_block(tx)
            return 201, {
                "success": True,
                "message": f"Transaction sealed in local PoW Block #{blk['index']} and broadcast to P2P network!",
                "data": {"tx_hash": tx["tx_hash"], "block_index": blk["index"], "fee": fee, "net_amount": tx["net_amount"]},
            }

        if path == "/api/v1/space/post":
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            author = _normalize_bct_address(str(payload.get("author", "")).strip())
            content = str(payload.get("content", "")).strip()
            bns_name = str(payload.get("bns_name", "") or "").strip()
            if not content or len(content) > 280:
                return 400, {"success": False, "message": "Post content must be between 1 and 280 characters."}
            post_variants = (
                [f"SPACE_POST:{author}:{bns_name}:{content}", f"SPACE_POST:{author}:{content}:{bns_name}", f"{author}:{content}:{bns_name}"]
                if bns_name else [f"SPACE_POST:{author}:{content}", f"{author}:{content}"]
            )
            ok, err = self._verify_client_action_sig(payload, author, post_variants)
            if not ok:
                return 403, {"success": False, "message": err}
            bal, _, _ = self.local_calc_balance_and_nonce(author)
            if bal < 0.10:
                return 400, {"success": False, "message": "At least 0.10 BCT is required to post."}
            pid = f"post_{secrets.token_hex(6)}"
            p_fee, p_treasury, _ = self._local_social_split("space_post", 0.10, (0.02, 0.08, 0.0))
            tx = {
                "sender": author,
                "receiver": TREASURY_ADDRESS,
                "amount": 0.10,
                "fee": p_fee,
                "net_amount": round(0.10 - p_fee, 8),
                "signature": payload["signature"],
                "timestamp": time.time(),
                "tx_type": "space_post",
                "extra_data": {"post_id": pid, "content": content, "bns_name": bns_name, "treasury_cut": p_treasury},
            }
            blk = self._mine_autonomous_p2p_block(tx)
            return 201, {"success": True, "message": "Post sealed into local PoW block!", "data": {"post_id": pid, "block_index": blk["index"]}}

        if path == "/api/v1/space/like":
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            liker = _normalize_bct_address(str(payload.get("liker", "")).strip())
            pid = str(payload.get("post_id", "")).strip()
            ok, err = self._verify_client_action_sig(payload, liker, [f"SPACE_LIKE:{liker}:{pid}", f"LIKE:{pid}:{liker}", f"{liker}:{pid}"])
            if not ok:
                return 403, {"success": False, "message": err}
            bal, _, _ = self.local_calc_balance_and_nonce(liker)
            like_cost = cr_social_fee("space_like", pid)
            if bal < like_cost:
                return 400, {"success": False, "message": f"At least {like_cost:.2f} BCT is required to like."}
            posts = self.local_space_posts()
            if pid not in posts:
                return 404, {"success": False, "message": "Post not found."}
            if liker in posts[pid].get("likes", []):
                return 400, {"success": False, "message": "You have already liked this post."}
            l_fee, l_treasury, l_royalty = self._local_social_split("space_like", like_cost, (0.001, 0.007, 0.002))
            tx = {
                "sender": liker,
                "receiver": TREASURY_ADDRESS,
                "amount": like_cost,
                "fee": l_fee,
                "net_amount": like_cost,
                "signature": payload.get("signature", ""),
                "timestamp": time.time(),
                "tx_type": "space_like",
                "extra_data": {"post_id": pid, "author": posts[pid].get("author", ""), "royalty_recipient": self._local_royalty_recipient(pid, posts[pid].get("author", "")), "liker": liker, "author_cut": l_royalty, "treasury_cut": l_treasury}
            }
            blk = self._mine_autonomous_p2p_block(tx)
            return 200, {"success": True, "message": "Like sealed into local PoW block!", "data": {"post_id": pid, "block_index": blk["index"], "status": "confirmed"}}

        if path == "/api/v1/space/comment":
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            commenter = _normalize_bct_address(str(payload.get("commenter", "")).strip())
            pid = str(payload.get("post_id", "")).strip()
            content = str(payload.get("content", "")).strip()
            bns_name = str(payload.get("bns_name", "") or "").strip()
            if not content or len(content) > 140:
                return 400, {"success": False, "message": "Comment content must be between 1 and 140 characters."}
            cmt_variants = (
                [f"SPACE_COMMENT:{commenter}:{pid}:{bns_name}:{content}", f"SPACE_COMMENT:{commenter}:{pid}:{content}:{bns_name}", f"{commenter}:{pid}:{content}:{bns_name}"]
                if bns_name else [f"SPACE_COMMENT:{commenter}:{pid}:{content}", f"COMMENT:{pid}:{commenter}:{content}", f"{commenter}:{pid}:{content}"]
            )
            ok, err = self._verify_client_action_sig(payload, commenter, cmt_variants)
            if not ok:
                return 403, {"success": False, "message": err}
            bal, _, _ = self.local_calc_balance_and_nonce(commenter)
            comment_cost = cr_social_fee("space_comment", pid)
            if bal < comment_cost:
                return 400, {"success": False, "message": f"At least {comment_cost:.2f} BCT is required to comment."}
            posts = self.local_space_posts()
            if pid not in posts:
                return 404, {"success": False, "message": "Post not found."}
            cid = f"cmt_{secrets.token_hex(6)}"
            c_fee, c_treasury, c_royalty = self._local_social_split("space_comment", comment_cost, (0.002, 0.014, 0.004))
            tx = {
                "sender": commenter,
                "receiver": TREASURY_ADDRESS,
                "amount": comment_cost,
                "fee": c_fee,
                "net_amount": comment_cost,
                "signature": payload.get("signature", ""),
                "timestamp": time.time(),
                "tx_type": "space_comment",
                "extra_data": {"post_id": pid, "comment_id": cid, "author": posts[pid].get("author", ""), "royalty_recipient": self._local_royalty_recipient(pid, posts[pid].get("author", "")), "commenter": commenter, "content": content, "bns_name": bns_name, "author_cut": c_royalty, "treasury_cut": c_treasury}
            }
            blk = self._mine_autonomous_p2p_block(tx)
            return 200, {"success": True, "message": "Comment sealed into local PoW block!", "data": {"post_id": pid, "block_index": blk["index"], "status": "confirmed"}}

        if path == "/api/v1/space/follow":
            if not autonomous_allowed:
                return 503, {
                    "success": False,
                    "message": "Network seed and P2P peers are temporarily unreachable. Node is in safe read-only mode to prevent solo-fork double-spends.",
                }
            follower = _normalize_bct_address(str(payload.get("follower", "")).strip())
            target = _normalize_bct_address(str(payload.get("target", "")).strip())
            if not follower or not target:
                return 400, {"success": False, "message": "Fields 'follower' and 'target' are required."}
            if follower == target:
                return 400, {"success": False, "message": "You cannot follow your own wallet address."}
            ok, err = self._verify_client_action_sig(payload, follower, [f"follow:{follower}:{target}", f"FOLLOW:{follower}:{target}", f"{follower}:{target}"])
            if not ok:
                return 403, {"success": False, "message": err}
            bal, _, _ = self.local_calc_balance_and_nonce(follower)
            if bal < 1.00:
                return 400, {"success": False, "message": "At least 1.00 BCT is required to follow."}
            tx = {
                "sender": follower,
                "receiver": TREASURY_ADDRESS,
                "amount": 1.00,
                "fee": 0.30,
                "net_amount": 1.00,
                "signature": payload.get("signature", ""),
                "timestamp": time.time(),
                "tx_type": "space_follow",
                "extra_data": {"target": target, "follower": follower, "creator_cut": 0.50, "treasury_cut": 0.20, "miner_fee": 0.30}
            }
            blk = self._mine_autonomous_p2p_block(tx)
            return 200, {"success": True, "message": "Follow sealed into local PoW block!", "data": {"target": target, "block_index": blk["index"], "status": "confirmed"}}

        if path in ("/api/v1/notifications/subscribe", "/api/v1/notifications/unsubscribe", "/api/v1/notifications/test-push"):
            up_res = self.request(path, method="POST", data=payload, timeout=5.0)
            if up_res:
                return (200 if up_res.get("success") else 400), up_res
            return 502, {"success": False, "message": "Failed to forward push request to seed node."}

        return 503, {"success": False, "message": "Awaiting P2P network synchronization for this action."}

    # =================================================================
    # 4. BUILT-IN MULTI-THREADED P2P + VERIFIED WEB SERVER
    # =================================================================
    def start_p2p_server(self):
        node_ref = self

        _node_rl_lock = threading.Lock()
        _node_rl_buckets: dict = {}
        _node_strikes: dict = {}
        _node_jail_until: dict = {}
        _node_conn_sem = threading.BoundedSemaphore(256)
        _node_ip_conns: dict = {}
        _NODE_MAX_CONNS_PER_IP = 4

        def _safe_qs_int(qs_map: dict, key: str, default: int, min_val: int = 0, max_val: int = 1000000, alt_key: str = "") -> int:
            raw_vals = qs_map.get(key) or (qs_map.get(alt_key) if alt_key else None)
            if not raw_vals:
                return default
            try:
                val = int(str(raw_vals[0]).strip())
            except (ValueError, TypeError):
                return default
            return max(min_val, min(max_val, val))

        def _node_is_jailed(ip: str) -> float:
            now = time.time()
            with _node_rl_lock:
                until = _node_jail_until.get(ip, 0.0)
                if until > now:
                    return until - now
                if until:
                    _node_jail_until.pop(ip, None)
                return 0.0

        def _node_record_strike(ip: str):
            if ip in ("127.0.0.1", "::1", "localhost"):
                return
            now = time.time()
            with _node_rl_lock:
                if len(_node_strikes) > 4096:
                    _node_strikes.clear()
                arr = _node_strikes.get(ip)
                if arr is None:
                    arr = []
                    _node_strikes[ip] = arr
                cutoff = now - 60.0
                while arr and arr[0] < cutoff:
                    arr.pop(0)
                arr.append(now)
                if len(arr) >= 8:
                    _node_jail_until[ip] = now + 600.0  # 10-minute adaptive auto-jail
                    arr.clear()

        def _node_check_rate_limit(bucket_key: str, limit: int, window_s: int = 60) -> bool:
            now = time.time()
            with _node_rl_lock:
                if len(_node_rl_buckets) > 4096:
                    cutoff_clean = now - 300
                    for k in [k for k, v in _node_rl_buckets.items() if not v or v[-1] < cutoff_clean]:
                        _node_rl_buckets.pop(k, None)
                    if len(_node_rl_buckets) > 4096:
                        for k in list(_node_rl_buckets.keys())[:1024]:
                            _node_rl_buckets.pop(k, None)
                dq = _node_rl_buckets.get(bucket_key)
                if dq is None:
                    dq = []
                    _node_rl_buckets[bucket_key] = dq
                cutoff = now - window_s
                while dq and dq[0] < cutoff:
                    dq.pop(0)
                if len(dq) >= limit:
                    return False
                dq.append(now)
                return True

        class DecentralizedNodeHandler(BaseHTTPRequestHandler):
            timeout = 5.0  # Slowloris DoS protection

            def setup(self):
                super().setup()
                try:
                    self.request.settimeout(5.0)
                except Exception:
                    pass

            def handle(self):
                ip = self._client_ip()
                is_loopback = ip in ("127.0.0.1", "::1", "localhost")
                if not is_loopback:
                    with _node_rl_lock:
                        cur_ip_c = _node_ip_conns.get(ip, 0)
                        if cur_ip_c >= _NODE_MAX_CONNS_PER_IP:
                            try:
                                self.request.sendall(b"HTTP/1.1 429 Too Many Requests\r\nContent-Length: 23\r\nConnection: close\r\n\r\nPer-IP connection limit")
                            except Exception:
                                pass
                            return
                        _node_ip_conns[ip] = cur_ip_c + 1
                if not _node_conn_sem.acquire(blocking=False):
                    if not is_loopback:
                        with _node_rl_lock:
                            rem = _node_ip_conns.get(ip, 1) - 1
                            if rem <= 0:
                                _node_ip_conns.pop(ip, None)
                            else:
                                _node_ip_conns[ip] = rem
                    try:
                        self.request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 19\r\nConnection: close\r\n\r\nServer busy (limit)")
                    except Exception:
                        pass
                    return
                try:
                    super().handle()
                except (TimeoutError, socket.timeout, ConnectionResetError, BrokenPipeError):
                    return
                finally:
                    _node_conn_sem.release()
                    if not is_loopback:
                        with _node_rl_lock:
                            rem = _node_ip_conns.get(ip, 1) - 1
                            if rem <= 0:
                                _node_ip_conns.pop(ip, None)
                            else:
                                _node_ip_conns[ip] = rem

            def _client_ip(self) -> str:
                try:
                    return str(self.client_address[0] or "127.0.0.1")[:64]
                except Exception:
                    return "127.0.0.1"

            def log_message(self, _format, *_args):
                return  # Keep terminal dashboard clean

            def _verify_host_header(self) -> bool:
                # LT-03 Fix: Strict Host validation against DNS Rebinding attacks (IPv4 & bracketed IPv6 safe)
                if getattr(node_ref, "server_mode", False):
                    return True
                raw_hdr = (self.headers.get("Host", "") or "").strip()
                try:
                    parsed_host = (urllib.parse.urlsplit(f"//{raw_hdr}").hostname or "").strip().lower()
                except Exception:
                    parsed_host = raw_hdr.split(":")[0].strip().lower()
                allowed_hosts = {"127.0.0.1", "localhost", "0.0.0.0", "::1"}
                return parsed_host in allowed_hosts

            def _verify_origin_header(self) -> bool:
                # LT-03 Fix: Strict Origin & CSRF guard against cross-origin RPC executions from arbitrary sites (evil.com)
                if getattr(node_ref, "server_mode", False):
                    return True
                origin = (self.headers.get("Origin", "") or "").strip()
                if not origin:
                    fetch_site = (self.headers.get("Sec-Fetch-Site", "") or "").strip().lower()
                    if fetch_site == "cross-site":
                        return False
                    return True
                is_local = bool(re.match(r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$", origin, re.I))
                is_trusted = origin in (
                    "https://locktrace.space",
                    "https://www.locktrace.space",
                    "https://bloctag.space",
                    "https://www.bloctag.space",
                    "https://spectacular-brioche-aafb73.netlify.app",
                )
                return is_local or is_trusted

            def _safe_header(self, val: str) -> str:
                # HTTP Response Splitting Guard (CWE-113): Strip CR/LF and control characters
                clean = str(val or "").replace("\r", "").replace("\n", "")
                return re.sub(r"[\x00-\x1f\x7f-\x9f]+", "", clean).strip()

            def _send_clean_header(self, name: str, value: str):
                clean_name = str(name or "").replace("\r", "").replace("\n", "").strip()
                clean_value = str(value or "").replace("\r", "").replace("\n", "").strip()
                if clean_name and clean_value:
                    self.send_header(clean_name, clean_value)

            def _add_security_and_cors_headers(self):
                self._send_clean_header("X-Powered-By", f"LockTrace-Decentralized-Node/{VERSION}")
                self._send_clean_header("X-Content-Type-Options", "nosniff")
                self._send_clean_header("X-Frame-Options", "SAMEORIGIN")
                self._send_clean_header("X-XSS-Protection", "1; mode=block")
                self._send_clean_header("Referrer-Policy", "strict-origin-when-cross-origin")
                # HTTP Response Splitting Guard (CWE-113): Use exact constant strings from whitelist
                raw_origin = (self.headers.get("Origin", "") or "").strip().lower()
                ALLOWED_ORIGIN_MAP = {
                    "https://locktrace.space": "https://locktrace.space",
                    "https://www.locktrace.space": "https://www.locktrace.space",
                    "https://bloctag.space": "https://bloctag.space",
                    "https://www.bloctag.space": "https://www.bloctag.space",
                    "https://spectacular-brioche-aafb73.netlify.app": "https://spectacular-brioche-aafb73.netlify.app",
                    "http://127.0.0.1:5000": "http://127.0.0.1:5000",
                    "http://localhost:5000": "http://localhost:5000",
                    "http://127.0.0.1:3000": "http://127.0.0.1:3000",
                    "http://localhost:3000": "http://localhost:3000",
                    "http://127.0.0.1:5050": "http://127.0.0.1:5050",
                    "http://localhost:5050": "http://localhost:5050",
                    "http://127.0.0.1": "http://127.0.0.1",
                    "http://localhost": "http://localhost",
                }
                matched_origin = ALLOWED_ORIGIN_MAP.get(raw_origin)
                if matched_origin:
                    self._send_clean_header("Access-Control-Allow-Origin", matched_origin)
                    self._send_clean_header("Access-Control-Allow-Credentials", "true")
                    self._send_clean_header("Vary", "Origin")
                elif getattr(node_ref, "server_mode", False):
                    self._send_clean_header("Access-Control-Allow-Origin", "*")
                self._send_clean_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self._send_clean_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key, ngrok-skip-browser-warning")

            def _send_json(self, code: int, payload: dict):
                if "timestamp" not in payload:
                    payload["timestamp"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self._send_clean_header("Content-Type", "application/json; charset=utf-8")
                self._send_clean_header("Content-Length", str(len(raw)))
                self._add_security_and_cors_headers()
                self.end_headers()
                self.wfile.write(raw)

            def _send_bytes(self, code: int, body: bytes, content_type: str, extra_headers: dict = None):
                self.send_response(code)
                self._send_clean_header("Content-Type", content_type)
                self._send_clean_header("Content-Length", str(len(body)))
                self._add_security_and_cors_headers()
                if extra_headers:
                    for k, v in extra_headers.items():
                        self._send_clean_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                if not self._verify_host_header():
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden: Host header mismatch (DNS Rebinding Guard)")
                    return
                if not self._verify_origin_header():
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden: Origin not allowed (LT-03 CORS Guard)")
                    return
                self.send_response(204)
                self._add_security_and_cors_headers()
                self.end_headers()

            def _serve_verified_web_shell(self):
                check = node_ref.verify_frontend_integrity(allow_bootstrap=False)
                if not check.get("verified"):
                    print(f"\n{TAMPER_WARNING_TEXT}\n")
                    lock_html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Security Lock - LockTrace Node</title>
                    <style>body{{background:#131315;color:#ffb4ab;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:24px;}}
                    .card{{max-width:640px;background:#1f1f21;border:2px solid #93000a;border-radius:18px;padding:32px;box-shadow:0 20px 60px rgba(0,0,0,0.7);}}
                    code{{display:block;background:#0e0e10;color:#e5e1e4;padding:12px;border-radius:8px;margin-top:14px;word-break:break-all;font-size:12px;line-height:1.6;}}</style></head>
                    <body><div class="card"><h2>{TAMPER_WARNING_TEXT}</h2>
                    <p style="color:#e5e1e4;line-height:1.6;">Your node verified the local <strong>frontend/index.html</strong> SHA-256 checksum and official ECDSA release signature, and <strong>detected unauthorized modifications</strong>. To protect your wallet private keys, running this interface was blocked.</p>
                    <code>Expected SHA-256 : {check.get('expected_index_sha256', 'Signature Invalid / Missing')}<br>Actual SHA-256   : {check.get('actual_index_sha256', 'Unknown')}<br>Release Authority : {RELEASE_AUTHORITY_ADDRESS}</code></div></body></html>""".encode("utf-8")
                    self._send_bytes(403, lock_html, "text/html; charset=utf-8")
                    return

                manifest = check["manifest"]
                node_csp = "default-src 'self'; script-src 'self' 'sha256-7Y0FXjBlQBnY5pgr4BhC85NvMGF0mfQpxm64kJoPJ7I=' 'sha256-I7zjeCcUc1iTCL8ukxNaTdiuhSXqKxLNntrYbsweb88='; script-src-attr 'none'; connect-src 'self' https://bloctag.space https://www.bloctag.space https://locktrace.space https://www.locktrace.space https://mainnet.base.org https://base-rpc.publicnode.com https://basescan.org https://*.api.cx.metamask.io wss://*.api.cx.metamask.io https://api.coinbase.com https://api.geckoterminal.com https://api.dexscreener.com http://127.0.0.1:* http://localhost:*; style-src 'self' 'unsafe-inline' https:; img-src 'self' data: https: blob:; font-src 'self' https: data:; frame-src 'self' https://dexscreener.com https://*.dexscreener.com https://www.geckoterminal.com https://geckoterminal.com; object-src 'none'; frame-ancestors 'self'; form-action 'self'; base-uri 'self';"
                self._send_bytes(
                    200,
                    check["index_bytes"],
                    "text/html; charset=utf-8",
                    extra_headers={
                        "Content-Security-Policy": node_csp,
                        "X-Frontend-SHA256": check["actual_index_sha256"],
                        "X-Frontend-IPFS-CID": manifest.get("ipfs_cid_v1", ""),
                        "X-Frontend-Signature": manifest.get("signature", ""),
                    },
                )

            def do_GET(self):
                if not self._verify_host_header():
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden: Host header mismatch (DNS Rebinding Guard)")
                    return
                cip = self._client_ip()
                jail_rem = _node_is_jailed(cip)
                if jail_rem > 0:
                    self._send_json(429, {"success": False, "message": f"IP temporarily jailed for {int(jail_rem)}s due to repeated abuse."})
                    return
                if not _node_check_rate_limit(f"get:{cip}", limit=120, window_s=60):
                    _node_record_strike(cip)
                    self._send_json(429, {"success": False, "message": "Node GET rate limit exceeded (120/min)."})
                    return
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                qs = urllib.parse.parse_qs(parsed.query)

                # ── A. P2P Protocol Endpoints ─────────────────────────────
                if path == "/p2p/status":
                    with node_ref.chain_lock:
                        tip_idx = max(node_ref.chain_by_index.keys()) if node_ref.chain_by_index else -1
                        tip_hash = node_ref.chain_by_index[tip_idx]["hash"] if tip_idx >= 0 else ""
                    self._send_json(200, {
                        "success": True,
                        "node_id": node_ref.node_id,
                        "name": node_ref.name,
                        "version": VERSION,
                        "miner_address": node_ref.wallet_address,
                        "local_height": node_ref.local_height,
                        "tip_hash": tip_hash,
                        "hashrate_hs": node_ref.last_hashrate_hs,
                        "frontend_verified": node_ref.frontend_verified,
                        "peers_known": len(node_ref.known_peers),
                    })
                    return

                if path == "/p2p/peers":
                    self._send_json(200, {"success": True, "peers": list(node_ref.known_peers.values())})
                    return

                if path == "/p2p/blocks":
                    start = _safe_qs_int(qs, "start", 0, 0, 10_000_000)
                    limit = _safe_qs_int(qs, "limit", 50, 1, 100)
                    with node_ref.chain_lock:
                        blocks = [
                            node_ref.chain_by_index[i]
                            for i in range(start, start + limit)
                            if i in node_ref.chain_by_index
                        ]
                    self._send_json(200, {"success": True, "blocks": blocks, "local_height": node_ref.local_height})
                    return

                photo_id = path[len("/api/v1/photos/"):] if path.startswith("/api/v1/photos/") else ""
                if re.fullmatch(r"[0-9a-f]{64}", photo_id):
                    stored = node_ref.read_photo(photo_id)
                    local_only = "1" in (qs.get("local") or [])
                    if stored is None:
                        if not _node_check_rate_limit(f"photo_get:{cip}", limit=60, window_s=60):
                            self._send_json(429, {"success": False, "message": "Too many photo requests."})
                            return
                        if local_only or not node_ref.has_photo_ref(photo_id):
                            self._send_json(404, {"success": False, "message": "Photo not found on this node."})
                            return
                    photo = stored or node_ref.fetch_photo(photo_id)
                    kind = _photo_content_type(photo)
                    if not kind:
                        self._send_json(404, {"success": False, "message": "Photo not found on this node."})
                        return
                    self._send_bytes(200, photo, kind, {
                        "Cache-Control": "public, max-age=31536000, immutable" if stored else "no-store",
                    })
                    return

                # ── B. Decentralized Web RPC (/api/v1/*) ──────────────────
                if path == "/api/v1/notifications/vapid-key":
                    up_vapid = node_ref.request("/api/v1/notifications/vapid-key", timeout=3.5)
                    if up_vapid:
                        self._send_json(200, up_vapid)
                        return
                    self._send_json(503, {"success": False, "message": "VAPID key unavailable from upstream node."})
                    return

                if path == "/api/v1/health":
                    check = node_ref.verify_frontend_integrity(allow_bootstrap=False)
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "status": "healthy",
                            "version": VERSION,
                            "network": "mainnet",
                            "node_id": node_ref.node_id,
                            "storage_engine": "archival-p2p-json",
                            "consensus": "pow-v2-merkle-quorum",
                            "merkle_enabled": True,
                            "non_custodial_signing": True,
                            "multi_node_p2p": True,
                            "frontend_verified": bool(check.get("verified")),
                            "frontend_sha256": check.get("actual_index_sha256", ""),
                            "chain_valid": node_ref.integrity_ok,
                        },
                    })
                    return

                if path == "/api/v1/frontend/integrity":
                    check = node_ref.verify_frontend_integrity(allow_bootstrap=False)
                    onchain = node_ref.get_onchain_frontend_anchor()
                    manifest = check.get("manifest") or onchain or {}
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "verified": bool(check.get("verified")),
                            "version": manifest.get("version", VERSION),
                            "released_at": manifest.get("released_at", ""),
                            "authority_address": RELEASE_AUTHORITY_ADDRESS,
                            "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
                            "index_html_sha256": check.get("actual_index_sha256") or manifest.get("index_html_sha256", ""),
                            "expected_index_sha256": manifest.get("index_html_sha256", ""),
                            "sw_js_sha256": check.get("actual_sw_sha256") or manifest.get("sw_js_sha256", ""),
                            "ipfs_cid_v1": manifest.get("ipfs_cid_v1", ""),
                            "signature": manifest.get("signature", ""),
                            "onchain_anchor": onchain or None,
                            "warning": None if check.get("verified") else check.get("reason"),
                        },
                    })
                    return

                if path == "/api/v1/stats":
                    up_stats = node_ref.request("/api/v1/stats", timeout=2.5)
                    if up_stats.get("success"):
                        self._send_json(200, up_stats)
                        return
                    self._send_json(200, {"success": True, "data": node_ref.local_stats()})
                    return

                if path == "/api/v1/trade/config":
                    self._send_json(200, {"success": True, "data": {"bct_price_usd": 0.01, "symbol": "BCT"}})
                    return

                if path == "/api/v1/nodes":
                    up_nodes = node_ref.request("/api/v1/nodes", timeout=2.5)
                    if up_nodes.get("success"):
                        nodes_list = up_nodes.get("data", {}).get("nodes", [])
                        for n in nodes_list:
                            if n.get("node_id") == node_ref.node_id or n.get("endpoint") == node_ref._endpoint_url():
                                if "(This Node)" not in n.get("name", ""):
                                    n["name"] = f"{n.get('name', 'Validator')} (This Node)"
                        self._send_json(200, up_nodes)
                        return
                    self_entry = {
                        "node_id": node_ref.node_id,
                        "name": f"{node_ref.name} (This Node)",
                        "endpoint": node_ref._endpoint_url(),
                        "role": node_ref.role,
                        "location": node_ref.location,
                        "status": "online",
                        "version": VERSION,
                        "block_height": node_ref.local_height,
                        "blocks_mined": node_ref.blocks_mined,
                        "blocks_attested": node_ref.blocks_attested,
                        "hashrate_hs": node_ref.last_hashrate_hs,
                        "verified_ecdsa": True,
                        "is_genesis": False,
                    }
                    peer_list = [self_entry] + list(node_ref.known_peers.values())
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "nodes": peer_list,
                            "online_nodes": len(peer_list),
                            "total_nodes": len(peer_list),
                        },
                    })
                    return

                if path == "/api/v1/peers":
                    self._send_json(200, {"success": True, "data": {"peers": list(node_ref.known_peers.values())}})
                    return

                if path == "/api/v1/chain/range":
                    start = _safe_qs_int(qs, "start", 0, 0, 10_000_000)
                    limit = _safe_qs_int(qs, "limit", 50, 1, 100)
                    with node_ref.chain_lock:
                        blks = [node_ref.chain_by_index[i] for i in range(start, start + limit) if i in node_ref.chain_by_index]
                    self._send_json(200, {
                        "success": True,
                        "data": {"blocks": blks, "total_blocks": node_ref.local_height, "difficulty": 3},
                    })
                    return

                if path.startswith("/api/v1/balance/"):
                    addr = urllib.parse.unquote(path.split("/api/v1/balance/", 1)[1]).strip()
                    if not _is_valid_bct_address(addr):
                        self._send_json(400, {"success": False, "message": "Invalid wallet address format."})
                        return
                    # Proxy upstream first for real-time mempool-aware nonce
                    up_bal = node_ref.request(path, timeout=2.5)
                    if up_bal.get("success"):
                        self._send_json(200, up_bal)
                        return
                    bal, nonce, exists = node_ref.local_calc_balance_and_nonce(addr)
                    bal = max(0.0, float(bal)) if addr not in (TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS) else float(bal)
                    self._send_json(200, {
                        "success": True,
                        "data": {"address": addr, "balance": bal, "nonce": nonce, "exists": exists},
                    })
                    return

                if path == "/api/v1/transactions/latest":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    lim = _safe_qs_int(qs, "limit", 10, 1, 100)
                    page = _safe_qs_int(qs, "page", 1, 1, 100_000)
                    all_txs = []
                    with node_ref.chain_lock:
                        for idx in sorted(node_ref.chain_by_index.keys(), reverse=True):
                            b = node_ref.chain_by_index[idx]
                            for t in reversed(b.get("transactions", [])):
                                t_copy = dict(t)
                                t_copy["block_index"] = b.get("index")
                                all_txs.append(t_copy)
                    total = len(all_txs)
                    total_pages = max(1, (total + lim - 1) // lim)
                    page = min(page, total_pages)
                    start = (page - 1) * lim
                    page_txs = all_txs[start:start + lim]
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "transactions": page_txs,
                            "total": total,
                            "page": page,
                            "limit": lim,
                            "total_pages": total_pages,
                            "has_next": page < total_pages,
                            "has_prev": page > 1,
                        }
                    })
                    return

                if path.startswith("/api/v1/transactions/"):
                    addr = urllib.parse.unquote(path.split("/api/v1/transactions/", 1)[1]).strip()
                    self._send_json(200, {"success": True, "data": {"transactions": node_ref.local_wallet_transactions(addr, 100)}})
                    return

                if path == "/api/v1/blocks/latest":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    lim = _safe_qs_int(qs, "limit", 10, 1, 100, alt_key="count")
                    page = _safe_qs_int(qs, "page", 1, 1, 100_000)
                    with node_ref.chain_lock:
                        all_indices = sorted(node_ref.chain_by_index.keys(), reverse=True)
                        total = len(all_indices)
                        total_pages = max(1, (total + lim - 1) // lim)
                        page = min(page, total_pages)
                        start = (page - 1) * lim
                        page_indices = all_indices[start:start + lim]
                        page_blocks = [node_ref.chain_by_index[i] for i in page_indices]
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "blocks": page_blocks,
                            "total": total,
                            "page": page,
                            "limit": lim,
                            "total_pages": total_pages,
                            "has_next": page < total_pages,
                            "has_prev": page > 1,
                        }
                    })
                    return

                if path.startswith("/api/v1/explorer/merkle-proof/"):
                    tx_h = urllib.parse.unquote(path.split("/api/v1/explorer/merkle-proof/", 1)[1]).strip()
                    mp = node_ref.local_merkle_proof(tx_h)
                    if mp:
                        self._send_json(200, {"success": True, "data": mp})
                    else:
                        self._send_json(404, {"success": False, "message": "Transaction Merkle proof not found."})
                    return

                if path.startswith("/api/v1/explorer/block/"):
                    q = urllib.parse.unquote(path.split("/api/v1/explorer/block/", 1)[1]).strip()
                    found = None
                    with node_ref.chain_lock:
                        if q.isdigit() and int(q) in node_ref.chain_by_index:
                            found = node_ref.chain_by_index[int(q)]
                        else:
                            ql = q.lower()
                            for b in node_ref.chain_by_index.values():
                                if str(b.get("hash", "")).lower() == ql:
                                    found = b
                                    break
                    if found:
                        self._send_json(200, {"success": True, "data": found})
                    else:
                        self._send_json(404, {"success": False, "message": "Block not found."})
                    return

                if path == "/api/v1/explorer/search":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    q = (qs.get("q", [""])[0] or "").strip()
                    with node_ref.chain_lock:
                        if q.isdigit() and int(q) in node_ref.chain_by_index:
                            self._send_json(200, {"success": True, "data": {"type": "block", "result": node_ref.chain_by_index[int(q)]}})
                            return
                        ql = q.lower()
                        for b in node_ref.chain_by_index.values():
                            if str(b.get("hash", "")).lower() == ql:
                                self._send_json(200, {"success": True, "data": {"type": "block", "result": b}})
                                return
                            for t in b.get("transactions", []):
                                if str(t.get("tx_hash", "")).lower() == ql:
                                    t_copy = dict(t)
                                    t_copy["block_index"] = b.get("index")
                                    self._send_json(200, {"success": True, "data": {"type": "transaction", "result": t_copy}})
                                    return
                    if _is_valid_bct_address(q):
                        bal, _, _ = node_ref.local_calc_balance_and_nonce(q)
                        hist = node_ref.local_wallet_transactions(q, 50)
                        self._send_json(200, {
                            "success": True,
                            "data": {"type": "address", "result": {"address": q, "balance": bal, "transaction_count": len(hist), "transactions": hist}},
                        })
                        return
                    self._send_json(404, {"success": False, "message": "Record not found."})
                    return

                if path == "/api/v1/explorer/holders":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    lim = _safe_qs_int(qs, "limit", 10, 1, 50)
                    page = _safe_qs_int(qs, "page", 1, 1, 100_000)
                    self._send_json(200, {"success": True, "data": node_ref.local_holders(page, lim)})
                    return

                if path == "/api/v1/space/feed":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    lim = _safe_qs_int(qs, "limit", 50, 1, 100)
                    posts_map = node_ref.local_space_posts()
                    ordered = sorted(posts_map.values(), key=lambda x: float(x.get("timestamp", 0)), reverse=True)[:lim]
                    self._send_json(200, {"success": True, "data": {"posts": ordered}})
                    return

                if path == "/api/v1/space/trending_tags":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    posts_map = node_ref.local_space_posts()
                    tag_counts = {}
                    for p in posts_map.values():
                        raw = p.get("content", "")
                        for h in re.findall(r"#([a-zA-Z0-9_ğüşıöçĞÜŞİÖÇ\-]+)", raw):
                            tag_counts[f"#{h}"] = tag_counts.get(f"#{h}", 0) + 1
                        for c in re.findall(r"\$([a-zA-Z0-9_]{2,10})\b", raw):
                            tag_counts[f"${c.upper()}"] = tag_counts.get(f"${c.upper()}", 0) + 1
                    sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:15]
                    self._send_json(200, {"success": True, "data": {"tags": [{"tag": t[0], "count": t[1], "type": "cashtag" if t[0].startswith("$") else "hashtag"} for t in sorted_tags]}})
                    return

                if path == "/api/v1/space/suggested-voices":
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    lim = _safe_qs_int(qs, "limit", 5, 1, 20)
                    posts_map = node_ref.local_space_posts()
                    authors = {p.get("author") for p in posts_map.values() if p.get("author")}
                    bns_map, _ = node_ref.local_bns_state()
                    voices = []
                    for a in authors:
                        if a and a != TREASURY_ADDRESS:
                            bns = next((k for k, v in bns_map.items() if v.get("owner") == a), "")
                            voices.append({
                                "address": a,
                                "bns_name": bns,
                                "display_name": f"@{bns}" if bns else f"{a[:6]}...{a[-4:]}",
                                "bio": f"@{bns} • Core Voice" if bns else "BCT Active Creator",
                                "followers_count": 0,
                                "is_following": False,
                                "posts_count": sum(1 for p in posts_map.values() if p.get("author") == a)
                            })
                    self._send_json(200, {"success": True, "data": {"voices": voices[:lim]}})
                    return

                if path.startswith("/api/v1/space/post/"):
                    upstream = node_ref.request(path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    pid = urllib.parse.unquote(path.split("/api/v1/space/post/", 1)[1]).strip()
                    posts_map = node_ref.local_space_posts()
                    if pid in posts_map:
                        self._send_json(200, {"success": True, "data": posts_map[pid]})
                    else:
                        self._send_json(404, {"success": False, "message": "Post not found."})
                    return

                # ── BNS & Profile Endpoints (Proxy to seed + offline fallback) ──
                if path.startswith("/api/v1/bns/lookup/"):
                    q = urllib.parse.unquote(path.split("/api/v1/bns/lookup/", 1)[1]).strip()
                    upstream = node_ref.request(path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    rec = node_ref.local_bns_lookup(q)
                    if rec:
                        self._send_json(200, {"success": True, "data": rec})
                    else:
                        self._send_json(404, {"success": False, "message": f"BNS record not found: '{q}'"})
                    return

                if path.startswith("/api/v1/profile/"):
                    upstream = node_ref.request(path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    q = urllib.parse.unquote(path.split("/api/v1/profile/", 1)[1]).strip()
                    addr = q
                    bns_info = node_ref.local_bns_lookup(q)
                    if bns_info and bns_info.get("owner"):
                        addr = bns_info["owner"]
                    bal, nonce, _ = node_ref.local_calc_balance_and_nonce(addr)
                    rev_info = node_ref.local_bns_lookup(addr) or {}
                    posts_map = node_ref.local_space_posts()
                    user_posts = [p for p in posts_map.values() if p.get("author") == addr]
                    self._send_json(200, {
                        "success": True,
                        "data": {
                            "address": addr,
                            "balance": bal,
                            "nonce": nonce,
                            "primary_name": rev_info.get("primary_name", ""),
                            "owned_names": rev_info.get("owned_names", []),
                            "followers": [],
                            "following": [],
                            "followers_count": 0,
                            "following_count": 0,
                            "posts_count": len(user_posts),
                            "posts": sorted(user_posts, key=lambda x: float(x.get("timestamp", 0)), reverse=True)[:25]
                        }
                    })
                    return

                if path == "/api/v1/bns/names":
                    upstream = node_ref.request(path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else ""), method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    records, _ = node_ref.local_bns_state()
                    self._send_json(200, {"success": True, "data": {"names": list(records.values()), "total": len(records)}})
                    return

                if path.startswith("/api/v1/bns/available/"):
                    q = urllib.parse.unquote(path.split("/api/v1/bns/available/", 1)[1]).strip().lower()
                    upstream = node_ref.request(path, method="GET", timeout=3.5)
                    if upstream and upstream.get("success"):
                        self._send_json(200, upstream)
                        return
                    records, _ = node_ref.local_bns_state()
                    clean = q if q.endswith(".bct") else f"{q}.bct"
                    is_avail = clean not in records
                    self._send_json(200, {"success": True, "data": {"name": clean, "available": is_avail}})
                    return

                # Upstream transparent proxy for any unhandled /api/v1/* GET route (strictly rate-limited against IP-jail amplification)
                if path.startswith("/api/v1/"):
                    if not _is_safe_api_proxy_path(path):
                        self._send_json(400, {"success": False, "message": "Invalid API path."})
                        return
                    if not _node_check_rate_limit(f"proxy_get:{self._client_ip()}", limit=30, window_s=60):
                        self._send_json(429, {"success": False, "message": "Upstream proxy rate limit exceeded (30/min)."})
                        return
                    full_path = path + (("?" + urllib.parse.urlencode(qs, doseq=True)) if qs else "")
                    upstream = node_ref.request(full_path, method="GET", timeout=4.0)
                    if upstream and not upstream.get("_offline") and upstream.get("success") is not None:
                        code = int(upstream.get("_http_code", 200)) if upstream.get("_http_code") else 200
                        self._send_json(code, upstream)
                        return

                # ── C. Verified Web Frontend Static Routes ────────────────
                if not node_ref.enable_web:
                    self._send_json(404, {"success": False, "message": "Web UI disabled (--no-web active)."})
                    return

                if path in ("/", "/index.html"):
                    self._serve_verified_web_shell()
                    return

                if path == "/node_runner.py":
                    with open(os.path.abspath(__file__), "rb") as nf:
                        self._send_bytes(200, nf.read(), "text/x-python; charset=utf-8")
                    return

                # Serve static PWA assets safely from frontend_dir (canonical realpath prevents /./index.html & /./sw.js bypasses)
                rel = path.lstrip("/")
                safe_base = os.path.realpath(node_ref.frontend_dir)
                candidate_file = os.path.realpath(os.path.join(safe_base, rel))
                if candidate_file.startswith(safe_base + os.sep) and os.path.isfile(candidate_file):
                    canonical_rel = os.path.relpath(candidate_file, safe_base).replace("\\", "/").lower()
                    if canonical_rel == "index.html":
                        self._serve_verified_web_shell()
                        return
                    if canonical_rel == "sw.js":
                        check = node_ref.verify_frontend_integrity(allow_bootstrap=False)
                        if not check.get("verified"):
                            self._send_bytes(403, b"// Blocked by LockTrace SHA-256 Guard", "application/javascript")
                            return
                    STATIC_MIME_MAP = {
                        ".js": "application/javascript; charset=utf-8",
                        ".json": "application/json; charset=utf-8",
                        ".svg": "image/svg+xml",
                        ".png": "image/png",
                        ".jpg": "image/jpeg",
                        ".jpeg": "image/jpeg",
                        ".ico": "image/x-icon",
                        ".html": "text/html; charset=utf-8",
                        ".css": "text/css; charset=utf-8",
                        ".txt": "text/plain; charset=utf-8",
                    }
                    ext = os.path.splitext(candidate_file)[1].lower()
                    ctype = STATIC_MIME_MAP.get(ext, "application/octet-stream")
                    with open(candidate_file, "rb") as sf:
                        self._send_bytes(200, sf.read(), ctype)
                    return

                # SPA Fallback -> Verified Web Shell
                if not path.startswith("/api/") and not path.startswith("/p2p/"):
                    self._serve_verified_web_shell()
                    return

                self._send_json(404, {"success": False, "message": "Endpoint not found."})

            def do_POST(self):
                if not self._verify_host_header():
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden: Host header mismatch (DNS Rebinding Guard)")
                    return
                if not self._verify_origin_header():
                    self.send_response(403)
                    self.end_headers()
                    self.wfile.write(b"Forbidden: Cross-Origin RPC execution rejected (LT-03 CSRF/Origin Guard)")
                    return
                cip = self._client_ip()
                jail_rem = _node_is_jailed(cip)
                if jail_rem > 0:
                    self._send_json(429, {"success": False, "message": f"IP temporarily jailed for {int(jail_rem)}s due to repeated abuse."})
                    return
                if not _node_check_rate_limit(f"post:{cip}", limit=40, window_s=60):
                    _node_record_strike(cip)
                    self._send_json(429, {"success": False, "message": "Node POST rate limit exceeded (40/min)."})
                    return
                parsed = urllib.parse.urlparse(self.path)
                path = parsed.path
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except (ValueError, TypeError):
                    _node_record_strike(cip)
                    self._send_json(400, {"success": False, "message": "Invalid Content-Length header"})
                    return
                # LT-05 Fix: Enforce strict 512 KB payload limit (DoS & Memory Exhaustion Guard)
                if length < 0 or length > 524_288:
                    _node_record_strike(cip)
                    self._send_json(400, {"success": False, "message": "Payload exceeds strict 512 KB limit"})
                    return
                form_type = str(self.headers.get("Content-Type", ""))
                if path == "/api/v1/photos" and re.fullmatch(r"multipart/form-data; boundary=[A-Za-z0-9'()+_,./:=?-]{1,70}", form_type):
                    # The photo check runs on the seed node; this node only passes the signed upload on.
                    answer = node_ref.request(path, method="POST", timeout=40.0, raw_body=self.rfile.read(length), content_type=form_type)
                    if not isinstance(answer, dict):
                        self._send_json(502, {"success": False, "message": "Invalid upstream response from seed node."})
                        return
                    status = 200 if answer.get("success") else (502 if answer.get("_offline") else int(answer.get("_http_code", 400)))
                    clean = {k: v for k, v in answer.items() if not str(k).startswith("_")}
                    self._send_json(status, clean)
                    return
                try:
                    payload = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                except Exception:
                    self._send_json(400, {"success": False, "message": "Invalid JSON"})
                    return
                if not isinstance(payload, dict):
                    self._send_json(400, {"success": False, "message": "JSON payload must be an object"})
                    return

                if path == "/p2p/gossip/block":
                    blk = payload.get("block") or {}
                    # LT-05 Fix: Header-First Pre-PoW Validation before heavy processing
                    if not isinstance(blk, dict) or "hash" not in blk or "index" not in blk or "nonce" not in blk:
                        self._send_json(400, {"success": False, "message": "Malformed block payload"})
                        return
                    accepted = node_ref.ingest_gossiped_block(blk)
                    self._send_json(200 if accepted else 400, {"success": accepted})
                    return

                if path == "/p2p/gossip/compact_block":
                    compact_data = payload.get("compact_block") or {}
                    accepted = node_ref.ingest_compact_block(compact_data)
                    self._send_json(200 if accepted else 400, {"success": accepted})
                    return

                if path.startswith("/api/v1/"):
                    if not _is_safe_api_proxy_path(path):
                        self._send_json(400, {"success": False, "message": "Invalid API path."})
                        return
                    code, resp = node_ref.handle_decentralized_write(path, payload)
                    self._send_json(code, resp)
                    return

                self._send_json(404, {"success": False, "message": "Unknown POST route"})

        for candidate_port in [self.port, 0]:
            try:
                srv = ThreadingHTTPServer((self.host, candidate_port), DecentralizedNodeHandler)
                srv.daemon_threads = True
                srv.allow_reuse_address = True
                self.port = srv.server_address[1]
                self._p2p_server = srv
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                return
            except OSError:
                continue

    def stop(self):
        self._running = False
        if self._p2p_server:
            try:
                self._p2p_server.shutdown()
                self._p2p_server.server_close()
            except Exception:
                pass

    # ── On-chain photos: stored next to the chain, checked by hash ─
    _photos_scanned = -1     # highest block whose photos were looked up
    _photos_missing = None   # ids still to download, oldest first

    def _photo_path(self, media_id: str) -> str:
        return os.path.join(self.data_dir, "photos", media_id[:2], media_id)

    def read_photo(self, media_id: str):
        """A stored photo, or None. A damaged file is removed so that it is downloaded again."""
        path = self._photo_path(media_id)
        try:
            with open(path, "rb") as f:
                data = f.read(CR_PHOTO_MAX_BYTES + 1)
        except OSError:
            return None
        if hashlib.sha256(data).hexdigest() == media_id:
            return data
        try:
            os.remove(path)
        except OSError:
            pass
        return None

    def has_photo_ref(self, media_id: str) -> bool:
        """True if media_id is referenced by a confirmed space_photo transaction in the local chain."""
        with self.chain_lock:
            blocks = list((getattr(self, "chain_by_index", None) or {}).values())
        return any(isinstance(blk, dict) and media_id in self._photo_refs(blk) for blk in blocks)

    def fetch_photo(self, media_id: str):
        """Downloads a photo from the seed or from peers. Only bytes with the right hash are accepted."""
        peers = [str(p.get("endpoint", "")).rstrip("/") for p in list(self.known_peers.values())[:5]]
        for base in [""] + [ep for ep in peers if ep]:
            data = self.request(f"/api/v1/photos/{media_id}?local=1", base_url=base, timeout=8.0, binary=True)
            if data and hashlib.sha256(data).hexdigest() == media_id:
                return data
        return None

    def _store_photo(self, media_id: str, data: bytes) -> bool:
        path = self._photo_path(media_id)
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            return True
        except OSError as exc:
            logger.error(f"[PHOTOS] Could not store photo {media_id[:12]}: {exc}")
            return False

    @staticmethod
    def _photo_refs(blk: dict) -> list:
        refs = [cr_photo_media(t.get("extra_data")) for t in blk.get("transactions") or [] if t.get("tx_type") == "space_photo"]
        return [m["id"] for m in refs if m]

    def sync_photos(self, limit: int = 40) -> int:
        """
        Downloads photos of verified blocks that are not stored yet, newest first. Returns how many are missing.
        The limit keeps a new node below the photo limit of the seed (600 per minute, one round every 5 seconds).
        A missing photo does not stop the chain, but this node does not attest a block whose photos it lacks.
        """
        with self.chain_lock:
            tip = max(self.chain_by_index, default=-1)
            start = min(self._photos_scanned, tip) + 1
            refs = [mid for i in range(start, tip + 1) for mid in self._photo_refs(self.chain_by_index.get(i) or {})]
            self._photos_scanned = tip
            self._photos_missing = self._photos_missing or {}
        self._photos_missing.update(dict.fromkeys(m for m in refs if not os.path.exists(self._photo_path(m))))
        for media_id in list(self._photos_missing)[::-1][:limit]:
            data = self.fetch_photo(media_id)
            if data and self._store_photo(media_id, data):
                self._photos_missing.pop(media_id, None)
        return len(self._photos_missing)

    # ── Local Archival Storage & Block Verification ───────────────
    def _load_snapshot_state(self):
        snap_file = os.path.join(self.data_dir, "snapshot_state.json")
        if not os.path.exists(snap_file):
            return
        try:
            with open(snap_file, "r", encoding="utf-8") as f:
                st = json.load(f)
            if isinstance(st, dict) and int(st.get("snapshot_height", 0)) > 0:
                with self.chain_lock:
                    self.snapshot_height = int(st["snapshot_height"])
                    self.snapshot_state_root = str(st.get("snapshot_state_root", ""))
                    self.snapshot_balances = {str(k): int(v) for k, v in (st.get("snapshot_balances") or {}).items()}
                    self.snapshot_nonces = {str(k): int(v) for k, v in (st.get("snapshot_nonces") or {}).items()}
        except Exception:
            pass

    def _persist_snapshot_state(self):
        snap_file = os.path.join(self.data_dir, "snapshot_state.json")
        tmp_file = f"{snap_file}.{os.getpid()}.{threading.get_ident()}.tmp"
        with self._persist_lock:
            with self.chain_lock:
                payload = {
                    "snapshot_height": int(self.snapshot_height),
                    "snapshot_state_root": str(self.snapshot_state_root or ""),
                    "snapshot_balances": dict(self.snapshot_balances),
                    "snapshot_nonces": dict(self.snapshot_nonces),
                }
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(payload, f)
            os.replace(tmp_file, snap_file)

    def _load_local_chain(self):
        self._load_snapshot_state()
        chain_file = os.path.join(self.data_dir, "archival_chain.json")
        if not os.path.exists(chain_file):
            return
        try:
            with open(chain_file, "r", encoding="utf-8") as f:
                blocks = json.load(f)
            if isinstance(blocks, list):
                self._verify_and_store_blocks(blocks, persist=False)
        except Exception:
            pass

    def _persist_local_chain(self, force: bool = False):
        try:
            debounce_sec = max(0.0, float(os.environ.get("BCT_NODE_PERSIST_INTERVAL", "5.0")))
        except (TypeError, ValueError):
            debounce_sec = 5.0
        now = time.time()
        with self._persist_lock:
            last_ts = float(getattr(self, "_last_persist_ts", 0.0) or 0.0)
            if not force and last_ts > 0.0 and (now - last_ts) < debounce_sec:
                self._persist_dirty = True
                return
            chain_file = os.path.join(self.data_dir, "archival_chain.json")
            tmp_file = f"{chain_file}.{os.getpid()}.{threading.get_ident()}.tmp"
            with self.chain_lock:
                ordered = [self.chain_by_index[k] for k in sorted(self.chain_by_index.keys())]
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(ordered, f, separators=(",", ":"))
            os.replace(tmp_file, chain_file)
            self._last_persist_ts = time.time()
            self._persist_dirty = False

    # ---------------- V5 stateful consensus checks (chain-scan based; mirrors core stateful validation) ----------------
    @staticmethod
    def _v3_state_new(partial: bool) -> dict:
        slashed_init = {_normalize_bct_address(a) for a in SLASHED_MALICIOUS_VALIDATORS} if "SLASHED_MALICIOUS_VALIDATORS" in globals() else set()
        return {
            "bns_owner": {}, "offers": {}, "post_owner": {}, "room_owner": {},
            "topic_author": {}, "burned": set(), "photo_reports": {},
            "stakes": {}, "slashed": slashed_init, "partial": partial,
        }

    @staticmethod
    def _v3_apply_state_tx(st: dict, t: dict) -> None:
        if not isinstance(t, dict):
            return
        tt = str(t.get("tx_type", ""))
        ex = t.get("extra_data") if isinstance(t.get("extra_data"), dict) else {}
        snd = cr_norm(str(t.get("sender", "")))
        rec = cr_norm(str(t.get("receiver", "")))
        t_amt_f = cr_parse_amount(t.get("amount", 0.0))
        t_amt_u = cr_units(t_amt_f) if t_amt_f is not None else 0
        if tt == "validator_stake" and snd:
            st["stakes"][snd] = int(st["stakes"].get(snd, 0)) + t_amt_u
        elif tt == "validator_unstake" and rec:
            st["stakes"][rec] = max(0, int(st["stakes"].get(rec, 0)) - t_amt_u)
        elif tt == "validator_slash":
            sv = cr_norm(ex.get("slashed_validator", ""))
            if sv:
                st["slashed"].add(sv)
                st["stakes"][sv] = 0
        for r in (ex.get("escrow_refunds") or []) if isinstance(ex.get("escrow_refunds"), list) else []:
            if isinstance(r, dict) and r.get("offer_id") in st["offers"]:
                st["offers"][r.get("offer_id")]["active"] = False
        key = cr_bns_key(ex.get("name", ""))
        if tt == "bns_register" and key and key not in st["bns_owner"]:
            st["bns_owner"][key] = cr_norm(ex.get("owner") or snd)
        elif tt == "bns_transfer" and key:
            st["bns_owner"][key] = cr_norm(ex.get("to_address", ""))
        elif tt == "bns_buy" and key:
            st["bns_owner"][key] = snd
        elif tt == "bns_accept_offer" and key:
            st["bns_owner"][key] = rec
            if ex.get("offer_id") in st["offers"]:
                st["offers"][ex.get("offer_id")]["active"] = False
        elif tt == "bns_offer" and ex.get("escrowed") and ex.get("offer_id"):
            st["offers"][ex.get("offer_id")] = {
                "bidder": snd, "amount_u": t_amt_u, "name": key, "active": True,
            }
        elif tt in ("bns_cancel_offer", "bns_expire_offer") and ex.get("offer_id") in st["offers"]:
            st["offers"][ex.get("offer_id")]["active"] = False
        elif tt == "photo_report":
            st["photo_reports"].setdefault(str(ex.get("post_id", "")), set()).add(snd)
        elif tt in ("space_post", "space_photo") and ex.get("post_id"):
            if tt == "space_photo":
                st["photo_reports"][str(ex["post_id"])] = set()
            st["post_owner"][str(ex["post_id"])] = cr_norm(ex.get("author") or snd)
        elif tt == "space_royalty_transfer" and ex.get("post_id"):
            st["post_owner"][str(ex["post_id"])] = cr_norm(ex.get("to_address", ""))
        elif tt == "space_royalty_transfer_all":
            for pid in (ex.get("post_ids") or []):
                st["post_owner"][str(pid)] = cr_norm(ex.get("to_address", ""))
        elif tt == "room_create" and ex.get("room_id"):
            st["room_owner"][str(ex["room_id"]).upper()] = cr_norm(ex.get("creator") or snd)
        elif tt == "room_transfer" and ex.get("room_id"):
            st["room_owner"][str(ex["room_id"]).upper()] = cr_norm(ex.get("to_address", ""))
        elif tt == "room_topic" and ex.get("topic_id"):
            st["topic_author"][str(ex["topic_id"])] = cr_norm(ex.get("author") or snd)
        elif tt == "wallet_burn" and snd:
            st["burned"].add(snd)

    def _v3_scan_state(self, upto_idx: int) -> dict:
        st = self._v3_state_new(partial=bool(self.snapshot_height > 0))
        with self.chain_lock:
            for idx in sorted(k for k in self.chain_by_index if k < upto_idx):
                for t in self.chain_by_index[idx].get("transactions", []) or []:
                    self._v3_apply_state_tx(st, t)
        return st

    @staticmethod
    def _v3_check_state_tx(st: dict, t: dict, block_index: int = 0) -> bool:
        tt = str(t.get("tx_type", ""))
        ex = t.get("extra_data") if isinstance(t.get("extra_data"), dict) else {}
        snd = cr_norm(str(t.get("sender", "")))
        rec = cr_norm(str(t.get("receiver", "")))
        partial = bool(st.get("partial"))
        t_amt_parsed = cr_parse_amount(t.get("amount", 0.0))
        if t_amt_parsed is None:
            return False
        amt_u = cr_units(t_amt_parsed)

        if tt == "validator_unstake" and not partial:
            if not rec or rec in st.get("slashed", set()) or rec in st.get("burned", set()) or amt_u <= 0:
                return False
            if int(st.get("stakes", {}).get(rec, 0)) < amt_u:
                return False
        elif tt == "validator_slash" and not partial:
            sv_addr = cr_norm(str(ex.get("slashed_validator", "")))
            if not sv_addr or sv_addr in st.get("slashed", set()) or amt_u <= 0:
                return False
            if amt_u > int(st.get("stakes", {}).get(sv_addr, 0)):
                return False

        def _known(mapping, k):
            return k in mapping

        def _owner_ok(mapping, k, who) -> bool:
            if not _known(mapping, k):
                return partial
            return mapping[k] == who

        def _paid_ok(paid_to, mapping, k) -> bool:
            paid = cr_norm(paid_to or "")
            if not paid or paid == CR_TREASURY:
                return True
            if not _known(mapping, k):
                return partial
            return mapping[k] == paid

        def _offer_ok(oid, bidder, amount_u) -> bool:
            off = st["offers"].get(oid)
            if off is None:
                return partial
            return bool(off["active"]) and off["bidder"] == cr_norm(bidder) and off["amount_u"] == amount_u

        refunds = ex.get("escrow_refunds")
        if refunds is not None:
            if not isinstance(refunds, list):
                return False
            seen = set()
            for r in refunds:
                if not isinstance(r, dict) or not r.get("offer_id") or r.get("offer_id") in seen:
                    return False
                r_amt = cr_parse_amount(r.get("amount", 0.0))
                if r_amt is None:
                    return False
                seen.add(r.get("offer_id"))
                if not _offer_ok(r.get("offer_id"), r.get("bidder", ""), cr_units(r_amt)):
                    return False

        spl_parts = str(ex.get("signed_payload", "") or "").split(":")
        rec_idx = {"bns_transfer": 3, "room_transfer": 3, "space_royalty_transfer": 3, "space_royalty_transfer_all": 2}.get(tt)
        if rec_idx is not None:
            tok = spl_parts[rec_idx].strip() if len(spl_parts) > rec_idx else ""
            if not cr_is_user_addr(tok):
                owner = st["bns_owner"].get(cr_bns_key(tok))
                if owner is None:
                    if not partial:
                        return False
                elif owner != cr_norm(ex.get("to_address", "")):
                    return False

        key = cr_bns_key(ex.get("name", ""))
        if tt == "bns_register":
            if key in st["bns_owner"]:
                return False
        elif tt in ("bns_transfer", "bns_set_price", "bns_set_primary", "bns_accept_offer"):
            if not _owner_ok(st["bns_owner"], key, snd):
                return False
            if tt == "bns_accept_offer" and ex.get("escrowed"):
                if not _offer_ok(ex.get("offer_id"), rec, amt_u):
                    return False
        elif tt == "bns_buy":
            if not _owner_ok(st["bns_owner"], key, rec):
                return False
        elif tt == "bns_offer":
            if _known(st["bns_owner"], key) and st["bns_owner"][key] == snd:
                return False
        elif tt == "bns_cancel_offer":
            if ex.get("escrowed") or ex.get("refund_bidder") or ex.get("refund_amount"):
                ref_amt_p = cr_parse_amount(ex.get("refund_amount", 0.0))
                if ref_amt_p is None or not _offer_ok(ex.get("offer_id"), ex.get("refund_bidder", ""), cr_units(ref_amt_p)):
                    return False
                off = st["offers"].get(ex.get("offer_id"))
                if off is not None and snd not in (off["bidder"], st["bns_owner"].get(off["name"])):
                    return False
        elif tt == "bns_expire_offer":
            if not _offer_ok(ex.get("offer_id"), ex.get("bidder", ""), amt_u):
                return False
        elif tt == "space_post":
            # A reused post id would move the royalties of the existing post to the new author.
            if block_index >= SOCIAL_SPLIT_HEIGHT and (
                not ex.get("post_id") or str(ex["post_id"]) in st["post_owner"] or cr_is_photo_post(ex["post_id"])
            ):
                return False
        elif tt == "space_photo":
            if str(ex.get("post_id", "")) in st["post_owner"]:
                return False
        elif tt == "photo_report":
            pid = str(ex.get("post_id", ""))
            reporters = st["photo_reports"].get(pid)
            if reporters is None:
                return partial
            if snd in reporters or snd == st["post_owner"].get(pid):
                return False
        elif tt in ("space_like", "space_comment"):
            paid_to = ex.get("royalty_recipient") or ex.get("author")
            if block_index >= SOCIAL_SPLIT_HEIGHT:
                p_owner = st["post_owner"].get(str(ex.get("post_id", "")))
                if not cr_royalty_target_ok(paid_to, p_owner, p_owner in st["burned"], partial):
                    return False
            elif not _paid_ok(paid_to, st["post_owner"], str(ex.get("post_id", ""))):
                return False
        elif tt == "space_royalty_transfer":
            if not _owner_ok(st["post_owner"], str(ex.get("post_id", "")), snd):
                return False
        elif tt == "space_royalty_transfer_all":
            for pid in (ex.get("post_ids") or []):
                if _known(st["post_owner"], str(pid)) and st["post_owner"][str(pid)] != snd:
                    return False
        elif tt in ("room_transfer", "room_set_avatar"):
            if not _owner_ok(st["room_owner"], str(ex.get("room_id", "")).upper(), snd):
                return False
        elif tt == "room_topic":
            if not _paid_ok(ex.get("room_creator_royalty_recipient") or ex.get("room_creator"),
                            st["room_owner"], str(ex.get("room_id", "")).upper()):
                return False
        elif tt == "room_reply":
            if not _paid_ok(ex.get("topic_author_royalty_recipient") or ex.get("topic_author"),
                            st["topic_author"], str(ex.get("topic_id", ""))):
                return False
            if not _paid_ok(ex.get("room_creator_royalty_recipient") or ex.get("room_creator"),
                            st["room_owner"], str(ex.get("room_id", "")).upper()):
                return False
        return True

    def _attest_chain_context(self) -> tuple:
        """(network_name, genesis_hash_prefix_16) that bind validator attestations to this chain."""
        net = str(os.environ.get("BCT_NETWORK", "mainnet") or "mainnet").strip().lower() or "mainnet"
        gen = ""
        try:
            with self.chain_lock:
                g = self.chain_by_index.get(0)
            gen = str((g or {}).get("hash", "") or "").lower()
        except Exception:
            gen = ""
        if not gen and net == "mainnet":
            gen = MAINNET_GENESIS_HASH
        return net, gen[:16]

    def _is_intact_historical_block(self, blk: dict, b_idx: int, b_ver: int) -> bool:
        """For a block with a pinned hash: the right parent, and transactions that match its Merkle root."""
        txs = blk.get("transactions")
        with self.chain_lock:
            parent = self.chain_by_index.get(b_idx - 1)
        if not isinstance(txs, list) or not all(isinstance(t, dict) for t in txs):
            return False
        if parent and str(blk.get("previous_hash", "")).lower() != str(parent.get("hash", "")).lower():
            return False
        if b_ver < 2:
            return True  # The hash of a version 1 block covers its transactions.
        try:
            root = compute_merkle_root([calculate_tx_hash_dict(t, include_signature=(b_ver >= 3)) for t in txs])
        except ValueError:
            return False
        return root == str(blk.get("merkle_root", "")).lower()

    def verify_single_block(self, blk: dict, base_difficulty: int = 3, from_gossip: bool = False) -> bool:
        if not isinstance(blk, dict):
            return False
        raw_idx = blk.get("index", -1)
        raw_ver = blk.get("version", 1)
        if isinstance(raw_idx, bool) or isinstance(raw_ver, bool):
            return False
        try:
            b_idx = int(raw_idx)
            b_ver = int(raw_ver)
        except (ValueError, TypeError):
            return False
        b_hash = str(blk.get("hash", "")).lower()
        if b_idx < 0 or not b_hash:
            return False

        # Y4 Hardening: Enforce hardcoded Mainnet Genesis Hash when syncing official mainnet (non-dev)
        if b_idx == 0:
            env_genesis = str(os.environ.get("BCT_GENESIS_HASH", "") or "").strip().lower()
            is_mainnet_seed = (not getattr(self, "dev_mode", False)) and ("locktrace.space" in str(getattr(self, "seed_url", "") or "").lower())
            expected_genesis = env_genesis or (MAINNET_GENESIS_HASH if is_mainnet_seed else "")
            if expected_genesis and b_hash != expected_genesis:
                logger.error(f"[GENESIS_PIN] Rejected forged genesis block {b_hash[:16]} != pinned {expected_genesis[:16]}")
                return False

        is_v3 = b_idx >= V3_CONSENSUS_HEIGHT
        if is_v3 and b_ver < 3:
            return False

        try:
            blk_ts = float(blk.get("timestamp", 0.0))
        except (ValueError, TypeError):
            return False
        if not math.isfinite(blk_ts):
            return False
        if b_idx > 0 and blk_ts > (time.time() + 120.0):
            return False

        miner_addr = _normalize_bct_address(str(blk.get("miner", ""))).lower()
        if b_idx > 789 and miner_addr in SLASHED_MALICIOUS_VALIDATORS:
            return False

        if calculate_block_hash_dict(blk) != b_hash:
            return False
        if HISTORICAL_BLOCKS.get(b_idx) == b_hash:
            return self._is_intact_historical_block(blk, b_idx, b_ver)

        # SEC-02 & v2.21.0 PoW Hardening + v2.30.0 full LWMA step-up enforcement
        is_hardened = b_idx >= POW_HARDENING_HEIGHT
        req_diff = HARDENED_BASE_DIFFICULTY if is_hardened else int(base_difficulty)
        min_floor = HARDENED_MIN_DIFFICULTY if is_hardened else 1
        lwma_floor = HARDENED_MIN_DIFFICULTY if is_hardened else 2
        with self.chain_lock:
            if b_idx > 0 and (b_idx - 1) in self.chain_by_index:
                prev_blk = self.chain_by_index[b_idx - 1]
                if str(blk.get("previous_hash", "")).lower() != str(prev_blk["hash"]).lower():
                    return False
                dt = blk_ts - float(prev_blk.get("timestamp", 0.0))
                if dt <= 0.0:
                    return False
                if b_idx >= 20:
                    recent_blks = [
                        self.chain_by_index[k]
                        for k in range(b_idx - 20, b_idx)
                        if k in self.chain_by_index
                    ]
                    if len(recent_blks) >= 2:
                        # Difficulty is derived from timestamps only (mirrors core compute_lwma_difficulty);
                        # miner-achieved leading zeros must never ratchet the required target.
                        recent_ts = [float(rb.get("timestamp", 0.0)) for rb in recent_blks]
                        t_diffs = [max(0.1, min(recent_ts[k] - recent_ts[k - 1], 120.0)) for k in range(1, len(recent_ts))]
                        w_sum = sum((idx_i + 1) * d for idx_i, d in enumerate(t_diffs))
                        w_tot = sum(idx_i + 1 for idx_i in range(len(t_diffs)))
                        avg_solve = w_sum / max(1.0, w_tot)
                        if is_v3 and avg_solve < 10.0:
                            req_diff = min(MAX_DIFFICULTY, req_diff + 1)
                        elif avg_solve > 36.0 and req_diff > lwma_floor:
                            req_diff = max(lwma_floor, req_diff - 1)
                if dt > 120.0:
                    stall_drop = int((dt - 120.0) // 60.0) + 1
                    req_diff = max(min_floor, req_diff - stall_drop)
            elif b_idx > 0 and self.snapshot_height > 0 and b_idx <= self.snapshot_height:
                req_diff = min_floor

        if b_idx > 0 and not b_hash.startswith("0" * max(min_floor, req_diff)):
            return False

        txs = blk.get("transactions", [])
        if not isinstance(txs, list):
            return False
        if not txs:
            mroot = str(blk.get("merkle_root", "")).lower()
            return mroot in ("", "0" * 64)

        system_tx_types = {
            "genesis", "reward", "mining_reward", "validator_reward",
            "observer_reward", "attestation_reward", "bridge_unlock",
            "validator_unstake", "validator_slash", "frontend_release",
        }
        deprecated_system_types = {"fiat_buy", "treasury_buy", "faucet"}
        reward_total_u = 0
        observer_reward_count = 0
        welcome_count = 0
        welcome_recs = set()
        fee_total_u = 0
        if len(txs) > 5000:
            return False
        computed_tx_hashes = []
        seen_block_sigs = set()
        existing_chain_sigs = set()
        if is_v3:
            with self.chain_lock:
                self._ensure_local_ledger_cache()
                if b_idx > self._ledger_cache_max_idx:
                    existing_chain_sigs = self._ledger_sigs
                else:
                    for cb_idx, cb in self.chain_by_index.items():
                        if cb_idx >= b_idx:
                            continue
                        for ctx in cb.get("transactions", []):
                            cs = str(ctx.get("signature", "") or "").strip().lower()
                            if cs.startswith("0x"):
                                cs = cs[2:]
                            if cs:
                                existing_chain_sigs.add(cs)

        use_sig_merkle = b_ver >= 3
        photo_count = photo_bytes = 0
        for t in txs:
            if not isinstance(t, dict):
                return False
            if str(t.get("tx_type")) in CR_PHOTO_TYPES:
                if not is_v3 or not cr_photo_tx_allowed(
                    t["tx_type"], t.get("extra_data"), t.get("signature"), b_idx, SOCIAL_SPLIT_HEIGHT, PureSecp256k1.verify_sha256
                ):
                    return False
                if t["tx_type"] == "space_photo":
                    media = cr_photo_media(t.get("extra_data"))
                    if media is None:
                        return False
                    photo_count += 1
                    photo_bytes += media["bytes"]
                    if not cr_photo_block_fits(photo_count, photo_bytes):
                        return False
            th = str(t.get("tx_hash", "")).strip().lower()
            if th and calculate_tx_hash_dict(t, include_signature=False) != th:
                return False
            computed_tx_hashes.append(calculate_tx_hash_dict(t, include_signature=use_sig_merkle))

            snd = _normalize_bct_address(str(t.get("sender", ""))).lower()
            rec_canon = _normalize_bct_address(str(t.get("receiver", "")))
            rec = rec_canon.lower()
            ttype = str(t.get("tx_type", "transfer"))
            raw_amt_val = t.get("amount", 0.0)
            raw_fee_val = t.get("fee", 0.0)
            if isinstance(raw_amt_val, bool) or isinstance(raw_fee_val, bool):
                return False
            try:
                raw_amt = float(raw_amt_val)
                raw_fee = float(raw_fee_val)
            except (TypeError, ValueError):
                return False
            if not (math.isfinite(raw_amt) and math.isfinite(raw_fee)):
                return False
            amt_u = _to_units(raw_amt)
            fee_u = _to_units(raw_fee)
            if amt_u < 0 or fee_u < 0:
                return False
            extra = t.get("extra_data") if isinstance(t.get("extra_data"), dict) else {}
            is_sender_pays_tx = (ttype == "transfer" and extra.get("fee_mode") == "sender_pays")
            if not is_sender_pays_tx and fee_u > amt_u:
                return False
            if b_idx >= POW_HARDENING_HEIGHT and ttype in deprecated_system_types:
                return False
            if b_idx >= POW_HARDENING_HEIGHT and ttype == "transfer" and amt_u > _to_units(MAX_TRANSACTION):
                return False
            if b_idx > 0 and ttype == "genesis":
                return False
            if is_v3 and ttype == "attestation_reward":
                return False
            if ttype == "reward":
                if str(t.get("sender", "")) != TREASURY_ADDRESS or amt_u <= 0 or amt_u > _to_units(1.0) or not rec or rec in welcome_recs:
                    return False
                welcome_recs.add(rec)
                welcome_count += 1
                if welcome_count > 25:
                    return False
            elif ttype in ("mining_reward", "validator_reward", "observer_reward"):
                if str(t.get("sender", "")) != TREASURY_ADDRESS:
                    return False
                reward_total_u += amt_u
                if ttype == "observer_reward":
                    observer_reward_count += 1
            else:
                fee_total_u += fee_u
                if b_idx >= POW_HARDENING_HEIGHT:
                    _social_fixed_rules = {
                        "space_like": (_to_units(0.01), TREASURY_ADDRESS),
                        "space_comment": (_to_units(0.02), TREASURY_ADDRESS),
                        "space_follow": (_to_units(1.00), TREASURY_ADDRESS),
                        "space_post": (_to_units(0.10), TREASURY_ADDRESS),
                    }
                    if b_idx >= SOCIAL_SPLIT_HEIGHT and ttype in ("space_like", "space_comment"):
                        _social_fixed_rules[ttype] = (_to_units(cr_social_fee(ttype, extra.get("post_id"))), TREASURY_ADDRESS)
                    if ttype in _social_fixed_rules:
                        _exp_amt_u, _exp_rec = _social_fixed_rules[ttype]
                        if amt_u != _exp_amt_u or rec_canon != _exp_rec:
                            return False
                    _cut_keys = ("author_cut", "creator_cut", "room_creator_cut", "topic_author_cut", "treasury_cut")
                    _cut_sum_u = 0
                    for _ck in _cut_keys:
                        if _ck in extra and extra[_ck] is not None:
                            _raw_cv = extra[_ck]
                            if isinstance(_raw_cv, bool):
                                return False
                            try:
                                _fcv = float(_raw_cv)
                            except (TypeError, ValueError):
                                return False
                            if not math.isfinite(_fcv):
                                return False
                            _cv_u = _to_units(_fcv)
                            if _cv_u < 0:
                                return False
                            _cut_sum_u += _cv_u
                    if ttype in (
                        "space_post", "space_photo", "photo_penalty", "photo_report", "space_like", "space_comment", "space_follow",
                        "space_royalty_transfer", "space_royalty_transfer_all",
                        "room_create", "room_set_avatar", "room_transfer",
                        "room_topic", "room_reply", "room_upvote", "room_verify",
                    ) and (_cut_sum_u + fee_u) > amt_u:
                        return False
                    if b_idx >= SOCIAL_SPLIT_HEIGHT and not cr_validate_split_v2(
                        ttype, t.get("amount", 0.0), t.get("fee", 0.0), extra
                    ):
                        return False
                    if ttype == "transfer":
                        _exp_fee_u = max(_to_units(0.001), amt_u // 100)
                        if fee_u > max(_exp_fee_u * 2, _to_units(0.10)):
                            return False
                if is_v3 and ttype == "frontend_release":
                    if amt_u != 0 or not verify_signed_frontend_manifest(extra)[0]:
                        return False
                elif is_v3 and ttype == "validator_slash":
                    s_addr = _normalize_bct_address(str(extra.get("slashed_validator", "")))
                    s_pub = str(extra.get("public_key", "") or "").strip()
                    ev_a = extra.get("evidence_a") if isinstance(extra.get("evidence_a"), dict) else None
                    ev_b = extra.get("evidence_b") if isinstance(extra.get("evidence_b"), dict) else None
                    try:
                        s_bidx = int(extra.get("block_index", -1))
                    except (TypeError, ValueError):
                        return False
                    if (
                        str(t.get("sender", "")) != VALIDATOR_STAKE_VAULT_ADDRESS
                        or str(t.get("receiver", "")) != TREASURY_ADDRESS
                        or not s_addr or not s_pub or s_bidx < 0 or s_bidx >= b_idx or not ev_a or not ev_b
                    ):
                        return False
                    if PureSecp256k1.public_key_to_address(s_pub) != s_addr:
                        return False
                    ha = str(ev_a.get("block_hash", "") or "").strip().lower()
                    hb = str(ev_b.get("block_hash", "") or "").strip().lower()
                    if not ha or not hb or ha == hb:
                        return False
                    # Slash evidence must reference this chain: one hash must be canonical (when known locally)
                    # and both attestations must be network/genesis-bound (mirrors core verify_slash_evidence).
                    with self.chain_lock:
                        canon_blk = self.chain_by_index.get(s_bidx)
                        gen_blk = self.chain_by_index.get(0)
                    canon_h = str((canon_blk or {}).get("hash", "") or "").lower()
                    if (self.snapshot_height == 0 or s_bidx > self.snapshot_height) and not canon_h:
                        return False
                    if canon_h and ha != canon_h and hb != canon_h:
                        return False
                    att_net, att_gen16 = self._attest_chain_context()
                    if not att_gen16 and gen_blk:
                        att_gen16 = str(gen_blk.get("hash", "") or "").lower()[:16]
                    for ev in (ev_a, ev_b):
                        enid = str(ev.get("node_id", "") or "").strip()
                        eh = str(ev.get("block_hash", "") or "").strip().lower()
                        ets = str(ev.get("timestamp", "") or "").strip()
                        esig = str(ev.get("signature", "") or "").strip()
                        if not enid or not eh or not ets or not esig or not att_gen16:
                            return False
                        bound_msg = f"ATTEST:{att_net}:{att_gen16}:{enid}:{s_bidx}:{eh}:{ets}"
                        if not PureSecp256k1.verify_sha256(s_pub, bound_msg, esig):
                            return False
                elif is_v3 and ttype == "bridge_unlock":
                    evm_h = str(extra.get("evm_tx_hash", "")).strip().lower()
                    if str(t.get("sender", "")) != BRIDGE_VAULT_ADDRESS or not evm_h.startswith("0x") or len(evm_h) != 66:
                        return False
                    if from_gossip:
                        # Untrusted P2P gossip cannot unilaterally forge bridge_unlock blocks; must sync from canonical chain
                        return False
                elif ((b_idx >= 800 or is_v3) and ttype not in system_tx_types) or (is_v3 and ttype in ("validator_unstake", "bns_expire_offer")):
                    sig_hex = str(t.get("signature", "")).strip()
                    if sig_hex.lower().startswith("0x"):
                        sig_hex = sig_hex[2:]
                    if len(sig_hex) != 128 or not all(c in "0123456789abcdefABCDEF" for c in sig_hex):
                        return False
                    s_val = int(sig_hex[64:128], 16)
                    if s_val <= 0 or s_val > (PureSecp256k1.N // 2):
                        return False
                    sig_low = sig_hex.lower()
                    if is_v3:
                        if sig_low in seen_block_sigs or sig_low in existing_chain_sigs:
                            return False
                        seen_block_sigs.add(sig_low)
                    pub_hex = str(t.get("public_key", "") or extra.get("public_key", "")).strip()
                    signed_pl = extra.get("signed_payload")
                    if ttype == "validator_unstake":
                        expected_signer = _normalize_bct_address(str(t.get("receiver", "")))
                    elif ttype == "bns_expire_offer":
                        expected_signer = _normalize_bct_address(str(extra.get("actor", "")))
                    else:
                        expected_signer = _normalize_bct_address(str(t.get("sender", "")))
                    if is_v3:
                        if ttype == "validator_unstake" and str(t.get("sender", "")) != VALIDATOR_STAKE_VAULT_ADDRESS:
                            return False
                        if ttype == "bns_expire_offer" and str(t.get("sender", "")) != BNS_ESCROW_VAULT_ADDRESS:
                            return False
                        if not pub_hex or not signed_pl:
                            return False
                        derived = PureSecp256k1.public_key_to_address(pub_hex)
                        if not derived or derived != expected_signer:
                            return False
                        # V5 Hardening: shared consensus rules (byte-identical with core/consensus_rules.py) bind the
                        # signed payload to tx_type, signer, receiver, network, exact amount/fee and executed extra_data.
                        spl_str = str(signed_pl).strip()
                        if not cr_verify_payload_binding(
                            ttype, str(t.get("sender", "")), str(t.get("receiver", "")),
                            t.get("amount", 0.0), t.get("fee", 0.0), spl_str, extra,
                        ):
                            return False
                        if not PureSecp256k1.verify_sha256(pub_hex, spl_str, sig_hex):
                            return False
                    elif pub_hex:
                        derived = PureSecp256k1.public_key_to_address(pub_hex)
                        if not derived or derived != expected_signer:
                            return False
                        if signed_pl and not PureSecp256k1.verify_sha256(pub_hex, str(signed_pl), sig_hex):
                            return False

        # Each observer_reward may carry up to 0.25 BCT of dust accrued across prior blocks before v4 activation
        is_v4_blk = b_idx >= V4_CONSENSUS_HEIGHT
        v3_pre_st = None
        if is_v4_blk and b_idx > 0:
            is_epoch_payout = (b_idx > V4_CONSENSUS_HEIGHT) and ((b_idx % V4_OBSERVER_EPOCH_BLOCKS) == 0)
            if not is_epoch_payout and observer_reward_count > 0:
                return False
            val_txs = [t for t in txs if str(t.get("tx_type", "")) == "validator_reward"]
            miner_txs = [t for t in txs if str(t.get("tx_type", "")) == "mining_reward"]
            obs_txs = [t for t in txs if str(t.get("tx_type", "")) == "observer_reward"]
            if len(val_txs) > 10:
                return False
            clean_blk_miner = _normalize_bct_address(str(blk.get("miner", "") or ""))
            att_net, att_gen16 = self._attest_chain_context()
            min_att_idx = max(0, b_idx - V4_ATTESTATION_WINDOW_BLOCKS)
            att_scan_start = max(0, b_idx - V4_ATTESTATION_WINDOW_BLOCKS - 2)
            with self.chain_lock:
                att_window_blks = {
                    k: self.chain_by_index[k]
                    for k in range(att_scan_start, b_idx)
                    if k in self.chain_by_index
                }
            prior_rewarded_atts = set()
            for scan_i in range(max(V4_CONSENSUS_HEIGHT, b_idx - V4_ATTESTATION_WINDOW_BLOCKS - 2), b_idx):
                pb = att_window_blks.get(scan_i)
                if not pb:
                    continue
                for ptx in (pb.get("transactions") or []):
                    if str(ptx.get("tx_type", "")) != "validator_reward":
                        continue
                    pex = ptx.get("extra_data") if isinstance(ptx.get("extra_data"), dict) else {}
                    patt = pex.get("attestation")
                    if isinstance(patt, dict) and patt.get("block_index") is not None:
                        try:
                            prior_rewarded_atts.add((_normalize_bct_address(str(ptx.get("receiver", ""))), int(patt["block_index"])))
                        except (TypeError, ValueError):
                            pass
            v3_pre_st = self._v3_scan_state(b_idx)
            v4_pre_st = v3_pre_st
            v4_min_val_u = _to_units(1000.0)
            seen_val_recs = set()
            for vtx in val_txs:
                v_rec = _normalize_bct_address(str(vtx.get("receiver", "")))
                if not v_rec or v_rec == clean_blk_miner or v_rec in seen_val_recs:
                    return False
                if not v4_pre_st.get("partial"):
                    if (
                        int(v4_pre_st.get("stakes", {}).get(v_rec, 0)) < v4_min_val_u
                        or v_rec in v4_pre_st.get("slashed", set())
                        or v_rec in v4_pre_st.get("burned", set())
                    ):
                        return False
                seen_val_recs.add(v_rec)
                v_ex = vtx.get("extra_data") if isinstance(vtx.get("extra_data"), dict) else {}
                att = v_ex.get("attestation")
                if not isinstance(att, dict):
                    return False
                att_nid = str(att.get("node_id", "") or "").strip()
                try:
                    att_bidx = int(att.get("block_index", -1))
                except (TypeError, ValueError):
                    return False
                if not att_nid or att_bidx < min_att_idx or att_bidx >= b_idx:
                    return False
                att_hash = str(att.get("block_hash", "") or "").strip().lower()
                att_ts = str(att.get("timestamp", "") or "").strip()
                att_pub = str(att.get("public_key", "") or "").strip()
                att_sig = str(att.get("signature", "") or "").strip()
                if not att_hash or not att_ts or not att_pub or not att_sig:
                    return False
                ref_blk = att_window_blks.get(att_bidx)
                if ref_blk is not None:
                    if str(ref_blk.get("hash", "") or "").strip().lower() != att_hash:
                        return False
                if PureSecp256k1.public_key_to_address(att_pub) != v_rec:
                    return False
                claimed_net = str(att.get("network", "") or "").strip()
                claimed_gen = str(att.get("genesis_prefix", "") or "").strip().lower()
                if claimed_net or claimed_gen:
                    if att_net and claimed_net != att_net:
                        return False
                    if att_gen16 and claimed_gen != att_gen16.lower():
                        return False
                    msg_c = f"ATTEST:{claimed_net}:{claimed_gen}:{att_nid}:{att_bidx}:{att_hash}:{att_ts}"
                    if not PureSecp256k1.verify_sha256(att_pub, msg_c, att_sig):
                        return False
                else:
                    ok_sig_v4 = False
                    if att_gen16:
                        msg_c = f"ATTEST:{att_net}:{att_gen16.lower()}:{att_nid}:{att_bidx}:{att_hash}:{att_ts}"
                        ok_sig_v4 = PureSecp256k1.verify_sha256(att_pub, msg_c, att_sig)
                    if not ok_sig_v4:
                        msg_l = f"ATTEST:{att_nid}:{att_bidx}:{att_hash}:{att_ts}"
                        if not PureSecp256k1.verify_sha256(att_pub, msg_l, att_sig):
                            return False
                if (v_rec, att_bidx) in prior_rewarded_atts:
                    return False

            def _calc_pool_u(tx_list, miner_addr_str):
                non_sub = {
                    "frontend_release", "reward", "validator_stake", "validator_unstake",
                    "validator_slash", "bns_expire_offer", "mining_reward", "validator_reward",
                    "observer_reward", "genesis", "bridge_unlock",
                }
                cm = _normalize_bct_address(miner_addr_str or "")
                gen_list = [
                    x for x in tx_list
                    if (not cm or (_normalize_bct_address(str(x.get("sender", ""))) != cm and _normalize_bct_address(str(x.get("receiver", ""))) != cm))
                    and str(x.get("tx_type", "")) not in non_sub
                    and float(x.get("fee", 0.0) or 0.0) > 0
                ]
                s_set = {_normalize_bct_address(str(x.get("sender", ""))) for x in gen_list if x.get("sender")}
                r_set = {_normalize_bct_address(str(x.get("receiver", ""))) for x in gen_list if x.get("receiver")}
                self_loop = (len(gen_list) == 0) or (len(s_set) <= 1 and len(r_set) <= 1 and s_set == r_set)
                t_fees = sum(_to_units(x.get("fee", 0.0)) for x in tx_list if str(x.get("tx_type", "")) in ("transfer", "bns_buy", "bns_accept_offer"))
                s_fees = sum(
                    _to_units(x.get("fee", 0.0)) for x in tx_list if str(x.get("tx_type", "")) in (
                        "space_post", "space_photo", "photo_penalty", "photo_report", "space_like", "space_comment", "space_follow",
                        "space_royalty_transfer", "space_royalty_transfer_all",
                        "bns_register", "bns_transfer", "bns_set_price", "bns_set_primary", "bns_offer", "bns_cancel_offer",
                        "avatar_mint", "avatar_equip",
                        "room_create", "room_set_avatar", "room_transfer", "room_topic", "room_reply", "room_upvote",
                    )
                )
                return (0 if self_loop else _to_units(BLOCK_REWARD)) + (t_fees // 2) + s_fees

            def _split_fee_u(tx_list, idx):
                if idx < SOCIAL_SPLIT_HEIGHT:
                    return 0
                return sum(_to_units(x.get("fee", 0.0)) for x in tx_list if str(x.get("tx_type", "")) in CR_SPLIT_V2)

            non_rew_txs = [t for t in txs if str(t.get("tx_type", "")) not in ("mining_reward", "validator_reward", "observer_reward")]
            blk_pool_u = _calc_pool_u(non_rew_txs, clean_blk_miner)
            val_rew_u = sum(_to_units(t.get("amount", 0.0)) for t in val_txs)
            miner_rew_u = sum(_to_units(t.get("amount", 0.0)) for t in miner_txs)
            obs_rew_u = sum(_to_units(t.get("amount", 0.0)) for t in obs_txs)

            if len(val_txs) == 0:
                exp_val_pct = 0
            elif len(val_txs) == 1:
                wk_start = max(V4_CONSENSUS_HEIGHT, (b_idx // V4_SOLO_VALIDATOR_WEEK_BLOCKS) * V4_SOLO_VALIDATOR_WEEK_BLOCKS)
                solo_cnt = 0
                with self.chain_lock:
                    for si in range(wk_start, b_idx):
                        sb = self.chain_by_index.get(si)
                        if sb and sum(1 for x in (sb.get("transactions") or []) if str(x.get("tx_type", "")) == "validator_reward") == 1:
                            solo_cnt += 1
                exp_val_pct = max(V4_SOLO_VALIDATOR_MIN_PERCENT, V4_SOLO_VALIDATOR_START_PERCENT - solo_cnt)
            else:
                exp_val_pct = 40
            exp_proposer_pct = V4_PROPOSER_BASE_PERCENT + (V4_PROPOSER_ATTESTATION_BONUS_PERCENT if val_txs else 0)

            max_miner_u, max_val_u, _ = cr_v4_reward_units(
                blk_pool_u, _split_fee_u(non_rew_txs, b_idx), exp_proposer_pct, exp_val_pct
            )
            if val_rew_u > max_val_u + 10:
                return False
            if miner_rew_u > max_miner_u + 10:
                return False
            if is_epoch_payout and obs_txs:
                seen_obs_recs = set()
                for otx in obs_txs:
                    o_rec = _normalize_bct_address(str(otx.get("receiver", "")))
                    o_amt_p = cr_parse_amount(otx.get("amount", 0.0))
                    if (
                        str(otx.get("sender", "")) != TREASURY_ADDRESS
                        or not o_rec
                        or o_rec in seen_obs_recs
                        or o_amt_p is None
                        or _to_units(o_amt_p) <= 0
                    ):
                        return False
                    if not v4_pre_st.get("partial"):
                        if (
                            int(v4_pre_st.get("stakes", {}).get(o_rec, 0)) < _to_units(100.0)
                            or o_rec in v4_pre_st.get("slashed", set())
                            or o_rec in v4_pre_st.get("burned", set())
                        ):
                            return False
                    seen_obs_recs.add(o_rec)
                ep_start = max(V4_CONSENSUS_HEIGHT, b_idx - V4_OBSERVER_EPOCH_BLOCKS)
                with self.chain_lock:
                    has_full_ep = all(ei in self.chain_by_index for ei in range(ep_start, b_idx))
                    ep_blks = [(ei, self.chain_by_index[ei]) for ei in range(ep_start, b_idx)] if has_full_ep else None
                if ep_blks is not None:
                    ep_pool_u = 0
                    for ei, eb in ep_blks:
                        eb_non_rew = [x for x in (eb.get("transactions") or []) if str(x.get("tx_type", "")) not in ("mining_reward", "validator_reward", "observer_reward")]
                        ep_pool_u += cr_v4_reward_units(
                            _calc_pool_u(eb_non_rew, str(eb.get("miner", "") or "")), _split_fee_u(eb_non_rew, ei), 0, 0
                        )[2]
                    if obs_rew_u > ep_pool_u + 100:
                        return False
        else:
            obs_slack_u = observer_reward_count * _to_units(0.25)
            max_allowed_reward_u = _to_units(BLOCK_REWARD) + fee_total_u + obs_slack_u + 100
            if b_idx > 0 and reward_total_u > max_allowed_reward_u:
                return False

        # Y6 Hardening: non-empty blocks MUST provide a valid 64-hex merkle_root matching computed_tx_hashes
        if computed_tx_hashes:
            raw_mr = str(blk.get("merkle_root") or "").strip().lower()
            if len(raw_mr) != 64 or not all(c in "0123456789abcdef" for c in raw_mr):
                return False
            try:
                calc_m = compute_merkle_root(computed_tx_hashes)
            except ValueError:
                return False
            if calc_m != raw_mr:
                return False

        # V5 Hardening: stateful BNS escrow / ownership / royalty-recipient checks for v3 blocks.
        if is_v3 and b_idx > 0:
            v3_st = v3_pre_st if v3_pre_st is not None else self._v3_scan_state(b_idx)
            for t in txs:
                if not self._v3_check_state_tx(v3_st, t, b_idx):
                    logger.warning(f"[STATE_VERIFY] Rejected block #{b_idx}: invalid {t.get('tx_type')} state transition")
                    return False
                self._v3_apply_state_tx(v3_st, t)

        # Y3/V5 Hardening: State-transition validation matching core/blockchain.py _apply_tx_to_ledger_maps
        # Tracks both intra-block spends AND intra-block credits (A->B, B->C) and exact fee-inclusive deduction rules.
        has_parent_state = (b_idx > 0 and ((b_idx - 1) in self.chain_by_index or (self.snapshot_height > 0 and b_idx > self.snapshot_height)))
        if (from_gossip or has_parent_state) and b_idx > 0:
            block_spent_u: dict = {}
            block_received_u: dict = {}
            block_nonce_inc: dict = {}
            vault_senders = {
                TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS,
                BNS_ESCROW_VAULT_ADDRESS, "SYSTEM", "COINBASE", "GENESIS",
            }
            net_credit_types = {
                "transfer", "space_post", "space_photo", "photo_penalty", "photo_report", "space_royalty_transfer", "space_royalty_transfer_all",
                "bns_register", "bns_buy", "bns_set_price", "bns_set_primary", "bns_offer", "bns_cancel_offer",
                "validator_stake", "validator_unstake", "avatar_mint", "avatar_equip",
                "room_create", "room_set_avatar", "room_transfer", "room_verify",
            }
            for t in (blk.get("transactions") or []):
                if not isinstance(t, dict):
                    return False
                ttype = str(t.get("tx_type", "transfer"))
                amt_u = _to_units(t.get("amount", 0.0))
                fee_u = _to_units(t.get("fee", 0.0))
                extra = t.get("extra_data") or {}
                rec = _normalize_bct_address(str(t.get("receiver", "")))
                snd = _normalize_bct_address(str(t.get("sender", "")))

                if ttype in system_tx_types or ttype in ("validator_unstake", "bns_expire_offer", "validator_slash", "genesis"):
                    if ttype in ("validator_unstake", "validator_slash") and amt_u > 0:
                        v_bal, _, _ = self.local_calc_balance_and_nonce(VALIDATOR_STAKE_VAULT_ADDRESS)
                        v_avail_u = _to_units(v_bal) + block_received_u.get(VALIDATOR_STAKE_VAULT_ADDRESS, 0) - block_spent_u.get(VALIDATOR_STAKE_VAULT_ADDRESS, 0)
                        if v_avail_u < amt_u:
                            return False
                        block_spent_u[VALIDATOR_STAKE_VAULT_ADDRESS] = block_spent_u.get(VALIDATOR_STAKE_VAULT_ADDRESS, 0) + amt_u
                    if rec and rec not in vault_senders and amt_u > 0:
                        block_received_u[rec] = block_received_u.get(rec, 0) + amt_u
                    continue

                # bns_accept_offer: seller (sender) receives amt_u - fee_u; escrow/bidder funds it
                if ttype == "bns_accept_offer":
                    is_canon_accept = bool(extra and extra.get("seller") and snd == _normalize_bct_address(str(extra.get("seller"))))
                    if not is_canon_accept:
                        if is_v3:
                            return False
                        continue
                    if not extra.get("escrowed") and rec and rec not in vault_senders and amt_u > 0:
                        b_bal, _, _ = self.local_calc_balance_and_nonce(rec)
                        b_avail_u = _to_units(b_bal) + block_received_u.get(rec, 0) - block_spent_u.get(rec, 0)
                        if b_avail_u < amt_u:
                            return False
                        block_spent_u[rec] = block_spent_u.get(rec, 0) + amt_u
                    if snd and snd not in vault_senders and amt_u > fee_u:
                        block_received_u[snd] = block_received_u.get(snd, 0) + (amt_u - fee_u)
                    for ref in (extra.get("escrow_refunds") or []) if isinstance(extra.get("escrow_refunds"), list) else []:
                        if isinstance(ref, dict):
                            rf_p = cr_parse_amount(ref.get("amount", 0.0))
                            rf_b = _normalize_bct_address(str(ref.get("bidder", "")))
                            if rf_p and rf_b and rf_b not in vault_senders:
                                block_received_u[rf_b] = block_received_u.get(rf_b, 0) + _to_units(rf_p)
                    continue

                if not snd or snd in vault_senders:
                    if rec and rec not in vault_senders and amt_u > 0:
                        block_received_u[rec] = block_received_u.get(rec, 0) + amt_u
                    continue

                # Reject unbounded/forged royalty deductions exceeding the transaction amount
                for r_key in ("royalty_amount", "creator_royalty", "room_owner_royalty"):
                    if r_key in extra and extra[r_key] is not None:
                        r_parsed = cr_parse_amount(extra[r_key])
                        if r_parsed is None:
                            return False
                        r_val_u = _to_units(r_parsed)
                        if r_val_u < 0 or r_val_u > amt_u:
                            return False

                is_sender_pays_transfer = (ttype == "transfer" and isinstance(extra, dict) and extra.get("fee_mode") == "sender_pays")
                if ttype == "bns_offer" and extra.get("escrowed"):
                    need_u = amt_u + _to_units(extra.get("offer_fee", 0.05))
                elif is_sender_pays_transfer:
                    need_u = amt_u + fee_u
                else:
                    # Matches blockchain.py _apply_tx_to_ledger_maps: fee is deducted from amount, not added on top
                    need_u = amt_u

                cur_bal, cur_nonce, _ = self.local_calc_balance_and_nonce(snd)
                avail_u = _to_units(cur_bal) + block_received_u.get(snd, 0) - block_spent_u.get(snd, 0)
                if avail_u < need_u:
                    logger.warning(f"[STATE_VERIFY] Rejected block #{b_idx}: insufficient balance for {snd[:10]} (avail={avail_u}, need={need_u})")
                    return False
                tx_nonce = t.get("nonce")
                if tx_nonce is not None and not isinstance(tx_nonce, bool):
                    try:
                        tx_nonce_int = int(tx_nonce)
                    except (ValueError, TypeError):
                        return False
                    expected_nonce = int(cur_nonce) + block_nonce_inc.get(snd, 0)
                    if tx_nonce_int != expected_nonce:
                        logger.warning(f"[STATE_VERIFY] Rejected block #{b_idx}: nonce mismatch for {snd[:10]} (got={tx_nonce_int}, expected={expected_nonce})")
                        return False
                block_spent_u[snd] = block_spent_u.get(snd, 0) + need_u
                block_nonce_inc[snd] = block_nonce_inc.get(snd, 0) + 1
                if rec and rec not in vault_senders and amt_u > 0:
                    if is_sender_pays_transfer:
                        block_received_u[rec] = block_received_u.get(rec, 0) + amt_u
                    elif ttype in net_credit_types:
                        block_received_u[rec] = block_received_u.get(rec, 0) + max(0, amt_u - fee_u)
                    else:
                        block_received_u[rec] = block_received_u.get(rec, 0) + amt_u
                # Credit intra-block social royalties & BNS escrow refunds so recipients can spend in same block
                if ttype == "validator_stake":
                    block_received_u[VALIDATOR_STAKE_VAULT_ADDRESS] = block_received_u.get(VALIDATOR_STAKE_VAULT_ADDRESS, 0) + amt_u
                elif ttype in ("space_like", "space_comment"):
                    rt = _normalize_bct_address(str(extra.get("royalty_recipient") or extra.get("author") or ""))
                    ac_p = cr_parse_amount(extra.get("author_cut", 0.0))
                    if rt and rt not in vault_senders and ac_p:
                        block_received_u[rt] = block_received_u.get(rt, 0) + _to_units(ac_p)
                elif ttype == "space_follow":
                    ft = _normalize_bct_address(str(extra.get("royalty_recipient") or extra.get("target") or ""))
                    cc_p = cr_parse_amount(extra.get("creator_cut", 0.0))
                    if ft and ft not in vault_senders and cc_p:
                        block_received_u[ft] = block_received_u.get(ft, 0) + _to_units(cc_p)
                elif ttype in ("room_topic", "room_reply", "room_upvote"):
                    for rk_a, rk_c in (
                        ("room_creator_royalty_recipient", "room_creator_cut"),
                        ("topic_author_royalty_recipient", "topic_author_cut"),
                        ("royalty_recipient", "author_cut"),
                    ):
                        ra = _normalize_bct_address(str(extra.get(rk_a) or ""))
                        rc_p = cr_parse_amount(extra.get(rk_c, 0.0))
                        if ra and ra not in vault_senders and rc_p:
                            block_received_u[ra] = block_received_u.get(ra, 0) + _to_units(rc_p)
                elif ttype == "bns_cancel_offer" and extra.get("escrowed"):
                    rb = _normalize_bct_address(str(extra.get("refund_bidder", "")))
                    rf_p = cr_parse_amount(extra.get("refund_amount", 0.0))
                    if rb and rb not in vault_senders and rf_p:
                        block_received_u[rb] = block_received_u.get(rb, 0) + _to_units(rf_p)
                elif ttype in ("bns_buy", "bns_transfer") and isinstance(extra.get("escrow_refunds"), list):
                    for ref in extra.get("escrow_refunds") or []:
                        if isinstance(ref, dict):
                            rb = _normalize_bct_address(str(ref.get("bidder", "")))
                            rf_p = cr_parse_amount(ref.get("amount", 0.0))
                            if rb and rb not in vault_senders and rf_p:
                                block_received_u[rb] = block_received_u.get(rb, 0) + _to_units(rf_p)

        return True

    def _verify_and_store_blocks(self, blocks: list, difficulty: int = 3, persist: bool = True) -> bool:
        ordered = sorted(blocks, key=lambda b: int(b.get("index", 0)))
        added = False
        with self.chain_lock:
            for blk in ordered:
                try:
                    idx = int(blk.get("index", -1))
                except (ValueError, TypeError):
                    self.integrity_ok = False
                    return False
                if idx < 0:
                    self.integrity_ok = False
                    return False
                # Y4 Hardening: pin genesis block once loaded; never allow overwriting genesis with a different hash
                if idx == 0 and 0 in self.chain_by_index:
                    if str(self.chain_by_index[0].get("hash", "")).lower() != str(blk.get("hash", "")).lower():
                        self.integrity_ok = False
                        return False
                    continue
                # Y4 Hardening: enforce contiguous parent linkage (no arbitrary height gaps)
                if idx > 0 and self.chain_by_index:
                    prev_blk = self.chain_by_index.get(idx - 1)
                    if prev_blk is None:
                        self.integrity_ok = False
                        return False
                    if str(blk.get("previous_hash", "")).lower() != str(prev_blk.get("hash", "")).lower():
                        self.integrity_ok = False
                        return False
                if not self.verify_single_block(blk, base_difficulty=difficulty):
                    self.integrity_ok = False
                    return False
                if idx not in self.chain_by_index:
                    self.chain_by_index[idx] = blk
                    added = True
                elif str(self.chain_by_index[idx].get("hash", "")).lower() != str(blk.get("hash", "")).lower():
                    # Do not silently overwrite an already-verified block at the same height
                    continue
            if self.chain_by_index:
                self.local_height = max(self.chain_by_index.keys()) + 1
            self.integrity_ok = True

        if added and persist:
            self._persist_local_chain()
        return True

    def ingest_compact_block(self, compact_data: dict) -> bool:
        """
        v2.6.0 P2P Compact Block Handler.
        Validates compact block header and reconstructs full block using local mempool short_ids or embedded tx map.
        """
        header = compact_data.get("header") or {}
        if not isinstance(header, dict) or "hash" not in header or "merkle_root" not in header:
            return False

        prefilled = {}
        raw_prefilled = compact_data.get("prefilled_transactions", []) or []
        if not isinstance(raw_prefilled, list) or len(raw_prefilled) > MAX_BLOCK_TRANSACTIONS:
            return False
        for item in raw_prefilled:
            if isinstance(item, dict) and "index" in item and "tx" in item and isinstance(item["tx"], dict):
                try:
                    prefilled[int(item["index"])] = item["tx"]
                except (ValueError, TypeError):
                    continue
        short_ids = list(compact_data.get("short_ids", []) or [])
        tx_by_sid = dict(compact_data.get("transactions_by_short_id") or {})
        try:
            total_txs = int(compact_data.get("total_transactions", len(short_ids) + len(prefilled)))
        except (ValueError, TypeError):
            return False

        if total_txs < 1 or total_txs > MAX_BLOCK_TRANSACTIONS:
            return False

        assembled = []
        short_cursor = 0
        for i in range(total_txs):
            if i in prefilled:
                assembled.append(prefilled[i])
            elif short_cursor < len(short_ids):
                sid = str(short_ids[short_cursor])
                short_cursor += 1
                matched_tx = self.local_mempool_by_short_id.get(sid) or tx_by_sid.get(sid)
                if not isinstance(matched_tx, dict):
                    return False  # Missing tx, node will receive full block via regular gossip
                assembled.append(matched_tx)
            else:
                return False

        try:
            blk_ver = int(header.get("version", 2) or 2)
            calc_merkle = compute_merkle_root([
                calculate_tx_hash_dict(t, include_signature=(blk_ver >= 3))
                for t in assembled
            ])
        except ValueError:
            return False
        if calc_merkle != header.get("merkle_root", "").lower():
            return False

        full_block = dict(header)
        full_block["transactions"] = assembled
        return self.ingest_gossiped_block(full_block)

    def ingest_gossiped_block(self, blk: dict) -> bool:
        if not self.verify_single_block(blk, base_difficulty=3, from_gossip=True):
            return False
        with self.chain_lock:
            idx = int(blk["index"])
            new_hash = str(blk.get("hash", "")).lower()
            if idx in self.chain_by_index:
                cur_blk = self.chain_by_index[idx]
                cur_hash = str(cur_blk.get("hash", "")).lower()
                if cur_hash == new_hash:
                    return True
                # Fork-choice at un-attested tip: adopt strictly stronger PoW tip on same parent; never rewrite older/attested history
                tip_idx = max(self.chain_by_index.keys())
                attested_floor = max(int(getattr(self, "last_attested_index", -1) or -1), int(getattr(self, "snapshot_height", 0) or 0))
                if idx != tip_idx or idx <= attested_floor:
                    return False
                if idx > 0:
                    prev_blk = self.chain_by_index.get(idx - 1)
                    if not prev_blk or str(blk.get("previous_hash", "")).lower() != str(prev_blk.get("hash", "")).lower():
                        return False
                def _pow_rank(h_hex: str) -> tuple:
                    lz = 0
                    for ch in h_hex:
                        if ch == "0":
                            lz += 1
                        else:
                            break
                    try:
                        h_int = int(h_hex, 16)
                    except ValueError:
                        h_int = (1 << 256) - 1
                    return (lz, -h_int)
                if _pow_rank(new_hash) <= _pow_rank(cur_hash):
                    return False
                logger.info(f"[FORK_CHOICE] Replacing tip #{idx} ({cur_hash[:12]}) with higher-work tip ({new_hash[:12]})")

            # Ensure cryptographic chain continuity with predecessor
            if idx > 0:
                prev_idx = idx - 1
                if prev_idx not in self.chain_by_index:
                    now_t = time.time()
                    if (now_t - float(getattr(self, "_last_gossip_sync_ts", 0.0) or 0.0)) >= 5.0:
                        self._last_gossip_sync_ts = now_t
                        threading.Thread(target=self.sync_chain, daemon=True).start()
                    return False  # Missing predecessor, full sync triggered
                if str(blk.get("previous_hash", "")).lower() != str(self.chain_by_index[prev_idx].get("hash", "")).lower():
                    return False

            self.chain_by_index[idx] = blk
            if idx - 1 < self._photos_scanned:
                self._photos_scanned = idx - 1
                self._photos_missing = None
            self.local_height = max(self.local_height, idx + 1)
            self.network_height = max(self.network_height, self.local_height)
        self._persist_local_chain()
        self.gossip_block_to_peers(blk)
        return True

    # ── P2P Registration, Peer Discovery, Sync & Attestations ────
    def register(self) -> bool:
        if self.host == "127.0.0.1" and not self.public_endpoint:
            ep = f"http://local-only:{self.port}"
        else:
            ep = self._endpoint_url()
        ts = round(time.time(), 3)
        sig = self._sign_auth(f"NODE:{self.node_id}:{self.wallet_address}:{ts}")
        payload = {
            "node_id": self.node_id,
            "name": self.name,
            "endpoint": ep,
            "role": self.role,
            "location": self.location,
            "miner_address": self.wallet_address,
            "block_height": self.local_height,
            "version": VERSION,
            "public_key": self.keys.get("public_key", ""),
            "signature": sig,
            "timestamp": ts,
            "hashrate_hs": self.last_hashrate_hs,
        }
        res = self.request("/api/v1/nodes/register", data=payload, method="POST")
        if not res.get("success") and ("already registered" in str(res.get("message", "")).lower() or "another" in str(res.get("message", "")).lower()):
            # Node ID collision with another key -> generate new unique node_id and re-sign
            self.node_id = f"node-{socket.gethostname().lower()[:10]}-{secrets.token_hex(4)}"
            self.node_id = "".join(c for c in self.node_id if c.isalnum() or c in "._-")[:48]
            id_file = os.path.join(self.home_dir, "node_identity.json")
            try:
                with open(id_file, "w", encoding="utf-8") as f:
                    json.dump({"node_id": self.node_id, "created_at": time.time()}, f, indent=2)
            except Exception:
                pass
            payload["node_id"] = self.node_id
            payload["signature"] = self._sign_auth(f"NODE:{self.node_id}:{self.wallet_address}:{ts}")
            res = self.request("/api/v1/nodes/register", data=payload, method="POST")
        return bool(res.get("success", False))

    def heartbeat(self):
        ts = round(time.time(), 3)
        sig = self._sign_auth(f"NODE:{self.node_id}:{self.wallet_address}:{ts}")
        payload = {
            "node_id": self.node_id,
            "block_height": self.local_height,
            "miner_address": self.wallet_address,
            "public_key": self.keys.get("public_key", ""),
            "signature": sig,
            "timestamp": ts,
            "hashrate_hs": self.last_hashrate_hs,
        }
        self.request("/api/v1/nodes/ping", data=payload, method="POST")

    def discover_peers(self):
        res = self.request("/api/v1/peers")
        if res.get("success"):
            for p in res.get("data", {}).get("peers", []):
                nid = p.get("node_id")
                ep = str(p.get("endpoint", "") or "").rstrip("/")
                if nid and nid != self.node_id and ep.startswith("http") and "local-only" not in ep:
                    if self._is_safe_peer_endpoint(ep):
                        if len(self.known_peers) >= 200 and nid not in self.known_peers:
                            oldest_key = next(iter(self.known_peers))
                            self.known_peers.pop(oldest_key, None)
                        self.known_peers[nid] = p

    def sync_state_snapshot(self) -> bool:
        """
        v2.7.0 Decentralized State Snapshot Sync.
        Fetches snapshot, verifies canonical state root, and initializes base ledger state.
        Allows fast-syncing nodes to sync recent 1,000 blocks instead of entire history.
        """
        res = self.request("/api/v1/snapshot/latest")
        if not res.get("success"):
            return False
        snap = res.get("data") or {}
        declared_root = str(snap.get("state_root", "")).strip().lower()
        height = int(snap.get("snapshot_height", 0))
        if not declared_root or height <= 0:
            return False

        balances = snap.get("balances", {})
        wallets = snap.get("wallets", {})
        bns = snap.get("bns_records", snap.get("bns_domains", {}))
        if not isinstance(balances, dict) or not isinstance(wallets, dict):
            return False

        # v2.30.0: Enforce finite non-negative balances & TOTAL_SUPPLY conservation
        total_bal = 0.0
        for _k, _v in balances.items():
            try:
                fv = float(_v)
            except (TypeError, ValueError):
                return False
            if not math.isfinite(fv) or fv < 0:
                print(" [WARN] State snapshot contains invalid/negative balance! Rejecting snapshot.")
                return False
            total_bal += fv
        if total_bal > (TOTAL_SUPPLY + 1.0):
            print(f" [WARN] State snapshot exceeds TOTAL_SUPPLY ({total_bal:.2f} > {TOTAL_SUPPLY})! Rejecting snapshot.")
            return False

        # Strictly require Release Authority ECDSA signature (fail-closed; fall back to archival genesis sync)
        auth_sig = str(snap.get("authority_signature", "")).strip()
        auth_pub = str(snap.get("authority_public_key", "")).strip()
        snap_blk_hash = str(snap.get("snapshot_block_hash", "")).strip().lower()
        if not auth_sig or not auth_pub:
            print(" [WARN] State snapshot missing Release Authority ECDSA signature! Falling back to archival genesis sync.")
            return False
        if auth_pub.lower() != RELEASE_AUTHORITY_PUBKEY.lower():
            print(" [WARN] State snapshot authority_public_key does not match RELEASE_AUTHORITY_PUBKEY! Rejecting.")
            return False
        snap_msg = f"LOCKTRACE_STATE_SNAPSHOT:{height}:{snap_blk_hash}:{declared_root}"
        if not PureSecp256k1.verify_sha256(RELEASE_AUTHORITY_PUBKEY, snap_msg, auth_sig):
            print(" [WARN] State snapshot ECDSA authority signature invalid! Rejecting.")
            return False

        # Anti-rollback monotonicity guard: reject snapshots older than local snapshot or synced height
        if height <= int(getattr(self, "snapshot_height", 0) or 0) or height < int(getattr(self, "local_height", 0) or 0):
            print(f" [WARN] State snapshot rollback rejected (snapshot #{height} < local #{self.local_height}).")
            return False

        sorted_balances = sorted((k, round(float(v), 8)) for k, v in balances.items())
        sorted_wallets = sorted((k, int(w.get("nonce", 0))) for k, w in wallets.items() if isinstance(w, dict))
        sorted_bns = sorted((k, str(v.get("owner", ""))) for k, v in bns.items() if isinstance(v, dict))
        sorted_stakes = sorted((str(k), int(v)) for k, v in (snap.get("stakes") or {}).items() if int(v) > 0)
        sorted_burned = sorted({_normalize_bct_address(str(a)) for a in (snap.get("burned_wallets") or []) if a})
        sorted_slashed = sorted({_normalize_bct_address(str(a)) for a in (snap.get("slashed_validators") or []) if a})

        payload = {
            "balances": sorted_balances,
            "wallets": sorted_wallets,
            "bns": sorted_bns,
            "stakes": sorted_stakes,
            "burned_wallets": sorted_burned,
            "slashed_validators": sorted_slashed,
        }
        calc_root = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

        if calc_root != declared_root:
            print(f" [WARN] State snapshot root mismatch! Falling back to archival genesis sync.")
            return False

        with self.chain_lock:
            self.snapshot_height = height
            self.snapshot_state_root = declared_root
            self.snapshot_balances = {
                _normalize_bct_address(str(k)): _to_units(float(v))
                for k, v in balances.items()
            }
            self.snapshot_nonces = {
                _normalize_bct_address(str(k)): int(w.get("nonce", 0))
                for k, w in wallets.items()
                if isinstance(w, dict)
            }
            self.network_height = height
            # Sync rolling window of latest 1,000 blocks
            self.local_height = max(0, height - 1000)

        self._persist_snapshot_state()
        print(f"\n [FAST SYNC v2.30.0] Verified Decentralized State Root @ Height #{height} ({declared_root[:12]}...). Baseline persisted ({len(self.snapshot_balances)} accounts).")
        return True

    def verify_own_integrity(self, manifest: Optional[dict] = None) -> tuple:
        """
        v2.30.0: Cryptographically verifies this node_runner.py file against the Release Authority-signed
        node_integrity.json manifest (SECP256k1 ECDSA + LF-normalized SHA-256 + version parity).
        """
        node_path = os.path.abspath(__file__)
        if manifest is None:
            local_manifest = os.path.join(os.path.dirname(node_path), "frontend", "node_integrity.json")
            if os.path.exists(local_manifest):
                try:
                    with open(local_manifest, "r", encoding="utf-8") as f:
                        manifest = json.load(f)
                except Exception:
                    manifest = None
            if manifest is None:
                res = self.request("/node_integrity.json", timeout=6.0)
                if isinstance(res, dict) and res.get("node_runner_sha256"):
                    manifest = res
        return verify_node_runner_manifest_standalone(node_path, manifest)

    def reorg_to_common_ancestor(self, max_rollback: int = 128) -> bool:
        """
        v2.30.0: Fork-Choice / Reorg Recovery.
        When a newly fetched block fails previous_hash linkage against our local tip, walks back up to
        max_rollback blocks against the seed chain to find the common ancestor, prunes orphaned blocks,
        and resets local_height for clean re-sync.
        """
        with self.chain_lock:
            if not self.chain_by_index:
                return False
            tip_idx = max(self.chain_by_index.keys())
            floor_idx = max(0, tip_idx - max(1, int(max_rollback)))

        res = self.request(f"/api/v1/chain/range?start={floor_idx}&limit={tip_idx - floor_idx + 1}")
        if not res.get("success"):
            return False
        remote_blocks = (res.get("data") or {}).get("blocks") or []
        remote_by_idx = {int(b["index"]): str(b.get("hash", "")).lower() for b in remote_blocks if isinstance(b, dict) and "index" in b}
        if not remote_by_idx:
            return False

        common_idx = -1
        with self.chain_lock:
            for check_idx in range(tip_idx, floor_idx - 1, -1):
                local_blk = self.chain_by_index.get(check_idx)
                if local_blk and str(local_blk.get("hash", "")).lower() == remote_by_idx.get(check_idx, ""):
                    common_idx = check_idx
                    break
            if common_idx < 0:
                return False
            pruned = 0
            for k in [k for k in list(self.chain_by_index.keys()) if k > common_idx]:
                self.chain_by_index.pop(k, None)
                pruned += 1
            self._photos_scanned = min(self._photos_scanned, common_idx)
            self._photos_missing = None
            self.local_height = common_idx + 1
            self.integrity_ok = True
            if self.snapshot_height > 0 and common_idx < self.snapshot_height:
                self.snapshot_height = 0
                self.snapshot_balances = {}
                self.snapshot_nonces = {}
        if pruned > 0:
            self._persist_local_chain()
            print(f" [REORG RECOVERY v2.30.0] Rolled back {pruned} orphaned block(s) to common ancestor #{common_idx}.")
        return pruned > 0

    def sync_chain(self):
        if self.sync_mode == "snapshot" and (self.local_height == 0 or (0 not in self.chain_by_index and self.snapshot_height == 0)):
            self.sync_state_snapshot()
        cursor = self.local_height
        reorg_attempted = False
        while True:
            res = self.request(f"/api/v1/chain/range?start={cursor}&limit=100")
            if not res.get("success"):
                for peer in list(self.known_peers.values())[:3]:
                    ep = str(peer.get("endpoint", "")).rstrip("/")
                    p_res = self.request(f"/p2p/blocks?start={cursor}&limit=50", base_url=ep, timeout=4.0)
                    if p_res.get("success") and p_res.get("blocks"):
                        self._verify_and_store_blocks(p_res["blocks"])
                        break
                break

            data = res.get("data", {})
            self.network_height = int(data.get("total_blocks", self.network_height))
            blocks = data.get("blocks", [])
            if not blocks:
                break
            # Mainnet blocks below POW_HARDENING_HEIGHT were mined at difficulty 3. The seed reports today's difficulty,
            # which would reject them; it only matters for local test networks with a lower one.
            if not self._verify_and_store_blocks(blocks, difficulty=min(3, int(data.get("difficulty", 3))) if self.dev_mode else 3):
                if not reorg_attempted and self.reorg_to_common_ancestor():
                    reorg_attempted = True
                    cursor = self.local_height
                    continue
                break
            cursor = self.local_height
            if len(blocks) < 100 or self.local_height >= self.network_height:
                break

        self.synced = self.local_height >= max(1, self.network_height) and self.integrity_ok
        self.sync_photos()

        if self.synced and self.local_height > 0:
            self.submit_latest_attestation()

        if self.wallet_address.startswith("BCT"):
            bal_res = self.request(f"/api/v1/balance/{self.wallet_address}")
            if bal_res.get("success"):
                self.wallet_balance = float(bal_res.get("data", {}).get("balance", 0.0))
            else:
                local_bal, _, _ = self.local_calc_balance_and_nonce(self.wallet_address)
                self.wallet_balance = local_bal

    def submit_latest_attestation(self):
        if not self.keys.get("private_key"):
            return
        with self.chain_lock:
            if not self.chain_by_index:
                return
            tip_idx = max(self.chain_by_index.keys())
            if tip_idx <= self.last_attested_index or tip_idx <= int(getattr(self, "_attest_backoff_tip", -1)):
                return
            tip_photos = self._photo_refs(self.chain_by_index[tip_idx])
            tip_hash = str(self.chain_by_index[tip_idx]["hash"]).lower()

        if any(self.read_photo(media_id) is None for media_id in tip_photos):
            return  # An attestation also confirms that this node holds the block's photos.

        # Anti-Self-Equivocation Lockfile: persist (height -> block_hash) BEFORE signing so restarts never double-sign a height
        att_lock_path = os.path.join(self.home_dir, "attested_heights.json")
        attested_map: Dict[str, str] = {}
        try:
            if os.path.exists(att_lock_path):
                with open(att_lock_path, "r", encoding="utf-8") as af:
                    loaded_att = json.load(af)
                    if isinstance(loaded_att, dict):
                        attested_map = loaded_att
        except Exception:
            attested_map = {}
        prev_signed_hash = attested_map.get(str(tip_idx))
        if prev_signed_hash and prev_signed_hash.lower() != tip_hash:
            return  # Refuse to sign conflicting block hash at same height (protects validator stake from slashing!)
        attested_map[str(tip_idx)] = tip_hash
        if len(attested_map) > 5000:
            keep_keys = sorted(attested_map.keys(), key=lambda k: int(k) if str(k).isdigit() else 0)[-2000:]
            attested_map = {k: attested_map[k] for k in keep_keys}
        try:
            tmp_att = f"{att_lock_path}.tmp"
            with open(tmp_att, "w", encoding="utf-8") as af:
                json.dump(attested_map, af)
            os.replace(tmp_att, att_lock_path)
        except Exception:
            pass

        ts = round(time.time(), 3)
        att_net, att_gen16 = self._attest_chain_context()
        if att_gen16:
            # Network/genesis-bound attestation: cannot be replayed as slashing evidence on another chain.
            msg = f"ATTEST:{att_net}:{att_gen16}:{self.node_id}:{tip_idx}:{tip_hash}:{ts}"
        else:
            msg = f"ATTEST:{self.node_id}:{tip_idx}:{tip_hash}:{ts}"
        sig = self._sign_auth(msg)
        res = self.request(
            "/api/v1/nodes/attest",
            data={
                "node_id": self.node_id,
                "miner_address": self.wallet_address,
                "block_index": tip_idx,
                "block_hash": tip_hash,
                "public_key": self.keys["public_key"],
                "signature": sig,
                "timestamp": ts,
            },
            method="POST",
        )
        if res.get("success"):
            self.last_attested_index = tip_idx
            self._attest_backoff_tip = -1
            self._attest_status_note = "Active Validator Quorum (40%)"
            self.blocks_attested = int(res.get("data", {}).get("blocks_attested", self.blocks_attested + 1))
        else:
            err_msg = str(res.get("message", "") or "")
            low_msg = err_msg.lower()
            if any(k in low_msg for k in ("stake", "collateral", "slashed", "burned")):
                self._attest_backoff_tip = tip_idx
                self._attest_status_note = "Observer (Stake < 1,000 BCT for 40% Quorum)" if ("stake" in low_msg or "collateral" in low_msg) else err_msg[:64]

    # ── Real Local CPU Proof-of-Work Miner ───────────────────────
    def mine_template_locally(self) -> bool:
        if not self.keys.get("private_key"):
            return False

        expected_miner = _normalize_bct_address(
            str(getattr(self, "miner_address", "") or getattr(self, "wallet_address", "") or "")
        )
        qs = urllib.parse.urlencode({"miner_address": expected_miner or self.wallet_address, "node_id": self.node_id})
        tpl_res = self.request(f"/api/v1/mining/template?{qs}")
        if not tpl_res.get("success"):
            return False

        tpl = tpl_res.get("data") or {}
        if tpl.get("empty") or not tpl.get("transactions"):
            return False

        txs = tpl["transactions"]
        for media_id in self._photo_refs(tpl):
            if self.read_photo(media_id) is None:
                data = self.fetch_photo(media_id)
                if not data or not self._store_photo(media_id, data):
                    return False  # Never build a block whose photos are not available.
        if expected_miner:
            tpl_miner = _normalize_bct_address(str(tpl.get("miner", "") or ""))
            if tpl_miner and tpl_miner != expected_miner:
                logger.warning(
                    f"[TEMPLATE_SECURITY] Rejected seed mining template: tpl['miner']={tpl_miner} != {expected_miner}"
                )
                return False
            mining_rew_txs = [
                t for t in txs
                if isinstance(t, dict) and str(t.get("tx_type", "")) == "mining_reward"
            ]
            if mining_rew_txs:
                for rt in mining_rew_txs:
                    r_snd = str(rt.get("sender", "") or "").strip()
                    r_rec = _normalize_bct_address(str(rt.get("receiver", "") or ""))
                    try:
                        r_amt = float(rt.get("amount", 0.0) or 0.0)
                    except (TypeError, ValueError):
                        r_amt = 0.0
                    if r_snd != TREASURY_ADDRESS or r_rec != expected_miner or not math.isfinite(r_amt) or r_amt <= 0:
                        logger.warning(
                            f"[TEMPLATE_SECURITY] Rejected seed mining template: mining_reward pays {r_rec or 'NONE'} instead of {expected_miner}"
                        )
                        return False
            else:
                has_other_rewards = any(
                    isinstance(t, dict) and str(t.get("tx_type", "")) in ("validator_reward", "observer_reward")
                    for t in txs
                )
                bd = tpl.get("reward_breakdown") if isinstance(tpl.get("reward_breakdown"), dict) else {}
                try:
                    bd_total = float(bd.get("total_reward", 0.0) or 0.0)
                    bd_prop = float(bd.get("proposer_reward", 0.0) or 0.0)
                except (TypeError, ValueError):
                    bd_total, bd_prop = 0.0, 0.0
                if has_other_rewards or bd_total > 0 or bd_prop > 0:
                    logger.warning(
                        f"[TEMPLATE_SECURITY] Rejected seed mining template: reward pool present without mining_reward for {expected_miner}"
                    )
                    return False

        for _t in txs:
            if isinstance(_t, dict) and _t.get("tx_hash"):
                self.local_mempool_by_short_id[str(_t["tx_hash"])[:16]] = _t
        if len(self.local_mempool_by_short_id) > 5000:
            self.local_mempool_by_short_id.clear()
        blk_ver_tpl = int(tpl.get("version", 2) or 2)
        try:
            computed_merkle = compute_merkle_root(
                [calculate_tx_hash_dict(t, include_signature=(blk_ver_tpl >= 3)) for t in txs]
            )
        except ValueError:
            return False
        if computed_merkle != str(tpl["merkle_root"]).lower():
            return False

        difficulty = int(tpl.get("difficulty", 3))
        target_prefix = "0" * difficulty
        miner_payout = expected_miner or self.wallet_address
        candidate = {
            "index": int(tpl["index"]),
            "version": int(tpl.get("version", 2)),
            "merkle_root": computed_merkle,
            "miner": miner_payout,
            "transactions": txs,
            "previous_hash": str(tpl["previous_hash"]),
            "timestamp": tpl["timestamp"],
            "nonce": 0,
        }

        # High-Performance PoW Engine (GPU OpenCL / Multi-Worker CPU)
        if getattr(self, "_last_mining_index", -1) != candidate["index"]:
            self._mining_nonce_offset = 0
            self._last_mining_index = candidate["index"]
        current_offset = getattr(self, "_mining_nonce_offset", 0)

        ok, winning_nonce, solved_hash, hr = self.miner_engine.solve_pow(
            candidate, target_difficulty=difficulty, max_nonces=1_000_000, start_nonce=current_offset
        )
        self.last_hashrate_hs = hr

        if not ok or not solved_hash:
            self._mining_nonce_offset = (current_offset + 1_000_000) % 1_000_000_000
            return False

        self._mining_nonce_offset = 0

        candidate["nonce"] = winning_nonce
        candidate["hash"] = solved_hash
        sig_msg = f"SUBMIT_BLOCK:{candidate['index']}:{solved_hash}:{candidate['nonce']}:{miner_payout}"
        sig = self._sign_auth(sig_msg)

        submit_res = self.request(
            "/api/v1/mining/submit",
            data={
                "node_id": self.node_id,
                "public_key": self.keys["public_key"],
                "signature": sig,
                "hashrate_hs": self.last_hashrate_hs,
                "block": candidate,
            },
            method="POST",
        )
        if submit_res.get("success"):
            receipt = submit_res.get("data", {})
            reward = float(receipt.get("miner_reward", 0.0))
            val_pool = float(receipt.get("validator_pool_reward", 0.0))
            self.blocks_mined += 1
            self.proposer_rewards = round(self.proposer_rewards + reward, 8)
            self.wallet_balance = float(receipt.get("miner_balance", self.wallet_balance + reward))
            self._verify_and_store_blocks([candidate])
            self.gossip_block_to_peers(candidate)
            print(
                f"\n >>> [POW BLOCK #{candidate['index']} SEALED] "
                f"Proposer: +{reward:.6f} BCT | Validator Pool: +{val_pool:.6f} BCT "
                f"({self.last_hashrate_hs:,.0f} H/s) <<< \n"
            )
            return True
        return False

    def _build_compact_block(self, block_dict: dict) -> dict:
        txs = block_dict.get("transactions", [])
        prefilled = []
        short_ids = []
        tx_by_sid = {}
        if txs:
            prefilled.append({"index": 0, "tx": txs[0]})
            for tx in txs[1:]:
                tx_hash = tx.get("tx_hash", "") or calculate_tx_hash_dict(tx)
                sid = tx_hash[:16]
                short_ids.append(sid)
                tx_by_sid[sid] = tx
                self.local_mempool_by_short_id[sid] = tx

        return {
            "compact_version": 1,
            "header": {
                "index": int(block_dict.get("index", 0)),
                "version": int(block_dict.get("version", 2)),
                "merkle_root": str(block_dict.get("merkle_root", "")),
                "miner": str(block_dict.get("miner", "")),
                "previous_hash": str(block_dict.get("previous_hash", "")),
                "timestamp": block_dict.get("timestamp", 0.0),
                "nonce": int(block_dict.get("nonce", 0)),
                "difficulty": int(block_dict.get("difficulty", 3)),
                "hash": str(block_dict.get("hash", "")),
                "validator_quorum": block_dict.get("validator_quorum", []),
            },
            "prefilled_transactions": prefilled,
            "short_ids": short_ids,
            "transactions_by_short_id": tx_by_sid,
            "total_transactions": len(txs),
        }

    def gossip_block_to_peers(self, block_dict: dict):
        compact_data = self._build_compact_block(block_dict)

        def _relay_to_peer(ep: str):
            # v2.6.0 Compact Block Relay first (~90% bandwidth reduction); fall back to full block only if peer rejects/lacks endpoint
            res = self.request(
                endpoint="/p2p/gossip/compact_block",
                data={"compact_block": compact_data, "node_id": self.node_id},
                method="POST",
                base_url=ep,
                timeout=2.5,
            )
            if not res.get("success") and not res.get("_blocked"):
                self.request(
                    endpoint="/p2p/gossip/block",
                    data={"block": block_dict},
                    method="POST",
                    base_url=ep,
                    timeout=2.5,
                )

        for _nid, peer in list(self.known_peers.items())[:15]:
            if peer.get("is_genesis"):
                continue
            ep = str(peer.get("endpoint", "")).rstrip("/")
            if ep.startswith("http"):
                threading.Thread(target=_relay_to_peer, args=(ep,), daemon=True).start()

    def print_status(self):
        os.system("cls" if os.name == "nt" else "clear")
        print("=" * 74)
        print(f"   LOCKTRACE DECENTRALIZED VALIDATOR, POW MINER & WEB SERVER (v{VERSION})")
        print("=" * 74)
        print(f" Node ID          : {self.node_id}")
        print(f" Node Name        : {self.name} ({self.location})")
        if self.enable_web:
            print(f" Local Web Wallet : http://127.0.0.1:{self.port}")
            if self.host == "0.0.0.0":
                print(f" Server / LAN URL : http://{self.lan_ip}:{self.port} (Public/LAN RPC & Web)")
            print(f" Frontend Guard   : {self.frontend_status_msg}")
        else:
            print(f" Local P2P Server : http://{self.host}:{self.port}/p2p/status (--no-web)")
        print(f" Known P2P Peers  : {len(self.known_peers)} active peers")
        print("-" * 74)
        if self.payout_address and self.payout_address != self.keys["address"]:
            print(f" Payout Wallet    : {self.payout_address} (Mining & Quorum Rewards Destination)")
            print(f" Node Signing Key : {self.keys['address']}")
        else:
            print(f" Validator Wallet : {self.wallet_address}")
        print(f" Wallet Vault     : {os.path.join(self.home_dir, 'miner_wallet.json')}")
        print(f" Wallet Balance   : {self.wallet_balance:.8f} BCT")
        print(f" PoW Blocks Mined : {self.blocks_mined} (50% Proposer Share: +{self.proposer_rewards:.6f} BCT)")
        att_lbl = self._attest_status_note or "Eligible for 40% Active Validator Quorum Pool"
        print(f" Blocks Attested  : {self.blocks_attested} ({att_lbl})")
        print(f" Local Hashrate   : {self.last_hashrate_hs:,.0f} H/s (SHA-256 v2 Merkle)")
        print(f" Mining Engine    : {'Disabled (Observer Role)' if self.is_observer_only else self.miner_engine_info.get('active_engine')}")
        if self.miner_engine_info.get("gpu_available"):
            print(f" GPU Model        : {self.miner_engine_info.get('device_name')}")
        try:
            from core.native_bridge import get_engine_status
            c_eng = get_engine_status()
            print(f" Crypto Engine    : {c_eng.get('engine')}")
        except Exception:
            pass
        print(f" Sync Engine      : {self.sync_mode.upper()} (v2.7.0 State Snapshot & Compact Relay)")
        print("-" * 74)
        status_txt = "SYNCHRONIZED & ATTESTING" if self.synced else "AUTONOMOUS P2P / SYNCING"
        print(f" Consensus Status : {status_txt}")
        print(f" Archival Chain   : {self.local_height} / {max(self.local_height, self.network_height)} Verified Blocks")
        print(f" Last Heartbeat   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 74)
        if self.enable_web and not self.frontend_verified:
            print(f" {TAMPER_WARNING_TEXT}")
            print("=" * 74)
        print(" Active: Verified Web UI + P2P Gossip + PoW Proposer (50%) + Validator Quorum (40%) + Observer (10%). Ctrl+C to stop.")

    def run(self):
        print(f"[INIT] Syncing archival chain & peers from {self.seed_url}...")
        self.discover_peers()
        if self.register():
            print("[OK] Authenticated ECDSA Validator Node registered on LockTrace Mainnet!")
        else:
            print("[WARN] Running in Autonomous Decentralized P2P Mode.")
        self.sync_chain()

        if self.enable_web:
            check = self.verify_frontend_integrity(allow_bootstrap=True)
            if not check.get("verified"):
                print("\n" + "!" * 74)
                print(f" {TAMPER_WARNING_TEXT}")
                print(f" Detay: {check.get('reason')}")
                if check.get("expected_index_sha256"):
                    print(f" Beklenen SHA-256 : {check.get('expected_index_sha256')}")
                    print(f" Mevcut SHA-256   : {check.get('actual_index_sha256')}")
                print("!" * 74 + "\n")
            else:
                print(f"[OK] Frontend SHA-256 & ECDSA Signature Verified: {check['actual_index_sha256'][:24]}...")

        mode_lbl = "LOCAL-ONLY (127.0.0.1)" if self.host == "127.0.0.1" else "PUBLIC/LAN SERVER (0.0.0.0)"
        print(f"[INIT] Starting HTTP Web + P2P Listener [{mode_lbl}] on {self.host}:{self.port}...")
        self.start_p2p_server()

        if self.enable_web and self.open_browser:
            if self.frontend_verified:
                url = f"http://127.0.0.1:{self.port}"
                print(f"[WEB] Opening verified LockTrace Web Wallet at {url} ...")
                threading.Thread(target=lambda: (time.sleep(0.8), webbrowser.open(url)), daemon=True).start()
            else:
                print(f"[BLOCKED] Browser launch aborted -> {TAMPER_WARNING_TEXT}")

        tick = 0
        try:
            while self._running:
                try:
                    self.sync_chain()
                    if self.enable_web:
                        self.verify_frontend_integrity(allow_bootstrap=False)
                    if not self.is_observer_only:
                        self.mine_template_locally()
                    if tick % 2 == 0:
                        self.heartbeat()
                    if tick % 5 == 0:
                        self.discover_peers()
                    self.print_status()
                except Exception as loop_err:
                    # O12 Hardening: malformed peer/seed responses must never crash the node daemon
                    logger.warning(f"[NODE_LOOP] Recovered from tick error: {loop_err}")
                tick += 1
                time.sleep(5)
        except KeyboardInterrupt:
            self.stop()
            print("\n[INFO] LockTrace Decentralized Node stopped cleanly.")


def verify_node_runner_manifest_standalone(node_path: str, manifest: Optional[dict] = None, seed_url: str = DEFAULT_SEED) -> tuple:
    """Read-only zero-side-effect verifier for node_runner.py against Release Authority-signed node_integrity.json."""
    if manifest is None:
        local_manifest = os.path.join(os.path.dirname(os.path.abspath(node_path)), "frontend", "node_integrity.json")
        if os.path.exists(local_manifest):
            try:
                with open(local_manifest, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
            except Exception:
                manifest = None
        if manifest is None and seed_url:
            try:
                req = urllib.request.Request(
                    f"{seed_url.rstrip('/')}/node_integrity.json",
                    headers={"User-Agent": f"LockTraceNode/{VERSION}"},
                )
                with urllib.request.urlopen(req, timeout=6.0) as resp:
                    manifest = json.loads(resp.read().decode("utf-8"))
            except Exception:
                manifest = None
    if not isinstance(manifest, dict):
        return False, "node_integrity.json manifest unavailable"

    pub = str(manifest.get("authority_public_key", "")).strip()
    sig = str(manifest.get("signature", "")).strip()
    ver = str(manifest.get("version", "")).strip()
    expected_sha = str(manifest.get("node_runner_sha256", "")).strip().lower()
    if pub.lower() != RELEASE_AUTHORITY_PUBKEY.lower() or PureSecp256k1.public_key_to_address(pub) != RELEASE_AUTHORITY_ADDRESS:
        return False, "Invalid Release Authority public key in node_integrity.json"
    if ver and ver != VERSION:
        return False, f"node_integrity.json version mismatch (manifest v{ver} != node v{VERSION})"

    canonical_payload = f"LOCKTRACE_NODE_RELEASE:{ver}:{expected_sha}"
    if not PureSecp256k1.verify_sha256(RELEASE_AUTHORITY_PUBKEY, canonical_payload, sig):
        return False, "Invalid ECDSA Release Authority signature on node_integrity.json"

    with open(node_path, "rb") as f:
        actual_sha = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    if actual_sha != expected_sha:
        return False, f"node_runner.py SHA-256 mismatch (expected {expected_sha[:12]}..., got {actual_sha[:12]}...)"
    return True, f"Official LockTrace Node v{ver} verified ({actual_sha[:12]}...)"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LockTrace Decentralized P2P Validator, PoW Miner & Verified Web Server")
    parser.add_argument("--name", default="", help="Custom display name for your node")
    parser.add_argument("--seed", default=DEFAULT_SEED, help="Primary seed node endpoint")
    parser.add_argument("--location", default="", help="City / Country or cloud region")
    parser.add_argument("--wallet", default="", help="Optional payout BCT wallet address")
    parser.add_argument("--private-key", "--key", "-k", default="", help="Optional 64-hex SECP256k1 private key for node signing")
    parser.add_argument("--role", default="Community Validator Peer", help="Network role")
    parser.add_argument("--port", type=int, default=5050, help="HTTP Web & P2P listening port (default: 5050)")
    parser.add_argument("--host", default="", help="Bind IP (127.0.0.1 for local-only, 0.0.0.0 for server mode)")
    parser.add_argument("--local", action="store_true", help="Run Web Frontend locally only on 127.0.0.1 (private to your PC)")
    parser.add_argument("--server", action="store_true", help="Run Web Frontend & RPC as a LAN/Public server on 0.0.0.0")
    parser.add_argument("--open", action="store_true", help="Automatically open verified Web Wallet in your default browser")
    parser.add_argument("--no-web", action="store_true", help="Disable Web Frontend hosting (headless P2P validator only)")
    parser.add_argument("--verify-frontend", action="store_true", help="Verify local frontend SHA-256 & ECDSA signature and exit")
    parser.add_argument("--public-endpoint", default="", help="Public URL (http://ip:port) for inbound P2P gossip")
    parser.add_argument("--data-dir", default="", help="Custom node storage directory")
    parser.add_argument("--miner-engine", choices=["auto", "gpu", "cpu"], default="auto", help="PoW mining acceleration engine (default: auto)")
    parser.add_argument("--sync-mode", choices=["snapshot", "full"], default="full", help="Sync mode: 'full' for archival sync from Genesis #0 (default), 'snapshot' for fast warp sync (last 1,000 blocks + verified state baseline)")
    parser.add_argument("--verify-integrity", action="store_true", help="Verify official node_runner.py SHA-256 & ECDSA Release Authority signature and exit")
    parser.add_argument("--dev", action="store_true", help="Development mode (bypasses frontend release signing check)")
    args = parser.parse_args()

    # Read-only zero-side-effect integrity check (does not create ~/.locktrace or wallet files)
    if getattr(args, "verify_integrity", False):
        ok_n, msg_n = verify_node_runner_manifest_standalone(os.path.abspath(__file__), seed_url=args.seed)
        if ok_n:
            print(f"✅ [VERIFIED] {msg_n}")
            sys.exit(0)
        else:
            print(f"⛔ [UNVERIFIED] {msg_n}")
            sys.exit(1)

    if args.local:
        bind_host = "127.0.0.1"
    elif args.server:
        bind_host = "0.0.0.0"
    elif args.host:
        bind_host = args.host
    else:
        # O14 Hardening: default to localhost-only unless --server or explicit --host is passed
        bind_host = "127.0.0.1"

    daemon = LockTraceNode(
        name=args.name,
        seed_url=args.seed,
        location=args.location,
        role=args.role,
        wallet=args.wallet,
        private_key=args.private_key,
        port=args.port,
        host=bind_host,
        public_endpoint=args.public_endpoint,
        data_dir=args.data_dir,
        enable_web=not args.no_web,
        open_browser=args.open,
        dev_mode=args.dev,
        miner_engine=args.miner_engine,
        sync_mode=args.sync_mode,
    )

    if args.verify_frontend:
        res = daemon.verify_frontend_integrity(allow_bootstrap=False)
        if res.get("verified"):
            m = res["manifest"]
            print("✅ [VERIFIED] LockTrace Frontend SHA-256 Checksum & ECDSA Release Signature Valid!")
            print(f"   Version          : v{m.get('version')}")
            print(f"   index.html SHA256: {res['actual_index_sha256']}")
            print(f"   IPFS CIDv1       : ipfs://{m.get('ipfs_cid_v1')}")
            print(f"   Signing Authority: {RELEASE_AUTHORITY_ADDRESS}")
            sys.exit(0)
        else:
            print(res.get("reason", TAMPER_WARNING_TEXT))
            if res.get("expected_index_sha256"):
                print(f"   Expected SHA-256 : {res.get('expected_index_sha256')}")
                print(f"   Actual SHA-256   : {res.get('actual_index_sha256')}")
            sys.exit(1)

    daemon.run()
