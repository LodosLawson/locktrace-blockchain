# BlocTag (BCT) Technical Whitepaper — v2.40.0
**A High-Throughput Hybrid Proof-of-Work, 3-Phase Atomic CAS Sequencer & Quorum-Attested Layer-1 Blockchain for Censorship-Resistant SocialFi, Decentralized Naming (.bct), and Self-Sovereign Cross-Chain DeFi**

*Version 2.40.0 — December 2026*
*Developed by LockTrace — Core Architecture Team & Decentralized Validator Community*  
*Official Mainnet Explorer:* [https://www.locktrace.space](https://www.locktrace.space)  
*Official Socials:* X: [@bloctag](https://x.com/bloctag) | Telegram Channel: [@LOCKTRACESPACE](https://t.me/LOCKTRACESPACE) | Community: [t.me/+boFrw-gPj0g5ODEy](https://t.me/+boFrw-gPj0g5ODEy) | Instagram: [@bloctag](https://www.instagram.com/bloctag) | YouTube: [@bloctag](https://youtube.com/@bloctag) | TikTok: [@bloctag](https://www.tiktok.com/@bloctag)  
*Genesis Release Authority:* `BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080`  
*Treasury Vault:* `BCT_HAZINE_0000000000000000000000000000000000000000`  
*Bridge Proof-of-Reserve Vault:* `BCT_BRIDGE_VAULT_000000000000000000000000000000000`  
*Validator Staking Vault:* `BCT_STAKE_VAULT_00000000000000000000000000000000`  
*Provable Burn Address:* `BCT0000000000000000000000000000000000000000`  
*Base Mainnet wBCT ERC-20:* `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`

---

## Abstract

Modern digital communication, identity naming, and financial settlement remain heavily monopolized by centralized platforms that impose unilateral censorship, algorithmic rent-seeking, custodial insolvency risks, and severe latency bottlenecks. Conversely, legacy Layer-1 blockchains suffer from either prohibitive gas fees, sequential execution bottlenecks that freeze user interfaces during block production, or plutocratic validator cartels.

**BlocTag (Ticker: BCT)**, developed by LockTrace, introduces a mathematically provable, high-concurrency Layer-1 blockchain protocol engineered from the ground up to unify **censorship-resistant on-chain social networking (BlocTag Space)**, **sovereign decentralized identity (`.bct` Blockchain Naming System)**, and **non-custodial decentralized finance (DeFi)** within a single zero-trust state machine.

In **Version 2.39.0**, photos become part of the blockchain itself: the photo bytes are a mandatory part of the block, a local AI model checks each photo before it is published, and creators receive 80% of every like and comment (Section 6.3).

**Version 2.36.1** built on v2.36.0's full English UI/API standardization and canonical 40% Validator Quorum APR telemetry with hardened VPS edge security (port 443 `default_server` 444 drop, single-layer Nginx CSP/security headers, Fail2ban Nginx jails, and public domain Genesis node endpoint). In **Version 2.36.0**, LockTrace delivers full English UI/API standardization, canonical 40% Validator Quorum APR telemetry, 24-hour staking unbonding, multi-RPC Base bridge quorum, and continuous protocol evolution:
0. **Burned-Wallet Royalty Redirection & Space Post Royalty Transfer (v2.14.0):** Enforced consensus-level redirection of all Space and Protocol Rooms royalties destined for permanently burned wallets directly into the Protocol Treasury (`TREASURY_ADDRESS`) with zero atomic-unit drift. Added ECDSA-signed Space Post Royalty Transfer (`space_royalty_transfer`, `0.50 BCT`, rolling 365-day cap of max **3 transfers per post**, previous-holder revocation, mempool double-transfer guard, and burned/system target rejection), plus Adaptive Abuse Shield auto-jailing and Tor exit write protection.
0. **Protocol Rooms — On-Chain Reddit-Style Public Spaces, Immutable Avatars & Creator Royalties (v2.13.0):** Launched on-chain public rooms with deterministic Special IDs (`RM-XXXXXXXX`), homoglyph-resistant unique slugs, tiered anti-squatting creation pricing (`10 / 25 / 50 BCT`), consensus-enforced one-time immutable room avatars (`+2.00 BCT`), Reddit-style Topics (`0.25 BCT`, 30% Room Creator royalty), nested Replies (`0.05 BCT`, 20% Topic Author + 20% Room Creator royalty), and Topic Upvotes (`0.01 BCT`) with exact atomic-unit conservation.
0. **Simple Mode Stitch Follower/Following Screens & Navigation, Multi-Language Internationalization & Protocol Parity (v2.12.3):** Connected dedicated Followers (`Space - Takipçiler`) and Following (`Space - Takip Edilenler`) mobile screens from Stitch project `Modern Crypto Wallet App` with real-time in-place tab switching, multi-filter carousels (All/Mutual/Verified), live username/address search, on-chain creator follow actions, profile routing, and full 8-language internationalization.
0. **Concurrency & Lock-Order Hardening, Mempool Anti-Race Shield, Cooldown DoS Mitigation & Dynamic 2-Click Drawer Navigation (v2.12.2):** Resolved AB-BA deadlock scenarios across mempool and state locks, eliminated TOCTOU nonce race conditions with atomic CAS validations, implemented adaptive sliding-window cooldown protection against P2P and faucet DoS vectors, strictly sanitized DOM injection surfaces with CSP script hash enforcement, and added touch-safe 2-click drawer navigation.
0. **Cross-Chain Bridge Mobile & PWA Optimization (v2.12.1):** Eliminated SDK recursive reset loops in mobile environments, unblocked deferred iOS/Android WebKit deep-link navigation by establishing direct user-touch gesture flows, added 1-tap direct launchers for MetaMask, Coinbase Wallet, and Trust Wallet DApp browsers, and introduced bidirectional L1 <-> Base EVM routing with 1-tap destination address population.
0. **Base L2 WrappedBlocTag Contract Migration & MetaMask SDK Direct Native Signing (v2.11.0):** Deployed the audit-hardened `WrappedBlocTag` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) on Base Mainnet with Multi-Relayer Quorum Consensus and live Uniswap v4 liquidity (`0xf38d2770...`). Integrated self-hosted MetaMask SDK (`@metamask/sdk` IIFE with Proxy private-field binding fix) and EIP-6963 multi-wallet discovery so mobile and desktop users sign `burnToBridge` transactions directly in their wallet's native signing sheet without redirecting into an in-app browser.
0. **Wallet Security & Vault Modal Mobile Alignment (v2.10.1):** Resolved DOM tree hierarchy clash in `#vault-modal` caused by duplicate closing tags, and enforced clean `flex-col` stacking on narrow mobile viewports.
0. **Dedicated Receive BCT Widget, Live Payment Radar & Profile History Stack (v2.10.0):** Dedicated `#receive-bct-modal` widget removing all sensitive private key / PIN controls from payment reception, integrated live mempool/block payment radar, and implemented `userProfileHistoryStack` with one-step back navigation and direct close controls.
1. **Space Social Multi-Follow & Web3 Action Re-Enablement (v2.9.9):** Explicitly reset `btnProfileFollow.disabled = false` in `renderUserProfileData` and `openUserProfile`, preventing the button from becoming unclickable when navigating to subsequent creator profiles after following a creator. Implemented `web3ModalTimer` tracking with `clearTimeout` and `isFollowInProgress` concurrency guard. Synchronized P2P node runner verification variants for lowercase `follow:follower:target` signatures.
1. **Wallet Negative Balance & Mempool Deduping Hardening (v2.9.8):** Confirmed-chain signature deduping in `_ensure_ledger_index` and `get_wallet_transactions` to eliminate duplicate debit race conditions. Enforced mathematical zero-floor balance clamping (`max(0, ...)`) across `core/blockchain.py`, `node_runner.py`, and frontend wallet views.
1. **Anti-Whale Transfer Ceiling & Validator Concurrency Hardening (v2.9.7):** Enforced `MAX_TRANSACTION = 10_000_000` BCT (<10% circulating supply ceiling) and `MIN_TRANSACTION = 0.01` BCT across both `core/blockchain.py:create_transaction` and `node_runner.py:handle_decentralized_write`. Mitigated zero-fee dust spam with `MIN_TRANSFER_FEE = 0.001` BCT. Hardened `execute_validator_unstake` and `execute_validator_stake` with mempool concurrency mutexes and non-positive unstake guards. Synchronized `node_runner.py` with `core/blockchain.py` on `bns_accept_offer` accounting.
1. **Zero-Custodial Server Enforcement (LT-SEC-01):** Server-side key generation and cleartext mnemonic/private-key reception (legacy Path B) permanently disabled; 100% Zero-Knowledge client-side key generation enforced.
2. **Consensus Timestamp Monotonicity & Anti-Spoofing (LT-SEC-02):** Strict block timestamp monotonicity (`cur_ts > prev_ts`) and future drift bounds (`cur_ts <= now + 120s`) enforced in `is_chain_valid` and `verify_single_block` to eliminate artificial stall-drop difficulty reduction exploits.
3. **Client-Side Vault Encryption Hardening (LT-SEC-03):** Hardened device vault encryption with per-encryption 16-byte random IVs via CSPRNG (`window.crypto.getRandomValues`) to prevent keystream reuse while maintaining backward-compatible migration.
4. **High Start-Nonce Rayon Clamping (AUD16-01):** Clamped `max_nonces` in `crates/locktrace_core/src/pow.rs` and bounded 64-bit integer ranges to eliminate empty chunk Rayon iterations and 100% CPU thread exhaustion.
5. **Prioritized Non-Empty Database Discovery (AUD16-02):** Reordered candidate database paths in `scripts/test_base_logs.py` to prioritize active `/opt/blockchaint/data/blockchain.db` over stale 0-byte databases.
6. **DOM XSS Attribute Sanitization (AUD16-03):** Replaced `escapeHtml` with `sanitizeJsAttr` across all inline `onclick` event attributes in `scripts/replace_embed.py`, `frontend/index.html`, and `templates/index.html`.
7. **P2P Compact Block Header & Duplicate ID Defense (AUD16-04):** Enforced non-empty string validation on `CompactHeader` fields (`hash`, `previous_hash`, `merkle_root`, `miner`) and eliminated duplicate transaction IDs via `HashSet` in `crates/locktrace_core/src/compact.rs`.
8. **Thirdweb 64-Hex Validation & Dual-Prefix Key Redaction (AUD16-05):** Strictly validated 64-hex private keys, ensured lowercase `0x` formatting in `thirdweb_engine.mjs`, and masked both raw 64-hex and `0x`/`0X` prefixed keys in Python log redaction.
9. **BIP-39 Pre-Split NFKD Unicode Normalization (AUD16-06):** Applied NFKD normalization directly to raw mnemonic strings in `core/mnemonic.py` prior to whitespace splitting, fully conforming to BIP-39 specification.
10. **Audit Bundle Privacy Filters & Output XML Parity (AUD16-07):** Filtered `"wallet"` and `".bak"` artifacts from security packages and ensured dynamic `repomix-output_16.xml` bundling.
8. **Universal Protocol SSOT Version Synchronization (AUD16-08):** Harmonized all deployment scripts, launchers, whitepapers, and core packages to v2.8.9.
4. **Nginx Child Location CSP Inheritance & /integrity.json Parity (AUD15-04):** Re-declared Content-Security-Policy across all sub-locations with custom `add_header` and added explicit `/integrity.json` caching guards in `nginx.conf`.
5. **Full BIP-39 NFKD Normalization Prior to Validation (AUD15-05):** Enforced Unicode NFKD normalization in both `validate_mnemonic` and `mnemonic_to_private_key` before wordlist verification.
6. **P2P Compact Block Version, Raw JSON & Short ID Verification (AUD15-06):** Enforced `compact_version == 1`, 64KB raw JSON bounds, and 16-hex character formatting in `crates/locktrace_core/src/compact.rs`.
7. **Thirdweb 0x Key Normalization & CLI Flag Injection Defense (AUD15-07):** Normalized raw 64-hex server private keys with `0x` prefix and prohibited leading hyphens in transaction ID and chain name regexes.
8. **Audit Bundle Privacy Filters & Dynamic Protocol SSOT (AUD15-08):** Configured strict exclusions for `.env`, keys, certificates, and bound protocol version dynamically to `Config.PROTOCOL_VERSION`.
9. **Live Coinbase Spot Price Feed CSP & Nginx Header Preservation (NEW-02 & NEW-03):** Whitelists `https://api.coinbase.com` in `connect-src` and preserves HSTS/nosniff/X-Frame-Options across static PWA and Service Worker location blocks.
10. **Anti-Spoofing Cryptographic Quote Attestation (NEW-04):** Removes misleading 'verified' account badges from plain text quote blocks, restricting verified badges strictly to cryptographically proven on-chain identities.
11. **WrappedBCT Un-Indexed Event Log Parity (NEW-05):** Updates `MintedFromBridge` to emit un-indexed L1 transaction hashes, ensuring raw hash strings are preserved in EVM logs for cross-chain explorers and indexers.
12. **Atomic Reference-Swap Multithreaded State Indexes (NEW-06):** Replaces in-place dictionary clears with atomic reference swaps in `_load_in_memory_bns_index` and `_load_in_memory_space_index`, guaranteeing race-free concurrent read access under multi-threaded Gunicorn serving.
7. **Comment Reply Hyphenation & Robust .env Parser (NEW-07):** Supports hyphenated BNS handles in reply cancellation and cleanly strips inline comments during `.env` loading.
5. **Zero-Bypass Public Key Address Derivation:** Prohibits unauthenticated double-SHA256 address generation; invalid or off-curve public keys return `None` immediately across Rust native engine and Python fallback.
6. **Strict Exception-Based Merkle Duplicate Rejection (CVE-2012-2459):** Raises explicit `ValueError` on duplicate transaction leaves, preventing block tampering and eliminating `"0"*64` Merkle root collision exploits.
7. **Single-Transaction Block SPV Proof Parity:** Fully supports zero-step SPV inclusion proofs for single-transaction blocks where the transaction hash directly equals the block Merkle root.
8. **Cryptographic Sentinel Nonce Serialization (LT-POW-01):** Replaces static split tokens with 128-bit random runtime sentinels (`secrets.token_hex(16)`) and exact byte-offset splicing across `core/gpu_miner.py` and `core/native_bridge.py`, immunizing the PoW mining engine against transaction-content split DoS exploits.
9. **Strict SPV Merkle Proof Validation (LT-MRK-01):** Enforces 64-character lowercase hex format validation on target hashes and Merkle roots, rejects empty proofs with mismatched roots, and strictly verifies directional paths (`"left"` vs `"right"`) in both Python and Rust (`crates/locktrace_core/src/merkle.rs`).
10. **SECP256k1 Curve Point Validation & 33-Byte Compressed Parity (LT-CRY-01):** Adds strict SEC1 curve verification in Rust (`k256::AffinePoint::from_encoded_point`) and Python fallback, rejecting off-curve points ($y^2 \ne x^3 + 7$) and providing full address derivation parity for 33-byte compressed public keys.
11. **Cross-Chain Canonical Address Ingress Normalization (LT-SOL-02):** Enforces case-insensitive canonical address mapping (`BCT` + lowercase hex) across `core/bridge.py`, `server.py`, and `core/bridge_relayer.py`, preventing unclaimable bridged assets.
12. **Multi-Core Parallel Thread Mining & Honest Telemetry (LT-GPU-01):** Integrates `ThreadPoolExecutor` parallel worker pool and first-priority delegation to Rust Rayon in `core/gpu_miner.py` with accurate engine telemetry.
9. **Native Rust Acceleration Core (`crates/locktrace_core`):** High-speed cryptographic validation, lazy parallel Rayon PoW mining with accurate atomic hashrate telemetry, zero heap allocation chunking, and deterministic serialization.
8. **Multi-Layer Cross-Chain Bridge Hardening (LT-SOL-01):** Hex-character enforcement (`[0-9a-fA-F]`) on 43-character BCT addresses and zero burn address rejection across Solidity smart contract (`WrappedBCT.sol`), frontend Web3 client, and backend bridge relayer daemon.
9. **ECDSA Space Cast Authentication (LT-WEB-01):** Enforces cryptographic secp256k1 canonical signature verification on quick compose casts, eliminating unauthorized impersonation.
10. **DOM XSS Sanitization (LT-WEB-02):** Strict regex attribute sanitation and entity escaping on mentions, hashtags, and cashtags in rich social threads.
11. **Nginx HTTPS Enforcement & Tight CSP (LT-NGX-01):** Unconditional port 80 HTTP-to-HTTPS 301 redirection and tightened Content-Security-Policy removing `unsafe-eval` and whitelisting trusted RPC origins.
12. **Thirdweb Engine EVM Address & BigInt Validation (LT-TWB-01):** Defensive validation against negative numbers, non-integers, and invalid EVM address formats.
13. **P2P Compact Block Relay (v2.6.0):** Transmits block headers, prefilled coinbase/system transactions, and 16-hex short transaction IDs, cutting network bandwidth consumption by ~90-95% while strictly enforcing cryptographic Merkle root and PoW verification.
14. **Decentralized State Snapshot Sync (v2.7.0):** Enables warp sync for newly joining nodes by providing deterministically hashed state roots over sorted account balances and BNS registries, requiring nodes to fully replay only the rolling window of recent 1,000 blocks to tip without compromising decentralization.
15. **Hybrid OpenCL GPU & Multi-Worker CPU Miner Engine (v2.7.0):** Integrated OpenCL C acceleration for NVIDIA, AMD, and Intel GPUs alongside multi-worker CPU fallback in `node_runner.py` with zero required external pip packages.
16. **Emergency LWMA Stall Failsafe (v2.5.0):** Dynamic difficulty relaxation when block intervals exceed 120s (6x target block time), preventing network deadlocks during severe miner drop-offs.
17. **Priority Replace-By-Fee (RBF) & Mempool Eviction (v2.5.0):** Dynamic mempool admission that automatically evicts the lowest-fee transaction in saturated mempools (5,000 txs) for higher-fee priority inclusion, rendering mempool flood DoS economically unviable.
18. **Constant-Time SECP256k1 Cryptography Engine (v2.5.0):** Full migration to OpenSSL C-backed constant-time cryptography eliminating Minerva timing side-channels (CVE-2024-23342).
19. **O(1) Reverse-Cursor Transaction Indexing & Query Scalability (v2.5.0):** Zero-overhead paginated transaction lookup and indexed SQLite access eliminating linear memory/CPU degradation.
14. **Consensus Quorum Proof-of-Attestation & Fake Uptime Immunity (LT-01):** Eliminates Sybil stake spoofing and idle heartbeat emission exploitation by strictly requiring both collateral locked in `BCT_STAKE_VAULT_...` (minimum 1,000.0 BCT) and real-time cryptographic ECDSA block attestations within the last 3 blocks for 40% Active Validator Quorum reward participation.
15. **Cross-Chain Bridge Reorg & Concurrency Guard (LT-02):** Enforces `BRIDGE_MIN_L1_CONFIRMATIONS` (default `3` blocks, configurable) L1 confirmation depth prior to Base EVM minting, strict *fail-closed* 12-block Base confirmation depth + Base `"safe"` finality head verification, SQLite unique index constraints on EVM burn hashes, and in-flight mutex locks preventing double-spend race conditions.
16. **BIP-62/146 Low-S Signature Malleability Immunity & Deterministic Canonical Signatures (LT-04):** Strictly enforces canonical ECDSA Low-S ($s \le \lfloor N/2 \rfloor$) in SECP256k1 signature validation, rejecting all malleable signatures, and mandates deterministic canonical payload templates (`TX:mainnet:<sender>:<receiver>:<amount>:<nonce>`) with strictly sequential nonces.
17. **Zero-Disk TOCTOU-Free Atomic In-Memory Serving (LT-07):** Serves `index.html`, `sw.js`, and `manifest.json` directly from cryptographically verified in-memory byte buffers, eliminating Time-of-Check to Time-of-Use tampering risks.

---

## Table of Contents

1. [Introduction & Architectural Motivation](#1-introduction--architectural-motivation)
2. [v2.7.0 High-Concurrency Engine: 3-Phase Atomic CAS & O(1) Delta WAL](#2-v270-high-concurrency-engine-3-phase-atomic-cas--o1-delta-wal)
3. [Cryptographic Primitives & 10^8 Atomic Unit Accounting](#3-cryptographic-primitives--108-atomic-unit-accounting)
4. [Tri-Tier Hybrid Consensus: 50% PoW Proposer + 40% Validator Quorum + 10% Observer Stakers](#4-tri-tier-hybrid-consensus-50-pow-proposer--40-validator-quorum--10-observer-stakers)
5. [Hybrid Time-and-Quota Batch Sequencer](#5-hybrid-time-and-quota-batch-sequencer)
6. [BlocTag: Native On-Chain SocialFi & Creator Royalties](#6-bloctag-native-on-chain-socialfi--creator-royalties)
7. [BCT Naming System (BNS): Sovereign `.bct` Identity & Marketplace](#7-bct-naming-system-bns-sovereign-bct-identity--marketplace)
8. [Tokenomics, Deflationary Mechanics & Supply Invariants](#8-tokenomics-deflationary-mechanics--supply-invariants)
9. [Cross-Chain Interoperability: 1:1 Base Mainnet wBCT Bridge](#9-cross-chain-interoperability-11-base-mainnet-wbct-bridge)
10. [P2P Compact Block Relay (BIP-152 Architecture)](#10-p2p-compact-block-relay-bip-152-architecture)
11. [Decentralized State Snapshot Warp Sync Architecture](#11-decentralized-state-snapshot-warp-sync-architecture)
12. [Hybrid OpenCL GPU & Multi-Worker CPU Miner Engine](#12-hybrid-opencl-gpu--multi-worker-cpu-miner-engine)
13. [On-Chain Frontend Integrity Shield & Tamper Detection](#13-on-chain-frontend-integrity-shield--tamper-detection)
14. [Multi-Layered Cyber Defense: Anti-DDoS, Replay & Sybil `/24` Hardening](#14-multi-layered-cyber-defense-anti-ddos-replay--sybil-24-hardening)
15. [Decentralized Node Runner (`node_runner.py`) & P2P Topology](#15-decentralized-node-runner-node_runnerpy--p2p-topology)
16. [Comprehensive Threat Model & Formal Verification Matrix](#16-comprehensive-threat-model--formal-verification-matrix)
17. [Roadmap & Protocol Evolution](#17-roadmap--protocol-evolution)

---

## 1. Introduction & Architectural Motivation

### 1.1 Structural Failures of Legacy Web2 and Web3 Systems
Contemporary digital networks fail users across four critical dimensions:
- **Unilateral Platform Censorship:** Centralized social networks arbitrarily de-platform creators, shadow-ban discourse, and alter social graphs without cryptographic accountability.
- **Predatory Intermediary Economics:** Creators generate the entirety of user engagement on Web2 social networks yet receive zero direct protocol royalties from likes, comments, or reposts.
- **L1 Execution Stalls & UI Freezing:** Traditional single-threaded blockchain nodes lock ledger state during block assembly and persistence, causing severe request queueing, HTTP timeouts, and UI freezes when thousands of users transact simultaneously.
- **Unverified Client Supply-Chain Attacks:** Most Web3 decentralized applications (DApps) serve unverified JavaScript from centralized CDNs; a single DNS hijack or compromised CDN cache allows attackers to drain non-custodial wallets silently.

### 1.2 The LockTrace Protocol Solution
LockTrace resolves these challenges through an end-to-end verifiable stack:
- **Protocol-Level SocialFi & Naming:** Posts, quote-reposts, likes, comments, follows, and `.bct` domain operations are first-class Layer-1 transactions—eliminating smart-contract reentrancy bugs while executing instant on-chain royalty splits.
- **Lock-Free Asynchronous PoW & O(1) Delta Storage:** High-frequency user actions never wait on PoW mining or full-chain disk writes, enabling thousands of concurrent users to interact with sub-5ms responsiveness.
- **P2P Compact Block Relay & Warp Snapshot Sync:** Blocks propagate with 90-95% less bandwidth, while new nodes warp sync in seconds using deterministic state roots and a 1,000-block rolling verification window.
- **Zero-Knowledge Browser Custody + On-Chain Code Verification:** Private keys never leave the client's WebCrypto sandbox, and the client verifies its own SHA-256 + ECDSA release signature against the blockchain before unlocking wallet operations.

### 1.3 Zero-Custodial Security Policy
A core security pillar of the LockTrace protocol is the absolute elimination of custodial and hybrid key-handling vectors:
* **Zero Transmission of Secret Material:** Direct transmission of mnemonic phrases or private keys over HTTP/REST is strictly forbidden and rejected with `HTTP 400 Zero-Custodial Security Violation`.
* **Client-Side SECP256k1 ECDSA Execution:** All state-changing operations (transfers, staking, unstaking, Space posts, likes, comments, follows, BNS registrations) are signed exclusively inside the client's browser or local terminal memory using RFC 6979 deterministic SECP256k1 signatures.
* **Decentralized Relay Isolation:** Bridge relayer and node authority credentials are held strictly within isolated daemon environments with encrypted keystores; no shared or static key files remain in public repositories.

---

## 2. v2.7.0 High-Concurrency Engine: 3-Phase Atomic CAS & O(1) Delta WAL

A foundational breakthrough in LockTrace v2.7.0 is the elimination of `O(N)` full-chain serialization and synchronous lock contention under heavy multi-user load.

```
+-----------------------------------------------------------------------------------+
|               LOCKTRACE v2.7.0 NON-BLOCKING TRANSACTION & CAS PIPELINE            |
+-----------------------------------------------------------------------------------+
|  [Concurrent Users (1,000+)]                                                      |
|       |                                                                           |
|       |  POST /api/v1/transaction | /space/post | /space/like | /bns/register     |
|       v                                                                           |
|  +-----------------------------------------------------------------------------+  |
|  | 1. FAST INGESTION GATEWAY (< 5 ms)                                          |  |
|  |  - SlidingWindowRateLimiter (Bounded 25k IP buckets / 50k Sig Replay Cache) |  |
|  |  - SECP256k1 Signature Verification & Per-Wallet Mempool Quota (Max 25 tx)  |  |
|  |  - Priority RBF Mempool Eviction on 5,000-tx Ceiling                        |  |
|  |  - O(1) Incremental Balance Check + O(1) Delta SQLite WAL Mempool Insert    |  |
|  |  - Signals _sequencer_wakeup.set() -> Returns Instant HTTP 201 Response     |  |
|  +-----------------------------------------------------------------------------+  |
|       |                                                                           |
|       v  (Asynchronous Event Wakeup)                                              |
|  +-----------------------------------------------------------------------------+  |
|  | 2. 3-PHASE ATOMIC COMPARE-AND-SWAP (CAS) SEQUENCER & MINER                  |  |
|  |  - PHASE 1 (Under Lock, < 0.5 ms): Snapshot tip (expected_idx, prev_hash)   |  |
|  |            & candidate tx hashes (packaged_user_hashes).                    |  |
|  |  - PHASE 2 (LOCK-FREE PoW): Compute SHA-256 Merkle Root & Nonce OUTSIDE     |  |
|  |            self.lock via OpenCL GPU or multi-worker CPU (Zero blocking!).   |  |
|  |  - PHASE 3 (Atomic CAS Commit): Re-verify chain tip == expected_idx/prev.   |  |
|  |            If external peer sealed block first -> Abort cleanly (Zero Fork).|  |
|  |            Otherwise -> Append block, remove ONLY packaged_user_hashes,     |  |
|  |            persist O(1) block delta to SQLite WAL, gossip asynchronously.   |  |
|  +-----------------------------------------------------------------------------+  |
+-----------------------------------------------------------------------------------+
```

### 2.1 Why Legacy Blockchain Nodes Freeze Under Load
In naive implementations, reaching a batch threshold inside a user's HTTP request triggers synchronous Proof-of-Work mining while holding the global ledger mutex, followed by serializing the entire blockchain (`[b.to_dict() for b in chain]`) to disk. At 10,000+ blocks and 1,000+ concurrent users, this creates $O(N)$ disk I/O amplification and multi-second request stalls.

### 2.2 3-Phase Atomic Compare-And-Swap (CAS) Block Sealing
LockTrace v2.7.0 separates transaction admission from block sealing via a strict 3-phase protocol:
1. **Phase 1 — Canonical Snapshot:** Under `self.lock`, the sequencer captures:
   $$\text{Snapshot} = \left(h_{\text{expected}} = |\mathcal{C}|,\; H_{\text{prev}} = \mathcal{C}[-1].\text{hash},\; \mathcal{P} = \{\text{tx.hash}() \mid \text{tx} \in \text{Mempool}\}\right)$$
   along with deterministic 50/40/10 reward transactions.
2. **Phase 2 — Lock-Free Proof-of-Work:** Guarded by `self._mining_lock` (preventing redundant local PoW threads) but **outside `self.lock`**, the worker searches for a nonce satisfying $\text{SHA256}(\text{Header}) < \text{Target}(D)$ using OpenCL GPU vectorization or multi-threaded CPU. During this entire window, HTTP workers process reads and new transactions with zero lock wait.
3. **Phase 3 — Atomic CAS Commit & Fork Guard:** Upon solving the puzzle, the worker re-acquires `self.lock`, synchronizes with SQLite WAL, and evaluates the Compare-And-Swap invariant:
   $$\text{CommitAllowed} \iff \left(|\mathcal{C}| == h_{\text{expected}}\right) \land \left(\mathcal{C}[-1].\text{hash} == H_{\text{prev}}\right) \land \left(\mathcal{P} \subseteq \text{Mempool}_{\text{live}}\right)$$
   - **Zero Chain Split (Fork Immunity):** If an external PoW miner (`submit_mined_block`) or P2P peer advanced the chain while Phase 2 was hashing, the CAS condition evaluates to `False` and the local candidate is deterministically discarded (`[CAS FORK GUARD]`).
   - **Zero Transaction Loss:** Upon commit, the mempool is pruned strictly via set difference:
     $$\text{Mempool}_{\text{next}} = \{\text{tx} \in \text{Mempool}_{\text{live}} \mid \text{tx.hash}() \notin \mathcal{P}\}$$
     preserving 100% of transactions that arrived while PoW was in progress.

### 2.3 $O(1)$ Delta SQLite WAL Persistence & Multi-Worker Sync
- **Delta Block Writes:** `SQLiteStorage.get_max_block_index()` queries the highest persisted `block_index` in `O(1)` time. Only blocks with `index > max_db_idx` are serialized and inserted into the `blocks` and `tx_lookup` tables.
- **Dirty Wallet Upserts:** The engine tracks `_saved_wallet_nonces` as `(public_key, nonce)` tuples per address, writing only mutated accounts (`dirty_wallets`) per transaction rather than rewriting the entire wallet registry.
- **$O(\Delta)$ Cross-Worker Synchronization (`load_delta_state`):** When Gunicorn worker processes detect a bumped `state_revision`, they verify their local tip hash against `SELECT hash FROM blocks WHERE block_index = ?` and fetch only `WHERE block_index > ?`, reducing multi-process synchronization overhead from $O(|\mathcal{C}|)$ to $O(\Delta)$.

### 2.4 Emergency LWMA Stall Failsafe (v2.5.0 / Hardened v2.21.0)
If the network encounters an acute miner drop-off causing the elapsed time between the tip and current time to exceed $6 \times T_{\text{target}} = 120\text{ seconds}$, the Linear Weighted Moving Average algorithm steps target difficulty down by 1 hex zero every 60 seconds, floored at `HARDENED_MIN_DIFFICULTY = 4` from `POW_HARDENING_HEIGHT = 1304` (pre-1304 floor was `1`):
$$\text{If } \Delta t > 120\text{s} \implies D_{\text{effective}} = \max\!\left(D_{\text{floor}},\; D_{\text{LWMA}} - \left(\left\lfloor \frac{\Delta t - 120}{60} \right\rfloor + 1\right)\right), \quad D_{\text{floor}} = 4\ (\text{height} \ge 1304)$$
This decentralized failsafe guarantees that the blockchain cannot permanently freeze during severe hashrate declines without requiring hard forks or human intervention.

### 2.5 Priority Replace-By-Fee (RBF) & Mempool Eviction (v2.5.0)
When the mempool reaches its maximum capacity ceiling (`MAX_GLOBAL_MEMPOOL_SIZE = 5,000`), incoming transactions with a higher fee density evict the lowest-fee unconfirmed transaction:
$$\text{Evict } tx_{\min} \iff \text{fee}(tx_{\text{in}}) > \text{fee}(tx_{\min}) \land |\text{Mempool}| \ge 5000$$
This renders spam-flooding attacks economically unviable, as an attacker attempting to monopolize mempool space must continually outbid authentic economic transactions.

---

## 3. Cryptographic Primitives & $10^8$ Atomic Unit Accounting

### 3.1 SECP256k1 Elliptic Curve Digital Signatures & Constant-Time OpenSSL Engine
All account identities, transactions, node heartbeats, block submissions, and frontend releases are authenticated via the Koblitz curve `secp256k1`:
$$y^2 \equiv x^3 + 7 \pmod p, \quad p = 2^{256} - 2^{32} - 977$$
- **Constant-Time Verification:** All ECDSA operations leverage C-backed OpenSSL primitives (`cryptography` library), ensuring constant-time signature verification that strictly eliminates Minerva side-channel timing attacks (CVE-2024-23342).
- **Deterministic Signing (RFC 6979):** Signatures use HMAC-SHA256 deterministic $k$-nonce generation, eliminating random number generator (CSPRNG) entropy failures.
- **Address Derivation:** Given an uncompressed 64-byte public key $Q = X \parallel Y$:
   $$\text{Address} = \text{"BCT"} \parallel \text{SHA256}\left(\text{SHA256}(Q)_{\text{hex}}\right)[0..39]$$
   yielding a 43-character collision-resistant address (e.g., `BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080`).

### 3.2 BIP-62/146 Low-S Signature Malleability Immunity
Every valid ECDSA signature consists of a pair $(r, s)$. Because $(r, s)$ and $(r, -s \pmod N)$ are both mathematically valid for curve order $N$, malicious relays can mutate transaction hashes without invalidating signatures. LockTrace v2.7.0 strictly rejects non-canonical signatures:
$$\text{Accept}(s) \iff s \le \lfloor N/2 \rfloor$$
All client libraries and WebCrypto signers enforce Low-S prior to transmission.

### 3.3 Binary SHA-256 Merkle Tree & SPV Inclusion Proofs
Transactions within each block are committed into a cryptographic binary Merkle tree. Light clients verify transaction inclusion via Simplified Payment Verification (SPV) using $O(\log_2 N)$ audit paths:
$$\text{MerkleRoot} = \text{TreeHash}\left(H(\text{tx}_0), H(\text{tx}_1), \dots, H(\text{tx}_{n-1})\right)$$
where odd leaves are duplicated at each layer.

### 3.4 $10^8$ Atomic Unit Accounting (Zero Drift Invariant)
To prevent floating-point rounding errors and precision degradation at a 1-Trillion scale, all internal state calculations operate in integer atomic units:
$$1\text{ BCT} = 10^8\text{ atomic units} = 100,000,000\text{ units}$$
Floating-point arithmetic is strictly prohibited in consensus validation, balance assertions, and reward accounting.

---

## 4. Tri-Tier Hybrid Consensus: 50% PoW Proposer + 40% Validator Quorum + 10% Observer Stakers

LockTrace implements a hybrid consensus model that balances the decentralized permissionlessness of Proof-of-Work with the high-speed finality checkpoints of an active validator quorum.

### 4.1 Block Reward Allocation Formula
For each successfully mined and verified block $B_k$, the gross reward pool consists of the block mining subsidy plus distributed transaction fees:
$$R_{\text{total}}(B_k) = R_{\text{subsidy}} + \sum_{tx \in B_k} \text{Fee}_{\text{reward}}(tx)$$
This reward pool is split deterministically across three tiers:
- **50% Block Proposer (PoW Miner):** $R_{\text{proposer}} = \lfloor 0.50 \times R_{\text{total}}(B_k) \rfloor$ *(from `V4_CONSENSUS_HEIGHT = 2000`: 45% base + 5% attestation inclusion bonus)*
- **40% Active Quorum Validators ($\ge 1{,}000$ BCT Stake + Attestation):** $R_{\text{quorum}} = \lfloor 0.40 \times R_{\text{total}}(B_k) \rfloor$ *(from V4: solo validator decays 40% → 25% at -1%/block, resetting after 30,240 blocks)*
- **10% Passive Observer Stakers ($\ge 100$ BCT Stake):** $R_{\text{observer}} = \lfloor 0.10 \times R_{\text{total}}(B_k) \rfloor$ *(from V4: settled deterministically over 100-block epochs with minimum 10 staked blocks; `CR_SPLIT_V2` social fee pool shares split 40/40/20 across producer/validators/observers)*

### 4.2 Proof-of-Attestation Participation Invariant (LT-01)
To qualify for the 40% Active Validator Quorum Pool, a node must satisfy two cryptographic conditions:
1. **Locked Staking Vault Collateral:** The node's address must have at least **1,000.0 BCT** locked in `BCT_STAKE_VAULT_...`.
2. **Recent Cryptographic Attestation:** The node must have submitted an ECDSA-signed attestation (`/api/v1/nodes/attest`) for a block within a 3-block rolling window ($\text{last\_block\_height} \ge \text{tip} - 3$).
Nodes failing either criterion are pruned from quorum payout calculation.

### 4.3 Staking Vault & Non-Custodial Slashing Mechanism
Validators and passive observers lock collateral via a 100% non-custodial transaction to `BCT_STAKE_VAULT_...` (`100.00 – 100,000.00 BCT` cumulative cap per wallet; $\ge 1{,}000.00\text{ BCT}$ for Active Validator Quorum eligibility). Unstaking enforces a consensus-level **1-hour anti-flash-staking lockup (`STAKE_LOCKUP_SECONDS = 3600`)**, a **24-hour unbonding delay (`UNSTAKE_UNBONDING_SECONDS = 86400`)**, per-wallet stake/unstake cooldowns, and a `< 100 BCT` partial-unstake dust guard. The vault accounting endpoint (`/api/v1/staking/participants`) transparently exposes `vault_total_bct = total_staked_bct + forfeited_vault_bct` so active yield-bearing stake and slashed/forfeited collateral reconcile 1:1 with the System ledger.
- **Equivocation Slashing:** If a validator signs two conflicting block proposals or attestations at the identical block height, any node can submit cryptographic proof of double-signing, triggering an on-chain **100% stake slash** (slashed collateral is forfeited from active stake and tracked transparently as `forfeited_vault_bct` / swept to Treasury in `validator_slash`) and permanent protocol blacklisting.
- **Anti-Dust Spam & Self-Loop Subsidy Siphoning Defense:**
  - Mandatory minimum Layer-1 transfer amount: **$3.00\text{ BCT}$** (`MIN_TRANSACTION = 3.0`, temporary anti-spam & welcome-bonus Sybil guard; will be adjusted in the future). Transfers below $3.00\text{ BCT}$ are unconditionally rejected at both API and consensus mempool layers.
  - Mandatory minimum network transfer fee: $0.001\text{ BCT}$ (zero-fee transfers are rejected; $1\%$ fee with $0.001\text{ BCT}$ floor).
  - Anti-Self-Loop Mining Subsidy Guard: If a candidate block contains only self-transfers between the miner and addresses within their own cluster, the Treasury block subsidy is automatically zeroed ($0.00\text{ BCT}$), eliminating economic incentives for self-dust mining.
  - Active Validator Node Authorization: Only authenticated, registered consensus nodes (`auth_verified = True`) with active collateral $\ge 1,000\text{ BCT}$ are eligible to propose blocks and receive consensus rewards. Slashed actors are permanently barred from mining templates, block submission, and reward distribution.

---

## 5. Hybrid Time-and-Quota Batch Sequencer

LockTrace optimizes network throughput and mempool efficiency through categorized, deterministic micro-batching windows:
- **Social Likes (`space_like`):** Window $\tau = 20\text{s}$ or Quota $Q = 15\text{ txs}$.
- **Social Comments (`space_comment`):** Window $\tau = 50\text{s}$ or Quota $Q = 10\text{ txs}$.
- **General Transfers & Naming:** Window $\tau = 20\text{s}$ or Quota $Q = 25\text{ txs}$.

When either elapsed time $\Delta t \ge \tau$ or pending count $N \ge Q$ is reached, the sequencer triggers `_sequencer_wakeup`, packaging the batch into an asynchronous CAS block candidate without stalling client HTTP threads.

---

## 6. BlocTag: Native On-Chain SocialFi & Creator Royalties

BlocTag embeds social interactions directly into the Layer-1 state machine, guaranteeing censorship resistance and creator royalties.

### 6.1 Action Fee & Distribution Schedule

1. **Publish Post (`space_post`):**
   - Protocol Fee: $0.10\text{ BCT}$
   - Distribution: $50\%$ treasury, $40\%$ node operators, $10\%$ observers. A photo costs $0.10\text{ BCT}$ plus $1\text{ BCT}$ per started KB.
   - Canonical Signature Template: `{author_address}:{content}`

2. **Like Creator (`space_like`):**
   - Cost: $0.01\text{ BCT}$
   - Distribution: $80\%$ to the current royalty owner of the post, $16\%$ to node operators, $4\%$ to observers. A like on a photo costs $0.05\text{ BCT}$.
   - Canonical Signature Template: `{liker_address}:{post_id}`

3. **Comment Royalty (`space_comment`):**
   - Cost: $0.02\text{ BCT}$
   - Distribution: $80\%$ to the royalty owner, $16\%$ to node operators, $4\%$ to observers. A comment on a photo costs $0.07\text{ BCT}$.
   - Canonical Signature Template: `{commenter_address}:{post_id}:{content}`

4. **Follow Creator (`space_follow`):**
   - Cost: $1.00\text{ BCT}$
   - Distribution: $+0.50\text{ BCT}$ ($50\%$) deposited directly to the target creator's wallet; $0.20\text{ BCT}$ ($20\%$) locks into Treasury; $0.30\text{ BCT}$ ($30\%$) rewards miners & validators.
   - Canonical Signature Template: `{follower_address}:{target_address}`

### 6.2 On-Chain Soulbound Profile Avatars (Bonding Curve)

LockTrace natively supports non-transferable, non-sellable (**Soulbound**) profile avatars addressed by deterministic Variant IDs (`<BASE_ID>-<RRGGBB>`, e.g. `ANM-001-10B981`):
- **Bonding Curve Minting (`avatar_mint`):** Every unminted Variant ID opens at $0.10\text{ BCT}$ and scales exponentially by $+25\%$ per mint: $\text{price}(n) = 0.10 \times 1.25^n$.
- **Equip / Unequip (`avatar_equip`):** $0.20\text{ BCT}$ per on-chain equip or unequip action.
- **Avatar Swap (`avatar_equip`):** $0.40\text{ BCT}$ to replace an already-equipped avatar ($0.20\text{ BCT}$ unequip + $0.20\text{ BCT}$ equip).
- **Revenue Split:** $30\%$ returns to the Genesis Treasury Vault; $70\%$ flows to the Block Reward Pool ($50\%$ PoW Miner, $40\%$ Active Validator Quorum, $10\%$ Observer Stakers).

### 6.3 On-Chain Photos (v2.39.0)

Photos are blockchain data, not links to an outside server.
- **Storage:** the transaction `space_photo` carries the SHA-256 hash, size and dimensions of the photo. The Merkle root commits the hash, and a block is saved only together with the matching bytes. Limits: 256 KB and 3 megapixels per photo, 3 photos and 800 KB per block.
- **Price:** $0.10\text{ BCT} + 1\text{ BCT}$ per started KB. The user chooses the quality and sees the price before signing. The fee is split $50\%$ treasury, $40\%$ node operators, $10\%$ observers.
- **Photo check:** a local AI model on the gate node checks every photo. Pornography is refused and never stored; gore is published blurred. AI scores can differ between processors, so consensus does not check the score. It checks the gate node's signature over the result and the user's signed upload. There is one gate node at launch; more keys can be added by a later version.
- **Refused photos (`photo_penalty`):** the first 5 refusals of a wallet are free. After that the photo fee is charged and uploads pause for 15 minutes, then for 1 day.
- **Reports (`photo_report`):** $2\text{ BCT}$, once per wallet and photo. Reports from 3 wallets blur the photo. It is not deleted. An operator can decline to serve a photo from their own node; the chain does not change.
- **Royalties:** likes ($0.05\text{ BCT}$) and comments ($0.07\text{ BCT}$) on photos pay $80\%$ to the current royalty owner. A block that pays anyone else is invalid.
- **Nodes:** nodes download photos separately and check them by hash. A node that lacks a photo of the latest block does not attest it, and so earns no validator reward for it.

---

## 7. BCT Naming System (BNS): Sovereign `.bct` Identity & Marketplace

The BCT Naming System provides decentralized, human-readable identity handles (`@name.bct`) mapped to cryptographic addresses.

### 7.1 Tiered Character Pricing
To prevent domain hoarding, registration costs scale inversely with character length:
- **3-Letter Domains (e.g., `btc.bct`):** $100.00\text{ BCT}$
- **4-Letter Domains (e.g., `sats.bct`):** $50.00\text{ BCT}$
- **5+ Letter Domains (e.g., `locktrace.bct`):** $10.00\text{ BCT}$

Registration fees follow an **80% Treasury Return / 20% Miner Distribution** split. Domains include an integrated on-chain secondary marketplace supporting non-custodial buy, sell, and price listing operations.

---

## 8. Tokenomics, Deflationary Mechanics & Supply Invariants

### 8.1 Total Capped Supply
The maximum lifetime supply is hard-capped at **1,000,000,000,000.00000000 BCT** (1 Trillion BCT). New token minting is mathematically and architecturally prohibited.

### 8.2 Treasury Return & Creator-First Fee Splits (`CR_SPLIT_V2`, Height $\ge 1509$)
Unlike inflationary networks that dilute holders, LockTrace recycles protocol revenue into the Genesis Treasury Vault (`BCT_HAZINE_...`, funding block subsidies and welcome grants) while prioritizing creators:
- **Standard Transfers (`1%`, min `0.001 BCT`):** 50% Treasury Vault / 50% network reward pool.
- **Space Posts, On-Chain Photos & Photo Reports:** 50% Treasury Vault / 50% network reward pool (40% node operators, 10% observers).
- **Space Likes & Comments (Text & Photo):** **80% instant royalty** to the content/royalty owner, **20% network reward pool**, and **0% Treasury**.
- **BNS `.bct` Registration (`100 / 50 / 10 BCT`):** 80% Treasury Vault / 20% network reward pool.

### 8.3 Welcome Faucet Anti-Sybil Bounding & Adaptive API Human Challenge (v2.23.0)
New wallet creation remains permissionless (users can create unlimited non-custodial wallets), while Treasury welcome bonus ($1.00\text{ BCT}$) disbursement is protected by three interlocking anti-bot layers:
- **Adaptive Single-Use API PoW Human Challenge (`/api/v1/auth/human-challenge`):** Every `/api/v1/wallet/create` request must solve an IP-bound, HMAC-SHA256 signed SHA-256 Proof-of-Work challenge (`14 bits` for 1st–2nd wallet/24h, `17 bits` for 3rd–5th, `19 bits` for 6th+; single-use replay-protected), plus optional Cloudflare Turnstile server-side verification. Direct API bot scripts without a solved proof receive `HTTP 403`.
- **1 Welcome Bonus per IP / 24h Cap (`WELCOME_BONUS_MAX_PER_IP_24H = 1`):** Additional wallets created from the same IP within 24 hours still register cleanly with `0.00 BCT`. Tor exit nodes and `/api/v1/wallet/import` never receive free Treasury bonuses.
- **Global Rolling Ceiling:** Maximum 25 grants per hour network-wide; combined with the `3.00 BCT` minimum Layer-1 transfer rule, welcome-bonus Sybil farming is economically impossible.

---

## 9. Cross-Chain Interoperability: 1:1 Base Mainnet wBCT Bridge

LockTrace connects to Ethereum Layer-2 via a decentralized 1:1 asset bridge to the Base Mainnet Wrapped BCT contract (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`).

### 9.1 Bridge Proof-of-Reserve Invariant, Fee & Temporary Limits
$$\text{Supply}_{\text{wBCT}}(\text{Base}) \equiv \text{Balance}_{\text{native}}(\text{BCT\_BRIDGE\_VAULT\_...})$$
- Every minted wBCT is backed 1:1 by native BCT escrowed on Layer-1. Arbitrary minting without matching L1 deposit is cryptographically blocked.
- **Protocol Bridge Fee:** `0.20%` (`BRIDGE_FEE_RATE = 0.002`) covering Base L2 relayer gas costs; Layer-1 lock transfers to `BCT_BRIDGE_VAULT` carry `0.00%` L1 fee to preserve exact 1:1 vault parity.
- **Temporary Two-Way Transfer Limits (`L1 ↔ Base wBCT`):** Minimum **`15.00 BCT`** — Maximum **`50.00 BCT`** per bridge transfer in both directions (enforced across `config.py`, `core/bridge.py`, `core/blockchain.py`, and `server.py`). This safety limit is temporary and will be lifted in the future.

### 9.2 Reorg Depth, Canonical Block Hash & Mutex Concurrency Guards (LT-02)
- **L1 to Base Minting:** Relayers require a minimum confirmation depth of **`BRIDGE_MIN_L1_CONFIRMATIONS` (default `3` blocks, configurable)** on LockTrace Layer-1, fail-closed V3+ on-chain `evm_address` binding (`block_index >= 1500`), and off-chain relayer circuit breakers (`MAX_MINT_PER_TX_BCT = 5,000`, `DAILY_MINT_LIMIT_BCT = 50,000`) prior to initiating an EVM mint transaction on `WrappedBlocTag.sol`.
- **Base to L1 Unlocking:** Unlock claims fail-closed unless multi-RPC quorum (`>= 2` independent Base RPCs) confirms `status == 0x1`, at least **12 confirmations** (`MIN_EVM_CONFIRMATIONS`), Base `"safe"` finality head inclusion (`blockNumber <= safe_block`), and exact `receipt.blockHash == eth_getBlockByNumber(blockNumber).hash` canonical chain parity.
- In-flight mutex locks and SQLite unique transaction indices prevent race conditions and double-spending across bridge operations.

---

## 10. P2P Compact Block Relay (BIP-152 Architecture)

In Version 2.6.0, LockTrace implements BIP-152 style **Compact Block Relay** to eliminate bandwidth bottlenecks during block propagation.

### 10.1 Short Transaction ID Hashing Scheme
Rather than transmitting full transaction bodies across the P2P gossip network, nodes compute 16-hex short transaction IDs:
$$K_{\text{short}} = \text{SHA256}(\text{HeaderBytes} \parallel \text{nonce})[0..15]$$
A compact block message transmits:
1. Canonical Block Header (112 bytes).
2. Prefilled Transactions (Coinbase, 50/40/10 reward distributions, system transactions).
3. Vector of 16-character Short Transaction IDs for all user transactions in the Merkle tree.

### 10.2 Reconstruction & Roundtrip Efficiency
Upon receiving a compact block:
1. The receiving node maps its local mempool transactions to their corresponding short IDs using the block's salt key $K_{\text{short}}$.
2. If all transactions are present in the local mempool, the node reconstructs the full block in $< 1\text{ ms}$ with zero network roundtrips.
3. If transactions are missing, the node sends a lightweight `/p2p/getblocktxn` request specifying the missing indices.
4. **Bandwidth Savings:** A standard 1,000-transaction block (~250 KB) is reduced to a compact payload of ~7.5 KB—achieving a **>95% bandwidth reduction**.

---

## 11. Decentralized State Snapshot Warp Sync Architecture

In Version 2.7.0, LockTrace introduces **Decentralized State Snapshot Warp Sync**, allowing new nodes to join and reach the active tip in seconds rather than hours.

### 11.1 Deterministic State Root Calculation
The blockchain state root is computed deterministically over lexicographically sorted accounts and active BNS records:
$$\mathcal{A} = \text{Sorted}\left(\{ (addr_i, bal_i, nonce_i) \mid bal_i > 0 \lor nonce_i > 0 \}\right)$$
$$\mathcal{B} = \text{Sorted}\left(\{ (dom_j, owner_j, expires_j) \}\right)$$
$$R_{\text{state}} = \text{SHA256}\Big(\text{SHA256}(\mathcal{A}) \parallel \text{SHA256}(\mathcal{B})\Big)$$

### 11.2 1,000-Block Rolling Verification Window
To preserve full decentralization and trustlessness:
1. The joining node downloads the latest verified snapshot (`/api/v1/snapshot/latest`).
2. The node validates the deterministic state root against the attested block header at height $H_{\text{snapshot}} = \text{tip} - 1,000$.
3. The node downloads and fully replays the full transactions and PoW consensus checks of the **most recent 1,000 blocks** up to the live tip.
This eliminates historical chain replay overhead while guaranteeing 100% cryptographic consensus validation.

---

## 12. Hybrid OpenCL GPU & Multi-Worker CPU Miner Engine

Version 2.7.0 integrates native hardware acceleration for Proof-of-Work mining in `node_runner.py` with zero external pip dependencies:
- **OpenCL C Vectorized GPU Kernel (`core/gpu_miner.py`):** Offloads SHA-256 double-hashing and nonce increments across thousands of GPU compute cores on NVIDIA, AMD, and Intel graphics processors.
- **Multi-Worker CPU Fallback:** If no OpenCL GPU platform is available, `node_runner.py` automatically spawns multi-worker CPU mining threads using Python's standard `multiprocessing` library.
- **Dual-Engine Native Bridge (`crates/locktrace_core`):** Rust native acceleration modules provide high-throughput SIMD hashing with seamless fallback to C-backed OpenSSL.

---

## 13. On-Chain Frontend Integrity Shield & Tamper Detection

To protect non-custodial users from CDN tampering, DNS poisoning, and malicious proxy injection:
1. Every release of `frontend/index.html` and `sw.js` is hashed via canonical SHA-256 and IPFS CIDv1.
2. The release digest is signed by the Release Authority key (`BCT885bc...`) and sealed permanently on-chain in a `frontend_release` transaction.
3. Node servers inspect local frontend hashes before serving; any modification triggers an immediate `HTTP 403 Security Lock`.
4. Client browsers verify integrity on load; if any discrepancy is detected, a persistent **Security Alert Badge** is activated, warning the user immediately.

---

## 14. Multi-Layered Cyber Defense: Anti-DDoS, Replay & Sybil `/24` Hardening

LockTrace incorporates multiple interlocking cyber defense shields:
1. **Per-Wallet Mempool Quota (`MAX_PENDING_TX_PER_WALLET = 25`):** Restricts single addresses from spamming the mempool.
2. **Priority RBF Mempool Eviction:** Protects against mempool saturation by evicting lowest-fee transactions on the 5,000-tx ceiling.
3. **Emergency LWMA Failsafe:** Steps difficulty down by 1 hex zero per 60s after 120s stalls (floored at 4 post-block #1304) to prevent network deadlocks.
4. **Bounded Sliding-Window Rate Limiter:** Bounds memory tables (25,000 IP buckets, 50,000 sig cache entries) to prevent RAM exhaustion.
5. **Full-History Signature Replay Immunity:** $O(1)$ set lookup over all committed and pending signatures guarantees zero transaction replay.
6. **IPv4 `/24` & IPv6 `/48` Subnet Deduplication:** Normalizes validator IPs to prevent cloud VM Sybil attacks from draining the 40% Active Validator Quorum Pool.
7. **SSRF-Hardened P2P Gossip:** Rejects loopback, link-local, multicast, and RFC-1918 private IP endpoints.

---

## 15. Decentralized Node Runner (`node_runner.py`) & P2P Topology

`node_runner.py` is a single-file, zero-external-dependency Python 3 application serving as a full validator, miner, and local web wallet:
- **Local Sovereign Mode:** `python node_runner.py --local --open`
- **Warp Fast Sync Mode:** `python node_runner.py --local --sync-mode snapshot --open`
- **GPU Mining Node:** `python node_runner.py --server --port 5050 --gpu --wallet BCT...`
- **Public Validator RPC:** `python node_runner.py --server --port 5050 --wallet BCT...`
- **Photos (v2.39.0):** the node downloads, verifies, stores and serves the photos of the chain.

---

## 16. Comprehensive Threat Model & Formal Verification Matrix

| Attack / Failure Vector | Threat Mechanism | LockTrace Defense Mechanism | Complexity / Bound |
|:------------------------|:-----------------|:-----------------------------------|:-------------------|
| **Mining Stall / Chain Deadlock** | Sudden drop-off in active mining hashrate | **Emergency LWMA Failsafe** steps difficulty down (-1 hex zero / 60s past 120s, floor 4 post-#1304) | **$O(1)$ Recovery** |
| **Mempool Saturation Spam** | Botnet flooding 10,000+ zero-fee transactions | **Priority Replace-By-Fee (RBF)** evicts lowest-fee txs on 5,000 ceiling + 25-tx per-wallet cap | **$O(\log N)$ Eviction** |
| **P2P Bandwidth Spike / Congestion** | High transaction volumes bloating block gossip | **P2P Compact Block Relay (BIP-152)** transmits 16-hex short IDs, cutting payload > 90% | **$O(1)$ Propagation** |
| **Initial Node Sync Latency** | Downloading full historical chain from Genesis | **State Snapshot Warp Sync** restores state root, replaying only recent 1,000 blocks to tip | **Seconds vs Hours** |
| **Concurrent PoW & P2P Race (Fork)** | Local sequencer mines while peer submits same height | **3-Phase Atomic CAS Fork Guard** verifies tip height and previous hash before commit | **0% Fork Probability** |
| **Minerva Timing Attack** | Side-channel timing variance in ECDSA signature verification | **Constant-Time OpenSSL SECP256k1** C-backed verification (CVE-2024-23342 mitigation) | **Constant Time** |
| **Datacenter Sybil Quorum Attack** | Spawning 100 cloud nodes in same subnet to drain 40% quorum pool | `_extract_node_host_key` normalizes to IPv4 `/24` & IPv6 `/48` + wallet deduplication | **Max 1 Vote / Subnet** |
| **Signature Malleability** | Relay inverting signature $(r, -s \pmod N)$ | **BIP-62/146 Low-S Enforcement** ($s \le \lfloor N/2 \rfloor$) strictly enforced on all transactions | **Deterministic $s$** |
| **Frontend CDN Hijacking** | Compromised web server delivering malicious JS | **On-Chain Release Sealing** + Node SHA-256 lockout + Browser Persistent Security Alert | **HTTP 403 + UI Alert** |

---

## 17. Roadmap & Protocol Evolution

- **v1.0 – v1.6 (Completed):** Mainnet Genesis, Tri-Tier 50/40/10 PoW + Validator Quorum + Observer Staking consensus, BlocTag SocialFi royalties, `.bct` BNS registry & marketplace, Base Mainnet `wBCT` 1:1 cross-chain bridge, Uniswap v4 liquidity pool.
- **v1.9 (Completed):** On-chain SHA-256 + IPFS CIDv1 Frontend Release Integrity Shield, Quote-Repost attribution cards, Explorer BNS/wallet full-history indexing, Persistent Mainnet Security Discrepancy Alert System.
- **v2.2.0 (Completed):** 3-Phase Atomic CAS Non-Blocking Block Producer, $O(1)$ Incremental Delta SQLite WAL Engine, $O(\Delta)$ Multi-Worker Sync, Anti-DDoS Per-Wallet Mempool Quotas, IPv4 `/24` Sybil Subnet Hardening, and Stat-Memoized Integrity Gate.
- **v2.5.0 (Completed):** Anti-Stall Emergency LWMA Failsafe (120s difficulty relaxation), Priority Replace-By-Fee (RBF) Mempool Admission & Eviction, Constant-Time SECP256k1 Cryptography Engine (OpenSSL C-backed, Minerva mitigation), $O(1)$ Reverse-Cursor Transaction Indexing & Query Scalability.
- **v2.6.0 (Completed):** P2P Compact Block Relay (BIP-152 standard, short 16-hex txids, ~90-95% network bandwidth reduction, roundtrip reconstruction via `/p2p/getblocktxn`).
- **v2.7.0 (Completed):** Decentralized State Snapshot Warp Sync (deterministic state root over sorted accounts & BNS records, rolling 1,000-block verification), Hybrid OpenCL GPU & Multi-Worker CPU Miner Engine (`core/gpu_miner.py`, `node_runner.py`).
- **v2.8.0 (Completed):** Native Rust Acceleration Core (`crates/locktrace_core`), Multi-Layer Bridge Hardening (LT-SOL-01), ECDSA Space Cast Authentication (LT-WEB-01), DOM XSS Attribute Sanitization (LT-WEB-02), Nginx Strict HTTPS Enforcement & CSP Hardening (LT-NGX-01), Thirdweb Engine EVM Address & BigInt Validation (LT-TWB-01).
- **v2.8.1 (Completed):** Cryptographic Sentinel Nonce Serialization (LT-POW-01), Strict SPV Merkle Proof Validation (LT-MRK-01), SECP256k1 Curve Point Validation & 33-Byte Compressed Parity (LT-CRY-01), Cross-Chain Canonical Address Ingress Normalization (LT-SOL-02), Multi-Core Parallel Thread Mining & Honest Telemetry (LT-GPU-01), and Master 100k Bot Army / Sybil Testnet Benchmark Suite.
- **v2.8.2 (Completed):** Zero-Bypass Public Key Address Derivation (rejection of off-curve/invalid keys with None without fallback spoofing), Strict Exception-Based Merkle Duplicate Rejection (CVE-2012-2459 with ValueError), Single-Transaction Block SPV Proof Parity (`proof_steps=[]` when `leaf == root`).
- **v2.8.3 (Completed):** Creator Follow Royalty On-Chain Indexing & UI Attribution, WrappedBCT Canonical Hash Double-Mint Immunity (`mapping(bytes32 => bool)`), PoW Single-Pass Execution & Worker Sync, Explorer Search DoS Defense (50-record cap), and Quick Compose Fee Synchronization (0.10 BCT).
- **v2.8.4 (Completed):** Systemd EnvironmentFile & Auto 256-bit Secret Provisioning (LT-SRV-01), URL Regex Isolation Sentinel (NEW-01), Coinbase Spot Price Feed CSP & Nginx Location Header Preservation (NEW-02 & NEW-03), Anti-Spoofing Quote Guard (NEW-04), WrappedBCT Un-Indexed Event Log Parity (NEW-05), Atomic Reference-Swap State Indexes (NEW-06), and Reply Regex Hyphenation & .env Inline Comment Parsing (NEW-07).
- **v2.8.5 (Completed):** Nginx Health Endpoint Proxy Rate Limiting & Real IP Forwarding (REV11-01), WrappedBCT Mapping Parity (REV11-02), Thirdweb Sensitive Secret Masking (REV11-03), SPV Proof Depth Bounds (REV11-04), WrappedBCT Ownable2Step Governance (REV11-05), Dynamic OpenCL Clamping & HTTP Timeouts (REV11-06).
- **v2.8.6 (Completed):** PoW Zero-Allocation Leading Byte Checks (AUD12-01), Thirdweb Secret Redaction (AUD12-02), WrappedBCT Gas SSTORE Optimization (AUD12-03), Web Push Length Bounds & Bounded Thread Pools (AUD12-04), Mnemonic BIP-39 NFKD Normalization (AUD12-05), Compact Block Invariant Verification (AUD12-06), Shared Miner Engine Singleton (AUD12-07), Nginx HTTP CSP Hardening (AUD12-08).
- **v2.8.7 (Completed):** Thirdweb CLI Process Exit Clean Termination (AUD14-01), SECP256k1 Curve Point Single-Pass Decompression (AUD14-02), PoW Nonce Offset & SHA-256 Midstate Stream Cloning (AUD14-03), Frontend DOM XSS Attribute Sanitization & Escaped Market Feeds (AUD14-04), Automated Production Rust maturin Build & Systemd LimitNOFILE (AUD14-05), Nginx Wallet Endpoint Request Body & Timeout Bounds (AUD14-06), SSH Log Inspector Timeout & Credential Masking (AUD14-07), Mnemonic Case Normalization (AUD13-01).
- **v2.8.8 (Completed):** Frontend Embedding Text Slicing Bug Fix (AUD15-01), Secret Masking Regex Callable & Dual DB Fallback (AUD15-02), Checked Arithmetic Integer Overflow Immunization (AUD15-03), Nginx Child Location CSP Inheritance & /integrity.json Parity (AUD15-04), Full BIP-39 NFKD Normalization Prior to Validation (AUD15-05), P2P Compact Block Version, Raw JSON & Short ID Verification (AUD15-06), Thirdweb 0x Key Normalization & CLI Flag Injection Defense (AUD15-07), Audit Bundle Privacy Filters & Dynamic Protocol SSOT (AUD15-08).
- **v2.8.9 (Completed):** High Start-Nonce Rayon Clamping (AUD16-01), Prioritized Non-Empty Database Discovery (AUD16-02), DOM XSS Attribute Sanitization (AUD16-03), P2P Compact Block Header & Duplicate ID Defense (AUD16-04), Thirdweb 64-Hex Validation & Dual-Prefix Key Redaction (AUD16-05), BIP-39 Pre-Split NFKD Unicode Normalization (AUD16-06), Audit Bundle Privacy Filters & Output XML Parity (AUD16-07), Universal Protocol SSOT Version Synchronization (AUD16-08).
- **v2.9.0 (Completed):** P2P getblocktxn Rate-Limit & Index Amplification Defense (AUD17-01), State Snapshot Memoization & Rate-Limit Guard (AUD17-02), P2P Gossip HTTP Redirect SSRF Protection (AUD17-03), Compact Block Miner Signature Forwarding (AUD17-04), Nginx /p2p/ Reverse-Proxy Routing (AUD17-05), Validator Stake/Unstake Rate-Limiting (AUD17-06), Authenticated Web Push Unsubscribe (AUD17-07).
- **v2.9.1 (Completed):** Bridge Gas Drain Prevention & Contract Deduplication Check (AUD17B-01), Rust PoW u64 Overflow-Free Ceiling Division (AUD17B-02), Wallet 64-Hex & SECP256k1 Curve Order Validation (AUD17B-03), Bridge Burn Queue Unrecoverable HTTP 400/422 Drain Protection (AUD17B-04), Bridge Relayer NoneType & FD Leak Guards (AUD17B-05), Prioritized Data DB Path & Decimal Loss Elimination (AUD17B-06), Netlify /p2p/* Forwarding Rule (AUD17B-07).
- **v2.9.2 (Completed):** Web3 v6 Compatibility & POA Middleware Cleanup (AUD18-01), Bridge Confirmation Deferral against Premature FAILED Locks (AUD18-02), Rust PoW Inclusive Range & u64::MAX Boundary Support (AUD18-03), Bridge Relayer 0x Canonical Prefix & Gas Defense (AUD18-04), BIP-39 NFKD Unicode Normalization & Order Consolidation (AUD18-05), Nginx Permissions-Policy Child Location Inheritance (AUD18-06), Audit Packaging & SSOT Protocol Synchronization (AUD18-07).
- **v2.9.4 (Completed):** Bridge Queue Anti-Deadlock on Invalid/Unsealed Orders (AUD19-01), Bridge Burn Decimal Precision & 1 wBCT Minimum Anti-Dust Limit (AUD19-02), Nginx default_type Content-Type De-duplication (AUD19-03), Whitepaper PDF Generator Universal Header Filter (AUD19-04), Local Node Sync File List Expansion (AUD19-05), Double SHA-256 & Constructor Parameter Doc Parity (AUD19-06), Repomix Configuration & Base64 SVG Asset Filter (AUD19-07).
- **v2.9.4 (Completed):** Device Vault Fail-Closed Encryption & Legacy Migration (F-01), Persistent Equivocation Slashing (F-03), Wallet-Deduplicated Attestation Quorum (F-04), Exact Bridge Amount Matching (F-05), Relayer/Contract Mint Caps & Timelock (F-06), Hash-Pinned Script CSP with Self-Hosted Libraries (F-07), Retry-Safe Pending Bridge States (F-08), Wallet-Signed Bridge Orders (F-10), Stalled Lock Auto-Resume (N-01).
- **v2.9.5 (Completed):** Production-Default Frontend Integrity Guard (`BCT_DEV_MODE=false`), Bridge Relayer Gross Burn Amount & Case-Insensitive Deduplication, Mempool Spendable Balance & Validator Slashing Percentage Enforcement, BNS Accept-Offer & Validator Unstake Nonce/Replay Hardening, Cross-Node P2P Ledger/BNS Parity, Multi-Worker SQLite State Sync, Snapshot BNS Persistence, and BlocTag Whitepaper Rebranding.
- **v2.9.6 (Completed):** Zero-Custodial Server Enforcement (disabling custodial Path B server-side key generation/import), Consensus Timestamp Monotonicity & Anti-Spoofing (eliminating artificial stall-drop difficulty reduction), and Client-Side Device Vault Hardening with per-encryption random IVs via CSPRNG.
- **v2.9.7 (Completed):** Anti-Whale Transfer Ceiling (`MAX_TRANSACTION = 10_000_000` BCT, <10% circulating supply ceiling), Zero-Fee Dust Spam Mitigation (`MIN_TRANSFER_FEE = 0.001` BCT), Validator Stake/Unstake Concurrency Mutex and positive amount enforcement, and P2P `node_runner.py` accounting parity on `bns_accept_offer`.
- **v2.9.8 (Completed):** Wallet Negative Balance & Mempool Deduping Hardening, zero-floor balance mathematical clamp (`max(0, ...)`), wallet analytics outflow double-fee fix, and frontend non-negative formatting parity.
- **v2.9.9 (Completed):** Space Social Multi-Follow & Web3 Action Re-Enablement (`btnProfileFollow.disabled` lifecycle reset across creator navigation, `web3ModalTimer` race condition elimination, `isFollowInProgress` guard, and P2P signature canonical parity).
- **v2.10.0 (Completed):** Dedicated Receive BCT Widget (`#receive-bct-modal`), Live Payment Radar with on-chain polling, and Profile Navigation History Stack (`userProfileHistoryStack`, `navigateBackUserProfile`, `closeUserProfileDirectly`).
- **v2.10.1 (Completed):** Wallet Security & Vault Modal Mobile Alignment, DOM hierarchy parity, and responsive single-column mobile stacking.
- **v2.11.0 (Completed):** Base L2 `WrappedBlocTag` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) Multi-Relayer Quorum Consensus & Uniswap v4 DEX integration, MetaMask SDK Direct Native Mobile Signing, EIP-6963 multi-wallet discovery, and 100% English UI unification.
- **v2.12.1 (Completed):** Cross-Chain Bridge Mobile & PWA Optimization, unblocking WebKit standalone deep links, eliminating SDK recursive reset traps, adding 1-tap in-app DApp browser launchers, and real-time bidirectional route indicators.
- **v2.12.2 (Completed):** Concurrency & Lock-Order Hardening (AB-BA deadlock fix), TOCTOU nonce race mitigation, adaptive cooldown DoS protection, DOM XSS sanitization, and 2-click mobile drawer navigation.
- **v2.12.3 (Completed):** Simple Mode Stitch Follower/Following Screens & Navigation, Multi-Language Internationalization & Protocol Parity with Stitch `Modern Crypto Wallet App`.
- **v2.13.0 (Completed):** Protocol Rooms — On-Chain Reddit-Style Public Spaces with Special IDs (`RM-XXXXXXXX`), Tiered Anti-Squatting Pricing (`10/25/50 BCT`), Consensus-Immutable Room Avatars (`+2.00 BCT`), Topics, Nested Replies, Room Ownership Transfer (`room_transfer`) & Permanent Wallet Burn (`wallet_burn`).
- **v2.14.0 (Completed):** Consensus-Enforced Burned-Wallet Royalty Redirection to Treasury, Space Post Royalty Transfer (`space_royalty_transfer`, `0.50 BCT`, max 3 transfers / 365-day rolling window), Adaptive Abuse Shield & Tor Exit Write Protection, and Simple Mode `SCR-ROOMS` Router Optimization.
- **v2.15.0 (Completed):** Atomic Bulk Space Post Royalty Transfer (`space_royalty_transfer_all`, `1,000.00 BCT`, wallet-independent per-post 3/365d enforcement, automatic skipping of capped posts, zero-drift conservation) and Pro Mode Profile Bottom-Nav Viewport Pinning.
- **v2.16.0 (Completed):** Staking & Locked Collateral Security Hardening — exact 10% Observer pool reservation (`reserved_obs_u`), burned-wallet stake/reward exclusion, 1-hour anti-flash-staking lockup + wallet cooldowns, cumulative `100,000 BCT` stake cap, partial unstake `< 100 BCT` dust guard, and slashed collateral accounting clarity.
- **v2.17.0 (Completed):** 2-Step Recipient-Consent Asset Transfers (`propose → accept / reject / cancel`) for `.bct` handles, Protocol Rooms, and Single/Bulk Space Post Royalties — zero fee charged until recipient ECDSA acceptance, preventing unsolicited asset dumping, with unified Control Center & Profile Approvals UI in Pro & Simple Mode.
- **v2.18.0 (Completed):** Full Space Post Ownership Transfer (transferring both post ownership and royalties while preserving immutable `original_author` provenance) and On-Chain Post Journey Timeline (`Detaylar` modal) across Pro & Simple Mode.
- **v2.19.0 (Completed):** Deep Security & Performance Hardening — ECDSA-authenticated Web Push testing (`PUSH_TEST`), global `/api/v1/` GET rate limiting + heavy-route guards + `safe_int` crash prevention, revision-keyed `/api/v1/stats` TTL caching, Zero-FOUC Boot Shield & Material Symbols FOUT elimination, Staking Vault Total/Slashed accounting parity, Protocol Rooms On-Chain History & Provenance Journey (`#room-journey-modal`), and strict Guest Shared Link isolation.
- **v2.20.0 (Completed):** 5-Pass Core Security Audit & Zero-Free-Spam Protocol Hardening — SSOT anti-spam fees on `bns_set_primary` (`0.05 BCT`), `bns_set_price` (`0.05 BCT`), `bns_offer` (`0.05 BCT`), and `bns_cancel_offer` (`0.01 BCT`), `submit_mined_block` `sender_pays` solvency & type hardening, zero-copy O(1) two-tier signature replay guard (`_is_signature_used`), `verify_full_chain_integrity()`, RBF mempool protection for critical 0-fee protocol transactions, recipient/global 2-step transfer Sybil caps (`50 / 2,000`), burned-wallet completeness across BNS marketplace & `attest_block`, Bridge Relayer `100k/500k` circuit-breakers, Nginx canonical Port 80 redirect, and 23/23 automated security tests.
- **v2.21.0 (Completed):** Fork-Safe PoW Difficulty Hardening (`POW_HARDENING_HEIGHT = 1304`) raising post-activation base difficulty to `5` (~1.05M hashes/block) and enforcing a hard minimum/stall-recovery floor of `4` (~65.5K hashes/block, eliminating idle-period difficulty-1 degradation) up to LWMA ceiling `8`, alongside pure-vector 32×32 SVG branding and verified `contact@bloctag.space` domain authentication for BaseScan wBCT parity.
- **v2.22.0 (Completed):** Live Base L2 Relayer & AMM v2.0 Telemetry — single-batch Base Mainnet RPC telemetry (`/api/v1/market/bot-wallets`) surfacing real-time ETH/USDC/wBCT balances for the Bridge Relayer and AMM Nodes (`Alpha`, `Beta`, `Gamma`) across both Bridge & Explorer UIs (zero mock data), paired with the hardened `wbct_market_maker.py` v2.0 BTC+ETH+XRP cumulative basket engine with dynamic 1–3 wallet splitting and gas/spend circuit-breakers.
- **v2.23.0 (Completed):** Unified Mode-Agnostic Guest Shared-Link Standard (`/post/`, `/profile/`, `/room/`, `/topic/`) with strict shared-item isolation, fixed bottom Join CTA (Desktop → Home, Mobile → PWA Install Gate), guest push-popup suppression, English-default Anti-Scam & Official Site Verification Widget (pump.fun warning, verified Base wBCT `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`, live ECDSA domain integrity status) across Web Home and Mobile PWA Gate, circular BlocTag mobile onboarding branding, dynamic Pro Reels viewport fitting, temporary 2-way Bridge limits (`15–50 BCT`, `0.20%` fee) & `3.00 BCT` minimum Layer-1 transfer, Adaptive API PoW Human Challenge (`/api/v1/auth/human-challenge`) + 1-bonus/IP/24h anti-Sybil cap + Turnstile hook, Cloudflare R2 + Litestream continuous SQLite WAL replication, and AMM v2.2 organic 2–10 min 3-wallet BTC/ETH/XRP sync.
- **v2.24.0 (Completed):** Full-Stack Security Audit Remediation & Institutional L2 Governance — migrated `WrappedBlocTag` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) ownership via `Ownable2Step` to a verified **2-of-3 Safe Multisig** (`0x59699Ae96C27164dd4f5c048c84d41662FcE8620`); hardened L1↔EVM Bridge (`claim_burn` pre-DB on-chain verification, confirmed-only L1 lock check, multi-block relayer finality guard), AMM Market Maker (`MAX_SLIPPAGE_BPS` `amountOutMinimum` MEV protection, `120s` deadline, EIP-1559 gas), L1 consensus (slashed validator mempool unstake eviction, `sender_pays` mempool solvency, BNS `fee_bearing_types` supply conservation, atomic `BEGIN DEFERRED` SQLite snapshots), `node_runner.py` (SSRF 3xx redirect blocking, v2.21+ PoW hardening parity, delegated `--wallet` payout verification, multi-worker/Rust PoW), Rust FFI DoS bounds (`locktrace_rs` v2.24.0), Push/Thirdweb/CORS hardening, and Frontend/PWA secret scrubbing, SW MIME cache defense, and desktop Simple Mode fix (23/23 automated security tests passing).
- **v2.25.0 (Completed):** Deep Security Audit Hardening & Stitch Day/Night Theme Suite — closed hex-case/`0x` ECDSA signature replay across L1 ledger & API rate limiter; enforced cryptographic Release Authority signature + supply conservation on `apply_verified_state_snapshot()`; restricted `Block.calculate_hash()` legacy fallback strictly to `index <= 884`; aligned deterministic `submitted_ts` LWMA difficulty & strict `net_units == 0` supply conservation in `verify_full_chain_integrity()`; hardened SPV `verify_merkle_proof()`, compact block bounds (`<= 5,000` txs + canonical hash recomputation), transactional `load_delta_state()`, and Rust/Python `0x`/Merkle/short-ID parity (`locktrace_rs` v2.25.0); hardened `node_runner.py` block verification (Low-S, mandatory pubkey, deprecated system-tx rejection, bounded SSRF-safe fetches), rightmost `X-Forwarded-For` IP resolution, Push replay protection, unconditional Bridge Relayer L1 depth finality, and minimal-env fail-closed Thirdweb CLI; eliminated frontend DOM XSS sinks (`sanitizeJsAttr`, BaseScan/avatar/hex allowlists), added Nginx `server_tokens off` + HSTS `preload`, and shipped the full **Stitch Day/Night Theme Suite** across Desktop Web, Pro Mobile, and Simple Mode (toasts, notification drawer, modals, glass/solid nav contrast) with **58/58 automated local security & consensus tests passing**.
- **v2.30.0 (Completed):** Phase 3A Consensus & P2P Cryptographic Hardening (`V3_CONSENSUS_HEIGHT = 1500` Block v3 signature-committed `merkle_root`, strict P2P ECDSA verification, RFC 6979 deterministic signing, fail-closed autonomous mining, 128-block fork-choice reorg) + Comprehensive Audit Regression, Consensus/Bridge/V4 Market Maker, Push & Stitch Theme Hardening.
- **v2.31.0 (Completed):** Phase 3B-1 Frontend Supply-Chain & Browser Vault Hardening — removed `https://cdn.tailwindcss.com` completely in favor of a self-hosted, SHA-256 SRI-pinned `frontend/vendor/tailwind.min.css` and stripped `cdn.tailwindcss.com` from all CSP headers; upgraded browser PIN vault PBKDF2 to `600,000` iterations with silent auto-upgrade; upgraded PIN-less device vault to a WebCrypto `non-extractable` 256-bit `AES-GCM` `CryptoKey` in `IndexedDB` (`v4`) with automatic migration and legacy `locktrace_device_entropy` removal.
- **v2.32.0:** Phase 3B-2 & Phase 3C — eliminated all 868 inline HTML event attributes (`frontend/index.html` + `simple-mode.js`) via zero-`eval` centralized event delegation and enforced CSP `script-src-attr 'none'`; implemented BNS Offer Escrow (`BNS_ESCROW_VAULT_ADDRESS`), bounded offer expiration TTL + zero-fee `bns_expire_offer` reclaim, automatic superseded escrow refunds, and atomic BNS state/ledger pre-validation; implemented deterministic stake-derived validator/observer rewards behind `V4_CONSENSUS_HEIGHT` (activation deferred; the 40% pool stays limited to online, attesting nodes) and permissionless dual-signature on-chain slashing (`validator_slash`).
- **v2.35.0 (Completed):** Full-Stack 3-Wave Deep Security & Reliability Remediation — Wave 1: Block v3/v4 consensus & PoW 7-field canonical header parity, `validator_slash` dedup/vault protection & priority mempool preemption, `escrow_refunds` strict consensus verification, Rust `compact.rs` serde alignment, IndexedDB non-extractable DeviceKeyStore race/fallback/epoch hardening, PIN unlock mutex & exponential backoff, Service Worker Network-First SRI/vendor protection & open-redirect defense; Wave 2: Space domain-separated ECDSA signing (`SPACE_POST:`/`LIKE:`/`COMMENT:`), pre-auth replay-burn elimination, IPv6 `/64` rate-limit normalization, RFC 6979 deterministic `Wallet.sign()`, persisted SQLite equivocation proofs & `mempool_tombstones`, full state snapshot root parity, Base Mainnet `WrappedBlocTag.sol` ABI/bytes32 relayer alignment + RPC failover, fail-closed Uniswap V4 `getSlot0()` market maker, hardened Nginx & private-staging deploy scripts; Wave 3: BNS Escrow disclosure + TTL selector + zero-fee expired escrow reclaim UI, fail-closed local SHA-256 `verifyFrontendIntegrityState()`, BIP-39 4-bit checksum validation, active-escrow `burn_wallet` protection, and Simple Mode Day-Mode/UX polish.
- **v2.36.0 (Completed):** Full English UI/API/Notification standardization across backend (`server.py`, `core/blockchain.py`) and frontend (`index.html`, `simple-mode.js`), Validator Staking APR 40% Quorum Pool calculation fix (`86.4 BCT/day`, `31,536 BCT/year`), `UNSTAKE_UNBONDING_SECONDS = 86400` (24h unbonding) SSOT alignment, Multi-RPC Base burn quorum verification, Thirdweb removal, and complete documentation/version parity.
- **v2.37.1 (Completed):** Corrected wallet activity, room proceeds, sender-paid transfer display, Space search, and BNS tier display.
- **v2.38.0 (Completed):** V4 On-Chain Consensus Rewards (`V4_CONSENSUS_HEIGHT = 2000`) — on-chain ECDSA validator attestation proofs (`[N-3..N-1]`, anti-replay), solo-validator `40% → 25%` decay with 1-week (`30,240`-block) reset lock, `45% + 5%` proposer attestation inclusion bonus (undistributed shares stay unminted in `TREASURY_ADDRESS`), and deterministic 100-block epoch (`min 10 blocks`) observer pool; incremental wallet/block storage persistence & batched concurrent balance reads; UI v2 BNS handle listing consensus signing (v50) and isolated off-chain BETA binary photo share protocol (v51).
- **v2.39.0 (Completed):** On-chain photos with a local AI check, 80% royalties on likes and comments, 50/40/10 split of post and photo fees, photo download and serving in `node_runner.py`, and the BlocTag Home page in UI v2.
- **v2.39.1 (Completed):** Non-consensus security and reliability hardening across P2P photo fetching (`?local=1` & on-chain reference gating), multi-SOS progressive JPEG & `APP0`/`APP2`/`APP14` metadata validation, upstream photo proxy HTTP status preservation, BNS handle normalization on photo posts, and UI v2 (`v69`) CSS/DOM/Site Security/storage hardening.
- **v2.39.2 (Completed):** Full-stack consensus, bridge, and frontend hardening — chain-bound validator attestation acceptance, 2-step `.bct` handle binding verification, V3/V4 `validator_unstake` & V4 observer/validator reward parity across `core/blockchain.py` and `node_runner.py`, tuple-scoped bridge claim negative cache, Base RPC quorum/failover & `BEGIN IMMEDIATE` SQLite concurrency, signed `metamask-sdk.js` UI v2 inventory (`v70`), PIN-to-device encryption persistence, and Classic Pro (`v152`) bridge vault pinning.
- **v2.39.4 (Completed):** Full-stack performance, reliability, and PWA optimization — fixed `validator_slash` `tx_amt_u` parity in `_apply_block_to_v3_validation_state`, O(N) chain validation & Copy-on-Write mempool indexers, `locktrace_rs` native Merkle/PoW wiring, SQLite WAL/mmap/pooling with zero `ResourceWarning`s, incremental `node_runner.py` ledger cache, bounded P2P gossip fan-out, cached `/api/v1/health` & ETag/304 responses, parallel Base RPC quorum with 5s head cache, `BridgeRelayer` WAL/`TimeExhausted`/gas-ceiling/`SIGTERM` hardening, and UI v2 (`v82`) cache-first Service Worker, lazy SRI-pinned `ethers.js`, offline client-side QR SVG generator (`uiv2/js/qr.js`), and WCAG AA accessibility polish.
- **v2.40.0 (Completed):** Standalone node (`node_runner.py`) registration-before-attestation ordering, per-height unstaked observer attestation backoff, explicit `--role observer` mining bypass, and UI v2 (`v84`) desktop fullscreen Wallet layout, fluid compact/8-decimal balance typography, and auto-expanded confirmed block balances.
- **v2.39.3 (Completed):** Security audit remediation & narrative/documentation alignment — `validator_slash` stake-cap/replay parity in `is_chain_valid` and `node_runner.py`, fail-closed V3+ on-chain `evm_address` relayer verification, server-side `/uiv2/` 403 tamper lock & `no-store` on `/uiv2/integrity.json`, `/api/v1/rooms/notifications` rate-limiting, Classic v4-only vault persistence in modern browsers, secure `mkdtemp` backup tempdirs, Nginx Port 80 `server_tokens off`, pinned Python dependencies, VPS `PHOTO_AI_TOKEN` authentication, and full cross-document Whitepaper/README/UI v2 (`v81`) narrative parity.
- **v2.37.0** — Wallet balance consistency, sender-paid fee previews, bridge claim compatibility and PWA cache isolation. No change to monetary rules.
- **v2.36.1:** VPS & Nginx edge security hardening (port 443 `default_server` `return 444` direct-IP drop, `proxy_hide_header` single-layer security/CSP alignment, Fail2ban `nginx-limit-req` + `nginx-botsearch` jails, `BCT_CORS_ORIGINS` deduplication, `https://locktrace.space` Genesis node endpoint) and documented historical Block `#476` → `#1098` solvency audit trail.
- **v3.0+ (Future Research):** Optional zk-SNARK shielded transfers, decentralized encrypted direct messaging (E2EE ECDH over SECP256k1), and native cross-chain HTLC atomic swaps.

---

### References
1. Nakamoto, S. (2008). *Bitcoin: A Peer-to-Peer Electronic Cash System.*
2. Koblitz, N. (1987). *Elliptic Curve Cryptosystems.* Mathematics of Computation, 48(177), 203–209.
3. Pornin, T. (2013). *RFC 6979: Deterministic Usage of the Digital Signature Algorithm (DSA) and ECDSA.* IETF.
4. Palatinus, M., et al. (2013). *BIP-0039: Mnemonic Code for Generating Deterministic Keys.*
5. Corallo, M. (2016). *BIP-0152: Compact Block Relay.*
6. Castro, M., & Liskov, B. (2002). *Practical Byzantine Fault Tolerance and Proactive Recovery.* ACM TOCS.
7. Merkle, R. C. (1987). *A Digital Signature Based on a Conventional Encryption Function.* CRYPTO '87.

### v2.13.0 Addendum: Room Ownership Transfer, Permanent Wallet Burn & Signature Binding

- **Protocol Room Ownership Transfer (`room_transfer`, 0.50 BCT: 50% Treasury / 50% Miner-Validator pool):** Only the current owner can hand a room to a `BCT...` address or a `.bct` handle. All future creator royalties (30% per topic, 20% per reply) follow the new owner; `original_creator`, `transfer_count` and `transfer_history` stay on-chain. Transfers to burned, treasury or system addresses are rejected, and a rogue `room_transfer` from a non-owner is ignored at consensus level.
- **Permanent Wallet Burn (`wallet_burn`):** A user-signed, irreversible close of a wallet (`WALLET_BURN:<address>:PERMANENT_IRREVERSIBLE_DESTROY`). Remaining liquid BCT is absorbed into the Treasury and the address enters a consensus-level burned set: it can never sign again, never receive BCT, `.bct` handles or rooms, and can never re-register. System and release-authority addresses cannot be burned. Available in Simple Mode (Menu) and Pro Mode (Wallet Vault).
- **ECDSA Payload Binding:** `ROOM_CREATE` now signs the description, `ROOM_TOPIC` signs the body and `ROOM_REPLY` signs `parent_reply_id`, so a signed request can no longer be re-used with altered content.
- **Rendering Hardening:** Protocol Rooms inline handlers no longer embed user text (removes an `onclick` string-escape injection vector).
- **Transfer Ceiling:** `MAX_TRANSACTION` is now `10_000_000` BCT. Sender-pays transfers show the full amount to both parties with a separate fee line.
- **Full-Page Protocol Rooms:** Rooms are a dedicated page (Pro Mode `Protocol Rooms` tab, Simple Mode `SCR-ROOMS`) instead of a modal widget.
