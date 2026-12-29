"""
BlockChainT - High-Performance ACID SQLite WAL Persistence Engine (v2.3.0)
==========================================================================
Provides multi-worker safe SQLite WAL storage for blocks, shared mempool,
wallets, decentralized P2P nodes, and cryptographic validator block attestations.
"""

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import weakref
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


class _ReusableConnection(sqlite3.Connection):
    """Persistent thread-local SQLite WAL connection whose .close() rolls back open transactions without closing the handle."""

    def close(self):
        try:
            if self.in_transaction:
                self.rollback()
        except Exception:
            pass

    def force_close(self):
        super().close()

    def __del__(self):
        try:
            super().close()
        except Exception:
            pass


def _close_tracked_connections(
    tracked: "weakref.WeakSet",
    lock: threading.Lock,
    rev_box: Optional[List[Optional[sqlite3.Connection]]] = None,
    rev_lock: Optional[threading.Lock] = None,
) -> None:
    """Force-closes all tracked SQLite connections without retaining a strong reference to the store."""
    with lock:
        conns = list(tracked)
        tracked.clear()
    for c in conns:
        try:
            c.force_close()
        except Exception:
            pass
    if rev_box is not None and rev_lock is not None:
        with rev_lock:
            rr = rev_box[0]
            rev_box[0] = None
            if rr is not None:
                try:
                    rr.close()
                except Exception:
                    pass


_ACTIVITY_FIELDS = ("author", "target", "royalty_recipient", "room_creator", "room_creator_royalty_recipient", "topic_author", "topic_author_royalty_recipient")


MAX_CHAIN_MEDIA_BYTES = 256 * 1024
_MEDIA_ID_RE = re.compile(r"[0-9a-f]{64}")


def block_media_refs(block: dict) -> List[Tuple[str, int]]:
    """(media_id, size) of every photo a block commits to. Raises ValueError on a malformed reference."""
    refs = []
    for tx in block.get("transactions") or []:
        if tx.get("tx_type") != "space_photo":
            continue
        extra = tx.get("extra_data")
        media = extra.get("media") if isinstance(extra, dict) else None
        media_id = media.get("id") if isinstance(media, dict) else None
        size = media.get("bytes") if isinstance(media, dict) else None
        if (
            not isinstance(media_id, str) or not _MEDIA_ID_RE.fullmatch(media_id)
            or type(size) is not int or not 0 < size <= MAX_CHAIN_MEDIA_BYTES
        ):
            raise ValueError(f"block #{block.get('index')} has a malformed photo reference")
        refs.append((media_id, size))
    return refs


def media_matches(data: Optional[bytes], media_id: str, size: int) -> bool:
    return data is not None and len(data) == size and hashlib.sha256(data).hexdigest() == media_id


class PendingMediaStore:
    """Photos of transactions that are not in a block yet. Bounded, and never the only copy of chain data."""

    MAX_BYTES = 64 * 1024 * 1024

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._local = threading.local()
        self._conns_lock = threading.Lock()
        self._tracked_conns: "weakref.WeakSet[_ReusableConnection]" = weakref.WeakSet()
        self._finalizer = weakref.finalize(
            self, _close_tracked_connections, self._tracked_conns, self._conns_lock
        )
        with self._open() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS pending_media ("
                "media_id TEXT PRIMARY KEY, bytes BLOB NOT NULL, size INTEGER NOT NULL, created_at REAL NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        cur_pid = os.getpid()
        conn = getattr(self._local, "conn", None)
        bound_path = getattr(self._local, "db_path", None)
        bound_pid = getattr(self._local, "pid", None)
        if conn is not None and bound_pid != cur_pid:
            self._local.conn = None
            conn = None
            with self._conns_lock:
                self._tracked_conns.clear()
        if conn is not None and bound_path == self.db_path:
            try:
                if conn.in_transaction:
                    conn.rollback()
                return conn
            except Exception:
                try:
                    conn.force_close()
                except Exception:
                    pass
                self._local.conn = None

        conn = sqlite3.connect(
            self.db_path,
            timeout=15.0,
            isolation_level=None,
            factory=_ReusableConnection,
        )
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conn.execute("PRAGMA cache_size=-16384;")
        conn.execute("PRAGMA mmap_size=67108864;")
        self._local.conn = conn
        self._local.db_path = self.db_path
        self._local.pid = cur_pid
        with self._conns_lock:
            self._tracked_conns.add(conn)
        return conn

    def close_all(self):
        self._local.conn = None
        _close_tracked_connections(self._tracked_conns, self._conns_lock)

    @contextmanager
    def _open(self):
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    def put(self, data: bytes, keep_ids=None) -> Optional[str]:
        """Stores a photo and returns its id, or None when the photo is too large or the store is full."""
        if not data or len(data) > MAX_CHAIN_MEDIA_BYTES:
            return None
        media_id = hashlib.sha256(data).hexdigest()
        with self._open() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            used = conn.execute("SELECT COALESCE(SUM(size), 0) FROM pending_media").fetchone()[0]
            known = conn.execute("SELECT 1 FROM pending_media WHERE media_id = ?", (media_id,)).fetchone()
            if not known and used + len(data) > self.MAX_BYTES:
                if keep_ids is not None:
                    keep = set(keep_ids)
                    evict_rows = conn.execute(
                        "SELECT media_id, size FROM pending_media ORDER BY created_at ASC"
                    ).fetchall()
                    to_drop = []
                    for r_id, r_size in evict_rows:
                        if r_id in keep:
                            continue
                        to_drop.append((r_id,))
                        used -= int(r_size)
                        if used + len(data) <= self.MAX_BYTES:
                            break
                    if to_drop:
                        conn.executemany("DELETE FROM pending_media WHERE media_id = ?", to_drop)
                if used + len(data) > self.MAX_BYTES:
                    conn.execute("ROLLBACK;")
                    return None
            conn.execute(
                "INSERT INTO pending_media VALUES (?, ?, ?, ?) "
                "ON CONFLICT(media_id) DO UPDATE SET created_at = excluded.created_at",
                (media_id, data, len(data), time.time()),
            )
            conn.execute("COMMIT;")
        return media_id

    def delete(self, media_id: str) -> bool:
        """Deletes a single photo from the pending store."""
        with self._open() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute("DELETE FROM pending_media WHERE media_id = ?", (media_id,))
            conn.execute("COMMIT;")
        return cur.rowcount > 0

    def get(self, media_id: str) -> Optional[bytes]:
        with self._open() as conn:
            row = conn.execute("SELECT bytes FROM pending_media WHERE media_id = ?", (media_id,)).fetchone()
        return bytes(row[0]) if row else None

    def has(self, media_id: str, size: int) -> bool:
        with self._open() as conn:
            row = conn.execute("SELECT size FROM pending_media WHERE media_id = ?", (media_id,)).fetchone()
        return row is not None and row[0] == size

    def prune(self, keep_ids, max_age_seconds: float = 600.0, confirmed_ids=None) -> int:
        """Deletes confirmed photos immediately and old photos that no waiting transaction in `keep_ids` needs."""
        keep = set(keep_ids)
        confirmed = set(confirmed_ids) if confirmed_ids else set()
        with self._open() as conn:
            conn.execute("BEGIN IMMEDIATE;")
            drop_ids = set()
            if confirmed:
                rows = conn.execute("SELECT media_id FROM pending_media").fetchall()
                drop_ids.update(r[0] for r in rows if r[0] in confirmed)
            old = conn.execute(
                "SELECT media_id FROM pending_media WHERE created_at < ?", (time.time() - max_age_seconds,)
            ).fetchall()
            drop_ids.update(r[0] for r in old if r[0] not in keep)
            if drop_ids:
                conn.executemany("DELETE FROM pending_media WHERE media_id = ?", [(m,) for m in drop_ids])
            conn.execute("COMMIT;")
        return len(drop_ids)


class SQLiteStorage:
    """Thread-safe & multi-process safe SQLite WAL ledger + mempool persistence."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._local = threading.local()
        self._conns_lock = threading.Lock()
        self._tracked_conns: "weakref.WeakSet[_ReusableConnection]" = weakref.WeakSet()
        self._revision_lock = threading.Lock()
        self._rev_reader_box: List[Optional[sqlite3.Connection]] = [None]
        self._revision_pid = os.getpid()
        self._finalizer = weakref.finalize(
            self,
            _close_tracked_connections,
            self._tracked_conns,
            self._conns_lock,
            self._rev_reader_box,
            self._revision_lock,
        )
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        cur_pid = os.getpid()
        conn = getattr(self._local, "conn", None)
        bound_path = getattr(self._local, "db_path", None)
        bound_pid = getattr(self._local, "pid", None)
        if conn is not None and bound_pid != cur_pid:
            # Never reuse or force-close an SQLite handle inherited across os.fork() (e.g. Gunicorn --preload)
            self._local.conn = None
            conn = None
            with self._conns_lock:
                self._tracked_conns.clear()
        if conn is not None and bound_path == self.db_path:
            try:
                if conn.in_transaction:
                    conn.rollback()
                return conn
            except Exception:
                try:
                    conn.force_close()
                except Exception:
                    pass
                self._local.conn = None

        conn = sqlite3.connect(
            self.db_path,
            timeout=15.0,
            isolation_level=None,
            factory=_ReusableConnection,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=15000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conn.execute("PRAGMA journal_size_limit=33554432;")
        conn.execute("PRAGMA cache_size=-16384;")
        conn.execute("PRAGMA mmap_size=67108864;")
        self._local.conn = conn
        self._local.db_path = self.db_path
        self._local.pid = cur_pid
        with self._conns_lock:
            self._tracked_conns.add(conn)
        return conn

    def close_thread_connection(self):
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            try:
                conn.force_close()
            except Exception:
                pass
            with self._conns_lock:
                self._tracked_conns.discard(conn)
            self._local.conn = None

    def close_all(self):
        """Force-closes all tracked SQLite connections and the read-only revision reader."""
        self._local.conn = None
        _close_tracked_connections(
            self._tracked_conns, self._conns_lock,
            self._rev_reader_box, self._revision_lock,
        )

    def _init_schema(self):
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS blocks (
                    block_index INTEGER PRIMARY KEY,
                    hash TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    merkle_root TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    nonce INTEGER NOT NULL,
                    miner TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    transactions_json TEXT NOT NULL
                );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks(hash);")
            # Photo bytes are part of the block body. They are written in the same transaction as their block.
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chain_media (
                    media_id TEXT PRIMARY KEY,
                    bytes BLOB NOT NULL,
                    size INTEGER NOT NULL,
                    first_block INTEGER NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS block_media (
                    block_index INTEGER NOT NULL,
                    media_id TEXT NOT NULL,
                    PRIMARY KEY (block_index, media_id)
                ) WITHOUT ROWID;
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mempool (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    tx_hash TEXT UNIQUE NOT NULL,
                    tx_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS wallets (
                    address TEXT PRIMARY KEY,
                    public_key TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL,
                    nonce INTEGER NOT NULL DEFAULT 0
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS nodes (
                    node_id TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL,
                    last_seen REAL NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS block_attestations (
                    block_index INTEGER NOT NULL,
                    node_id TEXT NOT NULL,
                    miner_address TEXT NOT NULL,
                    block_hash TEXT NOT NULL,
                    signature TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    PRIMARY KEY (block_index, node_id)
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS attestation_ledger (
                    miner_address TEXT NOT NULL,
                    block_index INTEGER NOT NULL,
                    block_hash TEXT NOT NULL,
                    node_id TEXT NOT NULL DEFAULT '',
                    timestamp_str TEXT NOT NULL DEFAULT '',
                    signature TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (miner_address, block_index, block_hash)
                );
            """)
            # Backward-compatible migration for existing attestation_ledger tables
            att_cols = {r["name"] for r in conn.execute("PRAGMA table_info(attestation_ledger);").fetchall()}
            for col_name in ("node_id", "timestamp_str", "signature"):
                if col_name not in att_cols:
                    conn.execute(f"ALTER TABLE attestation_ledger ADD COLUMN {col_name} TEXT NOT NULL DEFAULT '';")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mempool_tombstones (
                    tx_hash TEXT PRIMARY KEY,
                    removed_at REAL NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS slashed_validators (
                    miner_address TEXT PRIMARY KEY,
                    data_json TEXT NOT NULL
                );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_block_att_miner ON block_attestations(block_index, miner_address);")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tx_lookup (
                    tx_hash TEXT PRIMARY KEY,
                    block_index INTEGER NOT NULL,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    amount REAL NOT NULL,
                    fee REAL NOT NULL,
                    tx_type TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    extra_json TEXT NOT NULL DEFAULT '{}'
                );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_lookup_sender ON tx_lookup(sender);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_lookup_recipient ON tx_lookup(recipient);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_lookup_block ON tx_lookup(block_index);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_lookup_timestamp ON tx_lookup(timestamp);")

            # Match top-level royalty participants independently of JSON whitespace.
            try:
                conn.execute("SELECT json_extract('{}', '$.author')")
            except sqlite3.OperationalError:
                self._json_lookup = False
            else:
                self._json_lookup = True
                for field in _ACTIVITY_FIELDS:
                    conn.execute(
                        f"CREATE INDEX IF NOT EXISTS idx_tx_lookup_{field} ON tx_lookup("
                        f"CASE WHEN json_valid(extra_json) THEN json_extract(extra_json, '$.{field}') END COLLATE NOCASE)"
                    )

            # One-time automated backfill from historical blocks if tx_lookup is empty
            cur_tx_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM tx_lookup;").fetchone()
            if int(cur_tx_cnt["cnt"]) == 0:
                b_cur = conn.execute("SELECT block_index, timestamp, transactions_json FROM blocks ORDER BY block_index ASC;")
                for b_row in b_cur.fetchall():
                    b_idx = int(b_row["block_index"])
                    b_time = float(b_row["timestamp"])
                    try:
                        tx_list = json.loads(b_row["transactions_json"])
                        for tx in tx_list:
                            tx_h = str(tx.get("tx_hash") or tx.get("hash") or "")
                            if not tx_h:
                                continue
                            sender = str(tx.get("sender") or "")
                            recip = str(tx.get("recipient") or tx.get("receiver") or "")
                            amt = float(tx.get("amount") or 0.0)
                            fee = float(tx.get("fee") or 0.0)
                            ttype = str(tx.get("tx_type") or tx.get("type") or "transfer")
                            tstamp = float(tx.get("timestamp") or b_time)
                            extra = json.dumps(tx.get("extra_data") or tx.get("data") or {}, ensure_ascii=False)
                            conn.execute(
                                """
                                INSERT OR IGNORE INTO tx_lookup (
                                    tx_hash, block_index, sender, recipient, amount, fee, tx_type, timestamp, extra_json
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                                """,
                                (tx_h, b_idx, sender, recip, amt, fee, ttype, tstamp, extra),
                            )
                    except Exception:
                        pass

            cur = conn.execute("SELECT value FROM meta WHERE key = 'state_revision';")
            if cur.fetchone() is None:
                conn.execute("INSERT INTO meta (key, value) VALUES ('state_revision', '0');")
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    @property
    def _revision_reader(self) -> Optional[sqlite3.Connection]:
        return self._rev_reader_box[0]

    @_revision_reader.setter
    def _revision_reader(self, conn: Optional[sqlite3.Connection]) -> None:
        self._rev_reader_box[0] = conn

    def close_revision_reader(self):
        with self._revision_lock:
            rr = self._rev_reader_box[0]
            self._rev_reader_box[0] = None
            if rr is not None:
                rr.close()

    def read_balance_revision(self) -> int:
        """Check committed state without creating a WAL writer for each HTTP thread."""
        pid = os.getpid()
        if pid != self._revision_pid:
            # A pre-fork server must never query the parent's SQLite handle.
            self._revision_lock = threading.Lock()
            self._rev_reader_box = [None]
            self._revision_pid = pid
        with self._revision_lock:
            try:
                if self._rev_reader_box[0] is None:
                    uri = Path(self.db_path).resolve().as_uri() + "?mode=ro"
                    self._rev_reader_box[0] = sqlite3.connect(
                        uri, uri=True, isolation_level=None, check_same_thread=False, timeout=1.0
                    )
                cursor = self._rev_reader_box[0].execute(
                    "SELECT value FROM meta WHERE key = 'state_revision'"
                )
                try:
                    row = cursor.fetchone()
                    return int(row[0]) if row else 0
                finally:
                    cursor.close()
            except (sqlite3.Error, ValueError, OSError):
                rr = self._rev_reader_box[0]
                self._rev_reader_box[0] = None
                if rr is not None:
                    rr.close()
                return 0

    def get_state_revision(self) -> int:
        conn = self._connect()
        try:
            cur = conn.execute("SELECT value FROM meta WHERE key = 'state_revision';")
            row = cur.fetchone()
            return int(row["value"]) if row else 0
        except Exception:
            return 0
        finally:
            conn.close()

    def get_block_count(self) -> int:
        conn = self._connect()
        try:
            cur = conn.execute("SELECT COUNT(*) AS cnt FROM blocks;")
            row = cur.fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            conn.close()

    def get_max_block_index(self) -> int:
        conn = self._connect()
        try:
            cur = conn.execute("SELECT COALESCE(MAX(block_index), -1) AS max_idx FROM blocks;")
            row = cur.fetchone()
            return int(row["max_idx"]) if row else -1
        except Exception:
            return -1
        finally:
            conn.close()

    def migrate_from_json_if_empty(self, json_path: str, merkle_fn) -> bool:
        """
        Atomically imports legacy data/blockchain.json into SQLite WAL if blocks table is empty.
        Preserves block version=1 on legacy blocks so historical PoW hashes stay 100% valid.
        """
        if not os.path.exists(json_path):
            return False
        if self.get_block_count() > 0:
            return True

        with open(json_path, "r", encoding="utf-8") as f:
            state = json.load(f)

        chain_data = state.get("chain", [])
        if not chain_data:
            return False
        if any(block_media_refs(b) for b in chain_data):
            raise ValueError("blockchain.json does not contain photo bytes; restore blockchain.db from a backup instead")

        wallets = state.get("wallets", {})
        nodes = state.get("nodes", {})
        total_txs = int(state.get("total_transactions", 0))
        total_fees = float(state.get("total_fees_collected", 0.0))

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute("SELECT COUNT(*) AS cnt FROM blocks;")
            if int(cur.fetchone()["cnt"]) > 0:
                conn.execute("COMMIT;")
                return True

            for b_data in chain_data:
                tx_list = b_data.get("transactions", [])
                tx_hashes = [t.get("tx_hash") or "" for t in tx_list]
                m_root = b_data.get("merkle_root") or merkle_fn(tx_hashes)
                b_ver = int(b_data.get("version", 1))
                conn.execute(
                    """
                    INSERT INTO blocks (
                        block_index, hash, previous_hash, merkle_root,
                        timestamp, nonce, miner, version, transactions_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        int(b_data["index"]),
                        str(b_data["hash"]),
                        str(b_data["previous_hash"]),
                        str(m_root),
                        float(b_data["timestamp"]),
                        int(b_data["nonce"]),
                        str(b_data.get("miner", "Genesis-Validator")),
                        b_ver,
                        json.dumps(tx_list, ensure_ascii=False),
                    ),
                )
                for tx in tx_list:
                    if not isinstance(tx, dict):
                        continue
                    tx_h = str(tx.get("tx_hash") or "").strip()
                    if not tx_h:
                        continue
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO tx_lookup (
                            tx_hash, block_index, sender, recipient, amount, fee, tx_type, timestamp, extra_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            tx_h,
                            int(b_data["index"]),
                            str(tx.get("sender", "")),
                            str(tx.get("receiver", tx.get("recipient", ""))),
                            float(tx.get("amount", 0.0)),
                            float(tx.get("fee", 0.0)),
                            str(tx.get("tx_type", "transfer")),
                            float(tx.get("timestamp", 0.0)),
                            json.dumps(tx.get("extra_data") or {}, ensure_ascii=False),
                        ),
                    )

            for addr, w_info in wallets.items():
                if not isinstance(w_info, dict):
                    w_info = {}
                conn.execute(
                    """
                    INSERT OR REPLACE INTO wallets (address, public_key, created_at, nonce)
                    VALUES (?, ?, ?, ?);
                    """,
                    (
                        str(addr),
                        str(w_info.get("public_key", "")),
                        float(w_info.get("created_at", time.time())),
                        int(w_info.get("nonce", 0)),
                    ),
                )

            for nid, n_info in nodes.items():
                if not isinstance(n_info, dict):
                    continue
                conn.execute(
                    """
                    INSERT OR REPLACE INTO nodes (node_id, data_json, last_seen)
                    VALUES (?, ?, ?);
                    """,
                    (
                        str(nid),
                        json.dumps(n_info, ensure_ascii=False),
                        float(n_info.get("last_seen", time.time())),
                    ),
                )

            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('total_transactions', ?);", (str(total_txs),))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('total_fees_collected', ?);", (str(total_fees),))
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('state_revision', '1');")
            conn.execute("COMMIT;")
            return True
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def load_full_state(self) -> Optional[Tuple[int, dict]]:
        """Loads full ledger state, shared mempool, and current revision from SQLite WAL atomically."""
        conn = self._connect()
        try:
            conn.execute("BEGIN DEFERRED;")
            cur = conn.execute(
                "SELECT block_index, hash, previous_hash, merkle_root, timestamp, nonce, miner, version, transactions_json "
                "FROM blocks ORDER BY block_index ASC;"
            )
            block_rows = cur.fetchall()
            if not block_rows:
                conn.execute("COMMIT;")
                return None

            meta_rows = conn.execute("SELECT key, value FROM meta;").fetchall()
            meta = {r["key"]: r["value"] for r in meta_rows}
            revision = int(meta.get("state_revision", "1"))

            wallet_rows = conn.execute("SELECT address, public_key, created_at, nonce FROM wallets;").fetchall()
            wallets: Dict[str, dict] = {
                r["address"]: {
                    "public_key": r["public_key"],
                    "created_at": r["created_at"],
                    "nonce": r["nonce"],
                }
                for r in wallet_rows
            }

            node_rows = conn.execute("SELECT node_id, data_json FROM nodes;").fetchall()
            nodes: Dict[str, dict] = {}
            for r in node_rows:
                try:
                    nodes[r["node_id"]] = json.loads(r["data_json"])
                except Exception:
                    pass

            mempool_rows = conn.execute("SELECT tx_json FROM mempool ORDER BY seq ASC;").fetchall()
            pending_txs: List[dict] = []
            for r in mempool_rows:
                try:
                    pending_txs.append(json.loads(r["tx_json"]))
                except Exception:
                    pass

            att_rows = conn.execute(
                """
                SELECT ba.block_index, COUNT(DISTINCT ba.miner_address) AS cnt
                FROM block_attestations ba
                INNER JOIN blocks b ON b.block_index = ba.block_index AND LOWER(ba.block_hash) = LOWER(b.hash)
                GROUP BY ba.block_index;
                """
            ).fetchall()
            attestation_counts: Dict[int, int] = {int(r["block_index"]): int(r["cnt"]) for r in att_rows}

            chain_dicts: List[dict] = []
            finalized_height = int(meta.get("finalized_height", "0"))
            for r in block_rows:
                b_idx = int(r["block_index"])
                chain_dicts.append({
                    "index": b_idx,
                    "hash": r["hash"],
                    "previous_hash": r["previous_hash"],
                    "merkle_root": r["merkle_root"],
                    "timestamp": r["timestamp"],
                    "nonce": r["nonce"],
                    "miner": r["miner"],
                    "version": r["version"],
                    "attestations_count": attestation_counts.get(b_idx, 0),
                    "finalized": b_idx <= finalized_height and finalized_height > 0,
                    "transactions": json.loads(r["transactions_json"]),
                })

            try:
                obs_pending_raw = json.loads(meta.get("observer_pending_units", "{}") or "{}")
                obs_pending_units = {str(k): int(v) for k, v in obs_pending_raw.items() if int(v) > 0}
            except Exception:
                obs_pending_units = {}

            try:
                pat_raw = json.loads(meta.get("pending_asset_transfers", "{}") or "{}")
                pending_asset_transfers = pat_raw if isinstance(pat_raw, dict) else {}
            except Exception:
                pending_asset_transfers = {}

            slashed_validators: Dict[str, dict] = {}
            for sr in conn.execute("SELECT miner_address, data_json FROM slashed_validators;").fetchall():
                try:
                    slashed_validators[sr["miner_address"]] = json.loads(sr["data_json"])
                except Exception:
                    slashed_validators[sr["miner_address"]] = {"slashed": True}

            conn.execute("COMMIT;")
            return revision, {
                "chain": chain_dicts,
                "pending_transactions": pending_txs,
                "attestation_counts": attestation_counts,
                "finalized_height": finalized_height,
                "observer_pending_units": obs_pending_units,
                "pending_asset_transfers": pending_asset_transfers,
                "slashed_validators": slashed_validators,
                "snapshot_base_json": meta.get("snapshot_base_json", ""),
                "wallets": wallets,
                "nodes": nodes,
                "total_transactions": int(meta.get("total_transactions", "0")),
                "total_fees_collected": float(meta.get("total_fees_collected", "0.0")),
            }
        except Exception:
            try:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
            except Exception:
                pass
            raise
        finally:
            conn.close()

    def load_delta_state(self, since_block_index: int, expected_tip_hash: str) -> Optional[Tuple[int, dict]]:
        """
        O(Δ) incremental state loader for multi-worker concurrency.
        Verifies canonical tip hash at since_block_index to prevent fork desynchronization;
        returns None if full reload is required.
        """
        if since_block_index < 0 or not expected_tip_hash:
            return None
        conn = self._connect()
        in_tx = False
        try:
            conn.execute("BEGIN DEFERRED;")
            in_tx = True
            anchor = conn.execute(
                "SELECT hash FROM blocks WHERE block_index = ?;",
                (int(since_block_index),),
            ).fetchone()
            if not anchor or str(anchor["hash"]) != str(expected_tip_hash):
                conn.execute("COMMIT;")
                in_tx = False
                return None

            cur = conn.execute(
                "SELECT block_index, hash, previous_hash, merkle_root, timestamp, nonce, miner, version, transactions_json "
                "FROM blocks WHERE block_index > ? ORDER BY block_index ASC;",
                (int(since_block_index),),
            )
            new_block_rows = cur.fetchall()

            meta_rows = conn.execute("SELECT key, value FROM meta;").fetchall()
            meta = {r["key"]: r["value"] for r in meta_rows}
            revision = int(meta.get("state_revision", "1"))

            wallet_rows = conn.execute("SELECT address, public_key, created_at, nonce FROM wallets;").fetchall()
            wallets: Dict[str, dict] = {
                r["address"]: {
                    "public_key": r["public_key"],
                    "created_at": r["created_at"],
                    "nonce": r["nonce"],
                }
                for r in wallet_rows
            }

            node_rows = conn.execute("SELECT node_id, data_json FROM nodes;").fetchall()
            nodes: Dict[str, dict] = {}
            for r in node_rows:
                try:
                    nodes[r["node_id"]] = json.loads(r["data_json"])
                except Exception:
                    pass

            mempool_rows = conn.execute("SELECT tx_json FROM mempool ORDER BY seq ASC;").fetchall()
            pending_txs: List[dict] = []
            for r in mempool_rows:
                try:
                    pending_txs.append(json.loads(r["tx_json"]))
                except Exception:
                    pass

            att_floor = max(0, int(since_block_index) - 10)
            att_rows = conn.execute(
                """
                SELECT ba.block_index, COUNT(DISTINCT ba.miner_address) AS cnt
                FROM block_attestations ba
                INNER JOIN blocks b ON b.block_index = ba.block_index AND LOWER(ba.block_hash) = LOWER(b.hash)
                WHERE ba.block_index >= ?
                GROUP BY ba.block_index;
                """,
                (att_floor,),
            ).fetchall()
            attestation_counts: Dict[int, int] = {int(r["block_index"]): int(r["cnt"]) for r in att_rows}

            new_chain_dicts: List[dict] = []
            finalized_height = int(meta.get("finalized_height", "0"))
            for r in new_block_rows:
                b_idx = int(r["block_index"])
                new_chain_dicts.append({
                    "index": b_idx,
                    "hash": r["hash"],
                    "previous_hash": r["previous_hash"],
                    "merkle_root": r["merkle_root"],
                    "timestamp": r["timestamp"],
                    "nonce": r["nonce"],
                    "miner": r["miner"],
                    "version": r["version"],
                    "attestations_count": attestation_counts.get(b_idx, 0),
                    "finalized": b_idx <= finalized_height and finalized_height > 0,
                    "transactions": json.loads(r["transactions_json"]),
                })

            try:
                obs_pending_raw = json.loads(meta.get("observer_pending_units", "{}") or "{}")
                obs_pending_units = {str(k): int(v) for k, v in obs_pending_raw.items() if int(v) > 0}
            except Exception:
                obs_pending_units = {}

            try:
                pat_raw = json.loads(meta.get("pending_asset_transfers", "{}") or "{}")
                pending_asset_transfers = pat_raw if isinstance(pat_raw, dict) else {}
            except Exception:
                pending_asset_transfers = {}

            slashed_validators: Dict[str, dict] = {}
            for sr in conn.execute("SELECT miner_address, data_json FROM slashed_validators;").fetchall():
                try:
                    slashed_validators[sr["miner_address"]] = json.loads(sr["data_json"])
                except Exception:
                    slashed_validators[sr["miner_address"]] = {"slashed": True}

            conn.execute("COMMIT;")
            in_tx = False
            return revision, {
                "new_blocks": new_chain_dicts,
                "pending_transactions": pending_txs,
                "attestation_counts": attestation_counts,
                "finalized_height": finalized_height,
                "observer_pending_units": obs_pending_units,
                "pending_asset_transfers": pending_asset_transfers,
                "slashed_validators": slashed_validators,
                "snapshot_base_json": meta.get("snapshot_base_json", ""),
                "wallets": wallets,
                "nodes": nodes,
                "total_transactions": int(meta.get("total_transactions", "0")),
                "total_fees_collected": float(meta.get("total_fees_collected", "0.0")),
            }
        except Exception:
            if in_tx:
                try:
                    conn.execute("ROLLBACK;")
                except Exception:
                    pass
            return None
        finally:
            conn.close()

    def save_state(self, blocks_dicts: List[dict], wallets: Dict[str, dict],
                   nodes: Dict[str, dict], total_transactions: int,
                   total_fees_collected: float,
                   pending_dicts: Optional[List[dict]] = None,
                   dirty_wallets: Optional[Dict[str, dict]] = None,
                   finalized_height: Optional[int] = None,
                   removed_mempool_hashes: Optional[List[str]] = None,
                   observer_pending_units: Optional[Dict[str, int]] = None,
                   pending_asset_transfers: Optional[Dict[str, dict]] = None,
                   media_source: Optional[Callable[[str], Optional[bytes]]] = None) -> int:
        """
        Persists new blocks incrementally, synchronizes shared mempool,
        and upserts wallets/nodes inside a single ACID WAL transaction.
        """
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            cur = conn.execute("SELECT COALESCE(MAX(block_index), -1) AS max_idx FROM blocks;")
            max_idx = int(cur.fetchone()["max_idx"])

            for b in blocks_dicts:
                if int(b["index"]) > max_idx:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO blocks (
                            block_index, hash, previous_hash, merkle_root,
                            timestamp, nonce, miner, version, transactions_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            int(b["index"]),
                            str(b["hash"]),
                            str(b["previous_hash"]),
                            str(b.get("merkle_root", "")),
                            float(b["timestamp"]),
                            int(b["nonce"]),
                            str(b.get("miner", "Genesis-Validator")),
                            int(b.get("version", 2)),
                            json.dumps(b["transactions"], ensure_ascii=False),
                        ),
                    )
                    self._insert_block_media(conn, b, media_source)
                    # Index transactions in tx_lookup
                    for tx in b.get("transactions", []):
                        tx_h = str(tx.get("tx_hash") or tx.get("hash") or "")
                        if not tx_h:
                            continue
                        sender = str(tx.get("sender") or "")
                        recip = str(tx.get("recipient") or tx.get("receiver") or "")
                        amt = float(tx.get("amount") or 0.0)
                        fee = float(tx.get("fee") or 0.0)
                        ttype = str(tx.get("tx_type") or tx.get("type") or "transfer")
                        tstamp = float(tx.get("timestamp") or b["timestamp"])
                        extra = json.dumps(tx.get("extra_data") or tx.get("data") or {}, ensure_ascii=False)
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO tx_lookup (
                                tx_hash, block_index, sender, recipient, amount, fee, tx_type, timestamp, extra_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (tx_h, int(b["index"]), sender, recip, amt, fee, ttype, tstamp, extra),
                        )

            # Concurrency-safe incremental multi-worker mempool merge (never wipes unmined txs from concurrent workers)
            if pending_dicts is not None or removed_mempool_hashes:
                # 1. Remove any mempool transactions that are now confirmed in tx_lookup (mined by this or another worker)
                # Drive the lookup from the bounded pending set, not the entire transaction history.
                conn.execute("""
                    DELETE FROM mempool WHERE EXISTS (
                        SELECT 1 FROM tx_lookup WHERE tx_lookup.tx_hash = mempool.tx_hash
                    );
                """)
                # 2. Remove explicitly evicted/dropped mempool hashes (e.g. RBF eviction) and record tombstones
                if removed_mempool_hashes:
                    now_tomb = time.time()
                    for rm_h in removed_mempool_hashes:
                        if rm_h:
                            conn.execute("DELETE FROM mempool WHERE tx_hash = ?;", (str(rm_h),))
                            conn.execute(
                                "INSERT OR REPLACE INTO mempool_tombstones (tx_hash, removed_at) VALUES (?, ?);",
                                (str(rm_h).lower(), now_tomb),
                            )
                    conn.execute("DELETE FROM mempool_tombstones WHERE removed_at < ?;", (now_tomb - 3600.0,))
                # 3. Insert only unconfirmed, non-tombstoned pending transactions without deleting concurrent workers' unmined entries
                if pending_dicts:
                    # Check the merged WAL state inside the transaction. Avoid JSON
                    # encoding and AUTOINCREMENT updates for unchanged entries.
                    existing = {r[0] for r in conn.execute("SELECT tx_hash FROM mempool")}
                    candidates = []
                    seen_cand = set()
                    for p_tx in pending_dicts:
                        tx_h = str(p_tx.get("tx_hash") or "")
                        if not tx_h or tx_h in existing or tx_h in seen_cand:
                            continue
                        seen_cand.add(tx_h)
                        candidates.append((tx_h, p_tx))
                    if candidates:
                        mined_set = set()
                        tombstoned_set = set()
                        chunk_size = 400
                        for off in range(0, len(candidates), chunk_size):
                            batch = candidates[off:off + chunk_size]
                            placeholders = ",".join("?" for _ in batch)
                            raw_hashes = [h for h, _ in batch]
                            low_hashes = [h.lower() for h in raw_hashes]
                            for row in conn.execute(
                                f"SELECT tx_hash FROM tx_lookup WHERE tx_hash IN ({placeholders});",
                                raw_hashes,
                            ).fetchall():
                                mined_set.add(row[0])
                            for row in conn.execute(
                                f"SELECT tx_hash FROM mempool_tombstones WHERE tx_hash IN ({placeholders});",
                                low_hashes,
                            ).fetchall():
                                tombstoned_set.add(row[0])
                        to_insert = [
                            (tx_h, json.dumps(p_tx, ensure_ascii=False), float(p_tx.get("timestamp", time.time())))
                            for tx_h, p_tx in candidates
                            if tx_h not in mined_set and tx_h.lower() not in tombstoned_set
                        ]
                        if to_insert:
                            conn.executemany(
                                "INSERT OR IGNORE INTO mempool (tx_hash, tx_json, created_at) VALUES (?, ?, ?);",
                                to_insert,
                            )

            # A stale receiver placeholder must not erase a registered key or its nonce.
            wallets_to_upsert = dirty_wallets if dirty_wallets is not None else wallets
            for addr, w_info in wallets_to_upsert.items():
                if not isinstance(w_info, dict):
                    continue
                conn.execute(
                    """
                    INSERT INTO wallets (address, public_key, created_at, nonce)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(address) DO UPDATE SET
                        public_key = excluded.public_key, created_at = excluded.created_at,
                        nonce = excluded.nonce
                    WHERE excluded.public_key != '' OR wallets.public_key = '';
                    """,
                    (
                        str(addr),
                        str(w_info.get("public_key", "")),
                        float(w_info.get("created_at", time.time())),
                        int(w_info.get("nonce", 0)),
                    ),
                )

            # Upsert nodes without wiping peers registered concurrently on other workers via save_nodes_only()
            for nid, n_info in nodes.items():
                conn.execute(
                    """
                    INSERT INTO nodes (node_id, data_json, last_seen)
                    VALUES (?, ?, ?)
                    ON CONFLICT(node_id) DO UPDATE SET
                        data_json = excluded.data_json, last_seen = excluded.last_seen
                    WHERE nodes.data_json != excluded.data_json OR nodes.last_seen != excluded.last_seen;
                    """,
                    (
                        str(nid),
                        json.dumps(n_info, ensure_ascii=False),
                        float(n_info.get("last_seen", time.time())),
                    ),
                )

            rev_row = conn.execute("SELECT value FROM meta WHERE key = 'state_revision';").fetchone()
            next_rev = (int(rev_row["value"]) if rev_row else 0) + 1

            metadata = {
                "total_transactions": str(int(total_transactions)),
                "total_fees_collected": str(float(total_fees_collected)),
                "state_revision": str(next_rev),
            }
            if finalized_height is not None:
                fin_row = conn.execute("SELECT value FROM meta WHERE key = 'finalized_height';").fetchone()
                prev_fin = int(fin_row["value"]) if fin_row else 0
                next_fin = max(prev_fin, int(finalized_height))
                metadata["finalized_height"] = str(next_fin)
            if observer_pending_units is not None:
                clean_obs = {str(k): int(v) for k, v in observer_pending_units.items() if int(v) > 0}
                metadata["observer_pending_units"] = json.dumps(clean_obs, sort_keys=True)
            if pending_asset_transfers is not None:
                metadata["pending_asset_transfers"] = json.dumps(pending_asset_transfers, sort_keys=True)
            conn.executemany("""
                INSERT INTO meta (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                WHERE meta.value != excluded.value;
            """, metadata.items())
            conn.execute("COMMIT;")
            return next_rev
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    @staticmethod
    def _insert_block_media(conn, block: dict, media_source) -> None:
        """Writes a block's photo bytes in the open transaction. Raises if any are missing or do not match."""
        for media_id, size in block_media_refs(block):
            row = conn.execute("SELECT size FROM chain_media WHERE media_id = ?", (media_id,)).fetchone()
            if row is None:
                data = media_source(media_id) if media_source else None
                if not media_matches(data, media_id, size):
                    raise ValueError(f"photo {media_id[:12]} of block #{block['index']} is missing or damaged")
                conn.execute(
                    "INSERT INTO chain_media (media_id, bytes, size, first_block) VALUES (?, ?, ?, ?)",
                    (media_id, data, size, int(block["index"])),
                )
            elif int(row["size"]) != size:
                raise ValueError(f"photo {media_id[:12]} of block #{block['index']} has the wrong size")
            conn.execute(
                "INSERT OR IGNORE INTO block_media (block_index, media_id) VALUES (?, ?)",
                (int(block["index"]), media_id),
            )

    def get_chain_media(self, media_id: str) -> Optional[bytes]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT bytes FROM chain_media WHERE media_id = ?", (str(media_id),)).fetchone()
            return bytes(row["bytes"]) if row else None
        finally:
            conn.close()

    def has_chain_media(self, media_id: str, size: int) -> bool:
        conn = self._connect()
        try:
            row = conn.execute("SELECT size FROM chain_media WHERE media_id = ?", (str(media_id),)).fetchone()
            return row is not None and int(row["size"]) == size
        finally:
            conn.close()

    def is_block_saved(self, block_index: int, block_hash: str) -> bool:
        conn = self._connect()
        try:
            row = conn.execute("SELECT hash FROM blocks WHERE block_index = ?", (int(block_index),)).fetchone()
            return row is not None and str(row["hash"]) == str(block_hash)
        except sqlite3.Error:
            return False
        finally:
            conn.close()

    def save_nodes_only(self, nodes: Dict[str, dict]):
        """Fast O(1) persistence for P2P node heartbeats without rewriting blocks or incrementing full chain revision."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            # Upsert nodes without wiping peers registered concurrently on other workers via save_nodes_only()
            for nid, n_info in nodes.items():
                conn.execute(
                    """
                    INSERT OR REPLACE INTO nodes (node_id, data_json, last_seen)
                    VALUES (?, ?, ?);
                    """,
                    (
                        str(nid),
                        json.dumps(n_info, ensure_ascii=False),
                        float(n_info.get("last_seen", time.time())),
                    ),
                )
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def delete_nodes(self, node_ids: List[str]) -> int:
        """Removes pruned stale node rows from SQLite."""
        clean_ids = [str(nid) for nid in (node_ids or []) if nid]
        if not clean_ids:
            return 0
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            deleted = 0
            chunk_size = 400
            for off in range(0, len(clean_ids), chunk_size):
                batch = clean_ids[off:off + chunk_size]
                placeholders = ",".join("?" for _ in batch)
                cur = conn.execute(
                    f"DELETE FROM nodes WHERE node_id IN ({placeholders});",
                    batch,
                )
                deleted += max(0, int(cur.rowcount or 0))
            conn.execute("COMMIT;")
            return deleted
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def load_nodes_only(self) -> Dict[str, dict]:
        """Reads the latest P2P node telemetry table directly from SQLite WAL."""
        conn = self._connect()
        try:
            node_rows = conn.execute("SELECT node_id, data_json FROM nodes;").fetchall()
            nodes: Dict[str, dict] = {}
            for r in node_rows:
                try:
                    nodes[r["node_id"]] = json.loads(r["data_json"])
                except Exception:
                    pass
            return nodes
        except Exception:
            return {}
        finally:
            conn.close()

    def record_attestation(self, block_index: int, node_id: str, miner_address: str,
                           block_hash: str, signature: str, timestamp: float) -> Tuple[bool, int]:
        """Records a cryptographic validator block attestation if not already submitted by this node."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            existing = conn.execute(
                "SELECT 1 FROM block_attestations WHERE block_index = ? AND (node_id = ? OR miner_address = ?);",
                (int(block_index), str(node_id), str(miner_address)),
            ).fetchone()
            inserted = False
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO block_attestations (
                        block_index, node_id, miner_address, block_hash, signature, timestamp
                    ) VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (int(block_index), str(node_id), str(miner_address), str(block_hash), str(signature), float(timestamp)),
                )
                rev_row = conn.execute("SELECT value FROM meta WHERE key = 'state_revision';").fetchone()
                next_rev = (int(rev_row["value"]) if rev_row else 0) + 1
                conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('state_revision', ?);", (str(next_rev),))
                inserted = True
            cnt_row = conn.execute(
                "SELECT COUNT(DISTINCT miner_address) AS cnt FROM block_attestations WHERE block_index = ? AND LOWER(block_hash) = LOWER(?);",
                (int(block_index), str(block_hash)),
            ).fetchone()
            conn.execute("COMMIT;")
            return inserted, int(cnt_row["cnt"]) if cnt_row else 0
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def get_validator_attestations(self, miner_address: str, block_index: int) -> List[str]:
        """Read-only lookup of hashes previously attested by a validator at a given block height."""
        conn = self._connect()
        try:
            return [r["block_hash"] for r in conn.execute(
                "SELECT block_hash FROM attestation_ledger WHERE miner_address = ? AND block_index = ?;",
                (str(miner_address), int(block_index)),
            ).fetchall()]
        finally:
            conn.close()

    def get_validator_attestation_proofs(self, miner_address: str, block_index: int) -> List[dict]:
        """Read-only lookup of signed attestation proofs previously recorded for equivocation evidence."""
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT node_id, block_hash, timestamp_str, signature FROM attestation_ledger WHERE miner_address = ? AND block_index = ?;",
                (str(miner_address), int(block_index)),
            ).fetchall()
            return [
                {
                    "node_id": r["node_id"],
                    "block_hash": r["block_hash"],
                    "timestamp": r["timestamp_str"],
                    "signature": r["signature"],
                }
                for r in rows if r["signature"]
            ]
        finally:
            conn.close()

    def record_validator_attestation(
        self,
        miner_address: str,
        block_index: int,
        block_hash: str,
        node_id: str = "",
        timestamp_str: str = "",
        signature: str = "",
    ) -> List[str]:
        """F-03: Persist every (wallet, height, hash, proof) a validator signed; returns previously signed hashes for that height."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            prev = [r["block_hash"] for r in conn.execute(
                "SELECT block_hash FROM attestation_ledger WHERE miner_address = ? AND block_index = ?;",
                (str(miner_address), int(block_index)),
            ).fetchall()]
            conn.execute(
                """
                INSERT OR IGNORE INTO attestation_ledger (
                    miner_address, block_index, block_hash, node_id, timestamp_str, signature
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    str(miner_address),
                    int(block_index),
                    str(block_hash).lower(),
                    str(node_id or ""),
                    str(timestamp_str or ""),
                    str(signature or ""),
                ),
            )
            if signature:
                conn.execute(
                    """
                    UPDATE attestation_ledger
                    SET node_id = ?, timestamp_str = ?, signature = ?
                    WHERE miner_address = ? AND block_index = ? AND block_hash = ? AND signature = '';
                    """,
                    (
                        str(node_id or ""),
                        str(timestamp_str or ""),
                        str(signature),
                        str(miner_address),
                        int(block_index),
                        str(block_hash).lower(),
                    ),
                )
            conn.execute("COMMIT;")
            return prev
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def save_mempool_tombstones(self, tx_hashes: List[str], ttl_seconds: float = 3600.0) -> None:
        """Persists removed/evicted mempool tx hashes with TTL pruning so stale workers cannot re-admit them."""
        if not tx_hashes:
            return
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute("DELETE FROM mempool_tombstones WHERE removed_at < ?;", (now - float(ttl_seconds),))
            conn.executemany(
                "INSERT OR REPLACE INTO mempool_tombstones (tx_hash, removed_at) VALUES (?, ?);",
                [(str(h).lower(), now) for h in tx_hashes if h],
            )
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def load_mempool_tombstones(self, ttl_seconds: float = 3600.0) -> set:
        """Loads active mempool tombstone hashes within TTL."""
        cutoff = time.time() - float(ttl_seconds)
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT tx_hash FROM mempool_tombstones WHERE removed_at >= ?;",
                (cutoff,),
            ).fetchall()
            return {r["tx_hash"] for r in rows}
        finally:
            conn.close()

    def save_snapshot_base(self, snapshot_base: Optional[dict]) -> None:
        """Persists verified _snapshot_base in SQLite meta so fast-synced state survives restarts."""
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            if snapshot_base is None:
                conn.execute("DELETE FROM meta WHERE key = 'snapshot_base_json';")
            else:
                serializable = {}
                for k, v in snapshot_base.items():
                    if isinstance(v, set):
                        if k == "bridge_unlock_keys":
                            serializable[k] = sorted(f"{h}:{'' if li is None else li}" for (h, li) in v)
                        else:
                            serializable[k] = sorted(v)
                    else:
                        serializable[k] = v
                conn.execute(
                    "INSERT OR REPLACE INTO meta (key, value) VALUES ('snapshot_base_json', ?);",
                    (json.dumps(serializable),),
                )
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def load_snapshot_base(self) -> Optional[dict]:
        """Restores verified _snapshot_base from SQLite meta if previously applied."""
        conn = self._connect()
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = 'snapshot_base_json';").fetchone()
            if not row or not row["value"]:
                return None
            raw = json.loads(row["value"])
            if not isinstance(raw, dict):
                return None
            for set_k in ("used_signatures", "burned_wallets", "rewarded_wallets", "slashed_validators"):
                if set_k in raw and isinstance(raw[set_k], list):
                    raw[set_k] = set(raw[set_k])
            if "bridge_unlock_keys" in raw and isinstance(raw["bridge_unlock_keys"], list):
                parsed_bk = set()
                for item in raw["bridge_unlock_keys"]:
                    if isinstance(item, str) and ":" in item:
                        eh, li_s = item.rsplit(":", 1)
                        parsed_bk.add((eh.strip().lower(), int(li_s) if li_s.strip() != "" else None))
                raw["bridge_unlock_keys"] = parsed_bk
            return raw
        except Exception:
            return None
        finally:
            conn.close()

    def save_slashed_validator(self, miner_address: str, info: dict) -> None:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            conn.execute(
                "INSERT OR REPLACE INTO slashed_validators (miner_address, data_json) VALUES (?, ?);",
                (str(miner_address), json.dumps(info)),
            )
            rev_row = conn.execute("SELECT value FROM meta WHERE key = 'state_revision';").fetchone()
            next_rev = (int(rev_row["value"]) if rev_row else 0) + 1
            conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('state_revision', ?);", (str(next_rev),))
            conn.execute("COMMIT;")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def load_slashed_validators(self) -> Dict[str, dict]:
        conn = self._connect()
        try:
            out: Dict[str, dict] = {}
            for r in conn.execute("SELECT miner_address, data_json FROM slashed_validators;").fetchall():
                try:
                    out[r["miner_address"]] = json.loads(r["data_json"])
                except Exception:
                    out[r["miner_address"]] = {"slashed": True}
            return out
        finally:
            conn.close()

    def get_block_attestations(self, block_index: int) -> List[dict]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT block_index, node_id, miner_address, block_hash, signature, timestamp "
                "FROM block_attestations WHERE block_index = ? ORDER BY timestamp ASC;",
                (int(block_index),),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def get_transactions_for_address(self, address: str, limit: int = 100) -> List[dict]:
        """Retrieve direct and royalty activity, ordered newest first."""
        try:
            safe_limit = max(1, min(int(limit), 200))
        except (TypeError, ValueError):
            safe_limit = 100
        if self._json_lookup:
            # Match the indexed JSON expressions, including redirected room payouts.
            branches = ["SELECT rowid FROM tx_lookup WHERE sender = ?",
                        "SELECT rowid FROM tx_lookup WHERE recipient = ?"]
            branches.extend(
                "SELECT rowid FROM tx_lookup WHERE "
                f"(CASE WHEN json_valid(extra_json) THEN json_extract(extra_json, '$.{field}') END) COLLATE NOCASE = ?"
                for field in _ACTIVITY_FIELDS
            )
            participants = "rowid IN (" + " UNION ".join(branches) + ")"
            values = (address,) * len(_ACTIVITY_FIELDS)
        else:
            safe_addr = str(address or "").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            values = tuple(f'%"{field}":{space}"{safe_addr}"%' for field in _ACTIVITY_FIELDS for space in ("", " "))
            participants = "sender = ? OR recipient = ?" + " OR extra_json LIKE ? ESCAPE '\\'" * len(values)
        conn = self._connect()
        try:
            cur = conn.execute(
                f"""
                SELECT tx_hash, block_index, sender, recipient, amount, fee, tx_type, timestamp, extra_json
                FROM tx_lookup
                WHERE {participants}
                ORDER BY block_index DESC, timestamp DESC
                LIMIT ?;
                """,
                (address, address, *values, safe_limit),
            )
            rows = cur.fetchall()
            results = []
            for r in rows:
                try:
                    extra = json.loads(r["extra_json"])
                except Exception:
                    extra = {}
                results.append({
                    "tx_hash": r["tx_hash"],
                    "block_index": r["block_index"],
                    "sender": r["sender"],
                    "recipient": r["recipient"],
                    "receiver": r["recipient"],
                    "amount": r["amount"],
                    "fee": r["fee"],
                    "type": r["tx_type"],
                    "tx_type": r["tx_type"],
                    "timestamp": r["timestamp"],
                    "extra_data": extra,
                })
            return results
        finally:
            conn.close()

    def get_transaction_by_hash(self, tx_hash: str) -> Optional[dict]:
        """Instant O(1) indexed lookup of any transaction by tx_hash."""
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                SELECT tx_hash, block_index, sender, recipient, amount, fee, tx_type, timestamp, extra_json
                FROM tx_lookup
                WHERE tx_hash = ?;
                """,
                (tx_hash,),
            )
            r = cur.fetchone()
            if not r:
                return None
            try:
                extra = json.loads(r["extra_json"])
            except Exception:
                extra = {}
            return {
                "tx_hash": r["tx_hash"],
                "block_index": r["block_index"],
                "sender": r["sender"],
                "recipient": r["recipient"],
                "amount": r["amount"],
                "fee": r["fee"],
                "type": r["tx_type"],
                "tx_type": r["tx_type"],
                "timestamp": r["timestamp"],
                "extra_data": extra,
            }
        finally:
            conn.close()

    def get_block_by_index(self, block_index: int) -> Optional[dict]:
        """Instant O(1) indexed lookup of any block by block_index from SQLite."""
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                SELECT block_index, hash, previous_hash, merkle_root, timestamp, nonce, miner, version, transactions_json
                FROM blocks
                WHERE block_index = ?;
                """,
                (block_index,),
            )
            r = cur.fetchone()
            if not r:
                return None
            try:
                txs = json.loads(r["transactions_json"])
            except Exception:
                txs = []
            return {
                "index": int(r["block_index"]),
                "hash": r["hash"],
                "previous_hash": r["previous_hash"],
                "merkle_root": r["merkle_root"],
                "timestamp": r["timestamp"],
                "nonce": r["nonce"],
                "miner": r["miner"],
                "version": r["version"],
                "transactions": txs,
            }
        finally:
            conn.close()

    def get_recent_blocks(self, limit: int = 20, offset: int = 0) -> List[dict]:
        """Fetch range of recent blocks directly from SQLite indexed by block_index DESC."""
        conn = self._connect()
        try:
            cur = conn.execute(
                """
                SELECT block_index, hash, previous_hash, merkle_root, timestamp, nonce, miner, version, transactions_json
                FROM blocks
                ORDER BY block_index DESC
                LIMIT ? OFFSET ?;
                """,
                (max(1, min(limit, 100)), max(0, offset)),
            )
            results = []
            for r in cur.fetchall():
                try:
                    txs = json.loads(r["transactions_json"])
                except Exception:
                    txs = []
                results.append({
                    "index": int(r["block_index"]),
                    "hash": r["hash"],
                    "previous_hash": r["previous_hash"],
                    "merkle_root": r["merkle_root"],
                    "timestamp": r["timestamp"],
                    "nonce": r["nonce"],
                    "miner": r["miner"],
                    "version": r["version"],
                    "transactions": txs,
                })
            return results
        finally:
            conn.close()
