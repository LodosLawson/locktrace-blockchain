import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from config import Config
from core.bridge import BridgeManager, _call_base_rpc
from core.bridge_relayer import BridgeRelayer
from core.storage import SQLiteStorage
from core.uiv2_integrity import FILES as UIV2_SIGNED_FILES
from core.wallet import Wallet

ROOT = Path(__file__).resolve().parent.parent


class TestV239_2NeonAuditFixes(unittest.TestCase):
    def test_bridge_rejects_non_base_chains_and_bool_amounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            bm = BridgeManager(db_path=os.path.join(tmp, "bridge.db"))
            w = Wallet()
            res_bool = bm.create_bridge_order(
                direction="L1_TO_EVM",
                bct_address=w.address,
                evm_address="0x" + "11" * 20,
                amount_bct=True,
                chain="base",
            )
            self.assertFalse(res_bool["success"])

            for bad_chain in ("base-sepolia", "arbitrum", "base:injected"):
                res_chain = bm.create_bridge_order(
                    direction="L1_TO_EVM",
                    bct_address=w.address,
                    evm_address="0x" + "11" * 20,
                    amount_bct=20.0,
                    chain=bad_chain,
                )
                self.assertFalse(res_chain["success"], f"Expected rejection for chain={bad_chain}")

            res_ok = bm.create_bridge_order(
                direction="L1_TO_EVM",
                bct_address=w.address,
                evm_address="0x" + "11" * 20,
                amount_bct=25.0000025,
                chain="base",
            )
            self.assertTrue(res_ok["success"])
            # Exact Decimal 25.0000025 * 0.002 = 0.050000005 -> ROUND_HALF_UP = 0.05000001
            self.assertEqual(res_ok["data"]["fee_bct"], 0.05000001)
            self.assertEqual(res_ok["data"]["net_amount"], 24.95000249)

    def test_bridge_relayer_order_auth_enforces_base_chain(self):
        w = Wallet()
        evm = "0x" + "22" * 20
        bad_payload = f"BRIDGE_ORDER:L1_TO_EVM:{w.address}:{evm}:20.00000000:base-sepolia:1700000000:0"
        sig = w.sign(bad_payload)
        order = {
            "order_payload": bad_payload,
            "order_signature": sig,
            "order_pubkey": w.get_public_key_hex(),
            "bct_address": w.address,
            "evm_address": evm,
            "amount_bct": 20.0,
            "chain": "base-sepolia",
        }
        tx_row = {"sender": w.address, "extra_json": json.dumps({"evm_address": evm})}
        ok, reason = BridgeRelayer._verify_order_authorization(order, tx_row)
        self.assertFalse(ok)
        self.assertIn("base", reason.lower())

    def test_bridge_resume_held_blocks_tampering_and_does_not_match_reasons(self):
        for blocked_reason in (
            "EVM destination does not match the owner-signed order (possible tampering).",
            "Stored order signature is invalid.",
            "Stored order payload is malformed.",
            "Amount exceeds per-transaction mint cap (5000 BCT)",
        ):
            self.assertFalse(BridgeManager._is_resumable_hold_reason(blocked_reason))
        self.assertTrue(
            BridgeManager._is_resumable_hold_reason(
                "Order has no stored owner signature (legacy or tampered order); manual review required."
            )
        )

    def test_base_rpc_quorum_trailing_slash_does_not_bypass_quorum(self):
        calls = []

        class _FakeResp:
            def __init__(self, body):
                self._body = json.dumps(body).encode("utf-8")

            def read(self):
                return self._body

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=8):
            calls.append(req.full_url)
            # First public provider lies, second public provider disagrees -> quorum must fail-closed!
            bh = "0x" + ("aa" * 32 if len(calls) == 1 else "bb" * 32)
            return _FakeResp({"jsonrpc": "2.0", "id": 1, "result": {"status": "0x1", "blockHash": bh, "logs": []}})

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = _call_base_rpc(
                {"jsonrpc": "2.0", "method": "eth_getTransactionReceipt", "params": ["0x" + "11" * 32], "id": 1},
                primary_rpc="https://mainnet.base.org/",
                require_quorum=True,
            )
        self.assertIsNone(res)
        self.assertGreaterEqual(len(calls), 2)

    def test_sqlite_storage_connect_discards_inherited_fork_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            st = SQLiteStorage(os.path.join(tmp, "fork_test.db"))
            conn_parent = st._connect()
            self.assertIsNotNone(conn_parent)
            with patch("os.getpid", return_value=os.getpid() + 99999):
                conn_child = st._connect()
                self.assertIsNotNone(conn_child)
                self.assertIsNot(conn_parent, conn_child)
                st.close_thread_connection()
            try:
                conn_parent.force_close()
            except Exception:
                pass

    def test_uiv2_signed_inventory_includes_metamask_sdk_and_sri_pins(self):
        self.assertIn("frontend/vendor/metamask-sdk.js", UIV2_SIGNED_FILES)
        api_js = (ROOT / "uiv2" / "js" / "api.js").read_text(encoding="utf-8")
        self.assertIn("s.src = '/vendor/ethers.umd.min.js';", api_js)
        self.assertIn("s.integrity = 'sha384-NRAZj94DQk3dgtsOZzVYHbYVV1DFkF5QhL5RRxF0ILZLi6OQ7CsMlun748D42JbO';", api_js)
        self.assertIn("s.integrity = 'sha384-c9d8RFSL+u3exBOJ4Yp3HUJXS4znl9f+z66d1y54ig+ea249SpqR+w1wyvXz/lk+';", api_js)
        self.assertIn("hasExplicitV2Protection", api_js)

    def test_server_attest_accepts_chain_bound_and_neg_cache_is_tuple_scoped(self):
        srv = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("attest_msg_chain = f\"ATTEST:{att_net}:{att_gen16}:{clean_nid}:{block_index}:{block_hash.lower()}:{ts_exact}\"", srv)
        self.assertIn("neg_cache_key = (evm_tx_hash, req_log_idx, bct_address.lower(), f\"{amount_bct:.8f}\")", srv)
        self.assertIn("_BRIDGE_CLAIM_NEG_CACHE.get(neg_cache_key)", srv)

    def test_wrapped_bloctag_v1_immutable_and_v2_epoch_quorum_hardened(self):
        v2 = (ROOT / "contracts" / "WrappedBlocTagV2.sol").read_text(encoding="utf-8")
        self.assertIn("function hasRelayerApprovedCurrentEpoch(bytes32 payloadHash, address relayer) public view returns (bool)", v2)
        self.assertIn("if (activeRelayerCount >= 2 && requiredApprovals < 2)", v2)

    def test_version_239_2_and_uiv2_limits_aligned(self):
        self.assertEqual(Config.PROTOCOL_VERSION, "2.39.4")
        pyproject = (ROOT / "crates" / "locktrace_core" / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "2.39.4"', pyproject)
        pages_core = (ROOT / "uiv2" / "js" / "pages-core.js").read_text(encoding="utf-8")
        self.assertIn('id="v2-pd-comment-input" maxlength="140"', pages_core)
        self.assertIn('id="v2-tp-title" type="text" maxlength="120"', pages_core)
        self.assertIn('id="v2-tp-content" maxlength="500"', pages_core)
        self.assertIn('id="v2-topic-reply-input" type="text" maxlength="280"', pages_core)

    def test_node_runner_bns_accept_offer_pre_v3_parity(self):
        nr_src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertIn(
            'is_canon_accept = bool(extra and extra.get("seller") and snd == _normalize_bct_address(str(extra.get("seller"))))',
            nr_src,
        )


if __name__ == "__main__":
    unittest.main()
