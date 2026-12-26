# -*- coding: utf-8 -*-
"""Tests for the automatic photo rules and the photo API."""

import hashlib
import io
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

import core.consensus_rules as rules
import core.photo_moderation as pm
import node_runner
from config import Config
from core.photo_format import PhotoFormatError, describe_photo
from core.photo_gate import PhotoGate
from core.wallet import Wallet
from tests.test_v237_consensus_rules_parity import _ChainHarness

PRINT_A = "a5c3f00f5a3c0ff0"
PRINT_B = "5a3c0ff0a5c3f00f"
CLEAN = {"sexual_full": 0.02, "sexual_crop": 0.1, "gore_full": 0.02, "fingerprints": [PRINT_B], "size": [640, 480]}
SEXUAL = {"sexual_full": 0.97, "sexual_crop": 0.97, "gore_full": 0.02, "fingerprints": [PRINT_A], "size": [640, 480]}
GORE = {"sexual_full": 0.02, "sexual_crop": 0.02, "gore_full": 0.9, "fingerprints": [PRINT_B], "size": [640, 480]}


class FakeCheck:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def check(self, _raw):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return dict(self.result)


def jpeg(seed=0, size=2000, w=640, h=480, extra=b""):
    head = b"\xff\xd8" + extra + b"\xff\xc0\x00\x11\x08" + h.to_bytes(2, "big") + w.to_bytes(2, "big") + b"\x03" * 10
    return head + b"\xff\xda" + seed.to_bytes(4, "big") + b"\x11" * size + b"\xff\xd9"


def webp(chunk=b"", flags=None):
    if flags is None:
        flags = 0
        if b"ICCP" in chunk:
            flags |= 0x20
        if b"ALPH" in chunk:
            flags |= 0x10
    body = b"WEBPVP8X\x0a\x00\x00\x00" + bytes([flags, 0, 0, 0]) + b"\x7f\x02\x00\xdf\x01\x00" + chunk + b"VP8 \x04\x00\x00\x00data"
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def simple_webp(chunk_id=b"VP8 ", payload=None, pad_byte=b"\x00", extra_chunk=b""):
    if payload is None:
        # Valid VP8 keyframe header for 640x480
        payload = b"\x00\x00\x00\x9d\x01\x2a" + (640).to_bytes(2, "little") + (480).to_bytes(2, "little")
    pad = pad_byte if len(payload) % 2 == 1 else b""
    body = b"WEBP" + chunk_id + len(payload).to_bytes(4, "little") + payload + pad + extra_chunk
    return b"RIFF" + len(body).to_bytes(4, "little") + body


class TestPhotoRules(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.rules = pm.PhotoRulesStore(os.path.join(self.tmp.name, "beta.db"))

    def test_decision_limits(self):
        self.assertEqual(pm.decide(CLEAN, False), "publish")
        self.assertEqual(pm.decide(SEXUAL, False), "reject")
        self.assertEqual(pm.decide(GORE, False), "blur")
        self.assertEqual(pm.decide({**CLEAN, "sexual_crop": 0.95}, False), "reject")
        borderline = {**CLEAN, "sexual_full": 0.3}
        self.assertEqual(pm.decide(borderline, False), "publish")
        self.assertEqual(pm.decide(borderline, True), "reject")
        self.assertEqual(pm.decide(CLEAN, True), "publish", "similarity alone must not reject")

    def test_five_free_rejections_then_fee_kept_and_pauses(self):
        now = 1_000_000.0
        for i in range(1, 6):
            out = self.rules.record_rejection("W", f"m{i}", PRINT_A, fee_bct=60.1, now=now + i)
            self.assertEqual((out["free_left"], out["pause_seconds"], out["fee_returned"]), (5 - i, 0, True))
        self.assertIn("used all penalty-free", pm.rejection_message(out))
        self.assertEqual(self.rules.paused_seconds("W", now + 6), 0)

        sixth = self.rules.record_rejection("W", "m6", PRINT_A, now=now + 10)
        self.assertEqual((sixth["pause_seconds"], sixth["fee_returned"]), (15 * 60, False))
        self.assertEqual(self.rules.paused_seconds("W", now + 10), 15 * 60)
        self.assertEqual(self.rules.paused_seconds("W", now + 10 + 15 * 60), 0)
        self.assertEqual(self.rules.paused_seconds("OTHER", now + 10), 0)

        seventh = self.rules.record_rejection("W", "m7", PRINT_A, now=now + 2000)
        self.assertEqual(seventh["pause_seconds"], 24 * 3600)
        later = self.rules.record_rejection("W", "m8", PRINT_A, now=now + 2000 + 31 * 24 * 3600)
        self.assertEqual(later["pause_seconds"], 15 * 60, "old penalties expire after 30 days")

    def test_similarity_matches_edits_only(self):
        self.rules.record_rejection("W", "m", PRINT_A)
        near = f"{int(PRINT_A, 16) ^ 0b1011:016x}"
        self.assertTrue(self.rules.is_similar_to_rejected([near]))
        self.assertFalse(self.rules.is_similar_to_rejected([PRINT_B]))
        self.rules.record_rejection("W", "flat", "0" * 16)
        self.assertFalse(self.rules.is_similar_to_rejected(["0" * 16]), "plain images must not match each other")


class TestPhotoCheckClient(unittest.TestCase):
    def test_only_local_addresses(self):
        for url in ("http://example.com", "https://127.0.0.1:1", "http://127.0.0.1.example.com", "file:///etc/passwd"):
            with self.assertRaises(ValueError):
                pm.PhotoCheckClient(url)

    def _client(self, status, body):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        httpd = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return pm.PhotoCheckClient(f"http://127.0.0.1:{httpd.server_port}")

    def test_good_and_bad_answers(self):
        self.assertEqual(self._client(200, json.dumps(SEXUAL).encode()).check(b"x")["sexual_full"], 0.97)
        with self.assertRaises(pm.PhotoCheckInvalid):
            self._client(422, b"{}").check(b"x")
        for status, body in (
            (500, b"{}"),
            (200, b"not json"),
            (200, b"[]"),
            (200, json.dumps({**CLEAN, "sexual_full": float("nan")}).encode()),
            (200, json.dumps({**CLEAN, "fingerprints": []}).encode()),
        ):
            with self.assertRaises(pm.PhotoCheckUnavailable):
                self._client(status, body).check(b"x")

    def test_service_not_running(self):
        with self.assertRaises(pm.PhotoCheckUnavailable):
            pm.PhotoCheckClient("http://127.0.0.1:9").check(b"x")


class TestPhotoFormat(unittest.TestCase):
    def test_size_is_read_from_the_file(self):
        self.assertEqual(describe_photo(jpeg(), "a" * 64),
                         {"id": "a" * 64, "bytes": len(jpeg()), "codec": "jpeg", "w": 640, "h": 480})

    def test_color_profile_is_allowed(self):
        # Chrome adds one to every WebP it creates.
        self.assertEqual(describe_photo(webp(b"ICCP\x04\x00\x00\x00icc!"), "a" * 64)["codec"], "webp")
        self.assertEqual(describe_photo(jpeg(extra=b"\xff\xe2\x00\x10ICC_PROFILE\x00\x01\x01"), "a" * 64)["codec"], "jpeg")

    def test_refused_files(self):
        exif = b"\xff\xe1\x00\x10Exif\x00\x00GPS12345"
        webp_exif = b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x08\x00\x00\x00" + b"\x01" * 40
        for bad in (b"", b"hello" * 20, b"<svg onload=alert(1)>" * 9, jpeg(w=2561), jpeg(w=2000, h=2000), jpeg(w=0),
                    jpeg(size=256 * 1024), jpeg(extra=exif), webp_exif, jpeg() + b"PK\x03\x04hidden", jpeg() + jpeg(),
                    jpeg(extra=b"\xff\xed\x00\x18Photoshop 3.0\x00Istanbul"), jpeg(extra=b"\xff\xfe\x00\x06note"),
                    webp() + b"more", webp(b"EXIF\x04\x00\x00\x00GPS!"), webp(b"junk\x04\x00\x00\x00data")):
            with self.assertRaises(PhotoFormatError):
                describe_photo(bad, "a" * 64)

    def test_crafted_16_byte_and_truncated_jpegs_never_crash(self):
        crafted_16 = b"\xff\xd8\xff\xdb\x00\x0b" + (b"A" * 9) + b"\xff"
        self.assertEqual(len(crafted_16), 16)
        truncated_cases = (
            crafted_16,
            b"\xff\xd8\xff\xe0\x00\x0b" + (b"A" * 9) + b"\xff",
            b"\xff\xd8" + (b"\xff" * 14),
            b"\xff\xd8\xff\xdb\x00\xff" + (b"\x00" * 12),
            b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x10\x00\x10" + (b"\x03" * 10) + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00abc",
            b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x10\x00\x10" + (b"\x03" * 10) + b"\xff\xd9",
        )
        for raw in truncated_cases:
            with self.assertRaises(PhotoFormatError):
                describe_photo(raw, "a" * 64)

    def test_app0_app2_app14_bounds_and_progressive_multi_sos_scans(self):
        valid_jfif = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        valid_adobe = b"\xff\xee\x00\x0eAdobe\x00d\x00\x00\x00\x00\x01"
        self.assertEqual(describe_photo(jpeg(extra=valid_jfif + valid_adobe), "a" * 64)["codec"], "jpeg")

        # Reject non-JFIF APP0, oversized JFIF APP0 (hidden thumbnail/payload), oversized APP14, and oversized APP2 ICC
        oversized_jfif = b"\xff\xe0\x00\x14JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00ABCD"
        non_jfif_app0 = b"\xff\xe0\x00\x10JFXX\x00\x10" + (b"\x00" * 8)
        nonzero_thumb_jfif = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x01\x01"
        oversized_adobe = b"\xff\xee\x00\x12Adobe\x00d\x00\x00\x00\x00\x01HIDE"
        huge_icc_payload = b"ICC_PROFILE\x00\x01\x01" + (b"\x00" * 8200)
        oversized_icc = b"\xff\xe2" + (len(huge_icc_payload) + 2).to_bytes(2, "big") + huge_icc_payload
        for extra in (oversized_jfif, non_jfif_app0, nonzero_thumb_jfif, oversized_adobe, oversized_icc):
            with self.assertRaises(PhotoFormatError):
                describe_photo(jpeg(extra=extra), "a" * 64)

        # Progressive JPEG (SOF2 0xFFC2) with 2 SOS scans, byte stuffing (0xFF00), and RST0 (0xFFD0)
        sof2 = b"\xff\xc2\x00\x11\x08" + (480).to_bytes(2, "big") + (640).to_bytes(2, "big") + (b"\x03" * 10)
        dht = b"\xff\xc4\x00\x06\x00\x01\x02\x03"
        sos1 = b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\x12\xff\x00\x34\xff\xd0\x56"
        sos2 = b"\xff\xda\x00\x08\x01\x01\x01\x10\x3f\x00" + (b"\x22" * 64)
        clean_prog = b"\xff\xd8" + valid_jfif + sof2 + dht + sos1 + dht + sos2 + b"\xff\xd9"
        self.assertEqual(describe_photo(clean_prog, "a" * 64),
                         {"id": "a" * 64, "bytes": len(clean_prog), "codec": "jpeg", "w": 640, "h": 480})

        # Progressive JPEG hiding COM (0xFE) or EXIF (0xE1) between SOS scans must be rejected
        for hidden in (b"\xff\xfe\x00\x08secret", b"\xff\xe1\x00\x10Exif\x00\x00GPS12345"):
            dirty_prog = b"\xff\xd8" + sof2 + dht + sos1 + hidden + sos2 + b"\xff\xd9"
            with self.assertRaises(PhotoFormatError):
                describe_photo(dirty_prog, "a" * 64)

    def test_webp_strict_chunk_order_flags_pad_and_iccp_bounds(self):
        # Valid simple WebP (even and odd payload with 0x00 pad)
        self.assertEqual(describe_photo(simple_webp(), "a" * 64)["codec"], "webp")
        odd_vp8 = b"\x00\x00\x00\x9d\x01\x2a" + (640).to_bytes(2, "little") + (480).to_bytes(2, "little") + b"\x01"
        self.assertEqual(describe_photo(simple_webp(payload=odd_vp8, pad_byte=b"\x00"), "a" * 64)["codec"], "webp")

        # Valid extended WebP with ICCP + ALPH + VP8 in strict order
        iccp = b"ICCP\x04\x00\x00\x00icc!"
        alph = b"ALPH\x04\x00\x00\x00alph"
        self.assertEqual(describe_photo(webp(iccp + alph, flags=0x30), "a" * 64)["codec"], "webp")

        # Smuggling & spec violations must be rejected
        bad_cases = [
            # Simple WebP with non-zero pad byte
            simple_webp(payload=odd_vp8, pad_byte=b"\x42"),
            # Simple WebP with trailing chunk
            simple_webp(extra_chunk=b"ICCP\x04\x00\x00\x00icc!"),
            # VP8X with animation/XMP/EXIF flags set
            webp(flags=0x02),
            webp(flags=0x04),
            webp(flags=0x08),
            # ICCP present without 0x20 flag
            webp(iccp, flags=0x00),
            # ALPH present without 0x10 flag
            webp(alph, flags=0x00),
            # ICCP > 8192 bytes
            webp(b"ICCP" + (8193).to_bytes(4, "little") + (b"x" * 8193) + b"\x00", flags=0x20),
            # Duplicate ICCP
            webp(iccp + iccp, flags=0x20),
            # Wrong order: ALPH before ICCP
            webp(alph + iccp, flags=0x30),
            # Trailing VP8 chunk after VP8
            b"RIFF" + (len(b"WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00\x7f\x02\x00\xdf\x01\x00VP8 \x04\x00\x00\x00dataVP8 \x04\x00\x00\x00evil")).to_bytes(4, "little")
            + b"WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00\x7f\x02\x00\xdf\x01\x00VP8 \x04\x00\x00\x00dataVP8 \x04\x00\x00\x00evil",
            # Non-zero pad byte in VP8X ICCP chunk
            webp(b"ICCP\x03\x00\x00\x00icc\xff", flags=0x20),
        ]
        for bad in bad_cases:
            with self.assertRaises(PhotoFormatError):
                describe_photo(bad, "a" * 64)


class TestPhotoApi(unittest.TestCase):
    def setUp(self):
        import server

        self.h = _ChainHarness()
        self.bc, self.a, self.b = self.h.bc, self.h.w["alice"], self.h.w["bob"]
        self.check = FakeCheck(CLEAN)
        gate = PhotoGate(Wallet()._priv_hex)
        patches = self.h.patches() + [
            mock.patch.object(rules, "CR_PHOTO_GATE_KEYS", (gate.public_key,)),
            mock.patch.object(node_runner, "CR_PHOTO_GATE_KEYS", (gate.public_key,)),
            mock.patch.object(Config, "SOCIAL_SPLIT_HEIGHT", self.h.v3),
            mock.patch.object(node_runner, "SOCIAL_SPLIT_HEIGHT", self.h.v3),
            mock.patch.object(server, "blockchain", self.bc),
            mock.patch.object(server, "_PHOTO_CHECK", self.check),
            mock.patch.object(server, "_PHOTO_GATE", (True, gate)),
            mock.patch.object(server, "_PHOTO_RULES", None),
            mock.patch.object(server, "check_rate_limit", lambda *a, **k: True),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.server, self.client = server, server.app.test_client()

    def sign(self, wallet, payload, age=0):
        ts, nonce = int(time.time()) - age, self.bc.get_account_nonce(wallet.address)
        return {"public_key": wallet.get_public_key_hex(), "signature": wallet.sign(f"{payload}:{ts}:{nonce}"),
                "timestamp": str(ts), "nonce": str(nonce)}

    def upload(self, wallet, image, content="hello", signer=None, sent_content=None):
        media = describe_photo(image, hashlib.sha256(image).hexdigest())
        payload = rules.cr_photo_payload("mainnet", wallet.address, media, rules.cr_photo_text_hash(content))
        form = {"author": wallet.address, "content": sent_content or content, **self.sign(signer or wallet, payload)}
        return self.client.post("/api/v1/photos", data={**form, "photo": (io.BytesIO(image), "p")},
                                content_type="multipart/form-data")

    def feed(self):
        return self.client.get("/api/v1/space/feed?feed_type=latest").get_json()["data"]["posts"]

    def test_published_photo_reaches_the_chain_and_the_feed(self):
        image = jpeg(1)
        res = self.upload(self.a, image, "my caption")
        self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
        post = self.feed()[0]
        self.assertEqual((post["content"], post["blurred"], post["reports_count"]), ("my caption", False, 0))
        self.assertNotIn("reporters", post)
        url = "/api/v1/photos/" + post["media"]["id"]
        waiting = self.client.get(url)
        self.assertEqual((waiting.data, waiting.headers["Cache-Control"]), (image, "no-store"))
        blk = self.bc.mine_pending_block()
        self.assertEqual((self.h.core_valid(), self.h.node_valid(blk)), (True, True))
        got = self.client.get(url)
        self.assertEqual((got.data, got.mimetype), (image, "image/jpeg"))
        self.assertIn("immutable", got.headers["Cache-Control"])
        self.assertEqual(self.client.get(url, headers={"If-None-Match": got.headers["ETag"]}).status_code, 304)

    def test_signature_binds_photo_text_and_wallet(self):
        self.assertIn(self.upload(self.a, jpeg(2), signer=self.b).status_code, (401, 403))
        self.assertEqual(self.upload(self.a, jpeg(2), content="signed", sent_content="other").status_code, 403)
        res = self.client.post("/api/v1/photos", data={"photo": (io.BytesIO(jpeg(2)), "p"), "author": self.a.address},
                               content_type="multipart/form-data")
        self.assertIn(res.status_code, (400, 401))
        self.assertEqual((self.check.calls, self.feed()), (0, []), "unsigned uploads must not reach the photo check")

    def test_line_breaks_and_joined_emoji_in_captions(self):
        # A browser turns the line break of a form field into CRLF after the wallet signed it.
        res = self.upload(self.a, jpeg(9), "first\nfamily \U0001f468\u200d\U0001f469\u200d\U0001f467", sent_content="first\r\nfamily \U0001f468\u200d\U0001f469\u200d\U0001f467")
        self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
        self.assertTrue(self.feed()[0]["content"].startswith("first\nfamily"))
        self.assertEqual(self.upload(self.a, jpeg(9), "hid\u200dden").status_code, 400)

    def test_file_that_lies_about_its_size(self):
        self.check.result = {**CLEAN, "size": [2000, 1400]}
        self.assertEqual((self.upload(self.a, jpeg(9)).status_code, self.feed()), (400, []))

    def test_photos_do_not_use_up_the_general_request_limit(self):
        asked = []
        with mock.patch.object(self.server, "check_rate_limit", lambda scope, **k: asked.append(scope) or True):
            self.client.get("/api/v1/photos/" + "0" * 64)
            self.client.get("/api/v1/space/feed")
        self.assertEqual(asked[0], "photo_read")
        self.assertIn("api_v1_global_get", asked[1:])

    def test_gore_is_blurred(self):
        self.check.result = GORE
        self.assertEqual(self.upload(self.a, jpeg(3)).status_code, 201)
        self.assertTrue(self.feed()[0]["blurred"])

    def test_nothing_happens_while_the_check_is_down(self):
        self.check.result = pm.PhotoCheckUnavailable("down")
        before = self.bc.verify_and_recalc_units(self.a.address)
        self.assertEqual(self.upload(self.a, jpeg(4)).status_code, 503)
        self.assertEqual((self.feed(), self.bc.verify_and_recalc_units(self.a.address)), ([], before))

    def test_closed_without_accepted_key_or_before_start(self):
        for p in (mock.patch.object(rules, "CR_PHOTO_GATE_KEYS", ()), mock.patch.object(Config, "SOCIAL_SPLIT_HEIGHT", 10 ** 9)):
            with p:
                self.assertFalse(self.client.get("/api/v1/photos/config").get_json()["data"]["open"])
                self.assertEqual(self.upload(self.a, jpeg(5)).status_code, 503)
        self.assertTrue(self.client.get("/api/v1/photos/config").get_json()["data"]["open"])

    def test_five_free_rejections_then_fee_and_pause(self):
        self.check.result = SEXUAL
        before = self.bc.verify_and_recalc_units(self.a.address)
        for i in range(5):
            res = self.upload(self.a, jpeg(10 + i))
            self.assertEqual((res.status_code, res.get_json()["data"]["fee_returned"]), (422, True))
        self.assertEqual(self.bc.verify_and_recalc_units(self.a.address), before)
        res = self.upload(self.a, jpeg(15))
        self.assertEqual((res.status_code, res.get_json()["data"]["fee_returned"]), (422, False))
        self.assertIn("2.10 BCT was charged", res.get_json()["message"])
        self.assertEqual(before - self.bc.verify_and_recalc_units(self.a.address), 210_000_000)
        blk = self.bc.mine_pending_block()
        self.assertEqual((self.h.core_valid(), self.h.node_valid(blk)), (True, True))
        self.check.result, calls = CLEAN, self.check.calls
        self.assertEqual(self.upload(self.a, jpeg(16)).status_code, 423, "429 answers would get the IP address blocked")
        self.assertEqual(self.check.calls, calls, "paused wallets must not use the photo check")
        self.assertEqual(self.upload(self.b, jpeg(16)).status_code, 201)
        self.assertEqual(self.client.get("/api/v1/photos/" + hashlib.sha256(jpeg(15)).hexdigest()).status_code, 404)

    def test_poor_wallet_is_told_the_price(self):
        poor = Wallet()
        self.bc.register_wallet(poor.address, poor.get_public_key_hex(), grant_welcome_bonus=False)
        res = self.upload(poor, jpeg(6))
        self.assertEqual((res.status_code, self.check.calls), (400, 0))
        self.assertIn("2.10 BCT", res.get_json()["message"])

    def test_report_and_replay(self):
        pid = self.upload(self.a, jpeg(7)).get_json()["data"]["post_id"]
        self.bc.mine_pending_block()
        url = f"/api/v1/photos/{pid}/report"

        def body(w, age=0):
            return {"reporter": w.address, **self.sign(w, f"PHOTO_REPORT:mainnet:{w.address}:{pid}", age)}
        self.assertEqual(self.client.post(url, json=body(self.a)).status_code, 400)
        mine = body(self.b)
        self.assertEqual(self.client.post(url, json=mine).get_json()["data"]["cost"], 2.0)
        self.assertNotEqual(self.client.post(url, json=mine).status_code, 200)
        self.assertEqual(self.client.post(url, json=body(self.b, age=5)).status_code, 400)
        self.assertEqual(self.feed()[0]["reports_count"], 1)

    def test_operator_can_withhold_a_photo(self):
        self.upload(self.a, jpeg(8))
        mid = self.feed()[0]["media"]["id"]
        with open(os.path.join(self.h.dir, "withheld_photos.txt"), "w") as f:
            f.write(f"# reason\n{mid}  # removed\n")
        self.assertEqual(self.client.get("/api/v1/photos/" + mid).status_code, 451)
        self.assertTrue(self.bc.is_chain_valid())

    def test_crafted_16_byte_jpeg_upload_returns_400_not_500(self):
        crafted_16 = b"\xff\xd8\xff\xdb\x00\x0b" + (b"A" * 9) + b"\xff"
        res = self.client.post(
            "/api/v1/photos",
            data={"photo": (io.BytesIO(crafted_16), "bad.jpg"), "author": self.a.address},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 400)

    def test_prevalidation_rejects_bad_caption_and_bns_before_ai_check(self):
        calls_before = self.check.calls
        res = self.upload(self.a, jpeg(20), "bad\u200dtext")
        self.assertEqual((res.status_code, self.check.calls), (400, calls_before))

        image = jpeg(21)
        media = describe_photo(image, hashlib.sha256(image).hexdigest())
        bad_bns = "alice\nbob"
        payload = rules.cr_photo_payload("mainnet", self.a.address, media, rules.cr_photo_text_hash("ok", bad_bns))
        form = {"author": self.a.address, "content": "ok", "bns_name": bad_bns, **self.sign(self.a, payload)}
        res2 = self.client.post("/api/v1/photos", data={**form, "photo": (io.BytesIO(image), "p")},
                                content_type="multipart/form-data")
        self.assertEqual((res2.status_code, self.check.calls), (400, calls_before))

    def test_concurrent_same_wallet_upload_returns_429(self):
        entered = threading.Event()
        release = threading.Event()

        class BlockingCheck:
            def check(self, _raw):
                entered.set()
                release.wait(timeout=5)
                return dict(CLEAN)

        with mock.patch.object(self.server, "_PHOTO_CHECK", BlockingCheck()):
            results = []
            def worker():
                results.append(self.upload(self.a, jpeg(30), "first").status_code)
            t = threading.Thread(target=worker)
            t.start()
            self.assertTrue(entered.wait(timeout=5))
            res2 = self.upload(self.a, jpeg(31), "second")
            release.set()
            t.join(timeout=5)
            self.assertEqual(res2.status_code, 429)
            self.assertIn("already in progress", res2.get_json()["message"])
            self.assertEqual(results, [201])

    def test_failed_penalty_charge_escalates_pause_to_24h(self):
        self.check.result = SEXUAL
        for i in range(5):
            self.assertEqual(self.upload(self.a, jpeg(40 + i)).status_code, 422)
        with mock.patch.object(self.bc, "charge_photo_penalty", return_value=(False, "Insufficient balance", None)):
            res = self.upload(self.a, jpeg(46))
        self.assertEqual(res.status_code, 422)
        data = res.get_json()["data"]
        self.assertTrue(data["fee_returned"])
        self.assertGreaterEqual(data["pause_seconds"], pm.NEXT_PAUSE_SECONDS)
        self.assertGreater(self.server._get_photo_rules().paused_seconds(self.a.address), pm.FIRST_PAUSE_SECONDS)

    def test_photo_config_rate_limit_and_withheld_cache(self):
        asked = []
        with mock.patch.object(self.server, "check_rate_limit", lambda scope, **k: asked.append(scope) or True):
            self.assertEqual(self.client.get("/api/v1/photos/config").status_code, 200)
        self.assertIn("photo_config", asked)

        mid1 = "1" * 64
        mid2 = "2" * 64
        wpath = os.path.join(self.h.dir, "withheld_photos.txt")
        with open(wpath, "w") as f:
            f.write(mid1 + "\n")
        self.assertTrue(self.server._photo_is_withheld(mid1))
        self.assertFalse(self.server._photo_is_withheld(mid2))
        with open(wpath, "w") as f:
            f.write(mid1 + "\n" + mid2 + "\n")
        self.assertTrue(self.server._photo_is_withheld(mid2))

    def test_photo_ai_token_and_slowloris_deadline(self):
        import importlib
        import socket
        import sys
        import types
        import urllib.error
        import urllib.request

        stubs = {}
        if "numpy" not in sys.modules:
            try:
                importlib.import_module("numpy")
            except ModuleNotFoundError:
                fake_np = mock.MagicMock()
                stubs["numpy"] = fake_np
        if "PIL" not in sys.modules:
            try:
                importlib.import_module("PIL")
            except ModuleNotFoundError:
                fake_pil = types.ModuleType("PIL")
                fake_image = types.ModuleType("PIL.Image")
                fake_image.MAX_IMAGE_PIXELS = None
                fake_image.Image = object
                fake_cms = types.ModuleType("PIL.ImageCms")
                fake_cms.createProfile = lambda _name: object()
                fake_ops = types.ModuleType("PIL.ImageOps")
                fake_pil.Image = fake_image
                fake_pil.ImageCms = fake_cms
                fake_pil.ImageOps = fake_ops
                stubs["PIL"] = fake_pil
                stubs["PIL.Image"] = fake_image
                stubs["PIL.ImageCms"] = fake_cms
                stubs["PIL.ImageOps"] = fake_ops

        with mock.patch.dict(sys.modules, stubs):
            sys.modules.pop("core.photo_ai_service", None)
            ais = importlib.import_module("core.photo_ai_service")
            self.addCleanup(sys.modules.pop, "core.photo_ai_service", None)

        self.assertEqual(ais.Image.MAX_IMAGE_PIXELS, ais.MAX_PIXELS)

        class DummyHandler(ais._Handler):
            pass

        with mock.patch.object(ais, "analyze", return_value=CLEAN), \
             mock.patch.object(ais, "BODY_READ_DEADLINE_SECONDS", 0.25), \
             mock.patch.dict(os.environ, {"PHOTO_AI_TOKEN": "s3cr3t-token"}):
            httpd = HTTPServer(("127.0.0.1", 0), DummyHandler)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            self.addCleanup(httpd.server_close)
            self.addCleanup(httpd.shutdown)
            port = httpd.server_port

            # Matching token via PhotoCheckClient succeeds
            client = pm.PhotoCheckClient(f"http://127.0.0.1:{port}")
            self.assertEqual(client.check(b"abc")["sexual_full"], CLEAN["sexual_full"])

            # Wrong or missing token rejected with 403
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for hdrs in ({}, {"X-Photo-AI-Token": "wrong"}):
                req = urllib.request.Request(f"http://127.0.0.1:{port}/check", data=b"abc", headers=hdrs, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    opener.open(req, timeout=3)
                self.assertEqual(ctx.exception.code, 403)
                ctx.exception.close()

            # Slowloris incomplete body times out with 408
            s = socket.create_connection(("127.0.0.1", port), timeout=3)
            self.addCleanup(s.close)
            s.sendall(
                b"POST /check HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                b"X-Photo-AI-Token: s3cr3t-token\r\nContent-Length: 100\r\n\r\nhi"
            )
            resp = s.recv(4096)
            self.assertIn(b"408", resp)


if __name__ == "__main__":
    unittest.main()
