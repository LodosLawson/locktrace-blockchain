# LockTrace (BlockChainT) — Multi-Agent Engineering, Security & VPS Operations Playbook

> **Audience:** Antigravity, Claude Code, OpenAI GPT / Codex, Cursor, and any automated agent working on `c:\Users\mehem\Documents\BlockChainT` (`LodosLawson/locktrace-blockchain`).
> **Purpose:** Ensure every AI agent follows the exact same architecture, security invariants, testing discipline, offline release-signing pipeline, VPS deployment procedure, and **Beyin (Second Brain)** handoff — with zero regressions or repo/production drift.

---

## 1. System Snapshot & Key Paths

| Component | Canonical Value / Path |
|---|---|
| **Workspace Root** | `c:\Users\mehem\Documents\BlockChainT` |
| **GitHub Repository** | `LodosLawson/locktrace-blockchain` (default branch: `master`) |
| **Live Production URLs** | `https://locktrace.space` (Classic Pro/Simple) · `https://locktrace.space/uiv2/` (UI v2 Recommended PWA) |
| **Protocol Version SSOT** | `Config.PROTOCOL_VERSION` in `config.py` (currently `2.39.4`) |
| **Canonical Vaults (L1)** | Treasury: `BCT_HAZINE_0000000000000000000000000000000000000000` · Bridge: `BCT_BRIDGE_VAULT_000000000000000000000000000000000` · Stake: `BCT_STAKE_VAULT_00000000000000000000000000000000` · BNS Escrow: `BCT_BNS_ESCROW_0000000000000000000000000000000` |
| **Live Base L2 wBCT Contract** | `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28` (Base Mainnet, Chain ID `8453`, **immutable**) |
| **VPS Host & Path** | `ubuntu@129.151.205.219` → `/opt/blockchaint` (`blockchaint.service`, `blockchaint-relayer.service`, `nginx`; photo check in `/opt/photo-ai`, `photo-ai.service` with `PHOTO_AI_TOKEN`) |
| **VPS SSH Key (Local, Gitignored)** | `.keys/vps.key` + pinned host key `.keys/known_hosts` (`StrictHostKeyChecking=yes` ONLY) |
| **Offline Release Signing Key** | `%USERPROFILE%\.locktrace\release_signing_key.json` (local only — **NEVER** upload to VPS or commit to Git) |
| **Beyin (Second Brain) CLI** | `C:\Python315\python.exe C:\Users\mehem\Beyin\beyin.py` (Vault: `C:\Users\mehem\Beyin`, Project: `BlockChainT`) |

> **STRICT SECRET HYGIENE:** Never print, commit, zip, or write the contents of `.env`, `.keys/vps.key`, or `%USERPROFILE%\.locktrace\release_signing_key.json` into code, commits, logs, or Beyin notes. Reference them strictly by path or environment variable name.

---

## 2. Standard Development & Deployment Pipeline (Follow in Exact Order)

Every non-trivial change MUST follow these 7 steps in order:

### Step 1 — Surgical Implementation
- Keep **all code, comments, commit messages, API messages, and frontend UI text in English** (respond to the user in chat in the language they request, typically Turkish).
- **Zero Mock/Sample Data:** Never hardcode fake users, fake balances, or Stitch placeholder items (`vitalik_eth`, `Kullanıcı 1`, fake counts). Always bind to real on-chain API responses and show a clean empty state when no data exists.
- On Windows PowerShell 5.1, do not use `&&` or `||`; chain commands with `;` and check `$LASTEXITCODE`.

### Step 2 — Frontend / UI v2 Cache & CSP Sync
- **If you touched Classic / Simple UI (`frontend/index.html`, `frontend/sw.js`, `frontend/manifest.json`, `frontend/simple-mode/*`):**
  1. Mirror `frontend/*` → `templates/*`:
     ```powershell
     python -c "import scripts.fast_deploy as fd; fd.sync_local_templates()"
     ```
  2. Recompute and verify strict CSP inline-script SHA-256 hashes & SRI pins (`deploy/nginx.conf`, `frontend/netlify.toml`, `server.py`):
     ```powershell
     python scripts/sync_csp.py
     python scripts/sync_csp.py --check
     ```
  3. Notice that root `frontend/sw.js` (`CACHE_NAME = 'locktrace-pwa-v<N>'`) MUST exclude `/uiv2` and `/uiv2/*` (`url.pathname === '/uiv2' || url.pathname.startsWith('/uiv2/')`) so it never caches UI v2 HTML under `/index.html`, and bump `v<N>` whenever `frontend/sw.js` or precached assets change.
- **If you touched UI v2 (`uiv2/*`):**
  1. **Zero Inline JS/Handlers:** Never add inline `<script>` blocks or `onclick=`/`onload=`/`onerror=`/`onsubmit=` attributes. Use delegated `data-nav`, `data-action`, or `addEventListener` in `uiv2/js/*.js`.
  2. **Mandatory Cache Busting:** Increment `?v=<N>` on all `<link>` and `<script>` tags in `uiv2/index.html` AND increment `CACHE_NAME = 'locktrace-uiv2-shell-v<N>'` in `uiv2/sw.js` on every UI v2 deploy so Android/iOS PWAs update immediately.
  3. **Mobile PWA Bottom-Nav Rule:** Never put `position: fixed; inset: 0` or `height: 100dvh` flex-shell on `body`/`.v2-shell` on mobile (causes Android PWA bottom-nav upward drift). Keep `interactive-widget=overlays-content` in viewport meta and `position: fixed; bottom: 0` on `.v2-bottom-nav` (`body.v2-kbd-open .v2-bottom-nav { display: none !important; }`).

### Step 3 — Offline Cryptographic Manifest Signing
Whenever `frontend/index.html`, `frontend/sw.js`, `frontend/simple-mode/*`, `uiv2/*`, or `node_runner.py` changes, sign the release manifests locally before running the test suite (live `/uiv2/` enforces a fail-closed HTTP 403 tamper lock):
```powershell
python scripts/sign_frontend.py --version 2.39.4 --key-file "$env:USERPROFILE\.locktrace\release_signing_key.json"
```
*(Replace `2.39.4` with current `Config.PROTOCOL_VERSION` if bumped.)*

### Step 4 — Mandatory Verification & Full Test Suite
Before committing or deploying, run syntax checks and the complete unit test suite:
```powershell
python -m py_compile config.py server.py node_runner.py core/blockchain.py core/bridge.py core/bridge_relayer.py core/push_service.py
node --check uiv2/js/intro.js
node --check uiv2/js/api.js
node --check uiv2/js/app.js
node --check uiv2/js/pages-core.js
node --check uiv2/js/pages-profile.js
node --check uiv2/js/pages-pro.js
node --check uiv2/js/pages-home.js
node --check uiv2/js/photos.js
python -m unittest discover -s tests -p "test_*.py"
```
All 341 Python tests MUST pass with `OK` before pushing or deploying.

### Step 5 — Git Commit & GitHub Sync
- Never stage untracked local folders/files such as `assets/`, `.env*`, `.keys/`, or temporary audit scratchpads.
- Use semantic commits (`feat:`, `fix:`, `security:`, `docs:`, `chore:`) and push to `origin master`.

### Step 6 — Production VPS Deployment (`fast_deploy.py`) & Post-Deploy Manifest Sync
1. Deploy to live MainNet VPS (`https://locktrace.space`):
   ```powershell
   python scripts/fast_deploy.py
   ```
   What `fast_deploy.py` does automatically:
   - Syncs `frontend/*` → `templates/*`, runs `scripts/sync_csp.py`, signs `integrity.json` & `node_integrity.json` offline using `%USERPROFILE%\.locktrace\release_signing_key.json`, uploads an optimized tarball over SCP using `.keys/vps.key` (`StrictHostKeyChecking=yes`), seals integrity on-chain, validates `nginx -t`, reloads `nginx`, and restarts `blockchaint.service` & `blockchaint-relayer.service`.
2. **CRITICAL — Post-Deploy Manifest Commit (`Repo == Production`):**
   Because `fast_deploy.py` updates `released_at` and signatures in `frontend/integrity.json`, `templates/integrity.json`, `frontend/node_integrity.json`, and `templates/node_integrity.json`, run `git status --short` right after `fast_deploy.py` finishes and commit + push those 4 manifest files (`chore(release): sync exact live-deployed signed integrity manifests`) so `master` matches live production byte-for-byte!
3. **Ad-Hoc Read-Only VPS Commands / Logs:**
   If you need to inspect VPS service status or logs without deploying, use `scripts/remote_ssh.py` (or `ssh -i .keys/vps.key -o StrictHostKeyChecking=yes -o UserKnownHostsFile=.keys/known_hosts ubuntu@129.151.205.219 "<cmd>"`):
   ```powershell
   python scripts/remote_ssh.py "sudo systemctl is-active blockchaint.service blockchaint-relayer.service"
   python scripts/remote_ssh.py "sudo journalctl -u blockchaint.service -n 50 --no-pager"
   ```

### Step 6a — GitHub Deploy and Isolation of the Projects on the Server
- A push to `master` runs the tests and then `fast_deploy.py` on GitHub (`.github/workflows/deploy.yml`), with the manifests signed before the push. Do not start a manual deploy at the same time.
- A manual deploy must start from a clean LF export: `git -c core.autocrlf=false archive HEAD`. A CRLF checkout changes signed vendor files.
- Deploys do not install unit files. `deploy/*.service` go to `/etc/systemd/system/`, `deploy/isolation/<name>.conf` to `/etc/systemd/system/<name>.service.d/isolation.conf`. Always test each service after a change.
- Every service sees only its own files and keys. The code folder is read-only for the services; the bridge database is `/opt/blockchaint/data/bridge.db` (`BCT_DB_PATH`).
- The game Yaban runs on its own address and in its own sandbox. Never serve its pages from the wallet's address.

### Step 6b — Photo Check Service (only when the model or `core/photo_ai_service.py` changes)
`fast_deploy.py` does not install the photo check. It has its own script and its own Python 3.11 environment under `/opt/photo-ai`:
```powershell
python scripts/deploy_photo_ai.py --check
python scripts/deploy_photo_ai.py --install
```
- `--check` is read-only. `--install` uploads the model, starts `photo-ai.service` with a memory limit, and creates `/etc/locktrace-app/photo_gate.key` once. The private key never leaves the server; the script prints only the public key.
- A photo is valid only if the public key is in `CR_PHOTO_GATE_KEYS` (`core/consensus_rules.py`). After changing that file run `python scripts/sync_consensus_rules.py`.
- `SOCIAL_SPLIT_HEIGHT` (`config.py` and `node_runner.py`) must be above the live height at the moment of the deploy, and must never change after it has passed.
- To stop serving one photo from this node, add its 64-character id to `withheld_photos.txt` in the data folder.

### Step 7 — Live Verification & Beyin (Second Brain) Handoff
1. Verify live MainNet health and integrity immediately after deploy:
   ```powershell
   Invoke-RestMethod -Uri "https://locktrace.space/api/v1/health" | ConvertTo-Json -Depth 3
   ```
   Confirm:
   - `"chain_valid": true`
   - `"frontend_verified": true`
2. Record your work in **Beyin** (`C:\Users\mehem\Beyin`) so the next agent (Claude, GPT/Codex, or Antigravity) picks up seamlessly:
   - Read recent context at session start:
     ```powershell
     & 'C:\Python315\python.exe' 'C:\Users\mehem\Beyin\beyin.py' kapi baglam
     & 'C:\Python315\python.exe' 'C:\Users\mehem\Beyin\beyin.py' context --harness claude --project BlockChainT --list --json "LockTrace"
     ```
     *(Use `--harness antigravity`, `--harness claude`, or `--harness codex` matching your client.)*
   - Create or update concept notes for architectural changes via `note-create` / `note-edit` (`--vault "C:\Users\mehem\Beyin"`, `"metadata": {"project": "BlockChainT"}`) and submit a session `receipt` when active in a Beyin bridge session.

---

## 3. Non-Negotiable Architecture & Security Red-Lines

1. **Consensus & Replica Parity (`core/blockchain.py` ↔ `node_runner.py`):**
   - `core/blockchain.py` and `node_runner.py` MUST enforce identical transaction validation, signature payload binding (`_verify_signed_payload_binding`), intra-block credit tracking (`A→B` then `B→C` in the same block), and fee-deduction rules (`fee_mode: "sender_pays"` adds 1% protocol fee on top of `amount`; all other standard action types deduct `fee` from `amount`).
   - Before deploying any change to `is_chain_valid` or `_verify_signed_payload_binding`, test against real blocks from `https://locktrace.space/api/v1/blocks?limit=100` to guarantee `chain_valid: true` on historical MainNet blocks!
2. **Immutable Base Mainnet wBCT Contract (`contracts/WrappedBlocTag.sol`):**
   - `contracts/WrappedBlocTag.sol` MUST remain **100% identical** to the verified immutable contract deployed on Base Mainnet (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`). **Never edit `contracts/WrappedBlocTag.sol`.**
   - Future contract design work belongs in `contracts/WrappedBlocTagV2.sol` (see `contracts/CONTRACT_DEPLOYMENT_NOTE.md`). Core product principle: prevent unauthorized/excess minting, **never** pause, freeze, blacklist, or interfere with users' `transfer()` or `burnToBridge()`.
3. **Bridge Vault & Contract Pinning:**
   - UI v2 (`uiv2/js/pages-pro.js`) pins `CANONICAL_BRIDGE_VAULT` (`BCT_BRIDGE_VAULT_000000000000000000000000000000000`) and `CANONICAL_WBCT_CONTRACT` (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`), blocking lock submissions on any API address mismatch.
   - L1 bridge locks stamp `extra_data.evm_address` on-chain, and `core/bridge_relayer.py` cross-checks `transactions_json` in `data/blockchain.db` against `bridge_transactions.evm_address` before minting.
4. **On-Chain Photos (`docs/ONCHAIN_PHOTO_DESIGN.md`):**
   - Photo bytes are saved in the same database transaction as their block. Never move them out of `blockchain.db`, and never restore the chain from `blockchain.json`: it has no photo bytes.
   - Before a consensus change, sync a fresh `node_runner.py` from the live site. All blocks must be accepted. `HISTORICAL_BLOCKS` is closed; do not add to it.
5. **Non-Custodial Keystore (`uiv2/js/api.js` & Classic UI):**
   - Keys and 12-word mnemonics are generated and signed locally (`secp256k1`) and encrypted at rest via WebCrypto AES-256-GCM (`v4:` envelope + PBKDF2-SHA256 600k iterations for PIN). Never store plaintext private keys, mnemonics, or legacy XOR envelopes in `localStorage`.
6. **Protocol Version Parity (`Config.PROTOCOL_VERSION`):**
   - When bumping `PROTOCOL_VERSION`, update `config.py`, `node_runner.py`, `package.json`, `crates/locktrace_core/Cargo.toml`, `crates/locktrace_core/src/lib.rs` (`__version__`), and run `python scripts/sync_docs.py` to synchronize `README.md`, `docs/WHITEPAPER.md`, `frontend/docs/WHITEPAPER.md`, and `docs/LOCKTRACE_NOTION_WORKSPACE.md`.
