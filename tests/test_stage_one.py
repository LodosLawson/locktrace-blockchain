import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.blockchain import Blockchain, RELEASE_AUTHORITY_PUBKEY
from core.storage import SQLiteStorage
from core.uiv2_integrity import FILES, MANIFEST, release_status
from config import Config


class StageOneTests(unittest.TestCase):
    def test_signed_inventory(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            for name in (*FILES, MANIFEST):
                dest = Path(tmp) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / name, dest)
            args = (tmp, Config.PROTOCOL_VERSION, RELEASE_AUTHORITY_PUBKEY)
            self.assertTrue(release_status(*args))
            self.assertFalse(release_status(tmp, "wrong", RELEASE_AUTHORITY_PUBKEY))
            asset = Path(tmp) / FILES[0]
            asset.write_bytes(asset.read_bytes() + b" ")
            self.assertFalse(release_status(*args))
            asset.unlink()
            self.assertFalse(release_status(*args))

    def test_profile_append_rollback_and_owner_refresh(self):
        chain = Blockchain.__new__(Blockchain)
        tx = SimpleNamespace(sender="a", receiver="a", extra_data={"author": "b", "target": "b"})
        chain.chain = [SimpleNamespace(index=0, hash="first", transactions=[tx] * 31)]
        self.assertEqual(chain._profile_history("a")[0], 31)
        self.assertEqual(len(chain._profile_history("b")[1]), 30)
        chain.chain.append(SimpleNamespace(index=1, hash="next", transactions=[tx]))
        self.assertEqual(chain._profile_history("a")[0], 32)
        chain.chain[-1] = SimpleNamespace(index=1, hash="fork", transactions=[])
        self.assertEqual(chain._profile_history("a")[0], 31)
        chain.chain.clear()
        self.assertEqual(chain._profile_history("a")[0], 0)
        chain.bns_records = {"handle": {"owner": "a"}}
        self.assertEqual(chain._owned_names("a"), ["handle"])
        chain.bns_records = {"handle": {"owner": "b"}}
        self.assertEqual(chain._owned_names("a"), [])

    def test_search_before_pagination(self):
        chain = Blockchain.__new__(Blockchain)
        chain.lock = threading.RLock()
        chain._load_state = lambda: None
        chain._serialize_space_post_public = lambda p, **kw: p["timestamp"]
        chain.space_posts = {i: dict(timestamp=i, content="#topic $asset", author="private",
                                     is_anonymous=True) for i in range(5)}
        page = chain.get_space_feed_page(limit=1, offset=1, feed_type="latest", query="$ASSET", start=1, end=4)
        self.assertEqual((page["posts"], page["total"], page["has_more"]), ([2], 3, True))
        self.assertEqual(chain.get_space_feed_page(query="private")["total"], 0)
        chain.space_posts[1].update(is_anonymous=False, author_bns="public.bct")
        self.assertEqual(chain.get_space_feed_page(query="@public")["total"], 1)

    def test_room_reply_and_sender_paid_transfer_projection(self):
        from core.blockchain import Transaction
        author = "BCT2d95e757de76d7583061bf781f31662d190995c4"
        owner = "BCT9cd50f71714243788fdfc8ad016ad73bed4a5860"
        payment = Transaction(owner, author, 3, 0.03, extra_data={"fee_mode": "sender_pays"})
        initial = payment.to_dict()
        self.assertEqual(Blockchain._wallet_activity(payment.to_dict(), owner)["balance_delta_units"], "-303000000")
        self.assertEqual(Blockchain._wallet_activity(payment.to_dict(), author)["net_amount"], 3)
        self.assertEqual(payment.to_dict(), initial)
        reply = Transaction(owner, "pool", 0.05, 0.01, tx_type="room_reply", extra_data={
            "topic_author": author, "topic_author_cut": 0.01,
            "room_creator": owner, "room_creator_cut": 0.01, "treasury_cut": 0.02})
        self.assertEqual(Blockchain._wallet_activity(reply.to_dict(), owner)["balance_delta_units"], "-4000000")
        self.assertEqual(Blockchain._wallet_activity(reply.to_dict(), author)["royalty_amount"], 0.01)
        self.assertIsNone(Blockchain._wallet_activity(reply.to_dict(), "other"))
        storage = SQLiteStorage(":memory:")
        conn = storage._connect()
        conn.execute("INSERT INTO tx_lookup VALUES (?,?,?,?,?,?,?,?,?)",
                     (reply.hash(), 1480, owner, reply.receiver, reply.amount, reply.fee, reply.tx_type,
                      reply.timestamp, json.dumps(reply.extra_data)))
        conn.commit()
        self.assertEqual(len(storage.get_transactions_for_address(author)), 1)
        storage._json_lookup = False
        self.assertEqual(len(storage.get_transactions_for_address(author)), 1)

    def test_missing_bns_tier(self):
        chain = Blockchain.__new__(Blockchain)
        chain.lock = threading.RLock()
        chain._load_state = lambda: None
        name = "ltqa1474.bct"
        chain.bns_records = {name: {"name": name, "tier": ""}}
        self.assertEqual(chain.bns_lookup(name)["tier"], chain.get_bns_pricing(name)["tier"])

    def test_sql_history(self):
        storage = SQLiteStorage(":memory:")
        conn = storage._connect()
        for i, extra in enumerate([{"author": "a"}, {"target": "a"}, {"nested": {"target": "a"}}]):
            conn.execute("INSERT INTO tx_lookup VALUES (?,?,?,?,?,?,?,?,?)",
                         (str(i), i, "b", "c", 0, 0, "transfer", i, json.dumps(extra, separators=(",", ":"))))
        conn.commit()
        queries = []
        conn.set_trace_callback(queries.append)
        rows = storage.get_transactions_for_address("a")
        if storage._json_lookup:
            self.assertEqual(len(rows), 2)
            query = next(q for q in queries if "FROM tx_lookup" in q)
            plan = " ".join(row[3] for row in conn.execute("EXPLAIN QUERY PLAN " + query))
            self.assertIn("idx_tx_lookup_author", plan)
            self.assertIn("idx_tx_lookup_target", plan)
