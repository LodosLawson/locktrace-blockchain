import os
import sys
import json
import time
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.wallet import Wallet
from core.mnemonic import mnemonic_to_private_key, generate_mnemonic
from core.blockchain import (
    Blockchain,
    Transaction,
    TREASURY_ADDRESS,
    BRIDGE_VAULT_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    ATOMIC_UNIT,
)
from core.bridge import BridgeManager
from config import Config
import server
import node_runner


class TestV228SecurityHardening(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.bc = Blockchain(auto_mine=False, data_dir=self.tmpdir.name)
        self.orig_bc = server.blockchain
        self.orig_bm = server.bridge_manager
        server.blockchain = self.bc
        server.bridge_manager = BridgeManager(db_path=os.path.join(self.tmpdir.name, "bridge.db"))
        server.app.config["TESTING"] = True
        self.client = server.app.test_client()

    def tearDown(self):
        server.blockchain = self.orig_bc
        server.bridge_manager = self.orig_bm
        try:
            self.bc.close()
        except Exception:
            pass
        self.tmpdir.cleanup()

    def _fund(self, addr: str, amount: float):
        tx = Transaction(
            sender=TREASURY_ADDRESS,
            receiver=addr,
            amount=amount,
            fee=0.0,
            signature=f"test_fund_{addr}_{time.time_ns()}",
            tx_type="reward",
        )
        self.bc.pending_transactions.append(tx)
        self.bc.mine_pending_block()

    # ── #6: Snapshot Hardening ──────────────────────────────────────────
    def test_06_snapshot_deterministic_root_anti_rollback_and_state_preservation(self):
        w = Wallet()
        self.bc.register_wallet(w.address, w.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(w.address, 1500.0)

        # Mutating self.balances cache must NOT affect compute_state_root()
        root_before = self.bc.compute_state_root()
        self.bc.balances[w.address] = 999999999.0
        root_after = self.bc.compute_state_root()
        self.assertEqual(root_before, root_after)

        # Burn a wallet and verify burned_wallets / used_signatures survive snapshot restore
        w_burn = Wallet()
        self.bc.register_wallet(w_burn.address, w_burn.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(w_burn.address, 10.0)
        burn_payload = f"WALLET_BURN:{w_burn.address}:PERMANENT_IRREVERSIBLE_DESTROY"
        ok_b, _msg_b, _res_b = self.bc.burn_wallet(
            w_burn.address, w_burn.sign(burn_payload), w_burn.get_public_key_hex(), signed_payload=burn_payload
        )
        self.assertTrue(ok_b)
        self.bc.mine_pending_block()

        snap = self.bc.get_state_snapshot()
        self.assertIn(w_burn.address, snap["burned_wallets"])
        self.assertTrue(len(snap["used_signatures"]) > 0)

        # Rollback to older height must be rejected
        old_snap = dict(snap)
        old_snap["snapshot_height"] = 0
        ok_rb, msg_rb = self.bc.apply_verified_state_snapshot(old_snap, require_authority_signature=False)
        self.assertFalse(ok_rb)
        self.assertIn("rollback", msg_rb.lower())

        # Applying current-height snapshot preserves burned_wallets and used_signatures
        ok_ap, _msg_ap = self.bc.apply_verified_state_snapshot(snap, require_authority_signature=False)
        self.assertTrue(ok_ap)
        self.assertTrue(self.bc.is_wallet_burned(w_burn.address))
        self.assertTrue(len(self.bc._confirmed_used_sigs) > 0)

    def test_06_node_runner_rejects_unsigned_snapshot(self):
        snap = self.bc.get_state_snapshot()
        snap["snapshot_height"] = 5
        node = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        node.chain_lock = server.threading.Lock()
        node.snapshot_height = 0
        node.local_height = 0
        node.request = lambda path, timeout=15.0: {"success": True, "data": snap}
        self.assertFalse(node.sync_state_snapshot())

    # ── #7 & #8: Replay, Stake Separation, System Vaults, BNS Binding ───
    def test_07_08_vault_transfers_blocked_and_domain_separated_signing(self):
        alice = Wallet()
        bob = Wallet()
        self.bc.register_wallet(alice.address, alice.get_public_key_hex(), grant_welcome_bonus=False)
        self.bc.register_wallet(bob.address, bob.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(alice.address, 2000.0)

        # Direct transfer to VALIDATOR_STAKE_VAULT_ADDRESS and TREASURY_ADDRESS must be blocked
        for vault in (VALIDATOR_STAKE_VAULT_ADDRESS, TREASURY_ADDRESS):
            sig = alice.sign(f"{alice.address}{vault}10.0")
            ok, msg, _ = self.bc.create_transaction(alice.address, vault, 10.0, sig, alice.get_public_key_hex())
            self.assertFalse(ok)
            self.assertIn("system vault", msg.lower())

        # Legacy transfer-format signature must NOT work on /api/v1/validator/stake
        ts_str = f"{time.time():.3f}"
        nonce = self.bc.get_account_nonce(alice.address)
        legacy_stake_sig = alice.sign(f"{alice.address}{VALIDATOR_STAKE_VAULT_ADDRESS}1000:{ts_str}:{nonce}")
        resp_stake = self.client.post("/api/v1/validator/stake", json={
            "sender": alice.address,
            "amount": 1000,
            "public_key": alice.get_public_key_hex(),
            "signature": legacy_stake_sig,
            "timestamp": ts_str,
            "nonce": nonce,
        })
        self.assertEqual(resp_stake.status_code, 403)

        # Timestamp-less transfer must be rejected with 401
        no_ts_sig = alice.sign(f"TX:{Config.NETWORK_NAME}:{alice.address}:{bob.address}:10:{nonce}")
        resp_nots = self.client.post("/api/v1/transaction", json={
            "sender": alice.address,
            "receiver": bob.address,
            "amount": 10,
            "public_key": alice.get_public_key_hex(),
            "signature": no_ts_sig,
            "nonce": nonce,
        })
        self.assertEqual(resp_nots.status_code, 401)

        # Network-bound TX:mainnet:... transfer with timestamp & nonce succeeds
        ts_ok = f"{time.time():.3f}"
        tx_sig = alice.sign(f"TX:{Config.NETWORK_NAME}:{alice.address}:{bob.address}:10:{ts_ok}:{nonce}")
        resp_ok = self.client.post("/api/v1/transaction", json={
            "sender": alice.address,
            "receiver": bob.address,
            "amount": 10,
            "public_key": alice.get_public_key_hex(),
            "signature": tx_sig,
            "timestamp": ts_ok,
            "nonce": nonce,
        })
        self.assertEqual(resp_ok.status_code, 201)

    # ── #9: Node Registration Auth, Read-Only get_nodes, DNS Pinning ────
    def test_09_node_auth_readonly_get_nodes_and_ssrf_guard(self):
        # Unauthenticated /nodes/register must be rejected (403)
        resp = self.client.post("/api/v1/nodes/register", json={
            "node_id": "unauth-spoof-node",
            "miner_address": Wallet().address,
        })
        self.assertEqual(resp.status_code, 403)

        # Authenticated node registration succeeds
        val = Wallet()
        self.bc.register_wallet(val.address, val.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(val.address, 2000.0)
        stake_payload = f"VALIDATOR_STAKE:{val.address}:1000"
        ok_s, _m_s, _r_s = self.bc.execute_validator_stake(
            val.address, 1000.0, val.sign(stake_payload), val.get_public_key_hex(), signed_payload=stake_payload
        )
        self.assertTrue(ok_s)
        self.bc.mine_pending_block()

        ts = f"{time.time():.3f}"
        sig = val.sign(f"NODE:val-node-1:{val.address}:{ts}")
        resp_ok = self.client.post("/api/v1/nodes/register", json={
            "node_id": "val-node-1",
            "miner_address": val.address,
            "public_key": val.get_public_key_hex(),
            "signature": sig,
            "timestamp": ts,
        })
        self.assertEqual(resp_ok.status_code, 201)

        # get_active_peer_miners ignores unauthenticated nodes
        self.bc.nodes["unauth-injected"] = {
            "node_id": "unauth-injected",
            "miner_address": val.address,
            "is_genesis": False,
            "auth_verified": False,
            "last_seen": time.time(),
        }
        self.bc.nodes["val-node-1"]["auth_verified"] = False
        self.assertEqual(len(self.bc.get_active_peer_miners()), 0)
        self.bc.nodes["val-node-1"]["auth_verified"] = True
        self.assertEqual(len(self.bc.get_active_peer_miners()), 1)

        # get_nodes() must be strictly read-only and NOT wipe blocks_attested at 75s
        self.bc.nodes["val-node-1"]["blocks_attested"] = 7
        self.bc.nodes["val-node-1"]["last_seen"] = time.time() - 75.0
        self.bc._get_storage().save_nodes_only(self.bc.nodes)
        _ = self.bc.get_nodes()
        self.assertIn("val-node-1", self.bc.nodes)
        self.assertEqual(self.bc.nodes["val-node-1"]["blocks_attested"], 7)

        # SSRF / DNS pinning rejects loopback & private IPs
        self.assertIsNone(Blockchain._resolve_safe_peer_endpoint("http://127.0.0.1:5000"))
        self.assertIsNone(Blockchain._resolve_safe_peer_endpoint("http://169.254.169.254/latest"))

    # ── #10: Honest Fork Rejection vs True Equivocation Slashing ────────
    def test_10_honest_fork_not_slashed_but_true_equivocation_slashed(self):
        val = Wallet()
        self.bc.register_wallet(val.address, val.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(val.address, 2000.0)
        stake_payload = f"VALIDATOR_STAKE:{val.address}:1000"
        self.bc.execute_validator_stake(
            val.address, 1000.0, val.sign(stake_payload), val.get_public_key_hex(), signed_payload=stake_payload
        )
        self.bc.mine_pending_block()

        tip_idx = self.bc.chain[-1].index
        canon_hash = self.bc.chain[-1].hash.lower()
        fork_hash = "f" * 64

        # 1) Honest validator on a transient fork submits fork_hash first -> rejected, NOT slashed
        ts1 = f"{time.time():.3f}"
        sig1 = val.sign(f"ATTEST:v1:{tip_idx}:{fork_hash}:{ts1}")
        ok1, _m1, _ = self.bc.attest_block("v1", val.address, tip_idx, fork_hash, val.get_public_key_hex(), sig1, ts1)
        self.assertFalse(ok1)
        self.assertNotIn(val.address, self.bc.slashed_validators)

        # 2) Same honest validator reorgs and attests canonical hash -> succeeds!
        ts2 = f"{time.time():.3f}"
        sig2 = val.sign(f"ATTEST:v1:{tip_idx}:{canon_hash}:{ts2}")
        ok2, _m2, _ = self.bc.attest_block("v1", val.address, tip_idx, canon_hash, val.get_public_key_hex(), sig2, ts2)
        self.assertTrue(ok2)
        self.assertNotIn(val.address, self.bc.slashed_validators)
        # Single validator must NOT solo-finalize block
        self.assertFalse(self.bc.chain[tip_idx].finalized)

        # 3) Malicious equivocation: after attesting canonical hash, signing a conflicting hash -> SLASHED!
        ts3 = f"{time.time():.3f}"
        sig3 = val.sign(f"ATTEST:v1:{tip_idx}:{fork_hash}:{ts3}")
        ok3, msg3, _ = self.bc.attest_block("v1", val.address, tip_idx, fork_hash, val.get_public_key_hex(), sig3, ts3)
        self.assertFalse(ok3)
        self.assertIn("equivocation", msg3.lower())
        self.assertIn(val.address, self.bc.slashed_validators)

    # ── #11: Welcome Bonus Public Key & IPv6 /64 Normalization ──────────
    def test_11_welcome_bonus_requires_pubkey_and_ipv6_prefix(self):
        w = Wallet()
        ok, _ = self.bc.register_wallet(w.address, "", grant_welcome_bonus=True)
        self.assertTrue(ok)
        self.assertEqual(self.bc.get_balance(w.address), 0.0)

        self.assertEqual(
            server._normalize_rate_limit_ip("2001:db8:abcd:0012::1"),
            server._normalize_rate_limit_ip("2001:db8:abcd:0012:ffff::9999"),
        )

    # ── #13: Insolvency Visibility ──────────────────────────────────────
    def test_13_insolvency_visibility(self):
        ok_sol, neg = self.bc.check_solvency_quick()
        self.assertTrue(ok_sol)
        self.assertEqual(neg, [])

        bad_addr = Wallet().address
        self.bc._confirmed_units_map[bad_addr] = -500
        self.bc._unit_balances_map[bad_addr] = -500
        ok_sol2, neg2 = self.bc.check_solvency_quick()
        self.assertFalse(ok_sol2)
        self.assertIn(bad_addr, neg2)

    # ── #14: Bridge Hardening ───────────────────────────────────────────
    def test_14_bridge_no_admin_bypass_state_guard_and_o1_index(self):
        w = Wallet()
        self.bc.register_wallet(w.address, w.get_public_key_hex(), grant_welcome_bonus=False)

        # claim_burn must fail closed on network_error EVEN WITH ADMIN_API_KEY
        with patch.object(
            server,
            "verify_evm_burn_receipt",
            return_value=(False, "RPC down", {"network_error": True}),
        ):
            resp = self.client.post(
                "/api/v1/bridge/claim_burn",
                headers={"X-API-Key": Config.ADMIN_API_KEY},
                json={
                    "evm_tx_hash": "0x" + "ab" * 32,
                    "bct_address": w.address,
                    "amount": 20.0,
                },
            )
            self.assertEqual(resp.status_code, 503)

        # complete_bridge must reject FAILED -> COMPLETED
        bm = server.bridge_manager
        created = bm.create_bridge_order(
            direction="L1_TO_EVM",
            bct_address=w.address,
            evm_address="0x" + "12" * 20,
            amount_bct=20.0,
            tx_hash_l1="cc" * 32,
            l1_confirmed=False,
        )
        self.assertTrue(created["success"])
        self.assertEqual(created["data"]["status"], "PENDING_CONFIRMATION")
        bid = created["data"]["bridge_id"]
        with bm._get_connection() as conn:
            conn.execute("UPDATE bridge_transactions SET status = 'FAILED' WHERE bridge_id = ?", (bid,))
        comp = bm.complete_bridge(bid, tx_hash_evm="0x" + "dd" * 32)
        self.assertFalse(comp["success"])

        # O(1) bridge unlock dedup index
        self._fund(BRIDGE_VAULT_ADDRESS, 100.0)
        ok_u1, _, _ = self.bc.execute_bridge_unlock(w.address, 20.0, "0x" + "ee" * 32, evm_log_index=3)
        self.assertTrue(ok_u1)
        in_c, in_m = self.bc.has_bridge_unlock("0x" + "ee" * 32, 3)
        self.assertTrue(in_c or in_m)
        ok_u2, msg_u2, _ = self.bc.execute_bridge_unlock(w.address, 20.0, "0x" + "ee" * 32, evm_log_index=3)
        self.assertFalse(ok_u2)
        self.assertTrue("replay" in msg_u2.lower() or "pending" in msg_u2.lower())

    # ── #17 & #18: Abuse Shield & Mempool Eviction Visibility ───────────
    def test_17_18_abuse_shield_and_mempool_eviction_visibility(self):
        test_ip = "198.51.100.77"
        for _ in range(15):
            server._record_abuse_signal(test_ip, 409)
        self.assertEqual(server._is_ip_jailed(test_ip), 0.0)

        # Bounded prune must NOT clear active entries
        d = {f"k{i}": time.time() + 600 for i in range(105)}
        server._prune_bounded_dict(d, 100, lambda exp: exp <= time.time())
        self.assertEqual(len(d), 90)

        # Mempool transfer returns pending message when not sealed
        alice = Wallet()
        bob = Wallet()
        self.bc.register_wallet(alice.address, alice.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(alice.address, 100.0)
        sig = alice.sign(f"{alice.address}{bob.address}10.0")
        ok_tx, msg_tx, info_tx = self.bc.create_transaction(alice.address, bob.address, 10.0, sig, alice.get_public_key_hex())
        self.assertTrue(ok_tx)
        self.assertEqual(info_tx["status"], "mempool")
        self.assertIn("mempool", msg_tx.lower())

    # ── Low / Info: Trade 410, CORS Prod, WrappedBCT Legacy, Mnemonic ───
    def test_low_info_hardening(self):
        self.assertEqual(self.client.post("/api/v1/trade/buy", json={}).status_code, 410)
        self.assertEqual(self.client.post("/api/v1/trade/sell", json={}).status_code, 410)
        self.assertNotIn("localhost", Config._prod_cors)
        self.assertNotIn("127.0.0.1", Config._prod_cors)
        legacy_sol = open(os.path.join(ROOT_DIR, "contracts", "WrappedBCT.sol"), encoding="utf-8").read()
        self.assertIn("@deprecated", legacy_sol)
        self.assertIn("WrappedBlocTag.sol", legacy_sol)
        m = generate_mnemonic()
        pk = mnemonic_to_private_key(m)
        self.assertEqual(len(pk), 64)


if __name__ == "__main__":
    unittest.main()
