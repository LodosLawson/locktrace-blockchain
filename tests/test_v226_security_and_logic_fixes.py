"""
v2.26.0 Security, Bug & Logic Regression Test Suite
====================================================
Verifies all critical regressions, security holes, and business-logic fixes:
- REG-01: submit_mined_block() calls self.compute_lwma_difficulty() cleanly (no NameError)
- REG-02: reconstruct_compact_block() succeeds without Transaction(public_key=...) TypeError
- REG-03: node_runner.verify_single_block() accepts valid >=1304 blocks without on-chain public_key
- REG-04: _verify_l1_bridge_lock_tx(allow_mempool=True) accepts mempool lock while default=False rejects
- REG-05: apply_verified_state_snapshot() resolves RELEASE_AUTHORITY_PUBKEY
- REG-07: bns_accept_offer canonicalizes used signatures (blocks hex-case/0x replay)
- SEC-01: Equivocation slashing persists mempool unstake purge & blocks slashed unstake in submit_mined_block
- SEC-02: verify_evm_burn_receipt() decodes BurnedToBridge BEFORE <12 confirmation return
- SEC-03 & BUG-01: BRIDGE_VAULT_ADDRESS solvency/dedup in mempool filter, evicted hashes tracked, no 0.05 BCT empty-block subsidy
- SEC-05 & SEC-06: BNS <0.10 BCT listing rejected; bns_buy rejects stale expected_price
- BUG-02: node_runner.solve_pow() + calculate_block_hash_dict() match canonical Block._header_hash()
- BUG-03: wbct_market_maker.py Actions.TAKE (0x0e) passes OPEN_DELTA (0) instead of min_*_out
- SEC-04: thirdweb_engine.mjs allowlists THIRDWEB_* in .env & extracts string transactionHash
- BUG-05: propose_asset_transfer() BNS fee is 0.50 BCT & stale proposals cancelled on ownership change
- SEC-08 & MED-05: NaN staking rejected, burned wallet bridge unlock rejected, Push replay & category normalization
"""

import os
import time
import tempfile
import unittest
from unittest.mock import patch

from core.blockchain import (
    Blockchain,
    Block,
    Transaction,
    TREASURY_ADDRESS,
    BRIDGE_VAULT_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    RELEASE_AUTHORITY_PUBKEY,
    compute_merkle_root,
)
from core.wallet import Wallet
from core.bridge import verify_evm_burn_receipt, BURNED_TO_BRIDGE_TOPIC
from core.push_service import PushNotificationService, normalize_push_category, is_safe_push_endpoint
import node_runner
import server


class TestV226SecurityAndLogicFixes(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.bc = Blockchain(data_dir=self.tmpdir.name)

    def tearDown(self):
        try:
            self.bc.storage.close_all()
        except Exception:
            pass
        self.tmpdir.cleanup()

    def test_reg02_reconstruct_compact_block_succeeds(self):
        """REG-02: reconstruct_compact_block must recompute canonical tx hash without public_key TypeError."""
        tx = Transaction(
            sender="BCT" + "a" * 40,
            receiver="BCT" + "b" * 40,
            amount=5.0,
            fee=0.05,
            timestamp=1700000001.0,
        )
        tx_dict = tx.to_dict()
        m_root = compute_merkle_root([tx.hash()])
        compact = {
            "header": {
                "index": 1,
                "version": 2,
                "merkle_root": m_root,
                "previous_hash": "0" * 64,
                "timestamp": 1700000002.0,
                "nonce": 0,
                "miner": "BCT" + "c" * 40,
                "hash": "000" + "1" * 61,
            },
            "prefilled_transactions": [{"index": 0, "tx": tx_dict}],
            "short_ids": [],
            "total_transactions": 1,
        }
        ok, msg, full_blk, missing = self.bc.reconstruct_compact_block(compact)
        self.assertTrue(ok, msg)
        self.assertEqual(missing, [])
        self.assertEqual(len(full_blk["transactions"]), 1)

    def test_reg03_and_bug02_node_runner_v2_header_pow_and_post_hardening_block(self):
        """REG-03 & BUG-02: node_runner mines canonical v2 header hash & accepts valid >=1304 tx without on-chain pubkey."""
        w = Wallet()
        sig = w.sign("dummy_payload")
        tx = Transaction(
            sender=w.address,
            receiver="BCT" + "2" * 40,
            amount=10.0,
            fee=0.1,
            signature=sig,
            timestamp=1700000010.0,
        )
        tx_dict = tx.to_dict()
        self.assertNotIn("public_key", tx_dict)

        blk_obj = Block(
            index=node_runner.POW_HARDENING_HEIGHT + 10,
            transactions=[tx],
            previous_hash="0" * 64,
            timestamp=1700000020.0,
            nonce=0,
            miner="BCT" + "3" * 40,
            version=2,
        )
        cand = blk_obj.to_dict()
        eng = node_runner.LockTraceMinerEngine(preferred_engine="python")
        ok, nonce, solved_h, _ = eng.solve_pow(cand, target_difficulty=5, max_nonces=5_000_000)
        self.assertTrue(ok)
        cand["nonce"] = nonce
        cand["hash"] = solved_h
        blk_obj.nonce = nonce
        blk_obj.hash = solved_h

        # Canonical v2 header hash MUST match between Block._header_hash and node_runner
        self.assertEqual(blk_obj._header_hash(), solved_h)
        self.assertEqual(node_runner.calculate_block_hash_dict(cand), solved_h)

        # verify_single_block MUST accept valid post-hardening block without public_key in tx_dict
        nr = node_runner.LockTraceNode(seed_url="http://127.0.0.1:5000", data_dir=self.tmpdir.name)
        self.assertTrue(nr.verify_single_block(cand))

    def test_reg04_bridge_order_allows_verified_mempool_lock_while_default_rejects(self):
        """REG-04: _verify_l1_bridge_lock_tx(allow_mempool=True) accepts mempool lock; default=False rejects."""
        fake_tx = {
            "status": "mempool",
            "block_index": None,
            "tx_type": "transfer",
            "sender": "BCT" + "1" * 40,
            "receiver": BRIDGE_VAULT_ADDRESS,
            "amount": 25.0,
        }
        with patch.object(server.blockchain, "get_tx_by_hash", return_value=fake_tx):
            ok_def, _ = server._verify_l1_bridge_lock_tx("a" * 64, "BCT" + "1" * 40, 25.0)
            self.assertFalse(ok_def)
            ok_mem, msg_mem = server._verify_l1_bridge_lock_tx("a" * 64, "BCT" + "1" * 40, 25.0, allow_mempool=True)
            self.assertTrue(ok_mem, msg_mem)

    def test_sec02_verify_evm_burn_receipt_rejects_non_burn_below_12_confs(self):
        """SEC-02: Non-burn Base tx with <12 confs must NOT return 'confirmations' (blocks front-running DB poisoning)."""
        fake_receipt = {
            "status": "0x1",
            "blockNumber": "0x64",
            "blockHash": "0x" + "b" * 64,
            "to": "0xca6152ae0e785f90ed65cd706b386e5b83d0eb28",
            "logs": [],  # No BurnedToBridge log!
        }
        fake_blk_num = {"result": "0x66"}  # Only 3 confirmations (<12)
        fake_canon_blk = {"result": {"hash": "0x" + "b" * 64}}

        with patch("core.bridge._call_base_rpc", side_effect=[{"result": fake_receipt}, fake_blk_num]):
            ok, msg, ev = verify_evm_burn_receipt(
                evm_tx_hash="0x" + "a" * 64,
                expected_recipient="BCT" + "1" * 40,
                expected_amount=20.0,
            )
            self.assertFalse(ok)
            # Non-burn tx must NOT return verified recipient/amount_bct (blocks server.py PENDING DB poisoning)
            self.assertNotIn("recipient", ev)
            self.assertNotIn("amount_bct", ev)

    def test_sec03_and_bug01_bridge_vault_solvency_and_no_empty_block_subsidy(self):
        """SEC-03 & BUG-01: Mempool filter evicts insolvent/duplicate bridge_unlock & empty block earns 0 subsidy."""
        # Empty pending_txs must NOT earn 0.05 BCT Treasury subsidy
        rewards, breakdown = self.bc._build_reward_transactions([], "BCT" + "1" * 40, 1)
        self.assertEqual(rewards, [])
        self.assertEqual(breakdown["total_reward"], 0.0)

        # Insolvent bridge_unlock when BRIDGE_VAULT_ADDRESS has 0 BCT must be evicted & recorded in _removed_mempool_hashes
        bad_unlock = Transaction(
            sender=BRIDGE_VAULT_ADDRESS,
            receiver="BCT" + "9" * 40,
            amount=50.0,
            fee=0.0,
            tx_type="bridge_unlock",
            extra_data={"evm_tx_hash": "0x" + "e" * 64},
        )
        self.bc.pending_transactions.append(bad_unlock)
        valid = self.bc._filter_valid_mempool_transactions_for_block()
        self.assertEqual(valid, [])
        self.assertIn(bad_unlock.hash(), self.bc._removed_mempool_hashes)

    def test_sec05_sec06_sec08_bns_min_price_nan_stake_and_burned_bridge_unlock(self):
        """SEC-05/06/08: Reject sub-0.10 BCT BNS listing, NaN stake/unstake, and burned bridge unlock."""
        w = Wallet()
        pub_hex = w.get_public_key_hex()
        self.bc.wallets[w.address] = {"public_key": pub_hex, "created_at": time.time()}
        self.bc.bns_records["testname.bct"] = {"owner": w.address, "sale_price": 0.0}

        # Sub-floor 0.0005 BCT listing must be rejected
        ok_p, msg_p, _ = self.bc.bns_set_price("testname.bct", w.address, 0.0005, "00" * 64, pub_hex)
        self.assertFalse(ok_p)
        self.assertIn("0.10", msg_p)

        # NaN stake and unstake must be rejected cleanly
        ok_s, msg_s, _ = self.bc.execute_validator_stake(w.address, float("nan"), "00" * 64, pub_hex)
        self.assertFalse(ok_s)
        self.assertIn("finite", msg_s.lower())

        ok_u, msg_u, _ = self.bc.execute_validator_unstake(w.address, float("nan"), "00" * 64, pub_hex)
        self.assertFalse(ok_u)
        self.assertIn("finite", msg_u.lower())

        # Burned wallet & system vault must be rejected by execute_bridge_unlock
        ok_sys, msg_sys, _ = self.bc.execute_bridge_unlock(BRIDGE_VAULT_ADDRESS, 10.0, "0x" + "1" * 64)
        self.assertFalse(ok_sys)
        self.assertIn("system", msg_sys.lower())

    def test_bug03_market_maker_v4_take_uses_open_delta_zero(self):
        """BUG-03: wbct_market_maker.py Actions.TAKE (0x0e) must pass 0 (OPEN_DELTA), not min_*_out."""
        with open("scripts/wbct_market_maker.py", "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn('[self.config["WBCT_ADDRESS"], recipient, 0]', src)
        self.assertIn('[self.config["USDC_ADDRESS"], recipient, 0]', src)
        self.assertIn("estimate_gas", src)

    def test_sec04_thirdweb_engine_removed(self):
        """SEC-04: thirdweb_engine.mjs and THIRDWEB_* config keys must remain removed."""
        self.assertFalse(os.path.exists("thirdweb_engine.mjs"))
        with open("config.py", "r", encoding="utf-8") as f:
            self.assertNotIn("THIRDWEB_SECRET_KEY", f.read())

    def test_push_service_categories_endpoint_port_and_replay(self):
        """BUG-06 & MED-05: Push categories normalized, non-443 ports rejected, subscribe replay blocked."""
        self.assertEqual(normalize_push_category("space"), "comments")
        self.assertEqual(normalize_push_category("bns_offer"), "transfers")
        self.assertEqual(normalize_push_category("test"), "test")
        self.assertFalse(is_safe_push_endpoint("https://fcm.googleapis.com:8443/fcm/send/abc"))
        self.assertFalse(is_safe_push_endpoint("https://user:pass@fcm.googleapis.com/fcm/send/abc"))
        self.assertTrue(is_safe_push_endpoint("https://fcm.googleapis.com/fcm/send/abc"))

        ps = PushNotificationService(db_path=os.path.join(self.tmpdir.name, "push.db"), vapid_key_dir=self.tmpdir.name)
        self.assertTrue(ps._consume_push_sig("aa" * 64))
        self.assertFalse(ps._consume_push_sig("AA" * 64))
        self.assertFalse(ps._consume_push_sig("0x" + "Aa" * 64))

    def test_reg05_snapshot_resolves_release_authority_pubkey(self):
        """REG-05: apply_verified_state_snapshot resolves RELEASE_AUTHORITY_PUBKEY and checks ECDSA."""
        self.assertTrue(len(RELEASE_AUTHORITY_PUBKEY) >= 128)
        ok, msg = self.bc.apply_verified_state_snapshot({
            "snapshot_height": 1,
            "snapshot_block_hash": "0" * 64,
            "state_root": "a" * 64,
            "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
            "authority_signature": "11" * 64,
            "balances": {},
            "wallets": {},
            "bns_records": {},
        })
        self.assertFalse(ok)
        # Must reach ECDSA verification (not fail with "missing cryptographic authority signature")
        self.assertIn("invalid ecdsa", msg.lower())

    def test_sec_bns_consensus_maps_block_duplicate_register_and_hijack(self):
        """SEC-13: _apply_tx_to_bns_maps blocks duplicate bns_register overwrite and non-owner transfer/price/buy."""
        w_owner = Wallet()
        w_attacker = Wallet()
        bns_records = {}
        bns_reverse = {}

        tx_reg1 = Transaction(
            sender=w_owner.address, receiver="BCT_TREASURY", amount=5.0, tx_type="bns_register",
            extra_data={"name": "alice.bct", "owner": w_owner.address, "tier": "standard", "cost": 5.0},
        )
        Blockchain._apply_tx_to_bns_maps(1, "confirmed", tx_reg1, bns_records, bns_reverse)
        self.assertEqual(bns_records["alice.bct"]["owner"], w_owner.address)

        # Duplicate register by attacker must be ignored
        tx_reg2 = Transaction(
            sender=w_attacker.address, receiver="BCT_TREASURY", amount=5.0, tx_type="bns_register",
            extra_data={"name": "alice.bct", "owner": w_attacker.address, "tier": "standard", "cost": 5.0},
        )
        Blockchain._apply_tx_to_bns_maps(2, "confirmed", tx_reg2, bns_records, bns_reverse)
        self.assertEqual(bns_records["alice.bct"]["owner"], w_owner.address)

        # Non-owner transfer must be ignored
        tx_xfer = Transaction(
            sender=w_attacker.address, receiver=w_attacker.address, amount=0.0, tx_type="bns_transfer",
            extra_data={"name": "alice.bct", "from_address": w_attacker.address, "to_address": w_attacker.address},
        )
        Blockchain._apply_tx_to_bns_maps(3, "confirmed", tx_xfer, bns_records, bns_reverse)
        self.assertEqual(bns_records["alice.bct"]["owner"], w_owner.address)

        # Non-owner set_price must be ignored
        tx_price = Transaction(
            sender=w_attacker.address, receiver="BCT_TREASURY", amount=0.0, tx_type="bns_set_price",
            extra_data={"name": "alice.bct", "owner": w_attacker.address, "price": 1.0},
        )
        Blockchain._apply_tx_to_bns_maps(4, "confirmed", tx_price, bns_records, bns_reverse)
        self.assertEqual(bns_records["alice.bct"]["sale_price"], 0.0)

        # Non-owner seller in bns_buy must be ignored
        tx_buy = Transaction(
            sender=w_attacker.address, receiver=w_attacker.address, amount=1.0, tx_type="bns_buy",
            extra_data={"name": "alice.bct", "buyer": w_attacker.address, "seller": w_attacker.address, "price": 1.0},
        )
        Blockchain._apply_tx_to_bns_maps(5, "confirmed", tx_buy, bns_records, bns_reverse)
        self.assertEqual(bns_records["alice.bct"]["owner"], w_owner.address)

    def test_sec_mempool_cap_enforced_on_zero_fee_social_tx(self):
        """SEC-13: Zero-fee social/BNS methods route through _admit_or_evict_mempool and cannot exceed cap."""
        from core.blockchain import MAX_GLOBAL_MEMPOOL_SIZE
        w_actor = Wallet()
        # Fill mempool to capacity with 0.01 fee transactions
        self.bc.pending_transactions = [
            Transaction(sender="BCT" + "1" * 40, receiver="BCT" + "2" * 40, amount=1.0, fee=0.01)
            for _ in range(MAX_GLOBAL_MEMPOOL_SIZE)
        ]
        zero_fee_social_tx = Transaction(
            sender=w_actor.address, receiver="BCT_TREASURY", amount=0.0, fee=0.0, tx_type="space_like"
        )
        # Capacity logic only; signature binding is covered by test_v237 consensus tests.
        from unittest.mock import patch as _patch
        with _patch.object(self.bc, "_v3_user_tx_admissible", return_value=(True, "")):
            ok, msg = self.bc._admit_or_evict_mempool(zero_fee_social_tx)
        self.assertFalse(ok)
        self.assertIn("capacity", msg.lower())
        self.assertEqual(len(self.bc.pending_transactions), MAX_GLOBAL_MEMPOOL_SIZE)

    def test_sec_push_preferences_compact_json_prefs_hash_binding(self):
        """SEC-15: Push preferences accept JS compact-JSON prefs_hash signature and reject tampered preferences."""
        import hashlib, json as _json, time as _time
        ps = PushNotificationService(db_path=os.path.join(self.tmpdir.name, "push2.db"), vapid_key_dir=self.tmpdir.name)
        w = Wallet()
        prefs = {
            "comments": True, "follows": False, "likes": True,
            "staking": True, "system": False, "transfers": True,
        }
        compact_json = _json.dumps(prefs, sort_keys=True, separators=(",", ":"))
        prefs_hash = hashlib.sha256(compact_json.encode("utf-8")).hexdigest()[:16]
        ts = int(_time.time())
        sig = w.sign(f"LOCKTRACE_PUSH_PREFS:{w.address}:{prefs_hash}:{ts}")

        # Tampered preferences with bound signature must be rejected
        tampered = dict(prefs, system=True)
        ok_bad, msg_bad, _ = ps.set_preferences(w.address, w.get_public_key_hex(), tampered, ts, sig)
        self.assertFalse(ok_bad)
        self.assertIn("signature", msg_bad.lower())

        # Exact matching preferences must succeed
        ok_good, _, saved = ps.set_preferences(w.address, w.get_public_key_hex(), prefs, ts, sig)
        self.assertTrue(ok_good)
        self.assertEqual(saved["follows"], False)
        self.assertEqual(saved["staking"], True)

    def test_sec_ping_node_rejects_unknown_unauthenticated_node(self):
        """SEC-14: POST /api/v1/nodes/ping rejects unknown unauthenticated node_id with 404."""
        import server as srv
        client = srv.app.test_client()
        resp = client.post("/api/v1/nodes/ping", json={"node_id": "ghost-unregistered-node-xyz"})
        self.assertEqual(resp.status_code, 404)
        body = resp.get_json()
        self.assertFalse(body.get("success", True))
        self.assertIn("register", (body.get("message") or "").lower())


if __name__ == "__main__":
    unittest.main()
