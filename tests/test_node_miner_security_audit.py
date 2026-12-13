"""
Local-only security & bug regression tests for:
  - node_runner.py (SSRF redirect guard, v2.21+ PoW hardening, 10M tx limit, observer_reward,
    sender_pays balance accounting, autonomous mode limits, sig replay/pruning, multi-worker PoW)
  - core/gpu_miner.py & core/native_bridge.py (honest engine reporting, PoW solving)
  - core/blockchain.py (delegated payout wallet submit_mined_block, MAX_BLOCK_TRANSACTIONS guard)
  - server.py (/api/v1/mining/job 50/40/10 metrics)
  - crates/locktrace_core (v2.23.0 version parity & FFI DoS bounds)

100% offline/local — zero requests to live mainnet!
Compatible with both `python -m unittest` and `pytest`.
"""

import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import node_runner
from core.gpu_miner import LockTraceMinerEngine as CoreMinerEngine
from core.blockchain import Blockchain


def _make_local_node(tmp_dir: str) -> node_runner.LockTraceNode:
    return node_runner.LockTraceNode(
        name="LocalAuditNode",
        seed_url="http://127.0.0.1:19999",
        port=0,
        host="127.0.0.1",
        data_dir=tmp_dir,
        enable_web=False,
        open_browser=False,
        dev_mode=True,
        miner_engine="cpu",
    )


def _mine_test_block(index: int, prev_hash: str, txs: list, miner: str, ts: float, difficulty: int) -> dict:
    for t in txs:
        if not t.get("tx_hash"):
            t["tx_hash"] = node_runner.calculate_tx_hash_dict(t)
    merkle = node_runner.compute_merkle_root([t["tx_hash"] for t in txs])
    blk = {
        "index": index,
        "version": 2,
        "merkle_root": merkle,
        "miner": miner,
        "transactions": txs,
        "previous_hash": prev_hash,
        "timestamp": ts,
        "nonce": 0,
    }
    engine = node_runner.LockTraceMinerEngine(preferred_engine="cpu")
    ok, nonce, solved_hash, _ = engine.solve_pow(blk, target_difficulty=difficulty, max_nonces=2_000_000)
    assert ok, f"Failed to mine test block at difficulty {difficulty}"
    blk["nonce"] = nonce
    blk["hash"] = solved_hash
    return blk


class TestNodeMinerSecurityAudit(unittest.TestCase):
    # ── 1. SSRF Redirect Defense ──────────────────────────────────────
    def test_node_runner_blocks_http_302_ssrf_redirect(self):
        import io
        import urllib.request
        import urllib.response
        from email.message import Message
        from unittest.mock import patch

        prev_env = os.environ.get("ALLOW_LOCAL_PEERS")
        try:
            # 1a. Direct private/metadata endpoints blocked by _is_safe_peer_endpoint
            os.environ["ALLOW_LOCAL_PEERS"] = "0"
            self.assertFalse(node_runner.LockTraceNode._is_safe_peer_endpoint("http://127.0.0.1:8080"))
            self.assertFalse(node_runner.LockTraceNode._is_safe_peer_endpoint("http://169.254.169.254/latest/meta-data"))

            # 1b. HTTP 302 redirect from an allowed peer to internal metadata IP MUST be blocked
            os.environ["ALLOW_LOCAL_PEERS"] = "1"
            calls = []

            def fake_http_open(handler_self, req):
                calls.append(req.full_url)
                hdrs = Message()
                hdrs["Location"] = "http://169.254.169.254/latest/meta-data/"
                resp = urllib.response.addinfourl(io.BytesIO(b""), hdrs, req.full_url, code=302)
                resp.msg = "Found"
                return resp

            with tempfile.TemporaryDirectory() as td:
                node = _make_local_node(td)
                with patch.object(urllib.request.HTTPHandler, "http_open", fake_http_open):
                    res = node.request("/redirect", base_url="http://127.0.0.1:19876", timeout=3.0)
                self.assertIs(res.get("success"), False, msg=f"res={res}")
                self.assertIs(res.get("_blocked"), True, msg=f"res={res}")
                self.assertEqual(res.get("_http_code"), 302, msg=f"res={res}")
                self.assertEqual(len(calls), 1, msg="Redirect must never be followed")
        finally:
            if prev_env is None:
                os.environ.pop("ALLOW_LOCAL_PEERS", None)
            else:
                os.environ["ALLOW_LOCAL_PEERS"] = prev_env

    # ── 2. PoW Hardening, 10M Max Tx & Observer Reward Parity ─────────
    def test_node_runner_verify_single_block_pow_hardening_and_limits(self):
        with tempfile.TemporaryDirectory() as td:
            node = _make_local_node(td)
            now = time.time()
            kp = node_runner.PureSecp256k1.generate_keypair()
            miner_addr = kp["address"]

            # Seed predecessor block #1303
            prev_hash = "000" + "a" * 61
            node.chain_by_index[1303] = {
                "index": 1303,
                "hash": prev_hash,
                "timestamp": now - 600.0,  # Long stall (600s > 120s)
            }

            tx_ok = {
                "sender": node_runner.TREASURY_ADDRESS,
                "receiver": miner_addr,
                "amount": 0.05,
                "fee": 0.0,
                "signature": "mining_reward_1304",
                "timestamp": now - 5.0,
                "tx_type": "mining_reward",
            }

            # Mine a block at height 1304 with ONLY 3 leading zeros (must be REJECTED even during stall!)
            bad_blk = _mine_test_block(1304, prev_hash, [dict(tx_ok)], miner_addr, now - 5.0, difficulty=3)
            if not bad_blk["hash"].startswith("0000"):
                self.assertIs(node.verify_single_block(bad_blk), False)

            # Mine a block at height 1304 with 4 leading zeros during stall (must be ACCEPTED!)
            good_blk = _mine_test_block(1304, prev_hash, [dict(tx_ok)], miner_addr, now - 5.0, difficulty=4)
            self.assertIs(node.verify_single_block(good_blk), True)

            # Verify 2,000,000 BCT transfer (between old 1M cap and new 10M cap) is ACCEPTED when sender is funded
            node.snapshot_height = 1303
            node.snapshot_balances = {miner_addr: 5_000_000 * 10**8}
            sig = node_runner.PureSecp256k1.sign_sha256(kp["private_key"], "dummy_transfer_2m")
            tx_2m = {
                "sender": miner_addr,
                "receiver": "BCT" + "1" * 40,
                "amount": 2_000_000.0,
                "fee": 20_000.0,
                "signature": sig,
                "public_key": kp["public_key"],
                "timestamp": now - 4.0,
                "tx_type": "transfer",
                "extra_data": {"fee_mode": "sender_pays"},
            }
            blk_2m = _mine_test_block(1304, prev_hash, [tx_2m], miner_addr, now - 4.0, difficulty=4)
            self.assertIs(node.verify_single_block(blk_2m), True)

            # Verify inflated observer_reward exceeding block subsidy + fees is REJECTED
            tx_obs_inflated = {
                "sender": node_runner.TREASURY_ADDRESS,
                "receiver": miner_addr,
                "amount": 500.0,
                "fee": 0.0,
                "signature": "observer_reward_1304",
                "timestamp": now - 3.0,
                "tx_type": "observer_reward",
            }
            blk_obs = _mine_test_block(1304, prev_hash, [tx_obs_inflated], miner_addr, now - 3.0, difficulty=4)
            self.assertIs(node.verify_single_block(blk_obs), False)

    # ── 3. Sender-Pays Balance & Autonomous Mode Rules ────────────────
    def test_node_runner_sender_pays_balance_and_wallet_import_no_bonus(self):
        with tempfile.TemporaryDirectory() as td:
            node = _make_local_node(td)
            alice = node_runner.PureSecp256k1.generate_keypair()
            bob = node_runner.PureSecp256k1.generate_keypair()

            node.chain_by_index[0] = {
                "index": 0,
                "hash": "0" * 64,
                "timestamp": time.time() - 100,
                "transactions": [
                    {
                        "sender": "GENESIS_VAULT",
                        "receiver": node_runner.TREASURY_ADDRESS,
                        "amount": 1000.0,
                        "fee": 0.0,
                        "tx_type": "genesis",
                    },
                    {
                        "sender": node_runner.TREASURY_ADDRESS,
                        "receiver": alice["address"],
                        "amount": 100.0,
                        "fee": 0.0,
                        "tx_type": "reward",
                    },
                    {
                        "sender": alice["address"],
                        "receiver": bob["address"],
                        "amount": 10.0,
                        "fee": 0.1,
                        "tx_type": "transfer",
                        "extra_data": {"fee_mode": "sender_pays"},
                    },
                ],
            }

            alice_bal, alice_nonce, _ = node.local_calc_balance_and_nonce(alice["address"])
            bob_bal, _, _ = node.local_calc_balance_and_nonce(bob["address"])
            self.assertAlmostEqual(alice_bal, 89.9, places=8)
            self.assertAlmostEqual(bob_bal, 10.0, places=8)
            self.assertEqual(alice_nonce, 1)

            # Autonomous /wallet/import must NOT grant 1.0 BCT bonus
            charlie = node_runner.PureSecp256k1.generate_keypair()
            node.known_peers = {}
            status, resp = node.handle_decentralized_write(
                "/api/v1/wallet/import",
                {"address": charlie["address"], "public_key": charlie["public_key"]},
            )
            self.assertEqual(status, 200)
            self.assertEqual(resp["data"]["balance"], 0.0)

            # Autonomous transfer < 3.0 BCT must be rejected
            status_min, resp_min = node.handle_decentralized_write(
                "/api/v1/transaction",
                {
                    "sender": alice["address"],
                    "receiver": bob["address"],
                    "amount": 1.0,
                    "public_key": alice["public_key"],
                    "signature": "00" * 64,
                    "timestamp": time.time(),
                },
            )
            self.assertEqual(status_min, 400)
            self.assertIn("3.0 BCT", resp_min["message"])

    # ── 4. Replay Protection & Memory Pruning ─────────────────────────
    def test_node_runner_sig_replay_and_pruning(self):
        with tempfile.TemporaryDirectory() as td:
            node = _make_local_node(td)
            kp = node_runner.PureSecp256k1.generate_keypair()

            old_ts = time.time() - 1200.0
            node.used_client_sigs = {f"sig_{i}": old_ts for i in range(2050)}

            sig = node_runner.PureSecp256k1.sign_sha256(kp["private_key"], "hello")
            ok, err = node._verify_client_action_sig(
                {"signature": sig, "public_key": kp["public_key"]},
                kp["address"],
                ["hello"],
            )
            self.assertIs(ok, False)
            self.assertIn("nonce or timestamp", err.lower())
            self.assertEqual(len(node.used_client_sigs), 0)

    # ── 5. Honest Mining Engine Reporting & Multi-Worker PoW ──────────
    def test_mining_engine_honest_reporting_and_pow(self):
        nr_eng = node_runner.LockTraceMinerEngine(preferred_engine="auto")
        nr_info = nr_eng.get_engine_info()
        self.assertNotEqual(nr_info["active_engine"], "GPU (OpenCL Accelerated)")
        self.assertIs(nr_info.get("opencl_kernel_active"), False)

        core_eng = CoreMinerEngine(preferred_engine="auto")
        core_info = core_eng.get_engine_info()
        self.assertNotEqual(core_info["active_engine"], "GPU (OpenCL Accelerated)")
        self.assertIs(core_info.get("opencl_kernel_active"), False)

        cand = {
            "index": 1,
            "version": 2,
            "merkle_root": "a" * 64,
            "miner": "BCT" + "2" * 40,
            "transactions": [{"memo": "__LOCKTRACE_NONCE_SENTINEL__"}],
            "previous_hash": "0" * 64,
            "timestamp": 1700000000.0,
            "nonce": 0,
        }
        ok, nonce, h, hr = nr_eng.solve_pow(cand, target_difficulty=3, max_nonces=500_000)
        self.assertIs(ok, True)
        self.assertTrue(h.startswith("000"))
        self.assertGreater(hr, 0)
        cand["nonce"] = nonce
        cand["hash"] = h
        self.assertEqual(node_runner.calculate_block_hash_dict(cand), h)

    # ── 6. Delegated Payout Wallet & MAX_BLOCK_TRANSACTIONS in Blockchain ─
    def test_blockchain_submit_mined_block_delegated_wallet_and_tx_cap(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            bc = Blockchain(auto_mine=False, data_dir=td)

            payout_kp = node_runner.PureSecp256k1.generate_keypair()
            node_kp = node_runner.PureSecp256k1.generate_keypair()
            payout_addr = payout_kp["address"]
            node_id = "node-test-delegated-01"

            bc.nodes[node_id] = {
                "node_id": node_id,
                "miner_address": payout_addr,
                "owner_public_key": node_kp["public_key"],
                "auth_verified": True,
                "is_genesis": False,
                "last_seen": time.time(),
                "status": "online",
                "block_height": len(bc.chain),
            }
            bc._confirmed_stakes_map = {payout_addr: 2000.0}
            bc.get_validator_stake = lambda addr: 2000.0 if addr == payout_addr else 0.0

            diff = bc.get_current_difficulty()
            fake_hash = "0" * diff + "f" * (64 - diff)
            idx = len(bc.chain)
            prev_hash = bc.chain[-1].hash
            ts = round(time.time(), 3)
            sig_msg = f"SUBMIT_BLOCK:{idx}:{fake_hash}:1:{payout_addr}"
            sig = node_runner.PureSecp256k1.sign_sha256(node_kp["private_key"], sig_msg)

            ok, msg, _ = bc.submit_mined_block(
                block_data={
                    "index": idx,
                    "version": 2,
                    "nonce": 1,
                    "hash": fake_hash,
                    "previous_hash": prev_hash,
                    "timestamp": ts,
                    "miner": payout_addr,
                    "transactions": [{}] * 5001,
                },
                node_id=node_id,
                public_key=node_kp["public_key"],
                signature=sig,
            )
            self.assertIs(ok, False)
            self.assertIn("maximum transaction limit", msg.lower())

            # Unauthorized random key trying to submit for payout_addr MUST be rejected
            attacker_kp = node_runner.PureSecp256k1.generate_keypair()
            att_sig = node_runner.PureSecp256k1.sign_sha256(attacker_kp["private_key"], sig_msg)
            ok_att, msg_att, _ = bc.submit_mined_block(
                block_data={
                    "index": idx,
                    "version": 2,
                    "nonce": 1,
                    "hash": fake_hash,
                    "previous_hash": prev_hash,
                    "timestamp": ts,
                    "miner": payout_addr,
                    "transactions": [{}],
                },
                node_id=node_id,
                public_key=attacker_kp["public_key"],
                signature=att_sig,
            )
            self.assertIs(ok_att, False)
            self.assertIn("does not match", msg_att.lower())

    # ── 7. Mining Job 50/40/10 Metrics in server.py ───────────────────
    def test_server_mining_job_reports_50_40_10_split(self):
        import server
        client = server.app.test_client()
        res = client.get("/api/v1/mining/job")
        self.assertEqual(res.status_code, 200)
        body = res.get_json()
        self.assertIs(body["success"], True)
        data = body["data"]
        self.assertEqual(data["observer_pool_share_pct"], 10)
        self.assertIn(data["proposer_share_pct"], (50, 90))
        self.assertIn(data["validator_pool_share_pct"], (40, 0))

    # ── 8. Rust Crate Hardening Static Parity Checks ──────────────────
    def test_rust_crate_hardening_and_version_parity(self):
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "crates", "locktrace_core")
        with open(os.path.join(base, "Cargo.toml"), "r", encoding="utf-8") as f:
            cargo = f.read()
        with open(os.path.join(base, "src", "lib.rs"), "r", encoding="utf-8") as f:
            lib_rs = f.read()
        with open(os.path.join(base, "src", "pow.rs"), "r", encoding="utf-8") as f:
            pow_rs = f.read()
        with open(os.path.join(base, "src", "compact.rs"), "r", encoding="utf-8") as f:
            compact_rs = f.read()

        from config import Config
        ver = Config.PROTOCOL_VERSION
        self.assertIn(f'version = "{ver}"', cargo)
        self.assertIn("contact@bloctag.space", cargo)
        self.assertIn(f'm.add("__version__", "{ver}")', lib_rs)
        self.assertIn("MAX_BATCH_SIGS", lib_rs)
        self.assertIn("MAX_MERKLE_LEAVES", lib_rs)
        self.assertIn("MAX_POW_NONCES_PER_CALL", pow_rs)
        self.assertIn("is_valid_hex64", compact_rs)
        self.assertIn("serde_json::from_str", compact_rs)
        self.assertIn("#![forbid(unsafe_code)]", lib_rs)

    # ── 9. Hybrid Rust/Python Bridge Parity (Hash Batch, Human PoW, Chain Links) ─
    def test_hybrid_native_bridge_hash_pow_and_chain_links(self):
        from core.native_bridge import (
            fast_batch_sha256_hex,
            fast_verify_human_challenge_pow,
            fast_verify_chain_links,
            fast_compute_merkle_root,
        )
        hashes = fast_batch_sha256_hex(["hello", ""])
        self.assertEqual(hashes[0], "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")
        self.assertEqual(hashes[1], "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")

        # Human-challenge PoW parity
        prefix = "chal-test:salt-1"
        found_nonce = None
        for n in range(5000):
            if fast_verify_human_challenge_pow(prefix, str(n), 8):
                found_nonce = str(n)
                break
        self.assertIsNotNone(found_nonce)
        self.assertTrue(fast_verify_human_challenge_pow(prefix, found_nonce, 8))
        self.assertFalse(fast_verify_human_challenge_pow("", found_nonce, 8))

        # Chain-link batch verification parity
        tx0 = "a" * 64
        tx1 = "b" * 64
        m0 = fast_compute_merkle_root([tx0])
        m1 = fast_compute_merkle_root([tx1])
        h0 = "000" + "1" * 61
        h1 = "0000" + "2" * 60
        ok, _ = fast_verify_chain_links([
            (0, h0, "0" * 64, m0, [tx0], 0),
            (1, h1, h0, m1, [tx1], 4),
        ])
        self.assertTrue(ok)
        ok_bad, msg_bad = fast_verify_chain_links([
            (0, h0, "0" * 64, m0, [tx0], 0),
            (1, h1, "f" * 64, m1, [tx1], 4),
        ])
        self.assertFalse(ok_bad)
        self.assertIn("previous_hash", msg_bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
