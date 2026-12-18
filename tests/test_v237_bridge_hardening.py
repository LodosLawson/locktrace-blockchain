import json
import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from config import Config
from core.wallet import Wallet
from core.blockchain import Blockchain, Transaction, TREASURY_ADDRESS, BRIDGE_VAULT_ADDRESS
from core.bridge import BridgeManager, verify_evm_burn_receipt, WBCT_OFFICIAL_CONTRACT
from core.bridge_relayer import BridgeRelayer
import server

EVM_ADDR = "0x" + "22" * 20
EVM_ATTACKER = "0x" + "99" * 20
L1_HASH = "ab" * 32


def _signed_order(wallet, evm=EVM_ADDR, amount=20.0, chain="base", direction="L1_TO_EVM"):
    ts = f"{time.time():.3f}"
    canonical = f"BRIDGE_ORDER:{direction}:{wallet.address}:{evm.lower()}:{amount:.8f}:{chain}"
    payload = f"{canonical}:{ts}:0"
    return payload, wallet.sign(payload), wallet.get_public_key_hex()


class TestRelayerFailClosed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = os.path.join(self.tmp.name, "bridge.db")
        self.bm = BridgeManager(db_path=self.db)
        self.wallet = Wallet()

    def tearDown(self):
        self.tmp.cleanup()

    def _seed_chain(self, sender):
        conn = sqlite3.connect(self.db)
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS tx_lookup (tx_hash TEXT PRIMARY KEY, block_index INTEGER, sender TEXT, "
                         "recipient TEXT, amount REAL, fee REAL, tx_type TEXT, timestamp REAL, extra_json TEXT DEFAULT '{}')")
            conn.execute("CREATE TABLE IF NOT EXISTS blocks (block_index INTEGER PRIMARY KEY, transactions_json TEXT)")
            conn.execute("CREATE TABLE IF NOT EXISTS block_attestations (block_index INTEGER)")
            conn.execute("INSERT OR REPLACE INTO tx_lookup VALUES (?,?,?,?,?,?,?,?,?)",
                         (L1_HASH, 1, sender, BRIDGE_VAULT_ADDRESS, 20.0, 0.0, "transfer", time.time(), "{}"))
            for i in range(0, 12):
                conn.execute("INSERT OR IGNORE INTO blocks VALUES (?, '[]')", (i,))
        conn.close()

    def _relayer(self):
        r = BridgeRelayer(db_path=self.db, key_path="", chain_db_path=self.db)
        r.account = SimpleNamespace(address="0x" + "11" * 20)
        w3 = MagicMock()
        w3.eth.get_balance.return_value = 10 ** 18
        w3.to_wei.side_effect = lambda v, u: int(v * 10 ** 18)
        r.w3 = w3
        r._reconcile_minting_orders = lambda: None
        r._reconcile_attested_orders = lambda: None
        r._recheck_stalled_locks = lambda: None
        return r

    def _create(self, **kw):
        res = self.bm.create_bridge_order(
            direction="L1_TO_EVM", bct_address=self.wallet.address, evm_address=EVM_ADDR,
            amount_bct=20.0, tx_hash_l1=L1_HASH, **kw,
        )
        self.assertTrue(res["success"], res)
        return res["data"]["bridge_id"]

    def _row(self, bid):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute("SELECT status, error_message, evm_address FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone()
        finally:
            conn.close()

    def test_valid_signed_order_is_minted(self):
        payload, sig, pub = _signed_order(self.wallet)
        bid = self._create(order_payload=payload, order_signature=sig, order_pubkey=pub)
        self._seed_chain(self.wallet.address)
        r = self._relayer()
        fake_web3 = MagicMock()
        fake_web3.is_address.return_value = True
        with patch("core.bridge_relayer.Web3", fake_web3), \
                patch.object(r, "_mint_on_base", return_value="0x" + "ee" * 32) as mint:
            n = r.process_pending_locks()
        self.assertEqual(n, 1)
        mint.assert_called_once()
        self.assertEqual(mint.call_args[0][0].lower(), EVM_ADDR)
        self.assertEqual(self._row(bid)[0], "COMPLETED")

    def test_tampered_db_evm_address_is_held(self):
        payload, sig, pub = _signed_order(self.wallet)
        bid = self._create(order_payload=payload, order_signature=sig, order_pubkey=pub)
        conn = sqlite3.connect(self.db)
        with conn:
            conn.execute("UPDATE bridge_transactions SET evm_address = ? WHERE bridge_id = ?", (EVM_ATTACKER, bid))
        conn.close()
        self._seed_chain(self.wallet.address)
        r = self._relayer()
        with patch.object(r, "_mint_on_base", return_value="0x" + "ee" * 32) as mint:
            r.process_pending_locks()
        mint.assert_not_called()
        self.assertEqual(self._row(bid)[0], "HELD")

    def test_legacy_order_without_signature_is_held(self):
        bid = self._create()
        self._seed_chain(self.wallet.address)
        r = self._relayer()
        with patch.object(r, "_mint_on_base") as mint:
            r.process_pending_locks()
        mint.assert_not_called()
        st = self._row(bid)
        self.assertEqual(st[0], "HELD")
        self.assertIn("signature", st[1].lower())

    def test_lock_sender_mismatch_is_held(self):
        payload, sig, pub = _signed_order(self.wallet)
        bid = self._create(order_payload=payload, order_signature=sig, order_pubkey=pub)
        self._seed_chain(Wallet().address)  # lock sealed from a different wallet
        r = self._relayer()
        with patch.object(r, "_mint_on_base") as mint:
            r.process_pending_locks()
        mint.assert_not_called()
        self.assertEqual(self._row(bid)[0], "HELD")

    def test_signature_from_other_key_is_held(self):
        attacker = Wallet()
        payload, sig, pub = _signed_order(self.wallet)
        a_payload, a_sig, a_pub = _signed_order(attacker)
        # forged: attacker's pubkey/sig over a payload naming the victim's address
        forged_sig = attacker.sign(payload)
        bid = self._create(order_payload=payload, order_signature=forged_sig, order_pubkey=a_pub)
        self._seed_chain(self.wallet.address)
        r = self._relayer()
        with patch.object(r, "_mint_on_base") as mint:
            r.process_pending_locks()
        mint.assert_not_called()
        self.assertEqual(self._row(bid)[0], "HELD")

    def test_migration_adds_columns_idempotently(self):
        BridgeManager(db_path=self.db)
        conn = sqlite3.connect(self.db)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(bridge_transactions)")}
        conn.close()
        self.assertTrue({"order_payload", "order_signature", "order_pubkey"} <= cols)

    def test_public_status_hides_signature_material(self):
        payload, sig, pub = _signed_order(self.wallet)
        bid = self._create(order_payload=payload, order_signature=sig, order_pubkey=pub)
        st = self.bm.get_bridge_status(bid)
        self.assertNotIn("order_signature", st)
        self.assertNotIn("order_payload", st)


class TestServerBridgeRoutes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.bc = Blockchain(auto_mine=False, data_dir=self.tmp.name)
        self.orig_bc = server.blockchain
        self.orig_bm = server.bridge_manager
        server.blockchain = self.bc
        server.bridge_manager = BridgeManager(db_path=os.path.join(self.tmp.name, "bridge.db"))
        server.app.config["TESTING"] = True
        self.client = server.app.test_client()
        self.alice = Wallet()
        tx = Transaction(sender=TREASURY_ADDRESS, receiver=self.alice.address, amount=500.0, fee=0.0,
                         signature=f"test_fund_{time.time_ns()}", tx_type="reward")
        self.bc.pending_transactions.append(tx)
        self.bc.mine_pending_block()

    def tearDown(self):
        server.blockchain = self.orig_bc
        server.bridge_manager = self.orig_bm
        self.bc.stop()

    def test_legacy_unlock_archive_is_independent_of_order_storage(self):
        from types import SimpleNamespace
        from core.account_archive import build_archive
        tx = Transaction(sender="BCT_BRIDGE_VAULT", receiver=self.alice.address, amount=1,
                         tx_type="bridge_unlock", extra_data={"evm_tx_hash": "0x" + "ab" * 32})
        block = SimpleNamespace(index=0, timestamp=tx.timestamp, transactions=[tx])
        data = build_archive([block])
        row = data["unlocks"][self.alice.address][0]
        self.assertEqual(row["tx_hash"], tx.hash())
        self.assertEqual(row["amount"], "1.00000000")
        self.assertEqual(row["evm_tx_hash"], tx.extra_data["evm_tx_hash"])
        block.index = 1
        with self.assertRaises(ValueError):
            build_archive([block])

    def test_confirmed_archive_is_paginated_and_excludes_pending(self):
        path = "/api/v1/archive/" + self.alice.address
        first = self.client.get(path).get_json()["data"]
        self.assertEqual(first["rows"][0]["units"], "50000000000")
        self.assertFalse(first["has_more"])
        self.assertEqual(self.client.get(path + "?page=2").get_json()["data"]["rows"], [])
        self.assertEqual(self.client.get(path + "?kind=unlocks").get_json()["data"]["rows"], [])
        self.assertEqual(self.client.get(path + "?kind=invalid").status_code, 400)
        self.assertEqual(self.client.get(path + "?tip=changed").status_code, 409)
        self.bc.pending_transactions.append(Transaction(sender=TREASURY_ADDRESS, receiver=self.alice.address,
            amount=1.0, fee=0, tx_type="reward", signature=f"test_archive_{time.time_ns()}"))
        self.assertEqual(self.client.get(path).get_json()["data"], first)
        self.bc.mine_pending_block()
        second = self.client.get(path).get_json()["data"]
        self.assertEqual(second["rows"][0]["units"], "50100000000")
        self.assertNotEqual(first["tip"], second["tip"])

    def test_only_exact_archival_discrepancy_is_advisory(self):
        legacy = "BCTa3cf1fe94acd83ea39b247665ccb8fcee080cb44"
        for addresses, units, expected in (([legacy], -98_996_800_000, True),
                                           ([legacy], -98_996_800_001, False),
                                           ([legacy, self.alice.address], -98_996_800_000, False),
                                           ([self.alice.address], -98_996_800_000, False)):
            with self.subTest(addresses=addresses, units=units), \
                    patch.dict(server._health_solvency_cache, key=None), \
                    patch.object(self.bc, "check_solvency_quick", return_value=(False, addresses)), \
                    patch.dict(self.bc._confirmed_units_map, {legacy: units}):
                for _ in range(2):
                    data = self.client.get("/api/v1/health").get_json()["data"]
                    self.assertFalse(data["solvency_ok"])
                    self.assertEqual(data["status"], "degraded")
                    self.assertEqual(data["historical_solvency_only"], expected)

    def test_balance_api_exposes_exact_ledger_units_and_nonce(self):
        for address in (self.alice.address, Wallet().address):
            with self.subTest(address=address):
                response = self.client.get("/api/v1/balance/" + address)
                self.assertEqual(response.status_code, 200)
                data = response.get_json()["data"]
                self.assertEqual(data["address"], address)
                self.assertEqual(data["balance_units"], str(self.bc.verify_and_recalc_units(address)))
                self.assertEqual(data["balance"], self.bc.get_balance(address))
                self.assertEqual(data["nonce"], self.bc.get_account_nonce(address))

    def test_balance_reader_reuses_connection_and_checks_sequential_revisions(self):
        path = "/api/v1/balance/" + self.alice.address
        expected = self.client.get(path).get_json()["data"]
        storage = self.bc._get_storage()
        reader = storage._revision_reader
        self.assertIsNotNone(reader)
        with self.assertRaises(sqlite3.OperationalError):
            reader.execute("UPDATE meta SET value=value WHERE 0")

        def fetch(_):
            return server.app.test_client().get(path).get_json()["data"]

        with patch.object(storage, "read_balance_revision", wraps=storage.read_balance_revision) as check, \
                ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(fetch, range(32))), [expected] * 32)
            self.assertGreater(check.call_count, 0)
            before = check.call_count
            self.assertEqual(fetch(0), expected)
            self.assertEqual(fetch(1), expected)
            self.assertEqual(check.call_count, before + 2)
            self.assertIs(storage._revision_reader, reader)

    def test_balance_reads_waiting_for_ledger_share_one_probe(self):
        addresses = [self.alice.address, TREASURY_ADDRESS, Wallet().address]
        storage = self.bc._get_storage()
        with patch.object(storage, "read_balance_revision", wraps=storage.read_balance_revision) as check, \
                ThreadPoolExecutor(max_workers=4) as pool:
            with self.bc.lock:
                reads = [pool.submit(self.bc.get_balance_snapshot, a) for a in addresses]
                deadline = time.monotonic() + 5
                while True:
                    with self.bc._balance_batch_lock:
                        batch = self.bc._balance_batch
                        if batch and batch[1] == set(addresses):
                            break
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.001)
            snapshots = [r.result(timeout=5) for r in reads]
            self.assertEqual(check.call_count, 1)
            self.assertEqual([s["address"] for s in snapshots], addresses)
            for snapshot in snapshots:
                self.assertEqual(snapshot["balance_units"], str(self.bc.verify_and_recalc_units(snapshot["address"])))

    def test_balance_request_after_probe_start_sees_new_peer_commit(self):
        other = Blockchain(auto_mine=False, data_dir=self.tmp.name)
        self.addCleanup(other.stop)
        wallet = Wallet()
        storage = self.bc._get_storage()
        original = storage.read_balance_revision
        started = threading.Event()
        release = threading.Event()

        def delayed_probe():
            revision = original()
            started.set()
            self.assertTrue(release.wait(5))
            return revision

        with patch.object(storage, "read_balance_revision", side_effect=delayed_probe) as check, \
                ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(self.bc.get_balance_snapshot, wallet.address)
            try:
                self.assertTrue(started.wait(5))
                self.assertTrue(other.register_wallet(wallet.address, wallet.get_public_key_hex())[0])
                second = pool.submit(self.bc.get_balance_snapshot, wallet.address)
            finally:
                release.set()
            self.assertFalse(first.result(timeout=5)["exists"])
            self.assertEqual(second.result(timeout=5)["balance_units"], "100000000")
            self.assertEqual(check.call_count, 2)

    def test_balance_reader_refreshes_pending_and_confirmed_peer_writes(self):
        other = Blockchain(auto_mine=False, data_dir=self.tmp.name)
        self.addCleanup(other.stop)
        wallet = Wallet()
        path = "/api/v1/balance/" + wallet.address
        def read():
            return self.client.get(path).get_json()["data"]
        self.assertFalse(read()["exists"])
        self.assertTrue(other.register_wallet(wallet.address, wallet.get_public_key_hex())[0])
        pending = read()
        self.assertTrue(pending["exists"])
        self.assertEqual(pending["balance_units"], "100000000")
        self.assertIsNotNone(other.mine_pending_block())
        self.assertEqual(read(), pending)
        payload = f"WALLET_BURN:{wallet.address}:PERMANENT_IRREVERSIBLE_DESTROY"
        self.assertTrue(other.burn_wallet(wallet.address, wallet.sign(payload),
                                        wallet.get_public_key_hex(), payload)[0])
        burned = read()
        self.assertTrue(burned["is_burned"])
        self.assertEqual(burned["balance_units"], "0")
        self.assertEqual(burned["nonce"], other.get_account_nonce(wallet.address))

    def test_balance_reader_fails_closed_when_refresh_fails(self):
        path = "/api/v1/balance/" + self.alice.address
        with patch.object(self.bc._get_storage(), "read_balance_revision", return_value=0), \
                patch.object(self.bc, "_load_state", return_value=False):
            response = self.client.get(path)
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.get_json()["success"])
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_rate_limit_address_grouping(self):
        self.assertEqual(server._normalize_rate_limit_ip(" 192.0.2.1 "), "192.0.2.1")
        self.assertEqual(server._normalize_rate_limit_ip("::ffff:192.0.2.1"), "192.0.2.1")
        self.assertEqual(server._normalize_rate_limit_ip("2001:db8::1"), "v6:2001:db8::/64")

    def _post_tx(self, receiver, amount, suffix_evm=None, body_evm=None):
        nonce = self.bc.get_account_nonce(self.alice.address)
        ts = f"{time.time():.3f}"
        base = f"TX:{Config.NETWORK_NAME}:{self.alice.address}:{receiver}:{amount}"
        if suffix_evm:
            base = f"{base}:{suffix_evm}"
        sig = self.alice.sign(f"{base}:{ts}:{nonce}")
        body = {"sender": self.alice.address, "receiver": receiver, "amount": amount,
                "public_key": self.alice.get_public_key_hex(), "signature": sig, "timestamp": ts, "nonce": nonce}
        if body_evm:
            body["evm_address"] = body_evm
        return self.client.post("/api/v1/transaction", json=body)

    def test_evm_address_with_base_variant_signature_rejected(self):
        resp = self._post_tx(BRIDGE_VAULT_ADDRESS, 20, suffix_evm=None, body_evm=EVM_ADDR)
        self.assertEqual(resp.status_code, 403, resp.get_data(as_text=True))

    def test_evm_address_with_evm_suffixed_signature_accepted(self):
        resp = self._post_tx(BRIDGE_VAULT_ADDRESS, 20, suffix_evm=EVM_ADDR, body_evm=EVM_ADDR)
        self.assertEqual(resp.status_code, 201, resp.get_data(as_text=True))

    def test_no_evm_address_still_works(self):
        resp = self._post_tx(BRIDGE_VAULT_ADDRESS, 20)
        self.assertEqual(resp.status_code, 201, resp.get_data(as_text=True))

    def test_evm_address_on_non_vault_receiver_rejected(self):
        bob = Wallet()
        resp = self._post_tx(bob.address, 20, suffix_evm=EVM_ADDR, body_evm=EVM_ADDR)
        self.assertEqual(resp.status_code, 400, resp.get_data(as_text=True))

    def _post_order(self, tx_hash):
        nonce = self.bc.get_account_nonce(self.alice.address)
        ts = f"{time.time():.3f}"
        canon = f"BRIDGE_ORDER:L1_TO_EVM:{self.alice.address}:{EVM_ADDR}:{20.0:.8f}:base"
        sig = self.alice.sign(f"{canon}:{ts}:{nonce}")
        return self.client.post("/api/v1/bridge/order", json={
            "direction": "L1_TO_EVM", "bct_address": self.alice.address, "evm_address": EVM_ADDR,
            "amount": 20.0, "chain": "base", "tx_hash_l1": tx_hash,
            "public_key": self.alice.get_public_key_hex(), "signature": sig, "timestamp": ts, "nonce": nonce,
        })

    def test_order_does_not_mutate_mempool_tx_and_persists_signature(self):
        # Lock tx (no evm extra_data) sits in mempool
        resp = self._post_tx(BRIDGE_VAULT_ADDRESS, 20)
        self.assertEqual(resp.status_code, 201)
        tx_hash = resp.get_json()["data"]["tx_hash"]
        before = [(t.hash(), json.dumps(t.extra_data, sort_keys=True)) for t in self.bc.pending_transactions]
        resp2 = self._post_order(tx_hash)
        self.assertEqual(resp2.status_code, 201, resp2.get_data(as_text=True))
        after = [(t.hash(), json.dumps(t.extra_data, sort_keys=True)) for t in self.bc.pending_transactions]
        self.assertEqual(before, after)
        self.assertEqual(resp2.get_json()["data"].get("tx_hash_l1", tx_hash), tx_hash)
        bid = resp2.get_json()["data"]["bridge_id"]
        conn = sqlite3.connect(server.bridge_manager.db_path)
        row = conn.execute("SELECT order_payload, order_signature, order_pubkey FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone()
        conn.close()
        self.assertTrue(all(row))
        self.assertTrue(row[0].startswith("BRIDGE_ORDER:L1_TO_EVM:"))


class TestSafeBlockFailClosed(unittest.TestCase):
    def test_safe_block_unavailable_rejects_claim(self):
        alice = Wallet()
        tx_hash = "0x" + "ab" * 32
        blk_hash = "0x" + "cd" * 32
        receipt = {"status": "0x1", "to": WBCT_OFFICIAL_CONTRACT, "logs": [], "blockNumber": hex(1000), "blockHash": blk_hash}

        def fake_rpc(payload, primary_rpc="", timeout=10, require_quorum=False):
            m = payload["method"]
            if m == "eth_getTransactionReceipt":
                return {"result": receipt}
            if m == "eth_blockNumber":
                return {"result": hex(5000)}
            if m == "eth_getBlockByNumber" and payload["params"][0] == "safe":
                return None  # quorum unavailable
            return {"result": {"hash": blk_hash, "number": hex(1000)}}

        with patch("core.bridge._call_base_rpc", side_effect=fake_rpc):
            ok, msg, meta = verify_evm_burn_receipt(tx_hash, alice.address, 10.0)
        self.assertFalse(ok)
        self.assertTrue(meta.get("network_error"), (msg, meta))
        self.assertIn("safe", msg.lower())

    def test_safe_block_raises_rejects_claim(self):
        alice = Wallet()
        tx_hash = "0x" + "ab" * 32
        blk_hash = "0x" + "cd" * 32
        receipt = {"status": "0x1", "to": WBCT_OFFICIAL_CONTRACT, "logs": [], "blockNumber": hex(1000), "blockHash": blk_hash}

        def fake_rpc(payload, primary_rpc="", timeout=10, require_quorum=False):
            m = payload["method"]
            if m == "eth_getTransactionReceipt":
                return {"result": receipt}
            if m == "eth_blockNumber":
                return {"result": hex(5000)}
            if m == "eth_getBlockByNumber" and payload["params"][0] == "safe":
                raise RuntimeError("boom")
            return {"result": {"hash": blk_hash, "number": hex(1000)}}

        with patch("core.bridge._call_base_rpc", side_effect=fake_rpc):
            ok, msg, meta = verify_evm_burn_receipt(tx_hash, alice.address, 10.0)
        self.assertFalse(ok)
        self.assertTrue(meta.get("network_error"))

    def test_resume_held_legacy_order_with_owner_signature(self):
        alice = Wallet()
        evm = "0x" + "11" * 20
        l1_hash = "aa" * 32
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            bm = BridgeManager(db_path=os.path.join(tmp_dir, "bridge.db"))
            created = bm.create_bridge_order(
                direction="L1_TO_EVM",
                bct_address=alice.address,
                evm_address=evm,
                amount_bct=25.0,
                chain="base",
                tx_hash_l1=l1_hash,
                l1_confirmed=True,
            )
            bid = created["data"]["bridge_id"]
            with bm._get_connection() as conn:
                conn.execute(
                    "UPDATE bridge_transactions SET status = 'HELD', error_message = ? WHERE bridge_id = ?",
                    ("Order has no stored owner signature (legacy or tampered order); manual review required.", bid),
                )

            held, count = bm.history_page(alice.address, status="HELD", limit=1)
            self.assertEqual(count, 1)
            self.assertTrue(held[0]["can_resume"])
            self.assertNotIn("order_signature", held[0])
            self.assertEqual(bm.history_page(alice.address, page=2, limit=1, status="HELD")[0], [])
            self.assertEqual(bm.history_page(alice.address, direction="EVM_TO_L1")[1], 0)
            payload, sig, pub = _signed_order(alice, evm=evm, amount=25.0, chain="base")
            res = bm.resume_held_order(bid, payload, sig, pub, l1_confirmed=True)
            self.assertTrue(res["success"], res)
            self.assertEqual(res["status"], "LOCKED")

            with bm._get_connection() as conn:
                row = dict(conn.execute("SELECT * FROM bridge_transactions WHERE bridge_id = ?", (bid,)).fetchone())
            ok_v, err_v = BridgeRelayer._verify_order_authorization(
                row, {"sender": alice.address, "extra_json": "{}"}
            )
            self.assertTrue(ok_v, err_v)

    def test_resume_held_blocks_cap_and_mismatch_orders(self):
        alice = Wallet()
        evm = "0x" + "22" * 20
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
            bm = BridgeManager(db_path=os.path.join(tmp_dir, "bridge.db"))
            c1 = bm.create_bridge_order(direction="L1_TO_EVM", bct_address=alice.address, evm_address=evm, amount_bct=20.0, chain="base", tx_hash_l1="bb" * 32, l1_confirmed=True)
            c2 = bm.create_bridge_order(direction="L1_TO_EVM", bct_address=alice.address, evm_address=evm, amount_bct=20.0, chain="base", tx_hash_l1="cc" * 32, l1_confirmed=True)
            bid1 = c1["data"]["bridge_id"]
            bid2 = c2["data"]["bridge_id"]
            with bm._get_connection() as conn:
                conn.execute(
                    "UPDATE bridge_transactions SET status = 'HELD', error_message = 'EVM destination mismatch against sealed L1 transaction.' WHERE bridge_id = ?",
                    (bid1,),
                )
                conn.execute(
                    "UPDATE bridge_transactions SET status = 'HELD', amount_bct = 6000.0, net_amount = 6000.0, error_message = 'Amount exceeds per-transaction mint cap (5000 BCT); manual approval required.' WHERE bridge_id = ?",
                    (bid2,),
                )
            p1, s1, pk1 = _signed_order(alice, evm=evm, amount=100.0, chain="base")
            r1 = bm.resume_held_order(bid1, p1, s1, pk1, True)
            self.assertFalse(r1["success"])
            p2, s2, pk2 = _signed_order(alice, evm=evm, amount=6000.0, chain="base")
            r2 = bm.resume_held_order(bid2, p2, s2, pk2, True)
            self.assertFalse(r2["success"])


if __name__ == "__main__":
    unittest.main()
