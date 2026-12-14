#!/usr/bin/env python3
"""
tests/check_paper_close_watch.py  v5.0
v5.0  2026-12-13  OTV5 r197 (PAPER.3) — new. ALERT ONLY: A PAPER CLOSE STILL UNFILLED AFTER 90 s PAGES ONCE, ROUTED
      THROUGH CONTROL, NEVER AS A CASH EMERGENCY (execution/exit_engine v5.40; REC-20261210-6: CVX 12-10, a 161-minute
      paper close with no page because r171's net returns on paper).

Driven through ExitEngine.place_exit_order on a PAPER engine with the r181 strict close stubbed to miss (or fill) and
the module clock seam (_epoch_now) pinned; the page sink is _alert_live_exit_once.
  P1  a strict paper close missing at t=0/30/60/89: no page; at t=95: ONE page "PAPER close STILL NOT FILLED at 90 s
      <ref> (<reason>): 1 contract(s) still OPEN on paper; mark 1.20 ..."; t=130, 300: no second page
  P2  a close filling on its 3rd pass clears the watch keys and never pages; passes 100 s apart (> CLOSE_WATCH_GAP_S)
      restart the clock (t=0, t=100: no page)
  P3  ROUTING: the paper text does NOT match alert_route CRITICAL_RE (so it goes via control, triaged) while the live
      "LIVE close STILL NOT FILLED after 90 s" text still does; CRITICAL_RE is unchanged (A11's dtp parity holds)
  P4  NOTHING ELSE: the FillResult returned is the strict close's own object; a live engine's _paper_watch_* are no-ops;
      the hooks never raise (a garbage record); the live _close_watch_begin / _end bodies are not edited (they still
      return on paper first); the hard-close cross is not wrapped
Born red on r196 (no _paper_watch_begin / _end; no page at P1).
Run:  python3 tests/check_paper_close_watch.py
"""
import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_paper_close_watch_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "QQQ"
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import execution.exit_engine as EE
    from execution.exit_engine import FillResult
    from notifications import alert_route as AR
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - {type(exc).__name__}: {exc}")
    sys.exit(2)

logging.disable(logging.CRITICAL)
T0 = datetime(2026, 12, 10, 15, 1, 3, tzinfo=timezone.utc).timestamp()   # 10:01:03 ET, no end-of-day path
_T = [T0]
EE._epoch_now = lambda: _T[0]
from utils.time_utils import ET                                # noqa: E402
EE.now_et = lambda: datetime.fromtimestamp(_T[0], ET)
EE.now_utc = lambda: datetime.fromtimestamp(_T[0], timezone.utc)
HAS = hasattr(EE.ExitEngine, "_paper_watch_begin")
if not HAS:
    print("RED - ExitEngine has no _paper_watch_begin / _paper_watch_end (r196)")


def rec(n=[0]):
    n[0] += 1
    return {"trade_id": "cvx%05d-d4d2-88e4" % n[0], "contracts": 1, "strategy": "RunawayContinuation",
            "option_symbol": "CVX   261210C00150000", "symbol": "CVX"}


def engine(fill_at=None, paper=True):
    e = EE.ExitEngine(paper_trading=paper)
    pages = []

    def once(tid, kind, msg):                                   # the real one's dedupe, without the send
        if (tid, kind) in e._live_exit_alerted:
            return
        e._live_exit_alerted.add((tid, kind))
        pages.append((kind, msg))
    e._alert_live_exit_once = once
    e._paper_strict_shape = lambda r: True
    calls = {"n": 0, "res": []}

    def strict(r, reason, mark):
        calls["n"] += 1
        r["_exit_last_limit"] = 1.23
        res = FillResult(confirmed=(fill_at is not None and calls["n"] >= fill_at), fill_price=1.23,
                         detail="stub")
        calls["res"].append(res)
        return res
    e._paper_close_strict = strict
    e._stamp_exit_latency = lambda r, res: res
    e.latch_exit = lambda r, reason: None
    e._latch_release = lambda r: None
    return e, pages, calls


def run(times, fill_at=None):
    e, pages, calls = engine(fill_at)
    r = rec()
    outs = []
    for t in times:
        _T[0] = T0 + t
        outs.append(e.place_exit_order(r, "runaway_thesis_dead", 1.20))
    return e, r, pages, calls, outs


# P1
_e, r1, p1, c1, o1 = run([0, 30, 60, 89])
no_early = not p1
_e2, r2, p2, c2, o2 = run([0, 30, 60, 95, 130, 300])
txt = p2[0][1] if p2 else ""
check("P1 strict paper misses: none by t=89; ONE page at t=95 'PAPER close STILL NOT FILLED at 90 s <ref> "
      "(runaway_thesis_dead): 1 contract(s) still OPEN on paper; mark 1.20; last limit 1.23; first attempt 10:01:03 ET'"
      "; none after", HAS and no_early and len(p2) == 1 and p2[0][0] == "paper-still-unfilled"
      and txt.startswith("PAPER close STILL NOT FILLED at 90 s cvx")
      and "(runaway_thesis_dead): 1 contract(s) still OPEN on paper; mark 1.20; last limit 1.23; first attempt "
          "10:01:03 ET (95 s ago)" in txt, f"early={p1} pages={p2}")

# P2
_e3, r3, p3, c3, o3 = run([0, 30, 60, 95], fill_at=3)
_e4, r4, p4, c4, o4 = run([0, 100])
check("P2 a fill on the 3rd pass clears the keys, no page; passes 100 s apart restart the clock",
      HAS and not p3 and not [k for k in r3 if "paper_watch" in k] and not p4, f"p3={p3} keys={list(r3)} p4={p4}")

# P3
live_txt = ("LIVE close STILL NOT FILLED after 90 s cvx00001 (runaway_thesis_dead): 1 of 1 contract(s) still OPEN; "
            "close order(s) 1; mark 1.20")
src_ar = open(os.path.join(ROOT, "notifications", "alert_route.py")).read()
check("P3 routing: the paper page is not cash-critical (via control); the live page still is; CRITICAL_RE keeps "
      "'STILL NOT FILLED after' word for word", bool(txt) and not AR.CRITICAL_RE.search(txt)
      and bool(AR.CRITICAL_RE.search(live_txt)) and "|STILL NOT FILLED after|" in src_ar, f"txt={txt!r}")

# P4
same_obj = all(a is b for a, b in zip(o2, c2["res"])) and len(o2) == len(c2["res"])
el, pl, _cl = engine(paper=False)
rl = rec()
errs = []
try:
    el._paper_watch_begin(rl)
    _T[0] = T0 + 500
    el._paper_watch_end(rl, FillResult(confirmed=False), "x", 1.0)
    ep, pp, _cp = engine()
    ep._paper_watch_begin(None)
    ep._paper_watch_end({"trade_id": object(), "_paper_watch_first": "garbage"}, None, None, "x")
except Exception as exc:                                        # noqa: BLE001
    errs.append(repr(exc))
src = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()


def body(name):
    i = src.find(f"    def {name}(")
    return src[i:src.find("\n    def ", i + 10)]


live_ok = ("if self.paper_trading:\n                return" in body("_close_watch_begin")
           and "if self.paper_trading:\n                return" in body("_close_watch_end")
           and "LIVE close STILL NOT FILLED after" in body("_close_watch_end"))
i = src.find('if "hard_close" in (reason or "").lower():\n                if hard_close_order_mode')
j = src.find("self._paper_watch_begin(record)", i)
k = src.find("_res = self._paper_close_strict(record, reason, float(mark_price))", i)
wrap_ok = 0 < i < j < k and src.count("self._paper_watch_begin(record)") == 1
check("P4 nothing else: the strict close's own FillResult is returned; live engine no-op; never raises; the live "
      "_close_watch_* untouched; only the strict paper close is wrapped (after the hard-close cross branch)",
      HAS and same_obj and not pl and not [k_ for k_ in rl if "paper_watch" in k_] and not errs and live_ok and wrap_ok,
      f"same={same_obj} pl={pl} errs={errs} live_ok={live_ok} wrap={wrap_ok}")

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
