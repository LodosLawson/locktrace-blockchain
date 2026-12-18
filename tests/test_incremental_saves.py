import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from core.blockchain import Blockchain, Transaction, TREASURY_ADDRESS
from core.wallet import Wallet


class IncrementalSaveTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = directory.name
        self.bc = self.open_chain()
        self.owner = Wallet()
        self.address = self.owner.address
        self.assertTrue(self.bc.register_wallet(self.address, self.owner.get_public_key_hex())[0])
        self.assertIsNotNone(self.bc.mine_pending_block())

    def open_chain(self):
        chain = Blockchain(auto_mine=False, data_dir=self.path)
        self.addCleanup(chain.stop)
        return chain

    def post(self):
        text = "Incremental persistence check"
        message = f"SPACE_POST:{self.address}:{text}"
        args = (self.address, text, self.owner.sign(message), self.owner.get_public_key_hex(), message)
        ok, reason, _ = self.bc.create_space_post(*args)
        self.assertTrue(ok, reason)
        return args

    def test_signed_post_duplicate_seal_and_full_rebuild(self):
        args = self.post()
        self.assertFalse(self.bc.create_space_post(*args)[0])
        self.assertEqual(len(self.bc.pending_transactions), 1)
        self.assertEqual(self.bc.wallets[self.address]["nonce"], 1)
        miner = Wallet().address
        self.assertIsNotNone(self.bc.mine_pending_block(miner))
        root = self.bc.compute_state_root()
        rebuilt = self.open_chain()
        self.assertEqual(root, rebuilt.compute_state_root())
        self.assertEqual(rebuilt.pending_transactions, [])
        self.assertFalse(rebuilt.create_space_post(*args)[0])
        self.assertEqual(rebuilt.wallets[self.address]["nonce"], 1)
        self.assertEqual(rebuilt.total_fees_collected, self.bc.total_fees_collected)
        self.assertGreater(rebuilt.total_fees_collected, 0)
        self.assertGreater(rebuilt._confirmed_rewards_earned_map[miner], 0)
        for field in ("_sender_nonce_map", "_unit_balances_map", "_confirmed_rewards_earned_map"):
            self.assertEqual(getattr(rebuilt, field), getattr(self.bc, field))

    def test_pending_removal_after_restart_restores_nonce(self):
        self.post()
        peer = self.open_chain()
        tx = peer.pending_transactions.pop()
        peer._removed_mempool_hashes.append(tx.hash())
        peer._save_state()
        rebuilt = self.open_chain()
        self.assertEqual(rebuilt.pending_transactions, [])
        self.assertEqual(rebuilt.wallets[self.address]["nonce"], 0)
        self.assertEqual(rebuilt.get_account_nonce(self.address), 0)

    def test_rollback_retains_dirty_rows_for_retry(self):
        store = self.bc._get_storage()
        conn = store._connect()
        rev = store.get_state_revision()
        conn.execute("""CREATE TEMP TRIGGER fail_save BEFORE INSERT ON wallets
                        BEGIN SELECT RAISE(ABORT, 'rollback check'); END""")
        key = Wallet()
        self.bc.wallets[key.address] = {"public_key": key.get_public_key_hex()}
        with patch("builtins.print") as errors:
            self.bc._save_state()
        self.assertIn("rollback check", str(errors.call_args))
        self.assertEqual(store.get_state_revision(), rev)
        self.assertIn(key.address, self.bc.wallets.dirty)
        self.assertNotIn(key.address, self.open_chain().wallets)
        conn.execute("DROP TRIGGER fail_save")
        self.bc._save_state()
        self.assertFalse(self.bc.wallets.dirty)
        self.assertEqual(self.open_chain().wallets[key.address]["public_key"], key.get_public_key_hex())

    def test_concurrent_workers_merge_distinct_keys(self):
        peers = [self.bc, self.open_chain()]
        keys = [Wallet(), Wallet()]
        barrier = threading.Barrier(2)

        def persist(index):
            peer, key = peers[index], keys[index]
            try:
                with peer.lock:
                    peer.wallets[key.address] = {"public_key": key.get_public_key_hex()}
                    barrier.wait(timeout=5)
                    peer._save_state()
            finally:
                peer._get_storage().close_thread_connection()

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(persist, range(2)))
        for peer in peers + [self.open_chain()]:
            for key in keys:
                self.assertTrue(peer.get_balance_snapshot(key.address)["exists"])
                self.assertEqual(peer.wallets[key.address]["public_key"], key.get_public_key_hex())

    def test_stale_receiver_placeholder_cannot_erase_peer_key(self):
        peer = self.open_chain()
        key = Wallet()
        self.bc.wallets[key.address] = {"public_key": ""}
        self.assertTrue(peer.register_wallet(key.address, key.get_public_key_hex())[0])
        self.assertIsNotNone(peer.mine_pending_block())
        text = "Peer nonce check"
        message = f"SPACE_POST:{key.address}:{text}"
        self.assertTrue(peer.create_space_post(key.address, text, key.sign(message),
                                               key.get_public_key_hex(), message)[0])
        self.bc._save_state()
        self.assertTrue(self.bc._load_state())
        self.assertEqual(self.bc.wallets[key.address]["public_key"], key.get_public_key_hex())
        restored = self.open_chain()
        self.assertEqual(restored.wallets[key.address]["public_key"], key.get_public_key_hex())
        self.assertEqual(restored.wallets[key.address]["nonce"], restored.get_account_nonce(key.address))

    def test_pending_repeat_and_tombstone_survive_stale_writer(self):
        self.post()
        peer = self.open_chain()
        store = self.bc._get_storage()
        conn = store._connect()
        def pending_sequence():
            return conn.execute("SELECT seq FROM sqlite_sequence WHERE name='mempool'").fetchone()[0]
        before = pending_sequence()
        self.bc._save_state()
        self.assertEqual(before, pending_sequence())
        self.bc._removed_mempool_hashes.append(self.bc.pending_transactions.pop().hash())
        self.bc._save_state()
        peer._save_state()
        self.assertEqual(self.open_chain().pending_transactions, [])
        self.assertEqual(peer.get_balance_snapshot(self.address)["nonce"], 0)

    def test_registration_updates_only_the_replaced_key(self):
        key = Wallet()
        self.bc.wallets[key.address] = {"public_key": ""}
        self.bc._save_state()
        store = self.bc._get_storage()
        with patch.object(store, "save_state", wraps=store.save_state) as save:
            self.assertTrue(self.bc.register_wallet(key.address, key.get_public_key_hex(), False)[0])
            self.assertEqual(set(save.call_args.kwargs["dirty_wallets"]), {key.address})
        self.assertEqual(self.open_chain().wallets[key.address]["public_key"], key.get_public_key_hex())

    def test_steady_save_skips_history_and_unchanged_wallets(self):
        class NoHistoryScan(list):
            def __iter__(self):
                raise AssertionError("Unexpected chain scan")

        self.bc.chain = NoHistoryScan(self.bc.chain)
        store = self.bc._get_storage()
        with patch.object(type(self.bc.wallets), "items", side_effect=AssertionError), \
                patch.object(store, "save_state", wraps=store.save_state) as save:
            self.bc._save_state()
            self.assertEqual(save.call_args.kwargs["dirty_wallets"], {})
            self.assertEqual(save.call_args.kwargs["blocks_dicts"], [])

    def test_non_sender_nonce_candidates(self):
        txs = [Transaction(TREASURY_ADDRESS, self.address, 1, 0, tx_type="validator_unstake"),
               Transaction(TREASURY_ADDRESS, TREASURY_ADDRESS, 1, 0, tx_type="bns_expire_offer",
                           extra_data={"actor": self.address})]
        for tx in txs:
            self.assertIn(self.address, set(self.bc._nonce_candidates([tx])))
