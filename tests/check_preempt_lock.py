#!/usr/bin/env python3
"""
tests/check_preempt_lock.py  v5.0
v5.0  2026-12-26  OTV5 r223 (PRE.8; REC-20261218-6) — new. THE PREPARED-PLAN RECORD LOSES NO ROW TO "database is locked",
      AND A ROW IT DOES LOSE IS AN ERROR.

      THE DEFECT (12-16 / 12-17 / 12-18: 22 / 24 / 32 throttled WARNING lines "PRE.7 preempt_record: write failed ...
      database is locked" on all nine boxes): utils/preempt_record wrote on its own connection with a 0.25 s busy
      timeout while the bot's one DerivedStore connection held an open write transaction across the step -
      main._note_evaluation's strategy_note row (derived/notes.NoteWriter.write, no commit), committed only by the plan
      board at the start of the next tick. The step's prepared_plan_tick rows were then dropped (contract s4), with
      their bar evidence. S3 holds 4 prepared_plan_tick rows since r191, each a TAKE tick.

  L1  THE 12-18 SHAPE: the REAL DerivedStore singleton holds an uncommitted strategy_note row written by the REAL
      NoteWriter (main._note_evaluation's call); PR.step() writes the tick's prepared_plan_tick row (a separate reader
      sees it) and the note row commits with it (nothing of the connection's is rolled back)
  L2  KEPT, NOT LOST: another connection holds the write lock (BEGIN EXCLUSIVE); the step returns within
      BUSY_S + 0.3 s with nothing written and a WARNING that says the rows were KEPT; once the lock is gone the next
      step writes BOTH ticks' rows (the first tick's plan_ts_epoch is in the store)
  L3  THE SINGLE WRITER IS LEFT AS FOUND: after shared-connection steps (a clean one and a locked one) the DerivedStore
      connection's busy timeout is its own 5000 ms again; a statement that fails inside the step rolls back only to its
      savepoint - the connection's own pending strategy_note row survives and commits - and the kept row is written
      at the next step; the writer used the DerivedStore connection (no second connection of the recorder's open)
  L4  A LOST ROW IS AN ERROR: a backlog over MAX_ROWS drops the overflow with an ERROR line naming "LOST" and the count
      (REC.lost counts it); a failed write at the clean stop (final_step under the lock) drops its rows (the kept row and
      its pending bar) with an ERROR
      line naming the clean stop and an ERROR session total; a failed write that keeps its rows logs no ERROR
  L5  bar_outcome: a bar decided on a failed step is kept (out of pending, decided once) and written at the next
      step, exactly once

Born red on r222 (e77f836) at L1-L5 (the step's own connection loses to the held lock, the tick's rows are dropped,
nothing logs at ERROR, no kept rows / bars; L3 and L5 read r223's kept-row state). Revert mutants each turn a named
check red.
NOT RUN (exit 2), never FAIL, when the imports cannot load.
Run:  python3 tests/check_preempt_lock.py
"""
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_preempt_lock_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "wh")):
    os.environ[_k] = os.path.join(_TD, _f)
DDB = os.environ["OT_DERIVED_DB"]
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"\n        {detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name.split()[0])


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))

    def take(self):
        out, self.recs = self.recs, []
        return out


def _count(sql):
    c = sqlite3.connect("file:%s?mode=ro" % DDB, uri=True, timeout=2.0)
    try:
        return c.execute(sql).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        c.close()


def _n(table):
    r = _count(f"SELECT COUNT(*) FROM {table}")
    return r[0][0] if r else 0


def main():
    try:
        from data import derived_store as DS
        from derived.notes import NoteWriter
        from strategy import plan as PLAN
        from utils import preempt_record as PR
        from utils import tick_reads as TR
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    cap = _Cap()
    logging.getLogger("utils.preempt_record").addHandler(cap)
    logging.getLogger("utils.preempt_record").setLevel(logging.DEBUG)
    st = DS.get_derived_store()
    nw = NoteWriter(st, "QQQ")
    prep = SimpleNamespace(direction="long", tp50=601.0, boundary=600.0, contract=None)

    def tick():
        PLAN._TICK["n"] += 1
        t = SimpleNamespace(n=PLAN._TICK["n"], ts=time.time(), verdict="HOLD", checks={}, plan=None)
        PR.note_prepare("RunawayContinuation", t, prep, {"price_now": 600.5})
        TR.begin(time.time())
        return t

    PR.reset()
    PR.REC.orphans = 0

    # ── L1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    d1 = ""
    try:
        nw.write("RunawayContinuation", {"price": 600.0}, fired=False)   # main._note_evaluation's write: no commit
        held = bool(st.conn.in_transaction)
        tick()
        n1 = PR.step(paper_box=True)
        rows, notes = _n("prepared_plan_tick"), _n("strategy_note")
        ok1 = held and n1 >= 1 and rows == 1 and notes == 1 and not st.conn.in_transaction
        d1 = f"held={held} step={n1} ppt_rows={rows} notes_committed={notes} still_open={st.conn.in_transaction}"
    except Exception as exc:                                    # noqa: BLE001
        ok1, d1 = False, f"{type(exc).__name__}: {exc}"
    check("L1  a held strategy_note transaction (the 12-18 shape) no longer costs the tick's prepared_plan_tick row",
          ok1, d1)
    cap.take()

    # ── L2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    d2 = ""
    try:
        base = _n("prepared_plan_tick")
        lk = sqlite3.connect(DDB, timeout=0.1)
        lk.execute("BEGIN EXCLUSIVE")
        tick()
        t0 = time.perf_counter()
        n_l = PR.step(paper_box=True)
        dt = time.perf_counter() - t0
        lk.rollback()
        lk.close()
        logs = cap.take()
        warned = any(lv == logging.WARNING and "KEPT" in m for lv, m in logs)
        no_err = not any(lv >= logging.ERROR for lv, _ in logs)
        tick()
        n_a = PR.step(paper_box=True)
        first_in = _n("prepared_plan_tick") == base + 2         # the locked tick's row too, not only the new one
        ok2 = n_l == 0 and dt < PR.BUSY_S + 0.3 and warned and no_err and n_a >= 2 and first_in
        d2 = (f"locked_step={n_l} locked_s={dt:.3f} warned_kept={warned} no_error={no_err} next_step={n_a} "
              f"rows {base}->{_n('prepared_plan_tick')} logs={logs[-2:]}")
    except Exception as exc:                                    # noqa: BLE001
        ok2, d2 = False, f"{type(exc).__name__}: {exc}"
    check("L2  under another connection's write lock the step returns in bounded time, KEEPS the rows (a WARNING), and "
          "the next step writes both ticks' rows", ok2, d2)
    cap.take()

    # ── L3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    d3 = ""
    try:
        bt = st.conn.execute("PRAGMA busy_timeout").fetchone()[0]
        own_closed = PR.REC._db is None
        base_n, base_p = _n("strategy_note"), _n("prepared_plan_tick")
        nw.write("RunawayContinuation", {"price": 600.0}, fired=False)          # pending on the shared connection
        saved = PR.INS_PPT
        PR.INS_PPT = "INSERT INTO no_such_table_pre8 VALUES (?)"
        try:
            tick()
            n_bad = PR.step(paper_box=True)
        finally:
            PR.INS_PPT = saved
        survived = bool(st.conn.in_transaction)
        st.commit()
        note_ok = _n("strategy_note") == base_n + 1
        kept = len(PR.REC.kept_ppt)
        tick()
        n_ok = PR.step(paper_box=True)
        bt2 = st.conn.execute("PRAGMA busy_timeout").fetchone()[0]
        ok3 = (bt == 5000 and bt2 == 5000 and own_closed and PR.REC._db is None and n_bad == 0 and survived
               and note_ok and kept == 1 and n_ok >= 2 and _n("prepared_plan_tick") == base_p + 2)
        d3 = (f"busy_timeout {bt}/{bt2} own_conn_closed={own_closed}/{PR.REC._db is None} bad_step={n_bad} "
              f"note_pending_survived={survived} note_committed={note_ok} kept={kept} next={n_ok} "
              f"rows {base_p}->{_n('prepared_plan_tick')}")
    except Exception as exc:                                    # noqa: BLE001
        ok3, d3 = False, f"{type(exc).__name__}: {exc}"
    check("L3  the DerivedStore connection is the writer and is left as found: busy timeout restored, a failing "
          "statement rolls back to its savepoint only (the pending note survives), the kept row lands next step",
          ok3, d3)
    cap.take()

    # ── L4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    d4 = ""
    try:
        PR.reset()
        PR.REC.orphans = 0
        saved_max = PR.MAX_ROWS
        PR.MAX_ROWS = 1
        PR._LOST.last = 0.0
        lk = sqlite3.connect(DDB, timeout=0.1)
        lk.execute("BEGIN EXCLUSIVE")
        try:
            tick()
            PR.step(paper_box=True)                             # 1 kept, no loss
            l_a = cap.take()
            tick()
            PR.step(paper_box=True)                             # 2 > 1: 1 LOST
            l_b = cap.take()
        finally:
            PR.MAX_ROWS = saved_max
        lost_a = PR.REC.lost
        PR._LOST.last = 0.0
        n_fin = PR.final_step()                                 # the kept row cannot be written: LOST at the stop
        l_c = cap.take()
        lk.rollback()
        lk.close()
        err_a = any(lv >= logging.ERROR for lv, _ in l_a)
        err_b = any(lv == logging.ERROR and "LOST" in m and "1 row(s)" in m for lv, m in l_b)
        err_c = any(lv == logging.ERROR and "LOST" in m and "clean stop" in m for lv, m in l_c)
        tot_c = any(lv == logging.ERROR and "session total" in m and "LOST" in m for lv, m in l_c)
        ok4 = (not err_a and err_b and lost_a == 1 and n_fin == 0 and err_c and tot_c and PR.REC.lost >= 2
               and not PR.REC.kept_ppt)
        d4 = (f"kept_no_error={not err_a} overflow_error={err_b} lost_after_overflow={lost_a} final={n_fin} "
              f"stop_error={err_c} session_total={tot_c} lost={PR.REC.lost} kept_left={len(PR.REC.kept_ppt)} "
              f"logs_b={l_b} logs_c={l_c}")
    except Exception as exc:                                    # noqa: BLE001
        ok4, d4 = False, f"{type(exc).__name__}: {exc}"
    check("L4  a row that is dropped (backlog over MAX_ROWS, a failed write at the clean stop) is an ERROR naming LOST, "
          "and the clean stop gives the session total at ERROR", ok4, d4)
    cap.take()

    # ── L5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    d5 = ""
    try:
        PR.reset()
        PR.REC.orphans = 0
        PR.REC.boot_epoch = time.time() - 3600
        bs = (int(time.time() // 60) - 3) * 60.0
        key = ("RunawayContinuation", "long")
        PR.REC.pending[key] = {bs: {"rows": [{"verdict": "HOLD", "a_beyond_stream": 0, "a_dist_atr5": None,
                                               "plan_ts_epoch": bs + 5.0, "gate": None}],
                                     "tp50": 601.0, "symbol": "QQQ"}}
        base_b = _n("bar_outcome")
        lk = sqlite3.connect(DDB, timeout=0.1)
        lk.execute("BEGIN EXCLUSIVE")
        n_l = PR.step(closed_out=True, paper_box=True)
        kept_b = len(PR.REC.kept_bars)
        out_of_pending = bs not in PR.REC.pending.get(key, {})
        lk.rollback()
        lk.close()
        n_w = PR.step(paper_box=True)
        once1 = _n("bar_outcome")
        PR.step(paper_box=True)
        once2 = _n("bar_outcome")
        ok5 = n_l == 0 and kept_b == 1 and out_of_pending and n_w >= 1 and once1 == base_b + 1 and once2 == once1
        d5 = (f"locked={n_l} kept_bars={kept_b} out_of_pending={out_of_pending} next={n_w} "
              f"bar_rows {base_b}->{once1}->{once2}")
    except Exception as exc:                                    # noqa: BLE001
        ok5, d5 = False, f"{type(exc).__name__}: {exc}"
    check("L5  a bar decided on a failed step is kept and written at the next step, exactly once", ok5, d5)

    PR.reset()
    print(f"\n{'ALL GREEN' if not FAILED else 'RED: ' + ' '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        if os.path.basename(_TD).startswith("check_preempt_lock_"):
            shutil.rmtree(_TD, ignore_errors=True)
    sys.exit(rc)
