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
