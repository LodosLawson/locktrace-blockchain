import os
import sys
import json
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import server
from core.push_service import PushNotificationService
from core.bridge_relayer import WBCT_ABI, BridgeRelayer


class TestV229OpsAndQuorum(unittest.TestCase):
    def test_server_never_probes_relayer_private_key_files(self):
        with open(os.path.join(ROOT_DIR, "server.py"), "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("relayer_wallet.json", src)
        self.assertNotIn("deploy/relayer_evm.key", src)
        self.assertIn("RELAYER_PUBLIC_ADDRESS", src)

    def test_server_relayer_public_status_exposes_quorum_fields(self):
        fake_batch = json.dumps([
            {"jsonrpc": "2.0", "id": 1, "result": hex(10 ** 17)},
            {"jsonrpc": "2.0", "id": 2, "result": "0x" + format(2, "064x")},
            {"jsonrpc": "2.0", "id": 3, "result": "0x" + format(3, "064x")},
        ]).encode("utf-8")

        class _FakeResp:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self):
                return fake_batch

        server._relayer_status_cache = {"data": None, "timestamp": 0.0}
        with patch("urllib.request.urlopen", return_value=_FakeResp()), \
             patch.object(server, "_get_cached_eth_usd_price", return_value=3000.0):
            st = server.get_relayer_public_status(force_refresh=True)
        self.assertEqual(st["quorum_required"], 2)
        self.assertEqual(st["active_relayer_count"], 3)
        self.assertEqual(st["quorum_mode"], "2-of-3")
        self.assertTrue(st["is_operational"])

    def test_push_service_respects_bct_vapid_key_dir_env(self):
        import tempfile
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            with patch.dict(os.environ, {"BCT_VAPID_KEY_DIR": td}):
                svc = PushNotificationService(db_path=os.path.join(td, "push.db"))
                self.assertEqual(svc.vapid_dir, td)

    def test_relayer_abi_has_full_m_of_n_quorum_entries(self):
        names = {entry.get("name") for entry in WBCT_ABI}
        for required in (
            "requiredApprovals",
            "activeRelayerCount",
            "payloadApprovalCount",
            "hasRelayerApproved",
            "BridgeMintAttested",
        ):
            self.assertIn(required, names)

    def test_fast_deploy_signs_offline_and_never_uses_vps_release_key(self):
        with open(os.path.join(ROOT_DIR, "scripts", "fast_deploy.py"), "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("/home/ubuntu/.locktrace/release_signing_key.json", src)
        self.assertIn("RELEASE_KEY_FILE", src)
        self.assertIn("--verify", src)

    def test_deploy_installs_signed_vendor_assets_before_verification(self):
        with open(os.path.join(ROOT_DIR, "scripts", "fast_deploy.py"), encoding="utf-8") as f:
            src = f.read()
        verify = src.index("scripts/sign_frontend.py --verify\n")
        self.assertLess(src.index('"$STAGE_DIR/frontend/vendor/"* /opt/blockchaint/frontend/vendor/'), verify)
        self.assertGreater(src.index('"$STAGE_DIR/frontend/vendor/"* /var/www/locktrace/vendor/'), verify)

    def test_systemd_units_enforce_distinct_non_ubuntu_users_and_hardening(self):
        expected = {
            "blockchain.service": "User=bct-app",
            "blockchaint-relayer.service": "User=bct-relayer",
            "wbct-market-maker.service": "User=bct-mm",
        }
        for fname, user_line in expected.items():
            with open(os.path.join(ROOT_DIR, "deploy", fname), "r", encoding="utf-8") as f:
                txt = f.read()
            self.assertIn(user_line, txt)
            self.assertNotIn("User=ubuntu", txt)
            self.assertIn("ProtectHome=true", txt)
            self.assertIn("NoNewPrivileges=true", txt)
            self.assertIn("PrivateTmp=true", txt)


if __name__ == "__main__":
    unittest.main()
