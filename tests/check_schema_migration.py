#!/usr/bin/env python3
"""
tests/check_schema_migration.py  v5.0
v5.0  2026-12-27  OTV5 r231 (SCHEMA.3; REC-20261129-4 + REC-20261129-2) — new. trades.db's migration cannot leave
      a column missing in silence, and the daily-cap rows are read in rowid order.

Drives the REAL database/trade_logger.TradeLogger on scratch stores. A recording proxy stands in for sqlite3.connect
inside the module only (every statement still runs on a real SQLite connection), so the gate sees what the
migration asked for and can inject the two errors that matter: "database is locked" and "duplicate column name".

  S1  a fresh trades.db (the base SCHEMA only, as after a configure.sh mode switch) migrates to every column; a
      second construction issues ZERO ALTERs (one PRAGMA, only the missing columns)
  S2  a store held under a write lock by another connection: construction RAISES RuntimeError naming the missing
      columns and logs ERROR "MIGRATION FAILED" (r228 swallowed the lock, opened the store with the columns
      missing, and update_current_premium then raised on every tick)
  S3  "duplicate column name" (another process added it first) is the only error passed: the store opens, nothing
      raised, the column present
  S4  a transient "database is locked" on one column is retried and the column is added; nothing raised
  S5  the migration connects with MIGRATION_BUSY_S (30 s); MIGRATION_TRIES is 3; both module constants, no env key
  S6  on the migrated store a position opens, its premium updates (max_premium_seen) and its filled exit books
      closed with its P&L (the path a missing column broke)
  S7  REC-20261129-2: _closed_today_rows reads ORDER BY rowid and returns the day's closed rows in rowid order;
      realized_pnl_today is the same number as before
Born red on r230 at S1 (every migration column re-ALTERed on a complete store), S2, S5, S7;
S3, S4 and S6 are controls.
Run:  python3 tests/check_schema_migration.py
"""
import logging
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TMP = tempfile.mkdtemp(prefix="check_schema_migration_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))
os.environ.setdefault("OT_INSTRUMENT", "QQQ")

import database.trade_logger as TL                             # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


_REAL_CONNECT = sqlite3.connect
LOG = {"sql": [], "kw": [], "inject": {}}


class _Proxy:
    def __init__(self, conn):
        object.__setattr__(self, "_c", conn)

    def __setattr__(self, n, v):                                # row_factory and friends land on the real one
        setattr(self._c, n, v)

    def execute(self, sql, *a):
        LOG["sql"].append(sql)
        for key, errs in list(LOG["inject"].items()):
            if key in sql and errs:
                raise sqlite3.OperationalError(errs.pop(0))
        return self._c.execute(sql, *a)

    def __getattr__(self, n):
        return getattr(self._c, n)

    def __enter__(self):
        return self._c.__enter__()

    def __exit__(self, *a):
        return self._c.__exit__(*a)


class _SQ:
    """the module's sqlite3, with connect recorded"""
    def __getattr__(self, n):
        return getattr(sqlite3, n)

    @staticmethod
    def connect(*a, **kw):
        LOG["kw"].append(kw)
        return _Proxy(_REAL_CONNECT(*a, **kw))


TL.sqlite3 = _SQ()


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, r):
        self.lines.append((r.levelname, r.getMessage()))


def fresh(name):
    p = os.path.join(_TMP, name)
    c = _REAL_CONNECT(p)
    c.executescript(TL.TradeLogger.SCHEMA)
    c.commit()
    c.close()
    return p


def cols(p):
    c = _REAL_CONNECT(p)
    try:
        return {r[1] for r in c.execute("PRAGMA table_info(trades)")}
    finally:
        c.close()


def alters():
    return [s for s in LOG["sql"] if s.strip().upper().startswith("ALTER TABLE")]


print("check_schema_migration — r231 (SCHEMA.3)")
base_cols = cols(fresh("base.db"))

# S1
try:
    p = fresh("s1.db")
    LOG["sql"].clear()
    TL.TradeLogger(db_path=p, paper_trading=True)
    n1 = len(alters())
    have = cols(p)
    LOG["sql"].clear()
    TL.TradeLogger(db_path=p, paper_trading=True)
    n2 = len(alters())
    need = {"max_premium_seen", "live_exit_state", "exit_fill_ids", "lineage", "after_cap"}
    check("S1 a fresh store migrates to every column (%d ALTERs); a complete store issues ZERO ALTERs" % n1,
          n1 > 30 and need <= have and n2 == 0, "first=%d second=%d missing=%s" % (n1, n2, sorted(need - have)))
except Exception as exc:                                       # noqa: BLE001
    check("S1 fresh + complete store", False, "%s: %s" % (type(exc).__name__, exc))

# S2
try:
    p = fresh("s2.db")
    holder = _REAL_CONNECT(p)
    holder.execute("BEGIN IMMEDIATE")
    holder.execute("INSERT INTO trades (trade_id, status) VALUES ('lockrow', 'closed')")
    cap = _Cap()
    TL.logger.addHandler(cap)
    saved = TL.MIGRATION_BUSY_S
    TL.MIGRATION_BUSY_S = 0.05
    raised = None
    try:
        TL.TradeLogger(db_path=p, paper_trading=True)
    except RuntimeError as exc:
        raised = str(exc)
    finally:
        TL.MIGRATION_BUSY_S = saved
        TL.logger.removeHandler(cap)
        holder.rollback()
        holder.close()
    errs = [m for lv, m in cap.lines if lv == "ERROR" and "MIGRATION FAILED" in m]
    check("S2 a locked store: construction RAISES naming the missing columns, one ERROR line (never opened "
          "half-migrated)", bool(raised) and "max_premium_seen" in raised and len(errs) == 1,
          "raised=%r errors=%d cols_now=%d" % (raised and raised[:80], len(errs), len(cols(p))))
except Exception as exc:                                       # noqa: BLE001
    check("S2 locked store", False, "%s: %s" % (type(exc).__name__, exc))

# S3
try:
    p = fresh("s3.db")
    LOG["inject"] = {"ADD COLUMN max_premium_seen ": ["duplicate column name: max_premium_seen"]}
    ok = True
    try:
        TL.TradeLogger(db_path=p, paper_trading=True)
    except Exception as exc:                                   # noqa: BLE001
        ok = "raised %s" % exc
    LOG["inject"] = {}
    # a real race leaves the column there; the gate's injected one does not, so the next construction adds it
    TL.TradeLogger(db_path=p, paper_trading=True)
    check("S3 \"duplicate column name\" is passed: nothing raised", ok is True and "max_premium_seen" in cols(p), ok)
except Exception as exc:                                       # noqa: BLE001
    check("S3 duplicate column", False, "%s: %s" % (type(exc).__name__, exc))

# S4
try:
    p = fresh("s4.db")
    LOG["inject"] = {"ADD COLUMN live_exit_state ": ["database is locked"]}
    ok = True
    try:
        TL.TradeLogger(db_path=p, paper_trading=True)
    except Exception as exc:                                   # noqa: BLE001
        ok = "raised %s" % exc
    LOG["inject"] = {}
    check("S4 a transient lock on one column is retried and the column added", ok is True
          and "live_exit_state" in cols(p), "%r %s" % (ok, "live_exit_state" in cols(p)))
except Exception as exc:                                       # noqa: BLE001
    check("S4 transient lock", False, "%s: %s" % (type(exc).__name__, exc))

# S5
try:
    p = fresh("s5.db")
    LOG["kw"].clear()
    TL.TradeLogger(db_path=p, paper_trading=True)
    first = LOG["kw"][0] if LOG["kw"] else {}
    src = open(TL.__file__).read()
    check("S5 the migration connects with MIGRATION_BUSY_S 30 s; MIGRATION_TRIES 3; no env key",
          first.get("timeout") == 30.0 and TL.MIGRATION_BUSY_S == 30.0 and TL.MIGRATION_TRIES == 3
          and "MIGRATION_BUSY_S = float(os.environ" not in src and "OT_MIGRATION" not in src, repr(first))
except Exception as exc:                                       # noqa: BLE001
    check("S5 constants", False, "%s: %s" % (type(exc).__name__, exc))

# S6
try:
    p = fresh("s6.db")
    t = TL.TradeLogger(db_path=p, paper_trading=True)
    t.log_entry({"trade_id": "s6trade00001", "strategy": "RunawayContinuation", "symbol": "QQQ", "contracts": 1,
                 "entry_premium": 2.0, "paper_trade": 1})
    t.update_current_premium("s6trade00001", 2.6)
    t.log_exit("s6trade00001", 2.5, 50.0, "runaway_profit_lock")
    c = _REAL_CONNECT(p)
    row = c.execute("SELECT status, pnl_usd, exit_reason, max_premium_seen FROM trades WHERE trade_id='s6trade00001'"
                    ).fetchone()
    c.close()
    check("S6 on the migrated store a position opens, its premium updates and its filled exit books closed",
          row is not None and row[0] == "closed" and row[1] == 50.0 and row[2] == "runaway_profit_lock", repr(row))
except Exception as exc:                                       # noqa: BLE001
    check("S6 entry / premium / exit", False, "%s: %s" % (type(exc).__name__, exc))

# S7
try:
    p = fresh("s7.db")
    t = TL.TradeLogger(db_path=p, paper_trading=True)
    from utils.time_utils import ts_for_db
    c = _REAL_CONNECT(p)
    now = ts_for_db()
    for tid, pnl in (("zz", 10.0), ("aa", -4.0), ("mm", 7.5)):        # trade ids out of rowid order
        c.execute("INSERT INTO trades (trade_id, status, pnl_usd, entry_time, paper_trade, strategy) "
                  "VALUES (?, 'closed', ?, ?, 1, 'PARK')", (tid, pnl, now))
    c.commit()
    c.close()
    LOG["sql"].clear()
    rows = t._closed_today_rows()
    sel = [s for s in LOG["sql"] if "status='closed'" in s and "pnl_usd IS NOT NULL" in s]
    order = [r["trade_id"] for r in rows]
    check("S7 REC-20261129-2: the cap rows are read ORDER BY rowid (insertion order); the day's sum unchanged",
          bool(sel) and "ORDER BY rowid" in sel[-1] and order == ["zz", "aa", "mm"]
          and t.realized_pnl_today() == 13.5, "%r %r" % (order, sel[-1][-80:] if sel else None))
except Exception as exc:                                       # noqa: BLE001
    check("S7 ORDER BY rowid", False, "%s: %s" % (type(exc).__name__, exc))

print()
print("FAIL: " + " ".join(FAILED) if FAILED else "PASS")
sys.exit(1 if FAILED else 0)
