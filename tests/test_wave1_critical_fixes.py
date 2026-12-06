import os
import re
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWave1CriticalFixes(unittest.TestCase):
    def test_v2_v3_pow_header_canonical_7_fields(self):
        from core.gpu_miner import LockTraceMinerEngine
        from core.native_bridge import fast_solve_pow

        hdr = {
            "version": 3,
            "index": 1500,
            "merkle_root": "a" * 64,
            "previous_hash": "b" * 64,
            "timestamp": 1700000000.0,
            "miner": "BCT" + "1" * 40,
            "nonce": 0,
            "difficulty": 1,
            "extra_poison": "must_not_be_hashed",
        }
        miner = LockTraceMinerEngine(preferred_engine="cpu")
        found_gpu, nonce_gpu, hash_gpu, _ = miner.solve_pow(dict(hdr), target_difficulty=1, max_nonces=5000)
        self.assertTrue(found_gpu)
        self.assertTrue(hash_gpu.startswith("0"))

        # Verify against canonical 7-field JSON hash
        import hashlib
        canonical = json.dumps({
            "version": 3,
            "index": 1500,
            "merkle_root": "a" * 64,
            "previous_hash": "b" * 64,
            "timestamp": 1700000000.0,
            "miner": "BCT" + "1" * 40,
            "nonce": nonce_gpu,
        }, sort_keys=True, allow_nan=False).encode("utf-8")
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), hash_gpu)

        found_nb, nonce_nb, hash_nb, _ = fast_solve_pow(dict(hdr), target_difficulty=1, max_nonces=5000)
        self.assertTrue(found_nb)
        canonical_nb = json.dumps({
            "version": 3,
            "index": 1500,
            "merkle_root": "a" * 64,
            "previous_hash": "b" * 64,
            "timestamp": 1700000000.0,
            "miner": "BCT" + "1" * 40,
            "nonce": nonce_nb,
        }, sort_keys=True, allow_nan=False).encode("utf-8")
        self.assertEqual(hashlib.sha256(canonical_nb).hexdigest(), hash_nb)

    def test_node_runner_no_nameerror_and_v3_merkle(self):
        src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertNotIn("verify_frontend_manifest_standalone", src)
        self.assertIn("verify_signed_frontend_manifest(extra)", src)
        self.assertIn("include_signature=(blk_ver >= 3)", src)

    def test_core_blockchain_wave1_hardening(self):
        src = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        self.assertIn('"validator_slash", "bns_expire_offer"', src)
        self.assertIn("def _validate_refunds_list(", src)
        self.assertIn("already_pending_slash", src)

    def test_rust_compact_schema_alignment(self):
        rs = (ROOT / "crates" / "locktrace_core" / "src" / "compact.rs").read_text(encoding="utf-8")
        self.assertIn('rename = "prefilled_transactions"', rs)
        self.assertIn("pub validator_quorum: Option<serde_json::Value>", rs)
        self.assertIn("pub tx: serde_json::Value", rs)

    def test_frontend_event_delegator_and_vault_hardening(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        # Room avatar crash fixed
        self.assertNotIn("Number(_a0)(_a1)", html)
        # Closed static callback allowlist
        self.assertIn("_LT_ALLOWED_CALLBACKS", html)
        # DeviceKeyStore hardened against overwrite & IDB hangs
        self.assertIn("_idbRetryAfterTs", html)
        self.assertIn("objectStore(STORE_NAME).add(generated, KEY_ID)", html)
        self.assertIn("_walletSessionEpoch", html)
        self.assertIn("_verifySecretsMatchAddress", html)
        self.assertIn("_pinUnlockInFlight", html)
        self.assertIn("pin.length < 6", html)
        self.assertIn("privateKeyRevealContainer", html)
        # simple-mode.css SRI pinned
        self.assertRegex(html, r'href="/simple-mode/simple-mode\.css[^"]*"\s+integrity="sha256-')

    def test_simple_mode_wave1_fixes(self):
        js = (ROOT / "frontend" / "simple-mode" / "simple-mode.js").read_text(encoding="utf-8")
        self.assertIn("likePost: async (postId, ev, btnEl) =>", js)
        self.assertIn("modal.onclick = (e) => { if (e.target === modal) cancelSwitchToProMode(); };", js)
        self.assertIn("modal.onclick = (e) => { if (e.target === modal) closeSimpleLanguageModal(); };", js)
        self.assertIn("openAccountControlCenter()", js)
        self.assertNotIn("if(typeof openBnsRegisterModal==='function') openBnsRegisterModal()", js)

    def test_service_worker_wave1_hardening(self):
        sw = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("url.pathname.startsWith('/vendor/')", sw)
        self.assertIn("Boolean(event.request.integrity)", sw)
        self.assertIn("function _sanitizeSameOriginUrl(", sw)
        self.assertIn("!parsed.pathname.startsWith('//')", sw)


if __name__ == "__main__":
    unittest.main()
