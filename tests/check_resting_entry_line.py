#!/usr/bin/env python3
"""
tests/check_resting_entry_line.py  v5.0
v5.0  2026-12-13  OTV5 r197 (LOG.5) — new. LOG ONLY: A RESTING ONE-SHOT ENTRY IS SAID AS RESTING, NOT AS "Entry order
      failed" AT ERROR (execution/entry_engine v5.25; REC-20261210-8: 12-10, the ERROR on 7 of 7 entries that each filled
      0.19-1.31 s after the post).

  L1  enter() with this fire's order resting (_RESTING holds its pin on this side): ONE INFO "[oneshot] <strategy>
      entry order RESTING - <occ> BUY <n> @ <limit> (order <id>, posted <s> s ago) ..." and NO ERROR; returns None
  L2  enter() with nothing resting (a real no-fill): the ERROR "Entry order failed — no confirmed fill, no position
      recorded" exactly as before; a resting order of ANOTHER pin or the other side (live vs paper) does not count
  L3  resting_note never raises (a garbage signal, a garbage _RESTING entry -> ''), reads _RESTING only (unchanged
      after), and makes no broker call (no session / account touched)
Born red on r196 (no resting_note; the ERROR is logged at L1).
Run:  python3 tests/check_resting_entry_line.py
"""
import logging
import os
import sys
import tempfile
import time
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_resting_entry_line_")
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
    from execution import entry_engine as EE
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - {type(exc).__name__}: {exc}")
    sys.exit(2)


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))


def sig(strategy="RunawayContinuation", side="call", direction="long"):
    return NS(strategy_name=strategy, option_side=side, direction=direction, strike=500.0, entry_premium=1.23,
              contract=NS(symbol="QQQ   261214C00500000"))


def run_enter(paper, seed):
    EE._RESTING.clear()
    EE._RESTING.update(seed)
    eng = EE.EntryEngine.__new__(EE.EntryEngine)
    eng.paper_trading = paper
    eng._timing_fire = lambda s: None
    eng._place_single_leg = lambda s, n: (None, "", 0)
    eng._book_fill = lambda *a, **k: (_ for _ in ()).throw(AssertionError("booked"))
    cap = Cap()
    EE.logger.addHandler(cap)
    EE.logger.setLevel(logging.DEBUG)
    old_open, EE.entries_open = EE.entries_open, (lambda: True)
    from utils import blind_reacquire as BR
    old_hold, BR.hold = BR.hold, (lambda *a, **k: "")
    try:
        out = eng.enter(sig(), NS(contracts=2))
    finally:
        EE.entries_open = old_open
        BR.hold = old_hold
        EE.logger.removeHandler(cap)
    snap = dict(EE._RESTING)
    EE._RESTING.clear()
    return out, cap.recs, snap


def rest(oid="ORD-1", age=0.8, occ="QQQ   261214C00500000", limit=1.25, n=2):
    return NS(occ=occ, limit=limit, contracts=n, oid=oid, t_post=time.time() - age)


PIN = ("RunawayContinuation", "call", "long")
if not hasattr(EE, "resting_note"):
    print("RED - execution/entry_engine has no resting_note (r196)")

# L1
r1 = rest()
out, recs, snap = run_enter(False, {("L",) + PIN: r1})
errs = [m for lv, m in recs if lv >= logging.ERROR]
infos = [m for lv, m in recs if lv == logging.INFO and "RESTING" in m]
check("L1 resting: one INFO '[oneshot] RunawayContinuation entry order RESTING - <occ> BUY 2 @ 1.25 (order ORD-1, "
      "posted .. s ago) ...', no ERROR, returns None, _RESTING unchanged",
      out is None and not errs and len(infos) == 1
      and infos[0].startswith("[oneshot] RunawayContinuation entry order RESTING - QQQ   261214C00500000 BUY 2 @ 1.25 "
                              "(order ORD-1, posted 0.")
      and "booked when it fills" in infos[0] and snap == {("L",) + PIN: r1}, f"out={out} recs={recs}")
out_p, recs_p, _ = run_enter(True, {("P",) + PIN: rest(oid="PAPER-AB12")})
check("L1b paper the same (its own P pin)", out_p is None and any("RESTING" in m and "PAPER-AB12" in m for _, m in recs_p)
      and not [m for lv, m in recs_p if lv >= logging.ERROR], f"{recs_p}")

# L2
want = "Entry order failed — no confirmed fill, no position recorded"
cases = {"none": {}, "other pin": {("L", "PARK", "call", "long"): rest()}, "other side": {("P",) + PIN: rest()}}
bad = {}
for k, seed in cases.items():
    _o, rc, _s = run_enter(False, seed)
    if [m for lv, m in rc if lv >= logging.ERROR] != [want] or any("RESTING" in m for _, m in rc):
        bad[k] = rc
check("L2 a real no-fill (nothing resting / another pin / the paper side on a live engine) keeps the ERROR exactly",
      not bad, f"{bad}")

# L3
errs3 = []
try:
    EE._RESTING.clear()
    EE._RESTING[("L",) + PIN] = NS(occ=None)                    # garbage entry
    a = EE.resting_note(False, sig())
    b = EE.resting_note(False, object())
    c = EE.resting_note(False, None)
except Exception as exc:                                        # noqa: BLE001
    errs3.append(repr(exc))
    a = b = c = "x"
EE._RESTING.clear()
src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
i = src.find("def resting_note(")
body = src[i:src.find("\ndef ", i + 10)]
check("L3 resting_note never raises (garbage -> ''), reads _RESTING only, no broker call",
      not errs3 and a == "" and b == "" and c == "" and "get_session" not in body and "get_account" not in body
      and "_RESTING[" not in body and ".pop(" not in body, f"errs={errs3} a={a!r} b={b!r} c={c!r}")

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
