# -*- coding: utf-8 -*-
"""
Installs the photo check on the VPS, separately from the node (run once, and again after a model or service change).

1. Uploads the model, the service and its unit file, and checks the model hash on the server.
2. Creates a Python 3.11 environment under /opt/photo-ai. The node's own environment is not touched.
3. Starts the service with a memory limit and checks one health request.
4. Creates the photo check key on the server if there is none. The private key never leaves the server;
   only the public key is printed. Add it to CR_PHOTO_GATE_KEYS in core/consensus_rules.py.

    python scripts/deploy_photo_ai.py --check     read-only: memory, disk, architecture
    python scripts/deploy_photo_ai.py --install
"""
import hashlib
import os
import re
import subprocess
import sys
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from remote_ssh import SSH_KEY, VPS_HOST, _ssh_host_opts  # noqa: E402

MODEL = "image-safety-classifier-m.onnx"
MODEL_PATHS = [os.path.join(ROOT, d, MODEL) for d in ("models", os.path.join("test_ai_engine", "models"))]

CHECK = """
echo "arch: $(uname -m), $(. /etc/os-release && echo $PRETTY_NAME), $(ldd --version | head -1 | grep -oE '[0-9.]+$')"
free -m
df -h /opt | tail -1
systemctl is-active blockchaint.service photo-ai.service || true
"""

INSTALL = r"""
set -euo pipefail
STAGE="$1"; SHA="$2"
trap 'rm -rf "$STAGE"' EXIT
AVAIL=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
[ "$AVAIL" -ge 300 ] || { echo "Only ${AVAIL} MB of memory available; not installing."; exit 1; }
tar -xzf "$STAGE/photo-ai.tar.gz" -C "$STAGE"
echo "$SHA  $STAGE/model.onnx" | sha256sum -c -
sudo mkdir -p /opt/photo-ai/models
sudo install -m 644 "$STAGE/model.onnx" /opt/photo-ai/models/__MODEL__
sudo install -m 644 "$STAGE/photo_ai_service.py" /opt/photo-ai/photo_ai_service.py
if ! /opt/photo-ai/venv/bin/python -c 'import sys; assert sys.version_info[:2] == (3, 11)' 2>/dev/null; then
    sudo python3 -m venv /opt/photo-ai/bootstrap
    sudo /opt/photo-ai/bootstrap/bin/pip install -q uv
    sudo env UV_PYTHON_INSTALL_DIR=/opt/photo-ai/python UV_CACHE_DIR=/opt/photo-ai/cache \
        /opt/photo-ai/bootstrap/bin/uv venv -q --python 3.11 /opt/photo-ai/venv
fi
sudo env UV_CACHE_DIR=/opt/photo-ai/cache /opt/photo-ai/bootstrap/bin/uv pip install -q \
    --python /opt/photo-ai/venv/bin/python --only-binary :all: -r "$STAGE/requirements.txt"
sudo rm -rf /opt/photo-ai/cache
sudo chown -R root:root /opt/photo-ai && sudo chmod -R a+rX,go-w /opt/photo-ai
sudo install -m 644 "$STAGE/photo-ai.service" /etc/systemd/system/photo-ai.service

KEY=/etc/locktrace-app/photo_gate.key
sudo mkdir -p /etc/locktrace-app
if ! sudo test -s "$KEY"; then
    sudo sh -c "umask 077; /opt/photo-ai/venv/bin/python -c 'import secrets; print(secrets.token_hex(32))' > $KEY"
fi
sudo chown root:bct-app "$KEY" 2>/dev/null || sudo chown root:bct-data "$KEY"
sudo chmod 640 "$KEY"
sudo mkdir -p /etc/systemd/system/blockchaint.service.d
printf '[Service]\nEnvironment="BCT_PHOTO_GATE_KEY_FILE=%s"\n' "$KEY" | sudo tee /etc/systemd/system/blockchaint.service.d/photo-gate.conf >/dev/null

sudo systemctl daemon-reload
sudo systemctl enable -q photo-ai.service
sudo systemctl restart photo-ai.service
HEALTH_OK=0
for i in $(seq 1 30); do
    if curl -fsS --max-time 3 http://127.0.0.1:8791/health 2>/dev/null; then
        HEALTH_OK=1
        break
    fi
    sleep 2
done
echo
[ "$HEALTH_OK" -eq 1 ] || { echo "photo-ai health check failed after 30 attempts."; exit 1; }
systemctl is-active photo-ai.service blockchaint.service
echo "service memory: $(($(systemctl show -p MemoryCurrent --value photo-ai.service) / 1048576)) MB"; free -m | sed -n 2p
# The node picks the key up at its next restart, which the normal deploy does.
sudo env KEY="$KEY" sh -c 'cd /opt/blockchaint && venv/bin/python -c "
import os; from core.wallet import Wallet
print(\"PUBLIC_KEY \" + Wallet(private_key_hex=open(os.environ[\"KEY\"]).read().strip()).get_public_key_hex())"'
""".replace("__MODEL__", MODEL)


def ssh(script: str, *args: str) -> subprocess.CompletedProcess:
    cmd = ["ssh", "-i", SSH_KEY, *_ssh_host_opts(), "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", VPS_HOST, "bash", "-s", "--", *args]
    return subprocess.run(cmd, input=script.replace("\r\n", "\n").encode(), stdout=subprocess.PIPE, timeout=900)


def main() -> int:
    if sys.argv[1:] == ["--check"]:
        res = ssh(CHECK)
        print(res.stdout.decode(errors="replace"))
        return res.returncode
    if sys.argv[1:] != ["--install"]:
        print(__doc__)
        return 2
    model = next((p for p in MODEL_PATHS if os.path.exists(p)), None)
    if model is None:
        print("Model file not found in: " + ", ".join(MODEL_PATHS))
        return 1
    with open(model, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    with open(os.path.join(ROOT, "core", "photo_ai_service.py"), encoding="utf-8") as f:
        expected = re.search(r'MODEL_SHA256 = "([0-9a-f]{64})"', f.read()).group(1)
    if sha != expected:
        print("The model file is not the one the service was tested with.")
        return 1

    stage = f"/tmp/photo-ai-{os.getpid()}"
    with tempfile.TemporaryDirectory() as tmp:
        bundle = os.path.join(tmp, "photo-ai.tar.gz")
        with tarfile.open(bundle, "w:gz") as tar:
            tar.add(model, "model.onnx")
            tar.add(os.path.join(ROOT, "core", "photo_ai_service.py"), "photo_ai_service.py")
            tar.add(os.path.join(ROOT, "deploy", "photo-ai.service"), "photo-ai.service")
            tar.add(os.path.join(ROOT, "deploy", "photo-ai-requirements.txt"), "requirements.txt")
        print(f"Uploading {os.path.getsize(bundle) // 2**20} MB...", flush=True)
        ssh(f"rm -rf {stage} && mkdir -m 700 {stage}").check_returncode()
        subprocess.run(["scp", "-q", "-i", SSH_KEY, *_ssh_host_opts(), "-o", "BatchMode=yes", bundle,
                        f"{VPS_HOST}:{stage}/photo-ai.tar.gz"], check=True, timeout=600)
    res = ssh(INSTALL, stage, sha)
    print(res.stdout.decode(errors="replace"))
    return res.returncode


if __name__ == "__main__":
    sys.exit(main())
