#!/usr/bin/env python3
"""DEPRECATED / DISABLED.

This legacy script signed releases on the VPS with a remote copy of the release signing key
and a hardcoded version. Release signing MUST happen offline. Use scripts/fast_deploy.py,
which signs integrity manifests locally and deploys over pinned-host-key SSH.
"""
import sys


def main():
    print("[!] scripts/deploy_bns.py is disabled: it required the release signing key on the VPS.")
    print("[!] Use `python scripts/fast_deploy.py` (offline signing, pinned SSH host keys) instead.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
