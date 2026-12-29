"""
BlockChainT - Master Protocol Configuration (SSOT)
==================================================
Single Source of Truth (SSOT) for all protocol constants, tokenomics,
fees, rate limits, consensus parameters, and validator thresholds.

All subsystems (core/blockchain.py, server.py, scripts, and documentation)
reference this canonical specification.
"""

import logging
import os
import secrets

# ── Automatic .env loader ─────────────────────────
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(env_path):
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip()
                    # Strip inline comments (e.g. KEY=val # comment) while preserving quotes
                    if not (v.startswith('"') or v.startswith("'")):
                        v = v.split("#")[0].strip()
                    else:
                        q = v[0]
                        end_idx = v.find(q, 1)
                        if end_idx != -1:
                            v = v[1:end_idx]
                        else:
                            v = v.strip("'\"")
                    if k and k not in os.environ:
                        os.environ[k] = v
    except Exception:
        pass


class Config:
    # ── Protocol & Version ───────────────────────────
    PROTOCOL_VERSION = "2.39.4"
    NETWORK_NAME = os.environ.get("BCT_NETWORK", "mainnet")

    # ── Anti-Stall & Resilience Parameters (v2.5.0) ───
    EMERGENCY_STALL_TIMEOUT = 120.0       # Emergency difficulty reduction activates if no block is mined for 6x target block time
    MEMPOOL_EVICTION_ENABLED = True       # Replace-by-fee (RBF): higher-fee transactions evict lower-fee ones when mempool is full
    ACTIVE_RAM_BLOCK_WINDOW = 2000        # Active block window kept in RAM (older blocks queried from SQLite)

    # ── Compact Block & State Snapshot Parameters (v2.6.0 & v2.7.0) ──
    COMPACT_BLOCKS_ENABLED = True         # P2P Compact Block Relay (~90% bandwidth savings)
    STATE_SNAPSHOT_WINDOW = 1000          # Recent block window verified during fast snapshot sync
    GPU_MINING_ENABLED = True             # OpenCL / CUDA GPU mining acceleration

    # ── Security (LT-SRV-01 Defense-In-Depth Protection) ──
    _insecure_defaults = {"change_me_in_production", "change_me", "admin", "123456", "secret", "password"}
    _raw_secret = os.environ.get("BCT_SECRET_KEY", "").strip()
    _raw_admin = os.environ.get("BCT_ADMIN_KEY", "").strip()

    _ephemeral_secret = not _raw_secret or _raw_secret.lower() in _insecure_defaults
    _ephemeral_admin = not _raw_admin or _raw_admin.lower() in _insecure_defaults
    SECRET_KEY = secrets.token_hex(32) if _ephemeral_secret else _raw_secret
    ADMIN_API_KEY = secrets.token_hex(32) if _ephemeral_admin else _raw_admin
    if _ephemeral_secret or _ephemeral_admin:
        logging.getLogger(__name__).warning(
            "[CONFIG] Ephemeral random fallback generated for %s — set BCT_SECRET_KEY and BCT_ADMIN_KEY in .env for persistent multi-worker consistency.",
            ", ".join([k for k, f in (("BCT_SECRET_KEY", _ephemeral_secret), ("BCT_ADMIN_KEY", _ephemeral_admin)) if f]),
        )

    # ── Tokenomics & SocialFi Fees (BCT) ──────────────
    SPACE_POST_FEE = 0.10       # CR_SPLIT_V2 (from SOCIAL_SPLIT_HEIGHT=1509): 50% Treasury, 50% network pool (40% nodes / 10% observers)
    SPACE_LIKE_FEE = 0.01       # CR_SPLIT_V2 (from SOCIAL_SPLIT_HEIGHT=1509): 80% royalty owner, 20% network pool, 0% Treasury
    SPACE_COMMENT_FEE = 0.02    # CR_SPLIT_V2 (from SOCIAL_SPLIT_HEIGHT=1509): 80% royalty owner, 20% network pool, 0% Treasury
    PHOTO_LIKE_FEE = 0.05       # Like on a photo, from SOCIAL_SPLIT_HEIGHT
    PHOTO_COMMENT_FEE = 0.07    # Comment on a photo, from SOCIAL_SPLIT_HEIGHT
    SPACE_FOLLOW_FEE = 1.00     # 50% Creator, 30% Miner/Validator pool, 20% Treasury reserve
    POST_ROYALTY_TRANSFER_FEE = 0.50    # Single post royalty transfer (50% Treasury, 50% Validator/Miner)
    POST_ROYALTY_BULK_FEE = 1000.0      # Bulk post royalty transfer (50% Treasury, 50% Validator/Miner)
    POST_ROYALTY_MAX_PER_YEAR = 3       # Max royalty transfers per post within a rolling 365-day window
    POST_ROYALTY_WINDOW_SECONDS = 365 * 24 * 3600

    # ── Protocol Rooms (Reddit-Style Public Spaces) Fees (BCT) ──
    ROOM_CREATE_FEES = {
        "short": 50.0,          # 3-4 chars (Premium anti-squatting)
        "medium": 25.0,         # 5-8 chars (Standard)
        "standard": 10.0        # 9+ chars (Community)
    }
    ROOM_AVATAR_SEAL_FEE = 2.00 # One-time, immutable room avatar seal fee
    ROOM_TRANSFER_FEE = 0.50    # Room ownership transfer fee: 50% Treasury, 50% Miner/Validator
    ROOM_TOPIC_FEE = 0.25       # Topic creation: 30% Room Creator, 50% Treasury, 20% Miner/Validator
    ROOM_REPLY_FEE = 0.05       # Topic reply: 20% Topic Author, 20% Room Creator, 40% Treasury, 20% Miner
    ROOM_UPVOTE_FEE = 0.01      # Topic upvote: 20% Topic Author, 70% Treasury, 10% Miner/Validator

    # ── BNS Domain Registration Fees (80% Treasury / 20% Pool) ──
    BNS_FEES = {
        3: 100.0,   # 3 chars (e.g. abc.bct)
        4: 50.0,    # 4 chars (e.g. lock.bct)
        5: 10.0     # 5+ chars (e.g. trace.bct)
    }
    BNS_SET_PRIMARY_FEE = 0.05  # Primary .bct name change anti-spam fee (50% Treasury, 50% Miner/Validator)
    BNS_SET_PRICE_FEE = 0.05    # Marketplace sale price update / listing fee (50% Treasury, 50% Miner/Validator)
    BNS_OFFER_FEE = 0.05        # .bct offer placement anti-spam fee (50% Treasury, 50% Miner/Validator)
    BNS_CANCEL_OFFER_FEE = 0.01 # .bct offer cancel/reject anti-spam fee (50% Treasury, 50% Miner/Validator)
    BNS_OFFER_DEFAULT_TTL_SECONDS = 7 * 24 * 3600  # 7-day default escrowed offer TTL
    BNS_OFFER_MIN_TTL_SECONDS = 3600               # 1-hour minimum offer TTL
    BNS_OFFER_MAX_TTL_SECONDS = 30 * 24 * 3600     # 30-day maximum offer TTL

    # ── Consensus & Block Reward Distribution (3-Tier Model) ──
    REWARD_MINER_PERCENT = 50       # 50% to the PoW block proposer
    REWARD_VALIDATOR_PERCENT = 40   # 40% to active validator node pool (Validator Quorum)
    REWARD_OBSERVER_PERCENT = 10    # 10% to passive collateral stakers (Observer Staking Pool)
    BLOCK_REWARD = 0.05             # Fixed block reward (from Treasury)
    BASE_BLOCK_REWARD = 0.05        # Alias kept equal to BLOCK_REWARD for backward compatibility

    # ── Sybil Protection & Staking Tiers (Stake Limits) ───
    MIN_OBSERVER_STAKE = 100.0      # Minimum passive observer stake (100 BCT)
    MAX_OBSERVER_STAKE = 100_000.0  # Maximum passive observer stake (100,000 BCT)
    OBSERVER_PAYOUT_THRESHOLD = 0.25 # Dust-prevention payout threshold for observer rewards (0.25 BCT)
    MIN_VALIDATOR_STAKE = 1000.0    # Minimum stake required to operate as an active Validator Node
    STAKE_LOCKUP_SECONDS = 3600     # Anti-flash-staking minimum collateral lockup (1 hour)
    UNSTAKE_UNBONDING_SECONDS = int(os.environ.get("BCT_UNSTAKE_UNBONDING_SECONDS", "86400"))  # 24h post-unstake unbonding delay
    EQUIVOCATION_SLASH_PERCENT = 100 # 100% slashing on double-sign / conflicting block attestations

    # ── Dynamic Difficulty (LWMA) & Target Block Time ─────
    TARGET_BLOCK_TIME = 20.0        # Target block production interval (seconds)
    LWMA_WINDOW = 20                # Number of past blocks evaluated for difficulty adjustment
    INITIAL_DIFFICULTY = 3          # Initial (Genesis / block < 1304) PoW difficulty (hex leading zeros)
    POW_HARDENING_HEIGHT = 1304     # v2.21.0: Activation height for hardened PoW difficulty floor
    V3_CONSENSUS_HEIGHT = int(os.environ.get("BCT_V3_CONSENSUS_HEIGHT", "1500"))  # v2.30.0: Block v3 signature-committed Merkle & strict ECDSA activation height
    # v2.38.0: V4 On-Chain Attestation Validator Rewards & 100-Block Epoch Observer Pool (must match node_runner.py)
    V4_CONSENSUS_HEIGHT = int(os.environ.get("BCT_V4_CONSENSUS_HEIGHT", "2000"))
    # v2.39.0: on-chain photos and the new post/like/comment fee split. Never change it after this block exists.
    SOCIAL_SPLIT_HEIGHT = int(os.environ.get("BCT_SOCIAL_SPLIT_HEIGHT", "1509"))
    V4_OBSERVER_EPOCH_BLOCKS = 100              # Deterministic observer pool payout interval (every 100 blocks)
    V4_OBSERVER_MIN_EPOCH_BLOCKS = 10           # Minimum staked blocks within an epoch to earn pro-rata observer share
    V4_ATTESTATION_WINDOW_BLOCKS = 3            # On-chain ECDSA attestation validity window (N-1 .. N-3)
    V4_SOLO_VALIDATOR_START_PERCENT = 40        # Solo validator starting pool share (%) before decay
    V4_SOLO_VALIDATOR_MIN_PERCENT = 25          # Solo validator floor (%) after -1%/block decay
    V4_SOLO_VALIDATOR_WEEK_BLOCKS = 30240       # ~1 week (20s/block) before solo decay counter resets
    V4_PROPOSER_BASE_PERCENT = 45               # Proposer base share (%) when block includes 0 validator attestations
    V4_PROPOSER_ATTESTATION_BONUS_PERCENT = 5   # Extra proposer share (%) when block includes >= 1 valid attestation
    HARDENED_BASE_DIFFICULTY = 5    # Base PoW difficulty for blocks >= 1304 (~1.05M hashes / block)
    HARDENED_MIN_DIFFICULTY = 4     # Minimum PoW difficulty for blocks >= 1304 even during stall recovery (~65.5K hashes)
    MAX_DIFFICULTY = 8              # LWMA dynamic difficulty ceiling (~4.3B hashes)
    FINALITY_QUORUM_RATIO = 2.0 / 3.0  # Validator attestation quorum ratio required for finalized checkpoints (66.7%)

    # ── Anti-Spam & Per-Action Cooldowns (Seconds) ────
    ACTION_COOLDOWNS = {
        "space_like": 0,        # Like: instant (0s) - mempool duplicate-like & IP limits active
        "space_comment": 5,     # Comment: 5 seconds
        "transfer": 3,          # Transfer: 3 seconds
        "space_post": 10,       # Post: 10 seconds
        "bns_register": 10,     # BNS register: 10 seconds
        "bns_set_primary": 5,   # Set primary BNS: 5 seconds
        "bns_set_price": 5,     # Update sale price: 5 seconds
        "bns_offer": 5,         # BNS offer: 5 seconds
        "bns_cancel_offer": 3,  # BNS cancel offer: 3 seconds
        "space_follow": 3,      # Follow: 3 seconds
        "space_royalty_transfer": 10,     # Single post royalty transfer: 10 seconds
        "space_royalty_transfer_all": 30, # Bulk post royalty transfer: 30 seconds
        "validator_stake": 10,            # Stake collateral: 10 seconds
        "validator_unstake": 10,          # Unstake collateral: 10 seconds
        "room_create": 15,      # Room creation: 15 seconds
        "room_set_avatar": 10,  # Room avatar seal: 10 seconds
        "room_transfer": 10,    # Room transfer: 10 seconds
        "room_topic": 10,       # Topic creation: 10 seconds
        "room_reply": 5,        # Topic reply: 5 seconds
        "room_upvote": 0,       # Topic upvote: instant (0s) - duplicate-vote & IP limits active
        "avatar_mint": 3        # Avatar mint: 3 seconds
    }

    # ── Cross-Chain Bridge Security ───────────────────
    MIN_EVM_CONFIRMATIONS = 12   # Minimum confirmations required for Base Mainnet reorg protection
    _DEPRECATED_WBCT_CONTRACTS = {
        "0xa3c743113a41cfd0146917065d4578337bb77254",
        "0x5e5d957b240c9e4a51613f58c6c242b710519b41",
    }
    _env_wbct = os.environ.get("WBCT_CONTRACT_ADDRESS", "").strip()
    WBCT_CONTRACT_ADDRESS = (
        "0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28"
        if (not _env_wbct or _env_wbct.lower() in _DEPRECATED_WBCT_CONTRACTS)
        else _env_wbct
    )
    BASE_RPC_URL = os.environ.get("BASE_RPC_URL", "https://mainnet.base.org")

    # ── Pricing & Trade Limits ────────────────────────
    BCT_PER_USD = float(os.environ.get("BCT_PER_USD", "100.0"))       # 1 USD = 100 BCT
    BCT_PRICE_USD = float(os.environ.get("BCT_PRICE_USD", "0.01"))    # 1 BCT = $0.01
    MIN_BUY_USD = 1.0
    MAX_BUY_USD = 10_000.0

    # ── Rate Limiting (General HTTP) ──────────────────
    RATE_LIMIT_DEFAULT = "120/minute"
    RATE_LIMIT_WALLET_CREATE = "10/minute;50/hour"
    RATE_LIMIT_TRANSACTION = "60/minute;500/hour"
    RATE_LIMIT_QUERY = "300/minute"

    # ── Server & Database ─────────────────────────────
    DB_PATH = os.environ.get("BCT_DB_PATH", "blockchain.db")
    HOST = os.environ.get("BCT_HOST", "0.0.0.0")
    PORT = int(os.environ.get("BCT_PORT", "5000"))
    DEBUG = os.environ.get("BCT_DEBUG", "false").lower() == "true"
    DEV_MODE = os.environ.get("BCT_DEV_MODE", "false").lower() == "true"

    # ── CORS (Production-only HTTPS origins by default; localhost enabled only in DEBUG/DEV_MODE) ──
    _prod_cors = "https://bloctag.space,https://www.bloctag.space,https://locktrace.space,https://www.locktrace.space,https://spectacular-brioche-aafb73.netlify.app"
    _dev_cors = _prod_cors + ",http://localhost:3000,http://localhost:5000,http://127.0.0.1:5000"
    CORS_ORIGINS = [
        o.strip() for o in os.environ.get(
            "BCT_CORS_ORIGINS",
            _dev_cors if (DEBUG or DEV_MODE) else _prod_cors,
        ).split(",") if o.strip()
    ]

    # ── Blockchain Mempool & Limits ───────────────────
    MIN_TRANSACTION = 3.0           # Minimum Layer-1 BCT transfer amount (temporary anti-spam floor)
    MIN_TRANSFER_FEE = 0.001        # Minimum transfer transaction fee (zero-fee abuse protection)
    MAX_TRANSACTION = 10_000_000    # Maximum single transfer amount (10M BCT)
    BRIDGE_MIN_AMOUNT = 15.0        # Bidirectional bridge minimum amount (L1 <-> Base wBCT, temporary)
    BRIDGE_MAX_AMOUNT = 50.0        # Bidirectional bridge maximum amount (L1 <-> Base wBCT, temporary)
    WELCOME_BONUS_MAX_PER_IP_24H = int(os.environ.get("BCT_WELCOME_BONUS_MAX_PER_IP_24H", "1"))
    TURNSTILE_SITE_KEY = os.environ.get("TURNSTILE_SITE_KEY", "").strip()
    TURNSTILE_SECRET_KEY = os.environ.get("TURNSTILE_SECRET_KEY", "").strip()
    MAX_PENDING_TX = 5000          # Maximum pending mempool transactions
    AUTO_MINE = True               # Automatic mining

    # ── Slashed / Banned Malicious Accounts ───────────
    SLASHED_MALICIOUS_VALIDATORS = [
        "BCT3a5f3ce88254c92f1daa43caa96c3bb0e2ca163b",
        "BCT35d240a88e37513fdd4f07e93363adb7f24c5b39",
        "BCTdc88fceb46881c318efa5e6ffc333eee931a8fbd",
        "BCTa482e0a97003f22f15afddb234cc8deb93bb1e0a",
        "BCT4a9207a5be60786264cc0653aba1a8568c91f5a0",
    ]

    # SEC-BNS: Reserved protocol namespaces barred from arbitrary public registration
    RESERVED_BNS_HANDLES = {
        "treasury", "genesis", "bridge", "vault", "admin", "system",
        "support", "official", "null", "burn", "validator", "security",
        "bct", "foundation"
    }

    # ── Logging ───────────────────────────────────────
    LOG_LEVEL = os.environ.get("BCT_LOG_LEVEL", "INFO")
    LOG_FILE = os.environ.get("BCT_LOG_FILE", "logs/blockchain.log")
