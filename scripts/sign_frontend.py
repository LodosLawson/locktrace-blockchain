#!/usr/bin/env python3
"""
LockTrace Official Frontend Checksum & ECDSA Release Signer
====================================================================
Generates canonical SHA-256 checksums, IPFS CIDv1 content identifiers,
and SECP256k1 ECDSA release signatures for `frontend/index.html` and `frontend/sw.js`.

Usage:
  Sign new release (requires ~/.locktrace/release_signing_key.json):
      python scripts/sign_frontend.py --version <Config.PROTOCOL_VERSION>

  Verify existing local frontend integrity (public-key only, zero secrets needed):
      python scripts/sign_frontend.py --verify-only
"""

import argparse
import base64
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from config import Config
from core.uiv2_integrity import sign_release as sign_uiv2, verify_release
from core.wallet import Wallet, verify_signature, public_key_to_address

RELEASE_AUTHORITY_ADDRESS = "BCT885bc383a03ebed0aa11cedfbfac0d52be3d4080"
RELEASE_AUTHORITY_PUBKEY = (
    "5e3686d4e64119cc049dd966e57150a04db4160a335610c8740748ba618c0023"
    "21a5882ed90bfd5597bc144a7c4926369aec9b89070d3d337819d6626c67a150"
)


def canonical_file_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        raw = f.read()
    return raw.replace(b"\r\n", b"\n")


def compute_ipfs_cid_v1(sha256_hex: str) -> str:
    """Computes RFC-compliant IPFS CIDv1 (multibase base32 lowercase, raw codec 0x55, sha2-256 0x12 0x20)."""
    digest = bytes.fromhex(sha256_hex)
    cid_bytes = b"\x01\x55\x12\x20" + digest
    b32 = base64.b32encode(cid_bytes).decode("ascii").lower().rstrip("=")
    return f"b{b32}"


def verify_local_frontend() -> bool:
    index_path = os.path.join(ROOT_DIR, "frontend", "index.html")
    sw_path = os.path.join(ROOT_DIR, "frontend", "sw.js")
    manifest_path = os.path.join(ROOT_DIR, "frontend", "integrity.json")

    if not os.path.exists(index_path) or not os.path.exists(manifest_path):
        print("[!] WARNING: Frontend or integrity.json file not found!")
        return False

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    actual_index_sha = hashlib.sha256(canonical_file_bytes(index_path)).hexdigest()
    actual_sw_sha = hashlib.sha256(canonical_file_bytes(sw_path)).hexdigest() if os.path.exists(sw_path) else ""

    pub = manifest.get("authority_public_key", "")
    sig = manifest.get("signature", "")
    ver = manifest.get("version", "")
    expected_index_sha = manifest.get("index_html_sha256") or manifest.get("index_sha256", "")
    expected_sw_sha = manifest.get("sw_js_sha256") or manifest.get("sw_sha256", "")
    expected_cid = manifest.get("ipfs_cid_v1", "")

    if pub.strip().lower() != RELEASE_AUTHORITY_PUBKEY.lower() or public_key_to_address(pub) != RELEASE_AUTHORITY_ADDRESS:
        print("[!] WARNING: Invalid Release Authority public key in integrity.json!")
        return False

    canonical_msg = f"LOCKTRACE_FRONTEND_RELEASE:{ver}:{expected_index_sha}:{expected_sw_sha}:{expected_cid}"
    if not verify_signature(RELEASE_AUTHORITY_PUBKEY, canonical_msg, sig):
        print("[!] WARNING: Invalid ECDSA release signature! integrity.json may have been tampered with.")
        return False

    if actual_index_sha != expected_index_sha:
        print("[!] WARNING: Frontend index.html has been modified or tampered with! Refusing to verify.")
        print(f"   Expected SHA-256 : {expected_index_sha}")
        print(f"   Actual SHA-256   : {actual_index_sha}")
        return False

    if expected_sw_sha and actual_sw_sha != expected_sw_sha:
        print("[!] WARNING: Service Worker (sw.js) is missing, modified, or tampered with! Refusing to verify.")
        return False

    # v2.27.1: Also verify official node_integrity.json & node_runner.py when published
    node_manifest_path = os.path.join(ROOT_DIR, "frontend", "node_integrity.json")
    node_runner_path = os.path.join(ROOT_DIR, "node_runner.py")
    if os.path.exists(node_manifest_path):
        with open(node_manifest_path, "r", encoding="utf-8") as nf:
            nm = json.load(nf)
        n_pub = str(nm.get("authority_public_key", "")).strip()
        n_sig = str(nm.get("signature", "")).strip()
        n_ver = str(nm.get("version", "")).strip()
        n_exp_sha = str(nm.get("node_runner_sha256", "")).strip().lower()
        if n_pub.lower() != RELEASE_AUTHORITY_PUBKEY.lower() or public_key_to_address(n_pub) != RELEASE_AUTHORITY_ADDRESS:
            print("[!] WARNING: Invalid Release Authority public key in node_integrity.json!")
            return False
        if not verify_signature(RELEASE_AUTHORITY_PUBKEY, f"LOCKTRACE_NODE_RELEASE:{n_ver}:{n_exp_sha}", n_sig):
            print("[!] WARNING: Invalid ECDSA signature in node_integrity.json!")
            return False
        if not os.path.exists(node_runner_path):
            print("[!] WARNING: node_runner.py not found!")
            return False
        actual_node_sha = hashlib.sha256(canonical_file_bytes(node_runner_path)).hexdigest()
        if actual_node_sha != n_exp_sha:
            print("[!] WARNING: node_runner.py SHA-256 does not match node_integrity.json!")
            return False

    if not verify_release(ROOT_DIR, ver, RELEASE_AUTHORITY_PUBKEY):
        print("[!] WARNING: UI v2 release verification failed!")
        return False
    print("[VERIFIED] LockTrace Frontend & Node SHA-256 Checksum & ECDSA Signature Valid!")
    print(f"   Version          : v{ver}")
    print(f"   index.html SHA256: {actual_index_sha}")
    print(f"   IPFS CIDv1       : ipfs://{expected_cid}")
    print(f"   Release Authority: {RELEASE_AUTHORITY_ADDRESS}")
    return True


def sign_release(version: str, key_file: str):
    if not os.path.exists(key_file):
        raise FileNotFoundError(
            f"Release signing key not found at {key_file}. Only official release authority can sign builds."
        )

    with open(key_file, "r", encoding="utf-8") as f:
        key_data = json.load(f)

    signer = Wallet(private_key_hex=key_data["private_key"])
    if signer.get_public_key_hex() != RELEASE_AUTHORITY_PUBKEY or signer.address != RELEASE_AUTHORITY_ADDRESS:
        raise ValueError("Signing key does not match hardcoded RELEASE_AUTHORITY_PUBKEY!")

    index_path = os.path.join(ROOT_DIR, "frontend", "index.html")
    template_path = os.path.join(ROOT_DIR, "templates", "index.html")
    sw_path = os.path.join(ROOT_DIR, "frontend", "sw.js")
    manifest_path = os.path.join(ROOT_DIR, "frontend", "integrity.json")

    # Normalize frontend/index.html & sync templates/index.html to exact LF canonical bytes
    index_bytes = canonical_file_bytes(index_path)
    with open(index_path, "wb") as f:
        f.write(index_bytes)
    os.makedirs(os.path.dirname(template_path), exist_ok=True)
    with open(template_path, "wb") as f:
        f.write(index_bytes)

    sw_bytes = b""
    if os.path.exists(sw_path):
        sw_bytes = canonical_file_bytes(sw_path)
        with open(sw_path, "wb") as f:
            f.write(sw_bytes)
        template_sw_path = os.path.join(ROOT_DIR, "templates", "sw.js")
        with open(template_sw_path, "wb") as f:
            f.write(sw_bytes)

    # Sync frontend/manifest.json to templates/manifest.json
    manifest_pwa_path = os.path.join(ROOT_DIR, "frontend", "manifest.json")
    template_manifest_pwa = os.path.join(ROOT_DIR, "templates", "manifest.json")
    if os.path.exists(manifest_pwa_path):
        with open(manifest_pwa_path, "rb") as f:
            pwa_bytes = f.read()
        os.makedirs(os.path.dirname(template_manifest_pwa), exist_ok=True)
        with open(template_manifest_pwa, "wb") as f:
            f.write(pwa_bytes)

    # Sync frontend/simple-mode/* to templates/simple-mode/*
    simple_dir = os.path.join(ROOT_DIR, "frontend", "simple-mode")
    template_simple_dir = os.path.join(ROOT_DIR, "templates", "simple-mode")
    if os.path.isdir(simple_dir):
        os.makedirs(template_simple_dir, exist_ok=True)
        for fname in os.listdir(simple_dir):
            src_f = os.path.join(simple_dir, fname)
            dst_f = os.path.join(template_simple_dir, fname)
            if os.path.isfile(src_f):
                s_bytes = canonical_file_bytes(src_f)
                with open(src_f, "wb") as f:
                    f.write(s_bytes)
                with open(dst_f, "wb") as f:
                    f.write(s_bytes)

    index_sha256 = hashlib.sha256(index_bytes).hexdigest()
    sw_sha256 = hashlib.sha256(sw_bytes).hexdigest() if sw_bytes else ""
    ipfs_cid = compute_ipfs_cid_v1(index_sha256)

    canonical_payload = f"LOCKTRACE_FRONTEND_RELEASE:{version}:{index_sha256}:{sw_sha256}:{ipfs_cid}"
    signature = signer.sign(canonical_payload)

    if not verify_signature(RELEASE_AUTHORITY_PUBKEY, canonical_payload, signature):
        raise RuntimeError("Frontend manifest self-verification failed!")

    manifest = {
        "version": version,
        "released_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "authority_address": RELEASE_AUTHORITY_ADDRESS,
        "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
        "index_html_sha256": index_sha256,
        "index_sha256": index_sha256,
        "sw_js_sha256": sw_sha256,
        "sw_sha256": sw_sha256,
        "ipfs_cid_v1": ipfs_cid,
        "canonical_payload": canonical_payload,
        "signature": signature,
    }

    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    with open(manifest_path, "wb") as f:
        f.write(manifest_bytes)
    template_manifest_path = os.path.join(ROOT_DIR, "templates", "integrity.json")
    os.makedirs(os.path.dirname(template_manifest_path), exist_ok=True)
    with open(template_manifest_path, "wb") as f:
        f.write(manifest_bytes)

    # v2.27.0: Also sign official node_runner.py SHA-256 manifest (node_integrity.json) with Release Authority key
    node_runner_path = os.path.join(ROOT_DIR, "node_runner.py")
    node_sha256 = ""
    if os.path.exists(node_runner_path):
        node_bytes = canonical_file_bytes(node_runner_path)
        # Ensure node_runner.py is persisted with canonical LF line endings so VPS SHA-256 matches exactly
        with open(node_runner_path, "wb") as nf_out:
            nf_out.write(node_bytes)
        node_sha256 = hashlib.sha256(node_bytes).hexdigest()
        node_payload = f"LOCKTRACE_NODE_RELEASE:{version}:{node_sha256}"
        node_sig = signer.sign(node_payload)
        if not verify_signature(RELEASE_AUTHORITY_PUBKEY, node_payload, node_sig):
            raise RuntimeError("Node manifest self-verification failed!")
        node_manifest = {
            "version": version,
            "released_at": manifest["released_at"],
            "authority_address": RELEASE_AUTHORITY_ADDRESS,
            "authority_public_key": RELEASE_AUTHORITY_PUBKEY,
            "node_runner_sha256": node_sha256,
            "canonical_payload": node_payload,
            "signature": node_sig,
        }
        node_manifest_bytes = (json.dumps(node_manifest, indent=2) + "\n").encode("utf-8")
        for out_p in (
            os.path.join(ROOT_DIR, "frontend", "node_integrity.json"),
            os.path.join(ROOT_DIR, "templates", "node_integrity.json"),
        ):
            with open(out_p, "wb") as f:
                f.write(node_manifest_bytes)

    sign_uiv2(ROOT_DIR, version, signer)
    print("=" * 72)
    print(f" LOCKTRACE FRONTEND v{version} SIGNED & SEALED SUCCESSFULLY")
    print("=" * 72)
    print(f" index.html SHA-256 : {index_sha256}")
    print(f" sw.js SHA-256      : {sw_sha256}")
    if node_sha256:
        print(f" node_runner SHA-256: {node_sha256}")
    print(f" IPFS CIDv1         : ipfs://{ipfs_cid}")
    print(f" Authority Address  : {RELEASE_AUTHORITY_ADDRESS}")
    print(f" ECDSA Signature    : {signature[:32]}...{signature[-16:]}")
    print("=" * 72)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LockTrace Frontend SHA-256 & ECDSA Release Signer")
    parser.add_argument("--version", default=Config.PROTOCOL_VERSION, help="Frontend release version string")
    parser.add_argument(
        "--key-file",
        default=os.path.expanduser("~/.locktrace/release_signing_key.json"),
        help="Path to Release Authority private key JSON",
    )
    parser.add_argument("--verify-only", "--verify", dest="verify_only", action="store_true", help="Verify local frontend without signing")
    args = parser.parse_args()

    if args.verify_only:
        sys.exit(0 if verify_local_frontend() else 1)
    else:
        sign_release(args.version, args.key_file)

