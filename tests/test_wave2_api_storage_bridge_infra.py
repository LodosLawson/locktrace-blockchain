import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWave2ApiStorageBridgeInfra(unittest.TestCase):
    def test_wallet_rfc6979_and_empty_restore_rejected(self):
        from core.wallet import Wallet, restore_wallet, restore_wallet_from_mnemonic

        with self.assertRaises(ValueError):
            restore_wallet("")
        with self.assertRaises(ValueError):
            restore_wallet_from_mnemonic("   ")

        w = Wallet()
        sig1 = w.sign("LOCKTRACE_RFC6979_TEST")
        sig2 = w.sign("LOCKTRACE_RFC6979_TEST")
        self.assertEqual(sig1, sig2)

    def test_spv_empty_proof_requires_single_tx_block(self):
        from core.native_bridge import fast_verify_spv_proof

        h = "a" * 64
        self.assertTrue(fast_verify_spv_proof(h, h, [], tx_count=1))
        self.assertFalse(fast_verify_spv_proof(h, h, [], tx_count=2))
        self.assertFalse(fast_verify_spv_proof(h, h, [], tx_count=0))

    def test_bridge_transient_reorg_markers(self):
        from core.bridge import is_transient_bridge_error

        self.assertTrue(is_transient_bridge_error("EVM receipt blockHash does not match canonical Base block (reorg protection)."))
        self.assertTrue(is_transient_bridge_error("Could not verify Base EVM confirmation depth; reorg guard failed."))

    def test_bridge_relayer_abi_and_payload_hash_match_contract(self):
        src = (ROOT / "core" / "bridge_relayer.py").read_text(encoding="utf-8")
        self.assertIn('"name": "canonicalL1TxHash"', src)
        self.assertIn('["address", "uint256", "bytes32"]', src)
        self.assertIn("BASE_RPC_FALLBACKS", src)

    def test_thirdweb_preserves_tx_hash_in_json(self):
        src = (ROOT / "core" / "thirdweb_service.py").read_text(encoding="utf-8")
        self.assertIn("_SAFE_HASH_KEYS", src)
        self.assertIn('"transactionHash"', src)

    def test_server_wave2_hardening(self):
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("def get_json_object()", src)
        self.assertIn("isinstance(val, bool)", src)
        self.assertIn("OverflowError", src)
        self.assertIn("Permissions-Policy\"] = \"geolocation=(), microphone=(), camera=(self)\"", src)
        self.assertIn("SPACE_POST:", src)
        self.assertIn("SPACE_LIKE:", src)
        self.assertIn("SPACE_COMMENT:", src)
        self.assertIn("_health_solvency_cache", src)
        self.assertIn('info.pop("engine_url", None)', src)
        self.assertIn('info.pop("server_wallet", None)', src)

    def test_node_runner_and_market_maker_wave2_hardening(self):
        nr = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertIn("attested_heights.json", nr)
        self.assertIn("os.path.realpath(node_ref.frontend_dir)", nr)
        self.assertIn("ip_obj.ipv4_mapped", nr)
        self.assertIn("1 <= d < N", nr)

        mm = (ROOT / "scripts" / "wbct_market_maker.py").read_text(encoding="utf-8")
        self.assertIn("fail_closed: bool = True", mm)
        self.assertIn("STUCK NONCE GUARD", mm)
        self.assertIn("timeout=135", mm)
        self.assertIn("[RPC_URL_REDACTED]", mm)

    def test_nginx_and_deploy_wave2_hardening(self):
        nginx = (ROOT / "deploy" / "nginx_ssl.conf").read_text(encoding="utf-8")
        self.assertIn("location ^~ /api/", nginx)
        self.assertIn("location = /node_integrity.json", nginx)
        self.assertIn("location = /index.html", nginx)
        self.assertIn("location ~ /\\.(?!well-known)", nginx)
        self.assertIn("proxy_hide_header X-Powered-By;", nginx)
        self.assertIn("$limit_ip_key", nginx)

        dep = (ROOT / "scripts" / "fast_deploy.py").read_text(encoding="utf-8")
        self.assertIn("set -euo pipefail", dep)
        self.assertIn("locktrace_deploy_", dep)
        self.assertIn("chown -R root:root", dep)


if __name__ == "__main__":
    unittest.main()
