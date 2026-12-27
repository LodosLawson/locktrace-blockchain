# CLAUDE.md — LockTrace (BlockChainT) Instructions for Claude

Before making edits, running commands, or deploying to the VPS, read:
1. **[AGENTS.md](AGENTS.md)** — Core synchronization, UI v2, CSP, and consensus rules.
2. **[docs/AGENT_OPERATIONS_PLAYBOOK.md](docs/AGENT_OPERATIONS_PLAYBOOK.md)** — Complete step-by-step workflow for offline manifest signing, test verification, VPS SSH/deployment (`python scripts/fast_deploy.py` & `python scripts/remote_ssh.py`), and **Beyin** (`C:\Users\mehem\Beyin`) handoff.

## Quick Essentials
- **Code & UI Language:** All code, comments, UI labels, and commit messages in **English** (chat replies in the user's language, usually Turkish).
- **Zero Secrets in Git / Beyin:** Never read/echo/commit secret values from `.env`, `.keys/vps.key`, or `%USERPROFILE%\.locktrace\release_signing_key.json`.
- **Test Gate:** Always run `python -m unittest discover -s tests -p "test_*.py"` (all 341 Python tests must pass) and `python scripts/sync_csp.py --check` before pushing or deploying.
- **UI v2 Cache Bust & Tamper Lock:** Any edit in `uiv2/` requires bumping `?v=<N>` in `uiv2/index.html` and `CACHE_NAME` in `uiv2/sw.js`, re-signing `uiv2/integrity.json` via `sign_frontend.py` (live `/uiv2/` enforces a fail-closed 403 tamper lock), with zero inline JS/event attributes.
- **Deploy & Manifest Parity:** Deploy via `python scripts/fast_deploy.py`, then commit & push the re-signed `*integrity.json` files (4 Classic/node manifests + `uiv2/integrity.json` if changed) so `origin/master` matches live `https://locktrace.space` (`chain_valid: true`, `frontend_verified: true`, `uiv2_verified: true`).
