# =====================================================================
# LockTrace Decentralized Node & Verified Web Launcher (Windows)
# =====================================================================
Write-Host "=== LockTrace Decentralized Node & Web Setup (v2.36.0) ===" -ForegroundColor Cyan

$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (!$pyCmd) { $pyCmd = Get-Command py -ErrorAction SilentlyContinue }
if (!$pyCmd) {
    Write-Error "Python 3 not found. Please install it from https://python.org."
    exit 1
}

$name = Read-Host "Node Name (e.g. Windows-Peer-01)"
if ([string]::IsNullOrWhiteSpace($name)) { $name = "Windows-Community-Peer" }

$loc = Read-Host "Location (e.g. Istanbul, TR)"
if ([string]::IsNullOrWhiteSpace($loc)) { $loc = "Global" }

Write-Host ""
Write-Host "Select Frontend Mode:" -ForegroundColor Yellow
Write-Host "  [1] Local Mode (Only on this computer: http://127.0.0.1:5050 + Open Browser)"
Write-Host "  [2] Server Mode (Expose on LAN / Internet: http://0.0.0.0:5050)"
Write-Host "  [3] P2P Miner / Validator Only (Web UI disabled)"
$mode = Read-Host "Selection (Default: 1)"

if ($mode -eq "2") {
    & $pyCmd.Source node_runner.py --name "$name" --location "$loc" --server --port 5050
} elseif ($mode -eq "3") {
    & $pyCmd.Source node_runner.py --name "$name" --location "$loc" --no-web
} else {
    & $pyCmd.Source node_runner.py --name "$name" --location "$loc" --local --open
}
