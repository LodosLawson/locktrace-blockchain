import os
import shutil
import tempfile
import time
import unittest

from config import Config
from core.blockchain import (
    ATOMIC_UNIT,
    BNS_ESCROW_VAULT_ADDRESS,
    TREASURY_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    Blockchain,
    Transaction,
)
from core.wallet import Wallet


class TestV232BnsEscrowAndDeterministicConsensus(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="lt_v232_")
        self.bc = Blockchain(auto_mine=False, data_dir=self.tmp_dir)
        self.bc.difficulty = 2
        self.owner = Wallet()
        self.bidder1 = Wallet()
        self.bidder2 = Wallet()
        self.val1 = Wallet()
        self.val2 = Wallet()
        self.obs1 = Wallet()
        self.miner = Wallet()

        # Fund accounts from Treasury
        for w, amt in (
            (self.owner, 200.0),
            (self.bidder1, 50.0),
            (self.bidder2, 50.0),
            (self.val1, 2000.0),
            (self.val2, 2000.0),
            (self.obs1, 500.0),
            (self.miner, 200.0),
        ):
            self.bc.pending_transactions.append(
                Transaction(
                    sender=TREASURY_ADDRESS,
                    receiver=w.address,
                    amount=amt,
                    fee=0.0,
                    signature=f"fund_{w.address}_{amt}",
                    tx_type="reward",
                )
            )
        self.bc.mine_pending_block(TREASURY_ADDRESS)

    def tearDown(self):
        try:
            self.bc.stop()
        except Exception:
            pass
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _assert_zero_supply_drift(self, bc=None):
        target = bc or self.bc
        target._ensure_ledger_index()
        net = sum(target._unit_balances_map.values())
        self.assertEqual(net, 0, f"Supply conservation violated! Net units={net}")

    def _register_handle(self, name: str, owner: Wallet):
        p = f"BNS_REG:{name}:{owner.address}"
        ok, msg, _ = self.bc.bns_register(name, owner.address, owner.sign(p), owner.get_public_key_hex(), signed_payload=p)
        self.assertTrue(ok, msg)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

    def test_direct_transfer_to_bns_escrow_vault_rejected(self):
        p = f"TX:mainnet:{self.owner.address}:{BNS_ESCROW_VAULT_ADDRESS}:10.0:0"
        ok, msg, _ = self.bc.create_transaction(
            self.owner.address,
            BNS_ESCROW_VAULT_ADDRESS,
            10.0,
            self.owner.sign(p),
            public_key=self.owner.get_public_key_hex(),
            signed_payload=p,
        )
        self.assertFalse(ok)
        self.assertIn("system vault", msg.lower())

    def test_bns_escrow_offer_accept_and_competing_bidder_auto_refund(self):
        self._register_handle("escrowname.bct", self.owner)

        b1_start = self.bc.verify_and_recalc_balance(self.bidder1.address)
        b2_start = self.bc.verify_and_recalc_balance(self.bidder2.address)
        own_start = self.bc.verify_and_recalc_balance(self.owner.address)

        # Bidder 1 places 49.95 BCT offer (draining entire wallet to 0.00 BCT after 0.05 fee!)
        p1 = f"BNS_OFFER:escrowname.bct:{self.bidder1.address}:49.95"
        ok1, msg1, o1 = self.bc.bns_make_offer(
            "escrowname.bct", self.bidder1.address, 49.95,
            self.bidder1.sign(p1), self.bidder1.get_public_key_hex(), signed_payload=p1,
        )
        self.assertTrue(ok1, msg1)
        self.assertTrue(o1["escrowed"])
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.bidder1.address), 0.0, places=6)

        # Bidder 2 places competing 20.0 BCT offer
        p2 = f"BNS_OFFER:escrowname.bct:{self.bidder2.address}:20.0"
        ok2, msg2, o2 = self.bc.bns_make_offer(
            "escrowname.bct", self.bidder2.address, 20.0,
            self.bidder2.sign(p2), self.bidder2.get_public_key_hex(), signed_payload=p2,
        )
        self.assertTrue(ok2, msg2)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        # Escrow vault holds exactly 69.95 BCT
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(BNS_ESCROW_VAULT_ADDRESS), 69.95, places=6)

        # Owner accepts Bidder 1's offer even though Bidder 1 has 0.00 BCT in wallet!
        acc_p = f"BNS_ACCEPT_OFFER:escrowname.bct:{self.owner.address}:{o1['offer_id']}:{self.bidder1.address}:49.95"
        ok_a, msg_a, rec_a = self.bc.bns_accept_offer(
            "escrowname.bct", self.owner.address, o1["offer_id"],
            self.owner.sign(acc_p), self.owner.get_public_key_hex(), signed_payload=acc_p,
        )
        self.assertTrue(ok_a, msg_a)
        self.assertEqual(rec_a["escrow_refunds_count"], 1)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        # Ownership transferred to bidder1, escrow vault drained back to 0.0, bidder2 refunded full 20.0 BCT!
        self.assertEqual(self.bc.bns_records["escrowname.bct"]["owner"], self.bidder1.address)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(BNS_ESCROW_VAULT_ADDRESS), 0.0, places=6)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.bidder2.address), b2_start - Config.BNS_OFFER_FEE, places=6)
        fee = max(0.001, round(49.95 * 0.01, 8))
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.owner.address), own_start + (49.95 - fee), places=6)
        self._assert_zero_supply_drift()

    def test_bns_offer_expiration_rejects_accept_and_allows_zero_fee_reclaim(self):
        self._register_handle("expname.bct", self.owner)

        # Place offer draining bidder1 to 0.00 BCT
        p1 = f"BNS_OFFER:expname.bct:{self.bidder1.address}:49.95"
        ok1, msg1, o1 = self.bc.bns_make_offer(
            "expname.bct", self.bidder1.address, 49.95,
            self.bidder1.sign(p1), self.bidder1.get_public_key_hex(), signed_payload=p1,
        )
        self.assertTrue(ok1, msg1)
        self.bc.mine_pending_block(TREASURY_ADDRESS)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.bidder1.address), 0.0, places=6)

        # Force offer expiration in past
        oid = o1["offer_id"]
        self.bc.bns_records["expname.bct"]["offers"][oid]["expires_at"] = time.time() - 10.0
        self.bc._confirmed_bns_records["expname.bct"]["offers"][oid]["expires_at"] = time.time() - 10.0

        # Owner cannot accept expired offer
        acc_p = f"BNS_ACCEPT_OFFER:expname.bct:{self.owner.address}:{oid}:{self.bidder1.address}:49.95"
        ok_a, msg_a, _ = self.bc.bns_accept_offer(
            "expname.bct", self.owner.address, oid,
            self.owner.sign(acc_p), self.owner.get_public_key_hex(), signed_payload=acc_p,
        )
        self.assertFalse(ok_a)
        self.assertIn("expired", msg_a.lower())

        # Bidder 1 (with 0.00 BCT wallet balance!) reclaims full 49.95 BCT at 0 fee via bns_expire_offer
        exp_p = f"BNS_EXPIRE_OFFER:expname.bct:{self.bidder1.address}:{oid}"
        ok_e, msg_e, _ = self.bc.bns_expire_offer(
            "expname.bct", self.bidder1.address, oid,
            self.bidder1.sign(exp_p), self.bidder1.get_public_key_hex(), signed_payload=exp_p,
        )
        self.assertTrue(ok_e, msg_e)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.bidder1.address), 49.95, places=6)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(BNS_ESCROW_VAULT_ADDRESS), 0.0, places=6)
        self._assert_zero_supply_drift()

    def test_atomic_bns_transition_evicts_conflicting_mempool_tx_without_moving_funds(self):
        self._register_handle("atomicname.bct", self.owner)
        # List for sale at 10 BCT
        sp = f"BNS_SET_PRICE:atomicname.bct:{self.owner.address}:10.0"
        ok_s, msg_s, _ = self.bc.bns_set_price("atomicname.bct", self.owner.address, 10.0, self.owner.sign(sp), self.owner.get_public_key_hex(), signed_payload=sp)
        self.assertTrue(ok_s, msg_s)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        b2_before = self.bc.verify_and_recalc_balance(self.bidder2.address)

        # Inject two conflicting bns_buy txs for the same handle into the mempool
        buy1 = Transaction(
            sender=self.bidder1.address, receiver=self.owner.address, amount=10.0, fee=0.1,
            signature="buy_sig_1", tx_type="bns_buy",
            extra_data={"name": "atomicname.bct", "buyer": self.bidder1.address, "seller": self.owner.address, "price": 10.0},
        )
        buy2 = Transaction(
            sender=self.bidder2.address, receiver=self.owner.address, amount=10.0, fee=0.1,
            signature="buy_sig_2", tx_type="bns_buy",
            extra_data={"name": "atomicname.bct", "buyer": self.bidder2.address, "seller": self.owner.address, "price": 10.0},
        )
        self.bc.pending_transactions.extend([buy1, buy2])
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        # First buyer gets the domain; second conflicting buyer is evicted and loses ZERO BCT!
        self.assertEqual(self.bc.bns_records["atomicname.bct"]["owner"], self.bidder1.address)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(self.bidder2.address), b2_before, places=6)
        self._assert_zero_supply_drift()

    def test_v4_deterministic_rewards_independent_of_nodes_and_observer_pending(self):
        # Stake val1 (1500 BCT), val2 (1200 BCT), obs1 (300 BCT)
        for w, amt in ((self.val1, 1500.0), (self.val2, 1200.0), (self.obs1, 300.0)):
            nonce = self.bc.get_account_nonce(w.address)
            pl = f"VALIDATOR_STAKE:{w.address}:{amt}:{nonce}"
            ok, msg, _ = self.bc.execute_validator_stake(w.address, amt, w.sign(pl), w.get_public_key_hex(), pl)
            self.assertTrue(ok, msg)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        # Submit real ECDSA attestations from val1 and val2 over the latest confirmed block
        tip = self.bc.chain[-1]
        next_idx = tip.index + 1
        net_n, gen16 = self.bc._chain_attest_context()
        att_ts_val = int(time.time())
        att_ts = str(att_ts_val)
        for idx_i, w in enumerate((self.val1, self.val2), start=1):
            nid = f"node-val-{idx_i}"
            msg_att = f"ATTEST:{net_n}:{gen16}:{nid}:{tip.index}:{tip.hash.lower()}:{att_ts}"
            ok_a, err_a, _ = self.bc.attest_block(
                nid, w.address, tip.index, tip.hash, w.get_public_key_hex(), w.sign(msg_att), att_ts_val
            )
            self.assertTrue(ok_a, err_a)

        # Genuine fee-paying user tx
        u_tx = Transaction(
            sender=self.owner.address, receiver=TREASURY_ADDRESS, amount=0.10, fee=0.02,
            signature="det_post_sig", tx_type="space_post",
            extra_data={"post_id": "p_det_1", "content": "deterministic"},
        )

        # Activate V4 at next_idx for this deterministic comparison test
        old_v4 = Config.V4_CONSENSUS_HEIGHT
        Config.V4_CONSENSUS_HEIGHT = next_idx
        try:
            fixed_ts = time.time()
            self.bc.nodes["fake-node-a"] = {
                "node_id": "fake-node-a", "miner_address": self.val1.address,
                "auth_verified": True, "last_seen": fixed_ts, "attested_height": tip.index, "blocks_attested": 10,
            }
            self.bc.observer_pending_units[self.obs1.address] = int(0.24 * ATOMIC_UNIT)
            txs_a, bd_a = self.bc._build_reward_transactions([u_tx], self.miner.address, block_index=next_idx, fixed_timestamp=fixed_ts)

            # Mutate off-chain state drastically (clear nodes, zero observer_pending_units)
            self.bc.nodes.clear()
            self.bc.observer_pending_units.clear()
            txs_b, bd_b = self.bc._build_reward_transactions([u_tx], self.miner.address, block_index=next_idx, fixed_timestamp=fixed_ts)

            # Both independent evaluations MUST produce BIT-IDENTICAL reward transactions and hashes!
            self.assertEqual([t.hash(include_signature=True) for t in txs_a], [t.hash(include_signature=True) for t in txs_b])
            self.assertEqual(len(bd_a["validators_rewarded"]), 2)
            # Non-epoch V4 block emits 0 observer_reward txs (paid deterministically on 100-block epoch boundary)
            self.assertEqual(len(bd_a["observers_rewarded"]), 0)
            self.assertGreater(bd_a["proposer_reward"], 0.0)
        finally:
            Config.V4_CONSENSUS_HEIGHT = old_v4

    def test_v3_activation_keeps_validator_pool_for_online_attesting_nodes(self):
        import node_runner
        self.assertEqual(int(Config.V4_CONSENSUS_HEIGHT), node_runner.V4_CONSENSUS_HEIGHT)
        height = int(Config.V3_CONSENSUS_HEIGHT)
        self.assertGreater(int(Config.V4_CONSENSUS_HEIGHT), height)
        for w in (self.val1, self.val2):
            pl = f"VALIDATOR_STAKE:{w.address}:1200.0:{self.bc.get_account_nonce(w.address)}"
            ok, msg, _ = self.bc.execute_validator_stake(w.address, 1200.0, w.sign(pl), w.get_public_key_hex(), pl)
            self.assertTrue(ok, msg)
        self.bc.mine_pending_block(TREASURY_ADDRESS)
        post = Transaction(
            sender=self.owner.address, receiver=TREASURY_ADDRESS, amount=0.10, fee=0.02,
            signature="online_post_sig", tx_type="space_post", extra_data={"post_id": "p_on_1", "content": "x"},
        )
        now = time.time()
        _, offline = self.bc._build_reward_transactions([post], "", block_index=height, fixed_timestamp=now)
        self.assertEqual(offline["validators_rewarded"], [])
        self.bc.nodes["online"] = {
            "node_id": "online", "miner_address": self.val1.address, "auth_verified": True,
            "last_seen": now, "attested_height": height - 1, "blocks_attested": 1,
        }
        _, online = self.bc._build_reward_transactions([post], "", block_index=height, fixed_timestamp=now)
        self.assertEqual([v["miner_address"] for v in online["validators_rewarded"]], [self.val1.address])

    def test_onchain_validator_slash_evidence_verification_and_confiscation(self):
        # Stake val1 with 1000 BCT
        nonce = self.bc.get_account_nonce(self.val1.address)
        pl = f"VALIDATOR_STAKE:{self.val1.address}:1000.0:{nonce}"
        ok, msg, _ = self.bc.execute_validator_stake(self.val1.address, 1000.0, self.val1.sign(pl), self.val1.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        self.bc.mine_pending_block(TREASURY_ADDRESS)
        self.assertAlmostEqual(self.bc.get_validator_stake(self.val1.address), 1000.0, places=6)

        # Build signed attestations at height 1 (canonical block hash vs forged fork hashes)
        b_idx = 1
        canon_hash = self.bc.chain[b_idx].hash
        ts_str = str(round(time.time(), 3))
        fake_a = "a" * 64
        fake_b = "b" * 64
        # Attestations are network/genesis-bound; legacy chain-agnostic attestations are not valid slashing evidence.
        net_name, gen16 = self.bc._chain_attest_context()

        def _ev(h):
            msg = f"ATTEST:{net_name}:{gen16}:val1-node:{b_idx}:{h}:{ts_str}"
            return {"node_id": "val1-node", "block_hash": h, "timestamp": ts_str, "signature": self.val1.sign(msg)}

        ev_canon = _ev(canon_hash)
        ev_fake_a = _ev(fake_a)
        ev_fake_b = _ev(fake_b)
        legacy_canon = {"node_id": "val1-node", "block_hash": canon_hash, "timestamp": ts_str,
                        "signature": self.val1.sign(f"ATTEST:val1-node:{b_idx}:{canon_hash}:{ts_str}")}
        legacy_fake = {"node_id": "val1-node", "block_hash": fake_b, "timestamp": ts_str,
                       "signature": self.val1.sign(f"ATTEST:val1-node:{b_idx}:{fake_b}:{ts_str}")}
        ok_legacy, _, _ = self.bc.submit_slash_evidence(self.val1.address, self.val1.get_public_key_hex(), b_idx, legacy_canon, legacy_fake)
        self.assertFalse(ok_legacy)

        # Forged evidence (same hash) MUST be rejected
        ok_bad, _, _ = self.bc.submit_slash_evidence(self.val1.address, self.val1.get_public_key_hex(), b_idx, ev_canon, ev_canon)
        self.assertFalse(ok_bad)

        # Two off-chain fake hashes (neither equal to canonical block hash) MUST be rejected
        ok_fake, msg_fake, _ = self.bc.submit_slash_evidence(self.val1.address, self.val1.get_public_key_hex(), b_idx, ev_fake_a, ev_fake_b)
        self.assertFalse(ok_fake)
        self.assertIn("canonical block hash", msg_fake.lower())

        # Valid dual-signature proof (canonical_hash, fake_fork_hash) MUST succeed, confiscate 1000 BCT to Treasury, and record val1 in _confirmed_slashed_validators
        ok_sl, msg_sl, res_sl = self.bc.submit_slash_evidence(self.val1.address, self.val1.get_public_key_hex(), b_idx, ev_canon, ev_fake_b)
        self.assertTrue(ok_sl, msg_sl)
        self.assertAlmostEqual(res_sl["slashed_amount"], 1000.0, places=6)
        self.bc.mine_pending_block(TREASURY_ADDRESS)

        self.bc._ensure_ledger_index()
        self.assertIn(self.val1.address, self.bc._confirmed_slashed_validators)
        self.assertAlmostEqual(self.bc.get_validator_stake(self.val1.address), 0.0, places=6)
        self.assertAlmostEqual(self.bc.verify_and_recalc_balance(VALIDATOR_STAKE_VAULT_ADDRESS), 0.0, places=6)
        self._assert_zero_supply_drift()


if __name__ == "__main__":
    unittest.main()
