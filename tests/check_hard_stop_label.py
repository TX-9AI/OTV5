#!/usr/bin/env python3
"""
tests/check_hard_stop_label.py  v5.0
v5.0  2026-12-12  OTV5 r193 (EXIT.20; REC-20261204-13; label only) — A HARD STOP NAMES ITS FLOOR'S DISTANCE FROM THE
      SIGNAL'S MARK. UNH read hard_stop_15% and AMZN hard_stop_24% while both floors were 80% of the signal's mark
      (0.58 on 0.725, 1.064 on 1.33): the strategy priced stop_premium off the mark and the label divided it by the
      fill. Real exit engine, evaluate's ORB-family route (_evaluate_orb), a Breakout record (the hard stop still fires
      there; the Runaway's floor is runaway_floor_35 since r190).

  H1   UNH: fill 0.682, mark 0.725, floor 0.58, premium 0.57 -> "hard_stop_20% " (was hard_stop_15%)
  H2   AMZN: fill 1.40, mark 1.33, floor 1.064, premium 1.05 -> "hard_stop_20% " (was hard_stop_24%)
  H3   no mark on the record (missing, None, 0) -> today's fill-based number (1.00 / 0.75 -> hard_stop_25%)
  H4   no stop_premium (the floor falls back to entry x (1 - MAX_LOSS_PCT), the fill's) -> the label is the fill's too
  H5   the DECISION is unchanged: with and without a mark the same premiums exit / hold, the boundary is the same
       (0.58 exits, 0.581 holds), and the pnl= part stays on the fill
  H6   the prefix stays "hard_stop_" and the r139 _stop_key collapses the mark-labelled reason to "hard_stop_#% pnl=#%"
  H7   a RunawayContinuation record carrying a mark still exits at its -35% fill floor as runaway_floor_35 (r190)

Red on r190 (6bb80b8; and on r192, whose label code is r190's): H1 (hard_stop_15%), H2 (hard_stop_24%). H3-H7 pass there (fallback, decision, prefix, r190).
Run:  python3 tests/check_hard_stop_label.py
"""
import os
import sys
import tempfile
os.environ.setdefault("OT_COUNTERFACTUAL_DIR", tempfile.mkdtemp(prefix="cf_"))   # never the live log

_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _root)

FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


def _frame(rows, start="10:19"):
    import pandas as pd
    return pd.DataFrame(
        [{"open": o, "high": h, "low": l, "close": c} for o, h, l, c in rows],
        index=pd.date_range(f"2026-09-08 {start}", periods=len(rows), freq="1min"))


def main() -> int:
    print("check_hard_stop_label — the hard stop's label is the floor's distance from the signal's mark")
    import datetime as _dt
    from zoneinfo import ZoneInfo
    import execution.exit_engine as XE
    import data.derived_store as DS
    from data.derived_store import DerivedStore
    from config import MAX_LOSS_PCT
    _real_dt, _real_hc, _real_store = XE.datetime, XE.is_hard_close_time, DS._store
    ET = ZoneInfo("America/New_York")

    class _Frozen(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return _dt.datetime(2026, 9, 8, 10, 30, tzinfo=ET)
    XE.datetime = _Frozen
    XE.is_hard_close_time = lambda: False
    DS._store = DerivedStore(path=os.path.join(tempfile.mkdtemp(), "derived.db"))
    try:
        xe = XE.ExitEngine(paper_trading=True)
        xe._theta_bleed = lambda *a, **k: False
        xe._velocity_stall = lambda *a, **k: None
        held = _frame([(102.3, 102.5, 102.2, 102.4), (102.4, 102.6, 102.3, 102.45)])
        n = [0]

        def rec(**kw):
            n[0] += 1
            r = {"trade_id": f"hs-{n[0]}", "strategy": "Breakout", "setup_type": "breakout", "direction": "long",
                 "contracts": 1, "status": "open", "target_premium": 9.0, "trail_activation": 9.0,
                 "underlying_stop": 0.0, "underlying_entry": 102.0, "orb_range_high": 101.0,
                 "orb_range_low": 100.0, "entry_time": "2026-09-08T10:05:00"}
            r.update(kw)
            return r

        def ev(r, prem):
            return xe._evaluate_orb(r, prem, held)

        # H1 UNH
        d = ev(rec(entry_premium=0.682, entry_mark_at_fire=0.725, stop_premium=0.58), 0.57)
        check("H1 UNH 0.58 on a 0.725 mark (fill 0.682) reads hard_stop_20%",
              d.should_exit and str(d.exit_reason).startswith("hard_stop_20% "), str(d.exit_reason))
        # H2 AMZN
        d = ev(rec(entry_premium=1.40, entry_mark_at_fire=1.33, stop_premium=1.064), 1.05)
        check("H2 AMZN 1.064 on a 1.33 mark (fill 1.40) reads hard_stop_20%",
              d.should_exit and str(d.exit_reason).startswith("hard_stop_20% "), str(d.exit_reason))
        # H3 fallback
        outs = []
        for extra in ({}, {"entry_mark_at_fire": None}, {"entry_mark_at_fire": 0.0}):
            outs.append(str(ev(rec(entry_premium=1.00, stop_premium=0.75, **extra), 0.70).exit_reason))
        check("H3 no signal mark (missing / None / 0) -> the fill-based hard_stop_25%",
              all(o.startswith("hard_stop_25% ") for o in outs), repr(outs))
        # H4 no stop_premium
        d = ev(rec(entry_premium=1.00, entry_mark_at_fire=1.20, stop_premium=0.0), 0.70)
        want = f"hard_stop_{MAX_LOSS_PCT:.0%} "
        check(f"H4 no stop_premium (floor = the fill's {MAX_LOSS_PCT:.0%}) -> the label is the fill's too ({want.strip()})",
              d.should_exit and str(d.exit_reason).startswith(want), str(d.exit_reason))
        # H5 decision unchanged
        grid = (0.70, 0.57, 0.58, 0.581, 0.60, 0.80)
        with_m = [ev(rec(entry_premium=0.682, entry_mark_at_fire=0.725, stop_premium=0.58), p).should_exit
                  for p in grid]
        no_m = [ev(rec(entry_premium=0.682, stop_premium=0.58), p).should_exit for p in grid]
        d = ev(rec(entry_premium=0.682, entry_mark_at_fire=0.725, stop_premium=0.58), 0.57)
        pnl = f"pnl={(0.57 - 0.682) / 0.682:.1%}"
        check("H5 same exits with and without a mark (0.58 exits, 0.581 holds); pnl= stays on the fill",
              with_m == no_m and with_m == [False, True, True, False, False, False]
              and str(d.exit_reason).endswith(pnl), f"{with_m} vs {no_m}; {d.exit_reason!r} want {pnl}")
        # H6 prefix + stop key
        key = XE._stop_key(str(d.exit_reason)) if hasattr(XE, "_stop_key") else None
        check("H6 prefix 'hard_stop_' kept; _stop_key -> 'hard_stop_#% pnl=#%'",
              str(d.exit_reason).startswith("hard_stop_") and key == "hard_stop_#% pnl=#%", repr(key))
        # H7 Runaway floor
        rr = rec(strategy="RunawayContinuation", setup_type="runaway", entry_premium=1.00,
                 entry_mark_at_fire=1.25, stop_premium=0.80, underlying_entry=101.85)
        d7 = ev(rr, 0.64)
        check("H7 a Runaway with a mark exits at its -35% fill floor as runaway_floor_35",
              d7.should_exit and str(d7.exit_reason).startswith("runaway_floor_35 "), str(d7.exit_reason))
    finally:
        XE.datetime, XE.is_hard_close_time, DS._store = _real_dt, _real_hc, _real_store

    print()
    if FAILED:
        print(f"FAIL: {len(FAILED)} check(s): {', '.join(FAILED)}")
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
