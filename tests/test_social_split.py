"""Fee split from SOCIAL_SPLIT_HEIGHT: posts 50% treasury / 50% pool, likes and comments 80% royalty / 20% pool."""
import itertools
import time
import unittest
from unittest.mock import patch

import node_runner
from config import Config
from core.blockchain import ATOMIC_UNIT, TREASURY_ADDRESS, _to_units
from core.consensus_rules import cr_split_v2_units, cr_v4_reward_units, cr_validate_split_v2
from tests.test_v237_consensus_rules_parity import _ChainHarness, _tx_of

_seq = itertools.count()


class TestSocialSplit(unittest.TestCase):
    def setUp(self):
        self.h = _ChainHarness()
        self.bc = self.h.bc
        self.a, self.b, self.m = (self.h.w[n] for n in ("alice", "bob", "mallory"))
        self._p = self.h.patches()
        for p in self._p:
            p.start()
        self.activate(self.h.v3)

    def tearDown(self):
        for p in reversed(self._p):
            p.stop()

    def fresh_chain(self):
        self.tearDown()
        self.setUp()

    def activate(self, height):
        for target in (Config, node_runner):
            p = patch.object(target, "SOCIAL_SPLIT_HEIGHT", height)
            p.start()
            self._p.append(p)

    def post(self, w, text="hello split"):
        pl = f"SPACE_POST:{w.address}:{text}"
        ok, msg, res = self.bc.create_space_post(w.address, text, w.sign(pl), w.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        return res["post_id"]

    def like(self, w, pid):
        pl = f"SPACE_LIKE:{w.address}:{pid}"
        ok, msg, _ = self.bc.like_space_post(w.address, pid, w.sign(pl), w.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)

    def comment(self, w, pid, text="nice one"):
        pl = f"SPACE_COMMENT:{w.address}:{pid}:{text}"
        ok, msg, _ = self.bc.comment_space_post(w.address, pid, text, w.sign(pl), w.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)

    def burn(self, w):
        pl = f"WALLET_BURN:{w.address}:PERMANENT_IRREVERSIBLE_DESTROY"
        ok, msg, _ = self.bc.burn_wallet(w.address, w.sign(pl), w.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)

    def both(self, blk, expected):
        self.assertIs(self.h.core_valid(), expected, "server")
        self.assertIs(self.h.node_valid(blk), expected, "node")

    def cuts(self, tx):
        ex = tx.extra_data
        return tuple(_to_units(v or 0) for v in (tx.fee, ex.get("treasury_cut"), ex.get("author_cut")))

    def supply(self):
        self.bc._ensure_ledger_index()
        return sum(u for k, u in self.bc._unit_balances_map.items() if k not in ("GENESIS", "GENESIS_VAULT"))

    def test_exact_amounts_balances_and_supply(self):
        before = self.supply()
        pid = self.post(self.a)
        blk = self.bc.mine_pending_block()
        self.assertEqual(self.cuts(_tx_of(blk, "space_post")), (5_000_000, 5_000_000, 0))
        self.both(blk, True)
        owner_u = self.bc.verify_and_recalc_units(self.a.address)
        self.like(self.b, pid)
        self.comment(self.b, pid)
        blk = self.bc.mine_pending_block()
        self.assertEqual(self.cuts(_tx_of(blk, "space_like")), (200_000, 0, 800_000))
        self.assertEqual(self.cuts(_tx_of(blk, "space_comment")), (400_000, 0, 1_600_000))
        self.both(blk, True)
        self.assertEqual(self.bc.verify_and_recalc_units(self.a.address) - owner_u, 2_400_000)
        self.assertEqual(self.supply(), before)

    def test_split_always_adds_up(self):
        for tt in ("space_post", "space_like", "space_comment"):
            for units in (1, 3, 7, 99, 1_000_001, 6_010_000_000):
                self.assertEqual(sum(cr_split_v2_units(tt, units / ATOMIC_UNIT)), units)

    def test_old_split_kept_below_height(self):
        self.activate(10 ** 9)
        pid = self.post(self.a)
        self.like(self.b, pid)
        blk = self.bc.mine_pending_block()
        self.assertEqual(self.cuts(_tx_of(blk, "space_post")), (2_000_000, 8_000_000, 0))
        self.assertEqual(self.cuts(_tx_of(blk, "space_like")), (100_000, 700_000, 200_000))
        self.both(blk, True)

    def test_forged_cuts_rejected_by_server_and_node(self):
        forged = [
            ("space_like", {"author_cut": 0.002, "treasury_cut": 0.006}, None),
            ("space_like", {"author_cut": None}, None),
            ("space_like", {"author_cut": 0.007}, 0.003),
            ("space_like", {"creator_cut": 0.001}, None),
            ("space_like", {"author_cut": True}, None),
            ("space_comment", {"author_cut": 0.004, "treasury_cut": 0.012}, None),
            ("space_post", {"treasury_cut": 0.08}, 0.02),
            ("space_post", {}, 0.1),
        ]
        for tt, extra, fee in forged:
            with self.subTest(tt=tt, extra=extra, fee=fee):
                pid = self.post(self.a, f"post {next(_seq)}")
                self.like(self.b, pid)
                self.comment(self.b, pid)
                blk = self.bc.mine_pending_block()
                self.both(blk, True)

                def mut(bk):
                    tx = _tx_of(bk, tt)
                    tx.extra_data.update(extra)
                    if fee is not None:
                        tx.fee = fee
                self.h.remine(blk, mut)
                self.both(blk, False)
                self.fresh_chain()

    def test_royalty_cannot_be_redirected(self):
        for thief in (TREASURY_ADDRESS, "mallory", ""):
            with self.subTest(thief=thief):
                pid = self.post(self.a, f"mine {next(_seq)}")
                self.like(self.b, pid)
                blk = self.bc.mine_pending_block()

                def mut(bk):
                    paid = self.m.address if thief == "mallory" else thief
                    _tx_of(bk, "space_like").extra_data.update(royalty_recipient=paid, author=paid)
                self.h.remine(blk, mut)
                self.both(blk, False)
                self.fresh_chain()

    def test_like_of_unknown_post_rejected(self):
        pid = self.post(self.a)
        self.like(self.b, pid)
        blk = self.bc.mine_pending_block()
        self.h.remine(blk, lambda bk: _tx_of(bk, "space_post").extra_data.update(post_id="post_other"))
        self.both(blk, False)

    def test_closed_wallet_royalty_goes_to_treasury(self):
        pid = self.post(self.a)
        self.bc.mine_pending_block()
        self.burn(self.a)
        self.like(self.b, pid)
        blk = self.bc.mine_pending_block()
        self.assertEqual(_tx_of(blk, "space_like").extra_data["royalty_recipient"], TREASURY_ADDRESS)
        self.both(blk, True)
        self.like(self.m, pid)
        self.both(self.bc.mine_pending_block(), True)

    def test_like_queued_before_owner_closes_wallet(self):
        pid = self.post(self.a)
        self.bc.mine_pending_block()
        self.like(self.b, pid)
        self.burn(self.a)
        self.both(self.bc.mine_pending_block() if self.bc.pending_transactions else self.bc.chain[-1], True)

    def test_template_drops_stale_royalty_instead_of_sealing_invalid_block(self):
        pid = self.post(self.a)
        self.bc.mine_pending_block()
        self.like(self.b, pid)
        # As if a queued royalty transfer to mallory, on which this like was based, had been evicted.
        self.bc.pending_transactions[-1].extra_data["royalty_recipient"] = self.m.address
        for t in self.bc.pending_transactions:
            t._cached_hash = t._cached_v3_hash = ""
            t._cached_dict = None
        self.assertEqual(self.bc._filter_valid_mempool_transactions_for_block(), [])
        self.assertTrue(self.h.core_valid())

    def test_pending_old_split_is_dropped_at_activation(self):
        pid = self.post(self.a)
        self.bc.mine_pending_block()
        self.activate(10 ** 9)
        self.like(self.b, pid)
        self.activate(len(self.bc.chain))
        bal = self.bc.verify_and_recalc_units(self.b.address)
        self.assertEqual(self.bc._filter_valid_mempool_transactions_for_block(), [])
        self.assertGreater(self.bc.verify_and_recalc_units(self.b.address), bal)

    def test_node_creates_the_same_split(self):
        nd = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        nd.chain_lock = node_runner.threading.Lock()
        nd.chain_by_index = {b.index: b.to_dict() for b in self.bc.chain}
        nd.snapshot_height = 0
        for tt, amount in (("space_post", 0.10), ("space_like", 0.01), ("space_comment", 0.02)):
            fee, treasury, royalty = nd._local_social_split(tt, amount, (0, 0, 0))
            self.assertTrue(cr_validate_split_v2(tt, amount, fee, {"treasury_cut": treasury, "author_cut": royalty}))

    def test_reused_post_id_cannot_steal_royalties(self):
        pid = self.post(self.a)
        self.bc.mine_pending_block()
        self.post(self.m, "thief")
        blk = self.bc.mine_pending_block()
        self.both(blk, True)
        for stolen in (pid, ""):
            self.h.remine(blk, lambda bk: _tx_of(bk, "space_post").extra_data.update(post_id=stolen))
            self.both(blk, False)

    def activate_v4(self, epoch):
        for target in (Config, node_runner):
            for name, value in (("V4_CONSENSUS_HEIGHT", len(self.bc.chain)), ("V4_OBSERVER_EPOCH_BLOCKS", epoch),
                                ("V4_OBSERVER_MIN_EPOCH_BLOCKS", 1)):
                p = patch.object(target, name, value)
                p.start()
                self._p.append(p)

    def stake(self, w, amount):
        pl = f"VALIDATOR_STAKE:{w.address}:{amount}:{self.bc.get_account_nonce(w.address)}"
        ok, msg, _ = self.bc.execute_validator_stake(w.address, amount, w.sign(pl), w.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)

    def attest_tip(self, w):
        tip, ts = self.bc.chain[-1], int(time.time())
        net, gen16 = self.bc._chain_attest_context()
        sig = w.sign(f"ATTEST:{net}:{gen16}:node-b:{tip.index}:{tip.hash.lower()}:{ts}")
        ok, err, _ = self.bc.attest_block("node-b", w.address, tip.index, tip.hash, w.get_public_key_hex(), sig, ts)
        self.assertTrue(ok, err)

    def rewards(self, blk):
        out = {}
        for tx in blk.transactions:
            if tx.tx_type.endswith("_reward"):
                out[tx.tx_type] = out.get(tx.tx_type, 0) + _to_units(tx.amount)
        return out

    def test_post_fee_is_split_50_40_10(self):
        fee_u = 6_010_000_000  # a 60 KB photo: 60.10 BCT
        pool_u, treasury_u, _ = cr_split_v2_units("space_post", fee_u / ATOMIC_UNIT)
        shares = (treasury_u, *cr_v4_reward_units(pool_u, pool_u, 50, 40))
        self.assertEqual([round(100 * x / fee_u, 6) for x in shares], [50, 20, 20, 10])
        self.assertEqual(sum(shares), fee_u)
        # Without split fees the V4 shares are unchanged.
        self.assertEqual(cr_v4_reward_units(1007, 0, 45, 33), (1007 * 45 // 100, 1007 * 33 // 100, 100))

    def test_v4_block_pays_producer_validator_and_observer(self):
        self.stake(self.b, 1500.0)
        self.bc.mine_pending_block()
        first = len(self.bc.chain)
        epoch = first + 1
        self.activate_v4(epoch)
        self.attest_tip(self.b)
        self.post(self.a)
        blk = self.bc.mine_pending_block(self.m.address)
        # Pool: 0.05 subsidy (V4 shares 50/40/10) + 0.05 from the post (40/40/20).
        self.assertEqual(self.rewards(blk), {"mining_reward": 4_500_000, "validator_reward": 4_000_000})
        self.both(blk, True)
        self.post(self.a, "next block")
        payout = self.bc.mine_pending_block(self.m.address)
        self.assertEqual(payout.index, epoch)
        self.assertEqual(self.rewards(payout)["observer_reward"], 500_000 + 1_000_000)
        self.both(payout, True)

    def test_inflated_v4_rewards_rejected(self):
        self.stake(self.b, 1500.0)
        self.bc.mine_pending_block()
        self.activate_v4(50)
        self.attest_tip(self.b)
        self.post(self.a)
        blk = self.bc.mine_pending_block(self.m.address)
        for tt in ("mining_reward", "validator_reward"):
            before = _tx_of(blk, tt).amount
            self.h.remine(blk, lambda bk: setattr(_tx_of(bk, tt), "amount", before + 0.0005))
            self.both(blk, False)
            self.h.remine(blk, lambda bk: setattr(_tx_of(bk, tt), "amount", before))
            self.both(blk, True)

    def test_heights_match(self):
        for p in reversed(self._p):
            p.stop()
        self._p = []
        self.assertEqual(Config.SOCIAL_SPLIT_HEIGHT, node_runner.SOCIAL_SPLIT_HEIGHT)


if __name__ == "__main__":
    unittest.main()
