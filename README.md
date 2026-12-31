# 🛡️ BlocTag: Decentralized Layer-1 Blockchain (Developed by LockTrace)

<p align="center">
  <img src="frontend/icons/locktrace_logo.png" width="128" height="128" alt="BlocTag Logo — Developed by LockTrace" />
</p>

[![Mainnet Status](https://img.shields.io/badge/Mainnet-Online%20%28Stockholm%29-10b981?style=for-the-badge&logo=oracle)](https://locktrace.space)
[![Total Supply](https://img.shields.io/badge/Total%20Supply-1%20Trillion%20BCT-2563eb?style=for-the-badge)](https://locktrace.space)
[![Base Mainnet wBCT](https://img.shields.io/badge/Base%20L2-wBCT%20Bridge-0052ff?style=for-the-badge&logo=coinbase)](https://basescan.org/token/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28)
[![GitHub](https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github)](https://github.com/LodosLawson/locktrace-blockchain)
[![X / Twitter](https://img.shields.io/badge/X-@bloctag-000000?style=for-the-badge&logo=x)](https://x.com/bloctag)
[![Telegram Channel](https://img.shields.io/badge/Telegram-Channel-229ED9?style=for-the-badge&logo=telegram)](https://t.me/LOCKTRACESPACE)
[![Telegram Community](https://img.shields.io/badge/Telegram-Community-0088cc?style=for-the-badge&logo=telegram)](https://t.me/+boFrw-gPj0g5ODEy)
[![Instagram](https://img.shields.io/badge/Instagram-@bloctag-E4405F?style=for-the-badge&logo=instagram)](https://www.instagram.com/bloctag)
[![YouTube](https://img.shields.io/badge/YouTube-@bloctag-FF0000?style=for-the-badge&logo=youtube)](https://youtube.com/@bloctag)
[![TikTok](https://img.shields.io/badge/TikTok-@bloctag-000000?style=for-the-badge&logo=tiktok)](https://www.tiktok.com/@bloctag)
[![Official Email](https://img.shields.io/badge/Email-contact%40bloctag.space-EA4335?style=for-the-badge&logo=gmail)](mailto:contact@bloctag.space)

**BlocTag** is an independent, high-performance Layer-1 decentralized blockchain ledger **developed by LockTrace** for sovereign asset custody, instantaneous peer-to-peer settlement, censorship-resistant on-chain social networking, and cross-chain liquidity. Engineered with deterministic macro-monetary rules, BIP-39 mnemonic key derivation, SECP256k1 ECDSA cryptography, tri-tier hybrid 50% PoW + 40% BFT Quorum + 10% Observer Stakers consensus, native Name Service (BNS `.bct`), and cryptographically signed on-chain frontend releases.

---

## 🌐 Official Channels & Community Links

- **Official Web Portal & Web3 DApp:** [https://bloctag.space](https://bloctag.space) / [https://locktrace.space](https://locktrace.space)
- **Official Contact & Inquiries:** [`contact@bloctag.space`](mailto:contact@bloctag.space) (Backup: [`locktracetoken@gmail.com`](mailto:locktracetoken@gmail.com))
- **X (Twitter):** [@bloctag](https://x.com/bloctag)
- **Telegram Announcements:** [@LOCKTRACESPACE](https://t.me/LOCKTRACESPACE)
- **Telegram Community Chat:** [t.me/+boFrw-gPj0g5ODEy](https://t.me/+boFrw-gPj0g5ODEy)
- **Instagram:** [@bloctag](https://www.instagram.com/bloctag)
- **YouTube:** [@bloctag](https://youtube.com/@bloctag)
- **TikTok:** [@bloctag](https://www.tiktok.com/@bloctag)
- **GitHub Repository:** [LodosLawson/locktrace-blockchain](https://github.com/LodosLawson/locktrace-blockchain)
- **Base L2 Contract:** [`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`](https://basescan.org/token/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28)

---

## 🏛️ Monetary Policy & Core Tokenomics

| Metric | Specification | Verification Rule |
| :--- | :--- | :--- |
| **Asset Symbol** | **BCT** (BlockChain Trace) | Native Layer-1 cryptographic ledger unit |
| **Total Supply** | **1,000,000,000,000.00 BCT** (1 Trillion) | Fixed in Genesis Block #0. Mathematically hard-capped; zero future minting or inflation. |
| **Genesis Treasury Vault** | `BCT_HAZINE_0000000000000000000000000000000000000000` | Holds uncirculated reserves, genesis subsidies, and welcome grants. |
| **Cross-Chain Bridge Vault** | `BCT_BRIDGE_VAULT_000000000000000000000000000000000` | Holds 1:1 escrowed L1 collateral backing EVM wrapped tokens (50 chars). |
| **Validator Staking Vault** | `BCT_STAKE_VAULT_00000000000000000000000000000000` | Holds 1,000.00 BCT PoS validator collateral qualifying for 40% Active Validator Quorum Pool (24h unbonding on unstake). |
| **Provable Burn Address** | `BCT0000000000000000000000000000000000000000` | Deflationary burn address (effectively provable lost key sink). |
| **Welcome Grant** | **1.00 BCT** automated protocol grant | Granted directly from Treasury Vault to every newly generated wallet address. |
| **Transaction Fee** | **1.0%** automated protocol fee (min `0.001 BCT`) | **50% returned to Treasury Vault** (ecosystem reserve pool funding block subsidies and welcome grants). Remaining 50% split **50% to Block Proposer/Miner**, **40% to Validator Quorum**, and **10% to Observer Stakers Pool**. |
| **Key Derivation** | **BIP-39 Mnemonic** + ECDSA SECP256k1 | 12-word seed phrase + 256-bit private key. |
| **Consensus Engine** | **Tri-Tier Hybrid 50% PoW + 40% Quorum + 10% Observer** | Dynamic SHA-256 target difficulty + validator multi-signature confirmation. |
| **EVM Bridge (Base L2)**| **Wrapped BCT (wBCT)** | ERC-20 token on Base Mainnet (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`), 1:1 backed. |

---

## 🌌 BlocTag: Censorship-Resistant Social Economy

BlocTag embeds social interactions directly into the Layer-1 transaction graph. Thoughts, likes, and comments are decentralized financial interactions where creators receive direct micro-royalties without intermediaries:

- **Publish Post (`space_post`):** Cost is **0.10 BCT**: 50% treasury, 40% node operators, 10% observers. Content is stored in blockchain blocks.
- **Publish Photo (`space_photo`):** Cost is **0.10 BCT + 1 BCT per started KB**, split like a post. The photo itself (up to 256 KB) is part of the block. A local AI model checks it before it is published.
- **Like Royalty (`space_like`):** Cost is **0.01 BCT**, on photos **0.05 BCT**. **80% goes to the owner of the post**, 16% to node operators, 4% to observers.
- **Comment Royalty (`space_comment`):** Cost is **0.02 BCT**, on photos **0.07 BCT**, split like a like.
- **Report Photo (`photo_report`):** Cost is **2 BCT**. Reports from three wallets blur the photo; it is not deleted.
- **Follow Creator (`space_follow`):** Cost is **1.00 BCT**. **+0.50 BCT is transferred directly to the creator's wallet** (30% miner/quorum pool, 20% Treasury).
- **Anti-Spam Action Cooldowns:** Enforced per-wallet cooldowns to prevent spam and double-spend race conditions (Transfer: 3s, Post: 10s, Like: 0s Instant, Comment: 5s, Follow: 3s, BNS Register: 10s).
- **Creator Identity:** Verified via on-chain BNS `.bct` handles or verified public ECDSA wallet addresses.

### ⚡ Hybrid Batching & Sequencer Architecture (Time + Quota)
To maintain ultra-lean blockchain storage, eliminate micro-block bloat, and protect network validator bandwidth while delivering instantaneous Web3 social responsiveness, LockTrace implements an intelligent **Time + Quota Hybrid Batching Sequencer**:

$$\text{Block Trigger} = (\Delta t \ge T_{\text{window}}) \quad \mathbf{OR} \quad (N_{\text{tx}} \ge Q_{\text{quota}})$$

- **Likes Batching Window (`space_like`):**
  - **Time Window ($T_{\text{window}}$):** Max **20 seconds**. All likes across the global network within 20s are pooled in mempool and sealed together into a single PoW block.
  - **Quota Threshold ($Q_{\text{quota}}$):** **15 Likes**. If 15 likes arrive before 20s, the batch block seals **immediately**.
- **Comments Batching Window (`space_comment`):**
  - **Time Window ($T_{\text{window}}$):** Max **50 seconds**.
  - **Quota Threshold ($Q_{\text{quota}}$):** **10 Comments**. If 10 comments accumulate, the batch block seals immediately.
- **Security & Cryptographic Integrity:**
  - **Mempool Double-Action Prevention:** Rejects duplicate likes or duplicate comments in real-time before block packaging.
  - **Sequential Nonce Preservation:** Supports multiple actions from the same user within the same batch window with strictly incremented sequential nonces ($n, n+1, n+2$).
  - **Optimistic Web3 UI Responsiveness:** Client feeds reflect social interactions and creator balances instantly while the cryptographic PoW block seals in the background.

---

## 🏷️ LockTrace Name Service (BNS - `.bct` Handles)

LockTrace features a native on-chain domain and identity protocol that maps human-readable names (`@handle.bct`) to 43-character hex addresses (`BCT...`).

### 💰 Tiered Pricing & 80/20 Protocol Treasury Pool Tokenomics
- **3-Letter Handles (Premium Tier):** `100.0 BCT` (e.g. `btc.bct`, `eth.bct`, `ceo.bct`)
- **4-Letter Handles (Standard Tier):** `50.0 BCT` (e.g. `alex.bct`, `moon.bct`, `lock.bct`)
- **5+ Character Handles (General Tier):** `10.0 BCT` (e.g. `satoshi.bct`, `locktrace.bct`)

**Tokenomics Breakdown:**
- **🏦 80% Returns to Protocol Treasury Pool:** 80% of paid registration fees return directly into the Protocol Treasury Vault pool (returned to reserve, not burned), replenishing ecosystem reserves.
- **⚡ 20% Returned to Active Participants:** 20% flows to active PoW miners (50%), Quorum validators (40%), and Observer stakers (10%) as transaction fee rewards.
- **Peer-to-Peer Marketplace & Bidding System:** Handles can be transferred, listed for sale, or bid on via decentralized non-custodial offers in BCT coins.

---

## 🎨 On-Chain Soulbound Profile Avatars (Bonding Curve)

LockTrace supports non-transferable, non-sellable (**Soulbound**) on-chain profile avatars with deterministic variant IDs (`BASE_ID-HEXCOLOR`, e.g. `ANM-001-FFFFFF`):
- **Bonding Curve Minting (`avatar_mint`):** Any unminted Variant ID opens at **`0.10 BCT`** and rises **`+25%`** per subsequent mint (`price(n) = 0.10 × 1.25^n`).
- **Equip / Unequip Fee (`avatar_equip`):** **`0.20 BCT`** per on-chain equip or unequip action.
- **Swap Fee (`avatar_equip`):** **`0.40 BCT`** to replace an already-equipped avatar (`0.20` unequip + `0.20` equip).
- **Revenue Split (Atomic Precision):** **30%** returns to the Genesis Treasury Vault and **70%** flows into the Block Reward Pool (`50%` PoW Miner, `40%` Active Validator Quorum, `10%` Observer Stakers).

---

## 🥩 Non-Custodial Validator Staking & Yield Model (v2.4.0)

LockTrace v2.4.0 features an on-chain **Validator Staking Vault** that empowers participants to stake collateral, attest block headers, participate in the $2/3$ Quorum Finality checkpoint mechanism, and earn automated protocol rewards without trusting any third party or centralized custodian.

### 🏛️ Staking Vault Specifications
* **Vault Address:** `BCT_STAKE_VAULT_00000000000000000000000000000000`
* **Collateral Tiers & Cap:** **100.00 – 100,000.00 BCT** cumulative Observer Staking Pool (`>= 100 BCT`, top-ups allowed, `< 100 BCT` partial-unstake dust guard); **$\ge 1{,}000.00\text{ BCT}$** required for Active Validator Quorum nodes.
* **Anti-Flash-Staking Lockup & Unbonding:** **1-hour (`STAKE_LOCKUP_SECONDS = 3600`)** minimum lockup window after stake deposits, **24-hour (`UNSTAKE_UNBONDING_SECONDS = 86400`)** unbonding delay on unstake, plus per-wallet stake/unstake cooldowns.
* **Vault Accounting Transparency:** `/api/v1/staking/participants` reports `total_staked_bct` (active non-slashed stakers), `forfeited_vault_bct` (slashed/burned collateral), and `vault_total_bct` (exact `VALIDATOR_STAKE_VAULT` balance matching the System page 1:1).
* **Non-Custodial Cryptographic Security:** Staking operations are executed entirely client-side using deterministic SECP256k1 ECDSA signatures (`VALIDATOR_STAKE:<sender>:<amount>:<nonce>`).
* **Consensus Split:** Every 20-second block reward is divided into **50% to winning PoW Miner / Block Proposer**, **40% to Active Staked Quorum Validators**, and **10% pro-rata to Observer Stakers (100 – 100,000 BCT)**.

### 📈 Emission Math & APR Economic Projections
1. **Cadence:** Block interval $T = 20.0\text{s} \implies 4{,}320\text{ blocks/day} \implies 1{,}576{,}800\text{ blocks/year}$.
2. **Subsidy per Block:** Fixed treasury subsidy of $0.05\text{ BCT}$ per block:
   - **Active Validator Quorum (40%):** $0.05 \times 40\% = \mathbf{0.020\text{ BCT / block}}$ $\implies$ **86.40 BCT / day** (**31,536.00 BCT / year**) $+ 40\%$ of network transaction fees.
   - **Observer Staking Pool (10%):** $0.05 \times 10\% = \mathbf{0.005\text{ BCT / block}}$ $\implies$ **21.60 BCT / day** (**7,884.00 BCT / year**) $+ 10\%$ of network transaction fees (batched automatically once accrued rewards reach $\ge 0.25\text{ BCT}$).
3. **Active Validator Yield Schedule Table (40% Quorum Pool, Base Subsidy Only):**

| Active Quorum Validators | Total Staked Collateral | Daily Reward / Validator | Yearly Reward / Validator | Estimated Base APR |
|:---|:---|:---|:---|:---|
| **1 Validator (Genesis Boot)** | $1{,}000\text{ BCT}$ | $86.40\text{ BCT}$ | $31{,}536.00\text{ BCT}$ | **$\sim 3{,}153.6\%$** |
| **3 Validators** | $3{,}000\text{ BCT}$ | $28.80\text{ BCT}$ | $10{,}512.00\text{ BCT}$ | **$\sim 1{,}051.2\%$** |
| **5 Validators** | $5{,}000\text{ BCT}$ | $17.28\text{ BCT}$ | $6{,}307.20\text{ BCT}$ | **$\sim 630.7\%$** |
| **10 Validators (Max Soft Quorum)** | $10{,}000\text{ BCT}$ | $8.64\text{ BCT}$ | $3{,}153.60\text{ BCT}$ | **$\sim 315.4\%$** |
| **25 Validators** | $25{,}000\text{ BCT}$ | $3.46\text{ BCT}$ | $1{,}261.44\text{ BCT}$ | **$\sim 126.1\%$** |
| **50 Validators** | $50{,}000\text{ BCT}$ | $1.73\text{ BCT}$ | $630.72\text{ BCT}$ | **$\sim 63.1\%$** |
| **100 Validators** | $100{,}000\text{ BCT}$ | $0.86\text{ BCT}$ | $315.36\text{ BCT}$ | **$\sim 31.5\%$** |

---

## 📊 Financial Analytics Dashboard & Sovereign Portfolio Management (v2.4.0)

Built directly into the **My Wallet** interface, the v2.4.0 **Financial Analytics View** provides non-custodial asset auditing and real-time ledger intelligence:
* **Interactive Donut Breakdown:** Visualizes liquid balance vs. active locked collateral (PoS Staking Vault).
* **Live Area Sparkline:** Tracks dynamic balance trajectories derived directly from cryptographic transaction graph history.
* **Cashflow Inflow vs. Outflow:** Categorizes mining payouts, validator quorum distributions, creator royalties, BNS investments, and peer transfers.
* **One-Click Gateway:** Seamless transition to the Validator Hub with telemetry tracking for remote cloud nodes and local miners.

---

---

## 🌉 Cross-Chain Bridge Architecture (wBCT on Base)

LockTrace features a native, non-custodial cross-chain bridge architecture linking the native Layer-1 network with Ethereum Layer-2 (Base Mainnet):

- **Wrapped BCT Contract (Base):** [`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`](https://basescan.org/token/0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28)
- **Collateral Vault (L1):** `BCT_BRIDGE_VAULT_000000000000000000000000000000000`
- **Bridge-In (L1 &rarr; Base L2):** Native BCT is locked into the verifiable L1 bridge vault. The bridge relayer oracles verify finality and mint the exact 1:1 equivalent wBCT on Base.
- **Bridge-Out (Base L2 &rarr; L1):** User calls `burn()` on the wBCT ERC-20 contract. The relayer verifies the burn transaction on Base (minimum 12 confirmations + canonical `blockHash` verification via `eth_getBlockByNumber`) and releases the equivalent native BCT from the L1 bridge vault.
- **DEX Liquidity Pool:** Integrated with **Uniswap v4** on Base Mainnet for decentralized trading pairs (wBCT / ETH, wBCT / USDC).

---

## 🖥️ Cross-Platform Node Setup Guide

You can run an independent node on your local computer or cloud VPS to sync the entire ledger, verify blocks locally, participate in consensus, and announce your node live to the global web explorer.

### 🐧 1. Linux Setup (Ubuntu / Debian / CentOS / Arch)

```bash
# Step 1: Clone the repository
git clone https://github.com/LodosLawson/locktrace-blockchain.git
cd locktrace-blockchain

# Step 2: Install Python dependencies
sudo apt-get update && sudo apt-get install -y python3 python3-pip python3-venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Step 3: Run the node runner daemon
python3 node_runner.py --name "My-Linux-Node" --location "Stockholm, Sweden"
```

#### Run as a Background Systemd Service (Linux Production)
```ini
# Create /etc/systemd/system/locktrace-node.service
[Unit]
Description=LockTrace Blockchain Community Node
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/locktrace-blockchain
ExecStart=/home/ubuntu/locktrace-blockchain/venv/bin/python3 node_runner.py --name "Stockholm-Peer" --location "Stockholm, SE"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now locktrace-node.service
sudo systemctl status locktrace-node.service
```

---

### 🪟 2. Windows Setup (PowerShell / Command Prompt)

```powershell
# Step 1: Clone the repository
git clone https://github.com/LodosLawson/locktrace-blockchain.git
cd locktrace-blockchain

# Step 2: Set up virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Step 3: Launch Local Node & Web Wallet
python node_runner.py --local --open
```

---

### 🍎 3. macOS Setup (Terminal)

```bash
git clone https://github.com/LodosLawson/locktrace-blockchain.git
cd locktrace-blockchain
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 node_runner.py --name "Mac-Community-Node" --location "Oslo, Norway"
```

---

## 📡 Live Interactive REST API Reference

All endpoints return standardized JSON payloads with `success: true/false`, `data`, and unique `request_id`.

### 1. Network Health & Consensus State
```http
GET /api/v1/health
```
```bash
curl -s "https://locktrace.space/api/v1/health"
```
**Response:**
```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "network": "mainnet",
    "version": "2.40.0",
    "chain_valid": true,
    "consensus": "pow-v2-merkle-quorum",
    "storage_engine": "sqlite-wal",
    "non_custodial_signing": true
  }
}
```

### 2. Frontend Integrity & Release Authority Verification
```http
GET /api/v1/frontend/integrity
```
```bash
curl -s "https://locktrace.space/api/v1/frontend/integrity"
```

### 3. Network Statistics & Macro Tokenomics
```http
GET /api/v1/stats
```
```bash
curl -s "https://locktrace.space/api/v1/stats"
```

### 4. Account Profile & Portfolio Resolution
```http
GET /api/v1/profile/<address_or_bns_handle>
```
```bash
curl -s "https://locktrace.space/api/v1/profile/locktrace.bct"
```

### 5. BNS Handle Availability & Pricing
```http
GET /api/v1/bns/check/<name>
```
```bash
curl -s "https://locktrace.space/api/v1/bns/check/satoshi"
```

### 6. BNS Handle Lookup (Direct & Reverse Resolution)
```http
GET /api/v1/bns/lookup/<query>
```
```bash
curl -s "https://locktrace.space/api/v1/bns/lookup/locktrace.bct"
```

### 7. Validator Telemetry & Remote Node Status
```http
GET /api/v1/validator/telemetry/<address_or_bns>
```
```bash
curl -s "https://locktrace.space/api/v1/validator/telemetry/BCT3fec00e39c728050c1f1cef4cbe78fcc85881572"
```
**Response:**
```json
{
  "success": true,
  "data": {
    "wallet_address": "BCT3fec00e39c728050c1f1cef4cbe78fcc85881572",
    "staked_amount": 1000.0,
    "min_required_stake": 1000.0,
    "is_eligible_validator": true,
    "node_connected": true,
    "node_telemetry": {
      "name": "Community Validator",
      "masked_endpoint": "P2P Node (192.***.***.105:5050)",
      "block_height": 550,
      "last_seen_seconds_ago": 0,
      "is_online": true,
      "hashrate_hs": 59369.73,
      "version": "2.40.0"
    },
    "blocks_produced": 139,
    "rewards_earned": 157.6394503
  }
}
```

### 8. Space Social & Royalty Feed
```http
GET /api/v1/space/feed?limit=50&page=1
```
```bash
curl -s "https://locktrace.space/api/v1/space/feed?limit=10"
```

### 9. Submit Cryptographically Signed Transaction
```http
POST /api/v1/transaction
Content-Type: application/json
```
```json
{
  "sender": "BCT3fec00e39c728050c1f1cef4cbe78fcc85881572",
  "receiver": "BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080",
  "amount": 10.0,
  "fee": 0.1,
  "signature": "<SECP256k1_ECDSA_HEX>",
  "public_key": "<64_BYTE_PUBKEY_HEX>",
  "nonce": 4
}
```

### 10. Active Peer Nodes Directory
```http
GET /api/v1/nodes
```
```bash
curl -s "https://locktrace.space/api/v1/nodes"
```

### 11. On-Chain Photos
```http
GET  /api/v1/photos/config            prices, limits and whether uploads are open
POST /api/v1/photos                   multipart: photo, author, content, bns_name + wallet signature
GET  /api/v1/photos/<media_id>        the photo exactly as stored in the blockchain
POST /api/v1/photos/<post_id>/report  2 BCT
```
```bash
curl -s "https://locktrace.space/api/v1/photos/config"
```
The signed text of an upload is `SPACE_PHOTO:<network>:<author>:<sha256 of the file>:<bytes>:<codec>:<w>x<h>:<amount, 8 decimals>:<sha256 of "bns_name\ncontent">:<timestamp>:<nonce>`.
JPEG and WebP up to 256 KB and 3 megapixels are accepted. Files with camera or location data, comments or bytes after the picture are refused, because they could never be deleted. Transparent and animated photos are refused too.

---

## 🔒 Security Architecture & Cryptographic Verification

1. **Sovereign Client-Side Custody:** Private keys are generated and held strictly in client devices using pure WebCrypto BIP-39 / SECP256k1 algorithms. No user keys or credentials are ever sent to, processed by, or stored on remote nodes.
2. **Deterministic State Resolution:** Account balances and BNS ownerships are dynamically derived through verified transaction graph evaluation across immutable blocks, eliminating mutable state tampering.
3. **Replay & Double-Spend Protection:** Every transaction enforces sequential integer `nonce` validation and cryptographic SECP256k1 signature verification.
4. **Comprehensive Security & Audit Hardening Suite (v2.4.0):**
   - **[LT-01] Quorum Proof-of-Attestation & Anti-Fake-Uptime:** Strictly enforces active cryptographic attestation within the last 3 blocks + 1,000 BCT stake in vault for 40% Active Validator Quorum reward participation.
   - **[LT-02] Cross-Chain Bridge Reorg & Double-Spend Defense:** Configurable L1 confirmation depth (`BRIDGE_MIN_L1_CONFIRMATIONS`, default `3` blocks), fail-closed 12-block Base EVM confirmation depth verification, SQLite unique index, O(1) indexed unlock deduplication, and atomic in-flight mutex locks.
   - **[LT-03] Local Node Daemon Host & Origin CSRF Isolation:** Rigorous Host header and Origin/Sec-Fetch-Site checking on `node_runner.py` rejecting unauthorized third-party cross-origin RPC executions.
   - **[LT-04] SECP256k1 Low-S Signature Malleability Immunity:** Full compliance with BIP-62 / BIP-146 / EIP-2 rejecting $s > \lfloor N/2 \rfloor$, coupled with deterministic canonical signatures.
   - **[LT-05] DOM Injection Neutralization & Attribute XSS Guard:** Complete linkify URL attribute escaping and strict Content-Security-Policy (CSP) headers protecting BIP-39 recovery phrases.
   - **[LT-06] P2P Header-First Pre-PoW, Median-Time-Past (MTP) & Drift Defense:** Immediate PoW difficulty validation before JSON parsing, +120s max future drift cap, and 11-block Median-Time-Past (MTP).
   - **[LT-07] Zero-Disk TOCTOU-Free Atomic In-Memory Serving:** Direct serving of web assets from verified in-memory byte buffers eliminating Time-of-Check to Time-of-Use tampering risks.
5. **ACID Storage with O(1) Delta SQLite WAL & 3-Phase CAS Engine (v2.4.0):** Ledger records are committed incrementally using SQLite Write-Ahead Logging (WAL), non-blocking 3-phase Compare-And-Swap (CAS) PoW block sealing, per-wallet Anti-DDoS mempool quotas, and IPv4 `/24` Sybil subnet deduplication.
6. **Cryptographic Frontend Integrity Seal (v2.4.0):**
   - Canonical SHA-256 Checksums and ECDSA SECP256k1 release signatures (`frontend/integrity.json`).
   - Every node independently validates `index.html` and `sw.js` against the on-chain release block before serving. Any unauthorized file tampering triggers an immediate `HTTP 403` lockout.
7. **Anti-Stall Consensus & High-Throughput Resilience Engine (v2.5.0):**
   - **Emergency LWMA Stall Failsafe:** Automatic difficulty relaxation when block intervals exceed 120 seconds, preventing network freezes during severe miner drop-offs.
   - **Priority Replace-By-Fee (RBF) & Mempool Eviction:** Dynamic mempool admission that evicts the lowest-fee transaction in saturated mempools (5,000 txs) for higher-fee priority inclusion.
   - **Constant-Time SECP256k1 Cryptography:** Full migration to OpenSSL C-backed constant-time cryptography eliminating Minerva side-channel timing attacks (CVE-2024-23342).
   - **O(1) Reverse-Cursor Transaction Indexing:** High-speed paginated queries and indexed SQLite lookups eliminating linear memory/CPU degradation.
8. **P2P Compact Block Relay, State Snapshot Fast Sync & GPU Mining Acceleration (v2.7.0):**
   - **P2P Compact Block Relay (v2.6.0):** Transmits block headers, prefilled coinbase transactions, and 16-hex short transaction IDs, cutting block propagation bandwidth by ~90-95% while strictly enforcing cryptographic Merkle root and PoW verification.
   - **Decentralized State Snapshot Sync (v2.7.0):** Enables warp sync for newly joining nodes by providing deterministically hashed state roots over sorted account balances and BNS registries, requiring nodes to fully replay only the rolling window of recent 1,000 blocks to tip without compromising decentralization.
   - **Hybrid OpenCL GPU & Multi-Worker CPU Miner:** Integrated OpenCL C kernel acceleration for NVIDIA, AMD, and Intel GPUs alongside multi-worker CPU fallback in `node_runner.py` with zero required external pip packages.
9. **Native Rust Acceleration Core, Multi-Layer Bridge Hardening & Security Audit Fixes (v2.8.0):**
   - **Native Rust Acceleration Core (`crates/locktrace_core`):** High-speed cryptographic validation, lazy parallel Rayon PoW mining with accurate atomic hashrate telemetry, zero heap allocation chunking, and deterministic serialization.
   - **Multi-Layer Cross-Chain Bridge Hardening (LT-SOL-01):** Hex-character enforcement (`[0-9a-fA-F]`) on 43-character BCT addresses and zero burn address rejection across Solidity smart contract (`WrappedBCT.sol`), frontend Web3 client, and backend bridge relayer daemon.
   - **ECDSA Space Cast Authentication (LT-WEB-01):** Enforces cryptographic secp256k1 canonical signature verification on quick compose casts, eliminating unauthorized impersonation.
   - **DOM XSS Sanitization (LT-WEB-02):** Strict regex attribute sanitation and entity escaping on mentions, hashtags, and cashtags in rich social threads.
   - **Nginx HTTPS Enforcement & Tight CSP (LT-NGX-01):** Unconditional port 80 HTTP-to-HTTPS 301 redirection and tightened Content-Security-Policy removing `unsafe-eval` and whitelisting trusted RPC origins.
   - **Thirdweb Engine EVM Address & BigInt Validation (LT-TWB-01):** Defensive validation against negative numbers, non-integers, and invalid EVM address formats.
10. **Comprehensive Security Audit Hardening & Testnet Resilience (v2.8.1):**
   - **Cryptographic Sentinel Nonce Serialization (LT-POW-01):** Replaced static split tokens with 128-bit random runtime sentinels (`secrets.token_hex(16)`) and exact byte-offset splicing across `core/gpu_miner.py` and `core/native_bridge.py`, immunizing the PoW engine against transaction-content mining split DoS attacks.
   - **Strict SPV Merkle Proof Validation (LT-MRK-01):** Enforced 64-character lowercase hex format validation on target hashes and Merkle roots, prohibited empty proof arrays, and strictly checked directional proof paths (`"left"` vs `"right"`) in both Python and Rust (`crates/locktrace_core/src/merkle.rs`).
   - **SECP256k1 Curve Point Validation & 33-Byte Compressed Parity (LT-CRY-01):** Added strict SEC1 curve verification in Rust (`k256::AffinePoint::from_encoded_point`) and Python fallback, rejecting off-curve public keys ($y^2 \ne x^3 + 7$) and providing full address parity for 33-byte compressed public keys.
   - **Merkle Duplicate Leaf Collision Defense (LT-MRK-02 / CVE-2012-2459):** Implemented strict duplicate leaf transaction detection returning a poisoned zero-hash root (`"0"*64`) and block invalidation on mutated transaction duplicates.
   - **Cross-Chain Canonical Address Ingress Normalization (LT-SOL-02):** Enforced case-insensitive canonical address mapping (`BCT` + lowercase hex) across `core/bridge.py`, `server.py`, and `core/bridge_relayer.py`, preventing stuck or unclaimable bridged assets.
   - **Multi-Core Parallel Thread Mining & Honest Telemetry (LT-GPU-01):** Integrated `ThreadPoolExecutor` parallel worker pool and first-priority delegation to Rust Rayon in `core/gpu_miner.py` with accurate engine telemetry.
   - **100k Bot Army & Sybil Testnet Benchmark:** 100% test passage across Sybil faucet exhaustion, zero-stake validator quorums, mempool flood limits, concurrent race condition double-spends, and validator equivocation slashing.
11. **Critical Cryptographic & SPV Logic Hardening (v2.8.2):**
   - **Zero-Bypass Public Key Address Derivation:** Fixed fallback bypass in `fast_public_key_to_address` (`core/native_bridge.py`); invalid or off-curve public keys return `None` immediately, eliminating fake address generation via unauthenticated double-SHA256 fallback.
   - **Strict Exception-Based Merkle Duplicate Rejection (CVE-2012-2459):** Replaced poisoned `"0"*64` return with explicit `ValueError("CVE-2012-2459: Duplicate transaction hashes in block")` across `core/blockchain.py`, `core/native_bridge.py`, `crates/locktrace_core/src/merkle.rs`, and `node_runner.py`, preventing attackers from creating valid blocks with `"0"*64` Merkle roots.
   - **Single-Transaction Block SPV Proof Parity:** Fixed `fast_verify_spv_proof` to correctly verify single-transaction blocks (`proof_steps = []`) where the transaction hash equals the block Merkle root, establishing 100% interoperability with lightweight SPV clients.
12. **Creator Follow Royalty History, WrappedBCT Double-Mint Immunity & Mining Pipeline Hardening (v2.8.3):**
   - **Creator Follow Royalty History Indexing:** Fixed transaction history lookup (`extra_json LIKE '%"target": "..."%'`) and UI classification in `core/storage.py`, `core/blockchain.py`, and `frontend/index.html`, ensuring 0.50 BCT follow rewards appear seamlessly in creator transaction history and analytics.
   - **WrappedBCT Canonical Double-Mint Immunity (BUG-02):** Hardened `contracts/WrappedBCT.sol` with `mapping(bytes32 => bool) public processedL1TxHashes` and `_canonicalizeTxHash`, immunizing the bridge against casing and `0x` prefix duplicate minting.
   - **PoW Multi-Pass & Worker Thread Loop Elimination (BUG-01 & BUG-05):** Eliminated redundant 3-pass nonce recalculations when `ok == False` in `core/native_bridge.py` and `core/gpu_miner.py`, replaced blocking sequential `f.result()` with atomic event synchronization, and clamped non-positive target difficulty.
   - **Explorer Search DoS & Quick Compose Fee Parity (BUG-03 & BUG-04):** Enforced 50-item search history pagination to prevent server/browser freezes on treasury/miner addresses, fixed `JSON.stringify` quote breaking in transaction modals, and synchronized Space post fee validation at 0.10 BCT.
13. **Systemd Security Hardening, Multi-Thread Race Elimination & EVM Event Parity (v2.8.4):**
   - **Systemd Secret Key Hardening (LT-SRV-01):** Replaced hardcoded default secrets with `EnvironmentFile=-/opt/blockchaint/.env`, implemented automated 256-bit secret provisioning in `setup.sh` (`chmod 600`), and added defense-in-depth in `config.py` automatically invalidating insecure defaults.
   - **DOM Integrity & Safe URL Regex Isolation (NEW-01):** Introduced private Unicode sentinel placeholders isolating URLs during mention/hashtag/cashtag regex parsing, eliminating HTML tag attribute corruption and XSS risks.
   - **Coinbase Spot Price Feed CSP & Nginx Security Header Inheritance (NEW-02 & NEW-03):** Whitelisted `https://api.coinbase.com` in `connect-src` and preserved HSTS/X-Frame-Options/nosniff headers across `/sw.js`, `.json`, and image location blocks.
   - **Anti-Spoofing Plaintext Quote Guard (NEW-04):** Eliminated unverified 'verified' checkmarks from arbitrary text quotes, ensuring verified badges reflect only cryptographic on-chain consensus.
   - **WrappedBCT Un-Indexed Event Log Parity (NEW-05):** Converted `locktraceTxHash` to un-indexed string in `MintedFromBridge`, preserving plaintext L1 hash strings in EVM transaction logs for indexers and BaseScan.
   - **Atomic State Index Pointer Swaps (NEW-06):** Replaced in-place dictionary wipes with atomic reference swaps in `_load_in_memory_bns_index` and `_load_in_memory_space_index`, eliminating race conditions across Gunicorn's 8 worker threads.
   - **Comment Reply Hyphen Support & .env Inline Comment Parsing (NEW-07):** Added hyphen support in handle removal regex and stripped inline comments in `.env` parsing across Python and Node.js.
14. **Deep Security Audit Hardening & Zero-Defect Parity (v2.8.5):**
   - **Nginx /health Proxy Hardening (REV11-01):** Applied `limit_req zone=api burst=20 nodelay;` and forwarded `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto` headers to prevent IP masking and rate-limit bypass on the `/health` endpoint.
   - **WrappedBCT Processed Transaction Mapping Parity (REV11-02):** Synchronized `processedL1Transactions` alongside `processedL1TxHashes` during `mintFromBridge`, ensuring public getter lookups accurately reflect processed L1 transaction states.
   - **Thirdweb Service Log Masking & Input Hardening (REV11-03):** Implemented pre-log sensitive credential masking (`_mask_text`) for stdout/stderr/exceptions and enforced strict regex and boundary validation for addresses, token IDs, quantities, and chains in `claim_erc1155`.
   - **SPV Proof Depth Bounds & Solitary Leaf Direction Enforcement (REV11-04):** Bounded SPV Merkle verification to `MAX_SPV_DEPTH = 32` in Rust and Python to eliminate CPU exhaustion DoS, and enforced canonical `"right"` direction validation for duplicated solitary leaves (`sib == current`).
   - **WrappedBCT Two-Step Governance Ownership (REV11-05):** Upgraded `WrappedBCT.sol` ownership architecture to `Ownable2Step` (`pendingOwner()`, `transferOwnership`, `acceptOwnership()`), eliminating irreversible ownership loss from accidental zero/mistyped address transfers.
   - **OpenCL Hardware Bounds & URL Request Timeout Guards (REV11-06):** Replaced fixed OpenCL device querying with dynamic device count allocation and clamped indices to eliminate `IndexError`, and added explicit network timeouts across all `urllib.request.urlopen` calls in utility scripts.
15. **Consensus Optimization, Cryptographic Normalization & Resource Hardening (v2.8.6):**
   - **PoW Zero-Allocation Inner Loop & Cancellation Signal (AUD12-01):** Replaced per-nonce `hex::encode` with zero-allocation raw `[u8; 32]` leading byte checks, implemented prefix SHA-256 mid-state cloning, and added bounded batch iteration honoring `stop_event` cancellation signals.
   - **Thirdweb Private Key Secret Redaction (AUD12-02):** Added `THIRDWEB_SERVER_PRIVATE_KEY` and raw 64-hex private key patterns to sanitization masking, and removed public `client_id` from secret masking.
   - **WrappedBCT SSTORE Gas Optimization & Canonical Getter (AUD12-03):** Converted `processedL1Transactions` to an external view function querying `processedL1TxHashes`, eliminating duplicate string SSTORE writes (~22,100 gas saved per mint) and immunizing lookups against casing/prefix variances.
   - **Web Push DoS Length Bounds & Thread Pool Bounding (AUD12-04):** Bounded `endpoint` (512 chars), `p256dh` (128 chars), and `auth` (64 chars) to prevent database bloat, and replaced unbounded `threading.Thread` spawning with a bounded `ThreadPoolExecutor(max_workers=4)`.
   - **Mnemonic Validation & BIP-39 NFKD Normalization (AUD12-05):** Strictly rejected empty and corrupt mnemonic phrases with `ValueError` (preventing deterministic empty-key sweep exploits) and applied BIP-39 standard Unicode NFKD normalization.
   - **Compact Block Invariant & Difficulty Validation (AUD12-06):** Enforced `difficulty` (1..64) range, verified `prefilled.len() + short_ids.len() == total_transactions`, and enforced out-of-bounds and duplicate index rejection on prefilled transactions.
   - **Shared GPU/CPU Miner Engine Singleton (AUD12-07):** Replaced per-call `LockTraceMinerEngine` instantiation with a thread-safe singleton, eliminating repeated OpenCL Ctypes driver initialization overhead.
   - **Nginx HTTP Fallback CSP & Certbot Hardening (AUD12-08):** Configured full modern Web3 CSP headers, rate-limited API proxies, and removed obsolete `X-XSS-Protection` across port 80 HTTP configurations.
16. **Production Engine, Runtime Decompression & Web3 Client Hardening (v2.8.7):**
   - **Thirdweb CLI Clean Process Termination (AUD14-01):** Enforced explicit `process.exit(0)` across all CLI execution branches to immediately release active RPC/WebSocket listeners and prevent 45-second subprocess hangs.
   - **SECP256k1 Curve Point Single-Pass Decompression (AUD14-02):** Refactored `crates/locktrace_core/src/crypto.rs` to parse `VerifyingKey` once per signature verification, halving cryptographic curve decompression overhead.
   - **PoW Nonce Offset & SHA-256 Midstate Stream Cloning (AUD14-03):** Introduced `start_nonce` support across mining engines to prevent redundant 0..2M nonce scans, and implemented Python-side `hashlib.sha256.copy()` prefix mid-state reuse.
   - **Frontend DOM XSS Prevention & Escaped Market Feeds (AUD14-04):** Replaced unescaped attribute interpolation with `sanitizeJsAttr` for post identifiers (`pid`) and strictly sanitized market price change badges (`m.change`) via `escapeHtml`.
   - **Production Rust Compilation & Systemd Resource Limits (AUD14-05):** Automated Rust native acceleration building via `maturin` in `setup.sh` and configured `LimitNOFILE=65535` / `LimitNPROC=65535` in `blockchain.service`.
   - **Nginx Wallet Endpoint Request Body & Timeout Bounds (AUD14-06):** Enforced `client_max_body_size 1m;` alongside strict connect/read/send proxy timeouts on `/api/v1/wallet/create`.
   - **SSH Log Inspector Timeout & Secret Masking (AUD14-07):** Hardened `scripts/test_base_logs.py` with 30s timeout guards and regex-based credential masking.
   - **Mnemonic Case Normalization (AUD13-01):** Applied BIP-39 case-insensitive lowercasing in `mnemonic_to_private_key` prior to NFKD normalization.
17. **Integer Overflow Hardening, Nginx CSP Inheritance & Engine Option Defense (v2.8.8):**
   - **Frontend Embedding Text Slicing Bug Fix (AUD15-01):** Sliced directly from `f_idx2` preserving `window.liveMarketPrices =` in `scripts/replace_embed.py` to prevent frontend JS execution breaks.
   - **Secret Masking Regex Callable & Dual DB Fallback (AUD15-02):** Fixed `scripts/test_base_logs.py` backreference leak using group match callables and multi-path sqlite database discovery.
   - **Checked Arithmetic Integer Overflow Immunization (AUD15-03):** Immunized `crates/locktrace_core/src/pow.rs` against `u64` arithmetic overflows via `checked_mul`, `checked_add`, and `saturating_add`.
   - **Nginx Child Location CSP Inheritance & /integrity.json Parity (AUD15-04):** Re-declared Content-Security-Policy across all sub-locations with custom `add_header` and added explicit `/integrity.json` caching guards in `nginx.conf`.
   - **Full BIP-39 NFKD Normalization Prior to Validation (AUD15-05):** Enforced Unicode NFKD normalization in both `validate_mnemonic` and `mnemonic_to_private_key` before wordlist verification.
   - **P2P Compact Block Version, Raw JSON & Short ID Verification (AUD15-06):** Enforced `compact_version == 1`, 64KB raw JSON bounds, and 16-hex character formatting in `crates/locktrace_core/src/compact.rs`.
   - **Thirdweb 0x Key Normalization & CLI Flag Injection Defense (AUD15-07):** Normalized raw 64-hex server private keys with `0x` prefix and prohibited leading hyphens in transaction ID and chain name regexes.
   - **Audit Bundle Privacy Filters & Dynamic Protocol SSOT (AUD15-08):** Configured strict exclusions for `.env`, keys, certificates, and bound protocol version dynamically to `Config.PROTOCOL_VERSION`.
18. **Rayon Clamping, DOM Sanitization & Protocol SSOT Alignment (v2.8.9):**
   - **High Start-Nonce Rayon Clamping (AUD16-01):** Clamped `max_nonces` in `crates/locktrace_core/src/pow.rs` and bounded 64-bit integer ranges to eliminate empty chunk Rayon iterations and 100% CPU thread exhaustion.
   - **Prioritized Non-Empty Database Discovery (AUD16-02):** Reordered candidate database paths in `scripts/test_base_logs.py` to prioritize active `/opt/blockchaint/data/blockchain.db` over stale 0-byte databases.
   - **DOM XSS Attribute Sanitization (AUD16-03):** Replaced `escapeHtml` with `sanitizeJsAttr` across all inline `onclick` event attributes in `scripts/replace_embed.py`, `frontend/index.html`, and `templates/index.html`.
   - **P2P Compact Block Header & Duplicate ID Defense (AUD16-04):** Enforced non-empty string validation on `CompactHeader` fields (`hash`, `previous_hash`, `merkle_root`, `miner`) and eliminated duplicate transaction IDs via `HashSet` in `crates/locktrace_core/src/compact.rs`.
   - **Thirdweb 64-Hex Validation & Dual-Prefix Key Redaction (AUD16-05):** Strictly validated 64-hex private keys, ensured lowercase `0x` formatting in `thirdweb_engine.mjs`, and masked both raw 64-hex and `0x`/`0X` prefixed keys in Python log redaction.
   - **BIP-39 Pre-Split NFKD Unicode Normalization (AUD16-06):** Applied NFKD normalization directly to raw mnemonic strings in `core/mnemonic.py` prior to whitespace splitting, fully conforming to BIP-39 specification.
   - **Audit Bundle Privacy Filters & Output XML Parity (AUD16-07):** Filtered `"wallet"` and `".bak"` artifacts from security packages and ensured dynamic `repomix-output_16.xml` bundling.
   - **Universal Protocol SSOT Version Synchronization (AUD16-08):** Harmonized all deployment scripts, launchers, whitepapers, and core packages to v2.8.9.
19. **P2P Amplification Defense, Snapshot Memoization & Redirect SSRF Hardening (v2.9.0):**
   - **P2P getblocktxn Rate-Limit & Index Amplification Guard (AUD17-01):** Added `check_rate_limit`, capped `indices` at 200 items, deduplicated index lookups, and guarded `int(idx)` conversions against HTTP 500 crashes.
   - **State Snapshot Memoization & Rate-Limit Guard (AUD17-02):** Rate-limited `/api/v1/snapshot/latest` and added a 15-second block-height-keyed cache in `get_state_snapshot()` to prevent full-ledger hashing DoS.
   - **P2P Gossip HTTP Redirect SSRF Protection (AUD17-03):** Enforced a custom `_NoRedirectHandler` in `_broadcast_block_to_peers` blocking HTTP 301/302 redirects to internal/loopback/metadata addresses.
   - **Compact Block Miner Signature Forwarding (AUD17-04):** Forwarded `public_key` and `signature` in `/p2p/gossip/compact_block` to `submit_mined_block`.
   - **Nginx /p2p/ Reverse-Proxy Routing (AUD17-05):** Added dedicated `location /p2p/` proxy blocks with rate-limiting and 2MB body limits in `deploy/nginx_ssl.conf` and `deploy/nginx.conf`.
   - **Validator Stake & Unstake Rate-Limiting (AUD17-06):** Added per-IP sliding-window rate limits to `/api/v1/validator/stake` and `/api/v1/validator/unstake`.
   - **Authenticated Web Push Unsubscribe (AUD17-07):** Hardened `/api/v1/notifications/unsubscribe` with `unsubscribe_authenticated`, requiring either an ECDSA wallet signature or the device's Web Push `auth` secret.
20. **Bridge Gas Drain Defense, Rust Division Ceiling & Cryptographic SECP256k1 Bounds (v2.9.1):**
   - **Bridge Gas Drain Prevention & Contract State Check (AUD17B-01):** Added `processedL1Transactions` verification and dynamic gas estimation in `_mint_on_base` before broadcasting, eliminating Base ETH drainage on reverting calls.
   - **Rust PoW u64 Overflow-Free Ceiling Division (AUD17B-02):** Replaced `(effective_max + chunk_size - 1) / chunk_size` with safe ceiling division in `crates/locktrace_core/src/pow.rs`, preventing u64 integer overflow.
   - **Wallet 64-Hex & SECP256k1 Curve Order Validation (AUD17B-03):** Strictly validated 64-hex string format and SECP256k1 curve order boundaries (`1 <= k < n`) in `core/wallet.py`.
   - **Bridge Burn Queue HTTP 400/422 Handling (AUD17B-04):** Handled `urllib.error.HTTPError` in `process_pending_burns` and marked unrecoverable orders as `FAILED` to prevent queue deadlock.
   - **Relayer NoneType Status & Connection Leak Guards (AUD17B-05):** Added safety guards in `get_status` when web3 is uninitialized and ensured SQLite connections are closed in `finally:` blocks.
   - **Prioritized Active Database Discovery & Direct Decimal Parsing (AUD17B-06):** Prioritized `/opt/blockchaint/data/blockchain.db` in `core/bridge_relayer.py` and eliminated intermediate `float()` conversions.
   - **Netlify /p2p/* Reverse Proxy Redirect (AUD17B-07):** Added `/p2p/*` proxy rule in `frontend/netlify.toml`.
21. **Web3 v6 Compatibility, Bridge Confirmation Deferral & Inclusive PoW Range (v2.9.2):**
   - **Web3 v6+ Compatibility (AUD18-01):** Removed deprecated and unused `ExtraDataToPOAMiddleware` import from `core/bridge_relayer.py`, restoring full bridge operations under web3.py v6+.
   - **Bridge Confirmation Deferral (AUD18-02):** Prevented premature `FAILED` marking in `process_pending_burns` when transactions are awaiting confirmation depth (`MIN_EVM_CONFIRMATIONS`), deferring until finalized.
   - **Rust PoW Inclusive Range & u64::MAX Boundary Support (AUD18-03):** Migrated PoW chunk iteration in `crates/locktrace_core/src/pow.rs` to inclusive ranges (`chunk_start..=chunk_end_inclusive`), guaranteeing `u64::MAX` boundary search without range drops.
   - **Bridge Relayer Canonical Hashes & Gas Hygiene (AUD18-04):** Enforced canonical `0x` prefix on broadcasted Base transactions, validated positive `amount_wei > 0`, removed duplicate dead code, and added configurable `LOCKTRACE_API_URL`.
   - **BIP-39 NFKD Unicode Normalization & Consolidated Curve Order (AUD18-05):** Applied strict `unicodedata.normalize("NFKD", ...)` to `self.mnemonic` in `core/wallet.py` and consolidated SECP256k1 order constants.
   - **Nginx Permissions-Policy Child Location Inheritance (AUD18-06):** Preserved `Permissions-Policy` across all child locations (`/node_runner.py`, `/sw.js`, `/integrity.json`, assets) in `deploy/nginx.conf` and `deploy/nginx_ssl.conf`.
   - **Audit Synchronization & v2.9.2 Protocol Bump (AUD18-07):** Synchronized release versions, audit test suites, and XML bundles across the entire repository.
22. **Bridge Queue Anti-Deadlock, Anti-Dust Burn & Repomix Asset Optimization (v2.9.3):**
   - **Bridge Queue Anti-Deadlock (AUD19-01):** Prevented head-of-line blocking in `process_pending_locks` by marking invalid 64-hex hashes, non-positive amounts, and unsealed orders as `FAILED`.
   - **Decimal Precision & Anti-Dust Burn Limit (AUD19-02):** Replaced `float()` with `Decimal` in `process_pending_burns` to prevent zero fallback bugs, and added `MIN_BURN_AMOUNT = 1 wBCT` in `WrappedBCT.sol`.
   - **Nginx Single Content-Type Directive (AUD19-03):** Replaced `add_header Content-Type` with `default_type text/x-python;` in `location = /node_runner.py` in `deploy/nginx.conf` and `deploy/nginx_ssl.conf`.
   - **Whitepaper PDF Generator Robust Header Filter (AUD19-04):** Generalized markdown title filter `*Version ` in `scripts/build_whitepaper_pdf.py`, preventing duplicated version strings in PDF outputs.
   - **Local Test Node Sync List Expansion (AUD19-05):** Added `config.py`, `core/wallet.py`, `core/mnemonic.py`, and `core/bridge_relayer.py` to `scripts/sync_local_node.py`.
   - **Architecture & Constructor Parameter Documentation Alignment (AUD19-06):** Corrected address derivation description to Double SHA-256 and aligned constructor parameter to `initialRelayer` in bridge guides.
   - **Repomix Asset Exclusion & XML Bundle De-bloat (AUD19-07):** Added `.repomixignore` and `repomix.config.json` to filter heavy base64 SVG/raster images, reducing repomix token footprint by 84,200+ tokens.
23. **Wallet Vault, Slashing Persistence, Sybil-Safe Quorum, Bridge Guardrails & Hash-Pinned CSP (v2.9.4):**
   - **F-01:** `LockTraceCrypto.sha256Bytes` exported; device vault no longer degrades to a zero keystream (fail-closed) and legacy plaintext envelopes are migrated and re-encrypted on first load.
   - **F-03:** Equivocation ledger (`attestation_ledger`) and `slashed_validators` persisted in SQLite; slashing survives node restarts.
   - **F-04:** Attestation quorum counts distinct validator wallets (not `node_id`), closing the multi-node_id Sybil path.
   - **F-05:** Bridge lock/burn amounts matched exactly (8-decimals / wei) — the 0.0001 BCT tolerance is gone.
   - **F-06:** Relayer per-tx and rolling 24h mint caps (`HELD` for review) plus `WrappedBCT.sol` `maxMintPerTx` / `dailyMintLimit` with a 2-day timelocked change process.
   - **F-07:** `script-src` without `'unsafe-inline'`; inline scripts pinned by SHA-256 (`scripts/sync_csp.py`), `html5-qrcode` and `ethers` self-hosted under `frontend/vendor/` with SRI; unpkg/cdnjs/jsdelivr removed. Residual: Tailwind Play CDN and inline event-handler attributes (`script-src-attr`) pending a build-step migration.
   - **F-08:** Pending / mempool / confirmation / RPC / vault-reserve conditions are retryable and never mark an order `FAILED` (server returns 409).
   - **F-10:** `/api/v1/bridge/order` requires a wallet ECDSA signature over `BRIDGE_ORDER:<dir>:<bct>:<evm>:<amount>:<chain>`; an existing L1-lock order is never handed to a different owner/destination.
   - **N-01:** L1 locks not sealed within 2h are parked as `STALLED` and automatically re-queued once sealed.
24. **Consensus, Bridge, Nonce & P2P Parity Hardening (v2.9.5):**
   - **Production Frontend Integrity:** `BCT_DEV_MODE` defaults to `"false"` across `config.py`, `server.py`, and `deploy/blockchain.service`.
   - **Bridge Relayer & Deduplication:** `process_pending_burns()` verifies gross `amount_bct` matching on-chain `BurnedToBridge` events; `tx_hash_l1` enforces case-insensitive uniqueness and `/api/v1/bridge/confirm` enforces `L1_TO_EVM` + `PENDING` state.
   - **Consensus & Nonce Hardening:** Fixed mempool spendable balance double-deduction, enforced `Config.EQUIVOCATION_SLASH_PERCENT` in `get_validator_stake()`, preserved validator ECDSA signature and incremented validator nonce on `validator_unstake` and `bns_accept_offer`, and fixed `execute_validator_stake()` receipt double-counting.
   - **Cross-Node P2P & Multi-Worker Sync:** Synchronized `node_runner.py` ledger/BNS accounting with `core/blockchain.py`, enforced Low-S in `PureSecp256k1`, preserved snapshot `bns_records`, and added `_load_state()` in `get_account_nonce()` alongside full CSP `connect-src` parity.
25. **Multi-Vector Security Audit Hardening Suite (v2.9.6):**
   - **Zero-Custodial Server Enforcement:** Disabled custodial Path B in `/api/v1/wallet/create` and `/api/v1/wallet/import`; server unconditionally rejects private keys or mnemonics over network.
   - **Consensus Timestamp Monotonicity & Anti-Spoofing:** Enforced strict block timestamp monotonicity (`cur_ts > prev_ts`) and future drift bounds (`cur_ts <= now + 120s`) across `core/blockchain.py:is_chain_valid` and `node_runner.py:verify_single_block` to eliminate artificial stall-drop difficulty reduction exploits.
   - **Client-Side Vault Encryption Hardening:** Hardened `encryptDeviceSecrets` with per-encryption 16-byte random IVs via CSPRNG (`window.crypto.getRandomValues`) to prevent keystream reuse, while preserving seamless backward compatibility migration for existing vaults.
26. **Anti-Whale Transfer Limits & Validator Concurrency Hardening (v2.9.7):**
   - **Anti-Whale Transfer Ceiling:** Enforced `MAX_TRANSACTION = 10_000_000` BCT (<10% of circulating supply) and `MIN_TRANSACTION = 0.01` BCT across both `core/blockchain.py:create_transaction` and `node_runner.py:handle_decentralized_write`.
   - **Zero-Fee Dust Spam Mitigation:** Enforced `MIN_TRANSFER_FEE = 0.001` BCT in P2P decentralized node transfer processing, barring sub-dust zero-fee transactions.
   - **Validator Stake/Unstake Concurrency Mutex:** Enforced mempool mutex rejecting concurrent unstake/stake transactions until pending ones are sealed into a block, and barred `amt <= 0` in `execute_validator_unstake`.
   - **Accounting & BNS Trade Parity:** Synchronized `node_runner.py:local_calc_balance_and_nonce` with `core/blockchain.py` by removing `bns_accept_offer` from `net_credit_types` and enforcing fail-closed seller checks. Synchronized SocialFi fee tokenomics in `config.py`.
27. **Wallet Negative Balance & Mempool Double-Debit Prevention (v2.9.8):**
   - **Mempool Overlay Deduping:** Hardened `_ensure_ledger_index` to prune transactions whose signatures are already confirmed in blocks, eliminating race-condition double debits when users send transactions.
   - **Zero-Floor Wallet Balance Clamp:** Mathematically clamped user wallet balances to `max(0, ...)` across `core/blockchain.py:verify_and_recalc_units`, `verify_and_recalc_balance`, `get_balance`, and `node_runner.py:local_calc_balance_and_nonce` to eliminate any float64 drift or negative display.
   - **Wallet Analytics & UI Formatting Hardening:** Corrected `computeWalletAnalytics` outflow calculation by removing double-counted fees (`sentAmt = amt`), clamped frontend balance renderers (`Math.max(0, bal)`), and guarded `formatBct` against `-0.00` representations.
28. **Space Social Multi-Follow & Web3 Action Re-Enablement (v2.9.9):**
   - **Profile Follow Button State Reset:** Explicitly reset `btnProfileFollow.disabled = false` in `renderUserProfileData` and `openUserProfile`, preventing the button from becoming unclickable when navigating to subsequent creator profiles after following a creator.
   - **Modal Lifecycle & Timer Hardening:** Implemented `web3ModalTimer` tracking with `clearTimeout` to prevent race conditions from closing new signature modals prematurely, and added `isFollowInProgress` concurrency guard.
   - **Signature Verification Parity:** Synchronized P2P node runner verification variants to recognize lowercase `follow:follower:target` alongside uppercase payloads.
29. **Dedicated Receive BCT Widget, Live Payment Radar & Profile History Stack (v2.10.0):**
   - **Dedicated Receive BCT Widget:** Separated payment reception from security/vault settings; introduced `#receive-bct-modal` with high-res QR code, one-click copy, and zero vertical overflow.
   - **Live On-Chain Payment Radar:** Added real-time polling listener displaying pulse status and instant animated alerts upon incoming mempool/block transactions.
   - **Profile Navigation History Stack & Immediate Close:** Implemented `userProfileHistoryStack` with `navigateBackUserProfile()` for sequential step-by-step back navigation across profiles, and added a top-right direct close button (`closeUserProfileDirectly()`).
30. **Wallet Security & Vault Modal Mobile Layout Alignment (v2.10.1):**
   - **DOM Structure Parity & Clean Stacking:** Removed orphaned duplicated closing tags in `#vault-modal` that caused premature container closure and horizontal flex-row card displacement.
   - **Mobile Viewport Optimization:** Enforced `hidden flex-col items-center justify-center` and fluid `p-4 sm:p-6` styling to guarantee clean vertical card stacking across narrow mobile screens.
31. **Base L2 WrappedBlocTag v2.11.0 & Direct Native MetaMask SDK Signing (v2.11.0):**
   - **Audit-Hardened WrappedBlocTag (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`):** Multi-relayer quorum consensus (`requiredApprovals`), zero transfer taxes/blacklists/pauses, and live Uniswap v4 pool telemetry.
   - **Direct Native Mobile & Desktop Signing:** Integrated self-hosted SRI-verified MetaMask SDK IIFE (with Proxy private-field receiver forwarding) and EIP-6963 multi-wallet discovery, opening MetaMask's native transaction signing screen directly without redirecting users to MetaMask's in-app browser.
   - **Full English UI & SSOT Version Parity:** Unified all frontend UI, staking, explorer, and bridge flows in English and synchronized `v2.11.0` across all protocol components.
32. **Cross-Chain Bridge Mobile & PWA Optimization (v2.12.1):**
   - **Anti-Recursion & Safe SDK Lifetime:** Resolved a critical recursive reset bug in `resetMetaMaskSdkInstance()` that caused call stack overflows on mobile disconnect/reconnect.
   - **Unblocked Mobile WebKit Intent Gestures:** Removed synthetic asynchronous `a.click()` background navigation that caused iOS Safari and Standalone PWAs to queue deep links until app exit; replaced with an interactive synchronous user tap model.
   - **1-Tap In-App DApp Browser Quick Launch:** Added direct 1-tap launchers for MetaMask (`metamask.app.link/dapp/...`), Coinbase Wallet, and Trust Wallet DApp browsers for instant zero-timeout Web3 connections.
   - **Interactive Cross-Chain Routing:** Real-time bidirectional route indicator for Layer-1 and Base EVM, with instant 1-tap 0x address pasting for L1 -> EVM bridging without requiring EVM signatures.
33. **Concurrency & Lock-Order Hardening, Mempool Anti-Race Shield, Cooldown DoS Mitigation & Dynamic 2-Click Drawer Navigation (v2.12.2):**
   - **AB-BA Deadlock & Concurrency Lock-Order Resolution:** Re-ordered critical mutex locks across mempool, UTXO/balance state, and validator blocks, eliminating circular lock waiting under high concurrent transaction load.
   - **TOCTOU Nonce Race Hardening:** Enforced atomic compare-and-swap on sender account nonces during transaction admission and block assembly, preventing parallel transaction replay or collision.
   - **P2P & Faucet Cooldown DoS Protection:** Implemented adaptive per-IP/per-address rate-limiters with bounded sliding windows for faucet claims and peer block/transaction queries.
   - **DOM XSS Sanitization & Strict CSP Integrity:** Hardened user profile rendering, post feeds, and external URLs against script injection, keeping CSP script hashes in lockstep with the self-hosted frontend release.
   - **Mobile 2-Click Drawer Navigation & Event Interception Fix:** Refined dynamic mobile bottom drawer so opening requires two distinct clicks or deliberate double tap, preventing accidental swipe/touch triggers, and unblocked touch event propagation for smooth profile and explorer browsing.
34. **Simple Mode Stitch Follower/Following Screens & Navigation, Multi-Language Internationalization & Protocol Parity (v2.12.3):**
   - **Stitch 'Modern Crypto Wallet App' Parity:** Fully connected the dedicated Followers (`Space - Takipçiler`) and Following (`Space - Takip Edilenler`) mobile screens directly from user profile metrics cards.
   - **Interactive Segmented Tabs & Quick Filter Carousel:** Features smooth in-place tab switching between Followers and Following, instant filtering by All, Mutual, and Verified, and real-time live search.
   - **On-Chain Creator Follow Actions & Profile Routing:** Integrated seamless on-chain follow/unfollow actions and 1-tap navigation to any user's profile directly from follow lists.
   - **Universal Multi-Language Internationalization:** Full translation support across 8 languages (English, Turkish, Azerbaijani, Russian, German, Spanish, French, Arabic) with English base parity.
35. **Protocol Rooms — On-Chain Reddit-Style Public Spaces, Immutable Room Avatars & Creator Royalties (v2.13.0):**
   - **Deterministic Special IDs (`RM-XXXXXXXX`) & Anti-Squatting Tiered Pricing:** Users can seal public on-chain discussion rooms with unique canonical IDs and homoglyph/Turkish-normalized slugs (`50 BCT` for 3–4 chars, `25 BCT` for 5–8 chars, `10 BCT` for 9+ chars; 50% Treasury / 50% Miner-Validator pool).
   - **One-Time Permanently Immutable Room Avatar (`+2.00 BCT`):** Rooms may seal a single catalog avatar at creation or via creator-only one-time `room_set_avatar` transaction; consensus indexer strictly enforces permanent immutability.
   - **Reddit-Style Topics (`0.25 BCT`), Nested Replies (`0.05 BCT`) & Upvotes (`0.01 BCT`):** Room creators earn 30% royalty on topics and 20% on replies; topic authors earn 20% on replies and upvotes with exact atomic-unit conservation.
36. **Responsible Disclosure Policy:** Security vulnerabilities should be responsibly disclosed directly to [`locktracetoken+space@gmail.com`](mailto:locktracetoken+space@gmail.com) or through [GitHub Security Advisories](https://github.com/LodosLawson/locktrace-blockchain/security).

---

## 📄 License
MIT License. Built for decentralization, transparency, and sovereign peer-to-peer finance.

### v2.13.0 Addendum: Room Ownership Transfer, Permanent Wallet Burn & Signature Binding

- **Protocol Room Ownership Transfer (`room_transfer`, 0.50 BCT: 50% Treasury / 50% Miner-Validator pool):** Only the current owner can hand a room to a `BCT...` address or a `.bct` handle. All future creator royalties (30% per topic, 20% per reply) follow the new owner; `original_creator`, `transfer_count` and `transfer_history` stay on-chain. Transfers to burned, treasury or system addresses are rejected, and a rogue `room_transfer` from a non-owner is ignored at consensus level.
- **Permanent Wallet Burn (`wallet_burn`):** A user-signed, irreversible close of a wallet (`WALLET_BURN:<address>:PERMANENT_IRREVERSIBLE_DESTROY`). Remaining liquid BCT is absorbed into the Treasury and the address enters a consensus-level burned set: it can never sign again, never receive BCT, `.bct` handles or rooms, and can never re-register. System and release-authority addresses cannot be burned. Available in Simple Mode (Menu) and Pro Mode (Wallet Vault).
- **ECDSA Payload Binding:** `ROOM_CREATE` now signs the description, `ROOM_TOPIC` signs the body and `ROOM_REPLY` signs `parent_reply_id`, so a signed request can no longer be re-used with altered content.
- **Rendering Hardening:** Protocol Rooms inline handlers no longer embed user text (removes an `onclick` string-escape injection vector).
- **Transfer Ceiling:** `MAX_TRANSACTION` is now `10_000_000` BCT. Sender-pays transfers show the full amount to both parties with a separate fee line.
- **Full-Page Protocol Rooms:** Rooms are a dedicated page (Pro Mode `Protocol Rooms` tab, Simple Mode `SCR-ROOMS`) instead of a modal widget.

### v2.14.0 Release: Burned-Wallet Royalty Redirection, Space Post Royalty Transfer (3/Year Cap) & Adaptive Abuse Shield

- **Burned-Wallet Royalty Redirection to Treasury (Consensus-Enforced):** Any Space royalty (likes, comments, follows) or Protocol Rooms royalty (topics, replies, upvotes) destined for a permanently burned/closed wallet is automatically redirected to the Protocol Treasury (`TREASURY_ADDRESS`) at both transaction creation and consensus ledger replay, guaranteeing zero permanently trapped dust and exact zero-drift supply conservation (`1,000,000,000,000.00000000 BCT`).
- **Space Post Royalty Rights Transfer (`space_royalty_transfer`, 0.50 BCT: 50% Treasury / 50% Validator-Miner Pool):** The current royalty holder of any Space post can transfer future like/comment royalty streams to another `BCT...` wallet or `.bct` handle via `POST /api/v1/space/post/<post_id>/royalty/transfer` (ECDSA-signed `POST_ROYALTY_TRANSFER:<from>:<post_id>:<to>`). Hard consensus limits: maximum **3 transfers per post in any rolling 365-day window**, strict revocation of previous holder authority, mempool double-transfer race guard, and rejection of burned/system targets.
- **Adaptive Abuse Shield & Tor Exit Write Blocker:** Automatically jails abusive IPs for 15 minutes upon 10 auth/nonce failures or 8 rate-limit triggers in 60 seconds, and blocks anonymous Tor exit nodes from state-mutating `POST /api/` endpoints while keeping read-only explorer access open.
- **Simple Mode Rooms Router Fix & Mobile Bottom-Nav Refinements:** Added `SCR-ROOMS` to Simple Mode's screen router allowlist, bumped Service Worker (`locktrace-pwa-v100`) & SRI cache-busting, reduced mobile menu touch guard to `500 ms`, and preserved the Pro Mode bottom bar when entering Profile directly from the bottom nav icon.

### v2.15.0 Release: Bulk Post Royalty Transfer (`1,000 BCT`) & Pro Mode Profile Bottom-Nav Fix

- **Bulk Space Post Royalty Transfer (`space_royalty_transfer_all`, `1,000.00 BCT`: 50% Treasury / 50% Validator-Miner Pool):** Allows a royalty holder to transfer ALL eligible Space post royalty rights to another `BCT...` wallet or `.bct` handle in a single atomic transaction via `POST /api/v1/space/royalty/transfer-all` (`GET /api/v1/space/royalty/bulk-preview/<address>` for live preview). The **3 transfers / 365-day cap is strictly enforced per individual post regardless of wallet** — posts already at `3/3` are skipped safely, and transactions with 0 eligible posts are rejected without charging the fee.
- **Pro Mode Profile Bottom-Nav Viewport Fix:** Prevented `syncBodyScrollLock()` from applying `body { position: fixed }` while `#userProfileModal` is open in bottom-nav mode, and switched profile modal clearance to `padding-bottom` on `inset-0` so `#mobile-nav` remains flush at `bottom: 0` with zero vertical gap on mobile browsers.

### v2.16.0 Release: Staking & Locked Collateral Security Hardening (7 Audit Fixes)

- **Exact Observer 10% Pool Reservation (No Double-Spend / No Zero-Reward Miner Blocks):** `_build_reward_transactions()` now subtracts the block's reserved 10% Observer slice (`reserved_obs_u`) instead of batched `actual_obs_total_u`, eliminating both 10% double-allocation on accrual blocks and 0-BCT proposer rewards on `>= 0.25 BCT` payout blocks.
- **Burned-Wallet Collateral & Reward Lockout:** `burn_wallet()` strictly rejects burning a wallet that still holds staked BCT in `VALIDATOR_STAKE_VAULT` (requiring unstake first), and permanently burned wallets are excluded from `get_eligible_observers()`, `get_eligible_validators()`, `is_miner_eligible`, and `get_all_stakers()`.
- **Anti-Flash-Staking Lockup (`STAKE_LOCKUP_SECONDS = 3600`, 1 Hour) & Wallet Cooldown:** Enforces a 1-hour minimum lockup window after confirmed stake deposits plus per-wallet cooldowns on `/api/v1/validator/stake` and `/api/v1/validator/unstake` to block mempool front-running of high-fee blocks and 0-fee spam.
- **Cumulative `100,000 BCT` Cap, Top-Up Support & Partial Unstake Dust Guard:** Enforces `cur_staked + amt <= 100,000 BCT` across multiple stakes, allows `>= 1.00 BCT` top-ups on active stakes, prevents partial unstakes that would leave `< 100 BCT` non-earning dust, prioritizes nonce-bound signing payloads, and reports slashed collateral as `forfeited_amount` (`staked_amount = 0.0`).

### v2.17.0 Release: 2-Step Recipient-Consent Asset Transfers (.bct, Rooms, Post & Bulk Royalties)

- **Mandatory Recipient ECDSA Consent (`propose → accept / reject / cancel`):** Transferring `.bct` handles (`bns`), Protocol Rooms (`room`), single Space post royalties (`post_royalty`), or bulk post royalties (`post_royalty_all`) now creates a 7-day durable proposal (`GET /api/v1/transfers/pending/<address>`, `POST /api/v1/transfers/<id>/accept|reject|cancel`). Ownership never changes and **zero fee is charged** until the recipient explicitly signs and accepts; unwanted assets can be rejected with 0 cost, preventing unsolicited asset dumping.
- **Unified Control Center Approvals UI:** Both Pro Mode and Simple Mode display incoming/outgoing pending transfer proposals with 1-tap `Onayla (İmzala)` / `Reddet` / `İptal Et` actions directly inside `Your Account · Kontrol Merkezi`, backed by instant Web Push notifications.

### v2.18.0 Release: Full Space Post Ownership Transfer & On-Chain Provenance Journey

- **Full Post Ownership Transfer (`author` + `royalty_owner`):** Accepting a single (`0.50 BCT`) or bulk (`1,000 BCT`) Space post transfer now transfers ownership of the post itself (`author` & `royalty_owner`) to the recipient's profile while permanently preserving immutable `original_author` provenance on-chain.
- **Post Details & Provenance Journey (`Detaylar`):** Added a dedicated `history` ("Detaylar") icon on every Space post in both Pro Mode and Simple Mode that opens `#post-journey-modal`, displaying the post's complete on-chain journey from initial creation (`original_author`, block, tx) through every transfer hop (`from → to`, block, fee tier, tx hash) — matching `.bct` domain provenance transparency.

### v2.19.0 Release: Security Hardening, Zero-FOUC Boot, Staking Vault Transparency & Room Provenance

- **Cryptographic Push & API Rate-Limit Hardening:** `POST /api/v1/notifications/test-push` now enforces SECP256k1 ECDSA wallet ownership proof (`PUSH_TEST:<wallet>:<timestamp>`) with replay protection; added global `/api/v1/` GET rate limiting (`300/min`), targeted limits on `/api/v1/rooms/<room_id>/verify`, `/api/v1/chain/range`, `/api/v1/bns/analytics`, and `/api/v1/bridge/base-transactions`, and replaced raw `int()` query casts with `safe_int()` to prevent HTTP 500 crashes.
- **Performance & Zero-FOUC Boot Shield:** Added a 3-second revision-keyed TTL cache on `/api/v1/stats`, deferred render-blocking `ethers.umd.min.js`, separated `Material Symbols Outlined` with `display=block` + `.icons-ready` guard, and introduced a pure-CSS instant boot splash (`#bloctag-boot-splash`) eliminating initial FOUC and spinning raw icon ligatures.
- **Staking Vault Accounting Parity & Protocol Room Provenance:** Staking UI now displays `Total Staked` (active pool), `Slashed` (`forfeited_vault_bct`), and `Vault Total` (`vault_total_bct`, matching `VALIDATOR_STAKE_VAULT` 1:1); Protocol Rooms now include a `history` provenance icon & `#room-journey-modal` across Pro & Simple Mode.

### v2.20.0 Release: 5-Pass Core Security Audit, Zero-Free-Spam BNS Fee Schedule & Consensus Hardening

- **SSOT Anti-Spam Fees for All On-Chain BNS Actions (`config.py`):** Eliminated all remaining 0-fee user-initiated on-chain actions by enforcing consensus fees (50% Treasury / 50% Miner-Validator pool, zero-drift conservation) + per-wallet cooldowns on `bns_set_primary` (`0.05 BCT`), `bns_set_price` (`0.05 BCT`), `bns_offer` (`0.05 BCT`), and `bns_cancel_offer` (`0.01 BCT`).
- **Consensus Solvency, O(1) Replay & Full-Chain Integrity (`core/blockchain.py`):**
  - Fixed `submit_mined_block()` to include `sender_pays` transfer fees (`amount + fee`) in block-level solvency checks and hardened all block/tx numeric fields against malformed types (`bool`/`NaN`/non-numeric).
  - Replaced `O(N)` full-history signature set copying on mempool updates with a zero-copy O(1) two-tier `_is_signature_used()` lookup (`_confirmed_used_sigs` + `_mempool_used_sigs`).
  - Added `verify_full_chain_integrity()` for deep structural + economic solvency verification beyond header-only `is_chain_valid()`.
- **RBF Mempool Protection, Sybil Caps & Burned-Wallet Completeness:**
  - Protected critical 0-fee protocol transactions (`wallet_burn`, `validator_stake`, `validator_unstake`, `bridge_unlock`, `frontend_release`, rewards) from RBF mempool eviction (`non_evictable_types`).
  - Added `MAX_INCOMING_PER_RECIPIENT = 50` and `MAX_GLOBAL_PENDING_PROPOSALS = 2000` caps on 2-step asset transfers, automatic proposal cancellation inside `burn_wallet()`, early burned-wallet rejection across `bns_buy`, `bns_accept_offer`, `bns_make_offer`, and `attest_block()`.
- **Bridge Circuit-Breakers, Nginx Host-Header Lock & 23-Test Security Suite:** Tightened `core/bridge_relayer.py` default mint ceilings (`100,000 BCT/tx`, `500,000 BCT/day`), locked Port 80 HTTP→HTTPS redirect in `deploy/nginx_ssl.conf` to canonical `https://www.locktrace.space`, and expanded the automated unit test suite to **23/23 passing tests** (`tests/test_core_consensus_and_crypto.py`).

### v2.21.0 Release: Fork-Safe PoW Difficulty Hardening & BaseScan Token Profile Parity

- **Height-Gated PoW Difficulty Floor (`POW_HARDENING_HEIGHT = 1304`):** Hardened Proof-of-Work block mining in `config.py` and `core/blockchain.py` (`compute_lwma_difficulty` & `is_chain_valid`) starting at block `#1304` with `HARDENED_BASE_DIFFICULTY = 5` (~1.05M hashes/block), `HARDENED_MIN_DIFFICULTY = 4` (~65.5K hashes/block minimum even during prolonged idle/stall recovery, eliminating 1-zero idle-block vulnerability), and `MAX_DIFFICULTY = 8` (~4.3B hashes), while preserving 100% backward compatibility with historical blocks `#0–#1303`.
- **Official Domain Contact & Pure-Vector 32×32 SVG Logo:** Upgraded `frontend/icons/icon-32.svg` to a pure-vector transparent 32×32 SVG and published `contact@bloctag.space` (MX/SPF/DKIM/DMARC verified) across `bloctag.space` and `README.md` for BaseScan wBCT verification.

### v2.22.0 Release: Base L2 Relayer & AMM v2.0 Live Telemetry Dashboard + Multi-Asset Basket Engine

- **Live Base L2 Infrastructure Telemetry (`server.py`, Bridge & Explorer):** Added a 25-second cached single-batch Base Mainnet JSON-RPC telemetry engine (`/api/v1/market/bot-wallets` & `/api/v1/market/bot-wallet/<address>`) streaming real on-chain ETH (+ USD), USDC, and wBCT balances for the Base Bridge Relayer (`0x66eD...4ED3`) and all 3 AMM Liquidity Nodes (`Alpha`, `Beta`, `Gamma`) across both the **Bridge** and **Explorer** pages, eliminating all hardcoded fallback balances and mock activity rows.
- **AMM Market Maker v2.0 (`scripts/wbct_market_maker.py`):** Upgraded to a cumulative **BTC + ETH + XRP Basket Index** with controlled `2.5x` beta (zero long-term drift), gas-optimized dynamic 1–3 wallet order splitting, `DRY_RUN` enforcement, `MAX_GAS_GWEI = 0.5` cap, daily/single-trade circuit breakers, and a zero-dependency `--balances` CLI inspector.

### v2.23.0 Release: Unified Guest Shared-Link Standard, Anti-Scam Security Notice & Pro Reels Viewport Optimization

- **Unified Mode-Agnostic Guest Shared-Link Standard (`/post/`, `/profile/`, `/room/`, `/topic/`):** Standardized all share URLs across Pro Mode, Simple Mode, and Desktop (removing `?mode=` parameters). Guests arriving via any shared link open in one clean centered preview locked strictly to that item, with a fixed bottom **Join / Katıl** CTA bar routing Desktop guests to Home (`/`) and Mobile guests to the mandatory PWA Install Gate, and push notification popups suppressed for guests.
- **Anti-Scam & Official Site Verification Widget (Web Home & Mobile PWA Gate):** Added an English-default security verification widget warning against fake **pump.fun** tokens, displaying the sole official verified **Base Mainnet wBCT** contract (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) with one-click Copy + BaseScan links, and explaining live green (ECDSA-verified `locktrace.space` / `bloctag.space`) vs. red fake-site integrity alerts.
- **Mobile Onboarding Branding & Pro Reels Fit:** Replaced generic mobile gate icons with the circular white-backed BlocTag logo (`/icons/icon-192.png`) and fixed Pro Mode Reels viewport sizing/clipping via dynamic height calculation (`fitProReelsStreamHeight`) and card-contained scroll.
- **Temporary Transfer & Bridge Limits + API Anti-Bot Shield:** Enforced 2-way temporary bridge limits (`Min 15 BCT — Max 50 BCT`, `0.20%` fee; to be lifted in the future) and `Min 3.00 BCT` Layer-1 transfers; added an adaptive single-use HMAC-signed SHA-256 PoW Human Challenge (`/api/v1/auth/human-challenge`) + optional Cloudflare Turnstile server-side verification + `1 Welcome Bonus / IP / 24h` cap (unlimited wallet creation preserved, `/wallet/import` bonus disabled), Cloudflare R2 + Litestream continuous WAL off-site replication, and AMM v2.2 (2–10 min organic 3-wallet BTC/ETH/XRP sync).

### v2.24.0 Release: Full-Stack Security Audit Remediation, Rust/Node Hardening & wBCT 2-of-3 Safe Multisig Governance

- **Base Mainnet wBCT 2-of-3 Safe Multisig Governance:** Transferred `WrappedBlocTag` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) contract ownership via `Ownable2Step` (`transferOwnership` → `acceptOwnership`) to a verified **2-of-3 Safe Multisig** (`0x59699Ae96C27164dd4f5c048c84d41662FcE8620`), eliminating single-key owner risk with zero token migration or bridge downtime.
- **Bridge, Relayer & Market Maker Hardening (`server.py`, `core/bridge*.py`, `scripts/wbct_market_maker.py`):** Verified Base burn receipts (`verify_evm_burn_receipt` with explicit `Config.WBCT_CONTRACT_ADDRESS` & `BASE_RPC_URL`) *before* DB insertion in `/api/v1/bridge/claim_burn` (blocking front-running DB poisoning); enforced `status == "confirmed"` in `_verify_l1_bridge_lock_tx` and multi-block confirmation depth (`depth >= 3` or attested) in `BridgeRelayer`; upgraded `wbct_market_maker.py` with `MAX_SLIPPAGE_BPS` (`amountOutMinimum` MEV/sandwich defense), `120s` swap deadline, `Decimal` wei math, EIP-1559 `1.5x` gas buffer, and `MIN_WALLET_ETH_GAS = 0.0002`.
- **Consensus, Ledger & Storage Hardening (`core/blockchain.py`, `core/storage.py`, `core/push_service.py`):** Evicted slashed validators' pending `validator_unstake` transactions immediately in mempool & `attest_block`; enforced `sender_pays` (`amount + fee`) solvency in `_filter_valid_mempool_transactions_for_block`; added `bns_set_primary`, `bns_offer`, and `bns_cancel_offer` to `fee_bearing_types` for exact supply conservation; wrapped `SQLiteStorage.load_full_state()` in atomic `BEGIN DEFERRED ... COMMIT` snapshots + bare-filename guard; fixed `/api/v1/notifications/test-push` HTTP 500 crash (`public_key_to_address`), Push endpoint hijack protection + mixed-case lookup, Admin API key protection on Thirdweb status/wait endpoints, CORS `Vary: Origin` / conditional PNA, and `/p2p/` abuse shield coverage.
- **Standalone Node Runner & Rust Crate Hardening (`node_runner.py`, `crates/locktrace_core`, `core/gpu_miner.py`, `core/native_bridge.py`):** Added SSRF HTTP `3xx` redirect blocking (`_SafeNoRedirectHandler`), v2.21+ PoW hardening parity (`POW_HARDENING_HEIGHT = 1304`, floor `4`, base `5`), `10M BCT` max tx & `observer_reward` verification, `sender_pays` archival balance parity, delegated `--wallet` payout signing in `submit_mined_block` + `MAX_BLOCK_TRANSACTIONS = 5,000` guard, multi-worker/Rust PoW engine, honest hardware reporting, POSIX `0o600` atomic keyfile writes, `bloctag.space` CORS, compact-first gossip, and Rust FFI DoS bounds (`MAX_BATCH_SIGS = 50_000`, `MAX_MERKLE_LEAVES = 50_000`, `MAX_POW_NONCES_PER_CALL = 50_000_000`, strict 64-hex & JSON checks in `compact.rs`).
- **Frontend, PWA & Nginx Hardening (`frontend/`, `templates/`, `deploy/nginx_ssl.conf`):** Scrubbed plaintext private keys & mnemonics from DOM/memory on hide/lock/disconnect/create; removed `Math.random()` mnemonic fallback; fixed inline `onclick` escaping (`sanitizeJsAttr`), Desktop Simple Mode reload blank-screen bug, and Service Worker MIME/canonical `/index.html` caching; added `frame-ancestors 'self'; frame-src 'none'; form-action 'self'` CSP and modern ECDHE AEAD TLS 1.2 ciphers. Verified with **23/23 automated local security regression tests**.

### v2.25.0 Release: Deep Security Audit Hardening & Stitch Day/Night Theme Suite

- **Core Consensus, Crypto & Rust Hardening (`core/blockchain.py`, `core/storage.py`, `core/native_bridge.py`, `crates/locktrace_core`):**
  - Closed hex-case & `0x`-prefix ECDSA signature replay vector via canonical lowercase signature normalization (`_canonical_sig`) across `_confirmed_used_sigs`, `_mempool_used_sigs`, `_is_signature_used`, `_verify_actor_signature`, and `SlidingWindowRateLimiter`.
  - Required cryptographic Release Authority ECDSA signatures, finite non-negative balance validation, and `TOTAL_SUPPLY` conservation in `apply_verified_state_snapshot()`.
  - Restricted `Block.calculate_hash()` legacy full-body/`_raw_tx_dicts` fallback strictly to historical blocks (`index <= 884`) and randomized `Block.mine()` nonce sentinels.
  - Aligned `submit_mined_block()` LWMA difficulty evaluation deterministically to `submitted_ts`, added strict total-supply conservation check (`net_units == 0`) in `verify_full_chain_integrity()`, hardened `verify_merkle_proof()` (rejects `0*64` empty root, depth `> 64`, solitary-leaf direction), and bounded `reconstruct_compact_block()` (`MAX_COMPACT_TXS = 5000` + canonical `Transaction.hash()` recomputation).
  - Wrapped `SQLiteStorage.load_delta_state()` in atomic `BEGIN DEFERRED ... COMMIT` transactions, clamped `get_transactions_for_address()` limits with escaped `LIKE` wildcards, and aligned Rust/Python single `0x` stripping (`crypto.rs`), lowercase `short_id` dedup (`compact.rs`), and strict empty/missing Merkle checks (`hash_batch.rs`, `native_bridge.py`).
- **API Server, P2P Node, Bridge & Service Hardening (`server.py`, `node_runner.py`, `core/bridge*.py`, `core/push_service.py`, `core/thirdweb_service.py`):**
  - Hardened `node_runner.py` `verify_single_block()` with Low-S enforcement, mandatory `public_key` & deprecated `faucet`/`fiat_buy`/`treasury_buy` rejection post-hardening, `"reward"` cap inclusion, SSRF no-redirect + bounded reads in frontend bootstrap & P2P `request()`, thread-safe canonical `used_client_sigs`, finite amount checks, and 200-peer LRU cap.
  - Fixed `get_client_ip()` to read rightmost proxy-appended `X-Forwarded-For`, prevented proxy headers from bypassing `is_local_or_lan_request()`, enforced ±300s timestamps on off-chain authenticated actions, and added single-use replay protection + prefs-bound hash support in `PushNotificationService.set_preferences()`.
  - Enforced unconditional `depth >= min_l1_confs` finality (removing 1-attestation bypass), zero-address rejection, and HTTPProvider timeout in `BridgeRelayer`; normalized lowercase `tx_hash_evm` + owner binding in `BridgeManager`; restricted `ThirdwebService` subprocess `env` to a minimal allowlist and fail-closed JSON parsing.
- **Frontend XSS Defense, Nginx & Stitch Day/Night Theme Suite (`frontend/`, `templates/`, `deploy/nginx_ssl.conf`):**
  - **Stitch Night/Day Theme across Web, Pro Mobile & Simple Mode:** Full Day/Light & Night/Dark Stitch theme engine with desktop top-bar toggle, Pro Mode Preferences & PWA settings toggle, Simple Mode frame/header/glass-solid bottom nav contrast overrides, and Day/Night adaptation for toast popups, notification drawer, and modals.
  - Replaced inline `onclick` `esc()`/`escapeHtml()` sinks with `sanitizeJsAttr()`, validated `basescan_tx_url` (`https://basescan.org/tx/0x...`), `/avatars/` image paths, and `#RRGGBB` hex colors, added `server_tokens off` + HSTS `preload` in `nginx_ssl.conf`, synced pinned CSP/SRI hashes, and verified **58/58 automated local security & consensus tests passing**.

### v2.40.0 Release: Standalone Node Hardening, UI v2 Desktop Fullscreen Wallet & Milestone Release (uiv2 v84, Classic v155)
- **Standalone Node (`node_runner.py`):** registered ECDSA validator identity before initial sync attestation; added per-height attestation backoff and clear status reporting for unstaked observer nodes (`Stake < 1,000 BCT`) to eliminate redundant 5-second attestation retries; respected `--role observer` by disabling local PoW mining while keeping full archival verification and P2P gossip active.
- **UI v2 (`v84`) Desktop Fullscreen Wallet Optimization (`uiv2/css/v2-app.css`, `uiv2/js/pages-core.js`):** widened desktop 2-column wallet canvas (`1200px` max-width, balanced side/activity tracks), added fluid balance typography (`clamp`) with automatic 8-decimal precision scaling, eliminated quick-action and address-chip clipping, disabled sticky side overflow on short screens (`<= 760px`), and auto-expanded confirmed block balances when opening the `Balances` tab.
- **Milestone Release & Parity:** synchronized protocol version `2.40.0` across core, Rust crate, Whitepaper (Markdown + PDF), README, Security policy, Classic (`v155`), and UI v2 (`v84`).

### v2.39.4 Release: Full-Stack Performance, Bridge, UI v2 PWA & Reliability Optimization (uiv2 v82, Classic v154)
- **Core, Consensus & Storage (`core/blockchain.py`, `core/storage.py`, `node_runner.py`):** fixed `validator_slash` `tx_amt_u` `NameError` parity in `_apply_block_to_v3_validation_state()`; eliminated O(N²) chain slicing in `is_chain_valid()` and V4 helpers; switched BNS/Space/Rooms/Avatar mempool overlays to Copy-on-Write (CoW); wired `locktrace_rs` native bridge into `compute_merkle_root()` and `Block.mine_block()`; added SQLite WAL/cache/mmap PRAGMAs, `PendingMediaStore` pooling, batched mempool persistence, `delete_nodes()`, and `weakref.finalize` cleanup (0 SQLite `ResourceWarning`s); added incremental ledger cache in `node_runner.py` and bounded `ThreadPoolExecutor(max_workers=8)` P2P gossip fan-out.
- **API, Security & Bridge (`server.py`, `core/bridge.py`, `core/bridge_relayer.py`, `deploy/nginx_ssl.conf`):** cached `is_chain_valid()` on `/api/v1/health` (8s TTL) + external probe rate limiting; parallelized Base RPC quorum calls with 5s head cache and 15s deadline; standardized `BridgeRelayer` SQLite connections with `WAL`/`BEGIN IMMEDIATE`, graceful `TimeExhausted` (`KEEP_MINTING`), `MAX_BASE_FEE_GWEI` gas ceiling, `SIGTERM` shutdown, and O(N) RPC failover; optimized Explorer search via SQLite indexes, added weak `ETag`/`304`, stale-while-revalidate telemetry, `RotatingFileHandler`, `request_id` log correlation, and aligned Nginx `client_max_body_size 1m`.
- **UI v2 (`v82`) & DevOps (`uiv2/`, `scripts/`, `tests/`):** switched `uiv2/sw.js` to cache-first for versioned `?v=82` assets/vendors/avatars/icons while keeping HTML/manifest network-first for the HTTP 403 tamper lock; lazy-loaded `ethers.umd.min.js` (505 KB) with SHA-384 SRI pinning and WebCrypto SHA-256; added 100% offline client-side QR SVG generator (`uiv2/js/qr.js`) removing `api.qrserver.com`; improved WCAG AA light-theme contrast, `:focus-visible`, ARIA tablists/icons, `prefers-reduced-motion`, and PWA manifest shortcuts; upgraded `fast_deploy.py` to fail-closed `/api/v1/health` verification (`346/346` Python + `47/47` Node.js tests passing).

### v2.39.3 Release: Deep Security Audit Remediation & Narrative/Doc Parity (uiv2 v81, Classic v154)
- **Consensus & Bridge Security (`core/blockchain.py`, `node_runner.py`, `core/bridge_relayer.py`):** enforced `validator_slash` stake-cap (`<= staked`), double-slash rejection, and `VALIDATOR_STAKE_VAULT_ADDRESS` balance guards in both `is_chain_valid()` and `node_runner.py`; enforced fail-closed V3+ (`block_index >= 1500`) on-chain `evm_address` verification in `core/bridge_relayer.py`.
- **API, UI v2 & Classic Hardening (`server.py`, `uiv2/`, `frontend/index.html`):** enforced server-side fail-closed HTTP 403 tamper lock on `/uiv2/` routes and `Cache-Control: no-store` on `/uiv2/integrity.json`; added dedicated `30/60s` rate limiting and bounded cache eviction on `/api/v1/rooms/notifications/<address>`; stopped writing legacy `v3` XOR wallet envelopes in Classic/Pro on modern WebCrypto/IndexedDB browsers; removed dead code in `uiv2/js/app.js` and bumped UI v2 shell to `v81`.
- **Infra, Dependencies & Cross-Document Parity (`requirements.txt`, `scripts/`, `deploy/nginx_ssl.conf`, `docs/WHITEPAPER.md`, `README.md`, `SECURITY.md`):** pinned all 12 production Python dependencies (`==`), switched `create_backup.py` to `0700` `tempfile.mkdtemp`, added `server_tokens off` on Nginx Port 80, configured shared VPS `PHOTO_AI_TOKEN` via root-only systemd drop-in, fixed `build_whitepaper_pdf.py` H1 header filter, and synchronized all Whitepaper, README, Security, and in-app API Docs with active v2.39.x protocol rules (`341/341` Python unit tests passing).

### v2.39.2 Release: Full-Stack Consensus, Bridge & UI v2 / Classic Hardening (uiv2 v70)
- **Consensus, Replica & Storage Hardening (`core/blockchain.py`, `node_runner.py`, `core/storage.py`, `server.py`):** accepted chain-bound ECDSA validator attestations in `server.py` pre-verification (restoring `node_runner.py` quorum attestations); enforced live `.bct` handle resolution on 2-step asset transfer acceptance and V3 block assembly; enforced per-staker collateral & slashed checks on V3/V4 `validator_unstake`; enforced V4 epoch observer payout recipient maps and V4 validator stake eligibility in `node_runner.py`; guarded `SQLiteStorage._connect()` across `os.fork()`; and aligned intra-block recipient credits (`A→B`, `B→C`) in `submit_mined_block` and `node_runner.py`.
- **Bridge, Relayer & Infra Hardening (`core/bridge.py`, `core/bridge_relayer.py`, `contracts/WrappedBlocTagV2.sol`, `scripts/fast_deploy.py`):** isolated `_BRIDGE_CLAIM_NEG_CACHE` by `(evm_tx_hash, log_index, recipient, amount)` to prevent unauthenticated griefing of valid EVM→L1 burns; restricted active minting orders strictly to Base Mainnet (`chain == "base"`); hardened Base RPC quorum normalization & relayer Web3 failover/mempool-aware `MINTING` reconciliation; switched bridge writes to `BEGIN IMMEDIATE` + `Decimal` arithmetic; added `metamask-sdk.js` to signed UI v2 inventory (`uiv2/integrity.json`); and synced `manifest.json` / `wsgi.py` / `.keys/known_hosts` in `fast_deploy.py`.
- **UI v2 (v70) & Classic Pro (v152) UX/Security Polish:** persisted PIN-to-device-encryption switches across legacy Pro storage slots; added SRI pins on `ethers.umd.min.js` and `html5-qrcode.min.js`; normalized photo publish BNS/CRLF payloads with 60s timeout; aligned comment (`140`) & Room (`120/500/280`) limits and pre-sign whitespace normalization; added modal sequence race guards, PIN retry backoff + 100k→600k auto-upgrade, accurate `0.40 BCT` avatar swap fee previews, `.v2-btn-soft` / dark-mode contrast fixes, Classic Pro bridge vault pinning & L1 lock hash persistence, and complete English UI copy.

### v2.39.1 Release: On-Chain Photo & UI v2 Security Hardening (uiv2 v69)
- **P2P & Photo Format Hardening (`node_runner.py`, `core/photo_format.py`, `core/blockchain.py`):** bounded peer photo lookups with `?local=1` and local on-chain `space_photo` reference checks to prevent recursive amplification; guarded `has_extra_data()` against truncated JPEG bounds crashes and multi-SOS progressive JPEG / oversized `APP0`/`APP14`/`APP2` metadata bypasses; preserved upstream `/api/v1/photos` HTTP status codes in `node_runner.py`; normalized BNS handle lookups in `publish_space_photo()`.
- **UI v2 Security & Reliability (`uiv2/` v69):** added `V2.safeColor()` hex validation across all avatar color sinks, cross-origin `<script src>` rejection and live manifest-vs-health version verification in Site Security, SPV Merkle `block_index` HTML escaping, Reels #31+ Info Sheet indexing, complete legacy `localStorage` wallet pruning on removal, modal photo composer `ObjectURL`/`ImageBitmap` cleanup, photo recheck re-entrancy/detach guards, own-photo report hiding in Reels Info Sheet, and updated 80% royalty copy.

### v2.39.0 Release: On-Chain Photos, 80% Royalties & BlocTag Home
- **On-chain photos (`SOCIAL_SPLIT_HEIGHT` = block 1509):** photo bytes are a mandatory part of the block and are saved in the same database transaction. New transactions: `space_photo`, `photo_penalty`, `photo_report`. At most 3 photos per block. Design: `docs/ONCHAIN_PHOTO_DESIGN.md`.
- **Photo check:** a separate local service (`core/photo_ai_service.py`, `scripts/deploy_photo_ai.py`) checks each photo. Pornography is refused, gore is blurred. The first 5 refusals of a wallet are free. A block accepts a photo only with the signed result of an allowed node.
- **Fee split from the same height:** posts and photos 50% treasury, 40% node operators, 10% observers. Likes and comments 80% royalty owner. Royalties can only be paid to the current owner. The exact 40/10 share needs V4 (block 2000); until then nodes and observers share their half by the older rule.
- **Nodes:** `node_runner.py` downloads, checks and serves photos. A node does not attest a block whose photos it lacks.
- **Full sync:** a new node can again sync the whole chain from genesis. Earlier versions stopped at block 6, because old blocks were checked against today's difficulty, and at 21 historical blocks, which are now pinned by hash.
- **Fixes:** a block that could not be saved is no longer announced; stale royalty payments are dropped from block templates; signed texts with surrounding spaces are refused.
- **UI v2 v65:** BlocTag brand, new Home page, photo quality control with live price in Space. The BETA photo page and its database are removed.

### v2.38.0 Release: V4 On-Chain Attestation Rewards (`#2000`), 100-Block Epoch Observers, Storage/API Perf & UI v2 BETA Photo Share
- **V4 On-Chain Consensus Rewards (`V4_CONSENSUS_HEIGHT = 2000`, `config.py`, `core/blockchain.py`, `node_runner.py`):**
  - Replaced stake-only V4 validator selection with **on-chain ECDSA attestation proofs** (`extra_data["attestation"]`, 3-block window `[N-3..N-1]`, replay-protected per `(validator, block_index)`) requiring `>= 1,000 BCT` confirmed stake and excluding the block proposer so offline/shut-down nodes immediately stop receiving the 40% validator pool.
  - Added **solo-validator decay (`40% → 25%`, `-1%/solo-block`)** with a **1-week (`30,240`-block) reset lock** so temporary join/leave of a second validator cannot reset the decay within the same week.
  - Hardened proposer rewards to **45% base + 5% attestation inclusion bonus** (`50%` when `>= 1` valid validator attestation is included); undistributed validator and bonus shares remain **unminted in `TREASURY_ADDRESS`** (zero censorship incentive).
  - Replaced off-chain `observer_pending_units` with a **deterministic 100-block epoch observer pool (`10%`, minimum `10` staked blocks per epoch)** weighted by `stake × blocks` (allowing partial-epoch unstake after 10+ blocks while keeping active validators' stake above `1,000 BCT` in the 10% observer pool).
  - Synchronized full V4 verification parity across `core/blockchain.py` and `node_runner.py` (**244/244** automated unit tests passing).
- **Storage & API Performance (`core/storage.py`, `core/blockchain.py`, `server.py`):**
  - Persisted changed wallet rows and newly sealed blocks incrementally (`511ece0`), batched queued balance reads before checking ledger revision (`36f0f35`), and reused read-only revision checks for concurrent balance snapshots (`e90e945`).
- **UI v2 Enhancements (`uiv2/` v50–v51):**
  - Signed BNS handle listings with the canonical consensus payload (`298623a`, v50).
  - Added isolated off-chain **BETA binary photo share** protocol in UI v2 (`2ddad2a`, v51).

### v2.37.1 Release candidate

Wallet history uses ledger movements for filtered daily totals and room rewards. Space search supports the production Python runtime. UI v2 v44 adds recovery phrase confirmation and clearer network status.

### v2.37.0

UI v2 displays available BCT with up to eight decimal places, distinguishes unavailable balances from zero, and includes sender fees in transfer previews and maximum amounts. Bridge claims include the burned amount. Classic and UI v2 maintain independent offline caches.

### v2.36.1 Release: VPS Edge Security Hardening, Single-Layer CSP & Solvency Audit Parity
- **Edge Proxy & Network Hardening (`deploy/nginx_ssl.conf`, VPS Fail2ban, `core/blockchain.py`):**
  - Added HTTPS port 443 `default_server` catch-all (`return 444;`) to immediately drop direct-IP and unknown-`Host` TLS probes.
  - Eliminated duplicate upstream Flask security/CSP headers via `proxy_hide_header` so Nginx serves a single authoritative, consistent security header & CSP layer (`frame-src` included).
  - Enabled Fail2ban `nginx-limit-req` and `nginx-botsearch` jails alongside `sshd`, removed co-hosted paused site isolation risk, deduplicated `BCT_CORS_ORIGINS`, and updated Genesis validator node endpoint from raw IP to `https://locktrace.space`.
  - Documented early-mainnet Block `#476` → `#1098` historical `bns_accept_offer` solvency audit trail in `docs/SOLVENCY_ANOMALY_NOTE.md` while preserving immutable mainnet determinism.

### v2.36.0 Release: Full English UI/API Standardization, Validator APR Fix & Protocol Parity
- **Protocol & Tokenomics Parity (`core/blockchain.py`, `config.py`, `docs/`, `frontend/`):**
  - Fixed `get_validator_telemetry()` validator staking APR calculation to use the canonical **40% Validator Quorum Pool** (`86.4 BCT/day`, `31,536.0 BCT/year`) instead of the legacy 30% constant (`64.8 BCT/day`).
  - Added `UNSTAKE_UNBONDING_SECONDS = 86400` (24h unbonding) to `config.py` SSOT, fixed `MAX_SUPPLY` (`1 Trillion`), slashing (`100%`), PBKDF2 (`600,000` iterations), Uniswap v4, and 50/40/10 reward split references across frontend and docs.
  - Synchronized protocol version to **`v2.36.0`** across `config.py`, `node_runner.py`, `package.json`, Rust crate metadata, Simple Mode, Service Worker, Whitepaper, and helper scripts.
- **Full English Language Standardization (`server.py`, `core/blockchain.py`, `frontend/index.html`, `frontend/simple-mode/simple-mode.js`):**
  - Standardized API responses, action cooldowns, staking/proposal/mining errors, slashed validator metadata, in-app room notifications, all 18 VAPID Web Push notifications, and unguarded frontend UI copy to English.

### v2.35.0 Release: Full-Stack 3-Wave Deep Security & Reliability Remediation
- **Wave 1 (`v2.33.0`):** Block v3/v4 Merkle & PoW 7-field header parity across core/GPU/native/node_runner, `validator_slash` dedup/vault guard & priority mempool preemption, strict `escrow_refunds` consensus verification, Rust `compact.rs` schema alignment, IndexedDB `DeviceKeyStore` race/fallback/epoch hardening, PIN unlock mutex & backoff, Simple Mode delegation & modal fixes, Service Worker Network-First SRI/vendor protection & open-redirect defense.
- **Wave 2 (`v2.34.0`):** Space domain-separated ECDSA signing (`SPACE_POST:`/`LIKE:`/`COMMENT:`), pre-auth replay-burn elimination, IPv6 `/64` rate-limit normalization, RFC 6979 deterministic `Wallet.sign()`, persisted SQLite equivocation proofs & `mempool_tombstones`, extended state snapshot root parity, live Base Mainnet `WrappedBlocTag.sol` ABI/bytes32 relayer alignment + RPC failover, fail-closed Uniswap V4 `getSlot0()` market maker, hardened Nginx & private-staging deploy scripts.
- **Wave 3 (`v2.35.0`):** BNS Escrow Vault disclosure + TTL selector + zero-fee expired escrow reclaim UI, fail-closed local SHA-256 `verifyFrontendIntegrityState()`, BIP-39 4-bit checksum validation, active-escrow `burn_wallet` guard, Simple Mode Day-Mode/UX polish, and full `v2.35.0` parity.

### v2.32.0 Release: Phase 3B-2 Zero Inline Events (`script-src-attr 'none'`) & Phase 3C BNS Escrow / Deterministic Consensus

- **Phase 3B-2 — Zero Inline Event Handlers & Strict CSP (`frontend/index.html`, `frontend/simple-mode/simple-mode.js`, `scripts/sync_csp.py`):**
  - Eliminated all **868** inline HTML event attributes (`675` in `frontend/index.html` + `193` in `frontend/simple-mode/simple-mode.js`) in favor of a zero-`eval` centralized event delegation registry (`LockTraceEventDelegator`, `data-lt-*`), and hardened CSP across Nginx, Flask, Netlify, and `node_runner.py` to **`script-src-attr 'none'`**.
- **Phase 3C (#12) — BNS Offer Escrow, Expiration TTL & Atomic Transitions (`core/blockchain.py`, `server.py`, `config.py`):**
  - Added dedicated `BNS_ESCROW_VAULT_ADDRESS` locking bidder funds on `bns_make_offer` (zero unapproved balance pull on accept), bounded expiration TTL (default 7 days, 1h–30d), automatic atomic refunds of competing/superseded escrowed offers on `bns_accept_offer` / `bns_buy` / `bns_transfer`, zero-fee `bns_expire_offer` (`/api/v1/bns/offer/expire`) reclaim, and `_validate_bns_tx_transition()` pre-validation in both mempool filtering and block submission so funds never move without a valid BNS state transition.
- **Phase 3C (#4) — Deterministic On-Chain Rewards & Slashing (`V4_CONSENSUS_HEIGHT = 2000`):**
  - Superseded in `v2.38.0` with on-chain ECDSA attestation validator rewards (`[N-3..N-1]`), solo-validator `40% → 25%` weekly decay, `45% + 5%` proposer censorship guard, and deterministic 100-block epoch observer payouts activating at block `#2000` (keeping `V3_CONSENSUS_HEIGHT = 1500`).
  - Added permissionless on-chain cryptographic equivocation slashing (`validator_slash`, `POST /api/v1/validators/slash-evidence`, `verify_slash_evidence`) with dual-signature verification in `core/blockchain.py` and `node_runner.py`.

### v2.31.0 Release: Phase 3B-1 Frontend Supply-Chain Removal & Browser Vault Crypto Hardening

- **Zero External Tailwind CDN (`tailwind.config.js`, `frontend/vendor/tailwind.min.css`, `scripts/sync_csp.py`, `frontend/sw.js`):**
  - Eliminated `https://cdn.tailwindcss.com` and the inline `#tailwind-config` script block completely from `frontend/index.html` & `templates/index.html`.
  - Precompiled a self-hosted, minified `frontend/vendor/tailwind.min.css` preserving 100% of Stitch Night/Day CSS tokens, pinned with SHA-256 Subresource Integrity (`integrity="sha256-..."`) via `scripts/sync_csp.py`, precached in Service Worker `locktrace-pwa-v128`, and stripped `https://cdn.tailwindcss.com` from every CSP header (`server.py`, `deploy/nginx.conf`, `deploy/nginx_ssl.conf`, `frontend/netlify.toml`, `node_runner.py`).
- **Browser Wallet Vault Hardening (`frontend/index.html`):**
  - **PIN Vault:** Upgraded `PBKDF2-SHA256` from `100,000` to `600,000` iterations (`v: 2`, OWASP 2023+ standard) with transparent, silent auto-upgrade of legacy 100k vaults on the next successful PIN unlock.
  - **PIN-less Device Vault (`v4`):** Replaced custom SHA-256 CTR XOR + `localStorage` `locktrace_device_entropy` with a **WebCrypto `non-extractable` 256-bit `AES-GCM` `CryptoKey`** stored in `IndexedDB` (`locktrace_keystore_v4`), with automatic silent migration of legacy `v2`/`v3` envelopes and automatic removal of `locktrace_device_entropy` once migrated.

### v2.30.0 Release: Deep Audit Regression, Consensus/Bridge/V4 Market Maker, Push & Stitch Day/Night Hardening

- **Consensus, Slashing & Mempool Hardening (`core/blockchain.py`, `core/storage.py`):**
  - Fixed `submit_mined_block()` LWMA method call (`self.compute_lwma_difficulty(self.chain, now_ts=submitted_ts)`), `reconstruct_compact_block()` `Transaction` signature (`public_key` removed + finite checks), `apply_verified_state_snapshot()` authority key fallback (`RELEASE_AUTHORITY_PUBKEY`), and `bns_accept_offer` canonical signature replay (`_canonical_sig`).
  - Closed equivocation slashing bypass: purged `validator_unstake` hashes are persisted via `_removed_mempool_hashes` + `_save_state()`, `submit_mined_block()` rejects slashed unstakes, `save_slashed_validator()` bumps `state_revision`, and `load_full_state()` / `load_delta_state()` sync `slashed_validators` across workers.
  - Eliminated zombie mempool evictions and empty-block `0.05 BCT` Treasury subsidy drain, added intra-batch transfer credit & `BRIDGE_VAULT_ADDRESS` solvency + `evm_tx_hash` deduplication in `_filter_valid_mempool_transactions_for_block()`, enforced BNS `0.10 BCT` minimum listing price & `bns_buy` `expected_price`/`expected_seller` TOCTOU guard, unified BNS 2-step transfer fee (`0.50 BCT`) with stale-proposal invalidation, rejected `NaN` stake/unstake and burned/system `execute_bridge_unlock` recipients, populated `tx_lookup` in `migrate_from_json_if_empty()`, preserved peer nodes in `save_state()`, and guarded all SQLite `ROLLBACK` calls with `conn.in_transaction`.
- **Bridge, Relayer, Uniswap V4 Market Maker & Thirdweb (`core/bridge.py`, `core/bridge_relayer.py`, `scripts/wbct_market_maker.py`, `thirdweb_engine.mjs`, `core/thirdweb_service.py`):**
  - Allowed `/api/v1/bridge/order` to accept verified mempool L1 lock transactions (`allow_mempool=True`) while blocking unverified `EVM_TO_L1` `tx_hash_evm` poisoning; updated `verify_evm_burn_receipt()` to decode `BurnedToBridge` logs before `<12` confirmation responses (blocking front-running DB poisoning) and use `ROUND_DOWN`; stored `tx_hash_l1` in `complete_bridge()`; set `EVM_TO_L1` fee to `0.0`.
  - Fixed `BridgeRelayer` for `WrappedBlocTag.sol` M-of-N quorum (`ATTESTED_AWAITING_QUORUM`, `is_authorized` excludes owner), normalized `l1_hash` in `tx_lookup`, marked terminal `HTTP 403` (burned wallet) as `FAILED`, and raised claim timeout to `35s`.
  - Fixed Uniswap V4 `Actions.TAKE (0x0e)` in `wbct_market_maker.py` to pass `0` (`OPEN_DELTA`) instead of `min_*_out` (eliminating `CurrencyNotSettled` reverts), added `estimate_gas` pre-flight simulation, and fixed `0x0x` hex formatting.
  - Restricted `thirdweb_engine.mjs` `.env` loading to `THIRDWEB_*` only, extracted strictly string `transactionHash` from `Engine.waitForTransactionHash()` (blocking `THIRDWEB_SECRET_KEY` leakage), forwarded `engineUrl`, enforced strict `resolveChain()`, and masked `stdout` in `core/thirdweb_service.py`.
- **P2P Node, Push Service & Frontend/Theme (`node_runner.py`, `server.py`, `core/push_service.py`, `frontend/`, `templates/`, `scripts/sign_frontend.py`):**
  - Fixed `node_runner.py` v2 header-only PoW mining (`solve_pow` & `calculate_block_hash_dict`), removed premature on-chain `public_key` rejection on `>= 1304` blocks, initialized `self.server_mode` & `_persist_lock` with unique temp files, and defaulted `--sync-mode` to `full`.
  - Fixed `resolve_authenticated_action()` nonce-less timestamp verification, welcome bonus TOCTOU slot reservation, `/api/v1/nodes` 50/40/10 reward model, `avatar_mint` cooldown, Push `test` & room/BNS categories, per-recipient `vapid_claims`, and `subscribe`/`unsubscribe` replay guards.
  - Fixed `sanitizeJsAttr` regressions (Rooms color swatches, RPC selector/delete `data-rpc-key`, Space `#`/`$`/Unicode tags `data-entity`), Web Push frontend `derivePublicKeyHex`/`signEcdsaSha256`/`currentAccount` calls, strict client-side ECDSA `sigValid` integrity verification, Stitch Day Mode contrast overrides (`web3TxConfirmCard`, `dark` class sync, localized theme labels), Simple Mode "All" 1% fee reservation, legacy wallet cleanup, and fail-closed `sw.js` check in `sign_frontend.py`. Verified with **68/68 automated local tests passing** (see [HATA_COZUM_RAPORU_v2.30.0.md](docs/HATA_COZUM_RAPORU_v2.30.0.md)).
