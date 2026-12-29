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
        self.assertTrue(endpoint.endswith("?local=1"), endpoint)
        self.asked.append((base_url, endpoint))
        photo_key = endpoint.rsplit("/", 1)[1].split("?", 1)[0]
        return self.network.get((base_url, photo_key))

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

    def test_p2p_photo_get_prevents_recursive_amplification_and_unknown_fetches(self):
        nd = self.nd
        nd.host, nd.port = "127.0.0.1", 0
        nd._p2p_server = None
        nd._running = True
        fetches = []
        nd.fetch_photo = lambda mid: fetches.append(mid) or (PHOTO if mid == pid(PHOTO) else None)
        nd.start_p2p_server()
        self.addCleanup(nd.stop)
        base = f"http://127.0.0.1:{nd.port}"
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def get_status(path):
            try:
                with opener.open(base + path, timeout=5) as r:
                    return r.status, r.read(), r.headers.get("Cache-Control", "")
            except urllib.error.HTTPError as he:
                try:
                    return he.code, he.read(), ""
                finally:
                    he.close()

        # 1. Peer ?local=1 request for unstored photo returns 404 without calling fetch_photo
        code, _, _ = get_status(f"/api/v1/photos/{pid(PHOTO)}?local=1")
        self.assertEqual((code, fetches), (404, []))

        # 2. Unknown photo_id not referenced on-chain returns 404 without calling fetch_photo
        unknown_id = pid(OTHER)
        code, _, _ = get_status(f"/api/v1/photos/{unknown_id}")
        self.assertEqual((code, fetches), (404, []))

        # 3. Known on-chain photo_id without ?local=1 triggers single fetch_photo
        code, body, cc = get_status(f"/api/v1/photos/{pid(PHOTO)}")
        self.assertEqual((code, body, cc, fetches), (200, PHOTO, "no-store", [pid(PHOTO)]))

        # 4. Once stored locally, ?local=1 returns 200 immutable without calling fetch_photo
        fetches.clear()
        nd._store_photo(pid(PHOTO), PHOTO)
        code, body, cc = get_status(f"/api/v1/photos/{pid(PHOTO)}?local=1")
        self.assertEqual((code, body, fetches), (200, PHOTO, []))
        self.assertIn("immutable", cc)

    def test_photo_upload_proxy_preserves_upstream_status_codes(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer

        next_reply = [422, json.dumps({"success": False, "message": "Rejected", "data": {"code": "photo_rejected"}}).encode()]

        class SeedStub(BaseHTTPRequestHandler):
            def do_POST(self):
                _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                code, raw = next_reply
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        seed = HTTPServer(("127.0.0.1", 0), SeedStub)
        threading.Thread(target=seed.serve_forever, daemon=True).start()
        self.addCleanup(seed.server_close)
        self.addCleanup(seed.shutdown)

        nd = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        nd.chain_lock = threading.Lock()
        nd.data_dir = nd.home_dir = self.dir
        nd.known_peers = {}
        nd.chain_by_index = {}
        nd.seed_url = f"http://127.0.0.1:{seed.server_port}"
        nd.host, nd.port = "127.0.0.1", 0
        nd._p2p_server = None
        nd._running = True
        nd.start_p2p_server()
        self.addCleanup(nd.stop)

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        mp_body = b"--bnd\r\nContent-Disposition: form-data; name=\"author\"\r\n\r\nBCT" + b"a" * 40 + b"\r\n--bnd--\r\n"

        def post_proxy():
            req = urllib.request.Request(
                f"http://127.0.0.1:{nd.port}/api/v1/photos",
                data=mp_body,
                headers={"Content-Type": "multipart/form-data; boundary=bnd"},
                method="POST",
            )
            try:
                with opener.open(req, timeout=5) as r:
                    return r.status, json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as he:
                try:
                    return he.code, json.loads(he.read().decode("utf-8"))
                finally:
                    he.close()

        for expected_code in (422, 423, 429, 503):
            next_reply[:] = [expected_code, json.dumps({"success": False, "message": f"err-{expected_code}"}).encode()]
            got_code, got_json = post_proxy()
            self.assertEqual(got_code, expected_code)
            self.assertEqual(got_json.get("message"), f"err-{expected_code}")
            self.assertNotIn("_http_code", got_json)

        # Non-dict JSON error payload from upstream must not crash do_POST with AttributeError
        next_reply[:] = [502, b"[]"]
        got_code, got_json = post_proxy()
        self.assertEqual(got_code, 502)
        self.assertFalse(got_json.get("success", True))

    def test_local_space_posts_attaches_photo_media_and_applies_reports(self):
        nd = self.nd
        nd.local_bns_state = lambda: ({}, {})
        author = "BCT" + "a" * 40
        rep1, rep2, rep3 = "BCT" + "1" * 40, "BCT" + "2" * 40, "BCT" + "3" * 40
        media = {"id": pid(PHOTO), "bytes": len(PHOTO), "codec": "jpeg", "w": 100, "h": 100}
        nd.chain_by_index = {
            0: block(0),
            1: {
                "index": 1, "hash": "h1", "transactions": [
                    {
                        "tx_type": "space_photo", "sender": author, "timestamp": 1000.0, "tx_hash": "tx1",
                        "extra_data": {"post_id": "photo_1", "content": "hi", "media": media, "gate": {"verdict": "publish"}},
                    },
                    {"tx_type": "photo_report", "sender": rep1, "extra_data": {"post_id": "photo_1"}},
                    {"tx_type": "photo_report", "sender": rep2, "extra_data": {"post_id": "photo_1"}},
                    {"tx_type": "photo_report", "sender": rep2, "extra_data": {"post_id": "photo_1"}},  # duplicate ignored
                ],
            },
        }
        posts = nd.local_space_posts()
        self.assertEqual(posts["photo_1"]["media"], media)
        self.assertEqual(posts["photo_1"]["reporters"], [rep1, rep2])
        self.assertFalse(posts["photo_1"]["blurred"])

        nd.chain_by_index[2] = {
            "index": 2, "hash": "h2", "transactions": [
                {"tx_type": "photo_report", "sender": rep3, "extra_data": {"post_id": "photo_1"}},
            ],
        }
        posts = nd.local_space_posts()
        self.assertEqual(posts["photo_1"]["reporters"], [rep1, rep2, rep3])
        self.assertTrue(posts["photo_1"]["blurred"])

    def test_reorg_clears_photos_missing_cache(self):
        nd = self.nd
        nd.chain_by_index = {0: block(0), 1: block(1, PHOTO), 2: block(2, OTHER)}
        nd.local_height = 3
        nd.snapshot_height = 0
        nd.snapshot_balances = {}
        nd.snapshot_nonces = {}
        nd._photos_scanned = 2
        nd._photos_missing = {pid(OTHER): None}
        nd._persist_local_chain = lambda: None
        nd.request = lambda _ep, **_kw: {"success": True, "data": {"blocks": [{"index": 0, "hash": "h0"}, {"index": 1, "hash": "h1"}]}}
        self.assertTrue(nd.reorg_to_common_ancestor())
        self.assertEqual(nd._photos_scanned, 1)
        self.assertIsNone(nd._photos_missing)

    def test_autonomous_p2p_block_uses_v4_proposer_reward_at_social_split_height(self):
        nd = self.nd
        nd.wallet_address = "BCT" + "f" * 40
        nd.blocks_mined = 0
        nd.gossip_block_to_peers = lambda _b: None
        nd.local_calc_balance_and_nonce = lambda _a: (1000.0, 0, {})
        nd.chain_by_index = {2000: {"index": 2000, "hash": "000" + "a" * 61, "transactions": []}}
        stored = []
        nd._verify_and_store_blocks = lambda blks: stored.extend(blks) or True

        class InstantMiner:
            def solve_pow(self, cand, **_kw):
                return True, 1, "0000" + "b" * 60, 1

        nd.miner_engine = InstantMiner()
        user_tx = {
            "sender": "BCT" + "1" * 40,
            "receiver": node_runner.TREASURY_ADDRESS,
            "amount": 0.10,
            "fee": 0.05,
            "net_amount": 0.05,
            "signature": "sig",
            "timestamp": 1000.0,
            "tx_type": "space_post",
            "extra_data": {"post_id": "p1", "content": "hi", "treasury_cut": 0.05},
        }
        with mock.patch.object(node_runner, "V4_CONSENSUS_HEIGHT", 2000), \
             mock.patch.object(node_runner, "SOCIAL_SPLIT_HEIGHT", 2000):
            blk = nd._mine_autonomous_p2p_block(user_tx)
        rew = [t for t in blk["transactions"] if t["tx_type"] == "mining_reward"]
        self.assertEqual(len(rew), 1)
        # pool = 0.05 (BLOCK_REWARD) + 0.05 (space_post fee) = 0.10 BCT; split_fee = 0.05 BCT
        # proposer = (0.05 * 45%) + (0.05 * 40%) = 0.0225 + 0.02 = 0.0425 BCT
        self.assertAlmostEqual(rew[0]["amount"], 0.0425, places=8)


if __name__ == "__main__":
    unittest.main()
