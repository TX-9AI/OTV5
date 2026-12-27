#!/usr/bin/env python3
"""
tests/check_trail_activation_keep.py  v5.0
v5.0  2026-12-27  OTV5 r232 (EXIT.7 MIRROR; REC-20261128-9) — new; mirrors mainline otv4 r497's gate of the same name
      (075c95a, K1-K7) onto OTV5's engine. THE TRAIL'S FIRST TICK NEVER LOWERS THE STOP.

Drives the REAL execution/exit_engine.ExitEngine (_update_trail directly, and evaluate on a RunawayContinuation record;
the hard close pinned off). Entry 1.00, trail_activation 1.50.
  K1  a stored trail ABOVE the seed and the ratchet (1.40, e.g. the FVG trail written first on the tick) is kept at
      activation (mark 1.55): 1.40, not max(1.25 seed, the 1.275 gain floor) as r231 wrote
  K2  control, r497's scope: the structure-trail variant (r91, Breakout) still seeds its structure floor - a stored
      1.20 FVG level is replaced by the 0.80 floor and the 25%-behind ratchet (1.55 x 0.75 = 1.1625), as before
  K3  control: where the seed is the higher (stored 1.10) it still seeds 1.25 and the ratchet still raises it after
      activation (mark 2.00 -> the gain floor 1.50)
  K4  control: below activation (1.45) nothing arms, None is returned and the stored trail is untouched
  K5  the activation logs its level and names a kept trail ("kept the stored trail over the $1.25 seed"); a seed
      that wins logs no such words
  K6  through evaluate: a RunawayContinuation record whose engine holds a 1.40 trail before activation keeps 1.40 at
      1.55 (the decision's new_trail_stop is 1.40) and then exits at 1.38 on the trail - the path r190 / r216 left in
      place (step 4 of _evaluate_orb after the structure line and the profit lock hold)
  K7  no position ever sees its stored trail fall at activation: 40 seeded levels x 6 activation marks, the trail
      after the first activation is >= the level held before it
Born red on r231 at K1, K5, K6, K7; K2, K3 and K4 are controls.
Run:  python3 tests/check_trail_activation_keep.py
"""
import logging
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TMP = tempfile.mkdtemp(prefix="check_trail_activation_keep_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))

FAILED = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.lines = []

    def emit(self, r):
        self.lines.append(r.getMessage())


def rec(tid, **kw):
    r = {"trade_id": tid, "symbol": "QQQ", "strategy": "RunawayContinuation", "setup_type": "x", "direction": "long",
         "option_side": "call", "contracts": 10, "entry_premium": 1.00, "stop_premium": 0.65,
         "target_premium": 2.00, "trail_activation": 1.50, "underlying_entry": 720.0, "underlying_stop": 0.0,
         "underlying_target": 725.0, "status": "open", "is_butterfly": 0, "is_condor_leg": 0, "trail_stop": 0.0}
    r.update(kw)
    return r


print("check_trail_activation_keep — r232 (EXIT.7 mirror)")
import execution.exit_engine as XE                             # noqa: E402
from execution.exit_engine import ExitEngine                   # noqa: E402

XE.is_hard_close_time = lambda *a, **k: False
XE._eod_due = lambda r: False
cap = _Cap()
XE.logger.addHandler(cap)
XE.logger.setLevel(logging.INFO)


def r4(v):
    return None if v is None else round(float(v), 4)


# K1
e = ExitEngine(paper_trading=True)
e._trail_stops["k1"] = 1.40
t = e._update_trail("k1", 1.55, 1.00, 1.50, 0.65)
check("K1 a stored 1.40 is kept at activation (1.55), not max(seed 1.25, gain floor)",
      r4(t) == 1.40 and r4(e._trail_stops["k1"]) == 1.40 and e._trail_active.get("k1") is True, "trail %r" % t)

# K2
e = ExitEngine(paper_trading=True)
e._trail_stops["k2"] = 1.20
t = e._update_trail("k2", 1.55, 1.00, 1.50, 0.80, structure_trail=True)
check("K2 control: the structure variant still seeds its 0.80 floor (then 1.55 x 0.75), r497's scope",
      r4(t) == 1.1625 and r4(e._trail_stops["k2"]) == 1.1625, "trail %r" % t)

# K3
e = ExitEngine(paper_trading=True)
e._trail_stops["k3"] = 1.10
t1 = e._update_trail("k3", 1.55, 1.00, 1.50, 0.65)
t2 = e._update_trail("k3", 2.00, 1.00, 1.50, 0.65)
floor2 = XE._gain_floor(1.00, 2.00, XE.TRAIL_GAIN_LOCK)
check("K3 control: the seed governs when higher (1.25 over a stored 1.10 at 1.55); the ratchet raises it at 2.00",
      r4(t1) == max(1.25, r4(XE._gain_floor(1.00, 1.55, XE.TRAIL_GAIN_LOCK))) and r4(t2) == r4(max(t1, floor2)),
      "%r %r" % (t1, t2))

# K4
e = ExitEngine(paper_trading=True)
e._trail_stops["k4"] = 1.16
t = e._update_trail("k4", 1.45, 1.00, 1.50, 0.65)
check("K4 control: below activation nothing arms; the stored trail stands", t is None
      and not e._trail_active.get("k4") and r4(e._trail_stops["k4"]) == 1.16, "%r" % t)

# K5
acts = [ln for ln in cap.lines if "TRAIL ACTIVATED" in ln]
check("K5 the activation logs its level and names a kept trail; a winning seed does not",
      any("k1" in ln and "initial_trail=$1.40" in ln and "kept the stored trail over the $1.25 seed" in ln
          for ln in acts)
      and any("k3" in ln and "initial_trail=$1.25" in ln and "kept" not in ln for ln in acts), acts)

# K6
e = ExitEngine(paper_trading=True)
e._trail_stops["k6"] = 1.40
r = rec("k6")
d1 = e.evaluate(r, 1.55)
d2 = e.evaluate(r, 1.38)
check("K6 through evaluate (RunawayContinuation): a held 1.40 is kept at activation (new_trail_stop 1.40) and the "
      "trade exits at 1.38 on the trail",
      r4(d1.new_trail_stop) == 1.40 and not d1.should_exit and d2.should_exit and "trail" in (d2.exit_reason or ""),
      "d1 %r %r | d2 %r %r" % (d1.new_trail_stop, d1.exit_reason, d2.should_exit, d2.exit_reason))

# K7
bad = []
for i in range(40):
    held = 0.70 + i * 0.03
    for mark in (1.50, 1.55, 1.70, 1.90, 2.30, 3.00):
        e = ExitEngine(paper_trading=True)
        e._trail_stops["k7"] = held
        e._update_trail("k7", mark, 1.00, 1.50, 0.65)
        if e._trail_stops["k7"] < held - 1e-9:
            bad.append((round(held, 2), mark, round(e._trail_stops["k7"], 4)))
check("K7 no stored trail falls at activation (40 levels x 6 marks)", not bad, bad[:5])

print()
print("FAIL: " + " ".join(FAILED) if FAILED else "PASS")
sys.exit(1 if FAILED else 0)
