import hashlib
import json
import os
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch, MagicMock

from core.bridge import (
    BridgeManager,
    BURNED_TO_BRIDGE_TOPIC,
    WBCT_OFFICIAL_CONTRACT,
    decode_burn_log_entry,
)
from core.bridge_relayer import BridgeRelayer
from core.wallet import Wallet
import node_runner as nr
from scripts.wbct_market_maker import (
    BasketImpactEngine,
    CONFIG as MM_CONFIG,
    compute_wbct_price_from_sqrt_price_x96,
)


def _encode_burn_log_data(amount_wei: int, recipient: str) -> str:
    recip_bytes = recipient.encode("utf-8")
    pad_len = ((len(recip_bytes) + 31) // 32) * 32
    padded = recip_bytes.ljust(pad_len, b"\x00")
    data = (
        amount_wei.to_bytes(32, "big")
        + (64).to_bytes(32, "big")
        + len(recip_bytes).to_bytes(32, "big")
        + padded
    )
    return "0x" + data.hex()


class TestV227ResilienceAndParity(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db_path = os.path.join(self.tmpdir.name, "bridge.db")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_bridge_multi_burn_tx_hash_and_log_index_uniqueness(self):
        """v2.27.0: Same tx_hash_evm with distinct evm_log_index succeeds; same (tx_hash_evm, log_index) deduplicates."""
        bm = BridgeManager(db_path=self.db_path)
        w1 = Wallet()
        w2 = Wallet()
        evm_tx = "0x" + "ab" * 32
        evm_sender = "0x" + "11" * 20

        r0 = bm.create_bridge_order(
            direction="EVM_TO_L1", bct_address=w1.address, evm_address=evm_sender,
            amount_bct=15.0, tx_hash_evm=evm_tx, allow_verified_burn_override=True, evm_log_index=0,
        )
        self.assertTrue(r0["success"])

        # Second burn in same multicall tx with log_index=3 must create a distinct order
        r3 = bm.create_bridge_order(
            direction="EVM_TO_L1", bct_address=w2.address, evm_address=evm_sender,
            amount_bct=20.0, tx_hash_evm=evm_tx, allow_verified_burn_override=True, evm_log_index=3,
        )
        self.assertTrue(r3["success"])
        self.assertNotEqual(r0["data"]["bridge_id"], r3["data"]["bridge_id"])

        # Replaying same (evm_tx, log_index=0) for different wallet must fail
        r_dup = bm.create_bridge_order(
            direction="EVM_TO_L1", bct_address=w2.address, evm_address=evm_sender,
            amount_bct=15.0, tx_hash_evm=evm_tx, allow_verified_burn_override=True, evm_log_index=0,
        )
        self.assertFalse(r_dup["success"])

    def test_relayer_exponential_backoff_and_minting_state(self):
        """v2.27.0: _schedule_backoff increments retry_count & delays next_retry_at; _mark_minting persists tx_hash_evm."""
        bm = BridgeManager(db_path=self.db_path)
        w = Wallet()
        res = bm.create_bridge_order(
            direction="L1_TO_EVM", bct_address=w.address, evm_address="0x" + "22" * 20,
            amount_bct=20.0, tx_hash_l1="cc" * 32,
        )
        bid = res["data"]["bridge_id"]

        relayer = BridgeRelayer(db_path=self.db_path, key_path="", chain_db_path=self.db_path)
        relayer._mark_minting(bid, "0x" + "dd" * 32)

        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT status, tx_hash_evm FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone()
        self.assertEqual(row[0], "MINTING")
        self.assertEqual(row[1], "0x" + "dd" * 32)

        relayer._reset_minting_to_locked(bid, "reverted")
        relayer._schedule_backoff(bid, "rpc timeout")
        row2 = conn.execute("SELECT status, retry_count, next_retry_at FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone()
        conn.close()
        self.assertEqual(row2[0], "LOCKED")
        self.assertEqual(row2[1], 1)
        self.assertGreater(row2[2], time.time() + 10)

    def test_relayer_autonomous_base_burn_scanner_enqueues_multicall(self):
        """v2.27.0: scan_and_enqueue_base_burns decodes eth_getLogs and persists scanner cursor."""
        bm = BridgeManager(db_path=self.db_path)
        w1 = Wallet()
        w2 = Wallet()
        tx_hash = "0x" + "ee" * 32
        logs = [
            {
                "address": WBCT_OFFICIAL_CONTRACT,
                "topics": [BURNED_TO_BRIDGE_TOPIC, "0x" + "00" * 12 + "33" * 20],
                "data": _encode_burn_log_data(15 * 10**18, w1.address),
                "transactionHash": tx_hash,
                "logIndex": "0x0",
                "blockNumber": "0x1000",
                "blockHash": "0x" + "aa" * 32,
            },
            {
                "address": WBCT_OFFICIAL_CONTRACT,
                "topics": [BURNED_TO_BRIDGE_TOPIC, "0x" + "00" * 12 + "33" * 20],
                "data": _encode_burn_log_data(25 * 10**18, w2.address),
                "transactionHash": tx_hash,
                "logIndex": "0x2",
                "blockNumber": "0x1000",
                "blockHash": "0x" + "aa" * 32,
            },
        ]
        ev0 = decode_burn_log_entry(logs[0])
        self.assertEqual(ev0["log_index"], 0)
        self.assertEqual(ev0["amount_bct"], 15.0)
        self.assertEqual(ev0["recipient"], w1.address)

        relayer = BridgeRelayer(db_path=self.db_path, key_path="", chain_db_path=self.db_path)

        def fake_rpc(payload, primary_rpc="", timeout=10):
            if payload.get("method") == "eth_blockNumber":
                return {"result": hex(5000)}
            if payload.get("method") == "eth_getLogs":
                return {"result": logs}
            return None

        with patch("core.bridge._call_base_rpc", side_effect=fake_rpc):
            count = relayer.scan_and_enqueue_base_burns(max_blocks_per_cycle=2000)

        self.assertEqual(count, 2)
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT bct_address, evm_log_index, amount_bct FROM bridge_transactions ORDER BY evm_log_index ASC").fetchall()
        cursor_row = conn.execute("SELECT last_scanned_block FROM bridge_scanner_state WHERE chain = 'base'").fetchone()
        conn.close()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][1], 0)
        self.assertEqual(rows[1][1], 2)
        self.assertEqual(cursor_row[0], 5000 - 12)

    def test_market_maker_slot0_price_and_persistent_state(self):
        """v2.27.0: Uniswap V4 slot0 sqrtPriceX96 -> USD price math & BasketImpactEngine state persistence."""
        # If 1 wBCT = $0.001 -> raw_wbct/raw_usdc = 10^15 -> sqrt(10^15) * 2^96
        import math
        sqrt_price_x96 = int(math.sqrt(10**15) * (1 << 96))
        price = compute_wbct_price_from_sqrt_price_x96(sqrt_price_x96)
        self.assertIsNotNone(price)
        self.assertAlmostEqual(price, 0.001, places=5)

        state_file = os.path.join(self.tmpdir.name, "mm_state.json")
        eng1 = BasketImpactEngine(MM_CONFIG, wallet_count=2, state_file=state_file)
        eng1.evaluate_market({"BTC": 90000.0, "ETH": 3000.0, "XRP": 2.0}, current_time=1000.0)
        eng1.commit_slice({"action": "BUY", "signed_impact": 1.25})
        self.assertTrue(os.path.exists(state_file))

        eng2 = BasketImpactEngine(MM_CONFIG, wallet_count=2, state_file=state_file)
        self.assertEqual(eng2.initial_prices, {"BTC": 90000.0, "ETH": 3000.0, "XRP": 2.0})
        self.assertAlmostEqual(eng2.cumulative_executed_pct, 1.25, places=6)
        self.assertEqual(eng2.last_direction, "BUY")

    def test_node_runner_snapshot_baseline_replay_and_reorg_recovery(self):
        """v2.27.0: Snapshot baseline replay avoids double-counting; reorg_to_common_ancestor prunes orphaned tip."""
        node = nr.LockTraceNode(data_dir=self.tmpdir.name, enable_web=False, sync_mode="full")
        w_alice = Wallet()
        w_bob = Wallet()

        # Simulate verified snapshot baseline at height 100 (inclusive!)
        node.snapshot_height = 100
        node.snapshot_balances = {w_alice.address: nr._to_units(50.0)}
        node.snapshot_nonces = {w_alice.address: 4}
        # Block 100 (inclusive in snapshot, MUST NOT be replayed) & Block 101 (post-snapshot, MUST be replayed)
        node.chain_by_index = {
            99: {
                "index": 99, "hash": "aa" * 32,
                "transactions": [{"sender": w_alice.address, "receiver": w_bob.address, "amount": 10.0, "fee": 0.1, "tx_type": "transfer"}],
            },
            100: {
                "index": 100, "hash": "bb" * 32,
                "transactions": [{"sender": w_alice.address, "receiver": w_bob.address, "amount": 8.0, "fee": 0.08, "tx_type": "transfer"}],
            },
            101: {
                "index": 101, "hash": "ff" * 32,
                "transactions": [{"sender": w_alice.address, "receiver": w_bob.address, "amount": 5.0, "fee": 0.05, "tx_type": "transfer"}],
            },
            102: {"index": 102, "hash": "ee" * 32, "transactions": []},
        }
        bal, nonce, exists = node.local_calc_balance_and_nonce(w_alice.address)
        self.assertTrue(exists)
        self.assertAlmostEqual(bal, 45.0, places=6)
        self.assertEqual(nonce, 5)

        # Simulate fork at block #101 (remote canonical agrees on #99 and #100, differs on #101/#102)
        def fake_request(path, **kwargs):
            return {
                "success": True,
                "data": {
                    "blocks": [
                        {"index": 99, "hash": "aa" * 32},
                        {"index": 100, "hash": "bb" * 32},
                        {"index": 101, "hash": "11" * 32},
                        {"index": 102, "hash": "22" * 32},
                    ]
                },
            }

        with patch.object(node, "request", side_effect=fake_request):
            rolled = node.reorg_to_common_ancestor(max_rollback=10)
        self.assertTrue(rolled)
        self.assertIn(100, node.chain_by_index)
        self.assertNotIn(101, node.chain_by_index)
        self.assertNotIn(102, node.chain_by_index)
        self.assertEqual(node.local_height, 101)

    def test_node_runner_integrity_rejects_untrusted_authority_or_bad_sig(self):
        """v2.27.0: verify_own_integrity rejects forged authority key or invalid ECDSA signature."""
        node = nr.LockTraceNode(data_dir=self.tmpdir.name, enable_web=False)
        w_fake = Wallet()
        ok1, msg1 = node.verify_own_integrity(manifest={
            "version": "2.27.0",
            "authority_public_key": w_fake.get_public_key_hex(),
            "node_runner_sha256": "0" * 64,
            "signature": w_fake.sign("LOCKTRACE_NODE_RELEASE:2.27.0:" + "0" * 64),
        })
        self.assertFalse(ok1)
        self.assertIn("authority", msg1.lower())

        ok2, msg2 = node.verify_own_integrity(manifest={
            "version": nr.VERSION,
            "authority_public_key": (
                "5e3686d4e64119cc049dd966e57150a04db4160a335610c8740748ba618c0023"
                "21a5882ed90bfd5597bc144a7c4926369aec9b89070d3d337819d6626c67a150"
            ),
            "node_runner_sha256": "0" * 64,
            "signature": "11" * 64,
        })
        self.assertFalse(ok2)
        self.assertIn("signature", msg2.lower())

    def test_v2271_audit_fixes_multiburn_unlock_ping_auth_and_bns_offer_guards(self):
        """v2.27.1: Multi-burn execute_bridge_unlock(evm_log_index), /nodes/ping forged auth rejection, and BNS accept/cancel guards."""
        from core.blockchain import Blockchain, Transaction
        import server as srv

        bc = Blockchain(data_dir=self.tmpdir.name)
        w1 = Wallet()
        w2 = Wallet()
        w_attacker = Wallet()

        # Fund BRIDGE_VAULT via a sealed block so execute_bridge_unlock sees vault reserve
        from core.bridge import BRIDGE_VAULT_ADDRESS
        from core.blockchain import TREASURY_ADDRESS
        bc.pending_transactions.append(
            Transaction(sender=TREASURY_ADDRESS, receiver=BRIDGE_VAULT_ADDRESS, amount=100.0, fee=0.0, tx_type="welcome_bonus")
        )
        bc._mine_block()
        bc._save_state()

        evm_tx = "0x" + "55" * 32
        ok0, msg0, _ = bc.execute_bridge_unlock(w1.address, 15.0, evm_tx, evm_log_index=0)
        self.assertTrue(ok0, msg0)
        # Second burn in same multicall tx with log_index=2 must succeed
        ok2, msg2, _ = bc.execute_bridge_unlock(w2.address, 20.0, evm_tx, evm_log_index=2)
        self.assertTrue(ok2, msg2)
        # Replaying log_index=0 must fail (already processed or pending in mempool)
        ok0_dup, msg_dup, _ = bc.execute_bridge_unlock(w1.address, 15.0, evm_tx, evm_log_index=0)
        self.assertFalse(ok0_dup)
        self.assertTrue("already" in msg_dup.lower() or "pending" in msg_dup.lower(), msg_dup)

        # /nodes/ping with unknown node_id + forged dummy pubkey/sig must be rejected with 403
        client = srv.app.test_client()
        resp = client.post("/api/v1/nodes/ping", json={
            "node_id": "forged-ghost-node-999",
            "public_key": w_attacker.get_public_key_hex(),
            "signature": "00" * 64,
            "timestamp": str(int(time.time())),
        })
        self.assertEqual(resp.status_code, 403)

        # BNS _apply_tx_to_bns_maps: non-owner accept_offer & empty-owner set_price must be ignored
        bns_rec, bns_rev = {}, {}
        Blockchain._apply_tx_to_bns_maps(
            1, "confirmed",
            Transaction(sender=w1.address, receiver="BCT_TREASURY", amount=5.0, tx_type="bns_register",
                        extra_data={"name": "bob.bct", "owner": w1.address, "cost": 5.0}),
            bns_rec, bns_rev,
        )
        Blockchain._apply_tx_to_bns_maps(
            2, "confirmed",
            Transaction(sender=w_attacker.address, receiver="BCT_TREASURY", amount=0.0, tx_type="bns_set_price",
                        extra_data={"name": "bob.bct", "owner": "", "price": 1.0}),
            bns_rec, bns_rev,
        )
        self.assertEqual(bns_rec["bob.bct"]["sale_price"], 0.0)

        Blockchain._apply_tx_to_bns_maps(
            3, "confirmed",
            Transaction(sender=w_attacker.address, receiver=w_attacker.address, amount=1.0, tx_type="bns_accept_offer",
                        extra_data={"name": "bob.bct", "offer_id": "fake", "bidder": w_attacker.address, "seller": w_attacker.address, "amount": 1.0}),
            bns_rec, bns_rev,
        )
        self.assertEqual(bns_rec["bob.bct"]["owner"], w1.address)

    def test_multi_wallet_switcher_security_and_mode_parity(self):
        """v2.27.0: 10-wallet encrypted switcher enforces cap, wipes sessionUnlockedKeys on switch, avoids XSS, and covers Web/Pro/Simple."""
        with open("frontend/index.html", "r", encoding="utf-8") as f:
            idx_src = f.read()
        with open("frontend/simple-mode/simple-mode.js", "r", encoding="utf-8") as f:
            sm_src = f.read()
        with open("frontend/simple-mode/simple-mode.css", "r", encoding="utf-8") as f:
            sm_css = f.read()

        # 1. Cap = 10 & encrypted storage via sanitizeForStorage
        self.assertIn("const MAX_SAVED_WALLETS = 10;", idx_src)
        self.assertIn("const WALLETS_VAULT_KEY = 'locktrace_saved_wallets_v1';", idx_src)
        self.assertIn("if (list.length >= MAX_SAVED_WALLETS)", idx_src)
        self.assertIn("sanitizeForStorage(acc)", idx_src)

        # 2. Session & key hygiene on wallet switch
        self.assertIn("sessionUnlockedKeys = null;", idx_src)
        self.assertIn("_clearSensitiveKeyDisplayDOM();", idx_src)
        self.assertIn("if (hydrated.vaultEncrypted)", idx_src)

        # 3. Safe DOM construction (textContent, no raw handle innerHTML injection in switcher rows)
        self.assertIn("titleSpan.textContent = title;", idx_src)
        self.assertIn("subSpan.textContent = `${shortAddr(w.address)} · ${balStr}`;", idx_src)

        # 4. Long-press (480ms) + right-click delegation + Web/Pro/Simple triggers
        self.assertIn("initWalletSwitcherLongPress", idx_src)
        self.assertIn('data-wallet-switcher-trigger="true"', idx_src)
        self.assertIn('id="wallet-switcher-modal"', idx_src)
        self.assertIn('data-wallet-switcher-trigger="true"', sm_src)
        self.assertIn("BlocTagSimpleMode.onWalletSwitched = function", sm_src)
        self.assertIn("window.openWalletSwitcherModal", sm_src)
        self.assertIn("#wallet-switcher-modal", sm_css)
        self.assertIn("-webkit-touch-callout: none", sm_css)

    def test_v2272_relayer_reconciles_attested_orders_to_completed(self):
        """v2.27.2: _reconcile_attested_orders flips ATTESTED orders to COMPLETED & clears error_message once Base processedL1Transactions is True."""
        bm = BridgeManager(db_path=self.db_path)
        w = Wallet()
        res = bm.create_bridge_order(
            direction="L1_TO_EVM", bct_address=w.address, evm_address="0x" + "44" * 20,
            amount_bct=25.0, tx_hash_l1="ab" * 32,
        )
        bid = res["data"]["bridge_id"]
        relayer = BridgeRelayer(db_path=self.db_path, key_path="", chain_db_path=self.db_path)
        relayer._mark_minting(bid, "0x" + "99" * 32)
        relayer._set_status(bid, "ATTESTED", "Attested by relayer; awaiting M-of-N quorum completion.")

        fake_contract = MagicMock()
        fake_contract.functions.processedL1Transactions.return_value.call.return_value = True
        relayer.w3 = MagicMock()
        relayer.contract = fake_contract

        count = relayer._reconcile_attested_orders()
        self.assertEqual(count, 1)
        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT status, tx_hash_evm, error_message FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone()
        conn.close()
        self.assertEqual(row[0], "COMPLETED")
        self.assertEqual(row[1], "0x" + "99" * 32)
        self.assertIsNone(row[2])


if __name__ == "__main__":
    unittest.main()
