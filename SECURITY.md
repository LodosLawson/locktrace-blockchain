# Security Policy — LockTrace Blockchain (BCT)

## Supported Versions

The following versions of LockTrace are actively supported with security patches and consensus updates:

| Version | Supported          | Status |
| ------- | ------------------ | ------ |
| 2.40.x | :white_check_mark: | **Current Release (`2.40.0`)** (standalone node observer/attestation hardening, UI v2 v84 desktop fullscreen wallet, on-chain photos, 80% creator royalties, `/uiv2/` tamper lock, `validator_slash` parity, parallel Base RPC quorum, offline QR & lazy SRI `ethers`) |
| < 2.39.0 | :x: | Upgrade required: older nodes reject blocks that follow the new fee and photo rules |

## Security Architecture & Core Guarantees

1. **Zero-Custodial Security Model:**
   - Private keys and 12-word BIP-39 recovery phrases are strictly generated and stored on the user's client device.
   - Server endpoints `/api/v1/wallet/create` and `/api/v1/wallet/import` unconditionally reject private keys or recovery phrases over the network.
   - Client device storage is encrypted using per-encryption random 16-byte IVs with CSPRNG (`window.crypto.getRandomValues`) and user-configured AES-256-GCM PIN Vaults.

2. **Consensus & PoW Integrity:**
   - Proof-of-Work headers enforce strict timestamp monotonicity (`cur_ts > prev_ts`) and future drift bounds (`cur_ts <= now + 120s`).
   - Constant-time SECP256k1 signature verification with BIP-62/146 Low-S enforcement (`s <= N/2`) in Rust Native Core and OpenSSL fallback.
   - Immunity to CVE-2012-2459 duplicate transaction Merkle tree collision attacks.

3. **Cross-Chain Bridge Defense:**
   - Base L2 `WrappedBlocTag` ERC-20 (`0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`) is an immutable, verified contract governed by a 2-of-3 Gnosis Safe owner (`0x59699Ae96C27164dd4f5c048c84d41662FcE8620`) with M-of-N multi-relayer mint approval support (`setBridgeRelayer`, `setRequiredApprovals`; currently operating 1-of-1 with 2-of-3 migration planned).
   - Off-chain relayer circuit breakers (`core/bridge_relayer.py`, with per-tx also enforced in `core/bridge.py`) enforce `maxMintPerTx` (5,000 BCT) and `dailyMintLimit` (50,000 BCT) alongside multi-RPC burn quorum verification (`>= 2` independent Base RPCs), fail-closed Base `"safe"` finality head checks, V3+ on-chain `evm_address` binding, and isolated `/etc/locktrace-relayer/relayer.env` key storage. Live `WrappedBlocTag.sol` has no on-chain mint cap (on-chain caps are drafted in `contracts/WrappedBlocTagV2.sol`).
   - Proof-of-Reserve validation requires at least 12 EVM confirmations on Base Mainnet and 3-block confirmation depth on Layer-1 to defend against chain reorgs.
   - Staking unstake requests enforce a 24-hour (`86400s`) unbonding period before principal release to prevent post-slash stake withdrawal.

4. **P2P Network & SSRF Defenses:**
   - P2P gossip peer endpoints are strictly validated against SSRF attacks; private, loopback, link-local, and multicast IP ranges are blocked, and HTTP 3xx redirects are rejected.

## Reporting a Vulnerability

The LockTrace team takes the security of the decentralized Layer-1 blockchain, cross-chain bridge, and non-custodial wallet infrastructure seriously.

If you believe you have discovered a vulnerability, architectural exploit, or consensus discrepancy:

1. **Do NOT open a public GitHub issue.**
2. Send an encrypted email or detailed report directly to:
   - **Primary Security Contact:** [`locktracetoken+space@gmail.com`](mailto:locktracetoken+space@gmail.com)
   - **GitHub Security Advisories:** [Submit a Private Advisory](https://github.com/LodosLawson/locktrace-blockchain/security/advisories/new)

### What to Include
* Detailed description of the vulnerability and attack vector (e.g. Consensus, Bridge, Cryptography, P2P, Web UI).
* Step-by-step reproduction instructions or test case scenario.
* Potential impact and proposed remediation, if available.

### Response Timeline
* **Initial Acknowledgement:** Within 24 hours.
* **Triage & Assessment:** Within 48 hours.
* **Remediation & Patch Deployment:** Critical vulnerabilities are hotfixed and deployed to mainnet nodes via emergency consensus updates.
