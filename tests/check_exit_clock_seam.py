#!/usr/bin/env python3
"""
tests/check_exit_clock_seam.py  v5.1
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): PARK's exit is the 15:45 close alone, so C5's
      A-stop, B-lock and C-delta rows (the same fixtures: a stop level crossed at 11:40, a mark that armed and fell back,
      a delta that sank to 0.20) now each exit park_close_15:45_ET at 15:45:00 - the three retired exits never fire.
      C3 / C4 (one digest at every wall) and the OGAP / D-close / _post_mark pins are unchanged.
v5.0  2026-11-27  OTV5 r169 (CLOCK.1) — new. THE EXIT ENGINE'S DECISIONS READ ONE CLOCK, THE SEAM, SO A PINNED CLOCK
      REPLAYS A PARK DAY THE SAME WAY AT ANY WALL TIME. Found 2026-11-27 (the OTVpro GAUNTLET read, REC-20261127-2;
      the operator, 2026-11-26: "Yes, we should be using idle time for productivity"): _evaluate_park took its minute
      from datetime.now(ET) while every other PARK reading of the same tick (_park_late_read, _decay_read) took it from
      the module's now_et(); a replay or a checker that pins the seam (`XE.now_et = ...`) got the lock / delta-floor /
      close minute from the real wall clock - the r158 class (GATE.10: a read the test clock cannot reach).
      r169 routes every decision read of execution/exit_engine.py through the module's now_et() / now_utc() (_eod_due,
      _evaluate_park, _evaluate_ogap; _epoch_now() for _post_mark's quote age and the lost-close grace); two dead reads
      (_evaluate_condor_leg's _vnow, _evaluate_tent's _n) are removed.

  C1  STATIC: no function of execution/exit_engine.py or strategy/park_plan.py calls the wall clock directly
      (datetime.now / utcnow / today, date.today, time.time / time_ns / localtime / gmtime / ctime, through any alias
      or function-local import of either module - the r158 shape), except the allow-listed RECORD stamps (ALLOW; each
      must still match a call: a stale allow-list entry is red too). time.monotonic is an elapsed-time timer, not a wall reading, and is allowed.
  C2  THE SEAM: exit_engine's now_et / now_utc ARE utils.time_utils' (by identity, at import); _epoch_now() follows a
      pinned now_utc to the microsecond; _eod_due follows a pinned now_et (15:44:59 / 15:45:00 with assignment risk,
      15:49:59 / 15:50:00 without) with the module's datetime frozen elsewhere (09:31) - the old second seam no longer
      reaches it
  C3  A PARK DAY, TWICE AT ONE WALL: a child process replays a fixed day (2026-12-02, 11:01:00-15:59:45 every 15 s, the
      real paper ExitEngine.evaluate front door; four PARK rows - the X1 stop, the +60%/+20% lock, the delta floor, the
      15:45 close - and one OGAP row, the 14:00 sweep) with the clock pinned ONLY through the seam (XE.now_et,
      XE.now_utc, XE.is_hard_close_time); two runs at the same wall give the same per-tick decision digest
  C4  AT THREE OTHER WALLS: the same replay with the child's wall clock moved (datetime / time patched before the bot
      imports) to 09:31 ET, 15:56 ET and 00:30 ET on the 2027-03-14 DST change - the digest is the same at every wall
  C5  THE DAY'S EXITS ARE THE PINNED ONES: each row exits once, on its pinned tick, for its pinned reason (EXPECT);
      _post_mark's quote age (30.0 s fresh, 200 s stale) is the same at every wall
Born red on r167 (5ce8f1d): C1 (the three datetime.now reads, the two dead ones, three time.time reads), C2 (_eod_due
follows XE.datetime, not now_et), C4/C5 (_evaluate_park's and _evaluate_ogap's minute is the wall's).
Revert mutants red (the land spec): _evaluate_park, _evaluate_ogap, _eod_due back on datetime.now; _post_mark back on
time.time; _epoch_now on time.time; a function-local datetime read added to _park_stop_read.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas).
Run:  python3 tests/check_exit_clock_seam.py
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

FAILS = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


# ── C1: the static rule ──────────────────────────────────────────────────────────────────────────────────────────
SCAN = ("execution/exit_engine.py", "strategy/park_plan.py")
WALL_CALLS = {("datetime", "now"), ("datetime", "utcnow"), ("datetime", "today"), ("date", "today"),
              ("time", "time"), ("time", "time_ns"), ("time", "localtime"), ("time", "gmtime"), ("time", "ctime")}
# (file, qualified function, call text) -> why it is not a decision read. Each entry must still match a call.
ALLOW = {
    ("execution/exit_engine.py", "ExitEngine._ogap_cf", "_time.time()"):
        "ts_epoch of the counterfactual row (a record stamp; it decides nothing)",
    ("execution/exit_engine.py", "ExitEngine._park_cf", "_time.time()"):
        "ts_epoch of the counterfactual row (a record stamp; it decides nothing)",
    ("execution/exit_engine.py", "ExitEngine._hunt_cf", "_time.time()"):
        "ts_epoch of the counterfactual row (a record stamp; it decides nothing)",
    ("execution/exit_engine.py", "ExitEngine._sync_stop_suppression", "datetime.now(ET)"):
        "stop_suppressed_ts, a record stamp (only its truthiness is read)",
}
def _aliases(tree):
    """every binding of the time / datetime modules and their clock-bearing names in the file (any scope):
    receivers {name: "time" | "datetime" | "date"} and bare callables {name: ("time", "time")}"""
    rec, bare = {"time": "time", "datetime": "datetime", "date": "date"}, {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in ("time", "datetime"):
                    rec[a.asname or a.name] = a.name
        elif isinstance(n, ast.ImportFrom) and n.module in ("time", "datetime"):
            for a in n.names:
                if n.module == "datetime" and a.name in ("datetime", "date"):
                    rec[a.asname or a.name] = a.name
                elif n.module == "time" and a.name in ("time", "time_ns", "localtime", "gmtime", "ctime"):
                    bare[a.asname or a.name] = ("time", a.name)
    return rec, bare


def scan(rel):
    """[(qualname, line, call text)] for every direct wall-clock call, through any alias of the two modules"""
    tree = ast.parse(open(os.path.join(ROOT, rel)).read())
    rec, bare = _aliases(tree)
    out = []

    class V(ast.NodeVisitor):
        def __init__(self):
            self.stack = []

        def _fn(self, n):
            self.stack.append(n.name)
            self.generic_visit(n)
            self.stack.pop()
        visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _fn

        def visit_Call(self, n):
            f, hit = n.func, False
            if isinstance(f, ast.Attribute):
                v = f.value
                base = (rec.get(v.id) if isinstance(v, ast.Name) else
                        v.attr if isinstance(v, ast.Attribute) and v.attr in ("datetime", "date") else None)
                hit = (base, f.attr) in WALL_CALLS
            elif isinstance(f, ast.Name):
                hit = f.id in bare
            if hit:
                out.append((".".join(self.stack) or "<module>", n.lineno, ast.unparse(n)))
            self.generic_visit(n)
    V().visit(tree)
    return out


def c1():
    bad, used = [], set()
    for rel in SCAN:
        for q, ln, txt in scan(rel):
            k = (rel, q, txt)
            if k in ALLOW:
                used.add(k)
                continue
            bad.append(f"{rel}:{ln} {q} {txt}")
    stale = sorted(f"{k[0]} {k[1]} {k[2]}" for k in set(ALLOW) - used)
    check("C1 no direct wall-clock read in an exit decision (record stamps allow-listed, %d)" % len(ALLOW),
          not bad and not stale,
          ("direct: " + "; ".join(bad[:12]) if bad else "") + (" stale allow-list: " + "; ".join(stale) if stale else ""))


# ── the child: the shifted wall, then the PARK day through the seam ─────────────────────────────────────────────
SHIFT = r'''
import os, sys
_to = os.environ.get("OT_CLOCKSEAM_WALL", "")
if _to:
    import numpy, pandas, pytz                              # C extensions bind the REAL datetime first
    import datetime as _d, time as _t
    _rt = _t.time
    off = _d.datetime.fromisoformat(_to).timestamp() - _rt()
    _RD, _RDATE = _d.datetime, _d.date

    class _M(type(_RD)):
        def __instancecheck__(cls, o): return isinstance(o, _RD)
        def __subclasscheck__(cls, c): return issubclass(c, _RD)

    class datetime(_RD, metaclass=_M):
        @classmethod
        def now(cls, tz=None): return _RD.fromtimestamp(_rt() + off, tz)
        @classmethod
        def utcnow(cls): return _RD.fromtimestamp(_rt() + off, _d.timezone.utc).replace(tzinfo=None)
        @classmethod
        def today(cls): return _RD.fromtimestamp(_rt() + off)

    class _MD(type(_RDATE)):
        def __instancecheck__(cls, o): return isinstance(o, _RDATE)
        def __subclasscheck__(cls, c): return issubclass(c, _RDATE)

    class date(_RDATE, metaclass=_MD):
        @classmethod
        def today(cls): return _RD.fromtimestamp(_rt() + off).date()
    datetime.__module__ = date.__module__ = "datetime"
    _d.datetime, _d.date = datetime, date
    _t.time = lambda: _rt() + off
'''

DRIVER = r'''
import json, logging, os, sqlite3, sys
from datetime import datetime as _DT, timedelta, timezone
ROOT = sys.argv[1]
sys.path.insert(0, ROOT)
logging.disable(logging.CRITICAL)
import config
import utils.time_utils as TU
import execution.exit_engine as XE
ET = TU.ET
WALL = _DT.now(ET).strftime("%Y-%m-%d %H:%M")
T = [None]
XE.now_et = lambda: T[0]
XE.now_utc = lambda: T[0].astimezone(timezone.utc)
XE.is_hard_close_time = lambda: TU.is_hard_close_time(T[0])
D = (2026, 12, 2)


def at(h, m, s=0):
    return ET.localize(_DT(*D, h, m, s))


# the underlying's 1m bars, 09:30-15:59: QQQ flat at 600 with a 594 close at 11:40 (A's stop); SPX flat 7000
c = sqlite3.connect(os.environ["OT_FEED_DB"])
c.execute("CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER "
          "NOT NULL, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
rows = []
for k in range(9 * 60 + 30, 16 * 60):
    t = int(at(k // 60, k % 60).timestamp() * 1000)
    q = 594.0 if k >= 11 * 60 + 40 else 600.0 + 0.01 * (k % 7)
    rows.append(("QQQ", "1m", t, q, q + 0.2, q - 0.2, q, 1.0))
    rows.append(("SPX", "1m", t, 7000.0, 7001.0, 6999.0, 7000.0, 1.0))
c.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
c.commit(); c.close()


def rec(tid, strategy, sym, side, **kw):
    r = {"trade_id": tid, "strategy": strategy, "symbol": sym, "direction": "long" if side == "call" else "short",
         "option_side": side, "entry_premium": 2.0, "contracts": 3, "stop_premium": 0.0, "current_delta": 0.5,
         "entry_time": "2026-12-02T16:01:00+00:00", "option_symbol": "X", "is_butterfly": 0}
    r.update(kw)
    return r


def mark_of(tid, k):                       # k = seconds since 11:01:00
    if tid == "B-lock":                    # 2.00 -> 3.30 by 12:01, then down 1.00 an hour
        return round(2.0 + 1.3 * k / 3600, 4) if k <= 3600 else round(3.3 - (k - 3600) / 3600, 4)
    if tid == "E-ogap":                    # 0.70 x fill from 13:01: the 14:00 sweep
        return 2.0 if k < 7200 else 1.4
    return 2.0


def delta_of(tid, k):
    if tid == "C-delta":                   # 0.50 -> 0.20 over 90 minutes
        return round(max(0.2, 0.5 - 0.3 * k / 5400), 4)
    return 0.5


recs = [rec("A-stop", "PARK", "QQQ", "call", park_stop_level=597.0),
        rec("B-lock", "PARK", "SPX", "call"),
        rec("C-delta", "PARK", "SPX", "put"),
        rec("D-close", "PARK", "SPX", "call"),
        rec("E-ogap", "OGAP", "SPX", "call")]
eng = XE.ExitEngine(paper_trading=True)
ticks, exits = [], {}
t0 = at(11, 1)
for i in range(0, (16 * 60 - (11 * 60 + 1)) * 4):
    T[0] = t0 + timedelta(seconds=15 * i)
    for r in recs:
        if r["trade_id"] in exits:
            continue
        r["current_delta"] = delta_of(r["trade_id"], 15 * i)
        d = eng.evaluate(r, mark_of(r["trade_id"], 15 * i))
        ticks.append((T[0].strftime("%H:%M:%S"), r["trade_id"], bool(d.should_exit), str(d.exit_reason or ""),
                      round(float(d.current_pnl_usd or 0.0), 2)))
        if d.should_exit:
            exits[r["trade_id"]] = (T[0].strftime("%H:%M:%S"), str(d.exit_reason))
# _post_mark's quote age on the pinned epoch (no legs: the tick's own quote time)
T[0] = at(13, 0)
pm = []
for age in (30, 200):
    r = {"trade_id": "pm-%d" % age, "_mark_epoch": T[0].timestamp() - age}
    got = eng._post_mark(r, 1.23)
    pm.append((age, got, r.get("_exit_mark_age_s")))
import hashlib
digest = hashlib.sha256(json.dumps([ticks, pm]).encode()).hexdigest()[:16]
print(json.dumps({"wall": WALL, "digest": digest, "exits": exits, "post_mark": pm, "n": len(ticks)}))
'''

EXPECT = {
    "A-stop": ["15:45:00", "park_close_15:45_ET"],       # r245: the X1 stop is retired (was 11:41 park_stop)
    "B-lock": ["15:45:00", "park_close_15:45_ET"],       # r245: the lock is retired (was 12:55 park_lock)
    "C-delta": ["15:45:00", "park_close_15:45_ET"],      # r245: the delta floor is retired (was 12:01)
    "D-close": ["15:45:00", "park_close_15:45_ET"],
    "E-ogap": ["14:00:00", None],                          # the sweep's own words (ogap_exit_step) - minute pinned
}
EXPECT_PM = [[30, 1.23, 30.0], [200, None, None]]
WALLS = ("", "2026-12-02T09:31:00-05:00", "2026-12-02T15:56:00-05:00", "2027-03-14T00:30:00-05:00")


def run_child(wall, td):
    env = dict(os.environ)
    for k, f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
                 ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
                 ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb"), ("OT_WAREHOUSE_STATE", "ws")):
        env[k] = os.path.join(td, f)
    env["OT_PAPER_TRADING"] = "True"
    env["OT_CLOCKSEAM_WALL"] = wall
    env.pop("PYTHONPATH", None)
    r = subprocess.run([sys.executable, "-c", SHIFT + DRIVER, ROOT], capture_output=True, text=True, env=env,
                       timeout=600, cwd=td)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    try:
        return json.loads(last)
    except ValueError:
        return {"error": f"rc={r.returncode} {r.stderr.strip()[-400:]}"}


def main():
    print("check_exit_clock_seam")
    try:
        import pandas  # noqa: F401
        import utils.time_utils as TU
        import execution.exit_engine as XE
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    c1()

    # ── C2 the seam ─────────────────────────────────────────────────────────────────────────────────────────────
    from datetime import datetime as _RD, timezone
    ET = TU.ET
    saved = (XE.now_et, XE.now_utc, XE.is_hard_close_time, XE.datetime)
    ident = XE.now_et is TU.now_et and XE.now_utc is TU.now_utc
    probes, ep_ok = [], False
    try:
        pinned = ET.localize(_RD(2026, 12, 2, 13, 0, 0, 123456))
        XE.now_utc = lambda: pinned.astimezone(timezone.utc)
        ep = getattr(XE, "_epoch_now", None)
        ep_ok = ep is not None and ep() == pinned.timestamp()

        class _Frozen(_RD):                                    # the module's datetime frozen at a time nothing is due
            @classmethod
            def now(cls, tz=None):
                v = ET.localize(_RD(2026, 12, 2, 9, 31))
                return v.astimezone(tz) if tz else v.replace(tzinfo=None)
        XE.datetime = _Frozen
        XE.is_hard_close_time = lambda: True
        risk = {"strategy": "BullPutSpread", "short_symbol": "S", "trade_id": "r"}
        plain = {"strategy": "PARK", "option_side": "call", "trade_id": "p"}
        for rr, hms in ((risk, ((15, 44, 59), (15, 45, 0))), (plain, ((15, 49, 59), (15, 50, 0)))):
            for h, m, s in hms:
                v = ET.localize(_RD(2026, 12, 2, h, m, s))
                XE.now_et = lambda v=v: v
                probes.append(bool(XE._eod_due(rr)))
    finally:
        XE.now_et, XE.now_utc, XE.is_hard_close_time, XE.datetime = saved
    check("C2 the seam: now_et / now_utc are time_utils' and _epoch_now / _eod_due follow them",
          ident and ep_ok and probes == [False, True, False, True],
          f"identity {ident}, _epoch_now pinned {ep_ok}, _eod_due {probes} (want [False, True, False, True])")

    # ── C3-C5 the PARK day in a child, at four walls (the real one twice) ─────────────────────────────────────
    res = []
    for w in (WALLS[0],) + WALLS:
        td = tempfile.mkdtemp(prefix="check_exit_clock_seam_")
        try:
            res.append(run_child(w, td))
        finally:
            if os.path.basename(td).startswith("check_exit_clock_seam_"):
                shutil.rmtree(td, ignore_errors=True)
    errs = [r["error"] for r in res if "error" in r]
    if errs:
        check("C3 the PARK day replays in a child", False, errs[0])
        print(f"FAILED: {len(FAILS)} check(s)")
        return 1
    for w, r in zip(("real",) + WALLS, res):
        print(f"        wall {r['wall']} ({w or 'real'}): digest {r['digest']} ticks {r['n']} exits "
              + ", ".join(f"{k} {v[0]}" for k, v in sorted(r["exits"].items())))
    check("C3 two runs at one wall: the same per-tick decisions", res[0]["digest"] == res[1]["digest"],
          f"{res[0]['digest']} vs {res[1]['digest']}")
    digs = {r["digest"] for r in res}
    check("C4 the same decisions at 09:31 ET, 15:56 ET and 00:30 ET (2027-03-14, DST)", len(digs) == 1,
          "digests " + ", ".join(f"{r['wall']}={r['digest']}" for r in res))
    bad = []
    for r in res:
        for tid, (hms, why) in EXPECT.items():
            got = r["exits"].get(tid)
            if not got or got[0] != hms or (why is not None and got[1] != why):
                bad.append(f"{r['wall']} {tid}: {got} want {hms} {why or ''}")
        if r["post_mark"] != EXPECT_PM:
            bad.append(f"{r['wall']} post_mark {r['post_mark']} want {EXPECT_PM}")
    check("C5 the pinned exits (r245: every PARK row at the 15:45 close - no stop, lock or delta floor; OGAP sweep 14:00) and "
          "_post_mark's quote age, at every wall", not bad, "; ".join(bad[:6]))

    if FAILS:
        print(f"FAILED: {len(FAILS)} check(s): {', '.join(FAILS)}")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
