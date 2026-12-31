import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWave4PostAuditFixes(unittest.TestCase):
    def test_bridge_relayer_uses_bytes_fromhex_for_canonical_hash(self):
        src = (ROOT / "core" / "bridge_relayer.py").read_text(encoding="utf-8")
        self.assertIn("canonical_l1_hash = bytes.fromhex(clean_l1_hash)", src)
        self.assertNotIn("Web3.keccak(text=clean_l1_hash)", src)

    def test_market_maker_fail_closed_before_multiply(self):
        src = (ROOT / "scripts" / "wbct_market_maker.py").read_text(encoding="utf-8")
        idx_guard = src.find("if live_price is None or live_price <= 0:")
        idx_mul = src.find("actual_usd = round(wbct_amount * live_price, 6)")
        self.assertGreater(idx_guard, 0)
        self.assertGreater(idx_mul, idx_guard)

    def test_server_bns_offer_ttl_integer_and_post_auth_cooldowns(self):
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertNotIn("request.get_json(silent=True) or {}", src)
        self.assertIn('canonical_variants.append(f"BNS_OFFER:{nm}:{bidder}:{af}:{ttl_seconds}")', src)
        self.assertIn("if amount == int(amount):", src)
        self.assertIn('claim_key = (evm_tx_hash, req_log_idx if req_log_idx is not None else 0)', src)

    def test_node_runner_snapshot_root_and_space_and_v3_parity(self):
        src = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertIn('"slashed_validators": sorted_slashed', src)
        self.assertIn("SPACE_POST:", src)
        self.assertIn("SPACE_LIKE:", src)
        self.assertIn("SPACE_COMMENT:", src)
        self.assertIn("if not isinstance(payload, dict):", src)
        self.assertIn("blk_ver = 3 if new_idx >= V3_CONSENSUS_HEIGHT else 2", src)

    def test_core_blockchain_and_storage_wave4_fixes(self):
        bc = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        self.assertIn("def _compute_v4_epoch_observer_distribution(", bc)
        self.assertIn("val_stake = self.get_validator_stake(clean_miner, confirmed_only=True)", bc)
        self.assertIn("validator_slash must confiscate a positive amount with zero fee.", bc)
        self.assertIn("save_snapshot_base(self._snapshot_base)", bc)
        self.assertIn("load_snapshot_base()", bc)
        self.assertIn("has_pending_bns_op", bc)

        st = (ROOT / "core" / "storage.py").read_text(encoding="utf-8")
        self.assertIn("def save_snapshot_base(", st)
        self.assertIn("def load_snapshot_base(", st)
        self.assertIn("COUNT(DISTINCT ba.miner_address)", st)
        self.assertIn("AND signature = '';", st)

    def test_nginx_binary_ipv6_map_and_headers_and_sw(self):
        nginx_ssl = (ROOT / "deploy" / "nginx_ssl.conf").read_text(encoding="utf-8")
        self.assertIn("map $binary_remote_addr $limit_ip_key", nginx_ssl)
        self.assertIn('"~^(?s)(.{8}).{8}$" $1;', nginx_ssl)
        self.assertNotIn("$1::/64", nginx_ssl)

        netlify = (ROOT / "frontend" / "netlify.toml").read_text(encoding="utf-8")
        self.assertNotIn("frame-src 'none'", netlify)
        self.assertIn("https://dexscreener.com", netlify)

        sw = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("locktrace-pwa-v155", sw)
        self.assertIn("url.pathname.startsWith('/uiv2/')", sw)
        self.assertIn("url.pathname === '/node_runner.py'", sw)
        self.assertIn("url.searchParams.has('_nc')", sw)

        dep = (ROOT / "scripts" / "fast_deploy.py").read_text(encoding="utf-8")
        self.assertNotIn("| head -c 250", dep)
        self.assertIn("http://127.0.0.1:5000/api/v1/health", dep)
        self.assertIn("cv is True and fv is True", dep)

    def test_frontend_and_simple_mode_wave4_fixes(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn("_idbRetryAfterTs", html)
        self.assertIn("db.onversionchange", html)
        self.assertIn("if (!localIndexSha || localIndexSha !== expectedIndexSha)", html)
        self.assertIn("lastResolvedBnsRecipient = null;", html)
        self.assertIn('placeholder="Set 8+ char passphrase (letters + digits)"', html)
        self.assertIn("switchTab('para-gonder')", html)

        sm = (ROOT / "frontend" / "simple-mode" / "simple-mode.js").read_text(encoding="utf-8")
        self.assertIn("replace(',', '.')", sm)
        self.assertIn("renderSimpleMode(false);", sm)


if __name__ == "__main__":
    unittest.main()
