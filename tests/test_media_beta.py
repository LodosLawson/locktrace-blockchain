# -*- coding: utf-8 -*-
"""Comprehensive tests for LockTrace On-Chain Media Protocol (BETA Sandbox)."""

import io
import os
import re
import tempfile
import unittest
import zlib
from pathlib import Path

from core.media_beta import (
    BetaMediaStore,
    CODEC_AVIF,
    CODEC_JPEG,
    CODEC_WEBP,
    DEFLATE_FLAG,
    MAX_INFLATED_BYTES,
    MEDIA_TIERS,
    chunk_envelope,
    compute_surge_multiplier,
    detect_raw_codec,
    reassemble_chunks,
    validate_media_envelope,
)


def _sample_jpeg(extra_len: int = 32) -> bytes:
    return b"\xff\xd8\xff\xdb\x00\x43" + (b"\x11" * extra_len) + b"\xff\xd9"


def _sample_webp(extra_len: int = 32) -> bytes:
    payload = b"VP8 " + (b"\x22" * extra_len)
    size = (4 + len(payload)).to_bytes(4, "little")
    return b"RIFF" + size + b"WEBP" + payload


def _sample_avif(extra_len: int = 32) -> bytes:
    return b"\x00\x00\x00\x18ftypavif\x00\x00\x00\x00avifmif1" + (b"\x33" * extra_len)


def _deflate_raw(data: bytes) -> bytes:
    comp = zlib.compressobj(level=9, wbits=-zlib.MAX_WBITS)
    return comp.compress(data) + comp.flush()


class TestMediaBetaProtocol(unittest.TestCase):
    def test_valid_envelopes_raw_and_deflate(self):
        for codec_id, sample in (
            (CODEC_AVIF, _sample_avif(64)),
            (CODEC_WEBP, _sample_webp(64)),
            (CODEC_JPEG, _sample_jpeg(64)),
        ):
            env_raw = bytes([codec_id]) + sample
            ok, msg, info = validate_media_envelope(env_raw, max_bytes=60 * 1024)
            self.assertTrue(ok, msg)
            self.assertEqual(info["codec_id"], codec_id)
            self.assertFalse(info["deflate_used"])

            env_def = bytes([codec_id | DEFLATE_FLAG]) + _deflate_raw(sample)
            ok2, msg2, info2 = validate_media_envelope(env_def, max_bytes=60 * 1024)
            self.assertTrue(ok2, msg2)
            self.assertEqual(info2["codec_id"], codec_id)
            self.assertTrue(info2["deflate_used"])
            self.assertEqual(info2["raw_bytes"], len(sample))

    def test_headerless_zero_byte_mode(self):
        jpg = _sample_jpeg(48)
        ok, msg, info = validate_media_envelope(jpg, max_bytes=60 * 1024)
        self.assertTrue(ok, msg)
        self.assertEqual(info["header_mode"], "0-byte")
        self.assertEqual(info["codec_id"], CODEC_JPEG)

    def test_reject_codec_mismatch_and_garbage(self):
        # Declared AVIF (0x01) but body is JPEG
        bad = bytes([CODEC_AVIF]) + _sample_jpeg(32)
        ok, msg, _ = validate_media_envelope(bad)
        self.assertFalse(ok)
        self.assertIn("mismatch", msg.lower())

        # PNG magic bytes must be rejected
        png = b"\x02\x89PNG\r\n\x1a\n" + (b"\x00" * 32)
        ok_png, _, _ = validate_media_envelope(png)
        self.assertFalse(ok_png)

        # Too small (< 12 bytes)
        ok_small, _, _ = validate_media_envelope(b"\x03\xff\xd8\xff\xd9")
        self.assertFalse(ok_small)

        # Exceeds tier_60 cap
        huge = bytes([CODEC_JPEG]) + _sample_jpeg(65 * 1024)
        ok_huge, _, _ = validate_media_envelope(huge, max_bytes=MEDIA_TIERS["tier_60"]["max_bytes"])
        self.assertFalse(ok_huge)

    def test_zip_bomb_protection(self):
        # 7 MB of zeros compressed with Deflate-Raw -> tiny wire size, exceeds 6 MB ceiling
        bomb_raw = b"\xff\xd8\xff\xdb" + (b"\x00" * (MAX_INFLATED_BYTES + 256 * 1024))
        bomb_env = bytes([CODEC_JPEG | DEFLATE_FLAG]) + _deflate_raw(bomb_raw)
        self.assertLess(len(bomb_env), 20 * 1024)
        ok, msg, _ = validate_media_envelope(bomb_env, max_bytes=60 * 1024)
        self.assertFalse(ok)
        self.assertIn("zip-bomb", msg.lower())

    def test_pixel_flood_decompression_bomb_rejected(self):
        # Craft tiny JPEG SOF0 header claiming 65535 x 65535 pixels
        sof_65k = b"\xff\xd8\xff\xc0\x00\x11\x08\xff\xff\xff\xff\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01\xff\xd9"
        ok_j, msg_j, _ = validate_media_envelope(bytes([CODEC_JPEG]) + sof_65k)
        self.assertFalse(ok_j)
        self.assertIn("pixel-flood", msg_j.lower())

        # Craft tiny WebP VP8X header claiming 8192 x 8192 pixels
        w_m1 = (8191).to_bytes(3, "little")
        h_m1 = (8191).to_bytes(3, "little")
        vp8x = b"RIFF\x1a\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00" + w_m1 + h_m1
        ok_w, msg_w, _ = validate_media_envelope(bytes([CODEC_WEBP]) + vp8x)
        self.assertFalse(ok_w)
        self.assertIn("pixel-flood", msg_w.lower())

        # Polyglot HTML after JPEG prefix must be rejected
        poly = bytes([CODEC_JPEG]) + b"\xff\xd8\xff<html><script>alert(1)</script></html>"
        ok_p, _, _ = validate_media_envelope(poly)
        self.assertFalse(ok_p)

    def test_chunking_and_out_of_order_reassembly(self):
        env = bytes([CODEC_WEBP]) + _sample_webp(70 * 1024)
        chunks = chunk_envelope(env, chunk_size=32 * 1024)
        self.assertGreaterEqual(len(chunks), 3)
        # Reassemble in reversed order
        ok, msg, restored = reassemble_chunks(list(reversed(chunks)))
        self.assertTrue(ok, msg)
        self.assertEqual(restored, env)

        # Missing chunk fails
        ok_miss, _, _ = reassemble_chunks(chunks[:-1])
        self.assertFalse(ok_miss)

    def test_surge_multiplier(self):
        self.assertEqual(compute_surge_multiplier(0, 1000), 1.0)
        self.assertEqual(compute_surge_multiplier(750, 1000), 1.5)
        self.assertEqual(compute_surge_multiplier(1000, 1000), 2.0)
        self.assertEqual(compute_surge_multiplier(1300, 1000), 4.0)

    def test_isolated_store_and_api_never_writes_blockchain(self):
        import server

        with tempfile.TemporaryDirectory() as tmp:
            beta_db = os.path.join(tmp, "media_beta_test.db")
            prev_store = server._MEDIA_BETA_STORE
            server._MEDIA_BETA_STORE = BetaMediaStore(beta_db)
            try:
                client = server.app.test_client()
                chain_len_before = len(server.blockchain.chain)
                pending_before = len(server.blockchain.pending_transactions)

                env = bytes([CODEC_WEBP]) + _sample_webp(2048)
                res = client.post(
                    "/api/v1/media-beta/upload",
                    data={
                        "envelope": (io.BytesIO(env), "envelope.ltm"),
                        "tier_id": "tier_60",
                        "caption": "Hello BETA photo test",
                        "tags": "#LockTrace #Beta",
                        "author": "BETA-GUEST",
                        "original_bytes": "50000",
                        "width": "800",
                        "height": "600",
                        "quality": "84",
                    },
                    content_type="multipart/form-data",
                )
                self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
                payload = res.get_json()
                self.assertTrue(payload["success"])
                self.assertFalse(payload["data"]["writes_to_blockchain"])
                media_id = payload["data"]["item"]["media_id"]

                # Blockchain must be 100% untouched
                self.assertEqual(len(server.blockchain.chain), chain_len_before)
                self.assertEqual(len(server.blockchain.pending_transactions), pending_before)

                # Feed lists the item
                feed_res = client.get("/api/v1/media-beta/items")
                self.assertEqual(feed_res.status_code, 200)
                items = feed_res.get_json()["data"]["items"]
                self.assertTrue(any(i["media_id"] == media_id for i in items))

                # Blob returns exact raw binary bytes with nosniff
                blob_res = client.get(f"/api/v1/media-beta/items/{media_id}/blob")
                self.assertEqual(blob_res.status_code, 200)
                self.assertEqual(blob_res.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(blob_res.data, env)

                # Invalid media_id rejected cleanly (path traversal / SQLi guard)
                bad_blob = client.get("/api/v1/media-beta/items/..%2Fetc%2Fpasswd/blob")
                self.assertEqual(bad_blob.status_code, 404)

                # Config returns all 3 tiers (60/120/256 KB -> 25/150/1000 BCT)
                cfg_res = client.get("/api/v1/media-beta/config")
                self.assertEqual(cfg_res.status_code, 200)
                tiers = {t["id"]: t for t in cfg_res.get_json()["data"]["tiers"]}
                self.assertEqual(tiers["tier_60"]["demo_fee_bct"], 25.0)
                self.assertEqual(tiers["tier_120"]["demo_fee_bct"], 150.0)
                self.assertEqual(tiers["tier_256"]["demo_fee_bct"], 1000.0)
            finally:
                server._MEDIA_BETA_STORE = prev_store

    def test_uiv2_photo_beta_zero_inline_handlers_and_ltv2_binding(self):
        root = Path(__file__).resolve().parents[1]
        for rel in ("uiv2/js/photo-beta.js", "uiv2/js/pages-core.js", "uiv2/index.html"):
            src = (root / rel).read_text(encoding="utf-8")
            self.assertIsNone(
                re.search(r"\bon(?:click|load|error|submit|change|input|mouseover)\s*=", src, re.IGNORECASE),
                f"Forbidden inline handler found in {rel}",
            )
        pb_src = (root / "uiv2/js/photo-beta.js").read_text(encoding="utf-8")
        self.assertIn("global.LTv2", pb_src)
        self.assertNotIn("window.V2", pb_src)


if __name__ == "__main__":
    unittest.main()
