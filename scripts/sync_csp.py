#!/usr/bin/env python3
"""
CSP Hash Synchronizer (F-07)
============================
Removes `'unsafe-inline'` and CDN allow-lists from `script-src`. Inline <script> blocks of
frontend/index.html are authorised by SHA-256 hash; inline event-handler attributes are
blocked via `script-src-attr 'none'`.

Run after ANY edit of frontend/index.html (fast_deploy.py does it automatically):
    python scripts/sync_csp.py          # rewrite CSP in nginx / netlify / server.py
    python scripts/sync_csp.py --check  # exit 1 if out of sync
"""
import base64
import hashlib
from html.parser import HTMLParser
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEXES = ["frontend/index.html", "templates/index.html"]
TARGETS = ["deploy/nginx.conf", "deploy/nginx_ssl.conf", "frontend/netlify.toml", "server.py", "node_runner.py"]
EXTERNAL_SCRIPT_HOSTS = ""  # Zero external script CDNs (Tailwind compiled locally to frontend/vendor/tailwind.min.css)


class InlineScriptExtractor(HTMLParser):
    """
    Robust HTML parser to extract inline <script> tags for CSP sha256 hashing.
    Avoids regex-based HTML filtering flagged by CodeQL.
    """
    def __init__(self):
        super().__init__()
        self.hashes = []
        self._in_script = False
        self._current_attrs = {}
        self._current_body = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            self._in_script = True
            self._current_attrs = {k.lower(): v for k, v in attrs}
            self._current_body = []

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._in_script:
            self._in_script = False
            # Exclude external scripts (those with a 'src' attribute)
            if "src" not in self._current_attrs:
                script_type = (self._current_attrs.get("type") or "").strip().lower()
                if script_type in ("", "text/javascript", "module", "application/javascript"):
                    body = "".join(self._current_body)
                    digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
                    self.hashes.append(f"'sha256-{digest}'")
            self._current_attrs = {}
            self._current_body = []

    def handle_data(self, data):
        if self._in_script:
            self._current_body.append(data)


def inline_hashes(path):
    with open(os.path.join(ROOT, path), encoding="utf-8", newline="") as f:
        text = f.read().replace("\r\n", "\n")
    parser = InlineScriptExtractor()
    parser.feed(text)
    return sorted(set(parser.hashes))


def build_directive(hashes):
    ext = f" {EXTERNAL_SCRIPT_HOSTS}" if EXTERNAL_SCRIPT_HOSTS.strip() else ""
    return "script-src 'self' " + " ".join(hashes) + f"{ext}; script-src-attr 'none';"


def sync_simple_mode_sri(check: bool) -> bool:
    """
    Computes canonical LF SHA-256 Subresource Integrity (SRI) hash for frontend/simple-mode/simple-mode.js
    and pins `integrity="sha256-..." crossorigin="anonymous"` in both index.html files so that
    simple-mode.js is transitively sealed on-chain via the signed index.html manifest.
    Returns True if stale (out of sync).
    """
    sm_path = os.path.join(ROOT, "frontend", "simple-mode", "simple-mode.js")
    if not os.path.exists(sm_path):
        return False
    with open(sm_path, "rb") as f:
        raw_bytes = f.read()
    lf_bytes = raw_bytes.replace(b"\r\n", b"\n")
    if not check and raw_bytes != lf_bytes:
        with open(sm_path, "wb") as f:
            f.write(lf_bytes)
    sri_val = "sha256-" + base64.b64encode(hashlib.sha256(lf_bytes).digest()).decode("ascii")
    tag_re = re.compile(r'<script\s+src="(/simple-mode/simple-mode\.js[^"]*)"[^>]*></script>')
    stale = False
    for rel in INDEXES:
        idx_path = os.path.join(ROOT, rel)
        with open(idx_path, encoding="utf-8", newline="") as f:
            raw_html = f.read()
        new_html, n = tag_re.subn(
            lambda m: f'<script src="{m.group(1)}" integrity="{sri_val}" crossorigin="anonymous" defer></script>',
            raw_html,
        )
        if n == 0:
            continue
        if new_html != raw_html:
            stale = True
            if not check:
                with open(idx_path, "w", encoding="utf-8", newline="") as f:
                    f.write(new_html)
                print(f"[+] pinned simple-mode.js SRI ({sri_val[:20]}...) in {rel}")
            else:
                print(f"[!] simple-mode.js SRI out of sync in {rel}")
    return stale


def sync_tailwind_css_sri(check: bool) -> bool:
    """
    Computes canonical LF SHA-256 Subresource Integrity (SRI) hash for frontend/vendor/tailwind.min.css
    and pins `integrity="sha256-..." crossorigin="anonymous"` in both index.html files.
    """
    tw_path = os.path.join(ROOT, "frontend", "vendor", "tailwind.min.css")
    if not os.path.exists(tw_path):
        return False
    with open(tw_path, "rb") as f:
        raw_bytes = f.read()
    lf_bytes = raw_bytes.replace(b"\r\n", b"\n")
    if not check and raw_bytes != lf_bytes:
        with open(tw_path, "wb") as f:
            f.write(lf_bytes)
    sri_val = "sha256-" + base64.b64encode(hashlib.sha256(lf_bytes).digest()).decode("ascii")
    tag_re = re.compile(r'<link\s+rel="stylesheet"\s+href="(/vendor/tailwind\.min\.css[^"]*)"[^>]*/?>')
    stale = False
    for rel in INDEXES:
        idx_path = os.path.join(ROOT, rel)
        with open(idx_path, encoding="utf-8", newline="") as f:
            raw_html = f.read()
        new_html, n = tag_re.subn(
            lambda m: f'<link rel="stylesheet" href="{m.group(1)}" integrity="{sri_val}" crossorigin="anonymous" />',
            raw_html,
        )
        if n == 0:
            continue
        if new_html != raw_html:
            stale = True
            if not check:
                with open(idx_path, "w", encoding="utf-8", newline="") as f:
                    f.write(new_html)
                print(f"[+] pinned tailwind.min.css SRI ({sri_val[:20]}...) in {rel}")
            else:
                print(f"[!] tailwind.min.css SRI out of sync in {rel}")
    return stale


def sync_simple_mode_css_sri(check: bool) -> bool:
    """
    Computes canonical LF SHA-256 Subresource Integrity (SRI) hash for frontend/simple-mode/simple-mode.css
    and pins `integrity="sha256-..." crossorigin="anonymous"` in both index.html files.
    """
    css_path = os.path.join(ROOT, "frontend", "simple-mode", "simple-mode.css")
    if not os.path.exists(css_path):
        return False
    with open(css_path, "rb") as f:
        raw_bytes = f.read()
    lf_bytes = raw_bytes.replace(b"\r\n", b"\n")
    if not check and raw_bytes != lf_bytes:
        with open(css_path, "wb") as f:
            f.write(lf_bytes)
    sri_val = "sha256-" + base64.b64encode(hashlib.sha256(lf_bytes).digest()).decode("ascii")
    tag_re = re.compile(r'<link\s+rel="stylesheet"\s+href="(/simple-mode/simple-mode\.css[^"]*)"[^>]*/?>')
    stale = False
    for rel in INDEXES:
        idx_path = os.path.join(ROOT, rel)
        with open(idx_path, encoding="utf-8", newline="") as f:
            raw_html = f.read()
        new_html, n = tag_re.subn(
            lambda m: f'<link rel="stylesheet" href="{m.group(1)}" integrity="{sri_val}" crossorigin="anonymous" />',
            raw_html,
        )
        if n == 0:
            continue
        if new_html != raw_html:
            stale = True
            if not check:
                with open(idx_path, "w", encoding="utf-8", newline="") as f:
                    f.write(new_html)
                print(f"[+] pinned simple-mode.css SRI ({sri_val[:20]}...) in {rel}")
            else:
                print(f"[!] simple-mode.css SRI out of sync in {rel}")
    return stale


def sync_release_notes_sri(check: bool) -> bool:
    """Pin the same release archive and styles in both signed app shells."""
    stale = False
    for ext in ("js", "css"):
        name = f"vendor/locktrace-notes.{ext}"
        asset_path = os.path.join(ROOT, "frontend", name)
        with open(asset_path, "rb") as f:
            raw_bytes = f.read()
        lf_bytes = raw_bytes.replace(b"\r\n", b"\n")
        if not check and raw_bytes != lf_bytes:
            with open(asset_path, "wb") as f:
                f.write(lf_bytes)
        digest = base64.b64encode(hashlib.sha256(lf_bytes).digest()).decode("ascii")
        pattern = re.compile(r'((?:src|href)="/' + re.escape(name) + r'\?v=\d+" integrity="sha256-)[^"]+')
        for rel in [*INDEXES, "uiv2/index.html"]:
            path = os.path.join(ROOT, rel)
            with open(path, encoding="utf-8", newline="") as src:
                html = src.read()
            pinned, count = pattern.subn(lambda m: m[1] + digest, html)
            if count != 1:
                raise ValueError(f"Expected one integrity pin for {name} in {rel}")
            if pinned != html:
                stale = True
                if check:
                    print(f"[!] {name} SRI out of sync in {rel}")
                else:
                    with open(path, "w", encoding="utf-8", newline="") as dst:
                        dst.write(pinned)
    return stale


def main():
    check = "--check" in sys.argv
    s1 = sync_simple_mode_sri(check)
    s2 = sync_tailwind_css_sri(check)
    s3 = sync_simple_mode_css_sri(check)
    s4 = sync_release_notes_sri(check)
    sri_stale = s1 or s2 or s3 or s4
    hs = [inline_hashes(p) for p in INDEXES]
    if hs[0] != hs[1]:
        print("[!] frontend/index.html and templates/index.html inline scripts differ")
        return 1
    directive = build_directive(hs[0])
    stale = sri_stale
    for rel in TARGETS:
        path = os.path.join(ROOT, rel)
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        s = raw.replace(" script-src-attr 'unsafe-inline';", "").replace(" script-src-attr 'none';", "")
        new, n = re.subn(r"script-src\s[^;\"]*;", lambda _m: directive, s)
        if n == 0:
            print(f"[!] no script-src found in {rel}")
            return 1
        if new != raw:
            stale = True
            if not check:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
                print(f"[+] updated {rel} ({n} policy block(s))")
            else:
                print(f"[!] out of sync: {rel}")
    if check:
        return 1 if stale else 0
    print(f"[SUCCESS] {len(hs[0])} inline script hash(es) + simple-mode.js SRI pinned; unsafe-inline removed from script-src.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

