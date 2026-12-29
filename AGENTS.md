# LockTrace Blockchain — Multi-Agent Guidelines & Operations Rules

> **Mandatory Reading for All Agents (Antigravity, Claude Code, GPT / Codex, Cursor):**
> Full operational details, VPS SSH/deploy commands, offline signing, and consensus red-lines are documented in **[docs/AGENT_OPERATIONS_PLAYBOOK.md](docs/AGENT_OPERATIONS_PLAYBOOK.md)**. Follow these rules on every task so multi-agent work stays 100% consistent and never breaks production.

## 1. Repository & Live Infrastructure
- **Repository**: `LodosLawson/locktrace-blockchain` (default branch: `master`)
- **Live Mainnet**: `https://locktrace.space` (Classic Pro/Simple) & `https://locktrace.space/uiv2/` (UI v2 Recommended PWA)
- **Protocol Version SSOT**: `Config.PROTOCOL_VERSION` in `config.py` (currently `2.39.4`)
- **VPS Host**: `ubuntu@129.151.205.219` (`/opt/blockchaint`, `blockchaint.service`, `blockchaint-relayer.service`, `nginx`; photo check in `/opt/photo-ai`, `photo-ai.service`)
  - Local SSH key (gitignored): `.keys/vps.key` + `.keys/known_hosts` (`StrictHostKeyChecking=yes` ONLY)
  - Offline Release Signing Key (outside repo): `%USERPROFILE%\.locktrace\release_signing_key.json` (never upload to VPS or commit)
  - Read-only VPS commands/logs: `python scripts/remote_ssh.py "<cmd>"`
- **Beyin (Second Brain)**: `C:\Python315\python.exe C:\Users\mehem\Beyin\beyin.py` (Vault: `C:\Users\mehem\Beyin`, Project: `BlockChainT`)
- **Stitch MCP Design Project**: `Modern Crypto Wallet App` (`projects/3922358138058284555`)

## 2. Mandatory Multi-Agent Workflow (Do Not Skip)

1. **Language & Data Discipline:**
   - Keep **all code, comments, UI text, API strings, and commit messages in English** (reply to the user in chat in their requested language, usually Turkish).
   - **No Mock/Sample Data:** Never include Stitch placeholder data (`Kullanıcı 1`, `vitalik_eth`, fake followers/balances). Always wire real on-chain API data with clean empty states.
   - **Never Leak Secrets:** Never print, commit, zip, or write contents of `.env`, `.keys/vps.key`, or `release_signing_key.json`.

2. **Frontend, CSP & UI v2 Rules:**
   - **Zero Inline Handlers (`script-src-attr 'none'`):** Never add `onclick=`, `onload=`, `onerror=`, `onsubmit=`, or inline `<script>` in `uiv2/`.
   - **Classic/Simple Sync:** After editing `frontend/*`, sync to `templates/*` (`python -c "import scripts.fast_deploy as fd; fd.sync_local_templates()"`), run `python scripts/sync_csp.py`, and sign manifests (`python scripts/sign_frontend.py --version <PROTOCOL_VERSION> --key-file "$env:USERPROFILE\.locktrace\release_signing_key.json"`). Keep `/uiv2/` excluded from root `frontend/sw.js`.
   - **UI v2 Cache Busting & Tamper Lock:** Whenever editing `uiv2/*`, increment `?v=<N>` on CSS/JS assets in `uiv2/index.html` AND `CACHE_NAME = 'locktrace-uiv2-shell-v<N>'` in `uiv2/sw.js`, and re-sign `uiv2/integrity.json` via `sign_frontend.py` (live `/uiv2/` enforces a fail-closed HTTP 403 tamper lock). Keep `.v2-bottom-nav` as `position: fixed; bottom: 0` with `interactive-widget=overlays-content` (never `100dvh` flex-shell on mobile).

3. **Consensus, Bridge & Contract Red-Lines:**
   - **`core/blockchain.py` ↔ `node_runner.py` Parity:** Keep transaction validation, signature payload binding (`_verify_signed_payload_binding`), intra-block credits (`A→B`, `B→C`), and fee rules 100% identical, and verify `chain_valid: true` against live MainNet blocks before deploying.
   - **Immutable Base wBCT Contract:** Never edit `contracts/WrappedBlocTag.sol` (must match live BaseScan `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`). Future drafts go in `contracts/WrappedBlocTagV2.sol` — never add global transfer/burn pause or blacklists.
   - **Version Bumps:** Update `config.py`, `node_runner.py`, `package.json`, `crates/locktrace_core/Cargo.toml`, `crates/locktrace_core/pyproject.toml`, `crates/locktrace_core/src/lib.rs` (`__version__`), `README.md`, `docs/WHITEPAPER.md`, `frontend/docs/WHITEPAPER.md`, and `docs/LOCKTRACE_NOTION_WORKSPACE.md`, then verify parity with `python scripts/sync_docs.py` (verify-only).

4. **Test, Push, Deploy & Sync Manifests (`Repo == Production`):**
   - Run the full unit test suite before pushing: `python -m unittest discover -s tests -p "test_*.py"` (all 341 Python tests must pass) and `python scripts/sync_csp.py --check`.
   - Commit tracked changes with semantic commit messages (do not commit untracked `assets/` or `.env*`) and push to `origin master`.
   - Deploy live via `python scripts/fast_deploy.py`.
   - **Post-Deploy Sync:** Because `fast_deploy.py` re-signs `frontend/integrity.json`, `templates/integrity.json`, `frontend/node_integrity.json`, and `templates/node_integrity.json` with a fresh timestamp (and `sign_frontend.py` also signs `uiv2/integrity.json`), commit and push those manifest files immediately after deploy so Git `master` equals live production byte-for-byte.
   - Verify `https://locktrace.space/api/v1/health` (`chain_valid: true`, `frontend_verified: true`) and log your summary/receipt in **Beyin** (`BlockChainT` project).
