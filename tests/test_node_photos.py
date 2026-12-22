"""node_runner downloads, checks, stores and serves on-chain photos."""
import hashlib
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import node_runner

PHOTO = b"\xff\xd8\xff\xdb" + os.urandom(3000)
OTHER = b"\xff\xd8\xff\xdb" + os.urandom(3000)


def pid(data):
    return hashlib.sha256(data).hexdigest()


def block(index, *photos):
    return {"index": index, "hash": f"h{index}", "transactions": [
        {"tx_type": "space_photo", "extra_data": {"media": {"id": pid(p), "bytes": len(p), "codec": "jpeg", "w": 10, "h": 10}}}
        for p in photos]}


class TestNodePhotos(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        nd = self.nd = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        nd.chain_lock = threading.Lock()
        nd.data_dir = nd.home_dir = self.dir
        nd.known_peers = {"p": {"endpoint": "http://peer.example"}}
        nd.chain_by_index = {0: block(0), 1: block(1, PHOTO)}
        self.network, self.asked = {}, []
        nd.request = self.answer

    def answer(self, endpoint, base_url="", binary=False, **_kw):
        self.assertTrue(binary)
        self.asked.append((base_url, endpoint))
        return self.network.get((base_url, endpoint.rsplit("/", 1)[1]))

    def test_download_store_and_no_second_download(self):
        self.network["", pid(PHOTO)] = PHOTO
        self.assertEqual(self.nd.sync_photos(), 0)
        self.assertEqual(self.nd.read_photo(pid(PHOTO)), PHOTO)
        self.asked.clear()
        self.assertEqual(self.nd.sync_photos(), 0)
        self.assertEqual(self.asked, [])
        self.nd._photos_scanned = -1  # as after a restart
        self.assertEqual((self.nd.sync_photos(), self.asked), (0, []))

    def test_wrong_bytes_are_refused_and_a_peer_is_asked(self):
        self.network["", pid(PHOTO)] = OTHER
        self.assertEqual(self.nd.sync_photos(), 1)
        self.assertIsNone(self.nd.read_photo(pid(PHOTO)))
        self.network["http://peer.example", pid(PHOTO)] = PHOTO
        self.assertEqual(self.nd.sync_photos(), 0)

    def test_missing_photo_is_retried_and_does_not_stop_later_ones(self):
        self.assertEqual(self.nd.sync_photos(), 1)
        self.nd.chain_by_index[2] = block(2, OTHER)
        self.network["", pid(OTHER)] = OTHER
        self.assertEqual(self.nd.sync_photos(), 1)
        self.assertEqual(self.nd.read_photo(pid(OTHER)), OTHER)
        self.network["", pid(PHOTO)] = PHOTO
        self.assertEqual(self.nd.sync_photos(), 0)

    def test_damaged_file_is_downloaded_again(self):
        self.network["", pid(PHOTO)] = PHOTO
        self.nd.sync_photos()
        with open(self.nd._photo_path(pid(PHOTO)), "wb") as f:
            f.write(b"damaged")
        self.assertIsNone(self.nd.read_photo(pid(PHOTO)))
        self.nd._photos_scanned = -1
        self.assertEqual(self.nd.sync_photos(), 0)
        self.assertEqual(self.nd.read_photo(pid(PHOTO)), PHOTO)

    def test_no_attestation_without_the_photos(self):
        nd = self.nd
        nd.keys, nd.last_attested_index, nd.node_id, nd.wallet_address = {"private_key": "x", "public_key": "y"}, -1, "n", "W"
        nd._sign_auth = lambda msg: "sig"
        nd.blocks_attested = 0
        nd._attest_chain_context = lambda: ("mainnet", "g" * 16)
        sent = []
        nd.request = lambda endpoint, **kw: sent.append(endpoint) or {"success": True}
        nd.submit_latest_attestation()
        self.assertEqual(sent, [])
        nd._store_photo(pid(PHOTO), PHOTO)
        nd.submit_latest_attestation()
        self.assertEqual(sent, ["/api/v1/nodes/attest"])

    def test_no_mining_on_unavailable_photos(self):
        nd = self.nd
        nd.keys, nd.wallet_address, nd.miner_address, nd.node_id = {"private_key": "x"}, "", "", "n"
        template = {"success": True, "data": block(2, OTHER)}
        nd.request = lambda endpoint, **kw: None if kw.get("binary") else template
        nd.miner_engine = mock.Mock()
        self.assertFalse(nd.mine_template_locally())
        nd.miner_engine.solve_pow.assert_not_called()

    def test_photo_types(self):
        kind = node_runner._photo_content_type
        self.assertEqual(kind(PHOTO), "image/jpeg")
        self.assertEqual(kind(b"RIFF\0\0\0\0WEBPVP8 "), "image/webp")
        self.assertEqual([kind(x) for x in (None, b"", b"<html><script>", b"RIFF\0\0\0\0WAVEfmt ")], [""] * 4)


if __name__ == "__main__":
    unittest.main()
