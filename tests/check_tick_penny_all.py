#!/usr/bin/env python3
"""
tests/check_tick_penny_all.py  v5.0
v5.0  2026-12-29  OTV5 r242 (TICK.4; HYG.15 #6, operator yes 2026-12-28) — NEW. THE TICK FALLBACK KNOWS THE ALL-PENNY CLASSES,
      AND A FAILED VENUE-RULE FETCH IS RETRIED (at most once per FETCH_RETRY_S, never for the life of the process).

The real execution/tick_size with its module clock replaced by a fake monotonic one. No network.
  K1  NO RULE, NO QUOTE PROOF: resolve("QQQ", 3.50) == (0.01, "list"); SPY 10.00 and IWM 3.00 the same; QQQ 2.00 0.01
  K2  EVERY OTHER CLASS UNCHANGED: SPX 3.50 -> 0.10, SPX 2.00 -> 0.05 (index options are not penny); CVX (a penny class)
      3.50 -> 0.05, 2.00 -> 0.01; a name in no list 3.50 -> 0.10
  K3  A VENUE RULE STILL WINS: QQQ with a cached rule (<3: 0.01, else 0.05) resolves 0.05 at 3.50 ("venue"), and a
      quote off the nickel still refines it to 0.01 ("quote")
  K4  THE RETRY: after mark_fetch_failed at t=0, needs_venue_rule is False at t=1 and t=599.9, True at t=600; one
      simulated tick a second for 30 minutes, each tick fetching (and failing) only when needs_venue_rule says so ->
      exactly 3 fetches (t=0, 600, 1200), never two inside FETCH_RETRY_S
  K5  A SUCCESS ENDS THE FAILURE: cache_venue_rule after a failure -> needs_venue_rule False and the failure forgotten
  K6  THE PRICE IT MOVES: snap_fill(3.52, "buy", symbol="QQQ") with no rule stays 3.52 (r241: 3.55 on the nickel); a
      sell at 3.53 stays 3.53; SPX 3.52 buy -> 3.60 unchanged
  K7  ONE KNOB-FREE CONSTANT: config.PENNY_ALL == {"QQQ", "SPY", "IWM"}, SPX not in it; FETCH_RETRY_S 600 a module
      float; no env / configure.sh key
Red on r241 (its build commit): K1 K4 K5 K6 K7 (QQQ 0.05 at $3+; the failure latched for the process). K2 K3 hold by construction.
Run:  python3 tests/check_tick_penny_all.py
"""
import os
import re
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


import config                                                   # noqa: E402
from execution import tick_size as TS                           # noqa: E402


class Clock:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def time(self):
        return 1_800_000_000.0 + self.t


CLK = Clock()


def reset():
    TS._VENUE_RULES.clear()
    TS._FETCH_FAILED.clear()
    CLK.t = 0.0


def main():
    print("check_tick_penny_all")
    real_time = getattr(TS, "time", None)
    TS.time = CLK
    try:
        reset()
        k1 = [TS.resolve("QQQ", 3.50), TS.resolve("SPY", 10.0), TS.resolve("IWM", 3.00), TS.resolve("QQQ", 2.00)]
        check("K1 NO RULE, NO QUOTE PROOF: QQQ 3.50 / SPY 10.00 / IWM 3.00 / QQQ 2.00 -> (0.01, 'list')",
              k1 == [(0.01, "list")] * 4, f"{k1}")
        k2 = [TS.resolve("SPX", 3.50), TS.resolve("SPX", 2.00), TS.resolve("CVX", 3.50), TS.resolve("CVX", 2.00),
              TS.resolve("ZZZZ", 3.50)]
        check("K2 EVERY OTHER CLASS UNCHANGED: SPX 0.10 / 0.05, CVX 0.05 / 0.01, an unlisted name 0.10",
              k2 == [(0.10, "list"), (0.05, "list"), (0.05, "list"), (0.01, "list"), (0.10, "list")], f"{k2}")
        TS.cache_venue_rule("QQQ", [NS(value=0.01, threshold=3.0), NS(value=0.05, threshold=None)])
        k3 = [TS.resolve("QQQ", 3.50), TS.resolve("QQQ", 3.50, bid=3.51, ask=3.53)]
        check("K3 A VENUE RULE STILL WINS: 0.05 'venue' at 3.50; an off-nickel quote refines to 0.01 'quote'",
              k3 == [(0.05, "venue"), (0.01, "quote")], f"{k3}")
        reset()
        TS.mark_fetch_failed("QQQ")
        seq = []
        for t in (1.0, 599.9, 600.0):
            CLK.t = t
            seq.append(TS.needs_venue_rule("QQQ"))
        reset()
        fetches = []
        for s in range(1800):
            CLK.t = float(s)
            if TS.needs_venue_rule("QQQ"):
                fetches.append(s)
                TS.mark_fetch_failed("QQQ")
        gaps = [b - a for a, b in zip(fetches, fetches[1:])]
        check("K4 THE RETRY: False at 1 s and 599.9 s, True at 600 s; 30 min of ticks fetch exactly at 0 / 600 / 1200",
              seq == [False, False, True] and fetches == [0, 600, 1200]
              and all(g >= getattr(TS, "FETCH_RETRY_S", 1e9) for g in gaps), f"seq {seq} fetches {fetches[:6]}")
        reset()
        TS.mark_fetch_failed("QQQ")
        TS.cache_venue_rule("QQQ", [NS(value=0.01, threshold=None)])
        check("K5 A SUCCESS ENDS THE FAILURE: needs_venue_rule False, the failure forgotten",
              TS.needs_venue_rule("QQQ") is False and "QQQ" not in TS._FETCH_FAILED, f"{TS._FETCH_FAILED}")
        reset()
        k6 = [TS.snap_fill(3.52, "buy", symbol="QQQ"), TS.snap_fill(3.53, "sell", symbol="QQQ"),
              TS.snap_fill(3.52, "buy", symbol="SPX")]
        check("K6 THE PRICE IT MOVES: QQQ buy 3.52 stays 3.52 (r241 3.55), sell 3.53 stays 3.53; SPX buy 3.52 -> 3.60",
              [round(float(x), 2) for x in k6] == [3.52, 3.53, 3.60], f"{k6}")
        cfg = open(os.path.join(ROOT, "config.py")).read()
        conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
        src = open(os.path.join(ROOT, "execution", "tick_size.py")).read()
        check("K7 PENNY_ALL == {QQQ, SPY, IWM} (no SPX); FETCH_RETRY_S 600.0 a module float; no env / configure.sh key",
              getattr(config, "PENNY_ALL", None) == {"QQQ", "SPY", "IWM"} and getattr(TS, "FETCH_RETRY_S", None) == 600.0
              and not re.search(r"(environ|getenv)[^\n]*(PENNY|RETRY)", cfg + src) and "PENNY_ALL" not in conf
              and "FETCH_RETRY" not in conf, "constants")
    finally:
        if real_time is not None:
            TS.time = real_time
        reset()
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — the all-penny classes stay on the penny; a failed fetch is retried every 10 minutes at most")
    return 0


if __name__ == "__main__":
    sys.exit(main())
