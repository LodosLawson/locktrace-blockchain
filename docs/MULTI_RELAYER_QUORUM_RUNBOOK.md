# LockTrace Multi-Relayer M-of-N Quorum Upgrade Runbook

## Current Base Mainnet Contract State (`WrappedBlocTag.sol`)
- **Contract Address:** `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28` (Base Mainnet, Chain ID `8453`)
- **Governance Owner:** 2-of-3 Gnosis Safe Multisig (`0x59699Ae96C27164dd4f5c048c84d41662FcE8620`)
- **Primary Relayer #1:** `0x66eDD7782830b5f95d2c8EbDcdfF266646eA4ED3` (isolated on VPS under Linux user `bct-relayer`, key in `/etc/locktrace-relayer/relayer_wallet.json` mode `0600`)
- **Current Quorum:** `requiredApprovals() == 1`, `activeRelayerCount() == 1` (`1-of-1`)

> **Why upgrade to `2-of-2` (or `2-of-3`)?**
> `WrappedBlocTag.sol` natively enforces M-of-N multi-relayer attestation (`requiredApprovals`). Once `requiredApprovals >= 2` with independent relayer hosts, compromising the primary VPS alone **cannot mint any wBCT** on Base Mainnet.

---

## Step 1: Provision Independent Relayer #2 (Separate Host / Cloud Account)
1. Provision a separate lightweight VM (different provider/account from primary VPS).
2. Generate a fresh EVM keypair offline and save to `/etc/locktrace-relayer/relayer_wallet.json` (`chmod 600`, owned by `bct-relayer:bct-relayer`).
3. Fund Relayer #2's Base Mainnet address with `~0.002 ETH` (~$5) for Base L2 gas.
4. Run `core/bridge_relayer.py` on Host #2 pointing to the public LockTrace L1 API/sync DB. Because `core/bridge_relayer.py` checks `hasRelayerApproved(payloadHash, self.account.address)` and `processedL1Transactions(clean_l1_hash)` before broadcasting, multiple independent relayers coordinate deterministically without wasting gas.

---

## Step 2: Execute 2-of-3 Gnosis Safe Governance Transactions
Open [Safe{Wallet} on Base](https://app.safe.global/) for `0x59699Ae96C27164dd4f5c048c84d41662FcE8620`, open **Transaction Builder**, paste the `WrappedBlocTag` address `0xCa6152Ae0E785F90ED65cd706B386E5B83D0EB28`, and batch these two calls:

1. **Authorize Relayer #2:**
   - Function: `setBridgeRelayer(address relayer, bool authorized)`
   - `relayer`: `<RELAYER_2_EVM_ADDRESS>`
   - `authorized`: `true`
2. **Enable 2-of-2 Quorum:**
   - Function: `setRequiredApprovals(uint256 newRequiredApprovals)`
   - `newRequiredApprovals`: `2`

Collect 2-of-3 Safe hardware/wallet signatures and execute on Base Mainnet.

---

## Step 3: Verify On-Chain & API Telemetry
1. Query `GET https://locktrace.space/api/v1/bridge/relayer` and confirm:
   - `"quorum_required": 2`
   - `"active_relayer_count": 2`
   - `"quorum_mode": "2-of-2"`
2. Execute a small test bridge (`15 BCT` L1 → Base):
   - Relayer #1 calls `mintFromBridge(...)` -> emits `BridgeMintAttested(..., approvals=1, required=2)` (status `ATTESTED`).
   - Relayer #2 calls `mintFromBridge(...)` -> reaches quorum `2/2`, mints `wBCT`, marks `processedL1Transactions == true`, and reconciles order to `COMPLETED`.
