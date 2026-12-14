#!/usr/bin/env python3
"""
tests/check_hard_close_observe.py  v5.0
v5.0  2026-12-13  OTV5 r197 (DER.1) — new. OBSERVATION ONLY: A FLAT BOX KEEPS DERIVING THROUGH THE HARD-CLOSE BRANCH
      (main v5.52 _hard_close_observe; REC-20261211-10). QQQ 2026-12-11: surface_series 15:44:33 -> 16:01:05 and
      indicator_series to 15:44:48 - the branch `continue`d without run_analysis unless a position was managed.

  O1  WIRING: _hard_close_observe(state, pos_mgr, _hc_ctx) is the LAST call of the hard-close branch, after
      handle_hard_close, the managed pass, _paper_wall_close_pass, _park_shadow_pass, _runaway_depth_pass and
      _preempt_step, and before its sleep / continue
  O2  FLAT (no managed ctx this tick, no open position, paper box): run_analysis runs once and clear_blindness runs
      after it, so the BOT IS BLIND latch sees no evidence from this pass
  O3  NOT FLAT: a ctx this tick (a position was managed), an open position, or an open paper-wall position on a live
      box -> run_analysis is NOT called (nothing changes for a box with anything to close)
  O4  NEVER RAISES: run_analysis raising (a FeedBlind, anything) -> clear_blindness still runs, nothing propagates;
      a raising position read -> nothing propagates, run_analysis not called
Born red on r196 (no _hard_close_observe).
Run:  python3 tests/check_hard_close_observe.py
"""
import logging
import os
import sys
import tempfile
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_hard_close_observe_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb"), ("OT_WAREHOUSE_STATE", "ws")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "QQQ"
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


src = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
i = src.find("if is_hard_close_time():\n                handle_hard_close(state)")
j = src.find("time.sleep(POLL_INTERVAL_SECONDS)\n                continue", i)
blk = src[i:j]
order = [blk.find(x) for x in ("handle_hard_close(state)", "pos_mgr.manage_open_position(", "_paper_wall_close_pass(state",
                               "_park_shadow_pass()", "_runaway_depth_pass(_hc_ctx)", "_preempt_step(state",
                               "_hard_close_observe(state, pos_mgr, _hc_ctx)")]
tail = blk[blk.find("_hard_close_observe(state, pos_mgr, _hc_ctx)"):]
check("O1 wired LAST in the hard-close branch (after the close, the managed pass, the paper wall, both records and "
      "_preempt_step; before the sleep)", i > 0 and all(x >= 0 for x in order) and order == sorted(order)
      and tail.count("\n") <= 1, f"order={order}")

try:
    from utils import box_flags as BF
    BF._EFFECTIVE["flags"] = BF.load("QQQ", path=os.path.join(tempfile.mkdtemp(), "NO_FLAGS"))
    import main as M
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - main could not import: {type(exc).__name__}: {exc}")
    sys.exit(2)
logging.disable(logging.CRITICAL)
if not hasattr(M, "_hard_close_observe"):
    print("RED - main has no _hard_close_observe (r196)")
    for n in ("O2", "O3", "O4"):
        check(f"{n} _hard_close_observe exists", False, "r196")
    print("\nRED — %d checks, %d failed" % (len(RAN), len(FAILED)))
    sys.exit(1)

seq = []


def setup(ra=None, wall_open=False):
    seq.clear()
    M.run_analysis = ra or (lambda state: seq.append("run_analysis") or {"price": 1.0})
    M.clear_blindness = lambda: seq.append("clear_blindness")
    M._paper_wall = NS(book=lambda: NS(has_open_position=lambda: wall_open))


def pm(open_=False, boom=False):
    def h():
        if boom:
            raise RuntimeError("book gone")
        return open_
    return NS(has_open_position=h)


setup()
M._hard_close_observe(NS(paper_trading=True), pm(False), None)
check("O2 flat paper box: run_analysis once, then clear_blindness", seq == ["run_analysis", "clear_blindness"], f"{seq}")

res = {}
setup()
M._hard_close_observe(NS(paper_trading=True), pm(False), {"df_1m": None})
res["ctx this tick"] = list(seq)
setup()
M._hard_close_observe(NS(paper_trading=True), pm(True), None)
res["open position"] = list(seq)
setup(wall_open=True)
M._hard_close_observe(NS(paper_trading=False), pm(False), None)
res["paper wall open (live box)"] = list(seq)
setup(wall_open=True)
M._hard_close_observe(NS(paper_trading=True), pm(False), None)
paper_ignores_wall = list(seq)
check("O3 not flat (a managed ctx, an open position, an open paper-wall position on a live box): run_analysis not "
      "called", all(v == [] for v in res.values()) and paper_ignores_wall == ["run_analysis", "clear_blindness"],
      f"{res} paper={paper_ignores_wall}")


class FeedBlind(Exception):
    pass


errs = []


def boom(state):
    seq.append("run_analysis")
    raise FeedBlind("blind")


try:
    setup(ra=boom)
    M._hard_close_observe(NS(paper_trading=True), pm(False), None)
    a = list(seq)
    setup()
    M._hard_close_observe(NS(paper_trading=True), pm(boom=True), None)
    b = list(seq)
    M._hard_close_observe(None, None, None)
except Exception as exc:                                        # noqa: BLE001
    errs.append(repr(exc))
    a = b = None
check("O4 never raises: run_analysis raising still clears the blindness evidence; a raising book read calls nothing",
      not errs and a == ["run_analysis", "clear_blindness"] and b == [], f"errs={errs} a={a} b={b}")

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
