"""Photo bytes are saved together with their block, and a block that cannot be saved is withdrawn."""
import hashlib
import os
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from core.blockchain import TREASURY_ADDRESS, Blockchain, Transaction
from core.storage import MAX_CHAIN_MEDIA_BYTES, PendingMediaStore, SQLiteStorage, block_media_refs
from core.wallet import Wallet

PHOTO = os.urandom(5000)
PHOTO_ID = hashlib.sha256(PHOTO).hexdigest()


def _block(index, *media):
    return {
        "index": index, "hash": f"h{index}", "previous_hash": f"h{index - 1}", "timestamp": 1.0 + index, "nonce": 0,
        "transactions": [
            {"tx_hash": f"t{index}_{i}", "tx_type": "space_photo", "extra_data": {"media": m}}
            for i, m in enumerate(media)
        ],
    }


def _ref(data=PHOTO, **change):
    return dict({"id": hashlib.sha256(data).hexdigest(), "bytes": len(data)}, **change)


class TestChainMediaStorage(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.st = SQLiteStorage(os.path.join(self.dir, "blockchain.db"))

    def tearDown(self):
        self.st.close_thread_connection()
        shutil.rmtree(self.dir, ignore_errors=True)

    def save(self, *blocks, source=None):
        return self.st.save_state(list(blocks), {}, {}, 0, 0.0, media_source=source)

    def test_block_and_photo_saved_together(self):
        self.save(_block(0, _ref()), source={PHOTO_ID: PHOTO}.get)
        self.assertEqual(self.st.get_chain_media(PHOTO_ID), PHOTO)
        self.assertTrue(self.st.has_chain_media(PHOTO_ID, len(PHOTO)))
        self.assertTrue(self.st.is_block_saved(0, "h0"))

    def test_missing_or_damaged_photo_saves_nothing(self):
        sources = {
            "no source": None, "missing": {}.get, "damaged": {PHOTO_ID: PHOTO[:-1] + b"x"}.get,
            "truncated": {PHOTO_ID: PHOTO[:-1]}.get,
        }
        for name, source in sources.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self.save(_block(0, _ref()), source=source)
            self.assertFalse(self.st.is_block_saved(0, "h0"))
            self.assertIsNone(self.st.get_chain_media(PHOTO_ID))

    def test_second_photo_missing_rolls_back_the_first(self):
        other = os.urandom(100)
        with self.assertRaises(ValueError):
            self.save(_block(0, _ref(), _ref(other)), source={PHOTO_ID: PHOTO}.get)
        self.assertIsNone(self.st.get_chain_media(PHOTO_ID))

    def test_same_photo_in_two_blocks_is_stored_once(self):
        self.save(_block(0, _ref()), source={PHOTO_ID: PHOTO}.get)
        self.save(_block(1, _ref()))
        with sqlite3.connect(self.st.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM chain_media").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM block_media").fetchone()[0], 2)
        conn.close()
        with self.assertRaises(ValueError):
            self.save(_block(2, _ref(bytes=len(PHOTO) - 1)))

    def test_malformed_references(self):
        bad = [
            None, {}, _ref(id="ab"), _ref(id=PHOTO_ID.upper()), _ref(id=PHOTO_ID + "\n"), _ref(bytes=0), _ref(bytes=-1),
            _ref(bytes=True), _ref(bytes=5000.0), _ref(bytes="5000"), _ref(bytes=MAX_CHAIN_MEDIA_BYTES + 1),
        ]
        for m in bad:
            with self.subTest(m=m), self.assertRaises(ValueError):
                block_media_refs(_block(0, m))

    def test_json_restore_without_photos_is_refused(self):
        import json
        path = os.path.join(self.dir, "blockchain.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"chain": [_block(0, _ref())]}, f)
        with self.assertRaises(ValueError):
            self.st.migrate_from_json_if_empty(path, lambda _: "")
        self.assertEqual(self.st.get_block_count(), 0)

    def test_pending_store_limits_and_cleanup(self):
        store = PendingMediaStore(os.path.join(self.dir, "pending_media.db"))
        self.assertIsNone(store.put(b""))
        self.assertIsNone(store.put(b"x" * (MAX_CHAIN_MEDIA_BYTES + 1)))
        self.assertEqual(store.put(PHOTO), PHOTO_ID)
        self.assertEqual(store.get(PHOTO_ID), PHOTO)
        with patch.object(PendingMediaStore, "MAX_BYTES", len(PHOTO) + 10):
            self.assertIsNone(store.put(os.urandom(11)))
            self.assertEqual(store.put(PHOTO), PHOTO_ID)
        other = store.put(b"other")
        self.assertEqual(store.prune([PHOTO_ID]), 0)
        self.assertEqual(store.prune([PHOTO_ID], max_age_seconds=-1), 1)
        self.assertIsNone(store.get(other))
        self.assertEqual(store.get(PHOTO_ID), PHOTO)


class TestUnsavedBlockIsWithdrawn(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.bc = Blockchain(auto_mine=False, data_dir=self.dir)
        self.w = Wallet()

    def tearDown(self):
        self.bc._get_storage().close_thread_connection()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _queue(self, tag):
        self.bc.pending_transactions.append(
            Transaction(TREASURY_ADDRESS, self.w.address, 5.0, 0.0, tag, tx_type="reward"))

    def test_failed_save_is_not_announced_and_can_be_retried(self):
        self._queue("first")
        self.bc.mine_pending_block()
        height = len(self.bc.chain)
        self._queue("second")
        self.bc._save_state()
        with patch.object(SQLiteStorage, "save_state", side_effect=sqlite3.OperationalError("database or disk is full")), \
             patch.object(self.bc, "_broadcast_block_to_peers") as announce:
            self.assertIsNone(self.bc._mine_block())
            announce.assert_not_called()
        self.assertEqual(len(self.bc.chain), height)
        self.assertEqual([t.signature for t in self.bc.pending_transactions], ["second"])
        self.assertEqual(self.bc.verify_and_recalc_balance(self.w.address), 10.0)
        self.assertTrue(self.bc.is_chain_valid())
        with patch.object(self.bc, "_broadcast_block_to_peers") as announce:
            blk = self.bc._mine_block()
            announce.assert_called_once()
        self.assertEqual(blk.index, height)
        self.assertTrue(self.bc._get_storage().is_block_saved(blk.index, blk.hash))
        self.assertEqual(self.bc.verify_and_recalc_balance(self.w.address), 10.0)
        self.assertTrue(self.bc.is_chain_valid())


if __name__ == "__main__":
    unittest.main()
