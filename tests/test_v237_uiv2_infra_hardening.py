"""Source-level assertions for v2.37 UI v2 and infra hardening."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class UiV2InfraHardeningTests(unittest.TestCase):
    def test_router_uses_own_property_lookup(self):
        app = read("uiv2", "js", "app.js")
        self.assertNotRegex(app, r"V2\.pages\[(pageId|base)\]\s*\?")
        self.assertGreaterEqual(app.count("Object.prototype.hasOwnProperty.call(V2.pages"), 2)

    def test_clipboard_sensitive_flag(self):
        api = read("uiv2", "js", "api.js")
        self.assertIn("sensitive", api)
        self.assertIn("60000", api)
        self.assertIn("{ sensitive: true }", read("uiv2", "js", "pages-core.js"))

    def test_avatar_url_restricted(self):
        api = read("uiv2", "js", "api.js")
        self.assertIn("V2.safeAvatarUrl", api)
        self.assertIn(r"/^\/avatars\/[A-Za-z0-9._\/-]+$/", api)
        for name in ("app.js", "pages-core.js", "pages-profile.js"):
            src = read("uiv2", "js", name)
            self.assertNotRegex(src, r"V2\.esc\((w\.avatar_url|a\.image_url|lk\.avatar\.image_url)\)", name)
            for m in re.finditer(r"const avUrl = ([^\n]*)", src):
                self.assertIn("safeAvatarUrl", m.group(1), name)

    def test_legacy_wallet_not_erased(self):
        api = read("uiv2", "js", "api.js")
        self.assertIn("_writeWalletList", api)
        self.assertNotIn("_pendingLegacyEnvelopes.clear()", api)
        self.assertNotIn("localStorage.setItem(V2_WALLETS_KEY, JSON.stringify(V2.state.wallets.map(_sanitizeWalletForStorage)))", api)

    def test_cache_versions_consistent(self):
        html = read("uiv2", "index.html")
        versions = set(re.findall(r'/uiv2/(?:css|js)/[^"]+\?v=(\d+)"', html))
        self.assertEqual(len(versions), 1, versions)
        sw = re.search(r"locktrace-uiv2-shell-v(\d+)", read("uiv2", "sw.js"))
        self.assertEqual(versions, {sw.group(1)})

    def test_no_accept_new_in_scripts(self):
        sdir = os.path.join(ROOT, "scripts")
        for fn in os.listdir(sdir):
            if fn.endswith((".py", ".ps1", ".sh")):
                self.assertNotIn("accept-new", read("scripts", fn), fn)

    def test_deploy_workflow(self):
        wf = read(".github", "workflows", "deploy.yml")
        self.assertIn("concurrency:", wf)
        self.assertIn("cancel-in-progress: false", wf)
        self.assertNotIn("129.151.205.219", wf)
        self.assertIn("frontend/node_integrity.json", wf)
        self.assertIn("templates/node_integrity.json", wf)

    def test_deploy_bns_disabled(self):
        src = read("scripts", "deploy_bns.py")
        self.assertNotIn("release_signing_key.json --", src)
        self.assertNotIn("--version 1.9.8", src)
        self.assertIn("fast_deploy.py", src)

    def test_nginx_http_server_tokens_off(self):
        self.assertIn("server_tokens off;", read("deploy", "nginx.conf"))

    def test_systemd_hardening(self):
        ddir = os.path.join(ROOT, "deploy")
        units = [f for f in os.listdir(ddir) if f.endswith(".service")]
        self.assertTrue(units)
        for fn in units:
            src = read("deploy", fn)
            for d in ("ProtectSystem=strict", "ReadWritePaths=", "ProtectKernelTunables=yes",
                      "ProtectKernelModules=yes", "ProtectControlGroups=yes", "RestrictNamespaces=yes",
                      "LockPersonality=yes", "RestrictSUIDSGID=yes", "PrivateDevices=yes",
                      "RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX"):
                self.assertIn(d, src, fn)


class BnsBuyPayloadTests(unittest.TestCase):
    def test_bns_buy_includes_seller(self):
        for name in ("pages-pro.js", "pages-profile.js"):
            src = read("uiv2", "js", name)
            self.assertRegex(src, r"BNS_BUY:\$\{nm\}:\$\{[\w.]+\}:\$\{seller\}:\$\{price\}", name)


if __name__ == "__main__":
    unittest.main()
