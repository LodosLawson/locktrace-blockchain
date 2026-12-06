import base64
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV231FrontendTailwindAndVault(unittest.TestCase):
    def test_zero_tailwind_cdn_across_frontend_and_csp_configs(self):
        targets = [
            ROOT / "frontend" / "index.html",
            ROOT / "templates" / "index.html",
            ROOT / "server.py",
            ROOT / "deploy" / "nginx.conf",
            ROOT / "deploy" / "nginx_ssl.conf",
            ROOT / "frontend" / "netlify.toml",
            ROOT / "node_runner.py",
        ]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(
                "cdn.tailwindcss.com",
                text,
                f"Found forbidden external Tailwind CDN reference in {path.relative_to(ROOT)}",
            )

    def test_self_hosted_tailwind_css_exists_and_sri_matches(self):
        css_path = ROOT / "frontend" / "vendor" / "tailwind.min.css"
        self.assertTrue(css_path.exists(), "frontend/vendor/tailwind.min.css must exist")
        raw = css_path.read_bytes()
        self.assertGreater(len(raw), 50_000, "Compiled Tailwind CSS looks unexpectedly small")

        text = raw.decode("utf-8")
        for token in ("--c-surface-container", "--c-primary", "headline-lg", "bg-surface-container"):
            self.assertIn(token, text, f"Missing expected Stitch token {token} in tailwind.min.css")

        expected_sri = "sha256-" + base64.b64encode(hashlib.sha256(raw).digest()).decode("ascii")
        for html_path in (ROOT / "frontend" / "index.html", ROOT / "templates" / "index.html"):
            html = html_path.read_text(encoding="utf-8")
            self.assertNotIn('id="tailwind-config"', html)
            m = re.search(
                r'<link\s+rel="stylesheet"\s+href="/vendor/tailwind\.min\.css(?:\?v=[^"]+)?"\s+integrity="(sha256-[^"]+)"\s+crossorigin="anonymous"\s*/?>',
                html,
            )
            self.assertIsNotNone(m, f"Missing SRI-pinned tailwind.min.css link in {html_path.name}")
            self.assertEqual(m.group(1), expected_sri)

    def test_frontend_and_templates_parity_and_sw_precache(self):
        self.assertEqual(
            (ROOT / "frontend" / "index.html").read_bytes(),
            (ROOT / "templates" / "index.html").read_bytes(),
            "frontend/index.html and templates/index.html must stay byte-identical",
        )
        sw_front = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")
        sw_tpl = (ROOT / "templates" / "sw.js").read_text(encoding="utf-8")
        self.assertEqual(sw_front, sw_tpl, "frontend/sw.js and templates/sw.js must stay byte-identical")
        self.assertIn("'/vendor/tailwind.min.css'", sw_front)

    def test_pin_vault_600k_pbkdf2_and_silent_upgrade(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn("const PIN_VAULT_KDF_ITERATIONS = 600000;", html)
        self.assertIn("const PIN_VAULT_LEGACY_ITERATIONS = 100000;", html)
        self.assertIn("iterations: PIN_VAULT_KDF_ITERATIONS", html)
        self.assertIn("if (currentIter < 600000)", html)
        self.assertIn("const upgradedBundle = await LockTraceCrypto.encryptSecretsWithPin(secrets, pin);", html)

    def test_device_vault_v4_non_extractable_webcrypto_indexeddb(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn("const DB_NAME = 'locktrace_keystore_v4';", html)
        self.assertIn("const KEY_ID = 'device_aes_gcm_v4';", html)
        self.assertIn("{ name: 'AES-GCM', length: 256 },\n              false,\n              ['encrypt', 'decrypt']", html)
        self.assertIn("async function encryptDeviceSecretsV4(", html)
        self.assertIn("async function decryptDeviceSecretsV4(", html)
        self.assertIn("async function persistDeviceEnvelopeV4(", html)
        self.assertIn("async function hydrateV4DeviceVault()", html)
        self.assertIn("localStorage.removeItem('locktrace_device_entropy');", html)
        self.assertIn("const dec = await decryptDeviceSecretsV4(env);", html)

    def test_sync_csp_check_passes(self):
        res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sync_csp.py"), "--check"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, f"sync_csp.py --check failed:\n{res.stdout}\n{res.stderr}")

    def test_protocol_version_parity_231(self):
        from config import Config
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(Config.PROTOCOL_VERSION, pkg["version"])
        self.assertIn("build:css", pkg["scripts"])
        cargo = (ROOT / "crates" / "locktrace_core" / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{Config.PROTOCOL_VERSION}"', cargo)

    def test_server_serves_tailwind_css_and_clean_csp_header(self):
        import server
        client = server.app.test_client()
        resp = client.get("/vendor/tailwind.min.css")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/css", resp.headers.get("Content-Type", ""))
        self.assertGreater(len(resp.data), 50_000)

        idx = client.get("/")
        self.assertEqual(idx.status_code, 200)
        csp = idx.headers.get("Content-Security-Policy", "")
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("cdn.tailwindcss.com", csp)

    def test_custom_style_does_not_override_tailwind_hidden_or_desktop_landscape(self):
        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        m = re.search(r"<style>(.*?)</style>", html, flags=re.S)
        self.assertIsNotNone(m)
        custom_css = m.group(1)
        # Bare .hidden { display: none; } after tailwind.min.css breaks hidden md:flex / hidden lg:flex
        self.assertIsNone(
            re.search(r"(?:^|\n)\s*\.hidden\s*\{\s*display\s*:\s*none\s*;?\s*\}", custom_css),
            "Bare .hidden rule in <style> overrides Tailwind responsive md:flex/lg:flex utilities!",
        )
        self.assertIn("(orientation: landscape) and (max-height: 550px) and (max-width: 960px)", custom_css)


if __name__ == "__main__":
    unittest.main()
