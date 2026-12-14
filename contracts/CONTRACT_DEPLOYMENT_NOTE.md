# Wrapped BlocTag (wBCT) — Contract Deployment & Parity Note

## 1. Live Immutable Mainnet Contract (`contracts/WrappedBlocTag.sol`)

- **Network:** Base Mainnet (Chain ID: `8453`)
- **Contract Address:** `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`
- **Immutability:** This contract is **deployed and immutable** on Base Mainnet. It cannot be upgraded in place.
- **Source Parity:** [`contracts/WrappedBlocTag.sol`](./WrappedBlocTag.sol) is kept **100% identical** to the verified live source code on BaseScan / Sourcify so that repository audits and explorers always match the deployed bytecode.
- **Current Capabilities on Live Contract:**
  - Unstoppable ERC-20 transfers (`0%` tax, no blacklist, no transfer/burn pause).
  - Native M-of-N Multi-Relayer Quorum support via `setBridgeRelayer(address, bool)` and `setRequiredApprovals(uint256)`.
  - **Planned Operational Roadmap (No Redeploy Required):** Additional independent relayer wallets (`relayer2`, `relayer3`) will be added in the future via `setBridgeRelayer(relayer2, true)`, `setBridgeRelayer(relayer3, true)`, and `setRequiredApprovals(2)` from the contract owner wallet (`0x59699ae96c27164dd4f5c048c84d41662fce8620`) to upgrade the live bridge from 1-of-1 to **2-of-3** multi-relayer signing. This prevents any single compromised key from minting while preserving 100% unstoppable user transfers and burns.

---

## 2. Hardened V2 Draft (`contracts/WrappedBlocTagV2.sol`) — NOT Deployed

- **Status:** **Draft / Reference Only — NOT deployed on Mainnet.**
- **Purpose:** Captures the audit-hardened contract design for a potential future migration if the project ever decides to migrate liquidity to a new token contract.
- **Additional Protections in V2:**
  1. Constructor requires at least 2 distinct relayers and `requiredApprovals >= 2`.
  2. On-chain `maxMintPerTx` (`5,000 wBCT`) and `dailyMintLimit` (`50,000 wBCT`) with a 24-hour timelock (`proposeMintLimits` / `executeMintLimits`) for limit increases.
  3. Guardian mint-only circuit breaker (`pauseMint()` / `unpauseMint()`) that never blocks `transfer()` or `burnToBridge()`.
  4. `relayerEpoch` vote invalidation (D10 fix) so a revoked relayer's historical attestations cannot resurrect if re-added later.
