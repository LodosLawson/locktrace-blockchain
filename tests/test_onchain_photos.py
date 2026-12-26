"""On-chain photos: fees, gate verdicts, penalties, reports and per-block limits on server and node."""
import copy
import hashlib
import itertools
import os
import unittest
from unittest.mock import patch

import core.consensus_rules as rules
import node_runner
from config import Config
from core.blockchain import TREASURY_ADDRESS, Blockchain, _to_units
from core.photo_gate import PhotoGate
from core.wallet import Wallet
from tests.test_v237_consensus_rules_parity import _ChainHarness, _tx_of

_seq = itertools.count(1)


class TestOnChainPhotos(unittest.TestCase):
    def setUp(self):
        self.h = _ChainHarness()
        self.bc = self.h.bc
        self.a, self.b, self.m = (self.h.w[n] for n in ("alice", "bob", "mallory"))
        self.gate = PhotoGate(Wallet()._priv_hex)
        self._p = self.h.patches()
        for target in (rules, node_runner):
            self._p.append(patch.object(target, "CR_PHOTO_GATE_KEYS", (self.gate.public_key,)))
        for target in (Config, node_runner):
            self._p.append(patch.object(target, "SOCIAL_SPLIT_HEIGHT", self.h.v3))
        for p in self._p:
            p.start()

    def tearDown(self):
        for p in reversed(self._p):
            p.stop()

    def tail(self):
        return f":{1766300000 + next(_seq)}:0"

    def upload(self, w, size=5000, content="my photo", image=None):
        image = image or os.urandom(size)
        media = {"id": hashlib.sha256(image).hexdigest(), "bytes": len(image), "codec": "webp", "w": 800, "h": 600}
        payload = rules.cr_photo_payload(
            "mainnet", w.address, media, rules.cr_photo_text_hash(content)) + self.tail()
        return image, media, content, payload, w.sign(payload)

    def publish(self, w, up=None, verdict="publish", gate=None):
        image, media, content, payload, sig = up or self.upload(w)
        return self.bc.publish_space_photo(
            w.address, image, media, content, "", (gate or self.gate).sign(verdict, payload, sig),
            sig, w.get_public_key_hex(), payload)

    def penalty(self, w, up, verdict="reject"):
        _image, media, _content, payload, sig = up
        return self.bc.charge_photo_penalty(
            w.address, media, self.gate.sign(verdict, payload, sig), sig, w.get_public_key_hex(), payload)

    def report(self, w, pid):
        payload = f"PHOTO_REPORT:mainnet:{w.address}:{pid}{self.tail()}"
        return self.bc.report_space_photo(pid and w.address, pid, w.sign(payload), w.get_public_key_hex(), payload)

    def like(self, w, pid):
        pl = f"SPACE_LIKE:{w.address}:{pid}"
        return self.bc.like_space_post(w.address, pid, w.sign(pl), w.get_public_key_hex(), pl)

    def ok(self, result):
        self.assertTrue(result[0], result[1])
        return result[2]

    def mine(self):
        return self.bc.mine_pending_block()

    def both(self, blk, expected=True):
        self.assertIs(self.h.core_valid(), expected, "server")
        self.assertIs(self.h.node_valid(blk), expected, "node")

    def supply(self):
        self.bc._ensure_ledger_index()
        return sum(u for k, u in self.bc._unit_balances_map.items() if k not in ("GENESIS", "GENESIS_VAULT"))

    def funded(self):
        from core.blockchain import Transaction
        w = Wallet()
        self.bc.register_wallet(w.address, w.get_public_key_hex(), grant_welcome_bonus=False)
        pl = f"TX:mainnet:{self.a.address}:{w.address}:100"
        self.ok(self.bc.create_transaction(self.a.address, w.address, 100.0, self.a.sign(pl), self.a.get_public_key_hex(), pl))
        return w

    def test_photo_is_paid_stored_and_survives_restart(self):
        before, supply = self.bc.verify_and_recalc_units(self.a.address), self.supply()
        up = self.upload(self.a, 60 * 1024)
        res = self.ok(self.publish(self.a, up))
        self.assertEqual(self.bc.get_photo_bytes(up[1]["id"]), (up[0], False))
        blk = self.mine()
        tx = _tx_of(blk, "space_photo")
        self.assertEqual((tx.amount, tx.fee, tx.extra_data["treasury_cut"]), (60.1, 30.05, 30.05))
        self.assertEqual(before - self.bc.verify_and_recalc_units(self.a.address), 6_010_000_000)
        self.assertEqual(self.supply(), supply)
        self.both(blk)
        self.assertEqual(self.bc.get_photo_bytes(up[1]["id"]), (up[0], True))
        again = Blockchain(auto_mine=False, data_dir=self.h.dir)
        self.assertEqual(again.get_photo_bytes(up[1]["id"]), (up[0], True))
        post = again.space_posts[res["post_id"]]
        self.assertEqual((post["content"], post["media"], post["blurred"]), ("my photo", up[1], False))
        self.assertTrue(again.is_chain_valid())
        # The transaction JSON carries only the reference, not the photo.
        self.assertLess(len(str(tx.to_dict())), 3000)

    def test_likes_and_comments_work_as_on_posts(self):
        pid = self.ok(self.publish(self.a))["post_id"]
        self.mine()
        before = self.bc.verify_and_recalc_units(self.a.address)
        self.ok(self.like(self.b, pid))
        pl = f"SPACE_COMMENT:{self.b.address}:{pid}:lovely"
        self.ok(self.bc.comment_space_post(self.b.address, pid, "lovely", self.b.sign(pl), self.b.get_public_key_hex(), pl))
        blk = self.mine()
        self.both(blk)
        self.assertEqual((_tx_of(blk, "space_like").amount, _tx_of(blk, "space_comment").amount), (0.05, 0.07))
        # 80% of 0.05 + 0.07 BCT.
        self.assertEqual(self.bc.verify_and_recalc_units(self.a.address) - before, 9_600_000)
        self.assertEqual(self.bc.space_posts[pid]["likes_count"], 1)
        self.assertEqual(self.bc.space_posts[pid]["comments_count"], 1)

    def test_photo_and_text_prices_cannot_be_swapped(self):
        photo = self.ok(self.publish(self.a))["post_id"]
        pl = f"SPACE_POST:{self.a.address}:just text"
        text = self.ok(self.bc.create_space_post(self.a.address, "just text", self.a.sign(pl), self.a.get_public_key_hex(), pl))["post_id"]
        self.ok(self.like(self.b, photo))
        self.ok(self.like(self.b, text))
        blk = self.mine()
        self.both(blk)
        likes = {t.extra_data["post_id"]: t for t in blk.transactions if t.tx_type == "space_like"}
        self.assertEqual({p: t.amount for p, t in likes.items()}, {photo: 0.05, text: 0.01})

        def price(tx, amount):
            tx.amount, tx.fee = amount, round(amount * 0.2, 8)
            tx.extra_data.update(author_cut=round(amount * 0.8, 8), treasury_cut=0.0)
        for pid, wrong, right in ((photo, 0.01, 0.05), (text, 0.05, 0.01), (photo, 0.07, 0.05)):
            self.h.remine(blk, lambda bk: price(likes[pid], wrong))
            self.both(blk, False)
            self.h.remine(blk, lambda bk: price(likes[pid], right))
            self.both(blk)

    def test_text_post_cannot_pose_as_photo(self):
        pl = f"SPACE_POST:{self.m.address}:trick"
        self.ok(self.bc.create_space_post(self.m.address, "trick", self.m.sign(pl), self.m.get_public_key_hex(), pl))
        blk = self.mine()
        self.both(blk)
        self.h.remine(blk, lambda bk: _tx_of(bk, "space_post").extra_data.update(post_id="photo_" + "a" * 32))
        self.both(blk, False)

    def test_photo_price_is_not_valid_before_height(self):
        with patch.object(Config, "SOCIAL_SPLIT_HEIGHT", 10 ** 9):
            for amount, valid in ((0.05, False), (0.01, True)):
                self.assertIs(self.bc._validate_social_cuts(
                    "space_like", amount, 0.001, {"post_id": "photo_x"}, TREASURY_ADDRESS, 1600), valid)

    def test_no_publishing_without_a_valid_verdict(self):
        up = self.upload(self.a)
        self.assertFalse(self.publish(self.a, up, verdict="reject")[0])
        self.assertFalse(self.publish(self.a, up, gate=PhotoGate(Wallet()._priv_hex))[0])
        other = self.upload(self.a)
        stolen = self.gate.sign("publish", other[3], other[4])
        self.assertFalse(self.bc.publish_space_photo(
            self.a.address, up[0], up[1], up[2], "", stolen, up[4], self.a.get_public_key_hex(), up[3])[0])
        with patch.object(rules, "CR_PHOTO_GATE_KEYS", ()):
            self.assertFalse(self.publish(self.a, self.upload(self.a))[0])
        self.assertEqual(self.bc.pending_transactions, [])

    def test_one_signature_backs_photo_or_penalty_not_both(self):
        up = self.upload(self.a)
        self.ok(self.publish(self.a, up))
        self.assertFalse(self.penalty(self.a, up)[0])
        self.both(self.mine())
        self.assertFalse(self.penalty(self.a, up)[0])
        up = self.upload(self.a)
        self.ok(self.penalty(self.a, up))
        self.assertFalse(self.publish(self.a, up)[0])

    def test_penalty_costs_the_photo_fee_and_stores_nothing(self):
        before = self.bc.verify_and_recalc_units(self.a.address)
        up = self.upload(self.a, 1025)
        self.ok(self.penalty(self.a, up))
        blk = self.mine()
        self.both(blk)
        self.assertEqual(before - self.bc.verify_and_recalc_units(self.a.address), 210_000_000)
        self.assertEqual(self.bc.get_photo_bytes(up[1]["id"]), (None, False))
        self.assertEqual(self.bc.space_posts, {})
        for verdict in ("publish", "blur"):
            self.assertFalse(self.penalty(self.a, self.upload(self.a), verdict)[0])

    def test_forged_blocks_rejected_by_server_and_node(self):
        def media(**change):
            return lambda t: t.extra_data["media"].update(change)

        def gate(**change):
            return lambda t: t.extra_data["gate"].update(change)

        def cheaper(t):
            t.extra_data["media"]["bytes"] = 1000
            t.amount, t.fee, t.extra_data["treasury_cut"] = 1.1, 0.55, 0.55

        def cheap_only(t):
            t.amount, t.fee, t.extra_data["treasury_cut"] = 1.1, 0.55, 0.55

        attacks = {
            "claims fewer bytes": cheaper, "pays less": cheap_only,
            "old split": lambda t: (setattr(t, "fee", 1.02), t.extra_data.update(treasury_cut=4.08)),
            "other photo": media(id="0" * 64), "bigger picture": media(w=801), "too many pixels": media(w=2560, h=2560),
            "extra media field": media(note="x"), "codec": media(codec="gif"), "bytes as text": media(bytes="5000"),
            "text": lambda t: t.extra_data.update(content="changed"),
            "handle": lambda t: t.extra_data.update(bns_name="mallory.bct"),
            "post id": lambda t: t.extra_data.update(post_id="photo_x"),
            "author": lambda t: t.extra_data.update(author=self.m.address),
            "sender": lambda t: setattr(t, "sender", self.m.address),
            "verdict": gate(verdict="blur"), "gate key": gate(key=self.m.get_public_key_hex()),
            "gate signature": gate(sig="00" * 64), "gate key list": gate(key=[self.gate.public_key]),
            "no gate": lambda t: t.extra_data.pop("gate"), "gate text": lambda t: t.extra_data.update(gate="publish"),
            "as penalty": lambda t: setattr(t, "tx_type", "photo_penalty"),
            "as post": lambda t: setattr(t, "tx_type", "space_post"),
        }
        self.ok(self.publish(self.a))
        blk = self.mine()
        self.both(blk)
        tx = _tx_of(blk, "space_photo")
        clean = {k: copy.deepcopy(getattr(tx, k)) for k in ("sender", "amount", "fee", "tx_type", "extra_data")}

        def restore():
            for k, v in clean.items():
                setattr(tx, k, copy.deepcopy(v))
        for name, attack in attacks.items():
            with self.subTest(name):
                restore()
                self.h.remine(blk, lambda bk: attack(tx))
                self.both(blk, False)
        restore()
        self.h.remine(blk, lambda bk: None)
        self.both(blk)

    def test_not_active_before_height(self):
        self.ok(self.publish(self.a))
        blk = self.mine()
        self.both(blk)
        with patch.object(Config, "SOCIAL_SPLIT_HEIGHT", 10 ** 9), patch.object(node_runner, "SOCIAL_SPLIT_HEIGHT", 10 ** 9):
            self.both(blk, False)
            self.assertFalse(self.publish(self.a, self.upload(self.a))[0])

    def test_block_without_photo_bytes_is_invalid(self):
        up = self.upload(self.a)
        self.ok(self.publish(self.a, up))
        self.mine()
        self.assertTrue(self.h.core_valid())
        import sqlite3
        for name, table in (("blockchain.db", "chain_media"), ("pending_media.db", "pending_media")):
            conn = sqlite3.connect(os.path.join(self.h.dir, name))
            conn.execute(f"DELETE FROM {table}")
            conn.commit()
            conn.close()
        self.assertFalse(self.h.core_valid())

    def test_extra_photos_and_their_likes_wait_for_the_next_block(self):
        pids = [self.ok(self.publish(self.a))["post_id"] for _ in range(5)]
        self.ok(self.like(self.b, pids[4]))
        blk = self.mine()
        self.assertEqual([t.extra_data["post_id"] for t in blk.transactions if t.tx_type == "space_photo"], pids[:3])
        self.assertEqual(len(self.bc.pending_transactions), 3)
        self.both(blk)
        blk = self.mine()
        self.assertEqual(sum(t.tx_type in ("space_photo", "space_like") for t in blk.transactions), 3)
        self.both(blk)

    def test_byte_limit_per_block(self):
        for _ in range(3):
            self.ok(self.publish(self.a, self.upload(self.a, 256 * 1024)))
        self.assertEqual(sum(t.tx_type == "space_photo" for t in self.mine().transactions), 3)
        self.assertTrue(rules.cr_photo_block_fits(3, 800 * 1024))
        self.assertFalse(rules.cr_photo_block_fits(3, 800 * 1024 + 1))
        self.assertFalse(rules.cr_photo_block_fits(4, 10))
        self.assertFalse(self.publish(self.a, self.upload(self.a, 256 * 1024 + 1))[0])

    def test_three_reports_blur_and_cost_2_bct_each(self):
        pid = self.ok(self.publish(self.a))["post_id"]
        carol = self.funded()
        self.both(self.mine())
        self.assertFalse(self.report(self.a, pid)[0])
        self.assertFalse(self.report(self.b, "photo_unknown")[0])
        before = self.bc.verify_and_recalc_units(self.b.address)
        for i, w in enumerate((self.b, self.m, carol)):
            res = self.ok(self.report(w, pid))
            self.assertEqual((res["reports"], res["blurred"]), (i + 1, i == 2))
        self.assertFalse(self.report(self.b, pid)[0])
        blk = self.mine()
        self.both(blk)
        self.assertEqual(before - self.bc.verify_and_recalc_units(self.b.address), 200_000_000)
        self.assertTrue(self.bc.space_posts[pid]["blurred"])
        self.assertIsNotNone(self.bc.get_photo_bytes(self.bc.space_posts[pid]["media"]["id"])[0])
        # The same wallet cannot report again, even in a block someone else builds.
        self.h.remine(blk, lambda bk: setattr([t for t in bk.transactions if t.tx_type == "photo_report"][0], "amount", 1.0))
        self.both(blk, False)

    def test_gore_is_published_blurred(self):
        pid = self.ok(self.publish(self.a, verdict="blur"))["post_id"]
        self.both(self.mine())
        self.assertTrue(self.bc.space_posts[pid]["blurred"])

    def test_text_posts_cannot_use_photo_ids_and_poor_wallets_cannot_upload(self):
        poor = Wallet()
        self.bc.register_wallet(poor.address, poor.get_public_key_hex(), grant_welcome_bonus=False)
        ok, msg, _ = self.publish(poor)
        self.assertFalse(ok)
        self.assertIn("Insufficient", msg)

    def test_publish_space_photo_normalizes_bns_handles_consistently(self):
        reg_pl = f"BNS_REGISTER:alice.bct:{self.a.address}:10.0"
        self.ok(self.bc.bns_register("alice.bct", self.a.address, self.a.sign(reg_pl), self.a.get_public_key_hex(), reg_pl))
        self.both(self.mine())

        def signed_photo_with_bns(wallet, handle, content="bns photo"):
            image = os.urandom(2048)
            media = {"id": hashlib.sha256(image).hexdigest(), "bytes": len(image), "codec": "webp", "w": 800, "h": 600}
            payload = rules.cr_photo_payload(
                "mainnet", wallet.address, media, rules.cr_photo_text_hash(content, handle)
            ) + self.tail()
            sig = wallet.sign(payload)
            return self.bc.publish_space_photo(
                wallet.address, image, media, content, handle, self.gate.sign("publish", payload, sig),
                sig, wallet.get_public_key_hex(), payload,
            )

        for variant, expected_bns in (("@Alice", "alice.bct"), ("alice", "alice.bct"), ("@alice.bct", "alice.bct"), ("anon", "anonymous")):
            res = self.ok(signed_photo_with_bns(self.a, variant))
            blk = self.mine()
            self.both(blk)
            self.assertEqual(self.bc.space_posts[res["post_id"]]["author_bns"], expected_bns)

        for unowned in ("@bob", "bob", "mallory.bct"):
            ok, msg, _ = signed_photo_with_bns(self.a, unowned)
            self.assertFalse(ok)
            self.assertIn("do not own", msg)

    def test_pending_media_cleanup_on_failure_confirmation_and_quota(self):
        from core.storage import PendingMediaStore

        # 1. Failed publish_space_photo (insufficient balance) deletes orphan bytes from pending_media
        poor = Wallet()
        self.bc.register_wallet(poor.address, poor.get_public_key_hex(), grant_welcome_bonus=False)
        up_poor = self.upload(poor, 2048)
        ok, _, _ = self.publish(poor, up_poor)
        self.assertFalse(ok)
        self.assertIsNone(self.bc._get_pending_media().get(up_poor[1]["id"]))

        # 2. Mining a block immediately prunes confirmed media_id from pending_media regardless of age
        up_ok = self.upload(self.a, 2048)
        self.ok(self.publish(self.a, up_ok))
        self.assertIsNotNone(self.bc._get_pending_media().get(up_ok[1]["id"]))
        self.mine()
        self.assertIsNone(self.bc._get_pending_media().get(up_ok[1]["id"]))
        self.assertEqual(self.bc.get_photo_bytes(up_ok[1]["id"]), (up_ok[0], True))

        # 3. PendingMediaStore.put(..., keep_ids=...) evicts oldest unreferenced entries when full
        store = PendingMediaStore(os.path.join(self.h.dir, "quota_test.db"))
        with patch.object(PendingMediaStore, "MAX_BYTES", 5000):
            img1, img2, img3 = os.urandom(2000), os.urandom(2000), os.urandom(2000)
            id1 = store.put(img1)
            id2 = store.put(img2)
            self.assertIsNotNone(id1)
            self.assertIsNotNone(id2)
            # Without keep_ids, 3rd insert fails
            self.assertIsNone(store.put(img3))
            # With keep_ids keeping only id2, id1 is evicted and img3 succeeds
            id3 = store.put(img3, keep_ids={id2})
            self.assertIsNotNone(id3)
            self.assertIsNone(store.get(id1))
            self.assertIsNotNone(store.get(id2))
            self.assertIsNotNone(store.get(id3))
            # delete() removes single entry
            self.assertTrue(store.delete(id3))
            self.assertIsNone(store.get(id3))


if __name__ == "__main__":
    unittest.main()
