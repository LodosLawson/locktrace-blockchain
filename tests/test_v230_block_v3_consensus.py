import os
import sys
import time
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import core.blockchain as bc_mod
from core.blockchain import (
    Blockchain,
    Block,
    Transaction,
    TREASURY_ADDRESS,
    BRIDGE_VAULT_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
)
from core.wallet import Wallet, verify_signature
import node_runner


class TestV230BlockV3Consensus(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.bc = Blockchain(auto_mine=False, data_dir=self.tmpdir.name)

    def tearDown(self):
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

    # ── #5: Block v3 Merkle Root & Block Hash Commit Signatures ─────────
    def test_v3_block_merkle_and_hash_commit_signatures(self):
        alice = Wallet()
        bob = Wallet()
        sig1 = alice.sign(f"{alice.address}{bob.address}10.0")
        sig2 = ("0" if sig1[0] != "0" else "1") + sig1[1:]

        tx1 = Transaction(alice.address, bob.address, 10.0, fee=0.1, signature=sig1, timestamp=1700000100.0)
        tx2 = Transaction(alice.address, bob.address, 10.0, fee=0.1, signature=sig2, timestamp=1700000100.0)

        # v2 legacy: signature excluded from hash -> same merkle root
        b_v2_a = Block(index=10, transactions=[tx1], previous_hash="0" * 64, timestamp=1700000200.0, version=2)
        b_v2_b = Block(index=10, transactions=[tx2], previous_hash="0" * 64, timestamp=1700000200.0, version=2)
        self.assertEqual(b_v2_a.merkle_root, b_v2_b.merkle_root)

        # v3: signature committed -> mutating 1 hex char changes merkle_root & block.hash
        b_v3_a = Block(index=1500, transactions=[tx1], previous_hash="0" * 64, timestamp=1700000200.0, version=3)
        b_v3_b = Block(index=1500, transactions=[tx2], previous_hash="0" * 64, timestamp=1700000200.0, version=3)
        self.assertNotEqual(b_v3_a.merkle_root, b_v3_b.merkle_root)
        self.assertNotEqual(b_v3_a.hash, b_v3_b.hash)

    # ── #1 & #5: Auto Proof Embedding + Core is_chain_valid() on v3 ─────
    def test_core_auto_embeds_sig_proof_and_validates_v3_blocks(self):
        alice = Wallet()
        bob = Wallet()
        self.bc.register_wallet(alice.address, alice.get_public_key_hex(), grant_welcome_bonus=False)
        self._fund(alice.address, 500.0)

        payload = f"TX:mainnet:{alice.address}:{bob.address}:10"
        sig = alice.sign(payload)
        ok, _msg, _info = self.bc.create_transaction(
            alice.address, bob.address, 10.0, sig, alice.get_public_key_hex(), signed_payload=payload
        )
        self.assertTrue(ok)
        # Proof automatically embedded in mempool tx extra_data
        queued = self.bc.pending_transactions[-1]
        self.assertEqual(queued.extra_data.get("public_key"), alice.get_public_key_hex())
        self.assertEqual(queued.extra_data.get("signed_payload"), payload)

        # Activate v3 at next block height and mine
        next_h = len(self.bc.chain)
        with patch.object(bc_mod, "V3_CONSENSUS_HEIGHT", next_h), \
             patch.object(bc_mod, "POW_HARDENING_HEIGHT", 999999):
            blk = self.bc.mine_pending_block()
            self.assertIsNotNone(blk)
            self.assertEqual(blk.version, 3)
            self.bc._chain_valid_cache = (-1, "", False)
            self.assertTrue(self.bc.is_chain_valid())

            # Tamper with signature on v3 block -> is_chain_valid() MUST fail
            orig_sig = blk.transactions[0].signature
            blk.transactions[0].signature = ("f" if orig_sig[0] != "f" else "e") + orig_sig[1:]
            blk.transactions[0]._cached_v3_hash = ""
            self.bc._chain_valid_cache = (-1, "", False)
            self.assertFalse(self.bc.is_chain_valid())

    # ── #1: node_runner v3 Strict P2P Verification ──────────────────────
    def test_node_runner_v3_rejects_unsigned_forged_and_gossip_bridge_unlock(self):
        alice = Wallet()
        bob = Wallet()
        node = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        node.chain_lock = node_runner.threading.Lock()
        node.chain_by_index = {}
        node.snapshot_height = 0
        node.local_height = 0

        def _mine_v3_dict(tx_dict, idx=1500):
            tx_dict["tx_hash"] = node_runner.calculate_tx_hash_dict(tx_dict, include_signature=False)
            mroot = node_runner.compute_merkle_root(
                [node_runner.calculate_tx_hash_dict(tx_dict, include_signature=True)]
            )
            blk = {
                "index": idx,
                "version": 3,
                "previous_hash": "0" * 64,
                "timestamp": time.time(),
                "miner": alice.address,
                "merkle_root": mroot,
                "transactions": [tx_dict],
                "nonce": 0,
            }
            for n in range(100000):
                blk["nonce"] = n
                h = node_runner.calculate_block_hash_dict(blk)
                if h.startswith("000"):
                    blk["hash"] = h
                    return blk
            raise RuntimeError("Failed to mine test block")

        with patch.object(node_runner, "V3_CONSENSUS_HEIGHT", 1500), \
             patch.object(node_runner, "POW_HARDENING_HEIGHT", 999999):
            # 1) Valid v3 signed transfer -> ACCEPTED when sender has sufficient balance, REJECTED when unfunded
            pl = f"TX:mainnet:{alice.address}:{bob.address}:10"
            sig = node_runner.PureSecp256k1.sign_sha256(alice._priv_hex, pl)
            valid_tx = {
                "sender": alice.address,
                "receiver": bob.address,
                "amount": 10.0,
                "fee": 0.1,
                "signature": sig,
                "timestamp": time.time(),
                "tx_type": "transfer",
                "extra_data": {"public_key": alice.get_public_key_hex(), "signed_payload": pl, "fee_mode": "sender_pays"},
            }
            self.assertFalse(node.verify_single_block(_mine_v3_dict(valid_tx), base_difficulty=3, from_gossip=True))
            node.snapshot_height = 1499
            node.snapshot_balances = {alice.address: 100 * 10**8}
            node.snapshot_nonces = {alice.address: 0}
            self.assertTrue(node.verify_single_block(_mine_v3_dict(valid_tx), base_difficulty=3, from_gossip=True))

            # 2) Missing public_key / signed_payload -> REJECTED
            unsigned_tx = {
                "sender": alice.address,
                "receiver": bob.address,
                "amount": 10.0,
                "fee": 0.1,
                "signature": sig,
                "timestamp": time.time(),
                "tx_type": "transfer",
                "extra_data": {},
            }
            self.assertFalse(node.verify_single_block(_mine_v3_dict(unsigned_tx), base_difficulty=3, from_gossip=True))

            # 3) Forged signature -> REJECTED
            forged_tx = dict(valid_tx)
            forged_tx["extra_data"] = {"public_key": alice.get_public_key_hex(), "signed_payload": pl + ":tampered"}
            self.assertFalse(node.verify_single_block(_mine_v3_dict(forged_tx), base_difficulty=3, from_gossip=True))

            # 4) Forged validator_unstake without staker ECDSA -> REJECTED
            forged_unstake = {
                "sender": VALIDATOR_STAKE_VAULT_ADDRESS,
                "receiver": bob.address,
                "amount": 1000.0,
                "fee": 0.0,
                "signature": sig,
                "timestamp": time.time(),
                "tx_type": "validator_unstake",
                "extra_data": {},
            }
            self.assertFalse(node.verify_single_block(_mine_v3_dict(forged_unstake), base_difficulty=3, from_gossip=True))

            # 5) Untrusted P2P gossiped bridge_unlock -> REJECTED when from_gossip=True
            gossip_unlock = {
                "sender": BRIDGE_VAULT_ADDRESS,
                "receiver": bob.address,
                "amount": 50.0,
                "fee": 0.0,
                "signature": "BRIDGE_UNLOCK:0x" + "aa" * 32,
                "timestamp": time.time(),
                "tx_type": "bridge_unlock",
                "extra_data": {"evm_tx_hash": "0x" + "aa" * 32},
            }
            self.assertFalse(node.verify_single_block(_mine_v3_dict(gossip_unlock), base_difficulty=3, from_gossip=True))

    # ── #1: Autonomous Survival Mode Defaults to Fail-Closed 503 ────────
    def test_autonomous_survival_mode_defaults_to_503(self):
        node = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        node.known_peers = {}
        node.request = lambda *a, **kw: {"success": False, "_offline": True}
        with patch.object(node_runner, "ALLOW_AUTONOMOUS_MINING", False), \
             patch.dict(os.environ, {"LOCKTRACE_ALLOW_AUTONOMOUS_MINING": "0"}):
            code, body = node.handle_decentralized_write("/api/v1/transaction", {"amount": 10.0})
        self.assertEqual(code, 503)
        self.assertFalse(body["success"])

    # ── Low #2: RFC 6979 Deterministic ECDSA Interop ────────────────────
    def test_rfc6979_pure_python_ecdsa_deterministic_and_openssl_compatible(self):
        w = Wallet()
        msg = "LOCKTRACE_RFC6979_TEST_MESSAGE_v2.30.0"
        sig_a = node_runner.PureSecp256k1.sign_sha256(w._priv_hex, msg)
        sig_b = node_runner.PureSecp256k1.sign_sha256(w._priv_hex, msg)
        self.assertEqual(sig_a, sig_b)
        self.assertEqual(len(sig_a), 128)
        self.assertLessEqual(int(sig_a[64:], 16), node_runner.PureSecp256k1.N // 2)
        self.assertTrue(node_runner.PureSecp256k1.verify_sha256(w.get_public_key_hex(), msg, sig_a))
        self.assertTrue(verify_signature(w.get_public_key_hex(), msg, sig_a))


if __name__ == "__main__":
    unittest.main()
