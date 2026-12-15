#!/usr/bin/env python3
"""
tests/check_predict_db.py  v5.0
v5.0  2026-12-14  OTV5 r199 (LOG.6; REC-20261209-6, the operator 2026-12-11 "Yes to all") — NEW. THE PREDICT LOG'S BOT
      SERIES HAVE THEIR OWN STORE AND A WRITTEN / FAILED COUNT. PREDICT_LOCK_COUNT_20261209: on 6 of 9 boxes another
      writer held derived_store.db's write lock for minutes, the 0.25 s busy timeout never won, and tick_series /
      marks_read_series waited in memory to the atexit flush.

  Q1  the bot's tick_series / marks_read_series rows land in predict_log.db beside the derived store
      (utils.paths.predict_db_path follows OT_DERIVED_DB), and derived_store.db gets neither table
  Q2  a derived store held under an EXCLUSIVE lock for the whole run does not delay one write: every batch lands on
      time, write_failed stays 0
  Q3  the count: a locked predict store fails one batch (write_failed 1, rows kept); the next batch lands and its
      tick_series rows carry written = the rows committed before it and failed = 1; rows_written = every row
  Q4  a predict store created by the r179 schema (no written / failed) gets both columns and keeps its old rows
  Q5  the final flush logs one "LOG.4 predict_log: session totals - N row(s) written in W batch(es), F failed write(s)"
  Q6  s3_push: PREDICT_DB is data/predict_log.db beside DERIVED_DB; the "predict_series" stage (right after
      "derived_series") pushes PREDICT_SERIES_TABLES from PREDICT_DB on ns "dseries" with the same ledger; the --verify
      drain owes PREDICT_DB; with a `dseries|tick_series` mark already set, push_series ships only the rows above it
  Q7  retention_purge: PREDICT_ARTIFACT_DAYS holds both at 20 days; a DRY purge() over a scratch predict store beside a
      scratch derived store counts only the old rows at or below the dseries push mark (an unshipped old row stays).
      Dry on purpose, with the file-tree, spool and reclaim steps stubbed: the gate never deletes anything.
Red on r196 at Q1 Q2 Q3 Q4 Q5 Q6 Q7. Every store is scratch. Plain script (WORKING_AGREEMENT 36).
Run: python3 tests/check_predict_db.py
"""
from __future__ import annotations

import ast
import json
import logging
import os
import sqlite3
import sys
import tempfile
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_predict_db_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_PLAN_STATES_FILE", "plan_states.json"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)

FAILED: list = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILED.append(name.split()[0])


def _rows(db, sql, args=()):
    if not os.path.exists(db):
        return []
    c = sqlite3.connect(db)
    try:
        return c.execute(sql, args).fetchall()
    except sqlite3.Error:
        return []
    finally:
        c.close()


def _tables(db):
    return {r[0] for r in _rows(db, "SELECT name FROM sqlite_master WHERE type='table'")}


def _dirs(sub):
    d = os.path.join(_TD, sub)
    os.makedirs(d, exist_ok=True)
    os.environ["OT_DERIVED_DB"] = os.path.join(d, "d.db")
    return os.environ["OT_DERIVED_DB"], os.path.join(d, "predict_log.db")


import utils.predict_log as PL                                   # noqa: E402

T0 = 1_796_000_000.0                                              # a fixed epoch; the rows' own times


def _tick(k, reads=1):
    """One main-loop tick through the bot recorder: the previous tick's record, then `reads` chain reads."""
    prev = {"tick_start_epoch": T0 + 15 * (k - 1), "marks_read_epoch": T0 + 15 * (k - 1) + 0.1,
            "marks_store_epoch": T0 + 15 * (k - 1)} if k else {}
    PL.BOT.on_tick(prev, T0 + 15 * k)
    for j in range(reads):
        PL.BOT.on_read(T0 + 15 * k + 0.2 + j, T0 + 15 * k, 10, 2, T0 + 15 * k)


def _force():
    PL.BOT._last_write = -1e9


# ── Q1 / Q2 the own store, under a locked derived store ─────────────────────────────────────────────────────────────
ok1 = ok2 = False
d1 = d2 = ""
try:
    ddb, pdb = _dirs("q1")
    from utils.paths import predict_db_path
    lk = sqlite3.connect(ddb, timeout=1)
    lk.execute("PRAGMA journal_mode=WAL")
    lk.execute("CREATE TABLE IF NOT EXISTS plan_tick (a)")
    lk.commit()
    lk.execute("BEGIN EXCLUSIVE")                                # another writer holds the derived store all session
    PL.reset_bot()
    landed, waits = [], []
    for k in range(6):
        _force()
        t0 = time.perf_counter()
        _tick(k)
        waits.append(time.perf_counter() - t0)
        landed.append(len(_rows(pdb, "SELECT 1 FROM tick_series")))
    lk.rollback()
    lk.close()
    n_t = len(_rows(pdb, "SELECT 1 FROM tick_series"))
    n_r = len(_rows(pdb, "SELECT 1 FROM marks_read_series"))
    ok1 = (predict_db_path() == pdb and n_t == 5 and n_r == 5
           and not ({"tick_series", "marks_read_series"} & _tables(ddb)))
    d1 = f"path={predict_db_path()} ticks={n_t} reads={n_r} derived tables={sorted(_tables(ddb))}"
    ok2 = landed == [0, 1, 2, 3, 4, 5] and PL.BOT.write_failed == 0 and max(waits) < PL.BUSY_S
    d2 = f"rows after each tick={landed} write_failed={PL.BOT.write_failed} max wait={max(waits):.3f}s"
except Exception as exc:                                         # noqa: BLE001
    d1 = d2 = f"{type(exc).__name__}: {exc}"
check("Q1 the bot's two series land in predict_log.db beside the derived store, and the derived store gets neither", ok1, d1)
check("Q2 a derived store locked all session delays no write (every batch lands on its tick, write_failed 0)", ok2, d2)

# ── Q3 the written / failed count ───────────────────────────────────────────────────────────────────────────────────
ok3, d3 = False, ""
try:
    ddb, pdb = _dirs("q3")
    PL.reset_bot()
    _force(); _tick(0, 2)                                        # tick 0: two reads, no tick row yet
    _force(); _tick(1, 1)                                        # writes tick 0 + reads -> committed
    first = PL.BOT.rows_written
    lk = sqlite3.connect(pdb, timeout=1)
    lk.execute("BEGIN EXCLUSIVE")                                # now the predict store itself is held
    _force(); _tick(2, 1)
    kept = len(PL.BOT.ticks.rows) + len(PL.BOT.reads.rows)
    failed_now = PL.BOT.write_failed
    lk.rollback()
    lk.close()
    _force(); _tick(3, 1)
    rows = _rows(pdb, "SELECT tick_start_epoch, written, failed FROM tick_series ORDER BY ts_epoch")
    last_rows = [r for r in rows if r[0] in (T0 + 15, T0 + 30)]
    total = len(rows) + len(_rows(pdb, "SELECT 1 FROM marks_read_series"))
    ok3 = (failed_now == 1 and kept > 0 and bool(rows) and rows[0][1:] == (0, 0)
           and len(last_rows) == 2 and all(r[1] == first and r[2] == 1 for r in last_rows)
           and PL.BOT.rows_written == total)
    d3 = f"first batch={first} failed={failed_now} kept={kept} rows={rows} rows_written={PL.BOT.rows_written} total={total}"
except Exception as exc:                                         # noqa: BLE001
    d3 = f"{type(exc).__name__}: {exc}"
check("Q3 a failed batch counts (failed 1, rows kept); the next batch carries written = rows before it and failed = 1", ok3, d3)

# ── Q4 an r179-shaped store gets the columns ───────────────────────────────────────────────────────────────────────
ok4, d4 = False, ""
try:
    ddb, pdb = _dirs("q4")
    c = sqlite3.connect(pdb)
    c.execute("""CREATE TABLE tick_series (symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, pid INTEGER,
                 tick_start_epoch REAL, marks_read_epoch REAL, marks_store_epoch REAL, n_reads INTEGER,
                 next_tick_start_epoch REAL, dropped INTEGER, PRIMARY KEY (symbol, ts_epoch))""")
    c.execute("INSERT INTO tick_series VALUES ('QQQ', 1.0, 1, 1.0, 1.0, 1.0, 0, 2.0, 0)")
    c.commit()
    c.close()
    PL.reset_bot()
    _force(); _tick(0); _force(); _tick(1)
    cols = [r[1] for r in _rows(pdb, "PRAGMA table_info(tick_series)")]
    n = len(_rows(pdb, "SELECT 1 FROM tick_series"))
    ok4 = {"written", "failed"} <= set(cols) and n == 2
    d4 = f"cols={cols} rows={n}"
except Exception as exc:                                         # noqa: BLE001
    d4 = f"{type(exc).__name__}: {exc}"
check("Q4 a store with the r179 tick_series gets written / failed added and keeps its rows", ok4, d4)

# ── Q5 the session totals line ─────────────────────────────────────────────────────────────────────────────────────
ok5, d5 = False, ""
try:
    ddb, pdb = _dirs("q5")

    class _Grab(logging.Handler):
        def __init__(self):
            super().__init__()
            self.lines = []

        def emit(self, rec):
            self.lines.append(rec.getMessage())
    g = _Grab()
    PL.logger.addHandler(g)
    PL.logger.setLevel(logging.INFO)
    PL.reset_bot()
    _force(); _tick(0); _force(); _tick(1)
    PL.flush_bot(final=True)
    PL.logger.removeHandler(g)
    tot = [m for m in g.lines if m.startswith("LOG.4 predict_log: session totals - ")]
    ok5 = (len(tot) == 1 and f"{PL.BOT.rows_written} row(s) written in {PL.BOT.writes} batch(es), 0 failed write(s)"
           in tot[0] and "0 unwritten" in tot[0])
    d5 = f"{tot}"
except Exception as exc:                                         # noqa: BLE001
    d5 = f"{type(exc).__name__}: {exc}"
check("Q5 the final flush logs the session's written / failed totals once", ok5, d5)

# ── Q6 s3_push ─────────────────────────────────────────────────────────────────────────────────────────────────────
ok6, d6 = False, ""
try:
    import warehouse.s3_push as SP
    src = open(os.path.join(ROOT, "warehouse", "s3_push.py")).read()
    stages = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "stages" for t in n.targets) \
                and isinstance(n.value, ast.List):
            _st = [(e.elts[0].value, ast.unparse(e.elts[1])) for e in n.value.elts
                   if isinstance(e, ast.Tuple) and isinstance(e.elts[0], ast.Constant)]
            if len(_st) > len(stages):                           # the stage list, not the `stages = []` bail-out
                stages = _st
    names = [s[0] for s in stages]
    body = dict(stages).get("predict_series", "")
    wired = ("derived_series" in names and "predict_series" in names
             and names.index("predict_series") == names.index("derived_series") + 1
             and "PREDICT_DB" in body and "ds_ledger" in body and "PREDICT_SERIES_TABLES" in body
             and "ns='dseries'" in body.replace('"', "'"))
    owed = "series_targets(PREDICT_DB, PREDICT_SERIES_TABLES)" in src
    path_ok = (os.path.dirname(SP.PREDICT_DB) == os.path.dirname(SP.DERIVED_DB)
               and os.path.basename(SP.PREDICT_DB) == "predict_log.db"
               and set(SP.PREDICT_SERIES_TABLES) == {"tick_series", "marks_read_series"})

    class FakeS3:
        def __init__(self):
            self.store = {}

        def put_object(self, Bucket=None, Key=None, Body=None, **kw):
            self.store[Key] = Body

        def get_object(self, Bucket=None, Key=None, **kw):
            b = self.store[Key]
            return {"Body": types.SimpleNamespace(read=lambda: b)}

        def head_object(self, Bucket=None, Key=None, **kw):
            return {"ContentLength": len(self.store[Key])}
    ddb, pdb = _dirs("q1")                                       # Q1's store: 5 ticks, 5 reads
    ts = [r[0] for r in _rows(pdb, "SELECT ts_epoch FROM tick_series ORDER BY ts_epoch")]
    led = {"dseries|tick_series": ts[2]}
    s3 = FakeS3()
    SP.push_series(s3, "b", pdb, led, "QQQ", None, tables=SP.PREDICT_SERIES_TABLES, ns="dseries")
    shipped = 0
    for k, v in s3.store.items():
        if k.split("/")[1] == "tick_series":
            b = json.loads(v)
            shipped += (len(b["rows"]) if isinstance(b, dict) and b.get("rows") is not None
                        else int(b.get("n_rows", 0)) if isinstance(b, dict) else 0)
    ok6 = wired and owed and path_ok and shipped == 2 and float(led.get("dseries|tick_series", 0)) == ts[-1]
    d6 = f"stages={names} wired={wired} owed={owed} path={path_ok} shipped above the mark={shipped} (want 2)"
except Exception as exc:                                         # noqa: BLE001
    d6 = f"{type(exc).__name__}: {exc}"
check("Q6 s3_push ships the predict store after derived_series on the same dseries mark, and the drain owes it", ok6, d6)

# ── Q7 retention_purge (DRY, every side step stubbed) ───────────────────────────────────────────────────────────────
ok7, d7 = False, ""
try:
    import warehouse.retention_purge as RP
    ddb, pdb = _dirs("q7")
    fdb = os.path.join(os.path.dirname(ddb), "f.db")
    sqlite3.connect(ddb).close()
    sqlite3.connect(fdb).close()
    now = time.time()
    c = sqlite3.connect(pdb)
    for s in PL.DERIVED_SCHEMA:
        c.execute(s)
    for age in (25, 24, 22, 1):
        c.execute("INSERT INTO tick_series (symbol, ts_epoch) VALUES ('QQQ', ?)", (now - age * 86400,))
    c.commit()
    c.close()
    led_path = os.path.join(_TD, "dseries_ledger.json")
    with open(led_path, "w") as f:
        json.dump({"dseries|tick_series": now - 23 * 86400}, f)  # shipped through the 24-day-old row only
    RP.DSERIES_LEDGER = led_path
    RP._box_never_pushes = lambda: (False, "")
    RP.TREE_DAYS = {}
    RP._spool_purge = lambda *a, **k: 0
    RP.reclaim = lambda *a, **k: {}
    out = RP.purge(apply=False, feed_db=fdb, derived_db=ddb)
    ok7 = (RP.PREDICT_ARTIFACT_DAYS == {"tick_series": 20, "marks_read_series": 20}
           and out.get("predict/tick_series") == 2
           and out.get("_remaining", {}).get("predict/tick_series") == 4)
    d7 = f"would remove={out.get('predict/tick_series')} (want 2) remaining={out.get('_remaining', {}).get('predict/tick_series')}"
except Exception as exc:                                         # noqa: BLE001
    d7 = f"{type(exc).__name__}: {exc}"
check("Q7 retention_purge prunes the predict store at 20 days, clamped to the dseries push mark (dry)", ok7, d7)

print(f"\n{'PASS' if not FAILED else 'FAIL'}: {len(FAILED)} problem(s) {FAILED}")
sys.exit(1 if FAILED else 0)
