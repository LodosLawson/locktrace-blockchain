"""
Local-only Red->Green security & bug regression suite for the Full-Stack Audit.
100% offline/local — zero live network calls!
"""

import os
import tempfile
import time
import unittest
from unittest.mock import patch

import node_runner
from core.storage import SQLiteStorage
from core.push_service import PushNotificationService
from core.blockchain import Blockchain, Transaction, TREASURY_ADDRESS, VALIDATOR_STAKE_VAULT_ADDRESS, BRIDGE_VAULT_ADDRESS
from core.bridge import BridgeManager


class TestFullAuditRemediation(unittest.TestCase):
    # 1. SQLiteStorage bare filename crash
    def test_storage_bare_filename_no_crash(self):
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            try:
                os.chdir(td)
                st = SQLiteStorage("bare_local_test.db")
                self.assertTrue(os.path.exists(os.path.join(td, "bare_local_test.db")))
                conn = st._connect()
                conn.force_close()
            finally:
                os.chdir(orig_cwd)

    # 2. SQLiteStorage atomic snapshot reads
    def test_storage_uses_begin_deferred_snapshots(self):
        with open("core/storage.py", "r", encoding="utf-8") as f:
            src = f.read()
        self.assertIn("BEGIN DEFERRED", src)

    # 3. /api/v1/notifications/test-push no longer crashes with AttributeError 500
    def test_server_test_push_no_attribute_error_500(self):
        import server
        kp = node_runner.PureSecp256k1.generate_keypair()
        ts = int(time.time())
        sig = node_runner.PureSecp256k1.sign_sha256(kp["private_key"], f"PUSH_TEST:{kp['address']}:{ts}")
        client = server.app.test_client()
        res = client.post(
            "/api/v1/notifications/test-push",
            json={
                "wallet_address": kp["address"],
                "public_key": kp["public_key"],
                "signature": sig,
                "timestamp": ts,
            },
        )
        # Must NOT be 500 (expected 404 "no subscriptions" or 200 or 503 if push disabled)
        self.assertNotEqual(res.status_code, 500, msg=f"Crashed with 500: {res.get_data(as_text=True)}")

    # 4. _verify_l1_bridge_lock_tx rejects unconfirmed mempool transactions
    def test_server_bridge_lock_rejects_unconfirmed_mempool_tx(self):
        import server
        fake_mempool_tx = {
            "tx_hash": "a" * 64,
            "tx_type": "transfer",
            "sender": "BCT" + "1" * 40,
            "receiver": BRIDGE_VAULT_ADDRESS,
            "amount": 20.0,
            "status": "pending",
            "block_index": None,
        }
        with patch.object(server.blockchain, "get_tx_by_hash", return_value=fake_mempool_tx):
            ok, msg = server._verify_l1_bridge_lock_tx("a" * 64, "BCT" + "1" * 40, 20.0)
        self.assertFalse(ok, msg="Unconfirmed mempool tx must NOT be accepted as LOCKED")
        self.assertIn("confirm", msg.lower())

    # 5. /api/v1/bridge/claim_burn must NOT poison bridge_transactions before EVM verification
    def test_server_claim_burn_does_not_poison_db_before_evm_verification(self):
        import server
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            bm = BridgeManager(db_path=os.path.join(td, "bridge_test.db"))
            fake_hash = "0x" + "de" * 32
            attacker_bct = "BCT" + "f" * 40
            client = server.app.test_client()
            with patch.object(server, "bridge_manager", bm), \
                 patch.object(server, "verify_evm_burn_receipt", return_value=(False, "Transaction not found on Base", {})):
                res = client.post(
                    "/api/v1/bridge/claim_burn",
                    json={
                        "evm_tx_hash": fake_hash,
                        "bct_address": attacker_bct,
                        "amount": 25.0,
                        "evm_sender": "0x" + "11" * 20,
                    },
                )
            self.assertEqual(res.status_code, 400)
            with bm._get_connection() as conn:
                row = conn.execute(
                    "SELECT * FROM bridge_transactions WHERE lower(tx_hash_evm) = lower(?)",
                    (fake_hash,),
                ).fetchone()
            self.assertIsNone(row, msg="Unverified claim_burn poisoned bridge_transactions DB before verification!")

    # 6. Slashed validator unstake evicted from mempool
    def test_blockchain_slashed_validator_unstake_evicted_from_mempool(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            bc = Blockchain(auto_mine=False, data_dir=td)
            val_addr = "BCT" + "2" * 40
            bc._ensure_ledger_index()
            bc._confirmed_units_map[VALIDATOR_STAKE_VAULT_ADDRESS] = 5000 * 100_000_000
            bc._confirmed_stakes_map[val_addr] = 2000 * 100_000_000
            bc.slashed_validators[val_addr] = {"slashed": True}

            unstake_tx = Transaction(
                sender=VALIDATOR_STAKE_VAULT_ADDRESS,
                receiver=val_addr,
                amount=2000.0,
                fee=0.0,
                signature="00" * 64,
                tx_type="validator_unstake",
            )
            bc.pending_transactions = [unstake_tx]
            valid = bc._filter_valid_mempool_transactions_for_block()
            self.assertEqual(len(valid), 0, msg="Slashed validator's unstake escaped mempool filter!")

    # 7. sender_pays transfer fee enforced in mempool filter (no negative balance)
    def test_blockchain_sender_pays_fee_enforced_in_mempool_filter(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            bc = Blockchain(auto_mine=False, data_dir=td)
            alice = "BCT" + "3" * 40
            bob = "BCT" + "4" * 40
            bc._ensure_ledger_index()
            bc._confirmed_units_map[alice] = 10 * 100_000_000  # Exactly 10.0 BCT

            # Transfer 10.0 BCT + 0.10 BCT fee (sender_pays) -> requires 10.10 BCT > 10.0 BCT!
            tx = Transaction(
                sender=alice,
                receiver=bob,
                amount=10.0,
                fee=0.10,
                signature="11" * 64,
                tx_type="transfer",
                extra_data={"fee_mode": "sender_pays"},
            )
            bc.pending_transactions = [tx]
            valid = bc._filter_valid_mempool_transactions_for_block()
            self.assertEqual(len(valid), 0, msg="sender_pays transfer overdrafted sender in mempool filter!")

    # 8. BNS fee conservation (bns_set_primary, bns_offer, bns_cancel_offer in fee_bearing_types)
    def test_blockchain_bns_fee_conservation(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            bc = Blockchain(auto_mine=False, data_dir=td)
            alice = "BCT" + "5" * 40
            units = {alice: 100 * 100_000_000, TREASURY_ADDRESS: 0}
            for ttype in ("bns_set_primary", "bns_offer", "bns_cancel_offer"):
                tx = Transaction(
                    sender=alice,
                    receiver=TREASURY_ADDRESS,
                    amount=0.05,
                    fee=0.025,
                    signature="22" * 64,
                    tx_type=ttype,
                )
                bc._apply_tx_to_ledger_maps(tx, units, {}, {}, set(), set())
            # Total debited from alice = 3 * 0.05 = 0.15 BCT -> Treasury must receive FULL 0.15 BCT (15_000_000 units)
            self.assertEqual(units[TREASURY_ADDRESS], 15_000_000, msg="Supply conservation leak in BNS fee_bearing_types!")

    # 9. Push service endpoint hijack prevention + mixed-case normalization
    def test_push_service_prevents_hijack_and_normalizes_case(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            ps = PushNotificationService(db_path=os.path.join(td, "push_test.db"))
            victim = node_runner.PureSecp256k1.generate_keypair()
            attacker = node_runner.PureSecp256k1.generate_keypair()
            endpoint = "https://fcm.googleapis.com/fcm/send/test-device-token-12345"
            import hashlib
            ep_hash = hashlib.sha256(endpoint.encode("utf-8")).hexdigest()
            ts = int(time.time())

            v_sig = node_runner.PureSecp256k1.sign_sha256(victim["private_key"], f"LOCKTRACE_PUSH_SUB:{victim['address']}:{ep_hash}:{ts}")
            ok, msg = ps.subscribe(victim["address"], victim["public_key"], {"endpoint": endpoint, "keys": {"p256dh": "A" * 32, "auth": "victim_secret_auth"}}, ts, v_sig)
            self.assertTrue(ok, msg=msg)

            # Mixed-case lookup MUST find victim's subscription
            upper_addr = "BCT" + victim["address"][3:].upper()
            subs = ps.get_subscriptions_for_wallet(upper_addr)
            self.assertEqual(len(subs), 1, msg="Mixed-case wallet address missed push subscriptions!")

            # Attacker with DIFFERENT auth secret trying to steal victim's endpoint MUST be rejected
            a_sig = node_runner.PureSecp256k1.sign_sha256(attacker["private_key"], f"LOCKTRACE_PUSH_SUB:{attacker['address']}:{ep_hash}:{ts}")
            ok_att, msg_att = ps.subscribe(attacker["address"], attacker["public_key"], {"endpoint": endpoint, "keys": {"p256dh": "B" * 32, "auth": "wrong_attacker_auth"}}, ts, a_sig)
            self.assertFalse(ok_att, msg="Attacker hijacked victim's push endpoint!")

            # Default notification preferences: likes/comments/follows ON; staking/transfers/system OFF
            defs = ps.get_preferences(victim["address"])
            self.assertTrue(defs["likes"])
            self.assertTrue(defs["comments"])
            self.assertTrue(defs["follows"])
            self.assertFalse(defs["staking"])
            self.assertFalse(defs["transfers"])
            self.assertFalse(defs["system"])

            # Authenticated preference update enables staking rewards
            p_sig = node_runner.PureSecp256k1.sign_sha256(victim["private_key"], f"LOCKTRACE_PUSH_PREFS:{victim['address']}:{ts}")
            ok_p, _, saved_p = ps.set_preferences(victim["address"], victim["public_key"], {"staking": True, "likes": False}, ts, p_sig)
            self.assertTrue(ok_p)
            self.assertTrue(saved_p["staking"])
            self.assertFalse(saved_p["likes"])

    # 10. Thirdweb endpoints completely removed from server
    def test_thirdweb_endpoints_removed(self):
        import server
        client = server.app.test_client()
        res = client.get("/api/v1/thirdweb/status/00000000-0000-0000-0000-000000000000")
        self.assertEqual(res.status_code, 404, msg=f"Removed thirdweb endpoint still active: {res.status_code}")

    # 11. Static security invariants for Relayer, Market Maker, Frontend & SW
    def test_relayer_market_maker_and_frontend_hardening(self):
        with open("core/bridge_relayer.py", "r", encoding="utf-8") as f:
            rel = f.read()
        self.assertNotIn("is_finalized = (tip_b >= l1_b_idx)", rel)

        with open("scripts/wbct_market_maker.py", "r", encoding="utf-8") as f:
            mm = f.read()
        self.assertNotIn("int(time.time()) + 1800", mm)
        self.assertIn("MAX_SLIPPAGE_BPS", mm)

        with open("frontend/sw.js", "r", encoding="utf-8") as f:
            sw = f.read()
        self.assertIn("content-type", sw.lower())

        with open("frontend/simple-mode/simple-mode.js", "r", encoding="utf-8") as f:
            sm = f.read()
        self.assertIn("applySimpleModeState(false, false)", sm)


if __name__ == "__main__":
    unittest.main(verbosity=2)
