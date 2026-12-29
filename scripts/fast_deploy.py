# -*- coding: utf-8 -*-
import os
import subprocess
import sys
import tarfile

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_KEY = os.path.join(WORKSPACE_DIR, ".keys", "vps.key")

SSH_KEY = os.environ.get("LOCKTRACE_SSH_KEY") or WORKSPACE_KEY

VPS_HOST = os.environ.get("LOCKTRACE_SSH_HOST") or "ubuntu@129.151.205.219"
RELEASE_KEY_FILE = os.environ.get(
    "LOCKTRACE_RELEASE_KEY_FILE",
    os.path.join(os.path.expanduser("~"), ".locktrace", "release_signing_key.json"),
)

def run_cmd(cmd_list, timeout=120):
    print(f"[*] Running: {' '.join(cmd_list[:6])}...")
    sys.stdout.flush()
    res = subprocess.run(cmd_list, timeout=timeout)
    return res.returncode == 0

def sync_local_templates():
    pairs = [
        ("frontend/index.html", "templates/index.html"),
        ("frontend/sw.js", "templates/sw.js"),
        ("frontend/manifest.json", "templates/manifest.json"),
    ]
    if os.path.isdir("frontend/simple-mode"):
        os.makedirs("templates/simple-mode", exist_ok=True)
        for fname in os.listdir("frontend/simple-mode"):
            src = os.path.join("frontend/simple-mode", fname)
            dst = os.path.join("templates/simple-mode", fname)
            if os.path.isfile(src):
                pairs.append((src, dst))
    for src, dst in pairs:
        if os.path.exists(src):
            with open(src, "rb") as f:
                data = f.read().replace(b"\r\n", b"\n")
            with open(src, "wb") as f:
                f.write(data)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(data)

def main():
    sync_local_templates()
    # F-07: keep CSP script hashes in lock-step with the inline scripts being shipped
    if subprocess.run([sys.executable, "scripts/sync_csp.py"]).returncode != 0:
        print("[!] CSP hash sync failed")
        sys.exit(1)

    # Phase 2 Security (#3): Offline local release signing ONLY (zero release signing key on VPS)
    ver_proc = subprocess.run(
        [sys.executable, "-c", "import config; print(config.Config.PROTOCOL_VERSION)"],
        capture_output=True, text=True, check=True,
    )
    protocol_version = ver_proc.stdout.strip()
    if os.path.exists(RELEASE_KEY_FILE):
        print(f"[*] Signing v{protocol_version} manifests locally (offline release authority)...")
        sign_res = subprocess.run(
            [sys.executable, "scripts/sign_frontend.py", "--version", protocol_version, "--key-file", RELEASE_KEY_FILE]
        )
        if sign_res.returncode != 0:
            print("[!] Local offline signing failed!")
            sys.exit(1)
    else:
        print(f"[*] Local release key not present ({RELEASE_KEY_FILE}); verifying pre-signed manifests...")
        ver_res = subprocess.run([sys.executable, "scripts/sign_frontend.py", "--verify"])
        if ver_res.returncode != 0:
            print("[!] Pre-signed manifest verification failed! Provide LOCKTRACE_RELEASE_KEY_FILE to sign locally.")
            sys.exit(1)

    tar_path = "pwa_bundle.tar.gz"
    try:
        _run_deploy_with_tarball(tar_path, protocol_version)
    finally:
        if os.path.exists(tar_path):
            try:
                os.unlink(tar_path)
            except Exception:
                pass


def _run_deploy_with_tarball(tar_path: str, protocol_version: str):
    print("[*] Creating compressed tarball...")
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add("frontend/index.html", arcname="frontend/index.html")
        tar.add("frontend/sw.js", arcname="frontend/sw.js")
        if os.path.exists("frontend/manifest.json"):
            tar.add("frontend/manifest.json", arcname="frontend/manifest.json")
        if os.path.exists("wsgi.py"):
            tar.add("wsgi.py", arcname="wsgi.py")
        if os.path.exists("scripts/wbct_market_maker.py"):
            tar.add("scripts/wbct_market_maker.py", arcname="scripts/wbct_market_maker.py")
        if os.path.exists("frontend/integrity.json"):
            tar.add("frontend/integrity.json", arcname="frontend/integrity.json")
        if os.path.exists("frontend/node_integrity.json"):
            tar.add("frontend/node_integrity.json", arcname="frontend/node_integrity.json")
        tar.add("frontend/icons", arcname="frontend/icons")
        if os.path.isdir("frontend/avatars"):
            tar.add("frontend/avatars", arcname="frontend/avatars")
        tar.add("frontend/vendor", arcname="frontend/vendor")
        if os.path.isdir("frontend/simple-mode"):
            tar.add("frontend/simple-mode", arcname="frontend/simple-mode")
        if os.path.isdir("uiv2"):
            tar.add("uiv2", arcname="uiv2")
        if os.path.exists("frontend/favicon.ico"):
            tar.add("frontend/favicon.ico", arcname="frontend/favicon.ico")
        tar.add("templates/index.html", arcname="templates/index.html")
        tar.add("templates/sw.js", arcname="templates/sw.js")
        if os.path.exists("templates/integrity.json"):
            tar.add("templates/integrity.json", arcname="templates/integrity.json")
        if os.path.exists("templates/node_integrity.json"):
            tar.add("templates/node_integrity.json", arcname="templates/node_integrity.json")
        if os.path.isdir("templates/simple-mode"):
            tar.add("templates/simple-mode", arcname="templates/simple-mode")
        tar.add("core", arcname="core")
        tar.add("docs", arcname="docs")
        tar.add("server.py", arcname="server.py")
        tar.add("node_runner.py", arcname="node_runner.py")
        tar.add("README.md", arcname="README.md")
        tar.add("requirements.txt", arcname="requirements.txt")
        tar.add("config.py", arcname="config.py")
        tar.add("deploy", arcname="deploy")
        tar.add("scripts/sign_frontend.py", arcname="scripts/sign_frontend.py")
        if os.path.isdir("crates"):
            def crates_filter(tarinfo):
                p = tarinfo.name.replace("\\", "/")
                if "/target" in p or p.endswith("/target") or p == "crates/target":
                    return None
                return tarinfo
            tar.add("crates", arcname="crates", filter=crates_filter)

    bundle_mb = round(os.path.getsize(tar_path) / (1024 * 1024), 2)
    print(f"[+] Bundle ready: {bundle_mb} MB (optimized)")

    print("[*] Uploading bundle in single SCP stream...")
    remote_stage = f"/tmp/locktrace_deploy_{os.getpid()}"
    # Y9 Hardening: enforce StrictHostKeyChecking=yes using LOCKTRACE_KNOWN_HOSTS or ~/.ssh/known_hosts (fail-closed in CI)
    known_hosts_file = os.environ.get("LOCKTRACE_KNOWN_HOSTS", "").strip()
    if not known_hosts_file:
        repo_kh = os.path.join(WORKSPACE_DIR, ".keys", "known_hosts") if "WORKSPACE_DIR" in globals() else os.path.join(".keys", "known_hosts")
        default_kh = os.path.expanduser("~/.ssh/known_hosts")
        if os.path.exists(repo_kh):
            known_hosts_file = repo_kh
        elif os.path.exists(default_kh):
            known_hosts_file = default_kh
    if known_hosts_file and os.path.exists(known_hosts_file):
        ssh_host_opts = ["-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={known_hosts_file}"]
    elif os.environ.get("CI", "").lower() in ("1", "true"):
        print("[!] Refusing to deploy in CI without LOCKTRACE_KNOWN_HOSTS (StrictHostKeyChecking=yes required).")
        sys.exit(1)
    else:
        print("[!] No known_hosts file found (~/.ssh/known_hosts or LOCKTRACE_KNOWN_HOSTS). Run ssh-keyscan first to pin the VPS host key.")
        sys.exit(1)
    subprocess.run(
        ["ssh", "-i", SSH_KEY] + ssh_host_opts + ["-o", "BatchMode=yes", "-o", "ConnectTimeout=30",
         VPS_HOST, f"rm -rf {remote_stage} && mkdir -p -m 700 {remote_stage}"],
        check=True, timeout=30
    )
    scp_cmd = [
        "scp", "-i", SSH_KEY,
        *ssh_host_opts,
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=30",
        tar_path, f"{VPS_HOST}:{remote_stage}/pwa_bundle.tar.gz"
    ]
    if not run_cmd(scp_cmd, timeout=180):
        print("[!] SCP bundle failed")
        sys.exit(1)

    print("[*] Installing, signing frontend, sealing on-chain, and restarting services...")
    remote_script = f"""
set -euo pipefail
STAGE_DIR="{remote_stage}"
trap 'rm -rf "$STAGE_DIR"' EXIT
tar -xzf "$STAGE_DIR/pwa_bundle.tar.gz" -C "$STAGE_DIR/"
sudo cp -r "$STAGE_DIR/core/"* /opt/blockchaint/core/
sudo mkdir -p /opt/blockchaint/docs /var/www/locktrace/docs /opt/blockchaint/frontend/docs
sudo cp -r "$STAGE_DIR/docs/"* /opt/blockchaint/docs/
sudo cp -r "$STAGE_DIR/docs/"* /var/www/locktrace/docs/
sudo cp -r "$STAGE_DIR/docs/"* /opt/blockchaint/frontend/docs/
sudo cp "$STAGE_DIR/docs/LockTrace_Whitepaper.pdf" /opt/blockchaint/LockTrace_Whitepaper.pdf || true
sudo cp "$STAGE_DIR/docs/LockTrace_Whitepaper.pdf" /var/www/locktrace/LockTrace_Whitepaper.pdf || true
sudo cp "$STAGE_DIR/docs/LockTrace_Whitepaper.pdf" /opt/blockchaint/frontend/LockTrace_Whitepaper.pdf || true
sudo cp "$STAGE_DIR/server.py" /opt/blockchaint/server.py
if [ -d "$STAGE_DIR/crates" ]; then
    sudo mkdir -p /opt/blockchaint/crates
    sudo cp -r "$STAGE_DIR/crates/"* /opt/blockchaint/crates/
fi
if [ -d "$STAGE_DIR/uiv2" ]; then
    sudo rm -rf /opt/blockchaint/uiv2
    sudo mkdir -p /opt/blockchaint/uiv2
    sudo cp -r "$STAGE_DIR/uiv2/"* /opt/blockchaint/uiv2/
    sudo chown -R root:root /opt/blockchaint/uiv2
    sudo chmod -R a+rX,go-w /opt/blockchaint/uiv2
fi
sudo cp "$STAGE_DIR/node_runner.py" /opt/blockchaint/node_runner.py
sudo cp "$STAGE_DIR/README.md" /opt/blockchaint/README.md
sudo cp "$STAGE_DIR/requirements.txt" /opt/blockchaint/requirements.txt
sudo cp "$STAGE_DIR/config.py" /opt/blockchaint/config.py
if [ -f "$STAGE_DIR/wsgi.py" ]; then
    sudo install -m 644 "$STAGE_DIR/wsgi.py" /opt/blockchaint/wsgi.py
fi
if [ -f "$STAGE_DIR/scripts/wbct_market_maker.py" ]; then
    sudo install -m 644 "$STAGE_DIR/scripts/wbct_market_maker.py" /opt/blockchaint/scripts/wbct_market_maker.py
fi
sudo install -m 644 "$STAGE_DIR/frontend/index.html" /opt/blockchaint/frontend/index.html
sudo install -m 644 "$STAGE_DIR/frontend/sw.js" /opt/blockchaint/frontend/sw.js
sudo install -m 644 "$STAGE_DIR/templates/index.html" /opt/blockchaint/templates/index.html
sudo install -m 644 "$STAGE_DIR/templates/sw.js" /opt/blockchaint/templates/sw.js
if [ -f "$STAGE_DIR/frontend/manifest.json" ]; then
    sudo install -m 644 "$STAGE_DIR/frontend/manifest.json" /opt/blockchaint/frontend/manifest.json
    sudo install -m 644 "$STAGE_DIR/frontend/manifest.json" /opt/blockchaint/templates/manifest.json
fi
sudo cp "$STAGE_DIR/scripts/sign_frontend.py" /opt/blockchaint/scripts/sign_frontend.py
if [ -f "$STAGE_DIR/deploy/nginx_ssl.conf" ]; then
    # O28 Hardening: backup existing nginx config and auto-rollback if nginx -t fails
    sudo cp /etc/nginx/sites-available/blockchaint /etc/nginx/sites-available/blockchaint.bak 2>/dev/null || true
    sudo install -m 644 "$STAGE_DIR/deploy/nginx_ssl.conf" /etc/nginx/sites-available/blockchaint
    if sudo nginx -t; then
        sudo systemctl restart nginx
    else
        echo "[!] nginx -t FAILED! Rolling back previous config..."
        sudo mv /etc/nginx/sites-available/blockchaint.bak /etc/nginx/sites-available/blockchaint 2>/dev/null || true
        exit 1
    fi
fi

# Install updated dependencies (cryptography)
sudo /opt/blockchaint/venv/bin/pip install -q -r /opt/blockchaint/requirements.txt

# 1. Install offline-signed manifests & verify cryptographically on VPS (zero release private key on server)
cd /opt/blockchaint
sudo install -m 644 "$STAGE_DIR/frontend/integrity.json" /opt/blockchaint/frontend/integrity.json
sudo install -m 644 "$STAGE_DIR/frontend/integrity.json" /opt/blockchaint/templates/integrity.json
if [ -f "$STAGE_DIR/frontend/node_integrity.json" ]; then
    sudo install -m 644 "$STAGE_DIR/frontend/node_integrity.json" /opt/blockchaint/frontend/node_integrity.json
    sudo install -m 644 "$STAGE_DIR/frontend/node_integrity.json" /opt/blockchaint/templates/node_integrity.json
fi
# The UI v2 signature covers shared vendor assets as well as the UI v2 directory.
sudo mkdir -p /opt/blockchaint/frontend/vendor
sudo cp -r "$STAGE_DIR/frontend/vendor/"* /opt/blockchaint/frontend/vendor/
sudo /opt/blockchaint/venv/bin/python3 scripts/sign_frontend.py --verify

# 2. Publish to Nginx document root (root:root read-only static assets)
sudo mkdir -p /var/www/locktrace /var/www/locktrace/icons /opt/blockchaint/frontend/icons
sudo cp -r "$STAGE_DIR/frontend/icons/"* /opt/blockchaint/frontend/icons/
sudo cp -r "$STAGE_DIR/frontend/icons/"* /var/www/locktrace/icons/
if [ -d "$STAGE_DIR/frontend/avatars" ]; then
    sudo mkdir -p /opt/blockchaint/frontend/avatars /var/www/locktrace/avatars
    sudo cp -r "$STAGE_DIR/frontend/avatars/"* /opt/blockchaint/frontend/avatars/
    sudo cp -r "$STAGE_DIR/frontend/avatars/"* /var/www/locktrace/avatars/
fi
sudo mkdir -p /var/www/locktrace/vendor
sudo cp -r "$STAGE_DIR/frontend/vendor/"* /var/www/locktrace/vendor/
if [ -d "$STAGE_DIR/frontend/simple-mode" ]; then
    sudo mkdir -p /opt/blockchaint/frontend/simple-mode /opt/blockchaint/templates/simple-mode /var/www/locktrace/simple-mode
    sudo cp -r "$STAGE_DIR/frontend/simple-mode/"* /opt/blockchaint/frontend/simple-mode/
    sudo cp -r "$STAGE_DIR/frontend/simple-mode/"* /opt/blockchaint/templates/simple-mode/
    sudo cp -r "$STAGE_DIR/frontend/simple-mode/"* /var/www/locktrace/simple-mode/
fi
if [ -f "$STAGE_DIR/frontend/favicon.ico" ]; then
    sudo cp "$STAGE_DIR/frontend/favicon.ico" /opt/blockchaint/frontend/favicon.ico
    sudo cp "$STAGE_DIR/frontend/favicon.ico" /var/www/locktrace/favicon.ico
fi
sudo install -m 644 /opt/blockchaint/frontend/index.html /var/www/locktrace/index.html
sudo install -m 644 /opt/blockchaint/frontend/sw.js /var/www/locktrace/sw.js
if [ -f /opt/blockchaint/frontend/manifest.json ]; then
    sudo install -m 644 /opt/blockchaint/frontend/manifest.json /var/www/locktrace/manifest.json
fi
sudo install -m 644 /opt/blockchaint/frontend/integrity.json /var/www/locktrace/integrity.json
if [ -f /opt/blockchaint/frontend/node_integrity.json ]; then
    sudo rm -f /var/www/locktrace/node_integrity.json
    sudo install -m 644 /opt/blockchaint/frontend/node_integrity.json /var/www/locktrace/node_integrity.json
fi
sudo chown -R root:root /var/www/locktrace /opt/blockchaint/frontend /opt/blockchaint/templates
sudo chmod -R a+rX,go-w /var/www/locktrace /opt/blockchaint/frontend /opt/blockchaint/templates

# 3. Restart Services
sudo systemctl restart blockchaint.service
sudo systemctl restart blockchaint-relayer.service
sleep 3
sudo systemctl restart nginx

echo "[*] Verifying health endpoint (chain_valid & frontend_verified)..."
HEALTH_OK=0
for attempt in 1 2 3 4 5; do
    HEALTH_JSON=$(curl -fsS --max-time 10 http://127.0.0.1:5000/api/v1/health 2>/dev/null || true)
    if [ -n "$HEALTH_JSON" ] && /opt/blockchaint/venv/bin/python3 -c '
import json, sys
payload = json.loads(sys.argv[1])
data = payload.get("data", payload) if isinstance(payload, dict) else {{}}
cv = data.get("chain_valid")
fv = data.get("frontend_verified")
if cv is True and fv is True:
    print(f"[+] Health verified: chain_valid={{cv}}, frontend_verified={{fv}}")
    sys.exit(0)
print(f"[!] Health check pending/failed: chain_valid={{cv}}, frontend_verified={{fv}}")
sys.exit(1)
' "$HEALTH_JSON"; then
        HEALTH_OK=1
        break
    fi
    echo "[*] Health attempt $attempt/5 not ready; retrying in 2s..."
    sleep 2
done
if [ "$HEALTH_OK" -ne 1 ]; then
    echo "[!] Post-deploy health verification failed after 5 attempts!"
    exit 1
fi
echo "[*] Checking blockchaint service status..."
systemctl is-active blockchaint.service
systemctl is-active blockchaint-relayer.service
"""
    ssh_cmd = [
        "ssh", "-i", SSH_KEY,
        *ssh_host_opts,
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=15",
        VPS_HOST, remote_script
    ]
    if not run_cmd(ssh_cmd, timeout=180):
        print("[!] Remote execution failed")
        sys.exit(1)

    print("[+] Fast deploy (offline-signed) completed successfully!")

if __name__ == "__main__":
    main()
