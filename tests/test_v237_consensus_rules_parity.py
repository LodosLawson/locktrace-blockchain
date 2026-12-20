"""
v2.37 consensus hardening regression tests.

Covers the 2026-12-15 re-scan findings:
- core/consensus_rules.py shared block is byte-identical inside node_runner.py (server <-> replica parity)
- signed-payload binding of network id, fee_mode, recipients, prices and content
- stateful v3 validation: escrow-refund minting, escrow theft, cross-block signature replay,
  recipient/royalty redirection are rejected by core is_chain_valid() AND node verify_single_block()
- mempool admission rejects transactions that v3 block validation would reject (no chain self-poisoning)
- slash evidence must be network/genesis-bound
- a transient storage error at startup never replaces the ledger with a fresh genesis
"""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import core.blockchain as bc_mod  # noqa: E402
import node_runner  # noqa: E402
from core.blockchain import (  # noqa: E402
    BNS_ESCROW_VAULT_ADDRESS,
    TREASURY_ADDRESS,
    VALIDATOR_STAKE_VAULT_ADDRESS,
    Blockchain,
    Transaction,
    compute_merkle_root,
)
from core.consensus_rules import CR_USER_TX_PREFIXES, cr_verify_payload_binding  # noqa: E402
from core.wallet import Wallet  # noqa: E402

BEGIN = "# >>> LOCKTRACE-SHARED-CONSENSUS-RULES BEGIN >>>"
END = "# <<< LOCKTRACE-SHARED-CONSENSUS-RULES END <<<"


def _shared_block(text: str) -> str:
    return text[text.index(BEGIN): text.index(END) + len(END)]


class _ChainHarness:
    """Builds a funded temp chain whose next block is v3, plus helpers to tamper and re-mine blocks."""

    def __init__(self):
        self.dir = tempfile.mkdtemp()
        self.bc = Blockchain(auto_mine=False, data_dir=self.dir)
        self.w = {n: Wallet() for n in ("alice", "bob", "mallory")}
        for wal in self.w.values():
            self.bc.register_wallet(wal.address, wal.get_public_key_hex(), grant_welcome_bonus=False)
        for i, wal in enumerate(self.w.values()):
            self.bc.pending_transactions.append(
                Transaction(TREASURY_ADDRESS, wal.address, 5000.0, 0.0, f"fund_{i}_{time.time_ns()}", tx_type="reward")
            )
        self.bc.mine_pending_block()
        self.v3 = len(self.bc.chain)

    def patches(self):
        return [
            patch.object(bc_mod, "V3_CONSENSUS_HEIGHT", self.v3),
            patch.object(bc_mod, "POW_HARDENING_HEIGHT", 999999),
            patch.object(node_runner, "V3_CONSENSUS_HEIGHT", self.v3),
            patch.object(node_runner, "POW_HARDENING_HEIGHT", 0),
            patch.object(node_runner, "HARDENED_BASE_DIFFICULTY", 1),
            patch.object(node_runner, "HARDENED_MIN_DIFFICULTY", 1),
        ]

    def core_valid(self) -> bool:
        self.bc._chain_valid_cache = (-1, "", False)
        self.bc._v3_state_cache = None
        return self.bc.is_chain_valid()

    def node_valid(self, blk) -> bool:
        nd = node_runner.LockTraceNode.__new__(node_runner.LockTraceNode)
        nd.chain_lock = node_runner.threading.Lock()
        nd.chain_by_index = {b.index: b.to_dict() for b in self.bc.chain[: blk.index]}
        nd.snapshot_height = 0
        nd.snapshot_balances = {}
        nd.snapshot_nonces = {}
        nd.local_height = 0
        return nd.verify_single_block(blk.to_dict(), base_difficulty=self.bc.difficulty, from_gossip=True)

    def remine(self, blk, mutate):
        mutate(blk)
        for t in blk.transactions:
            t._cached_hash = ""
            t._cached_v3_hash = ""
            t._cached_dict = None
        blk._cached_dict = None
        blk.merkle_root = compute_merkle_root([t.hash(include_signature=True) for t in blk.transactions])
        blk.nonce = 0
        d = self.bc.compute_lwma_difficulty(self.bc.chain[: blk.index], now_ts=blk.timestamp)
        while True:
            h = blk._header_hash()
            if h.startswith("0" * d):
                break
            blk.nonce += 1
        blk.hash = h
        self.bc._ledger_index_key = None
        self.bc._confirmed_indexed_len = 0
        self.bc._confirmed_indexed_tip = ""


def _tx_of(blk, tt):
    return [t for t in blk.transactions if t.tx_type == tt][0]


class TestSharedRulesParity(unittest.TestCase):
    def test_shared_block_is_byte_identical_in_core_and_node(self):
        core_src = (ROOT / "core" / "consensus_rules.py").read_text(encoding="utf-8")
        node_src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertEqual(_shared_block(core_src), _shared_block(node_src))

    def test_node_and_core_use_the_shared_binding(self):
        node_src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertIn("cr_verify_payload_binding(", node_src.split(END, 1)[1])
        core_src = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        self.assertIn("return cr_verify_payload_binding(", core_src)


class TestPayloadBinding(unittest.TestCase):
    def setUp(self):
        self.a, self.b = Wallet().address, Wallet().address

    def _transfer(self, payload, fee=0.1, extra=None):
        ex = {"fee_mode": "sender_pays"}
        ex.update(extra or {})
        return cr_verify_payload_binding("transfer", self.a, self.b, 10.0, fee, payload, ex)

    def test_network_id_is_bound(self):
        self.assertTrue(self._transfer(f"TX:mainnet:{self.a}:{self.b}:10"))
        self.assertFalse(self._transfer(f"TX:testnet:{self.a}:{self.b}:10"))

    def test_fee_and_fee_mode_are_bound(self):
        self.assertFalse(self._transfer(f"TX:mainnet:{self.a}:{self.b}:10", fee=9.99))
        self.assertFalse(cr_verify_payload_binding(
            "transfer", self.a, self.b, 10.0, 0.1, f"TX:mainnet:{self.a}:{self.b}:10", {}))

    def test_bns_set_price_price_is_bound(self):
        pl = f"BNS_SET_PRICE:alice.bct:{self.a}:25000"
        ok = cr_verify_payload_binding("bns_set_price", self.a, TREASURY_ADDRESS, 0.05, 0.0, pl,
                                       {"name": "alice.bct", "owner": self.a, "price": 25000.0})
        bad = cr_verify_payload_binding("bns_set_price", self.a, TREASURY_ADDRESS, 0.05, 0.0, pl,
                                        {"name": "alice.bct", "owner": self.a, "price": 0.1})
        self.assertTrue(ok)
        self.assertFalse(bad)

    def test_every_ui_bns_payload_prefix_is_a_consensus_prefix(self):
        import re
        known = {p for prefixes in CR_USER_TX_PREFIXES.values() for p in prefixes}
        for path in (ROOT / "frontend" / "index.html", *sorted((ROOT / "uiv2" / "js").glob("*.js"))):
            used = set(re.findall(r"`(BNS_[A-Z_]+:)", path.read_text(encoding="utf-8")))
            self.assertFalse(used - known, f"{path.name} signs payloads that consensus rejects")

    def test_bns_transfer_recipient_is_bound(self):
        pl = f"BNS_TRANSFER:alice.bct:{self.a}:{self.b}"
        base = {"name": "alice.bct", "from_address": self.a}
        self.assertTrue(cr_verify_payload_binding("bns_transfer", self.a, TREASURY_ADDRESS, 0.5, 0.0, pl,
                                                  dict(base, to_address=self.b)))
        self.assertFalse(cr_verify_payload_binding("bns_transfer", self.a, TREASURY_ADDRESS, 0.5, 0.0, pl,
                                                   dict(base, to_address=Wallet().address)))

    def test_post_content_is_bound(self):
        pl = f"SPACE_POST:{self.a}:hello world"
        self.assertTrue(cr_verify_payload_binding("space_post", self.a, TREASURY_ADDRESS, 0.1, 0.0, pl,
                                                  {"content": "hello world", "author": self.a}))
        self.assertFalse(cr_verify_payload_binding("space_post", self.a, TREASURY_ADDRESS, 0.1, 0.0, pl,
                                                   {"content": "forged", "author": self.a}))

    def test_legacy_unprefixed_and_amountless_stake_rejected(self):
        self.assertFalse(cr_verify_payload_binding("space_like", self.a, TREASURY_ADDRESS, 0.01, 0.0,
                                                   f"{self.a}:post_x", {"post_id": "post_x"}))
        self.assertFalse(cr_verify_payload_binding("validator_stake", self.a, VALIDATOR_STAKE_VAULT_ADDRESS,
                                                   4000.0, 0.0, f"STAKE:{self.a}", {}))


class TestStatefulV3Validation(unittest.TestCase):
    def setUp(self):
        self.h = _ChainHarness()
        self._p = self.h.patches()
        for p in self._p:
            p.start()

    def tearDown(self):
        for p in reversed(self._p):
            p.stop()

    def _register_alice_name(self):
        a = self.h.w["alice"]
        pl = f"BNS_REGISTER:alicename.bct:{a.address}:10.0"
        ok, msg, _ = self.h.bc.bns_register("alicename", a.address, a.sign(pl), a.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        self.h.bc.mine_pending_block()

    def test_escrow_refund_injection_is_rejected(self):
        a, b, m = self.h.w["alice"], self.h.w["bob"], self.h.w["mallory"]
        self._register_alice_name()
        pl = f"BNS_TRANSFER:alicename.bct:{a.address}:{b.address}"
        ok, msg, _ = self.h.bc.bns_transfer("alicename.bct", a.address, b.address, a.sign(pl), a.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        blk = self.h.bc.mine_pending_block()
        self.assertTrue(self.h.core_valid())
        self.assertTrue(self.h.node_valid(blk))

        def mut(bk):
            _tx_of(bk, "bns_transfer").extra_data["escrow_refunds"] = [
                {"offer_id": "x", "bidder": m.address, "amount": 1000.0}
            ]
        self.h.remine(blk, mut)
        self.assertFalse(self.h.core_valid())
        self.assertFalse(self.h.node_valid(blk))

    def test_escrow_cancel_refund_theft_is_rejected(self):
        a, b, m = self.h.w["alice"], self.h.w["bob"], self.h.w["mallory"]
        self._register_alice_name()
        pl = f"BNS_OFFER:alicename.bct:{b.address}:50.0"
        ok, msg, _ = self.h.bc.bns_make_offer("alicename.bct", b.address, 50.0, b.sign(pl), b.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        self.h.bc.mine_pending_block()
        oid = list(self.h.bc.bns_records["alicename.bct"]["offers"].keys())[0]
        pl = f"BNS_CANCEL_OFFER:alicename.bct:{a.address}:{oid}"
        ok, msg, _ = self.h.bc.bns_cancel_offer("alicename.bct", a.address, oid, a.sign(pl), a.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        blk = self.h.bc.mine_pending_block()
        self.assertTrue(self.h.core_valid())
        self.assertTrue(self.h.node_valid(blk))
        self.h.remine(blk, lambda bk: _tx_of(bk, "bns_cancel_offer").extra_data.__setitem__("refund_bidder", m.address))
        self.assertFalse(self.h.core_valid())
        self.assertFalse(self.h.node_valid(blk))

    def test_cross_block_signature_replay_is_rejected(self):
        import copy
        a, b = self.h.w["alice"], self.h.w["bob"]
        pl = f"TX:mainnet:{a.address}:{b.address}:10"
        ok, msg, _ = self.h.bc.create_transaction(a.address, b.address, 10.0, a.sign(pl), a.get_public_key_hex(), signed_payload=pl)
        self.assertTrue(ok, msg)
        blk1 = self.h.bc.mine_pending_block()
        dup = copy.deepcopy(_tx_of(blk1, "transfer"))
        self.h.bc.pending_transactions.append(
            Transaction(TREASURY_ADDRESS, b.address, 0.0001, 0.0, f"fill_{time.time_ns()}", tx_type="reward")
        )
        blk2 = self.h.bc.mine_pending_block()
        self.assertTrue(self.h.core_valid())
        self.h.remine(blk2, lambda bk: bk.transactions.append(dup))
        self.assertFalse(self.h.core_valid())
        self.assertFalse(self.h.node_valid(blk2))

    def test_like_royalty_redirect_is_rejected(self):
        a, b, m = self.h.w["alice"], self.h.w["bob"], self.h.w["mallory"]
        pl = f"SPACE_POST:{a.address}:hello world"
        ok, msg, res = self.h.bc.create_space_post(a.address, "hello world", a.sign(pl), a.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        self.h.bc.mine_pending_block()
        pid = res["post_id"]
        pl = f"SPACE_LIKE:{b.address}:{pid}"
        ok, msg, _ = self.h.bc.like_space_post(b.address, pid, b.sign(pl), b.get_public_key_hex(), pl)
        self.assertTrue(ok, msg)
        blk = self.h.bc.mine_pending_block()
        self.assertTrue(self.h.core_valid())
        self.assertTrue(self.h.node_valid(blk))
        self.h.remine(blk, lambda bk: _tx_of(bk, "space_like").extra_data.__setitem__("royalty_recipient", m.address))
        self.assertFalse(self.h.core_valid())
        self.assertFalse(self.h.node_valid(blk))

    def test_mempool_rejects_unbindable_transaction(self):
        a = self.h.w["alice"]
        legacy_like = Transaction(a.address, TREASURY_ADDRESS, 0.01, 0.0, a.sign(f"{a.address}:post_x"),
                                  tx_type="space_like",
                                  extra_data={"post_id": "post_x", "public_key": a.get_public_key_hex(),
                                              "signed_payload": f"{a.address}:post_x"})
        admitted, adm_msg = self.h.bc._admit_or_evict_mempool(legacy_like)
        self.assertFalse(admitted)
        self.assertIn("consensus", adm_msg.lower())
        self.assertTrue(self.h.core_valid())


class TestSlashAndStartup(unittest.TestCase):
    def test_legacy_and_foreign_network_slash_evidence_rejected(self):
        v = Wallet()
        h1, h2 = "a" * 64, "b" * 64

        def ev(h, fmt, **extra):
            ts, nid = "1700000000.0", "node1"
            d = {"node_id": nid, "block_hash": h, "timestamp": ts, "signature": v.sign(fmt.format(nid=nid, h=h, ts=ts))}
            d.update(extra)
            return d

        def slash_tx(ea, eb):
            return Transaction(VALIDATOR_STAKE_VAULT_ADDRESS, TREASURY_ADDRESS, 100.0, 0.0, f"s{time.time_ns()}",
                               tx_type="validator_slash",
                               extra_data={"slashed_validator": v.address, "public_key": v.get_public_key_hex(),
                                           "block_index": 5, "evidence_a": ea, "evidence_b": eb})

        legacy = "ATTEST:{nid}:5:{h}:{ts}"
        ok, _ = Blockchain.verify_slash_evidence(slash_tx(ev(h1, legacy), ev(h2, legacy)), canonical_block_hash=h1,
                                                 expected_network="mainnet", expected_genesis_prefix="deadbeefdeadbeef")
        self.assertFalse(ok)
        bound = "ATTEST:mainnet:deadbeefdeadbeef:{nid}:5:{h}:{ts}"
        ok, msg = Blockchain.verify_slash_evidence(
            slash_tx(ev(h1, bound, network="mainnet", genesis_prefix="deadbeefdeadbeef"),
                     ev(h2, bound, network="mainnet", genesis_prefix="deadbeefdeadbeef")),
            canonical_block_hash=h1, expected_network="mainnet", expected_genesis_prefix="deadbeefdeadbeef")
        self.assertTrue(ok, msg)

    def test_transient_storage_error_never_creates_new_genesis(self):
        d = tempfile.mkdtemp()
        bc = Blockchain(auto_mine=False, data_dir=d)
        w = Wallet()
        bc.register_wallet(w.address, w.get_public_key_hex(), grant_welcome_bonus=False)
        bc.pending_transactions.append(Transaction(TREASURY_ADDRESS, w.address, 1.0, 0.0, f"f{time.time_ns()}", tx_type="reward"))
        bc.mine_pending_block()
        genesis_hash = bc.chain[0].hash
        with patch.object(Blockchain, "_load_state", return_value=False), \
             patch.object(Blockchain, "_storage_has_blocks", return_value=True), \
             patch("core.blockchain.time.sleep", return_value=None):
            with self.assertRaises(RuntimeError):
                Blockchain(auto_mine=False, data_dir=d)
        self.assertEqual(Blockchain(auto_mine=False, data_dir=d).chain[0].hash, genesis_hash)


class TestNodeProxyAndPeerFilters(unittest.TestCase):
    def test_api_proxy_path_traversal_rejected(self):
        self.assertTrue(node_runner._is_safe_api_proxy_path("/api/v1/space/feed"))
        for bad in ("/api/v1/../admin", "/api/v1/%2e%2e/admin", "/api/v1//x", "/api/v1/a/../../y"):
            self.assertFalse(node_runner._is_safe_api_proxy_path(bad), bad)

    def test_core_peer_ip_filter_blocks_embedded_ipv4_ranges(self):
        import ipaddress
        for bad in ("::127.0.0.1", "64:ff9b::7f00:1", "::ffff:0:7f00:1", "100.64.0.1", "2002:7f00:1::"):
            self.assertFalse(Blockchain._is_safe_peer_ip(ipaddress.ip_address(bad), False), bad)
        self.assertTrue(Blockchain._is_safe_peer_ip(ipaddress.ip_address("8.8.8.8"), False))


if __name__ == "__main__":
    unittest.main()
