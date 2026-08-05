"""Persistent storage: settings, activity log and the video hash cache."""

import json
import logging
import threading
import sqlite3
from pathlib import Path
from datetime import datetime

from . import config

log = logging.getLogger(__name__)


class Settings:
    """Thin JSON-backed settings store with defaults."""

    def __init__(self, path=config.CONFIG_FILE):
        self.path = Path(path)
        self.data = dict(config.DEFAULTS)
        self.load()

    def load(self):
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text()))
            except Exception:
                pass

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, indent=2))
        except Exception as e:
            log.warning("Cannot save settings: %s", e)

    def __getitem__(self, k):
        return self.data.get(k, config.DEFAULTS.get(k))

    def __setitem__(self, k, v):
        self.data[k] = v


class ActivityLog:
    """In-memory + JSON-persisted history of scan / delete / export events."""

    MAX = 300

    def __init__(self, path=config.ACTIVITY_LOG):
        self.path = Path(path)
        self.entries = []
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text())
                if isinstance(data, list):
                    self.entries = data[-self.MAX:]
        except Exception:
            self.entries = []

    def add(self, kind, message, **meta):
        entry = {
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "kind": kind,
            "message": message,
        }
        entry.update(meta)
        self.entries.append(entry)
        self.entries = self.entries[-self.MAX:]
        try:
            self.path.write_text(json.dumps(self.entries, indent=2))
        except Exception as e:
            log.warning("Cannot write activity log: %s", e)
        return entry

    def clear(self):
        self.entries = []
        try:
            if self.path.exists():
                self.path.unlink()
        except Exception:
            pass


class VideoCacheDB:
    """SQLite cache of computed video signatures (WAL, thread-safe)."""

    N = 7  # hashes per frame position

    def __init__(self, db_path=config.DB_FILE):
        self.con = sqlite3.connect(db_path, check_same_thread=False)
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA synchronous=NORMAL")
        self.con.execute("PRAGMA cache_size=-64000")
        self.con.execute("PRAGMA temp_store=MEMORY")
        self.con.execute("PRAGMA busy_timeout=10000")
        self._lock = threading.Lock()
        self._create_schema()
        self._migrate()

    def _create_schema(self):
        self.con.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                path      TEXT PRIMARY KEY,
                mtime     REAL NOT NULL,
                size      INTEGER NOT NULL,
                duration  INTEGER NOT NULL,
                width     INTEGER DEFAULT 0,
                height    INTEGER DEFAULT 0,
                h1 TEXT, h2 TEXT, h3 TEXT, h4 TEXT, h5 TEXT, h6 TEXT, h7 TEXT,
                hd1 TEXT, hd2 TEXT, hd3 TEXT, hd4 TEXT, hd5 TEXT, hd6 TEXT, hd7 TEXT,
                ha1 TEXT, ha2 TEXT, ha3 TEXT, ha4 TEXT, ha5 TEXT, ha6 TEXT, ha7 TEXT,
                bitrate   INTEGER DEFAULT 0,
                codec     TEXT DEFAULT "",
                has_audio INTEGER DEFAULT -1,
                hist      TEXT DEFAULT "",
                db_ver    INTEGER DEFAULT 10
            )""")
        self.con.execute("CREATE INDEX IF NOT EXISTS idx_dur ON videos(duration)")
        self.con.execute("CREATE INDEX IF NOT EXISTS idx_size ON videos(size)")
        self.con.commit()

    def _migrate(self):
        """Add columns missing from older DB versions (non-destructive)."""
        cur = self.con.execute("PRAGMA table_info(videos)")
        existing = {row[1] for row in cur.fetchall()}
        new_cols = {
            "h6": "TEXT", "h7": "TEXT",
            "hd1": "TEXT", "hd2": "TEXT", "hd3": "TEXT",
            "hd4": "TEXT", "hd5": "TEXT", "hd6": "TEXT", "hd7": "TEXT",
            "ha1": "TEXT", "ha2": "TEXT", "ha3": "TEXT",
            "ha4": "TEXT", "ha5": "TEXT", "ha6": "TEXT", "ha7": "TEXT",
            "bitrate": "INTEGER DEFAULT 0",
            "codec": "TEXT DEFAULT ''",
            "has_audio": "INTEGER DEFAULT -1",
            "hist":      "TEXT DEFAULT ''",
            "db_ver": "INTEGER DEFAULT 10",
        }
        for col, typ in new_cols.items():
            if col not in existing:
                try:
                    self.con.execute(f"ALTER TABLE videos ADD COLUMN {col} {typ}")
                except Exception:
                    pass
        self.con.commit()

    def _select_cols(self):
        return (
            "size,duration,width,height,"
            "h1,h2,h3,h4,h5,h6,h7,"
            "hd1,hd2,hd3,hd4,hd5,hd6,hd7,"
            "ha1,ha2,ha3,ha4,ha5,ha6,ha7,"
            "bitrate,codec,has_audio,hist"
        )

    def get(self, path: str, mtime: float):
        with self._lock:
            try:
                cur = self.con.execute(
                    f"SELECT {self._select_cols()} FROM videos WHERE path=? AND mtime=?",
                    (path, mtime))
                row = cur.fetchone()
            except Exception:
                return None
        if not row:
            return None
        size, dur, w, h = row[0], row[1], row[2], row[3]
        ph = [x for x in row[4:11]  if x]
        dh = [x for x in row[11:18] if x]
        ah = [x for x in row[18:25] if x]
        bitrate, codec, has_audio = row[25], row[26] or "", row[27]
        try:
            hist = json.loads(row[28]) if row[28] else None
        except Exception:
            hist = None
        return size, dur, w, h, ph, dh, ah, bitrate, codec, has_audio, hist

    def upsert_batch(self, rows):
        def _pad(lst, n):
            return (lst + [None] * n)[:n]
        prepared = []
        for r in rows:
            p, mt, sz, d, w, h, ph, dh, ah, br, codec, haudio, hist = r
            hist_json = json.dumps(hist) if hist else ""
            prepared.append((
                p, mt, sz, d, w, h,
                *_pad(ph, self.N), *_pad(dh, self.N), *_pad(ah, self.N),
                br, codec, haudio, hist_json, config.DB_VERSION))
        ph_cols = ",".join(f"h{i}" for i in range(1, self.N + 1))
        dh_cols = ",".join(f"hd{i}" for i in range(1, self.N + 1))
        ah_cols = ",".join(f"ha{i}" for i in range(1, self.N + 1))
        q = (f"REPLACE INTO videos "
             f"(path,mtime,size,duration,width,height,"
             f"{ph_cols},{dh_cols},{ah_cols},"
             f"bitrate,codec,has_audio,hist,db_ver) "
             f"VALUES ({','.join(['?'] * (6 + self.N * 3 + 5))})")
        with self._lock:
            try:
                self.con.executemany(q, prepared)
            finally:
                self.con.commit()

    def db_count(self) -> int:
        try:
            return self.con.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        except Exception:
            return 0

    def purge_missing(self) -> int:
        try:
            cur = self.con.execute("SELECT path FROM videos")
            stale = [r[0] for r in cur.fetchall() if not Path(r[0]).exists()]
        except Exception:
            return 0
        if stale:
            with self._lock:
                try:
                    self.con.executemany("DELETE FROM videos WHERE path=?",
                                         [(p,) for p in stale])
                finally:
                    self.con.commit()
        return len(stale)

    def close(self):
        try:
            with self._lock:
                self.con.commit()
                self.con.close()
        except Exception:
            pass
