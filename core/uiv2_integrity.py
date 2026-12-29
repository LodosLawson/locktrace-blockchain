"""Signed release inventory for the UI v2 shell and its local dependencies."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path

from core.wallet import verify_signature

FILES = (
    "uiv2/index.html", "uiv2/sw.js", "uiv2/manifest.json",
    "uiv2/css/v2-app.css", "uiv2/css/v2-tokens.css",
    "uiv2/js/intro.js", "uiv2/js/qr.js", "uiv2/js/api.js", "uiv2/js/app.js", "uiv2/js/pages-core.js",
    "uiv2/js/pages-profile.js", "uiv2/js/pages-pro.js", "uiv2/js/photos.js", "uiv2/js/pages-home.js",
    "frontend/vendor/locktrace-notes.js", "frontend/vendor/locktrace-notes.css",
    "frontend/vendor/ethers.umd.min.js", "frontend/vendor/html5-qrcode.min.js",
    "frontend/vendor/metamask-sdk.js",
)
MANIFEST = "uiv2/integrity.json"


def inventory(root, version):
    files = {name: hashlib.sha256((Path(root) / name).read_bytes().replace(
        b"\r\n", b"\n")).hexdigest() for name in FILES}
    return {"version": version, "files": files}


def payload(data):
    return "LOCKTRACE_UIV2_RELEASE:" + json.dumps(data, sort_keys=True, separators=(",", ":"))


def sign_release(root, version, signer):
    if verify_release(root, version, signer.get_public_key_hex()):
        return
    data = inventory(root, version)
    data["signature"] = signer.sign(payload(data))
    (Path(root) / MANIFEST).write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    if not verify_release(root, version, signer.get_public_key_hex()):
        raise ValueError("UI v2 self-verification failed")


def verify_release(root, version, public_key):
    try:
        data = json.loads((Path(root) / MANIFEST).read_text(encoding="utf8"))
        if not isinstance(data, dict):
            return False
        signature = data.pop("signature", None)
        return bool(isinstance(signature, str) and data == inventory(root, version)
                    and verify_signature(public_key, payload(data), signature))
    except (OSError, ValueError, TypeError):
        return False


@lru_cache(maxsize=2)
def _verified(root, version, public_key, revision):
    return verify_release(root, version, public_key)


def release_status(root, version, public_key):
    try:
        stats = ((Path(root) / name).stat() for name in (*FILES, MANIFEST))
        revision = tuple((s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns) for s in stats)
        return _verified(root, version, public_key, revision)
    except OSError:
        return False
