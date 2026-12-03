"""SQLite store: one row per (group, config identity)."""
from __future__ import annotations

import datetime as dt
import sqlite3
import time
from pathlib import Path

from . import config as C
from .extract import identity

SCHEMA = """
CREATE TABLE IF NOT EXISTS configs (
  grp        TEXT NOT NULL,
  uid        TEXT NOT NULL,      -- identity key of the node
  uri        TEXT NOT NULL,      -- full URI currently representing it
  scheme     TEXT NOT NULL,
  source     TEXT,
  status     TEXT NOT NULL DEFAULT 'new',   -- new | ok | dead
  ping_ms    INTEGER,                       -- -1 == failed test
  first_seen INTEGER NOT NULL,
  last_seen  INTEGER NOT NULL,
  last_test  INTEGER,
  PRIMARY KEY (grp, uid)
);
CREATE TABLE IF NOT EXISTS meta (
  grp TEXT PRIMARY KEY,
  last_collect INTEGER,
  last_export  INTEGER,
  note TEXT
);
"""


class Store:
    def __init__(self, path: Path | None = None):
        C.ensure_dirs()
        self.db = sqlite3.connect(str(path or C.DB_FILE))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # -- writes -----------------------------------------------------------
    def upsert(self, grp: str, uris: list[str], source: str | None = None) -> int:
        now = int(time.time())
        added = 0
        for uri in uris:
            uid = "|".join(str(x) for x in identity(uri))
            row = self.db.execute(
                "SELECT uri FROM configs WHERE grp=? AND uid=?", (grp, uid)
            ).fetchone()
            if row is None:
                self.db.execute(
                    "INSERT INTO configs(grp,uid,uri,scheme,source,status,first_seen,last_seen)"
                    " VALUES(?,?,?,?,?,'new',?,?)",
                    (grp, uid, uri, uri.split("://", 1)[0].lower(), source, now, now),
                )
                added += 1
            else:
                self.db.execute(
                    "UPDATE configs SET uri=?, last_seen=?, source=COALESCE(?, source)"
                    " WHERE grp=? AND uid=?",
                    (uri, now, source, grp, uid),
                )
        self.db.commit()
        return added

    def clear(self, grp: str) -> int:
        cur = self.db.execute("DELETE FROM configs WHERE grp=?", (grp,))
        self.db.commit()
        return cur.rowcount

    def set_result(self, grp: str, uid: str, ping: int) -> None:
        self.db.execute(
            "UPDATE configs SET ping_ms=?, status=?, last_test=? WHERE grp=? AND uid=?",
            (ping, "ok" if ping >= 0 else "dead", int(time.time()), grp, uid),
        )
        self.db.commit()

    def prune_dead(self, grp: str) -> int:
        cur = self.db.execute(
            "DELETE FROM configs WHERE grp=? AND status='dead'", (grp,)
        )
        self.db.commit()
        return cur.rowcount

    def prune_older_than(self, grp: str, hours: float) -> int:
        cutoff = int(time.time() - hours * 3600)
        cur = self.db.execute(
            "DELETE FROM configs WHERE grp=? AND last_seen < ?", (grp, cutoff)
        )
        self.db.commit()
        return cur.rowcount

    def refresh_stale(self, grp: str, hours: float) -> int:
        """Nodes whose last successful test is older than `hours` go back to
        'new' so the next test pass re-validates them (or drops them)."""
        cutoff = int(time.time() - hours * 3600)
        cur = self.db.execute(
            "UPDATE configs SET status='new' WHERE grp=? AND status='ok'"
            " AND (last_test IS NULL OR last_test < ?)",
            (grp, cutoff),
        )
        self.db.commit()
        return cur.rowcount

    def mark_group_dead(self, grp: str) -> None:
        """Wave mode: everything currently stored is treated as stale until retested."""
        self.db.execute(
            "UPDATE configs SET status='dead', ping_ms=-1 WHERE grp=? AND status='ok'",
            (grp,),
        )
        self.db.commit()

    # -- reads ------------------------------------------------------------
    def uris(self, grp: str, only_ok: bool = False) -> list[str]:
        q = "SELECT uri FROM configs WHERE grp=?"
        if only_ok:
            q += " AND status='ok'"
        q += " ORDER BY last_seen DESC"
        return [r["uri"] for r in self.db.execute(q, (grp,))]

    def rows(self, grp: str) -> list[sqlite3.Row]:
        return list(self.db.execute(
            "SELECT * FROM configs WHERE grp=? ORDER BY last_seen DESC", (grp,)))

    def pending_test(self, grp: str, limit: int = 0) -> list[sqlite3.Row]:
        q = ("SELECT * FROM configs WHERE grp=? AND (status='new' OR last_test IS NULL)"
             " ORDER BY last_seen DESC")
        if limit:
            q += f" LIMIT {int(limit)}"
        return list(self.db.execute(q, (grp,)))

    def all_ok(self) -> list[sqlite3.Row]:
        return list(self.db.execute(
            "SELECT * FROM configs WHERE status='ok' ORDER BY grp, last_seen DESC"))

    def groups(self) -> list[str]:
        return [r["grp"] for r in self.db.execute(
            "SELECT DISTINCT grp FROM configs ORDER BY grp")]

    def stats(self, grp: str | None = None) -> dict:
        q = "SELECT grp, status, COUNT(*) n FROM configs"
        args: tuple = ()
        if grp:
            q += " WHERE grp=?"
            args = (grp,)
        q += " GROUP BY grp, status"
        out: dict[str, dict] = {}
        for r in self.db.execute(q, args):
            out.setdefault(r["grp"], {})[r["status"]] = r["n"]
        return out

    def touch(self, grp: str, note: str = "") -> None:
        self.db.execute(
            "INSERT INTO meta(grp,last_collect,note) VALUES(?,?,?)"
            " ON CONFLICT(grp) DO UPDATE SET last_collect=excluded.last_collect,"
            " note=excluded.note",
            (grp, int(time.time()), note),
        )
        self.db.commit()

    def last_collect(self, grp: str) -> int:
        r = self.db.execute("SELECT last_collect FROM meta WHERE grp=?", (grp,)).fetchone()
        return int(r["last_collect"]) if r and r["last_collect"] else 0

    def close(self) -> None:
        self.db.close()


def now_iso(ts: int | None = None) -> str:
    ts = ts or int(time.time())
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat()
