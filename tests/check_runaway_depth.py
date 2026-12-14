#!/usr/bin/env python3
"""
tests/check_runaway_depth.py  v5.0
v5.0  2026-12-13  OTV5 r197 (RUN.13) — new. RECORD ONLY: PER RUNAWAY TRADE THE LEG ORIGIN, THE ENTRY'S DEPTH INTO THE
      LEG AND THE REAL-TIME PULLBACK DEPTH AT THE EXIT (strategy/runaway_depth v5.0; main v5.52; REC-20261211-5).

  D1  STATIC: runaway_depth imports no broker client and no order path, reads no env key but OT_COUNTERFACTUAL_DIR,
      opens trades.db only ?mode=ro; main runs _runaway_depth_pass right after _park_shadow_pass in BOTH branches
  D2  ENTRY (a call): brk = the last closed bar known at entry that opened inside the ORB and closed above it; L0 = the
      low over brk..last known bar (not the pre-break low); entry_depth_w = (E - L0) / W; leg_extreme_at_entry; one
      depth_entry row
  D3  EXIT (a call): X runs with each tick's price and closed bars; the decision sample is the one at or before
      exit_submit_ts, the fill sample the one at or before exit_time; pullback_frac = (X - P) / (X - L0), pullback_w =
      (X - P) / W; one depth_exit row; nothing written twice on later passes
  D4  A PUT is mirrored: L0 = the high, depth signs positive
  D5  RESTART: a fresh process neither repeats depth_entry nor loses the exit; a trade already closed when first seen
      is rebuilt from the bars (reconstructed true)
  D6  NEVER RAISES: unreadable trades.db, garbage df / price, an unwritable dir; outside 09:30-16:05 no db read at all
  D7  INFEASIBLE: a row without an ORB width writes depth_entry feasible=false and no exit row
Born red on r196 (no strategy/runaway_depth.py).
Run:  python3 tests/check_runaway_depth.py
"""
import ast
import json
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_runaway_depth_")
CF = os.path.join(_TD, "cf")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_WAREHOUSE_STATE", "ws"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_COUNTERFACTUAL_DIR"] = CF
os.environ["OT_INSTRUMENT"] = "QQQ"
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def T(h, m, s=0):
    return datetime(2026, 12, 14, h, m, s, tzinfo=ET)


try:
    import pandas as pd
    from strategy import runaway_depth as RD
    from database.trade_logger import get_trade_logger
except ImportError as exc:
    if "runaway_depth" in str(exc):
        print(f"RED - strategy/runaway_depth missing: {exc}")
        sys.exit(1)
    print(f"NOT RUN - {exc}")
    sys.exit(2)

DB = get_trade_logger().db_path


def utc(dt):
    return dt.astimezone(timezone.utc).isoformat()


def put_row(tid, side, entry, spot, hi=500.0, lo=498.0, status="open", exit_t=None, submit_t=None):
    c = sqlite3.connect(DB)
    c.execute("DELETE FROM trades WHERE trade_id=?", (tid,))
    c.execute("INSERT INTO trades (trade_id, strategy, option_side, entry_time, underlying_entry, orb_range_high, "
              "orb_range_low, status, exit_time, exit_submit_ts, exit_reason, paper_trade, option_symbol) "
              "VALUES (?,?,?,?,?,?,?,?,?,?,?,1,?)",
              (tid, "RunawayContinuation", side, utc(entry), spot, hi, lo, status,
               utc(exit_t) if exit_t else None, utc(submit_t) if submit_t else None,
               "runaway_thesis_dead" if status != "open" else None, "QQQ   261214C00501000"))
    c.commit()
    c.close()


def close_row(tid, exit_t, submit_t):
    c = sqlite3.connect(DB)
    c.execute("UPDATE trades SET status='closed', exit_time=?, exit_submit_ts=?, exit_reason='runaway_thesis_dead' "
              "WHERE trade_id=?", (utc(exit_t), utc(submit_t), tid))
    c.commit()
    c.close()


def frame(bars):
    """bars: [(h, m, o, hi, lo, c)] -> a 1m frame indexed by ET bar start."""
    idx = [T(h, m) for h, m, *_ in bars]
    return pd.DataFrame({"open": [b[2] for b in bars], "high": [b[3] for b in bars], "low": [b[4] for b in bars],
                         "close": [b[5] for b in bars], "volume": [100] * len(bars)}, index=pd.DatetimeIndex(idx))


def rows():
    try:
        return [json.loads(x) for x in open(RD.path())]
    except FileNotFoundError:
        return []


def wipe():
    c = sqlite3.connect(DB)
    c.execute("DELETE FROM trades")
    c.commit()
    c.close()
    try:
        os.remove(RD.path())
    except FileNotFoundError:
        pass
    RD.reset()


# ORB 498-500 (W 2). 09:40 pre-break low 497.0; 09:44 opens inside (499.5), closes 500.4 (the break);
# 09:45 dips to 499.8 (the leg low after the break); 09:46 high 501.0; entry 09:47:10 at spot 500.8.
BARS = [(9, 40, 499.0, 499.2, 497.0, 498.5), (9, 41, 498.5, 499.6, 498.4, 499.4), (9, 42, 499.4, 499.8, 499.0, 499.6),
        (9, 43, 499.6, 499.9, 499.3, 499.5), (9, 44, 499.5, 500.5, 499.4, 500.4), (9, 45, 500.4, 500.6, 499.8, 500.2),
        (9, 46, 500.2, 501.0, 500.1, 500.9)]


def d1():
    src = open(os.path.join(ROOT, "strategy", "runaway_depth.py")).read()
    tree = ast.parse(src)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
    bad = [m for m in mods if any(x in m for x in ("tasty", "execution", "order", "paper_wall", "broker"))]
    envs = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "get" and n.args and \
                isinstance(n.args[0], ast.Constant) and str(n.args[0].value).startswith("OT_"):
            envs.add(n.args[0].value)
    ro = "?mode=ro" in src and "sqlite3.connect(DB" not in src and src.count("sqlite3.connect(") == 1
    m = open(os.path.join(ROOT, "main.py")).read()
    wired = ('_park_shadow_pass()                                 # r196 (PARK.SHADOW): record only, after the tick\'s orders\n'
             '            _runaway_depth_pass(ctx)' in m and
             '_park_shadow_pass()                             # r196 (PARK.SHADOW): record only, after the close work\n'
             '                _runaway_depth_pass(_hc_ctx)' in m)
    check("D1 static: no broker / order import, env OT_COUNTERFACTUAL_DIR only, trades.db read-only, wired after "
          "_park_shadow_pass in both branches", not bad and envs <= {"OT_COUNTERFACTUAL_DIR"} and ro and wired,
          f"bad={bad} envs={envs} ro={ro} wired={wired}")


def d2_d3():
    wipe()
    entry = T(9, 47, 10)
    put_row("t-call", "call", entry, 500.8)
    df = frame(BARS)
    RD.pass_(500.8, df, T(9, 47, 15))
    r = rows()
    e = [x for x in r if x["event"] == "depth_entry"]
    ok2 = (len(e) == 1 and e[0]["feasible"] and e[0]["brk_ts"] == T(9, 44).astimezone(timezone.utc).isoformat()
           and abs(e[0]["leg_origin"] - 499.4) < 1e-9 and abs(e[0]["entry_depth_w"] - (500.8 - 499.4) / 2) < 1e-9
           and abs(e[0]["leg_extreme_at_entry"] - 501.0) < 1e-9 and e[0]["reconstructed"] is False)
    check("D2 entry: brk 09:44 (opened inside, closed above), L0 = 499.4 (the leg low from brk, not the pre-break 497),"
          " entry_depth_w 0.70, leg extreme 501.0, one depth_entry", ok2, json.dumps(e)[:400])
    # the tape: 09:48 bar runs to 502.0; ticks 501.6 (09:48:30), 502.0 (09:49:00), 501.2 (09:49:30 - the decision)
    df2 = frame(BARS + [(9, 47, 500.9, 501.5, 500.7, 501.4), (9, 48, 501.4, 502.0, 501.3, 501.9)])
    RD.pass_(501.6, df2, T(9, 48, 30))
    RD.pass_(502.0, df2, T(9, 49, 0))
    RD.pass_(501.2, df2, T(9, 49, 30))
    close_row("t-call", T(9, 49, 40), T(9, 49, 31))
    RD.pass_(501.1, df2, T(9, 49, 45))
    RD.pass_(501.0, df2, T(9, 50, 0))
    x = [y for y in rows() if y["event"] == "depth_exit"]
    L0, W = 499.4, 2.0
    exp_dec = (502.0 - 501.2) / (502.0 - L0)
    ok3 = (len(x) == 1 and abs(x[0]["pullback_frac_at_decision"] - round(exp_dec, 4)) < 1e-9
           and abs(x[0]["pullback_w_at_decision"] - round((502.0 - 501.2) / W, 4)) < 1e-9
           and abs(x[0]["decision_underlying"] - 501.2) < 1e-9 and abs(x[0]["decision_leg_extreme"] - 502.0) < 1e-9
           and abs(x[0]["fill_underlying"] - 501.2) < 1e-9 and x[0]["reconstructed"] is False
           and x[0]["exit_reason"] == "runaway_thesis_dead")
    log_ok = True
    check("D3 exit: X runs to 502.0; decision sample at/before exit_submit_ts -> pullback_frac (502-501.2)/(502-499.4),"
          " pullback_w 0.40; fill sample at/before exit_time; one depth_exit, none repeated", ok3 and log_ok,
          json.dumps(x)[:500])


def d4():
    wipe()
    # mirror of BARS around 499: a put break below 498
    pb = [(h, m, 998 - o, 998 - lo, 998 - hi, 998 - c) for h, m, o, hi, lo, c in BARS]
    put_row("t-put", "put", T(9, 47, 10), 998 - 500.8)
    RD.pass_(998 - 500.8, frame(pb), T(9, 47, 15))
    e = [x for x in rows() if x["event"] == "depth_entry"]
    ok = (len(e) == 1 and abs(e[0]["leg_origin"] - (998 - 499.4)) < 1e-9
          and abs(e[0]["entry_depth_w"] - 0.70) < 1e-9 and abs(e[0]["leg_extreme_at_entry"] - (998 - 501.0)) < 1e-9)
    check("D4 a put is mirrored: L0 = the high after the break, entry_depth_w 0.70, extreme = the low",
          ok, json.dumps(e)[:300])


def d5():
    wipe()
    put_row("t-r", "call", T(9, 47, 10), 500.8)
    df2 = frame(BARS + [(9, 47, 500.9, 501.5, 500.7, 501.4), (9, 48, 501.4, 502.0, 501.3, 501.9)])
    RD.pass_(500.8, frame(BARS), T(9, 47, 15))
    RD.reset()                                              # a restart
    RD.pass_(501.5, df2, T(9, 49, 5))
    close_row("t-r", T(9, 49, 20), T(9, 49, 10))
    RD.pass_(501.4, df2, T(9, 49, 25))
    r = rows()
    ne, nx = sum(1 for x in r if x["event"] == "depth_entry"), [x for x in r if x["event"] == "depth_exit"]
    ok_a = ne == 1 and len(nx) == 1 and nx[0]["reconstructed"] is True
    # already closed when first seen (a box restarted after the exit)
    wipe()
    put_row("t-c", "call", T(9, 47, 10), 500.8, status="closed", exit_t=T(9, 49, 20), submit_t=T(9, 49, 10))
    RD.pass_(501.0, df2, T(9, 55, 0))
    r = rows()
    x = [y for y in r if y["event"] == "depth_exit"]
    ok_b = (len(x) == 1 and x[0]["reconstructed"] is True and x[0]["samples"] == 0
            and abs(x[0]["decision_underlying"] - 501.9) < 1e-9 and abs(x[0]["decision_leg_extreme"] - 502.0) < 1e-9)
    check("D5 restart: no second depth_entry, the exit still written (reconstructed); a trade closed before it was seen "
          "is rebuilt from the bars (P = the last closed bar's close by the exit)", ok_a and ok_b,
          f"a={ok_a} b={json.dumps(x)[:300]}")


def d6():
    wipe()
    put_row("t-g", "call", T(9, 47, 10), 500.8)
    errs = []
    for args in ((None, None, T(9, 50)), ("x", "garbage", T(9, 50)), (float("nan"), pd.DataFrame(), T(9, 50))):
        try:
            RD.pass_(*args)
        except Exception as exc:                                # noqa: BLE001
            errs.append(repr(exc))
    old = os.environ["OT_COUNTERFACTUAL_DIR"]
    os.environ["OT_COUNTERFACTUAL_DIR"] = "/proc/nope/cf"
    RD.reset()
    try:
        RD.pass_(500.8, frame(BARS), T(9, 50))
    except Exception as exc:                                    # noqa: BLE001
        errs.append(repr(exc))
    os.environ["OT_COUNTERFACTUAL_DIR"] = old
    import strategy.runaway_depth as M
    calls = []
    real = M._rows
    M._rows = lambda *a: calls.append(1) or real(*a)
    RD.reset()
    RD.pass_(500.8, frame(BARS), T(8, 0))
    RD.pass_(500.8, frame(BARS), T(17, 0))
    M._rows = lambda *a: (_ for _ in ()).throw(sqlite3.OperationalError("disk gone"))
    try:
        RD.pass_(500.8, frame(BARS), T(9, 50))
    except Exception as exc:                                    # noqa: BLE001
        errs.append(repr(exc))
    M._rows = real
    check("D6 never raises (garbage price / frame, unwritable dir, unreadable db); outside 09:30-16:05 no db read",
          not errs and not calls, f"errs={errs} calls={calls}")


def d7():
    wipe()
    put_row("t-w", "call", T(9, 47, 10), 500.8, hi=0.0, lo=0.0)
    RD.pass_(500.8, frame(BARS), T(9, 47, 15))
    close_row("t-w", T(9, 48), T(9, 48))
    RD.pass_(500.8, frame(BARS), T(9, 48, 15))
    r = rows()
    check("D7 no ORB width: depth_entry feasible=false, no depth_exit",
          len(r) == 1 and r[0]["event"] == "depth_entry" and r[0]["feasible"] is False, json.dumps(r)[:300])


logging.disable(logging.CRITICAL)
for fn in (d1, d2_d3, d4, d5, d6, d7):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__} raised", False, repr(exc))
print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
