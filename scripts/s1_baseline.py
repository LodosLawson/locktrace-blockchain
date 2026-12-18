"""Windows x64 isolated LockTrace application benchmark. Run from a clean checkout."""
import collections
import ctypes as c
import json
import logging
import math
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from time import perf_counter as clock


def constrain():
    if sys.platform != "win32" or c.sizeof(c.c_void_p) != 8:
        raise RuntimeError("Requires Windows x64")
    k = c.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = c.c_void_p
    job = c.c_void_p(k.CreateJobObjectW(None, None))
    # Win64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION, process commit limit.
    limits = c.create_string_buffer(144)
    c.c_uint32.from_buffer(limits, 16).value = 0x100
    c.c_uint64.from_buffer(limits, 112).value = 952 << 20
    proc = c.c_void_p(-1)
    for ok in (k.SetInformationJobObject(job, 9, limits, 144),
               k.AssignProcessToJobObject(job, proc),
               k.SetProcessAffinityMask(proc, 3)):
        if not ok:
            raise c.WinError(c.get_last_error())
    return k, proc


def stats(values):
    a = sorted(values)
    return [round(a[math.ceil(q * len(a)) - 1] * 1000, 3)
            for q in (.5, .95, .99)] if a else []


class TimedLock:
    def __init__(self, lock):
        self.lock = lock
        self.waits = []
        self.held = []
        self.local = threading.local()

    def __enter__(self):
        start = clock()
        self.lock.acquire()
        self.waits.append(clock() - start)
        if not getattr(self.local, "depth", 0):
            self.local.entered = clock()
        self.local.depth = getattr(self.local, "depth", 0) + 1
        return self

    def __exit__(self, *exc):
        self.local.depth -= 1
        if not self.local.depth:
            self.held.append(clock() - self.local.entered)
        self.lock.release()

    def __getattr__(self, name):
        return getattr(self.lock, name)


def replay_saves(path):
    """Measure the last 100 block saves using an offline public chain export."""
    constrain()
    from core.blockchain import Blockchain, is_valid_bct_address
    from core.storage import SQLiteStorage
    raw = json.loads(Path(path).read_text(encoding="utf8"))
    chain = [Blockchain._dict_to_block(b) for b in raw]
    if len(chain) <= 100 or any(b.index != i or b.calculate_hash() != b.hash or
                                (i and b.previous_hash != chain[i-1].hash)
                                for i, b in enumerate(chain)):
        raise ValueError("Expected a complete contiguous chain")
    store = SQLiteStorage(os.environ["BCT_DB_PATH"])
    store.save_state(raw[:-100], {}, {}, sum(len(b.transactions) for b in chain[:-100]), 0)
    store.close_thread_connection()
    bc = Blockchain(auto_mine=False)
    # Project actual account keys from confirmed transactions. No private keys or balances are seeded.
    for b in chain[:-100]:
        for tx in b.transactions:
            for addr in (tx.sender, tx.receiver):
                if is_valid_bct_address(addr) and addr not in bc.wallets:
                    bc.wallets[addr] = {"created_at": tx.timestamp, "public_key": ""}
    bc._save_state(force_json_backup=True)
    bc.lock = TimedLock(bc.lock)
    times = []
    for b in chain[-100:]:
        with bc.lock:
            bc.chain.append(b)
            bc.total_transactions += len(b.transactions)
            start = clock()
            bc._save_state()
            times.append(clock() - start)
        if bc._get_storage().get_max_block_index() != b.index:
            raise RuntimeError("Save failed")
    bc._ensure_ledger_index()
    expected = (bc._unit_balances_map, bc._sender_nonce_map, bc._confirmed_rewards_earned_map)
    held = bc.lock.held.copy()
    unchanged = []
    for _ in range(100):
        with bc.lock:
            start = clock()
            bc._save_state()
            unchanged.append(clock() - start)
    if bc._get_storage().get_state_revision() != bc._loaded_revision:
        raise RuntimeError("Revision mismatch")
    bc.stop()
    reopened = Blockchain(auto_mine=False)
    reopened._ensure_ledger_index()
    if (reopened.chain[-1].hash != chain[-1].hash or
            expected != (reopened._unit_balances_map, reopened._sender_nonce_map,
                         reopened._confirmed_rewards_earned_map) or
            any(w["nonce"] != reopened._sender_nonce_map.get(a, 0) for a,w in reopened.wallets.items())):
        raise RuntimeError("Persisted ledger differs from full replay")
    print(json.dumps(dict(tip=chain[-1].hash, blocks=len(chain), wallets=len(reopened.wallets),
                          saves=len(times), save_ms=stats(times), lock_held_ms=stats(held),
                          unchanged_ms=stats(unchanged),
                          total_ms=round(sum(times)*1000, 3), verified=True)))
    reopened.stop()


def run(n, waves, mode):
    k, proc = constrain()
    logging.disable(logging.INFO)
    import server
    from core.wallet import Wallet
    from core.blockchain import Blockchain
    bc = server.blockchain
    bc.stop()
    bc.auto_mine = False
    wallets = [Wallet() for _ in range(min(n, 25))]
    for w in wallets:
        if not bc.register_wallet(w.address, w.get_public_key_hex())[0]:
            raise RuntimeError("Registration failed")
    if not bc.mine_pending_block() or not bc.is_chain_valid():
        raise RuntimeError("Invalid starting state")
    bc.lock = TimedLock(bc.lock)
    timings = collections.defaultdict(list)
    def profile(obj, name):
        original = getattr(obj, name)
        def timed(*args, **kwargs):
            begin = clock()
            try:
                return original(*args, **kwargs)
            finally:
                timings[name].append(clock() - begin)
        setattr(obj, name, timed)
    profile(bc, "_save_state")
    if os.getenv("S1_PROFILE"):
        profile(bc, "_load_state")
        profile(bc, "_ensure_ledger_index")
        profile(bc._get_storage(), "_connect")
        profile(bc._get_storage(), "read_balance_revision")
        profile(server, "api_response")
    seals = []
    mine = bc._mine_block

    def observe(*args, **kwargs):
        b = mine(*args, **kwargs)
        if b:
            seals.append((clock(), b))
        return b

    bc._mine_block = observe
    bc.auto_mine = True
    bc._start_batch_sequencer()
    db = Path("data/blockchain.db")

    def wal():
        try:
            return Path(str(db) + "-wal").stat().st_size
        except FileNotFoundError:
            return 0

    def io():
        counters = (c.c_uint64 * 6)()
        if not k.GetProcessIoCounters(proc, counters):
            raise c.WinError()
        return counters[3], counters[4]

    rows, samples, errors = [], [], collections.Counter()
    server_times = []
    done = threading.Event()

    def monitor():
        while not done.is_set():
            samples.append(wal())
            done.wait(.01)

    def request(i, body, gate):
        client = server.app.test_client()
        gate.wait(30)
        begin = clock()
        options = dict(environ_overrides={"REMOTE_ADDR": f"10.0.{i//250}.{i%250+1}"})
        if body:
            r = client.post("/api/v1/space/post", json=body, **options)
        else:
            r = client.get("/api/v1/balance/" + wallets[i % len(wallets)].address, **options)
        end = clock()
        server_times.append(float(r.headers["X-Response-Time"].removesuffix("s")))
        result = r.get_json() or {}
        rows.append((bool(body), begin, end, r.status_code, result.get("success"),
                     result.get("data", {}).get("tx_hash")))

    def start():
        nonlocal t0, cpu, before
        if not t0:
            bc.lock.waits.clear()
            bc.lock.held.clear()
            timings.clear()
            before = io()
            cpu = time.process_time()
            t0 = clock()

    t0 = cpu = before = None
    monitor_thread = threading.Thread(target=monitor, daemon=True)
    monitor_thread.start()
    starts = []
    for wave in range(waves):
        bodies = {}
        writing = mode == "mixed" or (mode == "paced" and wave % 12 == 0)
        for j, w in enumerate(wallets if writing else []):
            nonce = bc.get_account_nonce(w.address)
            ts = time.time()
            content = f"S1 measurement {wave} {j}"
            payload = f"SPACE_POST:{w.address}:{content}:{ts}:{nonce}"
            bodies[j*n//len(wallets)] = dict(author=w.address, content=content, nonce=nonce,
                timestamp=ts, signature=w.sign(payload), public_key=w.get_public_key_hex())
        gate = threading.Barrier(n + 1, action=start)
        threads = [threading.Thread(target=request, args=(i, bodies.get(i), gate)) for i in range(n)]
        for thread in threads:
            thread.start()
        if mode == "paced" and wave:
            time.sleep(max(0, t0 + wave - clock()))
        gate.wait(30)
        starts.append(clock())
        for thread in threads:
            thread.join()
        if len(rows) != (wave + 1)*n:
            raise RuntimeError("Incomplete wave")
        if mode != "paced" and wave + 1 < waves:
            time.sleep(10.2)
    accepted = {h for write, _, _, code, ok, h in rows if write and ok and h and code < 300}
    for write, _, _, code, ok, h in rows:
        if not ok or code >= 300 or (write and not h):
            errors[str(code)] += 1
    deadline = clock() + 45
    while True:
        confirmed = {tx.hash(): (at, tx.timestamp) for at, b in seals.copy()
                     for tx in b.transactions if tx.tx_type == "space_post"}
        if accepted <= confirmed.keys() or clock() > deadline:
            break
        time.sleep(.01)
    if mode == "paced":
        time.sleep(max(0, t0 + waves - clock()))
    elapsed = clock() - t0
    used = time.process_time() - cpu
    after = io()
    done.set()
    monitor_thread.join()
    mem = (c.c_uint64 * 10)()
    if not c.windll.psapi.GetProcessMemoryInfo(proc, mem, 80):
        raise c.WinError()
    waits = bc.lock.waits.copy()
    held = bc.lock.held.copy()
    totals = {name: [len(a), round(sum(a)*1000, 3)] for name, a in timings.items()}
    intervals = [y[0]-x[0] for x, y in zip(seals, seals[1:])]
    ages = [at - (stamp - epoch) for at, stamp in confirmed.values()]
    last = max(row[2] for row in rows)
    tip = bc.chain[-1].hash
    bc.stop()
    began = clock()
    reopened = Blockchain(auto_mine=False)
    ready = clock() - began
    hashes = {tx.hash() for b in reopened.chain for tx in b.transactions if tx.tx_type == "space_post"}
    valid = reopened.is_chain_valid() and reopened.chain[-1].hash == tip and hashes == accepted
    reopened.stop()
    result = dict(clients=n, waves=waves, requests=len(rows), errors=dict(errors),
        submit_to_block_ms=stats([confirmed[h][0] - begin for write, begin, _, _, _, h in rows
                                  if write and h in confirmed]),
        profile_count_ms=totals,
        save_ms=stats(timings["_save_state"]), lock_held_ms=stats(held),
        workload=mode, max_start_lag_ms=max((s-t0-i)*1000 for i,s in enumerate(starts)) if mode == "paced" else None,
        accepted=len(accepted), confirmed=len(accepted & confirmed.keys()), valid=valid,
        accepted_tps=len(accepted)/(last-t0), confirmed_tps=len(accepted & confirmed.keys())/elapsed,
        api_s=last-t0, elapsed_s=elapsed, cpu_pct_2cores=50*used/elapsed,
        peak_rss_mib=mem[1]/2**20, io_bytes=[x-y for x,y in zip(after,before)],
        db_bytes=db.stat().st_size, wal_start=samples[0], wal_peak=max(samples),
        wal_end=samples[-1], reopen_ms=ready*1000, blocks=len(seals), interval_ms=stats(intervals),
        queue_ms=stats(ages), lock_ms=stats(waits), lock_count=len(waits),
        api_ms=stats([r[2]-r[1] for r in rows]),
        handler_ms=stats(server_times),
        post_ms=stats([r[2]-r[1] for r in rows if r[0]]),
        read_ms=stats([r[2]-r[1] for r in rows if not r[0]]),
        from_release_ms=stats([r[2]-t0 for r in rows]) if waves == 1 else [])
    print(json.dumps({key: round(v, 4) if isinstance(v, float) else v for key,v in result.items()}))


def main():
    root = Path(__file__).resolve().parents[1]
    specs = sys.argv[1:]
    compare = specs[:1] == ["--compare-head"]
    if compare:
        specs = specs[1:]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    changed = subprocess.check_output(["git", "diff", "--name-only", "HEAD", "--",
                                      "core", "config.py", "server.py"], cwd=root, text=True).splitlines()
    print(json.dumps(dict(revision=revision, modified=changed, python=platform.python_version(),
          host=platform.platform(), sqlite=sqlite3.sqlite_version)), flush=True)
    for spec in specs or ["10", "50", "100", "250", "500", "1000", "100x6"]:
        n, _, waves = spec.lstrip("rp").partition("x")
        mode = {"r": "read", "p": "paced"}.get(spec[0], "mixed")
        if spec.startswith("history="):
            n, waves, mode = str(Path(spec[8:]).resolve()), "1", "history"
        with tempfile.TemporaryDirectory(prefix="locktrace-s1-") as directory:
            base = Path(directory)
            for name in ("config.py", "server.py"):
                shutil.copyfile(root/name, base/name)
            shutil.copyfile(__file__, base/"bench.py")
            for path in (root/"core").rglob("*.py"):
                dest = base/path.relative_to(root)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dest)
            env = {k:v for k,v in os.environ.items() if not k.startswith(("BCT_", "LOCKTRACE_", "PYTHON"))}
            for source in (["worktree", "HEAD"] if compare else ["worktree"]):
                if source == "HEAD":
                    for name in changed:
                        if name.endswith(".py"):
                            (base/name).write_bytes(subprocess.check_output(
                                ["git", "show", f"{revision}:{name}"], cwd=root))
                with tempfile.TemporaryDirectory(dir=base) as run_dir:
                    work = Path(run_dir)
                    (work/"data").mkdir()
                    env.update(BCT_DATA_DIR=str(work/"data"), BCT_DB_PATH=str(work/"data/blockchain.db"))
                    run = subprocess.run([sys.executable, "-B", str(base/"bench.py"), "--worker",
                                          n, waves or "1", mode], env=env, cwd=work, check=True,
                                         timeout=240, stdout=subprocess.PIPE, text=True)
                    result = json.loads(run.stdout.strip().splitlines()[-1])
                    print(json.dumps(dict(result, source=source)), flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        if Path(__file__).name != "bench.py" or Path.cwd().parent != Path(__file__).resolve().parent:
            raise RuntimeError("Run the parent launcher")
        def offline(event, args):
            if event in ("socket.connect", "socket.bind", "socket.getaddrinfo"):
                raise RuntimeError("Network disabled")
        sys.addaudithook(offline)
        epoch = time.time() - clock()
        if sys.argv[4] == "history":
            replay_saves(sys.argv[2])
        else:
            run(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else:
        main()
