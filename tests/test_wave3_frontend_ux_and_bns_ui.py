import re
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestWave3FrontendUxAndBnsUi(unittest.TestCase):
    def test_bns_escrow_ui_and_expire_reclaim_wired(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="bnsOfferTtlSelect"', html)
        self.assertIn("BNS_ESCROW_VAULT", html)
        self.assertIn("async function expireBnsOffer(", html)
        self.assertIn("BNS_EXPIRE_OFFER:", html)
        self.assertIn("/bns/offer/expire", html)
        self.assertIn("lt_bns_expire_offer", html)
        self.assertIn("Reclaim Expired Escrow (0 Fee)", html)
        self.assertNotIn('href="javascript:void(0)"', html)

    def test_frontend_integrity_and_bip39_checksum_and_auth_hardening(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn("async function _sha256NormalizedText(", html)
        self.assertIn("localIndexMatches", html)
        self.assertIn("localSwMatches", html)
        self.assertIn("rawUniUrl.startsWith('https://app.uniswap.org/')", html)
        self.assertIn("expectedChecksum", html)
        self.assertIn("actualChecksum === expectedChecksum", html)
        self.assertIn("Signing key does not match the active wallet address!", html)
        self.assertNotIn("shadow-xs", html)

    def test_simple_mode_wave3_fixes(self):
        js = (ROOT / "frontend" / "simple-mode" / "simple-mode.js").read_text(encoding="utf-8")
        self.assertNotIn("getSimpleLang(", js)
        self.assertNotIn("bg-black/88", js)
        self.assertNotIn("shadow-xs", js)
        self.assertIn("BlocTagSimpleMode.refresh = function (force = false)", js)
        self.assertIn("Object.keys(_simpleProfileCache).forEach", js)
        self.assertIn("amount: '3.00'", js)
        self.assertNotIn("#${esc(post.block_index || 'L1')}", js)
        self.assertIn("window.formatTimeAgo(post.timestamp)", js)

        css = (ROOT / "frontend" / "simple-mode" / "simple-mode.css").read_text(encoding="utf-8")
        self.assertIn("html.bloctag-simple-mode.bloctag-guest-shared-lock #bloctag-simple-bottom-nav-portal", css)
        self.assertIn("#bloctag-mobile-gate-overlay", css)

    def test_burn_wallet_blocks_active_bns_escrow(self):
        src = (ROOT / "core" / "blockchain.py").read_text(encoding="utf-8")
        self.assertIn("Cannot burn wallet while active escrowed BNS offers exist.", src)
        self.assertIn('self._invalidate_asset_proposals("bns", norm, reason="sold_via_offer")', src)
        self.assertIn('self._invalidate_asset_proposals("room", rid, reason="transferred_directly")', src)

    def test_v236_full_version_parity(self):
        from config import Config
        ver = Config.PROTOCOL_VERSION
        self.assertEqual(ver, "2.39.2")

        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["version"], ver)

        nr = (ROOT / "node_runner.py").read_text(encoding="utf-8")
        self.assertIn(f'VERSION = "{ver}"', nr)

        cargo = (ROOT / "crates" / "locktrace_core" / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{ver}"', cargo)

        librs = (ROOT / "crates" / "locktrace_core" / "src" / "lib.rs").read_text(encoding="utf-8")
        self.assertIn(f'm.add("__version__", "{ver}")?;', librs)

        sw = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("locktrace-pwa-v152", sw)
        self.assertIn("url.pathname.startsWith('/uiv2/')", sw)

        for doc in ("README.md", "docs/WHITEPAPER.md", "frontend/docs/WHITEPAPER.md", "docs/LOCKTRACE_NOTION_WORKSPACE.md"):
            txt = (ROOT / doc).read_text(encoding="utf-8")
            self.assertIn(ver, txt, f"Missing {ver} in {doc}")


if __name__ == "__main__":
    unittest.main()
