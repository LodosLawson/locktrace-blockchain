#!/usr/bin/env python3
"""
LockTrace Full Version & Live Mainnet Backup Generator
Creates a full local archive (Git Repo Bundle + Source Zip + Live Mainnet SQLite Snapshots)
with SHA-256 integrity verification.
"""

import os
import sys
import zipfile
import subprocess
import hashlib
from datetime import datetime

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, WORKSPACE)

try:
    from config import Config
    VERSION = f"v{getattr(Config, 'PROTOCOL_VERSION', '2.36.0')}"
except Exception:
    VERSION = "v2.36.0"

STAMP = datetime.now().strftime("%Y-%m-%d_%H%M%S")
BACKUP_ROOT = os.path.join(os.path.dirname(WORKSPACE), "BlockChainT_Backups", f"{VERSION}_{STAMP}")

VPS_HOST = os.environ.get("LOCKTRACE_SSH_HOST", "ubuntu@129.151.205.219")
VPS_KEY = os.environ.get("LOCKTRACE_SSH_KEY", os.path.join(WORKSPACE, ".keys", "vps.key"))

KNOWN_HOSTS = os.environ.get("LOCKTRACE_KNOWN_HOSTS", "").strip() or os.path.join(WORKSPACE, ".keys", "known_hosts")


def _ssh_host_opts():
    """Pinned host key verification only (no trust-on-first-use)."""
    return ["-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={KNOWN_HOSTS}"]



def get_sha256(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main():
    os.makedirs(BACKUP_ROOT, exist_ok=True)
    print(f"[*] Target backup directory: {BACKUP_ROOT}")

    git_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=WORKSPACE, text=True).strip()
    git_branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=WORKSPACE, text=True).strip()

    # 1. Create Git Bundle
    bundle_name = f"locktrace_{VERSION}_repo.bundle"
    bundle_path = os.path.join(BACKUP_ROOT, bundle_name)
    print("[*] Creating Git repository bundle...")
    subprocess.run(["git", "bundle", "create", bundle_path, "--all"], cwd=WORKSPACE, check=True)

    # 2. Create full source zip snapshot
    zip_name = f"locktrace_{VERSION}_full_source.zip"
    zip_path = os.path.join(BACKUP_ROOT, zip_name)
    print("[*] Creating source code ZIP snapshot...")
    exclude_dirs = {".git", ".keys", "secrets", "__pycache__", "target", "node_modules", ".venv", "venv", ".idea", ".vscode"}
    exclude_files = {".env", "pwa_bundle.tar.gz"}

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(WORKSPACE):
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith(".git")]
            for f in files:
                fl = f.lower()
                if (
                    fl in exclude_files
                    or fl.startswith(".env.")
                    or fl.endswith((".pyc", ".key", ".pem", ".p12", ".pfx", ".secret"))
                ):
                    continue
                full_path = os.path.join(root, f)
                arcname = os.path.relpath(full_path, WORKSPACE)
                zf.write(full_path, arcname)

    # 3. Live Mainnet SQLite Hot Backup (safe SQLite .backup() over SSH + SCP)
    db_artifacts = []
    if os.path.exists(VPS_KEY):
        print("[*] Taking safe hot SQLite snapshots from live mainnet VPS...")
        remote_py = (
            "import os, sqlite3, tempfile\n"
            "tmp_dir = tempfile.mkdtemp(prefix='lt_backup_')\n"
            "os.chmod(tmp_dir, 0o700)\n"
            "print('TMPDIR', tmp_dir)\n"
            "for src, name in [('data/blockchain.db', 'mainnet_ledger.db'), ('blockchain.db', 'mainnet_bridge.db')]:\n"
            "  if os.path.exists(src):\n"
            "    dst = os.path.join(tmp_dir, name)\n"
            "    s = sqlite3.connect(src); d = sqlite3.connect(dst); s.backup(d); d.close(); s.close(); os.chmod(dst, 0o600); print('OK', dst)\n"
        )
        res = subprocess.run(
            ["ssh", "-i", VPS_KEY, *_ssh_host_opts(), VPS_HOST, "cd /opt/blockchaint && sudo /opt/blockchaint/venv/bin/python3 -"],
            input=remote_py, capture_output=True, text=True, timeout=60
        )
        remote_tmp_dir = ""
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if line.startswith("TMPDIR "):
                    remote_tmp_dir = line.split(" ", 1)[1].strip()
                    break
        if res.returncode == 0 and remote_tmp_dir.startswith("/tmp/lt_backup_"):
            try:
                for fname in ("mainnet_ledger.db", "mainnet_bridge.db"):
                    local_db = os.path.join(BACKUP_ROOT, fname)
                    scp = subprocess.run(
                        ["scp", "-i", VPS_KEY, *_ssh_host_opts(), f"{VPS_HOST}:{remote_tmp_dir}/{fname}", local_db],
                        capture_output=True, text=True, timeout=60
                    )
                    if scp.returncode == 0 and os.path.exists(local_db):
                        db_artifacts.append((fname, local_db))
            finally:
                subprocess.run(
                    ["ssh", "-i", VPS_KEY, *_ssh_host_opts(), VPS_HOST, f"sudo rm -rf {remote_tmp_dir}"],
                    capture_output=True, text=True, timeout=30
                )
        else:
            print(f"[!] Mainnet DB snapshot skipped: {res.stderr.strip()}")

    bundle_size_mb = os.path.getsize(bundle_path) / (1024 * 1024)
    zip_size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    bundle_sha = get_sha256(bundle_path)
    zip_sha = get_sha256(zip_path)

    # 4. Write Manifest
    manifest_path = os.path.join(BACKUP_ROOT, "BACKUP_MANIFEST.txt")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write("LOCKTRACE / BLOCTAG FULL BACKUP MANIFEST\n")
        f.write("============================================\n")
        f.write(f"Version        : {VERSION}\n")
        f.write(f"Created At     : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Git Branch     : {git_branch}\n")
        f.write(f"Git Commit     : {git_commit}\n")
        f.write("GitHub Repo    : https://github.com/LodosLawson/locktrace-blockchain\n")
        f.write("--------------------------------------------\n")
        f.write(f"Git Bundle     : {bundle_name} ({bundle_size_mb:.2f} MB)\n")
        f.write(f"  SHA-256      : {bundle_sha}\n\n")
        f.write(f"Source Zip     : {zip_name} ({zip_size_mb:.2f} MB)\n")
        f.write(f"  SHA-256      : {zip_sha}\n\n")
        for fname, fpath in db_artifacts:
            sz = os.path.getsize(fpath) / (1024 * 1024)
            f.write(f"Mainnet DB     : {fname} ({sz:.2f} MB)\n")
            f.write(f"  SHA-256      : {get_sha256(fpath)}\n\n")

    print("\n[SUCCESS] Full Backup Created Successfully!")
    print(f" Directory  : {BACKUP_ROOT}")
    print(f" Git Bundle : {bundle_name} ({bundle_size_mb:.2f} MB)")
    print(f" Source Zip : {zip_name} ({zip_size_mb:.2f} MB)")
    for fname, fpath in db_artifacts:
        print(f" Mainnet DB : {fname} ({os.path.getsize(fpath) / (1024 * 1024):.2f} MB)")
    print(f" Manifest   : {manifest_path}")


if __name__ == "__main__":
    main()
