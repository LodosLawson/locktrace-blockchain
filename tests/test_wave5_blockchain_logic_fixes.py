import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWave5BlockchainLogicFixes(unittest.TestCase):
    def test_c1_bridge_vault_deposit_not_system_tx_bypass(self):
        bc_src = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        nr_src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        # bridge_vault_deposit must NOT be in v3_sys_types or node_runner system_tx_types
        self.assertNotIn('"bridge_vault_deposit", "frontend_release"', bc_src)
        self.assertNotIn('"bridge_vault_deposit", "validator_unstake"', nr_src)
        self.assertNotIn('"frontend_release", "fiat_buy"', nr_src)

    def test_c2_bridge_unlock_replay_and_solvency_in_consensus_and_submit(self):
        bc_src = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        self.assertIn("seen_bridge_unlocks = set()", bc_src)
        self.assertIn("seen_bridge_sub = set()", bc_src)
        self.assertIn("bridge_vault_u_sub", bc_src)

    def test_m3_normalize_bct_address_canonicalizes_system_vaults(self):
        from core.wallet import normalize_bct_address
        from core.blockchain import BRIDGE_VAULT_ADDRESS, TREASURY_ADDRESS
        self.assertEqual(normalize_bct_address(BRIDGE_VAULT_ADDRESS.lower()), BRIDGE_VAULT_ADDRESS)
        self.assertEqual(normalize_bct_address(TREASURY_ADDRESS.lower()), TREASURY_ADDRESS)

    def test_m4_bridge_order_rejects_malformed_zero_and_wbct_contract_evm(self):
        from core.bridge import BridgeManager, WBCT_OFFICIAL_CONTRACT
        from core.wallet import Wallet
        w = Wallet()
        with tempfile.TemporaryDirectory() as td:
            bm = BridgeManager(db_path=os.path.join(td, "bridge.db"))
            r1 = bm.create_bridge_order("L1_TO_EVM", w.address, "0x" + "z" * 40, 20.0)
            self.assertFalse(r1["success"])
            r2 = bm.create_bridge_order("L1_TO_EVM", w.address, "0x" + "0" * 40, 20.0)
            self.assertFalse(r2["success"])
            r3 = bm.create_bridge_order("L1_TO_EVM", w.address, WBCT_OFFICIAL_CONTRACT, 20.0)
            self.assertFalse(r3["success"])

    def test_h3_node_runner_supports_compressed_sec1_pubkeys(self):
        import node_runner
        from core.wallet import Wallet, public_key_to_address
        w = Wallet()
        uncompressed = w.get_public_key_hex()
        x_hex = uncompressed[:64]
        y_int = int(uncompressed[64:], 16)
        prefix = "03" if (y_int & 1) else "02"
        compressed = prefix + x_hex
        self.assertEqual(node_runner.PureSecp256k1.public_key_to_address(compressed), w.address)
        self.assertEqual(public_key_to_address(compressed), w.address)
        msg = "WAVE5_COMPRESSED_KEY_TEST"
        sig = w.sign(msg)
        self.assertTrue(node_runner.PureSecp256k1.verify_sha256(compressed, msg, sig))

    def test_m8_and_l3_market_maker_imports_re_and_guards_prices(self):
        mm_src = (ROOT / "scripts" / "wbct_market_maker.py").read_text(encoding="utf-8")
        self.assertIn("\nimport re\n", mm_src)
        self.assertIn("math.isfinite(val) and val > 0", mm_src)
        self.assertIn("Canlı döngü hatası (devam ediliyor)", mm_src)

    def test_h6_wrapped_bloctag_sol_allows_post_quorum_drop_finalization(self):
        # Live immutable mainnet source must exist alongside the hardened V2 draft and deployment note
        self.assertTrue((ROOT / "contracts" / "WrappedBlocTag.sol").exists())
        self.assertTrue((ROOT / "contracts" / "CONTRACT_DEPLOYMENT_NOTE.md").exists())
        sol_src = (ROOT / "contracts" / "WrappedBlocTagV2.sol").read_text(encoding="utf-8")
        self.assertIn("hasRelayerApproved[payloadHash][_msgSender()]", sol_src)
        self.assertIn("relayerApprovalEpoch[payloadHash][_msgSender()]", sol_src)
        self.assertIn("if (alreadyApproved) {", sol_src)
        self.assertIn("function pauseMint()", sol_src)
        self.assertIn("maxMintPerTx", sol_src)

    def test_l5_rust_compact_block_requires_json_object_for_string_prefilled(self):
        rs_src = (ROOT / "crates" / "locktrace_core" / "src" / "compact.rs").read_text(encoding="utf-8")
        self.assertIn("Ok(serde_json::Value::Object(_)) => s.clone(),", rs_src)


if __name__ == "__main__":
    unittest.main()
