import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from core.blockchain import (
    Blockchain,
    Transaction,
    TREASURY_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    _to_units,
)
from core.bridge_relayer import BridgeRelayer
from core.storage import SQLiteStorage
from core.wallet import Wallet
import server


class TestV239_3Optimizations(unittest.TestCase):
    def test_v3_validator_slash_stateful_validation(self):
        bc = Blockchain.__new__(Blockchain)
        validator = Wallet()
        stake_u = _to_units(1000.0)

        def _make_state():
            return {
                "units": {
                    VALIDATOR_STAKE_VAULT_ADDRESS: stake_u,
                    TREASURY_ADDRESS: 0,
                },
                "nonces": {},
                "counts": {},
                "used_sigs": set(),
                "rewarded": set(),
                "burned": set(),
                "closed": set(),
                "bns": {},
                "bns_rev": {},
                "post_owner": {},
                "room_creator": {},
                "stakes": {validator.address: stake_u},
                "slashed": set(),
                "partial": False,
            }

        # Valid slash within validator's staked balance
        st_ok = _make_state()
        slash_tx = Transaction(
            sender=VALIDATOR_STAKE_VAULT_ADDRESS,
            receiver=TREASURY_ADDRESS,
            amount=1000.0,
            fee=0.0,
            tx_type="validator_slash",
            extra_data={"slashed_validator": validator.address},
        )
        blk_ok = SimpleNamespace(index=5000, timestamp=1700000000.0, transactions=[slash_tx])
        ok, err = bc._apply_block_to_v3_validation_state(blk_ok, st_ok, enforce=True)
        self.assertTrue(ok, f"Expected valid validator_slash to pass, got: {err}")
        self.assertIn(validator.address, st_ok["slashed"])
        self.assertEqual(st_ok["stakes"][validator.address], 0)

        # Over-slash exceeding validator's staked balance must be rejected cleanly (no NameError on tx_amt_u)
        st_over = _make_state()
        over_tx = Transaction(
            sender=VALIDATOR_STAKE_VAULT_ADDRESS,
            receiver=TREASURY_ADDRESS,
            amount=1500.0,
            fee=0.0,
            tx_type="validator_slash",
            extra_data={"slashed_validator": validator.address},
        )
        blk_over = SimpleNamespace(index=5001, timestamp=1700000001.0, transactions=[over_tx])
        ok_over, err_over = bc._apply_block_to_v3_validation_state(blk_over, st_over, enforce=True)
        self.assertFalse(ok_over)
        self.assertIn("validator_slash", err_over)

    def test_bridge_relayer_conn_wal_and_mint_timeout_keeps_minting(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "bridge.db")
            relayer = BridgeRelayer.__new__(BridgeRelayer)
            relayer.db_path = db_path

            with relayer._get_conn(write=False) as conn:
                jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
                bt = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
                self.assertEqual(str(jm).lower(), "wal")
                self.assertEqual(int(bt), 15000)

            # Set up minimal mocked Web3 + contract + account for _mint_on_base timeout test
            relayer.account = MagicMock()
            relayer.account.address = "0x1111111111111111111111111111111111111111"
            signed_tx = SimpleNamespace(hash=bytes.fromhex("ab" * 32), raw_transaction=b"\x01\x02")
            relayer.account.sign_transaction.return_value = signed_tx

            fn_mock = MagicMock()
            fn_mock.estimate_gas.return_value = 100_000
            fn_mock.build_transaction.return_value = {"nonce": 1}

            contract_mock = MagicMock()
            contract_mock.functions.processedL1Transactions.return_value.call.return_value = False
            contract_mock.functions.hasRelayerApproved.return_value.call.return_value = False
            contract_mock.functions.mintFromBridge.return_value = fn_mock
            relayer.contract = contract_mock

            w3_mock = MagicMock()
            w3_mock.eth.get_transaction_count.return_value = 1
            w3_mock.eth.get_block.return_value = {"baseFeePerGas": 1_000_000}
            w3_mock.from_wei.return_value = 0.001
            w3_mock.to_wei.side_effect = lambda val, unit: int(float(val) * 1e9)
            w3_mock.eth.max_priority_fee = 1_000_000
            w3_mock.eth.send_raw_transaction.return_value = bytes.fromhex("ab" * 32)
            w3_mock.eth.wait_for_transaction_receipt.side_effect = TimeoutError("RPC receipt timed out")
            relayer.w3 = w3_mock

            marked_minting = []
            relayer._mark_minting = lambda bid, tx_hex: marked_minting.append((bid, tx_hex))
            relayer._schedule_backoff = MagicMock()

            fake_web3 = MagicMock()
            fake_web3.to_checksum_address.side_effect = lambda a: a
            fake_web3.keccak.return_value = b"\x00" * 32

            with patch("core.bridge_relayer.Web3", fake_web3):
                res = relayer._mint_on_base(
                    "0x2222222222222222222222222222222222222222",
                    10**18,
                    "a" * 64,
                    bridge_id="BRG-TIMEOUT-1",
                )
            self.assertEqual(res, "KEEP_MINTING")
            self.assertEqual(len(marked_minting), 1)
            self.assertEqual(marked_minting[0][0], "BRG-TIMEOUT-1")
            relayer._schedule_backoff.assert_not_called()

    def test_stats_weak_etag_304_and_uiv2_immutable_cache(self):
        client = server.app.test_client()

        r1 = client.get("/api/v1/stats")
        self.assertEqual(r1.status_code, 200)
        etag = r1.headers.get("ETag", "")
        self.assertTrue(etag.startswith('W/"'), f"Expected weak ETag, got {etag!r}")

        r2 = client.get("/api/v1/stats", headers={"If-None-Match": etag})
        self.assertEqual(r2.status_code, 304)

        with patch.object(server, "_uiv2_tamper_lock_response", return_value=None):
            r_asset = client.get("/uiv2/js/api.js?v=82")
            self.assertEqual(r_asset.status_code, 200)
            self.assertEqual(
                r_asset.headers.get("Cache-Control"),
                "public, max-age=31536000, immutable",
            )
            r_asset.close()

            r_sw = client.get("/uiv2/sw.js?v=82")
            self.assertEqual(r_sw.status_code, 200)
            self.assertNotIn("immutable", r_sw.headers.get("Cache-Control", ""))
            r_sw.close()

    def test_pagination_clamps_huge_page_values(self):
        client = server.app.test_client()

        r_blocks = client.get("/api/v1/blocks?page=999999999999999&limit=5")
        self.assertEqual(r_blocks.status_code, 200)
        payload_blocks = r_blocks.get_json()
        self.assertTrue(payload_blocks.get("success"))
        data_blocks = payload_blocks.get("data", {})
        self.assertLessEqual(data_blocks.get("page", 0), max(1, data_blocks.get("total_pages", 1)))
        self.assertLessEqual(data_blocks.get("page", 0), 100000)

        r_bns = client.get("/api/v1/bns/names?page=999999999999999&limit=5")
        self.assertEqual(r_bns.status_code, 200)
        payload_bns = r_bns.get_json()
        self.assertTrue(payload_bns.get("success"))

    def test_sqlite_storage_delete_nodes_prevents_resurrection(self):
        with tempfile.TemporaryDirectory() as tmp:
            st = SQLiteStorage(os.path.join(tmp, "nodes_prune.db"))
            try:
                st.save_nodes_only({
                    "node-stale-1": {"node_id": "node-stale-1", "status": "offline", "last_seen": 100.0},
                    "node-live-2": {"node_id": "node-live-2", "status": "online", "last_seen": 200.0},
                })
                loaded_before = st.load_nodes_only()
                self.assertIn("node-stale-1", loaded_before)
                self.assertIn("node-live-2", loaded_before)

                self.assertEqual(st.delete_nodes([]), 0)
                removed = st.delete_nodes(["node-stale-1"])
                self.assertEqual(removed, 1)

                loaded_after = st.load_nodes_only()
                self.assertNotIn("node-stale-1", loaded_after)
                self.assertIn("node-live-2", loaded_after)
            finally:
                st.close_thread_connection()


if __name__ == "__main__":
    unittest.main()
