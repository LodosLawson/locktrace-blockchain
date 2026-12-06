import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INLINE_EVENT_ATTR_RE = re.compile(
    r'\b(on(?:click|dblclick|input|change|keydown|keyup|keypress|submit|load|blur|focus|paste|mouseover|mouseout|mousedown|mouseup|error))\s*=\s*(?:"[^"]*"|\'[^\']*\')',
    re.I | re.S,
)


class TestV2311CspNoInlineEvents(unittest.TestCase):
    def test_zero_inline_event_attributes_in_frontend(self):
        for rel in ("frontend/index.html", "templates/index.html", "frontend/simple-mode/simple-mode.js"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            hits = INLINE_EVENT_ATTR_RE.findall(text)
            self.assertEqual(
                len(hits),
                0,
                f"Found {len(hits)} inline event attribute(s) in {rel}: {hits[:5]}",
            )

    def test_every_data_lt_action_id_is_registered(self):
        idx_html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        sm_js = (ROOT / "frontend" / "simple-mode" / "simple-mode.js").read_text(encoding="utf-8")

        defined_ids = set(re.findall(r"'(lt_[a-z0-9_]+)'\s*:\s*function\(", idx_html))
        defined_ids |= set(re.findall(r"'(sm_[a-z0-9_]+)'\s*:\s*function\(", sm_js))
        self.assertGreater(len(defined_ids), 500, "Expected >500 registered delegated actions")

        used_ids = set(re.findall(r'data-lt-(?:click|dblclick|input|change|keydown|submit|paste|blur)="([a-z0-9_]+)"', idx_html))
        used_ids |= set(re.findall(r'data-lt-(?:click|dblclick|input|change|keydown|submit|paste|blur)="([a-z0-9_]+)"', sm_js))
        missing = used_ids - defined_ids
        self.assertEqual(missing, set(), f"Unregistered data-lt-* action IDs: {missing}")

    def test_csp_enforces_script_src_attr_none_everywhere(self):
        targets = [
            "server.py",
            "deploy/nginx.conf",
            "deploy/nginx_ssl.conf",
            "frontend/netlify.toml",
            "node_runner.py",
        ]
        for rel in targets:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("script-src-attr 'none'", text, f"Missing script-src-attr 'none' in {rel}")
            self.assertNotIn("script-src-attr 'unsafe-inline'", text, f"Legacy unsafe-inline still present in {rel}")

    def test_sync_csp_check_and_flask_csp_header(self):
        res = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sync_csp.py"), "--check"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, f"sync_csp.py --check failed:\n{res.stdout}\n{res.stderr}")

        import server
        client = server.app.test_client()
        resp = client.get("/")
        self.assertEqual(resp.status_code, 200)
        csp = resp.headers.get("Content-Security-Policy", "")
        self.assertIn("script-src-attr 'none'", csp)
        self.assertNotIn("script-src-attr 'unsafe-inline'", csp)

    def test_js_syntax_valid_via_node(self):
        r_sm = subprocess.run(["node", "--check", str(ROOT / "frontend" / "simple-mode" / "simple-mode.js")], capture_output=True, text=True)
        self.assertEqual(r_sm.returncode, 0, f"simple-mode.js syntax error: {r_sm.stderr}")

        html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
        scripts = [s for s in re.findall(r"<script(?:\s+[^>]*)?>(.*?)</script>", html, flags=re.S) if s.strip()]
        self.assertGreaterEqual(len(scripts), 2)
        for i, code in enumerate(scripts, 1):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
                tf.write(code)
                p = tf.name
            try:
                r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"index.html script block {i} syntax error: {r.stderr}")
            finally:
                os.unlink(p)


if __name__ == "__main__":
    unittest.main()
