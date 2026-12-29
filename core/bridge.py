"""
LockTrace (BCT) - Cross-Chain Bridge Engine
============================================
Manages 1:1 bidirectional bridging between LockTrace Layer-1 and EVM networks
(Base Mainnet, Arbitrum One, Ethereum, and Base Sepolia).
Enables seamless wrapping to wBCT and decentralized trading on Uniswap / PancakeSwap.
"""

import os
import re
import math
import time
import json
import sqlite3
import hashlib
import logging
import threading
import contextlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List, Optional, Tuple
from core.wallet import normalize_bct_address

logger = logging.getLogger("LockTrace.Bridge")

_BASE_RPC_HEAD_CACHE: Dict[Tuple[str, str, bool], Tuple[float, Dict[str, Any]]] = {}
_BASE_RPC_HEAD_CACHE_LOCK = threading.Lock()
_BASE_RPC_HEAD_CACHE_TTL = 5.0

WBCT_OFFICIAL_CONTRACT = "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28"
BURNED_TO_BRIDGE_TOPIC = "0x3275d83b87617ce084971fb014e237c81fb767cfb2fb708a12be7ec5a6c5afd0"
BASE_RPC_FALLBACKS = [
    "https://mainnet.base.org",
    "https://base-rpc.publicnode.com",
    "https://1rpc.io/base",
    "https://base.meowrpc.com"
]


def _extract_rpc_consensus_key(
    method: str,
    res: dict,
    params: Optional[list] = None,
) -> Optional[str]:
    """Produces a deterministic fingerprint of an RPC result for multi-provider quorum verification."""
    val = res.get("result")
    if method == "eth_getTransactionReceipt":
        if not isinstance(val, dict):
            return "NULL"
        logs_fp = [
            (
                str(lg.get("address", "")).lower(),
                [str(t).lower() for t in (lg.get("topics") or [])],
                str(lg.get("data", "")).lower(),
                str(lg.get("logIndex", "")).lower(),
            )
            for lg in (val.get("logs") or [])
        ]
        return json.dumps({
            "status": str(val.get("status", "")).lower(),
            "blockNumber": str(val.get("blockNumber", "")).lower(),
            "blockHash": str(val.get("blockHash", "")).lower(),
            "to": str(val.get("to", "")).lower(),
            "logs": logs_fp,
        }, sort_keys=True)
    if method == "eth_getBlockByNumber":
        if not isinstance(val, dict):
            return "NULL"
        tag = str(params[0]).strip().lower() if isinstance(params, list) and params else ""
        if tag in ("safe", "finalized", "latest", "pending"):
            blk_num = val.get("number")
            return "TAG_BLK" if isinstance(blk_num, str) and blk_num.startswith("0x") else None
        return str(val.get("hash", "")).strip().lower()
    if method == "eth_blockNumber":
        return "BLK" if isinstance(val, str) and val.startswith("0x") else None
    return json.dumps(val, sort_keys=True)


def _call_base_rpc(
    payload: dict,
    primary_rpc: str = "https://mainnet.base.org",
    timeout: int = 10,
    require_quorum: bool = False,
    try_fallbacks: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Helper to query Base RPC with automatic failover and optional multi-provider quorum (Y2 hardening).
    When require_quorum=True on public RPC endpoints, at least 2 independent providers must agree
    on the cryptographic receipt/blockHash; conflicting responses fail closed.
    """
    def _norm_ep(u: str) -> str:
        return str(u or "").strip().rstrip("/").lower()

    norm_primary = _norm_ep(primary_rpc)
    method = str(payload.get("method", ""))
    params = payload.get("params") if isinstance(payload.get("params"), list) else None

    # Short 5s in-memory cache for Base head queries (eth_blockNumber and safe block tag)
    is_cacheable_head = (
        method == "eth_blockNumber"
        or (
            method == "eth_getBlockByNumber"
            and isinstance(params, list)
            and len(params) >= 1
            and str(params[0]).strip().lower() == "safe"
        )
    )
    head_cache_key = (method, norm_primary, bool(require_quorum))
    if is_cacheable_head:
        now_m = time.monotonic()
        with _BASE_RPC_HEAD_CACHE_LOCK:
            cached = _BASE_RPC_HEAD_CACHE.get(head_cache_key)
            if cached and (now_m - cached[0]) < _BASE_RPC_HEAD_CACHE_TTL:
                return cached[1]

    def _store_head_cache(result_obj: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if is_cacheable_head and result_obj is not None:
            now_s = time.monotonic()
            with _BASE_RPC_HEAD_CACHE_LOCK:
                if len(_BASE_RPC_HEAD_CACHE) > 64:
                    expired_keys = [
                        k for k, (ts, _) in list(_BASE_RPC_HEAD_CACHE.items())
                        if (now_s - ts) >= _BASE_RPC_HEAD_CACHE_TTL
                    ]
                    for k in expired_keys:
                        _BASE_RPC_HEAD_CACHE.pop(k, None)
                    if len(_BASE_RPC_HEAD_CACHE) > 64:
                        for k in list(_BASE_RPC_HEAD_CACHE.keys())[:16]:
                            _BASE_RPC_HEAD_CACHE.pop(k, None)
                _BASE_RPC_HEAD_CACHE[head_cache_key] = (now_s, result_obj)
        return result_obj

    norm_fallbacks = {_norm_ep(ep) for ep in BASE_RPC_FALLBACKS if ep}
    seen_norms = set()
    endpoints: List[str] = []
    candidate_pool = (
        ([primary_rpc] if primary_rpc else []) + list(BASE_RPC_FALLBACKS)
        if (try_fallbacks or require_quorum)
        else ([primary_rpc] if primary_rpc else list(BASE_RPC_FALLBACKS[:1]))
    )
    for cand in candidate_pool:
        nc = _norm_ep(cand)
        if nc and nc not in seen_norms:
            seen_norms.add(nc)
            endpoints.append(cand.strip())

    req_bytes = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": "LockTraceBridge/2.0"}

    # Private/authenticated RPCs require explicit BRIDGE_TRUSTED_PRIVATE_RPC=true to satisfy single-source trust;
    # if the private primary fails when require_quorum=True, fall through to multi-provider quorum across public fallbacks.
    trusted_private_opt_in = os.environ.get("BRIDGE_TRUSTED_PRIVATE_RPC", "").strip().lower() in ("1", "true", "yes")
    is_private_primary = bool(norm_primary) and (norm_primary not in norm_fallbacks) and trusted_private_opt_in
    min_quorum = int(os.environ.get("BRIDGE_RPC_QUORUM", "2"))

    if is_private_primary and primary_rpc:
        try:
            req = urllib.request.Request(primary_rpc.strip(), data=req_bytes, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as response:
                res = json.loads(response.read().decode("utf-8"))
                if res and "result" in res:
                    return _store_head_cache(res)
        except Exception as e:
            logger.debug(f"Trusted primary RPC {primary_rpc} failed, falling back to quorum/public pool: {e}")
        endpoints = [ep for ep in endpoints if _norm_ep(ep) != norm_primary]

    need_quorum = require_quorum and min_quorum >= 2 and len(endpoints) >= 2

    if not need_quorum:
        for ep in endpoints:
            try:
                req = urllib.request.Request(ep, data=req_bytes, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    res = json.loads(response.read().decode("utf-8"))
                    if res and "result" in res:
                        return _store_head_cache(res)
            except Exception as e:
                logger.debug(f"RPC {ep} attempt failed: {e}")
                continue
        return None

    per_rpc_timeout = min(max(1.0, float(timeout)), 5.0)
    total_deadline = time.monotonic() + 15.0

    def _query_one(ep_url: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        try:
            req = urllib.request.Request(ep_url, data=req_bytes, headers=headers)
            with urllib.request.urlopen(req, timeout=per_rpc_timeout) as response:
                res = json.loads(response.read().decode("utf-8"))
                if res and "result" in res:
                    return ep_url, res
        except Exception as exc:
            logger.debug(f"RPC {ep_url} quorum attempt failed: {exc}")
        return ep_url, None

    votes: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
    executor = ThreadPoolExecutor(max_workers=min(len(endpoints), 4), thread_name_prefix="base-rpc-quorum")
    futures = [executor.submit(_query_one, ep) for ep in endpoints]
    processed_futures = set()
    try:
        remaining = max(0.1, total_deadline - time.monotonic())
        for fut in as_completed(futures, timeout=remaining):
            if fut in processed_futures:
                continue
            batch = [fut] + [f for f in futures if f.done() and f is not fut and f not in processed_futures]
            for done_fut in batch:
                processed_futures.add(done_fut)
                try:
                    ep, res = done_fut.result()
                except Exception:
                    continue
                if not res:
                    continue
                fp = _extract_rpc_consensus_key(method, res, params=params)
                if fp is None:
                    continue
                votes.setdefault(fp, []).append((ep, res))

            non_null_fps = [k for k in votes.keys() if k != "NULL"]
            if len(non_null_fps) > 1:
                logger.error(f"[BRIDGE_QUORUM] Conflicting Base RPC responses for {method}: aborting fail-closed")
                return None

            for fp, agreeing in votes.items():
                if len(agreeing) >= min_quorum:
                    if method == "eth_blockNumber":
                        heights = [int(r["result"], 16) for _, r in agreeing]
                        out = {"jsonrpc": "2.0", "id": payload.get("id", 1), "result": hex(min(heights))}
                        return _store_head_cache(out)
                    if method == "eth_getBlockByNumber" and fp == "TAG_BLK":
                        out = min(agreeing, key=lambda item: int(item[1]["result"]["number"], 16))[1]
                        return _store_head_cache(out)
                    return _store_head_cache(agreeing[0][1])

            if time.monotonic() >= total_deadline:
                break
    except TimeoutError:
        logger.warning(f"[BRIDGE_QUORUM] Total deadline exceeded while awaiting {min_quorum}-provider consensus for {method}")
    finally:
        for f in futures:
            if not f.done():
                f.cancel()
        executor.shutdown(wait=False, cancel_futures=True)

    logger.warning(f"[BRIDGE_QUORUM] Could not reach {min_quorum}-provider consensus for {method}")
    return None


def decode_burn_log_entry(log: dict, target_contract: str = WBCT_OFFICIAL_CONTRACT) -> Optional[Dict[str, Any]]:
    """Decodes a single BurnedToBridge(address indexed sender, uint256 amount, string locktraceRecipient) log."""
    from decimal import ROUND_DOWN as _RD
    log_addr = str(log.get("address") or "").lower()
    if log_addr != (target_contract or WBCT_OFFICIAL_CONTRACT).strip().lower():
        return None
    topics = log.get("topics") or []
    if len(topics) < 2 or str(topics[0]).lower() != BURNED_TO_BRIDGE_TOPIC.lower():
        return None
    try:
        sender_addr = "0x" + str(topics[1])[-40:].lower()
        raw_data = str(log.get("data") or "")
        if raw_data.startswith("0x"):
            raw_data = raw_data[2:]
        data_bytes = bytes.fromhex(raw_data)
        if len(data_bytes) < 96:
            return None
        amount_wei = int.from_bytes(data_bytes[0:32], "big")
        str_offset = int.from_bytes(data_bytes[32:64], "big")
        if str_offset + 32 > len(data_bytes):
            return None
        str_len = int.from_bytes(data_bytes[str_offset:str_offset + 32], "big")
        if str_offset + 32 + str_len > len(data_bytes):
            return None
        recip_bytes = data_bytes[str_offset + 32:str_offset + 32 + str_len]
        recip_str = recip_bytes.decode("utf-8", errors="replace").strip()
        if recip_str.upper().startswith("BCT") and len(recip_str) == 43:
            recip_str = "BCT" + recip_str[3:].lower()

        raw_log_idx = log.get("logIndex", 0)
        if isinstance(raw_log_idx, str) and raw_log_idx.startswith("0x"):
            log_index = int(raw_log_idx, 16)
        else:
            log_index = int(raw_log_idx or 0)

        raw_blk = log.get("blockNumber", 0)
        if isinstance(raw_blk, str) and raw_blk.startswith("0x"):
            blk_num = int(raw_blk, 16)
        else:
            blk_num = int(raw_blk or 0)

        return {
            "tx_hash": str(log.get("transactionHash") or "").strip().lower(),
            "log_index": log_index,
            "block_number": blk_num,
            "block_hash": str(log.get("blockHash") or "").strip().lower(),
            "sender": sender_addr,
            "amount_wei": amount_wei,
            "amount_bct_decimal": str((Decimal(amount_wei) / Decimal(10 ** 18)).quantize(Decimal("0.00000001"), rounding=_RD)),
            "amount_bct": float((Decimal(amount_wei) / Decimal(10 ** 18)).quantize(Decimal("0.00000001"), rounding=_RD)),
            "recipient": recip_str,
        }
    except Exception as ex:
        logger.debug(f"Failed decoding burn log entry: {ex}")
        return None


def scan_base_burn_logs(
    from_block: int,
    to_block: int,
    rpc_url: str = "https://mainnet.base.org",
    wbct_contract: str = WBCT_OFFICIAL_CONTRACT,
    try_fallbacks: bool = True,
) -> Tuple[bool, List[Dict[str, Any]]]:
    """Queries Base Mainnet eth_getLogs for BurnedToBridge events in [from_block, to_block]."""
    if to_block < from_block:
        return True, []
    target_contract = (wbct_contract or WBCT_OFFICIAL_CONTRACT).strip().lower()
    rpc_payload = {
        "jsonrpc": "2.0",
        "method": "eth_getLogs",
        "params": [{
            "address": target_contract,
            "topics": [BURNED_TO_BRIDGE_TOPIC],
            "fromBlock": hex(int(from_block)),
            "toBlock": hex(int(to_block)),
        }],
        "id": 11,
    }
    try:
        res = _call_base_rpc(
            rpc_payload,
            primary_rpc=rpc_url or "https://mainnet.base.org",
            timeout=15,
            try_fallbacks=try_fallbacks,
        )
    except TypeError:
        res = _call_base_rpc(
            rpc_payload,
            primary_rpc=rpc_url or "https://mainnet.base.org",
            timeout=15,
        )
    if not res or not isinstance(res.get("result"), list):
        return False, []
    decoded = []
    for entry in res["result"]:
        if isinstance(entry, dict) and not entry.get("removed", False):
            ev = decode_burn_log_entry(entry, target_contract=target_contract)
            if ev and ev.get("tx_hash"):
                decoded.append(ev)
    return True, decoded


def verify_evm_burn_receipt(
    evm_tx_hash: str,
    expected_recipient: str,
    expected_amount: float,
    rpc_url: str = "https://mainnet.base.org",
    wbct_contract: str = WBCT_OFFICIAL_CONTRACT,
    expected_log_index: Optional[int] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Cryptographically verifies that an EVM transaction on Base Mainnet successfully executed
    and emitted a valid `BurnedToBridge(sender, amount, recipient)` event matching parameters.
    Prevents forged unlock claims on LockTrace Layer-1.
    """
    clean_hash = (evm_tx_hash or "").strip().lower()
    if not (clean_hash.startswith("0x") and len(clean_hash) == 66):
        return False, "Invalid EVM transaction hash (0x... 66 hex characters required).", {}

    target_contract = (wbct_contract or WBCT_OFFICIAL_CONTRACT).strip().lower()
    clean_recipient = (expected_recipient or "").strip()
    verify_deadline = time.monotonic() + 15.0

    def _remaining_timeout(cap: float = 5.0) -> int:
        rem = verify_deadline - time.monotonic()
        if rem <= 0.2:
            return 0
        return max(1, int(min(cap, rem)))

    t_rcpt = _remaining_timeout(5.0)
    res_data = _call_base_rpc(
        {"jsonrpc": "2.0", "method": "eth_getTransactionReceipt", "params": [clean_hash], "id": 1},
        primary_rpc=rpc_url or "https://mainnet.base.org",
        timeout=t_rcpt or 5,
        require_quorum=True,
    )

    if not res_data:
        logger.warning(f"All Base RPC connections failed while verifying burn tx {clean_hash}")
        return False, "Failed to connect to Base Mainnet RPC endpoint.", {"network_error": True}

    receipt = res_data.get("result")
    if not receipt:
        return False, "Transaction not yet confirmed or found on Base Mainnet.", {}

    # 1. Check status == 0x1
    status = receipt.get("status")
    if str(status) not in ("0x1", "1"):
        return False, "EVM transaction failed or reverted.", {}

    # 2. Check destination contract (supports direct calls and EIP-7702 / ERC-4337 Smart Account bundlers
    #    where receipt.to is the bundler/paymaster and target_contract emits the log in receipt.logs)
    to_addr = str(receipt.get("to") or "").lower()
    logs = receipt.get("logs") or []
    has_contract_log = any(str(lg.get("address") or "").lower() == target_contract for lg in logs)
    if to_addr != target_contract and not has_contract_log:
        return False, f"Transaction was not sent to the official wBCT contract ({target_contract}).", {}

    # 2b. Check EVM confirmation depth + canonical blockHash (reorg protection - LT-02 Fail-Closed Hardening)
    receipt_block = receipt.get("blockNumber")
    receipt_block_hash = str(receipt.get("blockHash") or "").strip().lower()
    if not receipt_block:
        return False, "EVM blockNumber missing from transaction receipt.", {}
    if not (receipt_block_hash.startswith("0x") and len(receipt_block_hash) == 66):
        return False, "EVM blockHash missing or invalid in transaction receipt.", {}
    confs = 0
    try:
        rb_int = int(receipt_block, 16) if isinstance(receipt_block, str) and receipt_block.startswith("0x") else int(receipt_block)
        t_blk = _remaining_timeout(5.0)
        if t_blk <= 0:
            return False, "Base RPC verification deadline exceeded; please retry shortly.", {"network_error": True}
        b_data = _call_base_rpc(
            {"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 2},
            primary_rpc=rpc_url or "https://mainnet.base.org",
            timeout=t_blk,
            require_quorum=True,
        )
        if not b_data:
            return False, "Could not verify Base EVM confirmation depth; RPC failed.", {"network_error": True}
        latest_block = int(b_data.get("result", "0x0"), 16)
        confs = (latest_block - rb_int + 1) if latest_block >= rb_int else 0
        min_confs = int(os.environ.get("MIN_EVM_CONFIRMATIONS", "12"))

        # Helper to decode matching BurnedToBridge log from receipt (used both pre-finality and post-finality)
        def _decode_burn_log(canon_hash_val: str = "") -> Optional[dict]:
            from decimal import ROUND_DOWN as _RD
            canon_expected = (
                "BCT" + clean_recipient[3:].lower()
                if clean_recipient.upper().startswith("BCT") and len(clean_recipient) == 43
                else clean_recipient
            )
            expected_wei = int((Decimal(str(expected_amount)) * Decimal(10 ** 18)).to_integral_value(rounding=_RD))
            for log in (receipt.get("logs") or []):
                ev = decode_burn_log_entry(log, target_contract=target_contract)
                if not ev:
                    continue
                if expected_log_index is not None and ev["log_index"] != int(expected_log_index):
                    continue
                if ev["recipient"] == canon_expected and abs(ev["amount_wei"] - expected_wei) <= 10 ** 10:
                    return {
                        "sender": ev["sender"],
                        "amount_bct": ev["amount_bct"],
                        "recipient": ev["recipient"],
                        "log_index": ev["log_index"],
                        "block_number": receipt.get("blockNumber"),
                        "block_hash": canon_hash_val or receipt_block_hash,
                        "confirmations": confs,
                        "required": min_confs,
                    }
            return None

        if confs < min_confs:
            pre_ev = _decode_burn_log()
            meta = pre_ev if pre_ev else {"confirmations": confs, "required": min_confs}
            return False, f"EVM transaction has {confs} confirmation(s); at least {min_confs} required for reorg security.", meta

        # 2b-ii. Verify Base L2 "safe" finality head (blockNumber <= safe_block_number). FAIL-CLOSED (v2.37.0):
        # if the safe block cannot be obtained via RPC quorum, the claim is NOT accepted (retryable error).
        safe_block_num: Optional[int] = None
        try:
            t_safe = _remaining_timeout(5.0)
            if t_safe <= 0:
                return False, "Base RPC verification deadline exceeded; please retry shortly.", {"network_error": True, "confirmations": confs, "required": min_confs}
            safe_blk_res = _call_base_rpc(
                {"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": ["safe", False], "id": 4},
                primary_rpc=rpc_url or "https://mainnet.base.org",
                timeout=t_safe,
                require_quorum=True,
            )
            safe_blk = (safe_blk_res or {}).get("result") if isinstance(safe_blk_res, dict) else None
            raw_safe_num = safe_blk.get("number") if isinstance(safe_blk, dict) else None
            if isinstance(raw_safe_num, str) and raw_safe_num.startswith("0x"):
                parsed_safe = int(raw_safe_num, 16)
                if parsed_safe > 0:
                    safe_block_num = parsed_safe
            elif isinstance(raw_safe_num, int) and not isinstance(raw_safe_num, bool) and raw_safe_num > 0:
                safe_block_num = raw_safe_num
        except Exception as safe_err:
            logger.warning(f"Could not query Base 'safe' finality block: {safe_err}")
            safe_block_num = None

        if safe_block_num is None:
            return (
                False,
                "Could not verify Base safe finality block (RPC quorum unavailable); please retry shortly.",
                {"network_error": True, "confirmations": confs, "required": min_confs},
            )

        if rb_int > safe_block_num:
            pre_ev = _decode_burn_log()
            meta = pre_ev if pre_ev else {"confirmations": confs, "required": min_confs}
            meta["safe_block"] = safe_block_num
            return (
                False,
                f"EVM transaction block #{rb_int} has not yet reached Base safe finality "
                f"(safe block: #{safe_block_num}; {confs} confirmations).",
                meta,
            )

        # 2c. Verify receipt.blockHash matches the canonical Base block at receipt_block height (multi-RPC quorum)
        t_canon = _remaining_timeout(5.0)
        if t_canon <= 0:
            return False, "Base RPC verification deadline exceeded; please retry shortly.", {"network_error": True}
        canon_blk_res = _call_base_rpc(
            {"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": [hex(rb_int), False], "id": 3},
            primary_rpc=rpc_url or "https://mainnet.base.org",
            timeout=t_canon,
            require_quorum=True,
        )
        canon_blk = (canon_blk_res or {}).get("result") if isinstance(canon_blk_res, dict) else None
        if not isinstance(canon_blk, dict) or not canon_blk.get("hash"):
            return False, "Could not verify canonical Base block hash; RPC failed.", {"network_error": True}
        canonical_hash = str(canon_blk.get("hash") or "").strip().lower()
        if canonical_hash != receipt_block_hash:
            logger.warning(f"Base reorg/hash mismatch for burn tx {clean_hash}: receipt={receipt_block_hash}, canonical={canonical_hash}")
            return False, "EVM receipt blockHash does not match canonical Base block (reorg protection).", {"reorg_detected": True}
    except Exception as e:
        logger.warning(f"Could not verify confirmation depth: {e}")
        return False, "Could not verify Base EVM confirmation depth; reorg guard failed.", {"network_error": True}

    matched_event = _decode_burn_log(canonical_hash)
    if not matched_event:
        return False, (
            "Valid wBCT BurnedToBridge event matching recipient or amount was not found in transaction receipt."
        ), {}

    return True, "Verified", matched_event

_TRANSIENT_BRIDGE_MARKERS = (
    "pending", "mempool", "not yet", "confirmation", "reorg",
    "network_error", "timeout", "timed out", "rpc", "connect",
    "insufficient locked balance", "bekleniyor",
)


def is_transient_bridge_error(msg: str) -> bool:
    """F-08: Errors that are retryable (unconfirmed / mempool / RPC / reserve) must never mark an order FAILED."""
    low = str(msg or "").lower()
    return any(k in low for k in _TRANSIENT_BRIDGE_MARKERS)


BRIDGE_VAULT_ADDRESS = "BCT_BRIDGE_VAULT_000000000000000000000000000000000"
SUPPORTED_CHAINS = {
    "base": {
        "name": "Base Mainnet (Coinbase L2)",
        "short_name": "Base Mainnet (8453)",
        "chain_id": 8453,
        "chain_id_hex": "0x2105",
        "is_testnet": False,
        "explorer": "https://basescan.org",
        "contract_address": WBCT_OFFICIAL_CONTRACT,
        "uniswap_url": f"https://app.uniswap.org/#/swap?chain=base&outputCurrency={WBCT_OFFICIAL_CONTRACT}",
        "uniswap_pool_url": "https://app.uniswap.org/#/pool?chain=base",
        "sourcify_url": f"https://repo.sourcify.dev/8453/{WBCT_OFFICIAL_CONTRACT}",
        "recommended": True
    },
    "base-sepolia": {
        "name": "Base Sepolia (Coinbase L2 Testnet)",
        "short_name": "Base Sepolia Testnet (84532)",
        "chain_id": 84532,
        "chain_id_hex": "0x14a34",
        "is_testnet": True,
        "explorer": "https://sepolia.basescan.org",
        "contract_address": WBCT_OFFICIAL_CONTRACT,
        "uniswap_url": "https://app.uniswap.org/#/swap?chain=base_sepolia",
        "recommended": False
    },
    "arbitrum": {
        "name": "Arbitrum One (L2)",
        "short_name": "Arbitrum One (42161)",
        "chain_id": 42161,
        "chain_id_hex": "0xa4b1",
        "is_testnet": False,
        "explorer": "https://arbiscan.io",
        "contract_address": "",
        "uniswap_url": "https://app.uniswap.org/#/swap?chain=arbitrum",
        "uniswap_pool_url": "https://app.uniswap.org/#/pool?chain=arbitrum",
        "recommended": False
    }
}

MIN_BRIDGE_AMOUNT = 15.00  # Temporary 2-way minimum bridge limit (15 BCT)
MAX_BRIDGE_AMOUNT = 50.00  # Temporary 2-way maximum bridge limit (50 BCT; will be lifted in the future)
BRIDGE_FEE_RATE = 0.002    # 0.2% bridge protocol fee (covers EVM gas costs)


class BridgeManager:
    def __init__(self, db_path: str = "blockchain.db"):
        self.db_path = db_path
        self._init_db()

    @staticmethod
    def _max_mint_per_tx() -> float:
        raw = os.environ.get("BCT_MAX_MINT_PER_TX") or os.environ.get("MAX_MINT_PER_TX_BCT") or "5000"
        return float(raw)

    @staticmethod
    def _is_resumable_hold_reason(reason: str) -> bool:
        low = str(reason or "").strip().lower()
        blocked_tokens = (
            "mismatch",
            "mint cap",
            "does not match",
            "tampering",
            "malformed",
            "invalid",
            "unreadable",
        )
        return not any(tok in low for tok in blocked_tokens)

    @contextlib.contextmanager
    def _get_connection(self, write: bool = False):
        conn = sqlite3.connect(
            self.db_path,
            timeout=30.0,
            isolation_level=None if write else "",
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        try:
            if write:
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    yield conn
                    conn.execute("COMMIT;")
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK;")
                    raise
            else:
                with conn:
                    yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS bridge_transactions (
                    bridge_id TEXT PRIMARY KEY,
                    direction TEXT NOT NULL,           -- L1_TO_EVM or EVM_TO_L1
                    status TEXT NOT NULL,              -- PENDING, LOCKED, MINTED, COMPLETED, FAILED
                    bct_address TEXT NOT NULL,
                    evm_address TEXT NOT NULL,
                    chain TEXT NOT NULL DEFAULT 'base',
                    amount_bct REAL NOT NULL,
                    fee_bct REAL NOT NULL DEFAULT 0.0,
                    net_amount REAL NOT NULL,
                    tx_hash_l1 TEXT,
                    tx_hash_evm TEXT,
                    voucher_sig TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    error_message TEXT,
                    evm_log_index INTEGER NOT NULL DEFAULT 0,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    next_retry_at REAL NOT NULL DEFAULT 0.0,
                    order_payload TEXT,
                    order_signature TEXT,
                    order_pubkey TEXT
                );
            """)
            # v2.27.0 live schema migrations for existing SQLite databases
            existing_cols = {
                row["name"] for row in conn.execute("PRAGMA table_info(bridge_transactions)").fetchall()
            }
            if "evm_log_index" not in existing_cols:
                conn.execute("ALTER TABLE bridge_transactions ADD COLUMN evm_log_index INTEGER NOT NULL DEFAULT 0;")
            if "retry_count" not in existing_cols:
                conn.execute("ALTER TABLE bridge_transactions ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0;")
            if "next_retry_at" not in existing_cols:
                conn.execute("ALTER TABLE bridge_transactions ADD COLUMN next_retry_at REAL NOT NULL DEFAULT 0.0;")
            # v2.37.0: persist the owner-signed bridge order so the relayer can verify authorization (fail-closed)
            for _col in ("order_payload", "order_signature", "order_pubkey"):
                if _col not in existing_cols:
                    conn.execute(f"ALTER TABLE bridge_transactions ADD COLUMN {_col} TEXT;")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS bridge_scanner_state (
                    chain TEXT PRIMARY KEY,
                    last_scanned_block INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL DEFAULT 0.0
                );
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bridge_bct_addr ON bridge_transactions (bct_address);
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bridge_evm_addr ON bridge_transactions (evm_address);
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_bridge_status ON bridge_transactions (status);
            """)
            # Replace legacy tx_hash_evm-only unique index with (lower(tx_hash_evm), evm_log_index) for multi-burn support
            conn.execute("DROP INDEX IF EXISTS idx_bridge_unique_evm_claim;")
            conn.execute("DROP INDEX IF EXISTS idx_bridge_unique_evm_claim_lower;")
            try:
                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_unique_evm_claim_log
                    ON bridge_transactions (lower(tx_hash_evm), COALESCE(evm_log_index, 0))
                    WHERE direction = 'EVM_TO_L1' AND tx_hash_evm IS NOT NULL AND tx_hash_evm != '';
                """)
            except sqlite3.IntegrityError as ie:
                logger.critical(f"Bridge DB unique index idx_bridge_unique_evm_claim_log could not be created (duplicate rows exist): {ie}")
            try:
                conn.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_bridge_unique_l1_lock
                    ON bridge_transactions (lower(tx_hash_l1))
                    WHERE direction = 'L1_TO_EVM' AND tx_hash_l1 IS NOT NULL AND tx_hash_l1 != '';
                """)
            except sqlite3.IntegrityError as ie:
                logger.critical(f"Bridge DB unique index idx_bridge_unique_l1_lock could not be created (duplicate rows exist): {ie}")

    def get_bridge_config(self) -> Dict[str, Any]:
        """Returns public parameters, active contracts, and limits for the bridge."""
        raw_env = os.environ.get("WBCT_CONTRACT_ADDRESS", "").strip()
        deprecated = {
            "0xa3c743113a41cfd0146917065d4578337bb77254",
            "0x5e5d957b240c9e4a51613f58c6c242b710519b41",
        }
        contract_addr = (
            WBCT_OFFICIAL_CONTRACT
            if (not raw_env or raw_env.lower() in deprecated)
            else raw_env
        )
        return {
            "bridge_vault_address": BRIDGE_VAULT_ADDRESS,
            "wbct_contract_address": contract_addr if contract_addr else WBCT_OFFICIAL_CONTRACT,
            "supported_chains": SUPPORTED_CHAINS,
            "default_chain": "base",
            "min_amount": MIN_BRIDGE_AMOUNT,
            "max_amount": MAX_BRIDGE_AMOUNT,
            "fee_rate": BRIDGE_FEE_RATE,
            "conversion_ratio": "1 BCT = 1 wBCT (1:1 Peg)",
            "operational": True
        }

    def create_bridge_order(
        self,
        direction: str,
        bct_address: str,
        evm_address: str,
        amount_bct: float,
        chain: str = "base",
        tx_hash_l1: str = "",
        tx_hash_evm: str = "",
        allow_verified_burn_override: bool = False,
        evm_log_index: int = 0,
        l1_confirmed: bool = True,
        order_payload: str = "",
        order_signature: str = "",
        order_pubkey: str = "",
    ) -> Dict[str, Any]:
        """
        Registers an intent or record to bridge BCT <-> wBCT.
        """
        direction = direction.upper().strip()
        if direction not in ("L1_TO_EVM", "EVM_TO_L1"):
            return {"success": False, "error": "Invalid bridge direction. Must be L1_TO_EVM or EVM_TO_L1"}

        clean_bct = normalize_bct_address(bct_address)
        clean_evm = (evm_address or "").strip().lower()

        if not (clean_bct.startswith("BCT") and len(clean_bct) == 43):
            return {"success": False, "error": "Invalid LockTrace BCT address format"}

        if not re.fullmatch(r"0x[0-9a-f]{40}", clean_evm):
            return {"success": False, "error": "Invalid EVM destination address (0x + 40 hex chars required)"}

        wbct_addr_lower = str(WBCT_OFFICIAL_CONTRACT or "").strip().lower()
        if clean_evm == "0x0000000000000000000000000000000000000000" or clean_evm == wbct_addr_lower:
            return {"success": False, "error": "Invalid EVM destination address (zero address or wBCT token contract not allowed)"}

        if isinstance(amount_bct, bool) or not isinstance(amount_bct, (int, float)) or not math.isfinite(amount_bct):
            return {"success": False, "error": "Bridge amount must be a finite number"}

        try:
            amt_dec = Decimal(str(amount_bct)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
        except Exception:
            return {"success": False, "error": "Bridge amount is not parseable"}
        amount_bct = float(amt_dec)

        # Enforce temporary 15-50 BCT limit on both directions for orders;
        # only bypass when recording an already-executed & verified on-chain EVM burn so user funds are never stranded.
        if not (direction == "EVM_TO_L1" and allow_verified_burn_override):
            if amt_dec < Decimal(str(MIN_BRIDGE_AMOUNT)):
                return {"success": False, "error": f"Temporary bridge limit: minimum amount is {MIN_BRIDGE_AMOUNT:.2f} BCT (both directions; this limit will be lifted in the future)."}

            if amt_dec > Decimal(str(MAX_BRIDGE_AMOUNT)):
                return {"success": False, "error": f"Temporary bridge limit: maximum amount is {MAX_BRIDGE_AMOUNT:.2f} BCT per transfer (both directions; this limit will be lifted in the future)."}
        elif amt_dec < Decimal("1.0"):
            return {"success": False, "error": "Minimum EVM->L1 burn amount is 1.00 BCT."}

        chain = (chain or "base").lower().strip()
        if chain != "base":
            return {"success": False, "error": f"Unsupported or inactive bridge chain '{chain}'. Only 'base' (Base Mainnet) is currently active."}

        if direction == "EVM_TO_L1":
            fee = 0.0
            net = float(amt_dec)
        else:
            fee_dec = (amt_dec * Decimal(str(BRIDGE_FEE_RATE))).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)
            net_dec = amt_dec - fee_dec
            fee = float(fee_dec)
            net = float(net_dec)
        now = time.time()

        tx_hash_l1 = (tx_hash_l1 or "").strip().lower()
        tx_hash_evm = (tx_hash_evm or "").strip().lower()
        clean_log_idx = max(0, int(evm_log_index or 0))

        # Atomic deduplication + INSERT inside a single SQLite transaction (prevents TOCTOU race)
        def _validate_existing_evm(ex: dict) -> Dict[str, Any]:
            if str(ex.get("direction", "")).upper() != direction:
                return {
                    "success": False,
                    "error": f"This EVM transaction hash already belongs to a {ex.get('direction')} order and cannot be used for {direction}."
                }
            if str(ex.get("bct_address", "")).lower() != clean_bct.lower():
                return {
                    "success": False,
                    "error": "This EVM transaction hash is already bound to a different LockTrace wallet."
                }
            return {"success": True, "data": ex}

        def _validate_existing_l1(ex: dict) -> Dict[str, Any]:
            if (str(ex.get("bct_address", "")).lower() != clean_bct.lower()
                    or str(ex.get("evm_address", "")).lower() != clean_evm):
                return {"success": False, "error": "This Layer-1 lock transaction is already bound to a different bridge order."}
            return {"success": True, "data": ex}

        # Generate unique deterministic bridge identifier
        seed_str = f"{direction}:{clean_bct}:{clean_evm}:{amount_bct}:{clean_log_idx}:{now}:{os.urandom(8).hex()}"
        bridge_id = f"brg_{hashlib.sha256(seed_str.encode('utf-8')).hexdigest()[:24]}"

        if direction == "EVM_TO_L1":
            status = "BURNED" if tx_hash_evm else "PENDING"
        else:
            if tx_hash_l1:
                status = "LOCKED" if l1_confirmed else "PENDING_CONFIRMATION"
            else:
                status = "PENDING"

        try:
            with self._get_connection(write=True) as conn:
                if tx_hash_evm:
                    existing = conn.execute(
                        "SELECT * FROM bridge_transactions WHERE lower(tx_hash_evm) = lower(?) AND COALESCE(evm_log_index, 0) = ? LIMIT 1",
                        (tx_hash_evm, clean_log_idx)
                    ).fetchone()
                    if existing:
                        return _validate_existing_evm(dict(existing))
                if tx_hash_l1:
                    existing = conn.execute(
                        "SELECT * FROM bridge_transactions WHERE lower(tx_hash_l1) = lower(?) LIMIT 1",
                        (tx_hash_l1,)
                    ).fetchone()
                    if existing:
                        return _validate_existing_l1(dict(existing))
                conn.execute("""
                    INSERT INTO bridge_transactions (
                        bridge_id, direction, status, bct_address, evm_address, chain,
                        amount_bct, fee_bct, net_amount, tx_hash_l1, tx_hash_evm,
                        created_at, updated_at, evm_log_index,
                        order_payload, order_signature, order_pubkey
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    bridge_id, direction, status, clean_bct, clean_evm, chain,
                    amount_bct, fee, net, tx_hash_l1 or None, tx_hash_evm or None,
                    now, now, clean_log_idx,
                    (order_payload or None), (order_signature or None), (order_pubkey or None)
                ))
        except sqlite3.IntegrityError:
            with self._get_connection() as conn:
                if tx_hash_evm:
                    existing = conn.execute(
                        "SELECT * FROM bridge_transactions WHERE lower(tx_hash_evm) = lower(?) AND COALESCE(evm_log_index, 0) = ? LIMIT 1",
                        (tx_hash_evm, clean_log_idx)
                    ).fetchone()
                    if existing:
                        return _validate_existing_evm(dict(existing))
                if tx_hash_l1:
                    existing = conn.execute(
                        "SELECT * FROM bridge_transactions WHERE lower(tx_hash_l1) = lower(?) LIMIT 1",
                        (tx_hash_l1,)
                    ).fetchone()
                    if existing:
                        return _validate_existing_l1(dict(existing))
            return {"success": False, "error": "Duplicate bridge transaction detected."}

        return {
            "success": True,
            "data": {
                "bridge_id": bridge_id,
                "direction": direction,
                "status": status,
                "bct_address": clean_bct,
                "evm_address": clean_evm,
                "chain": chain,
                "amount_bct": amount_bct,
                "fee_bct": fee,
                "net_amount": net,
                "bridge_vault_address": BRIDGE_VAULT_ADDRESS,
                "instructions": (
                    f"Send exactly {amount_bct:.8f} BCT to bridge vault '{BRIDGE_VAULT_ADDRESS}' "
                    f"with extra_data.bridge_id = '{bridge_id}' to complete the lock."
                    if direction == "L1_TO_EVM" and not tx_hash_l1 else
                    "Transaction registered. Processing verification."
                )
            }
        }

    def confirm_l1_lock(self, bridge_id: str, tx_hash_l1: str) -> Dict[str, Any]:
        """Marks Layer-1 lock as confirmed after on-chain block inclusion."""
        clean_hash = (tx_hash_l1 or "").strip().lower()
        if not clean_hash:
            return {"success": False, "error": "Valid Layer-1 transaction hash is required"}

        try:
            with self._get_connection(write=True) as conn:
                row = conn.execute("SELECT * FROM bridge_transactions WHERE bridge_id = ?", (bridge_id,)).fetchone()
                if not row:
                    return {"success": False, "error": "Bridge transaction not found"}
                if row["direction"] != "L1_TO_EVM":
                    return {"success": False, "error": "Invalid bridge direction for L1 lock confirmation"}
                if row["status"] in ("COMPLETED", "FAILED"):
                    return {"success": False, "error": f"Bridge order is already {row['status']}"}

                dup = conn.execute(
                    "SELECT bridge_id FROM bridge_transactions WHERE lower(tx_hash_l1) = ? AND bridge_id != ? LIMIT 1",
                    (clean_hash, bridge_id)
                ).fetchone()
                if dup:
                    return {"success": False, "error": "This Layer-1 transaction hash is already bound to another bridge order"}

                conn.execute("""
                    UPDATE bridge_transactions
                    SET status = 'LOCKED', tx_hash_l1 = ?, updated_at = ?
                    WHERE bridge_id = ?
                """, (clean_hash, time.time(), bridge_id))
        except sqlite3.IntegrityError:
            return {"success": False, "error": "This Layer-1 transaction hash is already bound to another bridge order"}

        return {"success": True, "bridge_id": bridge_id, "status": "LOCKED"}

    def resume_held_order(
        self,
        bridge_id: str,
        order_payload: str,
        order_signature: str,
        order_pubkey: str,
        l1_confirmed: bool = True,
    ) -> Dict[str, Any]:
        """
        Attaches a fresh owner-signed BRIDGE_ORDER payload to a HELD L1_TO_EVM order
        and transitions it back to LOCKED/PENDING_CONFIRMATION so the relayer can
        cryptographically verify and mint it. Refuses cap-held or mismatch-held orders.
        """
        if not order_payload or not order_signature or not order_pubkey:
            return {"success": False, "error": "Signed order payload, signature, and public key are required."}

        max_per_tx = self._max_mint_per_tx()
        with self._get_connection(write=True) as conn:
            row = conn.execute("SELECT * FROM bridge_transactions WHERE bridge_id = ?", (bridge_id,)).fetchone()
            if not row:
                return {"success": False, "error": "Bridge transaction not found"}
            if str(row["direction"] or "").upper() != "L1_TO_EVM":
                return {"success": False, "error": "Only L1_TO_EVM orders can be resumed"}
            if str(row["status"] or "").upper() != "HELD":
                return {"success": False, "error": f"Bridge order is not HELD (current status: {row['status']})"}
            if not str(row["tx_hash_l1"] or "").strip():
                return {"success": False, "error": "Order has no Layer-1 lock transaction hash"}
            if str(row["tx_hash_evm"] or "").strip():
                return {"success": False, "error": "Order already has an EVM transaction hash"}
            if not self._is_resumable_hold_reason(str(row["error_message"] or "")):
                return {"success": False, "error": "This HELD order requires operator review and cannot be self-resumed."}
            if float(row["net_amount"] or 0.0) > max_per_tx:
                return {"success": False, "error": f"Order amount exceeds self-resume cap ({max_per_tx:g} BCT); manual review required."}

            new_status = "LOCKED" if l1_confirmed else "PENDING_CONFIRMATION"
            cols = {c[1] for c in conn.execute("PRAGMA table_info(bridge_transactions)").fetchall()}
            if "next_retry_at" in cols:
                conn.execute(
                    """
                    UPDATE bridge_transactions
                    SET status = ?,
                        order_payload = ?,
                        order_signature = ?,
                        order_pubkey = ?,
                        error_message = '',
                        next_retry_at = 0.0,
                        updated_at = ?
                    WHERE bridge_id = ? AND status = 'HELD' AND direction = 'L1_TO_EVM'
                    """,
                    (new_status, order_payload, order_signature, order_pubkey, time.time(), bridge_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE bridge_transactions
                    SET status = ?,
                        order_payload = ?,
                        order_signature = ?,
                        order_pubkey = ?,
                        error_message = '',
                        updated_at = ?
                    WHERE bridge_id = ? AND status = 'HELD' AND direction = 'L1_TO_EVM'
                    """,
                    (new_status, order_payload, order_signature, order_pubkey, time.time(), bridge_id),
                )

        return {"success": True, "bridge_id": bridge_id, "status": new_status}

    def complete_bridge(self, bridge_id: str, tx_hash_evm: str = "", tx_hash_l1: str = "") -> Dict[str, Any]:
        """Finalizes bridge order after wBCT mint or unlock with strict state transition guard."""
        allowed_source_states = {
            "PENDING", "PENDING_CONFIRMATION", "LOCKED", "MINTING",
            "ATTESTED", "BURNED", "VERIFYING", "STALLED",
        }
        with self._get_connection(write=True) as conn:
            row = conn.execute("SELECT * FROM bridge_transactions WHERE bridge_id = ?", (bridge_id,)).fetchone()
            if not row:
                return {"success": False, "error": "Bridge transaction not found"}

            cur_status = str(row["status"] or "").upper()
            if cur_status == "COMPLETED":
                return {"success": True, "bridge_id": bridge_id, "status": "COMPLETED", "already_completed": True}
            if cur_status not in allowed_source_states:
                return {"success": False, "error": f"Cannot transition bridge order from '{cur_status}' to 'COMPLETED'."}

            conn.execute("""
                UPDATE bridge_transactions
                SET status = 'COMPLETED',
                    tx_hash_evm = coalesce(?, tx_hash_evm),
                    tx_hash_l1 = coalesce(?, tx_hash_l1),
                    updated_at = ?
                WHERE bridge_id = ?
            """, (tx_hash_evm or None, tx_hash_l1 or None, time.time(), bridge_id))

        return {"success": True, "bridge_id": bridge_id, "status": "COMPLETED"}

    def get_bridge_status(self, bridge_id: str) -> Optional[Dict[str, Any]]:
        """Queries the live status and details of a bridge operation."""
        with self._get_connection() as conn:
            row = conn.execute("SELECT * FROM bridge_transactions WHERE bridge_id = ?", (bridge_id,)).fetchone()
            if not row:
                return None
            return self._public_row(row)

    @staticmethod
    def _public_row(row) -> Dict[str, Any]:
        d = dict(row)
        if d.get("status") == "HELD":
            reason = str(d.get("error_message") or "")
            d["can_resume"] = bool(
                d.get("direction") == "L1_TO_EVM" and d.get("tx_hash_l1") and not d.get("tx_hash_evm")
                and BridgeManager._is_resumable_hold_reason(reason)
                and 0 < float(d.get("net_amount") or 0) <= BridgeManager._max_mint_per_tx()
            )
        for k in ("order_payload", "order_signature", "order_pubkey"):
            d.pop(k, None)
        return d

    def history_page(self, address="", page=1, limit=20, status="", direction=""):
        """Read a stable, filtered window for the bridge activity views."""
        conditions, args = [], []
        if address:
            conditions.append("(lower(bct_address) = ? OR lower(evm_address) = ?)")
            args.extend([address.strip().lower()] * 2)
        for field, value in (("status", status), ("direction", direction)):
            if value:
                conditions.append(field + " = ?")
                args.append(value.upper())
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with self._get_connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM bridge_transactions" + where, args).fetchone()[0]
            rows = conn.execute("SELECT * FROM bridge_transactions" + where +
                                " ORDER BY created_at DESC, bridge_id DESC LIMIT ? OFFSET ?",
                                [*args, limit, (page - 1) * limit]).fetchall()
            return [self._public_row(row) for row in rows], total

    def get_history_by_address(self, address: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieves recent bridge orders for a given BCT or EVM address."""
        clean = address.strip().lower()
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM bridge_transactions
                WHERE lower(bct_address) = ? OR lower(evm_address) = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (clean, clean, limit)).fetchall()
            return [self._public_row(r) for r in rows]

    def get_all_transactions(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Retrieves recent cross-chain bridge and Base L2 wBCT operations."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM bridge_transactions
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [self._public_row(r) for r in rows]

