# S1 capacity baseline · 2026-12-18

Local baseline at 733255e, protocol 2.37.1. No production workload.

## Balance read optimization · 2026-12-18

The original 1,000-reader profile spent 1.782 s in SQLite connection handling within 2.214 s of state loading over a 2.718 s burst. Timers overlap. Each short-lived thread initialized its own connection under the ledger lock. The balance endpoint now checks committed revision through a shared read-only SQLite connection per storage instance. A revision mismatch or failed probe invokes normal state refresh. Failed refresh returns HTTP 503. Each successful request uses one ledger index check for exact units, burn status, existence and nonce. No balance TTL is used.

| Concurrent requests | Workload | Original API p95 ms | Updated API p95 ms | Reduction | Updated lock p95 ms |
|---:|---|---:|---:|---:|---:|
|500|25 posts, 475 reads|1452|401|72.4%|167|
|1000|25 posts, 975 reads|2613|746|71.5%|307|
|500|Balance reads|1267|347|72.6%|144|
|1000|Balance reads|2558|683|73.3%|283|

Updated numbers are medians of three p95s. The original mixed baseline has one run per level and the read baseline has three. The slowest updated mixed p95 was 799.317 ms. All 9,000 requests succeeded across 12 updated runs. All 150 posts were found after reopening. These bursts measure a read-heavy application workload. They do not establish throughput for 500 or 1,000 simultaneous signed transfers. Persistent production worker threads may see smaller gains.

Reproduce S1_optimized.jsonl with the following command. For separate timing profiles, set S1_PROFILE=1 and run r500 r1000 500 1000 against each source version. S1_profile_before.jsonl and S1_profile_after.jsonl name the base revision. The latter uses the modified working tree. Profile values are pairs of call count and total milliseconds.

```powershell
python scripts/s1_baseline.py 500 1000 500 1000 500 1000 r500 r1000 r500 r1000 r500 r1000
```

## One-minute result and proposed acceptance targets

The paced test released 100 requests each second for 60 seconds. Every twelfth wave included 25 signed posts. All 5,875 reads and 125 writes succeeded. Five blocks included all 125 posts. Across the full minute this is 100 requests/s and 2.083 confirmed posts/s. Acceptance through the final response took 59.27 s (2.109 TPS). API p50/p95/p99 were 141/237/334 ms. Post p95 was 382 ms. Queue p95 was 133 ms. CPU averaged 18.2% of the two allowed logical CPUs, peak RSS reached 92.4 MiB and the WAL peaked at 4,132,392 bytes. This is one tested operating point.

Proposed for approval before optimization, with the same workload and environment:

- Sustain 100 requests/s and at least 2 confirmed posts/s for one minute. Require zero API errors, no missing or duplicate writes, valid chain and matching tip on reopen.
- Keep API p95 at or below 500 ms and p99 at or below 1 s in the paced test. Keep p95 below 1 s for a 250-client burst. Track 500 clients as a stretch target.
- Keep queue p95 below 1 s for full batches and below 20 s for ten isolated posts. Repeat against a representative historical chain on Linux before setting production targets.

Across the 26 recorded runs, 14,240 requests succeeded and all 410 submitted posts were confirmed. Each run checked the persisted transaction ID set, chain validity and tip on reopen. The pilot runs are excluded.

## What the bursts showed

Each row is one fresh process and chain. Up to 25 clients submitted one signed Space post each, distributed across the wave. Others queried balances. All writes survived reopening.

| Clients | Posts | Reads | Accepted TPS | Confirmed TPS | API p50 / p95 / p99 ms | Lock p95 ms | Queue p95 ms | Peak RSS MiB |
|---:|---:|---:|---:|---:|---|---:|---:|---:|
|10|10|0|124.99|0.63|62 / 79 / 79|20|15933|85|
|50|25|25|99.56|88.33|130 / 239 / 250|95|115|85|
|100|25|75|65.20|59.27|205 / 360 / 374|199|119|85|
|250|25|225|29.37|28.46|449 / 790 / 826|557|113|108|
|500|25|475|15.61|15.34|855 / 1452 / 1549|1097|114|153|
|1000|25|975|8.78|8.73|1530 / 2613 / 2765|2022|99|242|

TPS uses post counts only. Acceptance spans barrier release through the last API response including reads. Confirmation spans release through both API completion and observed block inclusion, with 10 ms polling. Confirmation here means one local block. The variable read fraction makes these rates unsuitable for estimating maximum write throughput. Ten posts fell below the 25-transaction quota and waited for the 15 s fallback plus sequencer polling. The 50-client result covered just 0.283 s.

Six 100-client waves separated by 10.2 s after each wave gave 150/150 signed posts across six blocks in 53.71 s. Accepted and confirmed rates were 2.794 and 2.793 TPS. Median block spacing was 10.65 s, driven by the workload. WAL grew from 1,384,352 to 4,136,512 bytes. Process I/O was 30,771,292 bytes read and 8,538,527 written. Clean ledger reopen took 11.64 ms.

## Read control

Three fresh balance-only bursts per level, 5,730 requests, zero failures. Values are medians of the three run-level p95s in milliseconds.

| Clients | API | Lock acquisition | Release to completion |
|---:|---:|---:|---:|
|10|34|22|35|
|50|131|102|134|
|100|258|200|265|
|250|640|508|655|
|500|1267|1005|1297|
|1000|2558|2034|2621|

The first clear constraint is contention on the blockchain lock. Inspect server.py api_balance and core/blockchain.py get_account_nonce, _load_state and verify_and_recalc_units. Profile time inside the lock before proposing changes. Lock samples include nested acquisitions and sequencer activity. Percentiles cannot be subtracted to attribute exact request time. These results alone do not justify a hardware upgrade.

## Scope and reproducibility

The read-only Linux x86_64 VPS snapshot showed two logical CPUs, 952 MiB RAM (429 available), 2 GiB swap and 35 GiB free on a 45 GiB filesystem. Local Windows 11 x64, i7-7700K, about 32 GiB free disk, Python 3.15.2 and SQLite 3.53.4. Affinity mask 3 permits two logical CPUs. A Windows Job limits process commit to 952 MiB. CPU is process time divided by twice elapsed time. RSS includes client threads and setup. Process I/O includes cached operations. WAL size is sampled about every 10 ms. Reopen measures a new Blockchain instance after clean stop in the same process. Full service restart, crash recovery, disk saturation and Linux resource parity remain unverified.

Run in PowerShell with repository dependencies from the project root.

```powershell
python scripts/s1_baseline.py
python scripts/s1_baseline.py r10 r50 r100 r250 r500 r1000 r10 r50 r100 r250 r500 r1000 r10 r50 r100 r250 r500 r1000
python scripts/s1_baseline.py p100x60
```

See S1_baseline.jsonl, S1_reads.jsonl and S1_paced.jsonl in that order. First line gives host metadata. Timing arrays give nearest-rank p50, p95 and p99. Empty arrays indicate no samples. Queue age starts at transaction creation and ends when mining returns. API timing starts after the barrier and excludes client setup and signing. Clients are synchronized Flask test threads with distinct request addresses and up to 25 ephemeral wallets funded by normal local registration. Thread scheduling affects concurrency. Python socket connections and binds are blocked. Only Python application sources are copied. The missing frontend manifest warning applies to this temporary backend copy. Web push was unavailable. No TLS, proxy, network, external miners, production history, transfer or bridge workload was included. Fresh chains use early difficulty. A production user ceiling and maximum sustained TPS remain unknown.
