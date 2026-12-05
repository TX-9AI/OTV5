#!/usr/bin/env python3
# tests/check_spx_tick.py  v5.1
# v5.1  2026-12-04  OTV5 r177 (ROUND.1) — REWRITTEN TO THE NEW DIRECTION, NOT DELETED: _round_to_tick takes a REQUIRED
#       side and snaps TOWARD THE FILL SIDE (a sale DOWN, a buy-back UP) through tick_size.snap_fill - was NEAREST (the
#       2026-12-04 operator reversal of "always round in our favour"). The tick regimes T1-T5 assert are unchanged
#       (SPX/SPXW single >= $3 dimes, < $3 nickels, a spread nickels, QQQ pennies); each is now read for both sides.
#       The body is no longer byte-identical with otv4's gate (otv4 is frozen).
# v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
# v1.0  2026-10-03  OTV4TEST r190 (AUD.1) — shared with otv4 TICK.1. Everything after the closing
#       docstring is byte-identical with otv4's gate; these lines and the r106 venv bootstrap sit ABOVE
#       the docstring so the body hash holds and the lander (system python3) can import the modules.
import glob as _g, os as _o, sys as _s          # OTV4TEST: r106 venv bootstrap, kept ABOVE the docstring
for _sp in _g.glob(_o.path.join(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))),
                                "venv", "lib", "python*", "site-packages")):
    if _sp not in _s.path:                       # so the shared body below is byte-identical with otv4's
        _s.path.insert(1, _sp)
"""
tests/check_spx_tick.py  v1.0
v1.0  2026-10-03  TICK.1 — AN SPX SINGLE-LEG CLOSE AT $3+ POSTS IN DIMES.

  Cboe: SPX/SPXW series trade in $0.05 below $3.00 and $0.10 at or above.
  ExitEngine._round_to_tick used $0.05 for SPX at every premium, so a live
  single-leg close at 12.35 would be rejected. Drives the REAL _round_to_tick.
  (r177: each now read for BOTH sides, toward the fill side - a sale DOWN, a buy-back UP; was nearest)
  T1  SPX single leg 12.37 -> sale 12.30 / buy-back 12.40 (dimes; the defect: 12.35)
  T2  SPXW single leg 3.04 -> 3.00 / 3.10 (at the boundary, dimes)
  T3  SPX single leg 2.37 -> 2.35 / 2.40 (below $3, nickels)
  T4  SPX spread (not single_leg) 12.37 -> 12.35 / 12.40 (nickels)
  T5  QQQ single leg 12.37 -> 12.37 (pennies, on the grid)
  BORN RED on otv4 2220461 at T1 T2 (no single_leg parameter there).

Run:  python3 tests/check_spx_tick.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PROBLEMS = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        PROBLEMS.append(name)


def rt(price, sym, single, side):
    from execution.exit_engine import ExitEngine
    return ExitEngine._round_to_tick(price, {"symbol": sym}, single_leg=single, side=side)


def main():
    for nm, px, sym, single, sell_want, buy_want in (
            ("T1 SPX single leg 12.37 (dimes)", 12.37, "SPX", True, 12.30, 12.40),
            ("T2 SPXW single leg 3.04 (at the boundary, dimes)", 3.04, "SPXW", True, 3.00, 3.10),
            ("T3 SPX single leg 2.37 (below $3, nickels)", 2.37, "SPX", True, 2.35, 2.40),
            ("T4 SPX spread 12.37 (not single_leg: nickels)", 12.37, "SPX", False, 12.35, 12.40),
            ("T5 QQQ single leg 12.37 (pennies: on the grid, unchanged)", 12.37, "QQQ", True, 12.37, 12.37)):
        s_got, b_got = rt(px, sym, single, "sell"), rt(px, sym, single, "buy")
        check(f"{nm}: sale -> {sell_want:.2f}, buy-back -> {buy_want:.2f} (toward the fill side, r177)",
              abs(s_got - sell_want) < 1e-9 and abs(b_got - buy_want) < 1e-9, f"got sell {s_got} buy {b_got}")
    print("=" * 60)
    if PROBLEMS:
        print(f"RED — {len(PROBLEMS)} failed: {PROBLEMS}")
        return 1
    print("GREEN — SPX single-leg closes post a valid increment")
    return 0


if __name__ == "__main__":
    sys.exit(main())
