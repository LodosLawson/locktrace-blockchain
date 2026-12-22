"""A full node sync can pass the pinned mainnet blocks, and nothing else gets through that door."""
import copy
import threading
import time
import unittest
from unittest import mock

import node_runner as nr


class TestHistoricalBlocks(unittest.TestCase):
    def setUp(self):
        self.nd = nd = nr.LockTraceNode.__new__(nr.LockTraceNode)
        nd.chain_lock, nd.snapshot_height, nd.dev_mode, nd.seed_url = threading.Lock(), 0, True, ""
        nd.chain_by_index = {9: {"index": 9, "hash": "0" * 64, "timestamp": time.time() - 100, "transactions": []}}
        # A payment nobody could make today: no signature and no balance.
        tx = {"sender": "BCT" + "a" * 40, "receiver": nr.TREASURY_ADDRESS, "amount": 5.0, "fee": 0.0, "signature": "",
              "timestamp": 1.0, "tx_type": "space_post"}
        self.block = {"index": 10, "version": 2, "miner": "m", "previous_hash": "0" * 64, "timestamp": time.time() - 50,
                      "nonce": 0, "transactions": [tx], "merkle_root": nr.compute_merkle_root([nr.calculate_tx_hash_dict(tx)])}
        self.block["hash"] = nr.calculate_block_hash_dict(self.block)

    def check(self, blk, pinned):
        with mock.patch.object(nr, "HISTORICAL_BLOCKS", pinned):
            return self.nd.verify_single_block(blk, base_difficulty=1)

    def test_only_the_exact_pinned_block_is_accepted(self):
        pinned = {10: self.block["hash"]}
        self.assertTrue(self.check(self.block, pinned))
        self.assertFalse(self.check(self.block, {}))
        self.assertFalse(self.check(self.block, {11: self.block["hash"]}))
        changed = copy.deepcopy(self.block)
        changed["transactions"][0]["amount"] = 6.0
        self.assertFalse(self.check(changed, pinned), "the hash does not cover the changed payment, the Merkle root does")
        self.nd.chain_by_index[9]["hash"] = "1" * 64
        self.assertFalse(self.check(self.block, pinned), "wrong parent")

    def test_list_is_closed(self):
        self.assertEqual(len(nr.HISTORICAL_BLOCKS), 21)
        self.assertLess(max(nr.HISTORICAL_BLOCKS), nr.V3_CONSENSUS_HEIGHT)


if __name__ == "__main__":
    unittest.main()
