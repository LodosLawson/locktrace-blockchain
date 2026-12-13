#!/bin/bash
# =====================================================================
# LockTrace Decentralized Node & Verified Web Launcher (Linux & macOS)
# =====================================================================
set -e

echo "=== LockTrace Decentralized Node & Web Setup (v2.36.0) ==="

if ! command -v python3 &> /dev/null; then
    echo "Python 3 is required. Please install python3."
    exit 1
fi

read -r -p "Node Name (e.g. Node-01): " NODE_NAME
read -r -p "Location (e.g. Stockholm, SE): " NODE_LOC
NODE_NAME=${NODE_NAME:-"Community-Peer"}
NODE_LOC=${NODE_LOC:-"Global"}

echo ""
echo "Select Frontend Mode:"
echo "  [1] Local Mode (Only on this computer: http://127.0.0.1:5050 + Open Browser)"
echo "  [2] Server Mode (Expose on LAN / Internet: http://0.0.0.0:5050)"
echo "  [3] P2P Miner / Validator Only (Web UI disabled)"
read -r -p "Selection (Default: 2): " MODE

if [ "$MODE" = "1" ]; then
    python3 node_runner.py --name "$NODE_NAME" --location "$NODE_LOC" --local --open
elif [ "$MODE" = "3" ]; then
    python3 node_runner.py --name "$NODE_NAME" --location "$NODE_LOC" --no-web
else
    python3 node_runner.py --name "$NODE_NAME" --location "$NODE_LOC" --server --port 5050
fi
