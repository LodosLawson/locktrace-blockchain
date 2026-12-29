"""
LockTrace (BCT) - Automated Cross-Chain Bridge Relayer
======================================================
Monitors verified Layer-1 lock transactions in `blockchain.db`
and automatically broadcasts `mintFromBridge` transactions on Base Mainnet.
"""

import os
import re
import time
import json
import signal
import sqlite3
import logging
import threading
import contextlib
from decimal import Decimal
from typing import Dict, Any, Optional
try:
    from web3 import Web3
    from web3.exceptions import TimeExhausted
    HAS_WEB3 = True
except ImportError:
    Web3 = None

    class TimeExhausted(TimeoutError):
        pass

    HAS_WEB3 = False

logger = logging.getLogger("LockTrace.Relayer")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

BASE_RPC_URL = os.environ.get("BASE_RPC_URL", "https://mainnet.base.org")
BASE_RPC_FALLBACKS = [
    u for u in dict.fromkeys([
        BASE_RPC_URL,
        "https://mainnet.base.org",
        "https://base-rpc.publicnode.com",
    ]) if u
]
_DEPRECATED_WBCT = {
    "0xa3c743113a41cfd0146917065d4578337bb77254",
    "0x5e5d957b240c9e4a51613f58c6c242b710519b41",
}
_raw_wbct_env = os.environ.get("WBCT_CONTRACT_ADDRESS", "").strip()
WBCT_CONTRACT = (
    "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28"
    if (not _raw_wbct_env or _raw_wbct_env.lower() in _DEPRECATED_WBCT)
    else _raw_wbct_env
)
_default_bridge_db = "/opt/blockchaint/blockchain.db" if os.path.exists("/opt/blockchaint/blockchain.db") else "blockchain.db"
_default_chain_db = "/opt/blockchaint/data/blockchain.db" if os.path.exists("/opt/blockchaint/data/blockchain.db") else (
    "data/blockchain.db" if os.path.exists("data/blockchain.db") else _default_bridge_db
)
DB_PATH = os.environ.get("BCT_DB_PATH", _default_bridge_db)
CHAIN_DB_PATH = os.environ.get("BCT_CHAIN_DB_PATH", _default_chain_db)
_default_relayer_key = (
    "/etc/locktrace-relayer/relayer_wallet.json"
    if os.path.exists("/etc/locktrace-relayer/relayer_wallet.json")
    else "/opt/blockchaint/relayer_wallet.json"
)
RELAYER_KEY_PATH = os.environ.get("RELAYER_KEY_PATH", _default_relayer_key)
CHAIN_ID = 8453  # Base Mainnet

try:
    from core.bridge import is_transient_bridge_error
except Exception:  # standalone execution fallback
    def is_transient_bridge_error(msg: str) -> bool:
        low = str(msg or "").lower()
        return any(k in low for k in ("pending", "mempool", "not yet", "confirmation", "reorg security",
                                      "network_error", "timeout", "rpc", "connect", "insufficient locked balance"))

# Conservative default circuit-breaker ceilings aligned with bridge limits (override via .env)
MAX_MINT_PER_TX_BCT = Decimal(os.environ.get("MAX_MINT_PER_TX_BCT") or os.environ.get("BCT_MAX_MINT_PER_TX") or "5000")
DAILY_MINT_LIMIT_BCT = Decimal(os.environ.get("DAILY_MINT_LIMIT_BCT", "50000"))
MAX_BASE_FEE_GWEI = float(os.environ.get("MAX_BASE_FEE_GWEI", "50.0"))

WBCT_ABI = [
    {
        "inputs": [
            {"internalType": "address", "name": "to", "type": "address"},
            {"internalType": "uint256", "name": "amount", "type": "uint256"},
            {"internalType": "string", "name": "locktraceTxHash", "type": "string"}
        ],
        "name": "mintFromBridge",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "string", "name": "txHashStr", "type": "string"}],
        "name": "processedL1Transactions",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "address", "name": "relayer", "type": "address"}],
        "name": "isBridgeRelayer",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "owner",
        "outputs": [{"internalType": "address", "name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "requiredApprovals",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "activeRelayerCount",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "payloadHash", "type": "bytes32"}],
        "name": "payloadApprovalCount",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [
            {"internalType": "bytes32", "name": "payloadHash", "type": "bytes32"},
            {"internalType": "address", "name": "relayer", "type": "address"}
        ],
        "name": "hasRelayerApproved",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "internalType": "bytes32", "name": "canonicalL1TxHash", "type": "bytes32"},
            {"indexed": True, "internalType": "address", "name": "relayer", "type": "address"},
            {"indexed": True, "internalType": "address", "name": "recipient", "type": "address"},
            {"indexed": False, "internalType": "uint256", "name": "amount", "type": "uint256"},
            {"indexed": False, "internalType": "uint256", "name": "currentApprovals", "type": "uint256"},
            {"indexed": False, "internalType": "uint256", "name": "requiredApprovals", "type": "uint256"}
        ],
        "name": "BridgeMintAttested",
        "type": "event"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "internalType": "address", "name": "sender", "type": "address"},
            {"indexed": False, "internalType": "uint256", "name": "amount", "type": "uint256"},
            {"indexed": False, "internalType": "string", "name": "locktraceRecipient", "type": "string"}
        ],
        "name": "BurnedToBridge",
        "type": "event"
    }
]


class BridgeRelayer:
    def __init__(self, db_path: str = DB_PATH, key_path: str = RELAYER_KEY_PATH, chain_db_path: str = CHAIN_DB_PATH):
        self.db_path = db_path
        self.chain_db_path = chain_db_path if os.path.exists(chain_db_path) else db_path
        self.key_path = key_path
        self._schema_ensured = False
        self._bridge_manager = None
        self._last_deep_rescan_at = 0.0
        if not HAS_WEB3:
            self.w3 = None
            self.contract = None
            self.account = None
            logger.info("web3 library not installed. BridgeRelayer is inactive on this standard node.")
            return
        self.w3 = Web3(Web3.HTTPProvider(BASE_RPC_URL, request_kwargs={"timeout": 15, "headers": {"User-Agent": "Mozilla/5.0"}}))
        self.contract = self.w3.eth.contract(address=Web3.to_checksum_address(WBCT_CONTRACT), abi=WBCT_ABI)
        self.account = self._load_or_create_wallet()

    @contextlib.contextmanager
    def _get_conn(self, write: bool = False, db_path: Optional[str] = None):
        target_path = db_path or self.db_path
        conn = sqlite3.connect(
            target_path,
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

    def _ensure_healthy_w3(self) -> bool:
        """Verifies current Web3 RPC connectivity and fails over across BASE_RPC_FALLBACKS when needed."""
        if not HAS_WEB3:
            return False
        if self.w3 is not None:
            try:
                if self.w3.is_connected():
                    return True
            except Exception:
                pass
        candidates = list(dict.fromkeys(([self.rpc_url] if getattr(self, "rpc_url", "") else []) + list(BASE_RPC_FALLBACKS)))
        for cand in candidates:
            if not cand:
                continue
            try:
                w3_cand = Web3(Web3.HTTPProvider(cand, request_kwargs={"timeout": 15}))
                if w3_cand.is_connected():
                    self.rpc_url = cand
                    self.w3 = w3_cand
                    self.contract = w3_cand.eth.contract(address=Web3.to_checksum_address(WBCT_CONTRACT), abi=WBCT_ABI)
                    logger.info(f"BridgeRelayer switched to healthy Base RPC endpoint: {cand}")
                    return True
            except Exception as e:
                logger.debug(f"Base RPC failover candidate {cand} failed: {e}")
        return self.w3 is not None

    def _load_or_create_wallet(self):
        from eth_account import Account
        # 1. Environment variable (Highest priority & zero-leakage)
        env_pk = os.environ.get("BCT_RELAYER_PRIVATE_KEY", "").strip()
        if env_pk:
            if not env_pk.startswith("0x") and len(env_pk) == 64:
                env_pk = "0x" + env_pk
            try:
                acct = Account.from_key(env_pk)
                logger.info(f"Loaded Bridge Relayer wallet from BCT_RELAYER_PRIVATE_KEY: {acct.address}")
                return acct
            except Exception as e:
                logger.error(f"Failed to load relayer key from environment variable: {e}")
                return None

        # 2. File path if explicitly configured and exists
        if self.key_path and os.path.exists(self.key_path):
            try:
                with open(self.key_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                pk = data.get("private_key", "").strip()
                if not pk.startswith("0x") and len(pk) == 64:
                    pk = "0x" + pk
                acct = Account.from_key(pk)
                logger.info(f"Loaded Bridge Relayer wallet from file {self.key_path}: {acct.address}")
                return acct
            except Exception as e:
                logger.error(f"Failed to load key from {self.key_path}: {e}")
                return None

        # 3. Fallback: Never auto-generate or write sensitive keys to disk on arbitrary nodes
        logger.info("No bridge relayer key configured (BCT_RELAYER_PRIVATE_KEY). Running in standard node mode.")
        return None

    def get_status(self) -> Dict[str, Any]:
        """Returns relayer health, balance, and authorization status."""
        # AUD17B-05: Guard against NoneType AttributeError if web3 library is missing or disconnected
        if not HAS_WEB3 or self.w3 is None:
            return {
                "status": "disabled",
                "message": "web3 library not available or initialized. Bridge relayer is inactive.",
                "contract_address": WBCT_CONTRACT,
                "connected": False
            }
        if not self.account:
            return {
                "status": "disabled",
                "message": "Relayer private key not set. Bridge relayer is inactive on this node.",
                "contract_address": WBCT_CONTRACT,
                "connected": bool(self.w3.is_connected()) if self.w3 else False
            }
        try:
            bal_wei = self.w3.eth.get_balance(self.account.address)
            bal_eth = self.w3.from_wei(bal_wei, "ether")
            is_auth = self.contract.functions.isBridgeRelayer(self.account.address).call()
            owner = self.contract.functions.owner().call()
            return {
                "relayer_address": self.account.address,
                "eth_balance": float(bal_eth),
                "is_authorized": bool(is_auth),
                "contract_owner": owner,
                "contract_address": WBCT_CONTRACT,
                "connected": self.w3.is_connected()
            }
        except Exception as e:
            logger.error(f"Failed to fetch relayer status: {e}")
            return {"error": "Failed to fetch relayer status", "relayer_address": self.account.address}

    def process_pending_locks(self) -> int:
        """Finds all verified L1 locked orders that haven't been minted on EVM yet."""
        if not self.account:
            return 0
        if not os.path.exists(self.db_path):
            return 0
        self._ensure_healthy_w3()

        # Check relayer ETH balance on Base Mainnet first
        try:
            bal_wei = self.w3.eth.get_balance(self.account.address)
            if bal_wei < self.w3.to_wei(0.000001, "ether"):
                bal_eth = float(self.w3.from_wei(bal_wei, "ether"))
                logger.warning(
                    f"Relayer has low ETH balance ({bal_eth:.8f} ETH). "
                    f"Base gas requires ~0.000001 ETH. Please fund {self.account.address} with Base ETH to resume automatic minting."
                )
                return 0
        except Exception as e:
            logger.error(f"Failed to check relayer balance: {e}")
            return 0

        self._ensure_bridge_schema()
        self._reconcile_minting_orders()
        self._reconcile_attested_orders()
        self._recheck_stalled_locks()

        now_ts = time.time()
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT bridge_id, direction, status, bct_address, evm_address, COALESCE(chain, 'base') AS chain,
                       amount_bct, net_amount, tx_hash_l1, created_at,
                       order_payload, order_signature, order_pubkey, COALESCE(retry_count, 0) AS retry_count
                FROM bridge_transactions
                WHERE status IN ('LOCKED', 'PENDING_CONFIRMATION')
                  AND direction = 'L1_TO_EVM'
                  AND lower(COALESCE(chain, 'base')) = 'base'
                  AND (tx_hash_evm IS NULL OR tx_hash_evm = '')
                  AND tx_hash_l1 IS NOT NULL
                  AND (next_retry_at IS NULL OR next_retry_at <= ?)
                ORDER BY COALESCE(next_retry_at, 0) ASC, created_at ASC
                LIMIT 10
            """, (now_ts,)).fetchall()

        if not rows:
            return 0

        logger.info(f"Found {len(rows)} pending bridge lock(s) awaiting Base EVM mint.")
        processed = 0

        for r in rows:
            bridge_id = r["bridge_id"]
            evm_dest = r["evm_address"]
            l1_hash = str(r["tx_hash_l1"] or "").strip()
            clean_l1 = l1_hash.lower()[2:] if l1_hash.lower().startswith("0x") else l1_hash.lower()

            # AUD19-01: Validate L1 tx hash format (must be 64 hex characters)
            if not re.fullmatch(r"[0-9a-f]{64}", clean_l1):
                logger.error(f"Bridge {bridge_id}: Invalid tx_hash_l1 format ({l1_hash}). Marking FAILED to unblock queue.")
                self._mark_failed(bridge_id, "Invalid L1 transaction hash format (64 hex characters expected).")
                continue

            # AUD17B-06 & AUD19-01: Direct Decimal parsing with non-positive guard
            try:
                net_amt_dec = Decimal(str(r["net_amount"]))
            except Exception:
                net_amt_dec = Decimal("0")

            if net_amt_dec <= Decimal("0"):
                logger.error(f"Bridge {bridge_id}: Non-positive net amount ({net_amt_dec}). Marking FAILED to unblock queue.")
                self._mark_failed(bridge_id, "Invalid or non-positive bridge lock amount.")
                continue

            from decimal import ROUND_DOWN as _RD
            amt_wei = int((net_amt_dec * Decimal(10 ** 18)).to_integral_value(rounding=_RD))
            if amt_wei <= 0:
                logger.error(f"Bridge {bridge_id}: amt_wei <= 0 after 18-decimal conversion. Marking FAILED.")
                self._mark_failed(bridge_id, "Invalid or zero wei amount after conversion.")
                continue

            # F-06: per-transaction cap -> human review; rolling 24h cap -> defer
            if net_amt_dec > MAX_MINT_PER_TX_BCT:
                logger.error(f"Bridge {bridge_id}: {net_amt_dec} BCT exceeds per-tx mint cap {MAX_MINT_PER_TX_BCT}. HELD for manual review.")
                self._set_status(bridge_id, "HELD", f"Amount exceeds per-transaction mint cap ({MAX_MINT_PER_TX_BCT} BCT); manual approval required.")
                continue
            if self._minted_last_24h() + net_amt_dec > DAILY_MINT_LIMIT_BCT:
                logger.warning(f"Bridge {bridge_id}: rolling 24h mint cap {DAILY_MINT_LIMIT_BCT} BCT reached. Deferring.")
                self._defer_without_penalty(bridge_id, 60.0)
                continue

            # L1 Finality & Proof-of-Reserve Vault Credit Verification:
            # Ensure lock transaction is sealed AND that minted wBCT NEVER exceeds actual BCT credited to BRIDGE_VAULT.
            try:
                with self._get_conn(db_path=self.chain_db_path) as check_conn:
                    tx_row = check_conn.execute(
                        "SELECT block_index, sender, recipient, amount, fee, tx_type, extra_json FROM tx_lookup WHERE tx_hash = ?",
                        (clean_l1,)
                    ).fetchone()
                    if not tx_row:
                        age = time.time() - float(r["created_at"] or 0)
                        if age > 7200:
                            # N-01: park (do NOT fail) so a late-sealed lock is still minted; re-checked every cycle
                            logger.warning(f"L1 lock not sealed after {int(age)}s; parking as STALLED bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                            self._set_status(bridge_id, "STALLED", "L1 lock not yet sealed; will auto-resume once confirmed.")
                        else:
                            logger.info(f"L1 lock not yet sealed; deferring mint bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                            self._defer_without_penalty(bridge_id, 15.0)
                        continue

                    # Promote PENDING_CONFIRMATION -> LOCKED once sealed in an L1 block
                    if str(r["status"] or "").upper() == "PENDING_CONFIRMATION":
                        self._set_status(bridge_id, "LOCKED", "")

                    # Strict 1:1 Proof-of-Reserve invariant: verify recipient is BRIDGE_VAULT and cap mint <= actual vault credit
                    from core.bridge import BRIDGE_VAULT_ADDRESS
                    if str(tx_row["recipient"] or "").strip() != BRIDGE_VAULT_ADDRESS:
                        logger.error(f"L1 tx recipient ({tx_row['recipient']}) is not BRIDGE_VAULT; marking FAILED bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                        self._mark_failed(bridge_id, "L1 lock transaction recipient does not match Bridge Vault.")
                        continue
                    tx_amt_dec = Decimal(str(tx_row["amount"] or "0"))
                    tx_fee_dec = Decimal(str(tx_row["fee"] or "0"))
                    actual_vault_credit = (tx_amt_dec - tx_fee_dec) if str(tx_row["tx_type"] or "") == "transfer" else tx_amt_dec
                    if actual_vault_credit <= Decimal("0"):
                        logger.error(f"Non-positive actual vault credit ({actual_vault_credit}); marking FAILED bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                        self._mark_failed(bridge_id, "Actual L1 bridge vault credit is non-positive.")
                        continue
                    if net_amt_dec > actual_vault_credit:
                        logger.warning(
                            f"Capping wBCT mint from {net_amt_dec} to actual L1 vault credit {actual_vault_credit} "
                            f"(Proof-of-Reserve invariant) bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-"
                        )
                        net_amt_dec = actual_vault_credit
                        from decimal import ROUND_DOWN as _RD
                        amt_wei = int((net_amt_dec * Decimal(10 ** 18)).to_integral_value(rounding=_RD))

                    l1_b_idx = tx_row["block_index"]
                    # v2.37.0 FAIL-CLOSED authorization: the order must carry the BCT owner's ECDSA signature over
                    # BRIDGE_ORDER:{dir}:{bct}:{evm}:{amount}:{chain}, and the sealed lock tx must come from that owner.
                    # Any missing/invalid proof HOLDS the order (never mints); exceptions fall to the outer defer handler.
                    auth_ok, auth_reason = self._verify_order_authorization(r, tx_row)
                    if not auth_ok:
                        logger.error(f"Order authorization failed ({auth_reason}); HELD bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                        self._set_status(bridge_id, "HELD", auth_reason)
                        continue
                    att_c = check_conn.execute("SELECT COUNT(*) AS c FROM block_attestations WHERE block_index = ?", (l1_b_idx,)).fetchone()["c"]
                    max_row = check_conn.execute("SELECT MAX(block_index) AS tip FROM blocks").fetchone()
                    tip_b = max_row["tip"] if max_row and max_row["tip"] is not None else l1_b_idx
                    depth = tip_b - l1_b_idx

                    # LT-02 Hardening: Strict unconditional L1 confirmation depth finality guard (no 1-attestation bypass)
                    min_l1_confs = max(1, int(os.environ.get("BRIDGE_MIN_L1_CONFIRMATIONS", "3")))
                    is_finalized = depth >= min_l1_confs
                    if not is_finalized:
                        logger.info(
                            f"Block #{l1_b_idx} awaiting L1 finality (attestations={att_c}, depth={depth}/{min_l1_confs}); "
                            f"deferring mint bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-"
                        )
                        self._defer_without_penalty(bridge_id, 15.0)
                        continue
            except Exception as _f_err:
                logger.warning(f"Could not verify L1 finality; deferring mint bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=- err={_f_err}")
                continue

            # Validate destination (reject zero address & token contract address)
            if (
                not Web3.is_address(evm_dest)
                or evm_dest.lower() == WBCT_CONTRACT.lower()
                or evm_dest.lower() == "0x0000000000000000000000000000000000000000"
            ):
                logger.warning(f"Rejecting invalid destination or token contract address ({evm_dest}) bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                self._mark_failed(bridge_id, "Invalid EVM destination address or cannot mint to token contract address.")
                continue

            logger.info(f"Minting {net_amt_dec} wBCT to {evm_dest} bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
            tx_evm = self._mint_on_base(evm_dest, amt_wei, l1_hash, bridge_id=bridge_id)

            if tx_evm:
                if tx_evm == "KEEP_MINTING":
                    logger.info(f"Keeping MINTING state pending RPC receipt/quorum reconciliation bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                elif tx_evm == "DEFER_HIGH_GAS":
                    logger.warning(f"Base fee exceeded gas ceiling; deferring without penalty bridge_id={bridge_id} tx_l1={clean_l1} tx_evm=-")
                    self._defer_without_penalty(bridge_id, 60.0)
                elif tx_evm == "ATTESTED_AWAITING_QUORUM":
                    self._set_status(bridge_id, "ATTESTED", "Attested by relayer; awaiting M-of-N quorum completion.")
                elif tx_evm == "ALREADY_PROCESSED_ON_CHAIN":
                    self._mark_completed(bridge_id, "PREVIOUSLY_MINTED_ON_BASE")
                else:
                    self._mark_completed(bridge_id, tx_evm)
                    processed += 1
                    logger.info(f"Base mint SUCCESS bridge_id={bridge_id} tx_l1={clean_l1} tx_evm={tx_evm}")
            else:
                self._schedule_backoff(bridge_id, "Transient Base mint failure; scheduled for exponential backoff retry.")

        return processed

    def _mint_on_base(self, to_address: str, amount_wei: int, l1_tx_hash: str, bridge_id: str = "") -> Optional[str]:
        try:
            # AUD18-04: Nonce & gas protection against non-positive amount
            if amount_wei <= 0:
                logger.error(f"Invalid amount_wei ({amount_wei}) for mint on Base. Aborting broadcast.")
                return None

            dest = Web3.to_checksum_address(to_address)
            raw_hash_str = str(l1_tx_hash or "").strip().lower()
            clean_l1_hash = raw_hash_str[2:] if raw_hash_str.startswith("0x") else raw_hash_str

            # AUD17B-01: Check if already processed on contract before spending any gas
            try:
                if hasattr(self.contract.functions, "processedL1Transactions"):
                    is_already_processed = self.contract.functions.processedL1Transactions(clean_l1_hash).call()
                    if is_already_processed:
                        logger.warning(f"L1 tx {clean_l1_hash[:16]} already marked processed on WrappedBlocTag. Skipping mint to avoid revert & gas drain.")
                        return "ALREADY_PROCESSED_ON_CHAIN"
            except Exception as check_err:
                logger.debug(f"Could not check processedL1Transactions on contract: {check_err}")

            # Phase 2 (#15) & Wave 4: Match WrappedBlocTag.sol _canonicalizeTxHash (32 raw bytes) + keccak256(abi.encode(to, amount, bytes32))
            try:
                if hasattr(self.contract.functions, "hasRelayerApproved") and hasattr(self.w3, "codec"):
                    if not re.fullmatch(r"[0-9a-f]{64}", clean_l1_hash):
                        return None
                    canonical_l1_hash = bytes.fromhex(clean_l1_hash)
                    payload_hash = Web3.keccak(
                        self.w3.codec.encode(["address", "uint256", "bytes32"], [dest, int(amount_wei), canonical_l1_hash])
                    )
                    if self.contract.functions.hasRelayerApproved(payload_hash, self.account.address).call():
                        logger.info(f"Relayer {self.account.address} already attested L1 tx {clean_l1_hash[:12]}; awaiting M-of-N quorum.")
                        return "ATTESTED_AWAITING_QUORUM"
            except Exception as att_err:
                logger.debug(f"Could not check hasRelayerApproved on contract: {att_err}")

            fn = self.contract.functions.mintFromBridge(dest, amount_wei, clean_l1_hash)

            # AUD17B-01: Estimate gas to verify transaction will succeed before broadcasting
            try:
                estimated_gas = fn.estimate_gas({"from": self.account.address})
                gas_limit = min(int(estimated_gas * 1.3) + 15_000, 300_000)
            except Exception as est_err:
                logger.error(f"Gas estimation failed for mintFromBridge (revert expected, aborted broadcast): {est_err}")
                return None

            nonce = self.w3.eth.get_transaction_count(self.account.address, "pending")
            
            # Fetch current Base fees (Base uses EIP-1559) with gas ceiling circuit breaker
            base_fee = self.w3.eth.get_block("latest")["baseFeePerGas"]
            max_base_fee_gwei = float(os.environ.get("MAX_BASE_FEE_GWEI", str(MAX_BASE_FEE_GWEI)))
            base_fee_gwei = float(self.w3.from_wei(base_fee, "gwei"))
            if base_fee_gwei > max_base_fee_gwei:
                logger.warning(
                    f"Base fee {base_fee_gwei:.4f} gwei exceeds MAX_BASE_FEE_GWEI={max_base_fee_gwei:.4f}; "
                    f"deferring mint bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm=-"
                )
                return "DEFER_HIGH_GAS"

            min_prio = self.w3.to_wei(0.001, "gwei")
            max_prio = self.w3.to_wei(2.0, "gwei")
            try:
                raw_prio = int(self.w3.eth.max_priority_fee)
            except Exception:
                raw_prio = min_prio
            priority_fee = max(min_prio, min(max_prio, raw_prio))
            max_fee = int(base_fee * 1.5) + priority_fee

            tx = fn.build_transaction({
                "chainId": CHAIN_ID,
                "from": self.account.address,
                "nonce": nonce,
                "maxFeePerGas": max_fee,
                "maxPriorityFeePerGas": priority_fee,
                "gas": gas_limit
            })

            signed = self.account.sign_transaction(tx)
            pre_hex = signed.hash.hex() if hasattr(signed, "hash") and signed.hash else ""
            pre_tx_hash = pre_hex if (not pre_hex or pre_hex.startswith("0x")) else f"0x{pre_hex}"
            # v2.27.0: Persist MINTING state + pre-computed tx_hash_evm BEFORE broadcasting to prevent double-mint on crash
            if bridge_id and pre_tx_hash:
                self._mark_minting(bridge_id, pre_tx_hash)

            try:
                raw_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
            except Exception as send_err:
                # If broadcast failed locally/pre-mempool, check mempool and reset MINTING -> LOCKED immediately if absent
                in_pool = False
                if pre_tx_hash:
                    try:
                        in_pool = self.w3.eth.get_transaction(pre_tx_hash) is not None
                    except Exception:
                        in_pool = False
                if bridge_id and not in_pool:
                    self._reset_minting_to_locked(bridge_id, f"Base broadcast failed before mempool: {send_err}")
                raise
            raw_hex = raw_hash.hex()
            # AUD18-04: Canonical 0x prefix enforcement on EVM transaction hash
            tx_hash_hex = raw_hex if raw_hex.startswith("0x") else f"0x{raw_hex}"
            if bridge_id and tx_hash_hex != pre_tx_hash:
                self._mark_minting(bridge_id, tx_hash_hex)
            logger.info(f"Submitted Base Tx https://basescan.org/tx/{tx_hash_hex} bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm={tx_hash_hex}")

            # Wait for receipt; on timeout keep MINTING so _reconcile_minting_orders resolves it without double-mint
            try:
                receipt = self.w3.eth.wait_for_transaction_receipt(raw_hash, timeout=30)
            except (TimeExhausted, TimeoutError) as wait_err:
                logger.warning(
                    f"Timed out waiting for Base receipt ({wait_err}); keeping MINTING for reconciliation "
                    f"bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm={tx_hash_hex}"
                )
                return "KEEP_MINTING"
            if receipt["status"] == 1:
                # Verify M-of-N quorum completion pinned to receipt blockNumber (prevents lagging RPC load-balancer false ATTESTED)
                blk_id = receipt.get("blockNumber", "latest")
                try:
                    if not self.contract.functions.processedL1Transactions(clean_l1_hash).call(block_identifier=blk_id):
                        logger.info(f"Base Tx attested L1 tx (awaiting M-of-N quorum) bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm={tx_hash_hex}")
                        return "ATTESTED_AWAITING_QUORUM"
                except Exception as q_err:
                    logger.warning(
                        f"Quorum check RPC error at block {blk_id}; keeping MINTING for next cycle reconciliation "
                        f"bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm={tx_hash_hex} err={q_err}"
                    )
                    return "KEEP_MINTING"
                return tx_hash_hex
            else:
                logger.error(f"Base transaction failed or reverted bridge_id={bridge_id} tx_l1={clean_l1_hash} tx_evm={tx_hash_hex}")
                if bridge_id:
                    self._reset_minting_to_locked(bridge_id, f"Base tx reverted: {tx_hash_hex}")
                return None

        except Exception as e:
            logger.error(f"Error executing mint on Base bridge_id={bridge_id} tx_l1={l1_tx_hash} tx_evm=- err={e}")
            return None

    @staticmethod
    def _verify_order_authorization(order, tx_row) -> "tuple[bool, str]":
        """
        Fail-closed check that the DB bridge order was authorized by the owner of the BCT wallet.
        Returns (ok, reason). Any missing or inconsistent data returns (False, reason).
        """
        from core.wallet import verify_signature, public_key_to_address, normalize_bct_address

        def _g(row, key):
            try:
                return row[key]
            except Exception:
                return None

        payload = str(_g(order, "order_payload") or "").strip()
        signature = str(_g(order, "order_signature") or "").strip()
        pubkey = str(_g(order, "order_pubkey") or "").strip()
        if not payload or not signature or not pubkey:
            return False, "Order has no stored owner signature (legacy or tampered order); manual review required."

        parts = payload.split(":")
        if len(parts) not in (7, 8) or parts[0] != "BRIDGE_ORDER" or parts[1] != "L1_TO_EVM":
            return False, "Stored order payload is malformed."
        p_bct, p_evm, p_amt, p_chain = parts[2], parts[3].lower(), parts[4], parts[5].strip().lower()
        db_chain = str(_g(order, "chain") or "base").strip().lower()
        if p_chain != "base" or db_chain != "base":
            return False, f"Order chain '{p_chain}' is not Base Mainnet ('base')."

        if not verify_signature(pubkey, payload, signature):
            return False, "Stored order signature is invalid."

        order_bct = normalize_bct_address(str(_g(order, "bct_address") or ""))
        if not order_bct or normalize_bct_address(p_bct) != order_bct:
            return False, "Order BCT address does not match the signed payload."
        if public_key_to_address(pubkey) != order_bct:
            return False, "Order public key does not match the order BCT address."

        db_evm = str(_g(order, "evm_address") or "").strip().lower()
        if not re.fullmatch(r"0x[0-9a-f]{40}", p_evm) or p_evm != db_evm:
            return False, "EVM destination does not match the owner-signed order (possible tampering)."

        q = Decimal("0.00000001")
        try:
            signed_amt = Decimal(p_amt).quantize(q)
            db_amt = Decimal(str(_g(order, "amount_bct"))).quantize(q)
        except Exception:
            return False, "Order amount is not parseable."
        if signed_amt != db_amt:
            return False, "Order amount does not match the owner-signed order."

        lock_sender = normalize_bct_address(str(_g(tx_row, "sender") or ""))
        if not lock_sender or lock_sender != order_bct:
            return False, "Sealed L1 lock sender does not match the order owner."

        extra_raw = _g(tx_row, "extra_json")
        extra = {}
        if extra_raw:
            try:
                extra = json.loads(extra_raw) if isinstance(extra_raw, str) else dict(extra_raw)
            except Exception:
                return False, "Sealed L1 lock extra_data is unreadable."
        onchain_evm = str((extra or {}).get("evm_address", "") or "").strip().lower()
        try:
            l1_block_idx = int(_g(tx_row, "block_index") or 0)
        except Exception:
            l1_block_idx = 0
        v3_binding_height = 1500
        if l1_block_idx >= v3_binding_height and not onchain_evm:
            return False, "Sealed V3+ L1 lock transaction is missing on-chain evm_address binding."
        if onchain_evm and onchain_evm != db_evm:
            return False, "EVM destination mismatch against sealed L1 transaction."
        return True, ""

    def _ensure_bridge_schema(self):
        """Ensures v2.27.0 retry/backoff & scanner tables exist on the bridge SQLite database (runs once per process)."""
        if self._schema_ensured or not os.path.exists(self.db_path):
            return
        try:
            from core.bridge import BridgeManager
            if self._bridge_manager is None:
                self._bridge_manager = BridgeManager(db_path=self.db_path)
            self._schema_ensured = True
            return
        except Exception:
            pass
        try:
            with self._get_conn(write=True) as conn:
                cols = {r[1] for r in conn.execute("PRAGMA table_info(bridge_transactions)").fetchall()}
                if "evm_log_index" not in cols:
                    conn.execute("ALTER TABLE bridge_transactions ADD COLUMN evm_log_index INTEGER NOT NULL DEFAULT 0")
                if "retry_count" not in cols:
                    conn.execute("ALTER TABLE bridge_transactions ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
                if "next_retry_at" not in cols:
                    conn.execute("ALTER TABLE bridge_transactions ADD COLUMN next_retry_at REAL NOT NULL DEFAULT 0.0")
                for _c in ("order_payload", "order_signature", "order_pubkey"):
                    if _c not in cols:
                        conn.execute(f"ALTER TABLE bridge_transactions ADD COLUMN {_c} TEXT")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS bridge_scanner_state (
                        chain TEXT PRIMARY KEY,
                        last_scanned_block INTEGER NOT NULL DEFAULT 0,
                        updated_at REAL NOT NULL DEFAULT 0.0
                    )
                """)
            self._schema_ensured = True
        except Exception as e:
            logger.debug(f"Bridge schema check skipped: {e}")

    def _defer_without_penalty(self, bridge_id: str, delay_seconds: float = 15.0):
        """Advances next_retry_at briefly without incrementing retry_count so deferred orders never starve the LIMIT 10 queue."""
        with self._get_conn(write=True) as conn:
            conn.execute(
                "UPDATE bridge_transactions SET next_retry_at = ? WHERE bridge_id = ?",
                (time.time() + max(5.0, float(delay_seconds)), bridge_id),
            )

    def _mark_minting(self, bridge_id: str, tx_hash_evm: str):
        with self._get_conn(write=True) as conn:
            conn.execute(
                "UPDATE bridge_transactions SET status = 'MINTING', tx_hash_evm = ?, updated_at = ? WHERE bridge_id = ?",
                (tx_hash_evm, time.time(), bridge_id),
            )

    def _reset_minting_to_locked(self, bridge_id: str, note: str = ""):
        with self._get_conn(write=True) as conn:
            conn.execute(
                "UPDATE bridge_transactions SET status = 'LOCKED', tx_hash_evm = NULL, error_message = ?, updated_at = ? WHERE bridge_id = ?",
                (str(note)[:255] or None, time.time(), bridge_id),
            )

    def _schedule_backoff(self, bridge_id: str, error_msg: str = ""):
        """Increments retry_count atomically and schedules exponential backoff (15s .. 3600s) so failing orders never block the queue."""
        with self._get_conn(write=True) as conn:
            row = conn.execute("SELECT COALESCE(retry_count, 0) FROM bridge_transactions WHERE bridge_id = ?", (bridge_id,)).fetchone()
            prev = int(row[0]) if row else 0
            new_count = prev + 1
            delay = min(3600, 15 * (2 ** min(new_count - 1, 8)))
            now_t = time.time()
            conn.execute(
                "UPDATE bridge_transactions SET retry_count = ?, next_retry_at = ?, error_message = ?, updated_at = ? WHERE bridge_id = ?",
                (new_count, now_t + delay, str(error_msg)[:255] or None, now_t, bridge_id),
            )

    def _reconcile_minting_orders(self):
        """v2.27.0: Reconciles in-flight MINTING orders after a crash/timeout before broadcasting any new tx."""
        if not self.w3 or not os.path.exists(self.db_path):
            return
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT bridge_id, tx_hash_l1, tx_hash_evm, updated_at FROM bridge_transactions "
                "WHERE status = 'MINTING' AND direction = 'L1_TO_EVM' ORDER BY updated_at ASC LIMIT 20"
            ).fetchall()

        for r in rows:
            bid = r["bridge_id"]
            tx_evm = str(r["tx_hash_evm"] or "").strip()
            raw_l1 = str(r["tx_hash_l1"] or "").strip().lower()
            clean_l1 = raw_l1[2:] if raw_l1.startswith("0x") else raw_l1
            age = time.time() - float(r["updated_at"] or 0.0)
            try:
                if tx_evm:
                    try:
                        rcpt = self.w3.eth.get_transaction_receipt(tx_evm)
                    except Exception:
                        rcpt = None
                    if rcpt is not None:
                        if int(rcpt.get("status", 0)) == 1:
                            try:
                                processed_on_chain = bool(self.contract.functions.processedL1Transactions(clean_l1).call())
                            except Exception as q_err:
                                logger.warning(f"Deferring MINTING reconciliation for {bid} due to quorum RPC error: {q_err}")
                                continue
                            if processed_on_chain:
                                self._mark_completed(bid, tx_evm)
                            else:
                                self._set_status(bid, "ATTESTED", "Attested by relayer; awaiting M-of-N quorum completion.")
                            continue
                        else:
                            self._reset_minting_to_locked(bid, f"Previous Base mint tx reverted ({tx_evm[:16]}).")
                            self._schedule_backoff(bid, "Previous Base mint tx reverted; scheduled for retry.")
                            continue
                # If no receipt after 180s, verify contract & mempool state (fail-closed on RPC errors)
                if age > 180:
                    try:
                        if clean_l1 and self.contract.functions.processedL1Transactions(clean_l1).call():
                            self._mark_completed(bid, tx_evm or "PREVIOUSLY_MINTED_ON_BASE")
                            continue
                    except Exception as c_err:
                        logger.warning(f"Deferring MINTING timeout reset for {bid} due to RPC error: {c_err}")
                        continue
                    if tx_evm and age < 900:
                        try:
                            mempool_tx = self.w3.eth.get_transaction(tx_evm)
                        except Exception:
                            mempool_tx = None
                        if mempool_tx is not None and mempool_tx.get("blockNumber") is None:
                            logger.info(f"Bridge {bid}: Base tx {tx_evm[:16]} still pending in mempool ({int(age)}s); keeping MINTING.")
                            continue
                    self._reset_minting_to_locked(bid, "Timed out awaiting Base receipt; re-queued with backoff.")
                    self._schedule_backoff(bid, "Timed out awaiting Base receipt; re-queued with backoff.")
            except Exception as ex:
                logger.warning(f"Failed reconciling MINTING order {bid}: {ex}")

    def _reconcile_attested_orders(self) -> int:
        """v2.27.2: Re-checks ATTESTED orders against Base contract and flips them to COMPLETED once quorum/RPC catches up."""
        if not self.w3 or not self.contract or not os.path.exists(self.db_path):
            return 0
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT bridge_id, tx_hash_l1, tx_hash_evm FROM bridge_transactions "
                "WHERE status = 'ATTESTED' AND direction = 'L1_TO_EVM' AND tx_hash_l1 IS NOT NULL "
                "ORDER BY updated_at ASC LIMIT 25"
            ).fetchall()

        completed = 0
        for r in rows:
            bid = r["bridge_id"]
            raw_l1 = str(r["tx_hash_l1"] or "").strip().lower()
            clean_l1 = raw_l1[2:] if raw_l1.startswith("0x") else raw_l1
            tx_evm = str(r["tx_hash_evm"] or "").strip()
            if not clean_l1:
                continue
            try:
                if bool(self.contract.functions.processedL1Transactions(clean_l1).call()):
                    self._mark_completed(bid, tx_evm or "PREVIOUSLY_MINTED_ON_BASE")
                    completed += 1
                    logger.info(f"ATTESTED order verified processed on Base -> marked COMPLETED bridge_id={bid} tx_l1={clean_l1} tx_evm={tx_evm}")
            except Exception as ex:
                logger.debug(f"Deferring ATTESTED reconciliation bridge_id={bid} tx_l1={clean_l1} tx_evm={tx_evm} err={ex}")
        return completed

    def scan_and_enqueue_base_burns(self, max_blocks_per_cycle: int = 2000) -> int:
        """
        v2.27.0: Autonomous Base Mainnet eth_getLogs scanner for BurnedToBridge events.
        Ensures users whose browser closed or who used multicall/EIP-7702 are automatically
        enqueued for L1 unlock with (tx_hash_evm, evm_log_index) uniqueness.
        """
        if not os.path.exists(self.db_path):
            return 0
        self._ensure_bridge_schema()
        try:
            from core.bridge import _call_base_rpc, scan_base_burn_logs, BridgeManager
        except Exception as imp_err:
            logger.debug(f"Burn scanner skipped (import error): {imp_err}")
            return 0

        b_res = _call_base_rpc({"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 10}, primary_rpc=BASE_RPC_URL, timeout=8)
        if not b_res or not b_res.get("result"):
            return 0
        latest_blk = int(b_res["result"], 16)
        min_confs = max(1, int(os.environ.get("MIN_EVM_CONFIRMATIONS", "12")))
        safe_tip = max(0, latest_blk - min_confs)
        try:
            safe_blk_res = _call_base_rpc(
                {"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": ["safe", False], "id": 12},
                primary_rpc=BASE_RPC_URL,
                timeout=8,
            )
            if isinstance(safe_blk_res, dict) and isinstance(safe_blk_res.get("result"), dict) and safe_blk_res["result"].get("number"):
                safe_tip = min(safe_tip, int(safe_blk_res["result"]["number"], 16))
        except Exception:
            pass

        with self._get_conn() as conn:
            row = conn.execute("SELECT last_scanned_block FROM bridge_scanner_state WHERE chain = 'base'").fetchone()
            last_scanned = int(row[0]) if row else 0

        now_scan = time.time()
        deep_rescan_due = (last_scanned > 0) and (now_scan - self._last_deep_rescan_at >= 900.0)
        if last_scanned <= 0:
            # First run: start scanning from recent 500-block window so we don't scan from genesis
            last_scanned = max(0, safe_tip - 500)
        if safe_tip <= last_scanned and not deep_rescan_due:
            return 0

        # Re-scan overlap window (20 blocks normally, 450 blocks ~15 min periodically; idempotent on (tx_hash_evm, evm_log_index))
        overlap = 450 if deep_rescan_due else 20
        scan_from = max(1, last_scanned - overlap) if last_scanned > overlap else (last_scanned + 1)
        span = max(1, int(max_blocks_per_cycle))
        scan_to = min(safe_tip, scan_from + span - 1)
        if scan_to < scan_from:
            return 0

        ok, events = False, []
        # Dynamic eth_getLogs block-range halving + single-endpoint RPC failover (try_fallbacks=False avoids O(N^2) retries)
        cur_span = scan_to - scan_from + 1
        while cur_span >= 1:
            cur_to = min(safe_tip, scan_from + cur_span - 1)
            for rpc_candidate in BASE_RPC_FALLBACKS:
                if rpc_candidate != BASE_RPC_URL:
                    try:
                        fb_tip = _call_base_rpc(
                            {"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 11},
                            primary_rpc=rpc_candidate,
                            timeout=6,
                            try_fallbacks=False,
                        )
                    except TypeError:
                        fb_tip = _call_base_rpc(
                            {"jsonrpc": "2.0", "method": "eth_blockNumber", "params": [], "id": 11},
                            primary_rpc=rpc_candidate,
                            timeout=6,
                        )
                    if not fb_tip or not fb_tip.get("result"):
                        continue
                    try:
                        if int(fb_tip["result"], 16) - min_confs < cur_to:
                            continue
                    except Exception:
                        continue
                ok, events = scan_base_burn_logs(
                    scan_from,
                    cur_to,
                    rpc_url=rpc_candidate,
                    wbct_contract=WBCT_CONTRACT,
                    try_fallbacks=False,
                )
                if ok:
                    scan_to = cur_to
                    break
            if ok:
                break
            if cur_span <= 25:
                break
            cur_span = max(25, cur_span // 2)
        if not ok:
            logger.debug(f"Base eth_getLogs scan failed for blocks {scan_from}..{scan_to}; will retry next cycle.")
            return 0

        if deep_rescan_due:
            self._last_deep_rescan_at = now_scan

        enqueued = 0
        if events:
            if self._bridge_manager is None:
                self._bridge_manager = BridgeManager(db_path=self.db_path)
            bm = self._bridge_manager
            for ev in events:
                recip = str(ev.get("recipient") or "").strip()
                amt = float(ev.get("amount_bct") or 0.0)
                sender = str(ev.get("sender") or "").strip()
                txh = str(ev.get("tx_hash") or "").strip().lower()
                log_idx = int(ev.get("log_index", 0) or 0)
                if not (re.match(r"^BCT[0-9a-fA-F]{40}$", recip) and not re.match(r"^BCT0{40}$", recip, re.IGNORECASE)):
                    continue
                if amt < 1.0 or not txh:
                    continue
                res = bm.create_bridge_order(
                    direction="EVM_TO_L1",
                    bct_address=recip,
                    evm_address=sender,
                    amount_bct=amt,
                    chain="base",
                    tx_hash_evm=txh,
                    allow_verified_burn_override=True,
                    evm_log_index=log_idx,
                )
                if res.get("success"):
                    enqueued += 1

        new_cursor = max(last_scanned, scan_to)
        with self._get_conn(write=True) as conn:
            conn.execute(
                "INSERT INTO bridge_scanner_state (chain, last_scanned_block, updated_at) VALUES ('base', ?, ?) "
                "ON CONFLICT(chain) DO UPDATE SET last_scanned_block = excluded.last_scanned_block, updated_at = excluded.updated_at",
                (new_cursor, time.time()),
            )

        if enqueued:
            logger.info(f"Base burn scanner [{scan_from}..{scan_to}]: discovered/enqueued {enqueued} BurnedToBridge event(s).")
        return enqueued

    def _set_status(self, bridge_id: str, status: str, note: str = ""):
        with self._get_conn(write=True) as conn:
            conn.execute(
                "UPDATE bridge_transactions SET status = ?, error_message = ?, updated_at = ? WHERE bridge_id = ?",
                (status, str(note)[:255] or None, time.time(), bridge_id),
            )

    def _minted_last_24h(self) -> Decimal:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT net_amount FROM bridge_transactions WHERE direction = 'L1_TO_EVM' "
                "AND status IN ('COMPLETED', 'MINTING', 'ATTESTED') AND updated_at >= ?",
                (time.time() - 86400,),
            ).fetchall()
            return sum((Decimal(str(r[0] or 0)) for r in rows), Decimal("0"))

    def _recheck_stalled_locks(self):
        """N-01: resume STALLED orders once their L1 lock tx has been sealed in a block."""
        try:
            with self._get_conn() as conn:
                rows = conn.execute(
                    "SELECT bridge_id, tx_hash_l1 FROM bridge_transactions WHERE status = 'STALLED' "
                    "AND direction = 'L1_TO_EVM' AND tx_hash_l1 IS NOT NULL ORDER BY created_at ASC LIMIT 50"
                ).fetchall()
            if not rows:
                return
            sealed_bids = []
            with self._get_conn(db_path=self.chain_db_path) as chain_conn:
                for row in rows:
                    bid, h = row["bridge_id"], row["tx_hash_l1"]
                    if chain_conn.execute("SELECT 1 FROM tx_lookup WHERE tx_hash = ?", (h,)).fetchone():
                        sealed_bids.append((bid, h))
            if sealed_bids:
                now_ts = time.time()
                with self._get_conn(write=True) as conn:
                    for bid, h in sealed_bids:
                        conn.execute(
                            "UPDATE bridge_transactions SET status = 'LOCKED', error_message = NULL, updated_at = ? "
                            "WHERE bridge_id = ?",
                            (now_ts, bid),
                        )
                        logger.info(f"Stalled lock now sealed on L1; re-queued for mint bridge_id={bid} tx_l1={h} tx_evm=-")
        except Exception as e:
            logger.warning(f"Stalled lock recheck failed: {e}")

    def _mark_completed(self, bridge_id: str, tx_hash_evm: str, tx_hash_l1: str = ""):
        with self._get_conn(write=True) as conn:
            if tx_hash_l1:
                conn.execute("""
                    UPDATE bridge_transactions
                    SET status = 'COMPLETED', tx_hash_evm = ?, tx_hash_l1 = COALESCE(NULLIF(?, ''), tx_hash_l1), updated_at = ?
                    WHERE bridge_id = ?
                """, (tx_hash_evm, tx_hash_l1, time.time(), bridge_id))
            else:
                conn.execute("""
                    UPDATE bridge_transactions
                    SET status = 'COMPLETED', tx_hash_evm = ?, error_message = NULL, updated_at = ?
                    WHERE bridge_id = ?
                """, (tx_hash_evm, time.time(), bridge_id))

    def _mark_failed(self, bridge_id: str, error_message: str):
        with self._get_conn(write=True) as conn:
            conn.execute("""
                UPDATE bridge_transactions
                SET status = 'FAILED', error_message = ?, updated_at = ?
                WHERE bridge_id = ?
            """, (str(error_message)[:255], time.time(), bridge_id))

    def process_pending_burns(self) -> int:
        """Finds EVM_TO_L1 bridge orders that need L1 unlock."""
        if not os.path.exists(self.db_path):
            return 0

        self._ensure_bridge_schema()
        now_ts = time.time()
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT bridge_id, direction, status, bct_address, evm_address,
                       amount_bct, net_amount, tx_hash_evm, COALESCE(evm_log_index, 0) AS evm_log_index,
                       COALESCE(retry_count, 0) AS retry_count
                FROM bridge_transactions
                WHERE status IN ('BURNED', 'PENDING')
                  AND direction = 'EVM_TO_L1'
                  AND tx_hash_evm IS NOT NULL AND tx_hash_evm != ''
                  AND (next_retry_at IS NULL OR next_retry_at <= ?)
                ORDER BY COALESCE(next_retry_at, 0) ASC, created_at ASC
                LIMIT 10
            """, (now_ts,)).fetchall()

        if not rows:
            return 0

        logger.info(f"Processing up to {len(rows)} pending EVM burn(s) for LockTrace L1 unlock.")
        processed = 0

        import urllib.request
        for r in rows:
            bridge_id = r["bridge_id"]
            bct_dest = str(r["bct_address"] or "").strip()
            if bct_dest.upper().startswith("BCT") and len(bct_dest) == 43:
                bct_dest = "BCT" + bct_dest[3:].lower()

            # AUD19-02: Verify against gross on-chain BurnedToBridge amount_bct (1:1 peg with Base event)
            raw_gross = r["amount_bct"]
            raw_net = r["net_amount"]
            val_to_parse = raw_gross if (raw_gross is not None and str(raw_gross).strip() != "") else raw_net
            try:
                amt_dec = Decimal(str(val_to_parse).strip())
            except Exception:
                amt_dec = Decimal("0")

            if amt_dec <= Decimal("0"):
                logger.error(f"Bridge {bridge_id}: Invalid or zero burn net amount ({amt_dec}). Marking FAILED to unblock queue.")
                self._mark_failed(bridge_id, "Invalid or zero bridge withdrawal amount.")
                continue

            amt = float(amt_dec)
            evm_hash = r["tx_hash_evm"]
            evm_sender = r["evm_address"]

            # Defense-in-depth: Reject malformed or zero burn address on L1 unlock
            if not re.match(r"^BCT[0-9a-fA-F]{40}$", bct_dest) or re.match(r"^BCT0{40}$", bct_dest, re.IGNORECASE):
                logger.error(f"Bridge {bridge_id}: Invalid or reserved BCT destination address ({bct_dest}). Aborting automatic unlock.")
                self._mark_failed(bridge_id, "FAILED_INVALID_RECIPIENT: Recipient BCT address is invalid or reserved burn address. Manual admin review required.")
                continue

            try:
                # AUD18-04: Configurable API URL for bridge claim calls
                api_base = os.environ.get("LOCKTRACE_API_URL", "http://127.0.0.1:5000").rstrip("/")
                req_data = json.dumps({
                    "evm_tx_hash": evm_hash,
                    "evm_log_index": int(r["evm_log_index"] or 0),
                    "bct_address": bct_dest,
                    "amount": amt,
                    "evm_sender": evm_sender
                }).encode("utf-8")
                req = urllib.request.Request(
                    f"{api_base}/api/v1/bridge/claim_burn",
                    data=req_data,
                    headers={"Content-Type": "application/json"}
                )
                import urllib.error
                try:
                    with urllib.request.urlopen(req, timeout=35) as resp:
                        resp_json = json.loads(resp.read().decode("utf-8"))
                        if resp_json.get("success") or (resp_json.get("data") or {}).get("already_unlocked") is True:
                            l1_txh = str((resp_json.get("data") or {}).get("l1_tx_hash") or "")
                            self._mark_completed(bridge_id, evm_hash, tx_hash_l1=l1_txh)
                            processed += 1
                            logger.info(
                                f"EVM->L1 unlock SUCCESS ({amt} BCT -> {bct_dest}) "
                                f"bridge_id={bridge_id} tx_l1={l1_txh or '-'} tx_evm={evm_hash}"
                            )
                        else:
                            msg = str(resp_json.get("message", ""))
                            low_msg = msg.lower()
                            err_code = str(resp_json.get("code", "")).upper()
                            if (
                                err_code in ("ALREADY_UNLOCKED", "ALREADY_PROCESSED", "DUPLICATE_UNLOCK")
                                or "already unlocked" in low_msg
                                or "already processed" in low_msg
                                or "already claimed" in low_msg
                                or "daha önce işlendi" in low_msg
                            ):
                                self._mark_completed(bridge_id, evm_hash)
                                logger.info(f"Bridge {bridge_id} was already processed on L1. Marked COMPLETED.")
                            elif is_transient_bridge_error(msg):
                                # AUD18-02 + v2.27.0: Backoff transient errors so queue is never blocked
                                self._schedule_backoff(bridge_id, msg)
                                logger.info(f"Bridge {bridge_id}: Awaiting confirmations ({msg[:120]}). Scheduled backoff.")
                            elif int(r["retry_count"] or 0) < 3 and "burned" not in low_msg:
                                self._schedule_backoff(bridge_id, msg)
                                logger.warning(f"Bridge {bridge_id} unlock rejected (attempt {int(r['retry_count'] or 0) + 1}/4): {msg}")
                            else:
                                self._mark_failed(bridge_id, msg)
                                logger.warning(f"Bridge {bridge_id} unlock rejected permanently: {msg}")
                except urllib.error.HTTPError as http_err:
                    err_body = ""
                    try:
                        err_body = http_err.read().decode("utf-8")
                    except Exception:
                        pass
                    logger.error(f"Bridge {bridge_id} claim_burn HTTP {http_err.code}: {err_body}")
                    msg = err_body
                    try:
                        err_json = json.loads(err_body)
                        msg = err_json.get("message", err_body)
                    except Exception:
                        pass
                    low_msg = str(msg or "").lower()
                    if (
                        "already unlocked" in low_msg
                        or "already processed" in low_msg
                        or "already claimed" in low_msg
                        or "daha önce işlendi" in low_msg
                    ):
                        self._mark_completed(bridge_id, evm_hash)
                    elif http_err.code in (400, 403, 422):
                        # AUD18-02: Do NOT mark FAILED if transaction is waiting for EVM confirmations or temporary network/reorg state
                        is_pending_conf = is_transient_bridge_error(msg)
                        if is_pending_conf:
                            self._schedule_backoff(bridge_id, msg)
                            logger.info(f"Bridge {bridge_id}: EVM tx {evm_hash[:16]} awaiting required confirmations ({msg[:120]}). Scheduled backoff.")
                        elif int(r["retry_count"] or 0) < 3 and "burned" not in low_msg:
                            self._schedule_backoff(bridge_id, f"HTTP_{http_err.code}: {msg[:200]}")
                            logger.warning(f"Bridge {bridge_id}: claim_burn HTTP {http_err.code} (attempt {int(r['retry_count'] or 0) + 1}/4); scheduled retry.")
                        else:
                            # Mark genuinely unrecoverable HTTP 400/403 (e.g. burned wallet)/422 requests as FAILED to prevent queue blockage
                            self._mark_failed(bridge_id, f"HTTP_{http_err.code}: {msg[:200]}")
                    else:
                        self._schedule_backoff(bridge_id, f"HTTP_{http_err.code}: {msg[:200]}")
                    time.sleep(1.0)
                except Exception as e:
                    self._schedule_backoff(bridge_id, str(e))
                    logger.error(f"Failed to process EVM burn {bridge_id}: {e}")
                    time.sleep(2.0)
            except Exception as e:
                logger.error(f"Error preparing EVM burn payload for {bridge_id}: {e}")

        return processed


def run_daemon(interval_seconds: int = 10):
    stop_event = threading.Event()

    def _handle_shutdown(signum, _frame):
        logger.info(f"Received shutdown signal ({signum}); stopping BridgeRelayer daemon cleanly.")
        stop_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _handle_shutdown)
        except (ValueError, OSError):
            pass

    relayer = BridgeRelayer()
    status = relayer.get_status()
    logger.info("=========================================================")
    logger.info(" LOCKTRACE AUTOMATED BRIDGE RELAYER (BASE MAINNET)")
    logger.info("=========================================================")
    logger.info(f" Relayer Address   : {status.get('relayer_address')}")
    logger.info(f" ETH Balance       : {status.get('eth_balance', 0):.6f} ETH")
    logger.info(f" Is Authorized     : {status.get('is_authorized')}")
    logger.info(f" Contract Address  : {status.get('contract_address')}")
    logger.info("=========================================================")

    if not status.get("is_authorized"):
        logger.warning(
            f"ACTION REQUIRED: Relayer wallet is NOT authorized yet. "
            f"Run setBridgeRelayer('{status.get('relayer_address')}', true) from Owner."
        )

    while not stop_event.is_set():
        try:
            relayer.process_pending_locks()
            if stop_event.is_set():
                break
            relayer.scan_and_enqueue_base_burns()
            if stop_event.is_set():
                break
            relayer.process_pending_burns()
        except Exception as ex:
            logger.error(f"Relayer loop error: {ex}")
        stop_event.wait(interval_seconds)

    logger.info("BridgeRelayer daemon stopped cleanly.")



if __name__ == "__main__":
    run_daemon()

