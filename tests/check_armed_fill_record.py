#!/usr/bin/env python3
"""
tests/check_armed_fill_record.py  v5.0
v5.0  2026-12-29  OTV5 r240 (FILL.6; REC-20261228-9; record only) — NEW. A RUNAWAY ARMED FIRE'S FILL RECORDS ITS ENTRY TIMING
      AND ITS PLAN ROW. Since 12-21 six Runaway rows carried NULL entry_fire_ts (CVX 12-21, TSLA 12-21, CVX 12-23, TSLA
      12-28, QQQ 12-28, SPX 12-28: every one filled on RAPID SHOT 2 or 3 - the shot's _cancel popped the walk's timing and
      the next shot never re-fired it), and an armed fire (never through Plan.take()) wrote no plan_ledger row, so its
      trade linked to nothing (12-28 QQQ, SPX, AMZN, GOOGL, NFLX) or to a stale tick-path row.

On check_armed_fire's fixture through tests/check_shot_pace's helpers (check_armed_matrix's scratch stores and clock; the
REAL plan builds, main's REAL stager stages, fire_armed posts through main._post_armed_row and a paper EntryEngine; the
booking is the real _book_fill into the scratch trades.db, the plan row the real derived plan_ledger). No broker.
  A1  A RAPID-SHOT FILL BOOKS ITS TIMING: shot 1 misses, RAPID SHOT 2 fills -> the trades row carries entry_fire_ts,
      entry_submit_ts and entry_fill_ts (fire <= submit <= fill), entry_ladder_steps 2, entry_latency_ms set
  A2  ITS PLAN ROW: exactly one RunawayContinuation plan_ledger row, TRIGGERED, trade_ids == [the trade], created_ts ==
      the row's entry_fire_ts, direction / trigger_price (the 50) / underlying_at_decision (the fired row's S) from the
      firing matrix; one "[plan] armed fire" line
  A3  A SHOT-1 FILL ON THE RESTING TEND: timing booked (steps 1) and its own plan row, linked
  A4  THE IMMEDIATE-FILL PATH: _post_armed_row with an engine whose enter() returns the booked record -> the plan row is
      written before _post_entry_fill runs, linked to the trade
  A5  ONCE PER TRADE, SUPERSEDES ONLY THE UNFILLED: _armed_plan_row twice for one trade -> one row; a live unfilled
      Runaway row opened before is closed EXPIRED "superseded — never filled"; an earlier FILLED row of the strategy is
      untouched (still live, its trade kept); a row of another strategy is untouched
  A6  NO TIMING LEAK: shots 2 and 3 carry the walk's timing; the move's last shot cancelled unfilled -> nothing rests and
      the walk's timing entry is gone
  A7  RECORD ONLY: A1's scenario run again with the timing ledger and _armed_plan_row stubbed to no-ops posts the same
      shots (limits, count, clock instants) and fills the same shot at the same price; _armed_plan_row and the r240 lines
      make no broker call; no config / env / configure.sh key
Red on r239 (its build commit): A1 A2 A3 A4 A5 A6 (NULL timing on a rapid shot - popped at shot 1's cancel; no armed plan row, no
_armed_plan_row). A7 holds there by construction (nothing to stub).
Run:  python3 tests/check_armed_fill_record.py
"""
import inspect
import os
import re
import sqlite3
import sys
from datetime import datetime
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_shot_pace as SP
except SystemExit:
    print("NOT RUN - tests/check_shot_pace could not import")
    sys.exit(2)
AF, A, EE, RP, M, LE, PF = SP.AF, SP.A, SP.EE, SP.RP, SP.M, SP.LE, SP.PF
HAVE = hasattr(M, "_armed_plan_row")
NAME = "RunawayContinuation"


def tdb():
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    c.row_factory = sqlite3.Row
    return c


def plans():
    try:
        c = sqlite3.connect(os.environ["OT_DERIVED_DB"])
        c.row_factory = sqlite3.Row
        out = [dict(r) for r in c.execute("SELECT * FROM plan_ledger ORDER BY created_ts")]
        c.close()
        return out
    except Exception:                                           # noqa: BLE001
        return []


def wipe():
    """a fresh session: no trade today (the one-per-session cap reads trades.db), no plan row, an empty ledger."""
    try:
        c = sqlite3.connect(os.environ["OT_TRADES_DB"])
        c.execute("DELETE FROM trades")
        c.commit()
        c.close()
    except Exception:                                           # noqa: BLE001
        pass
    try:
        c = sqlite3.connect(os.environ["OT_DERIVED_DB"])
        c.execute("DELETE FROM plan_ledger")
        c.commit()
        c.close()
    except Exception:                                           # noqa: BLE001
        pass
    getattr(M, "_ARMED_PLAN_DONE", set()).clear()
    EE._TIMING.clear()
    EE._FILLED.clear()


def ep(x):
    return datetime.fromisoformat(str(x)).timestamp() if x else None


def touch(r):
    """a quote reaching the resting shot r inside its window, then the flush past it; tend -> booked."""
    SP.qs_row(r.sym, A.CLOCK.t + 0.05, round(r.limit - 0.05, 2), r.limit)
    AF.setup_clock(A.CLOCK.t + 0.3)
    SP.qs_row(A.SYM, A.CLOCK.t, 336.04, 336.06)
    AF.setup_clock(A.CLOCK.t + 0.25)
    EE.tend_resting(SP.M.get_entry_engine(True), fills_only=True)


def new_rows(before):
    c = tdb()
    rows = [dict(r) for r in c.execute("SELECT * FROM trades") if r["trade_id"] not in before]
    c.close()
    return rows


def ids():
    c = tdb()
    try:
        return {r["trade_id"] for r in c.execute("SELECT trade_id FROM trades")}
    except Exception:                                           # noqa: BLE001
        return set()
    finally:
        c.close()


def rapid_scenario():
    """fire, shot 1 misses, shot 2 fills. -> (trades row or None, matrix, shots [(limit, t_post)], fill price)"""
    wipe()
    before = ids()
    m, eng, r1 = SP.fire()
    shots = [(r1.limit, round(r1.t_post, 3))] if r1 is not None else []
    dt, r2 = SP.miss(eng)
    if r2 is not None:
        shots.append((r2.limit, round(r2.t_post, 3)))
        touch(r2)
    rows = new_rows(before)
    return (rows[0] if len(rows) == 1 else None), m, shots, (rows[0]["entry_premium"] if rows else None)


def a1_a2():
    AF.CAP.msgs.clear()
    row, m, shots, _px = rapid_scenario()
    ok1 = (row is not None and row["entry_fire_ts"] and row["entry_submit_ts"] and row["entry_fill_ts"]
           and ep(row["entry_fire_ts"]) <= ep(row["entry_submit_ts"]) <= ep(row["entry_fill_ts"])
           and row["entry_ladder_steps"] == 2 and row["entry_latency_ms"] is not None and len(shots) == 2)
    check("A1 A RAPID-SHOT FILL BOOKS ITS TIMING: shot 2 fills -> entry_fire_ts / submit / fill set in order, "
          "entry_ladder_steps 2, entry_latency_ms set",
          ok1, f"row {row and {k: row[k] for k in ('entry_fire_ts', 'entry_submit_ts', 'entry_fill_ts', 'entry_ladder_steps', 'entry_latency_ms')}} shots {shots}")
    pl = [p for p in plans() if p["strategy"] == NAME]
    p = pl[0] if len(pl) == 1 else {}
    tid = row["trade_id"] if row else None
    ok2 = (bool(p) and p["state"] == "TRIGGERED" and p.get("trade_ids") and __import__("json").loads(p["trade_ids"]) == [tid]
           and row is not None and abs(float(p["created_ts"]) - ep(row["entry_fire_ts"])) < 1e-3
           and p["direction"] == m.direction and abs(float(p["trigger_price"]) - float(m.tp50)) < 1e-9
           and p["underlying_at_decision"] is not None and len(AF.msgs("[plan] armed fire")) == 1)
    check("A2 ITS PLAN ROW: one TRIGGERED RunawayContinuation row, trade_ids == [the trade], created at entry_fire_ts, "
          "direction / the 50 / the fired row's S from the firing matrix; one '[plan] armed fire' line",
          ok2, f"plans {pl} tid {tid} lines {AF.msgs('[plan] armed fire')}")


def a3():
    wipe()
    before = ids()
    m, eng, r1 = SP.fire()
    if r1 is not None:
        touch(r1)
    rows = new_rows(before)
    row = rows[0] if len(rows) == 1 else None
    pl = [p for p in plans() if p["strategy"] == NAME]
    check("A3 A SHOT-1 FILL ON THE RESTING TEND: timing booked (steps 1) and its own plan row, linked",
          row is not None and row["entry_fire_ts"] and row["entry_ladder_steps"] == 1 and len(pl) == 1
          and row["trade_id"] in (pl[0].get("trade_ids") or ""), f"row {row and row['entry_ladder_steps']} plans {pl}")


def a4():
    wipe()
    order = []
    saved = (M._post_entry_fill, M._x1_arm, M._hand_booked_to_manager)
    rec = {"trade_id": "A4TRADE-0000-0000", "strategy": NAME, "entry_fire_ts": "2026-12-18T14:41:00.100000+00:00"}

    def pef(record, *a, **k):
        order.append(("post_entry_fill", [p["trade_ids"] for p in plans()]))
    M._post_entry_fill = pef
    M._x1_arm = lambda e: None
    M._hand_booked_to_manager = lambda st: []
    try:
        RP.ARMED[NAME] = NS(name=NAME, direction="short", tp50=673.35)
        eng = NS(enter=lambda signal, sizing: dict(rec), _post_fill_hook=None)
        row = NS(signal=NS(strategy_name=NAME), sizing=NS(contracts=1, box_note=""), S=673.28)
        M._post_armed_row(row, {}, NS(paper_trading=True), None, eng, False)
    finally:
        M._post_entry_fill, M._x1_arm, M._hand_booked_to_manager = saved
        RP.ARMED.clear()
    pl = plans()
    check("A4 THE IMMEDIATE-FILL PATH: _post_armed_row's enter() returns the booked record -> the plan row (short, the "
          "50 673.35, S 673.28, created at the fire) is written and linked BEFORE _post_entry_fill runs",
          len(pl) == 1 and order and order[0][1] == ['["A4TRADE-0000-0000"]'] and pl[0]["direction"] == "short"
          and abs(pl[0]["trigger_price"] - 673.35) < 1e-9 and abs(pl[0]["underlying_at_decision"] - 673.28) < 1e-9
          and abs(pl[0]["created_ts"] - ep(rec["entry_fire_ts"])) < 1e-3, f"plans {pl} order {order}")


def a5():
    wipe()
    from derived.registry import plan_ledger
    led = plan_ledger(str(A.SYM))
    filled = led.open_plan(NAME, "TRIGGERED", {"price": 1.0})
    led.transition(filled, "TRIGGERED", trade_id="EARLIER-FILLED")
    stale = led.open_plan(NAME, "TRIGGERED", {"price": 2.0})
    other = led.open_plan("PARK", "TRIGGERED", {"price": 3.0})
    rec = {"trade_id": "A5TRADE", "strategy": NAME, "entry_fire_ts": None}
    fire = {"name": NAME, "direction": "long", "tp50": 336.0, "S": 336.02}
    M._armed_plan_row(rec, fire)
    M._armed_plan_row(rec, fire)
    pl = {p["plan_id"]: p for p in plans()}
    mine = [p for p in pl.values() if "A5TRADE" in (p.get("trade_ids") or "")]
    check("A5 ONCE PER TRADE, SUPERSEDES ONLY THE UNFILLED: twice -> one row for the trade; the stale unfilled Runaway "
          "row EXPIRED 'superseded — never filled'; the earlier FILLED row and the PARK row untouched",
          len(mine) == 1 and pl[stale]["state"] == "EXPIRED" and pl[stale]["terminal_reason"] == "superseded — never filled"
          and pl[filled]["closed_ts"] is None and "EARLIER-FILLED" in pl[filled]["trade_ids"]
          and pl[other]["closed_ts"] is None and len(pl) == 4, f"{pl}")


def a6():
    wipe()
    m, eng, r1 = SP.fire()
    posted = []
    for _ in range(2):
        dt, rn = SP.miss(eng)
        posted.append(rn is not None and int(getattr(rn, "shot_n", 0) or 0))
    during = bool(EE._TIMING)
    r3 = list(EE._RESTING.values())[0] if EE._RESTING else None
    if r3 is not None:
        EE._cancel(eng, r3, "THESIS")                           # the move's last shot ends unfilled
    check("A6 NO TIMING LEAK: shots 2 and 3 carry the walk's timing; the last shot cancelled unfilled (THESIS) -> "
          "nothing rests and the timing entry is gone",
          posted == [2, 3] and during and not EE._RESTING and not EE._TIMING,
          f"posted {posted} during {during} resting {len(EE._RESTING)} timing {list(EE._TIMING)}")


def a7():
    _r, _m, shots_real, px_real = rapid_scenario()
    saved = {n: getattr(EE.EntryEngine, n) for n in ("_timing_fire", "_timing_rung", "_timing_outcome", "_timing_end",
                                                      "_timing_unpost")}
    saved_cols = EE.EntryEngine._timing_columns
    saved_apr = getattr(M, "_armed_plan_row", None)
    try:
        for n in saved:
            setattr(EE.EntryEngine, n, lambda self, *a, **k: None)
        EE.EntryEngine._timing_columns = lambda self, *a, **k: {}
        if saved_apr is not None:
            M._armed_plan_row = lambda *a, **k: None
        _r2, _m2, shots_stub, px_stub = rapid_scenario()
    finally:
        for n, f in saved.items():
            setattr(EE.EntryEngine, n, f)
        EE.EntryEngine._timing_columns = saved_cols
        if saved_apr is not None:
            M._armed_plan_row = saved_apr
    src = inspect.getsource(saved_apr) if saved_apr is not None else ""
    cfg = open(os.path.join(ROOT, "config.py")).read()
    conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    t0r = shots_real[0][1] if shots_real else 0.0
    t0s = shots_stub[0][1] if shots_stub else 0.0
    rel = lambda sh, t0: [(round(l, 4), round(t - t0, 3)) for l, t in sh]
    check("A7 RECORD ONLY: with the timing ledger and _armed_plan_row stubbed the same shots post (limits, count, clock "
          "offsets) and the same shot fills at the same price; _armed_plan_row calls no broker; no knob",
          len(shots_real) == 2 and rel(shots_real, t0r) == rel(shots_stub, t0s) and px_real == px_stub
          and px_real is not None
          and not re.search(r"get_session|get_account|place_order|delete_order|get_order|account\.", src)
          and not re.search(r"ARMED_PLAN|FILL6|OT_ARMED_PLAN", cfg + conf),
          f"real {shots_real} {px_real} stub {shots_stub} {px_stub}")


def main():
    print("check_armed_fill_record")
    if not HAVE:
        for n in ("A1", "A2", "A3", "A4", "A5"):
            check(f"{n} (r240 _armed_plan_row not present)", False, "r239")
    real_rest = LE.rest_quote
    LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    RP.ARMED_ROW_LEAD = 0
    undo_resend = AF.resend_at_post()
    real_pft = PF._time
    PF._time = A.CLOCK
    try:
        tests = (a1_a2, a3, a4, a5, a6, a7) if HAVE else (a1_a2, a6, a7)
        for fn in tests:
            try:
                fn()
            except Exception as exc:                            # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(f"{fn.__name__.upper().split('_')[0]} raised", False, f"{type(exc).__name__}: {exc}")
    finally:
        PF._time = real_pft
        undo_resend()
        RP.ARMED_ROW_LEAD = real_lead
        LE.rest_quote = real_rest
        SP.fresh()
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — an armed fire's fill records its timing and its plan row")
    return 0


if __name__ == "__main__":
    sys.exit(main())
