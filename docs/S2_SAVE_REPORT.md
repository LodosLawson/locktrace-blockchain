# Delivery item 03 · incremental saves

Local comparison with 36f0f35. See [measurements](S2_saves.jsonl) and the [S1 workload](S1_REPORT.md). No release, live stress test or change to transaction validation.

## What changed

Ordinary saves collect new or replaced wallet rows, nonce owners from the previous and current pending sets and accounts affected by the new block suffix. The previous set covers evictions. The ledger remains authoritative for nonce values. Registration and key updates replace whole rows so the registry sees them. Future public-key writers must also replace the row. This supersedes the earlier description of the full wallet signature scan.

SQLite checks pending hashes against the confirmed index, skips existing pending rows and avoids rewriting unchanged metadata and node records. A blank receiver entry cannot overwrite a registered wallet. The save clears dirty state only after commit. If a peer committed during the write window, the next state load refreshes the ledger. A full history reset or snapshot can still require a wallet rebuild. Index refresh, pending serialization, peer state reloads and periodic JSON backups still have size-dependent costs.

## Paired observations

All durations are milliseconds. Values are medians of three run-level statistics. The historical comparison loaded the first 1,389 blocks of the public archive ending at #1488, projected 285 account addresses from that prefix, and appended the last 100 blocks individually. Each run then performed 100 saves without a new block. A clean reopen checked the tip, atomic balances, nonces, persisted wallet counters and reward totals against full replay. The history test measures persistence only. It does not reconstruct the historic off-chain registry or cumulative fees.

| Historical workload | S1 code | S2 code |
|---|---:|---:|
|Block save p50|1.679|1.181|
|Block save p95|4.447|4.762|
|Block save p99|76.350|93.495|
|Ledger lock held p50|1.683|1.184|
|Ledger lock held p95|4.452|4.770|
|100 block saves, total|495.056|409.313|
|Unchanged save p50|1.264|0.750|
|Unchanged save p95|3.411|1.423|

| Burst metric | 500 S1 | 500 S2 | 1000 S1 | 1000 S2 |
|---|---:|---:|---:|---:|
|Save p50|1.879|1.511|2.784|2.030|
|Save p95|11.025|11.076|15.722|10.314|
|Outermost ledger lock held p95|15.258|13.411|19.393|14.365|
|Lock wait p95|133.276|152.892|107.979|121.859|
|API p95|442.146|487.867|1113.728|964.914|
|Submission to block p95|608.421|615.670|1250.042|1192.040|

The measured median historical save fell 29.7%. Historical p95 and p99 rose. At 500 clients API p95 rose 10.3% and at 1,000 it fell 13.4%. Lock wait increased at both levels even as lock hold time fell. Earlier exploratory runs varied in both directions. Three pairs on a shared Windows host do not establish a general API speedup. Investigate long saves and lock scheduling before release.

Each synchronized burst included 25 signed Space posts and otherwise balance reads on a fresh isolated chain. Across both versions 9,000 requests succeeded and all 300 posts were confirmed. Each version accounted for 4,500 requests and 150 posts. The harness limits affinity to two logical CPUs and process commit to 952 MiB. Flask test clients and application share one process. This does not measure simultaneous signed transfers or Linux production capacity.

## Reproduction

Use the S2 harness and application changes in a working tree based on 36f0f35. Supply a local JSON array of unmodified public blocks in ascending order through #1488, tip `0000f86e5e22ce262b1e881506eb30c1842a27962ba0769150562c025cc62c0c`. The harness creates a fresh temporary database per run and disables socket connections. The working tree runs first in each pair. The two versions use identical timing instrumentation.

```powershell
python scripts/s1_baseline.py --compare-head history=blocks.json 500 1000 history=blocks.json 500 1000 history=blocks.json 500 1000
python -m unittest discover -s tests -p test_incremental_saves.py
```

Nine regression tests cover restart, signed duplicate rejection, fee and reward parity, nonce rollback after eviction, SQLite rollback and retry, concurrent writers, stale placeholders, tombstones, wallet key replacement, special nonce owners and avoiding repeated scans. All 228 Python tests passed. CSP, shared consensus and syntax checks passed.
