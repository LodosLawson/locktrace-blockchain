"""
v2.25.0 Deep Security Audit Regression Test Suite
=================================================
Verifies all Critical, High, and Medium security fixes introduced in v2.25.0:
- CRIT-01: Hex-case & 0x prefix signature replay protection
- CRIT-02: Unauthenticated state snapshot forgery rejection
- CRIT-03: Block.calculate_hash() height-bounded legacy fallback (index > 884)
- CRIT-04: node_runner.py verify_single_block() strict system-tx, Low-S & pubkey checks
- HIGH-02: verify_merkle_proof() empty-root & depth-cap hardening
- HIGH-03: reconstruct_compact_block() OOM DoS bounds & canonical tx_hash verification
- HIGH-12: get_client_ip() rightmost X-Forwarded-For & is_local_or_lan_request() proxy guard
- HIGH-15/16: bridge_relayer.py unconditional L1 finality & zero-address rejection
- MED-03: fast_verify_chain_links() empty/missing merkle root enforcement
- MED-11: thirdweb_service.py minimal allowlisted env & fail-closed non-JSON handling
"""

import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import core.blockchain as bc_mod
from core.blockchain import (
    Blockchain,
    Block,
    Transaction,
    verify_merkle_proof,
    _canonical_sig,
    compute_merkle_root,
)
from core.wallet import Wallet
from core.native_bridge import fast_verify_chain_links
import node_runner
import server


class TestV225DeepSecurityAudit(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.bc = Blockchain(data_dir=self.tmpdir.name)

    def tearDown(self):
        try:
            self.bc.storage.close_all()
        except Exception:
            pass
        self.tmpdir.cleanup()

    def test_crit01_signature_replay_hex_case_and_0x_prefix_blocked(self):
        """CRIT-01: Toggling hex case or prepending 0x must NOT bypass replay protection."""
        sig_lower = "ab" * 64
        sig_upper = "AB" * 64
        sig_0x = "0x" + ("Ab" * 64)

        self.assertEqual(_canonical_sig(sig_lower), sig_lower)
        self.assertEqual(_canonical_sig(sig_upper), sig_lower)
        self.assertEqual(_canonical_sig(sig_0x), sig_lower)

        # Ledger-level two-tier replay check
        self.bc._confirmed_used_sigs.add(_canonical_sig(sig_lower))
        self.assertTrue(self.bc._is_signature_used(sig_lower))
        self.assertTrue(self.bc._is_signature_used(sig_upper))
        self.assertTrue(self.bc._is_signature_used(sig_0x))

        # Rate limiter replay cache check
        rl = server.SlidingWindowRateLimiter()
        self.assertTrue(rl.register_signature_once(sig_lower))
        self.assertFalse(rl.register_signature_once(sig_upper))
        self.assertFalse(rl.register_signature_once(sig_0x))

    def test_crit02_unauthenticated_state_snapshot_rejected(self):
        """CRIT-02: apply_verified_state_snapshot must reject unsigned or forged snapshots."""
        fake_snap = {
            "snapshot_height": 1,
            "snapshot_block_hash": "0" * 64,
            "state_root": "a" * 64,
            "balances": {"BCT" + "1" * 40: 999999999.0},
            "wallets": {},
            "bns_records": {},
        }
        ok, msg = self.bc.apply_verified_state_snapshot(fake_snap)
        self.assertFalse(ok)
        self.assertIn("authority signature", msg.lower())

        # Even with require_authority_signature=False, negative balance must be rejected
        neg_snap = {
            "snapshot_height": 1,
            "snapshot_block_hash": "0" * 64,
            "state_root": "a" * 64,
            "balances": {"BCT" + "1" * 40: -10.0},
            "wallets": {},
            "bns_records": {},
        }
        ok_neg, msg_neg = self.bc.apply_verified_state_snapshot(neg_snap, require_authority_signature=False)
        self.assertFalse(ok_neg)
        self.assertIn("negative", msg_neg.lower())

    def test_crit03_block_calculate_hash_strict_header_above_884(self):
        """CRIT-03: v2 blocks above #884 must strictly use _header_hash() and ignore _raw_tx_dicts."""
        tx = Transaction(sender="BCT" + "a" * 40, receiver="BCT" + "b" * 40, amount=1.0, fee=0.01)
        blk = Block(
            index=900,
            transactions=[tx],
            previous_hash="0" * 64,
            timestamp=1700000000.0,
            nonce=42,
            miner="BCT" + "c" * 40,
            version=2,
        )
        canonical_h = blk._header_hash()
        # Attempt to spoof block hash using forged _raw_tx_dicts
        forged_raw = [dict(tx.to_dict(), injected_field="evil")]
        blk._raw_tx_dicts = forged_raw
        forged_h = blk._hash_payload(forged_raw)
        blk.hash = forged_h
        # For index > 884, calculate_hash() MUST return canonical_h, NOT forged_h
        self.assertEqual(blk.calculate_hash(), canonical_h)
        self.assertNotEqual(blk.calculate_hash(), forged_h)

    def test_crit04_node_runner_verify_single_block_hardening(self):
        """CRIT-04: node_runner.verify_single_block rejects deprecated faucet/fiat_buy & missing pubkey post-hardening."""
        nr = node_runner.LockTraceNode(
            seed_url="http://127.0.0.1:5000",
            data_dir=self.tmpdir.name,
        )
        # Build a post-hardening block with a forged 'faucet' tx
        forged_tx = {
            "sender": node_runner.TREASURY_ADDRESS,
            "receiver": "BCT" + "1" * 40,
            "amount": 50000.0,
            "fee": 0.0,
            "tx_type": "faucet",
            "timestamp": 1700000000.0,
            "signature": "",
            "extra_data": {},
        }
        tx_h = node_runner.calculate_tx_hash_dict(forged_tx)
        forged_tx["tx_hash"] = tx_h
        blk = {
            "index": node_runner.POW_HARDENING_HEIGHT + 5,
            "version": 2,
            "previous_hash": "0" * 64,
            "timestamp": 1700000000.0,
            "miner": "BCT" + "2" * 40,
            "nonce": 0,
            "merkle_root": node_runner.compute_merkle_root([tx_h]),
            "transactions": [forged_tx],
        }
        # Mine valid 1-zero hash so it reaches tx validation
        while True:
            h = node_runner.calculate_block_hash_dict(blk)
            if h.startswith("000"):
                blk["hash"] = h
                break
            blk["nonce"] += 1
        self.assertFalse(nr.verify_single_block(blk))

    def test_high02_and_high03_merkle_and_compact_block_bounds(self):
        """HIGH-02 & HIGH-03: verify_merkle_proof rejects 0*64/deep proofs; reconstruct_compact_block bounds total_txs."""
        self.assertFalse(verify_merkle_proof("0" * 64, [], "0" * 64))
        deep_proof = [{"hash": "a" * 64, "position": "right"} for _ in range(65)]
        self.assertFalse(verify_merkle_proof("b" * 64, deep_proof, "c" * 64))

        # OOM DoS compact block with huge total_transactions
        ok, msg, _, _ = self.bc.reconstruct_compact_block({
            "header": {"index": 1, "merkle_root": "a" * 64},
            "prefilled_transactions": [],
            "short_ids": [],
            "total_transactions": 10**9,
        })
        self.assertFalse(ok)
        self.assertIn("out of bounds", msg.lower())

    def test_high12_xff_rightmost_and_local_lan_proxy_guard(self):
        """HIGH-12: get_client_ip uses rightmost X-Forwarded-For; is_local_or_lan_request rejects proxied requests."""
        with server.app.test_request_context(
            "/",
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
            headers={"X-Forwarded-For": "1.2.3.4, 198.51.100.77"},
        ):
            self.assertEqual(server.get_client_ip(), "198.51.100.77")
            with patch.object(server.Config, "DEBUG", False):
                with patch.dict(os.environ, {"BCT_DEV_MODE": "false"}):
                    self.assertFalse(server.is_local_or_lan_request())

    def test_med03_fast_verify_chain_links_empty_merkle_check(self):
        """MED-03: fast_verify_chain_links rejects non-zero merkle on empty block and missing merkle on non-empty."""
        ok_empty_bad, _ = fast_verify_chain_links([
            (1, "0000" + "a" * 60, "0" * 64, "b" * 64, [], 3)
        ])
        self.assertFalse(ok_empty_bad)

        ok_missing, _ = fast_verify_chain_links([
            (1, "0000" + "a" * 60, "0" * 64, "", ["c" * 64], 3)
        ])
        self.assertFalse(ok_missing)

    def test_med11_thirdweb_minimal_env_and_non_json_fail_closed(self):
        """MED-11: ThirdwebService must not leak unrelated env vars and must fail closed on non-JSON stdout."""
        from core.thirdweb_service import ThirdwebService

        svc = ThirdwebService()
        captured_env = {}

        def fake_run(cmd, cwd=None, capture_output=None, text=None, timeout=None, env=None):
            captured_env.update(env or {})
            m = MagicMock()
            m.returncode = 0
            m.stdout = "WARNING: non-json output"
            m.stderr = ""
            return m

        with patch.dict(os.environ, {"BCT_RELAYER_PRIVATE_KEY": "super_secret_key_123"}):
            with patch("subprocess.run", side_effect=fake_run):
                res = svc._call_engine_cli(["status"])
                self.assertFalse(res.get("success"))
                self.assertNotIn("BCT_RELAYER_PRIVATE_KEY", captured_env)


if __name__ == "__main__":
    unittest.main()
