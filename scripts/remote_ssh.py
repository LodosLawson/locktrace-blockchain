# -*- coding: utf-8 -*-
"""
Helper script to execute remote commands on LockTrace VPS host and stream stdout/stderr.
Allows Antigravity or local developer to inspect logs and diagnose service status.
"""
import os
import sys
import subprocess

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_KEY = os.path.join(WORKSPACE_DIR, ".keys", "vps.key")
WORKSPACE_KNOWN_HOSTS = os.path.join(WORKSPACE_DIR, ".keys", "known_hosts")

SSH_KEY = os.environ.get("LOCKTRACE_SSH_KEY") or WORKSPACE_KEY

VPS_HOST = os.environ.get("LOCKTRACE_SSH_HOST") or "ubuntu@129.151.205.219"


def _ssh_host_opts():
    opts = ["-o", "StrictHostKeyChecking=yes"]
    kh_file = os.environ.get("LOCKTRACE_KNOWN_HOSTS", "").strip()
    if kh_file and os.path.exists(kh_file):
        opts.extend(["-o", f"UserKnownHostsFile={kh_file}"])
    elif os.path.exists(WORKSPACE_KNOWN_HOSTS):
        opts.extend(["-o", f"UserKnownHostsFile={WORKSPACE_KNOWN_HOSTS}"])
    return opts


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/remote_ssh.py \"<command>\"")
        sys.exit(1)

    remote_cmd = sys.argv[1]
    ssh_cmd = [
        "ssh", "-i", SSH_KEY,
        *_ssh_host_opts(),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=15",
        VPS_HOST,
        remote_cmd
    ]
    res = subprocess.run(ssh_cmd)
    sys.exit(res.returncode)

if __name__ == "__main__":
    main()
