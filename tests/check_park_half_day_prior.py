#!/usr/bin/env python3
"""
tests/check_park_half_day_prior.py  v5.0
v5.0  2026-12-29  OTV5 r241 (PARK.10; REC-20261228-3; trading behaviour - the equity commitment gate's fail-closed read)
      — NEW. A COMPLETE HALF-DAY PRIOR SESSION IS A COMPLETE PRIOR SESSION. 12-28 (after the 12-24 13:00 half day): CVX,
      GOOGL, NFLX, TSLA and UNH read "commitment gate STARVED ... prior session from 210 bars" (PARK_COMMIT_MIN_PRIOR_BARS
      370 of 390) and paged a thin tape that was whole.

The real strategy/park_plan through a scratch feed store (OT_FEED_DB) and pure session dicts; the market calendar is the
real utils/market_calendar (12-24 and 11-27 listed 13:00 closes). No network.
  D1  THE 12-28 SHAPE: the newest prior session is 2026-12-24 with its 210 bars (09:30-12:59) -> tape_short names no
      "prior session" shortfall on the name or the pair (r238: "prior session from 210 bars")
  D2  THE HALF DAY'S OWN ALLOWANCE: 190 of 210 reads complete, 189 is STARVED ("prior session from 189 bars") - the same
      20-bar allowance a 390-bar day has (prior_min_bars 190 on 12-24 and on 11-27)
  D3  A FULL DAY IS UNCHANGED: a newest prior session of 2026-12-23 needs 370 (369 STARVED, 370 complete); 210 bars on a
      full day is STARVED as before
  D4  NO DATE, NO RELIEF: a session dict without "prior_days" (every older caller's shape) keeps 370 whatever its length
  D5  THE EARLY WATCH AGREES: tape_gaps (the 10:xx watch and the candle feed's re-pull trigger) names no prior-session gap
      after the complete half day, and still names one for 210 bars after a full day
  D6  THROUGH THE STORE: session_bars on a feed store holding 12-28 (to 10:59), 12-24 (210 bars), 12-23 and earlier full
      days returns prior_days [12-24, 12-23, ...] aligned with prior; commitment_gate on it has no shortfall
  D7  THE 12-28 DECISION STILL FAILS: QQQ's real 12-28 first hour (09:30 open 676.11 -> 10:30 close 676.4201, +0.046%,
      S3 warehouse 1m) against PARK_MOVE_PCT 0.20 -> pair_agrees False, passes False, nothing short - refused at
      pair_agrees, not STARVED (the recap's replay; the full replay of all 12 post-half-day equity decisions, 11-30 and
      12-28, is in row PARK.10: 12 change STARVED -> REFUSED, none to a trade)
  D8  NO KNOB: PARK_COMMIT_MIN_PRIOR_BARS stays 370, no new PARK_COMMIT_* key in config / configure.sh / env; the relief
      reads utils.market_calendar.close_shift_minutes
Red on r240 (its build commit): D1 D2 D5 D6 D7 (no prior_min_bars / prior_days: a half day is judged against 370, so D7's tape
reads STARVED before pair_agrees). D3 D4 D8 hold there by construction (the full-day rule is unchanged).
Run:  python3 tests/check_park_half_day_prior.py
"""
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_park_half_day_prior.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_PLAN_STATES_FILE", "ps.json")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "CVX"
FAILED = []
ET = ZoneInfo("America/New_York")


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import config                                               # noqa: E402
    from strategy import park_plan as PP                        # noqa: E402
    from utils import market_calendar as MC                     # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
    sys.exit(2)
HAVE = hasattr(PP, "prior_min_bars")
D1228, D1224, D1223, D1127 = date(2026, 12, 28), date(2026, 12, 24), date(2026, 12, 23), date(2026, 11, 27)


def hm(i):
    return "%02d:%02d" % (9 + (30 + i) // 60, (30 + i) % 60)


def flat(px, n=390, vol=1000.0):
    return {hm(i): (px, px + 0.1, px - 0.1, px, vol) for i in range(n)}


def today(o, c1030, n=90, vol=1000.0):
    """09:30-10:59 (90 bars): linear o -> c1030 by 10:30, flat after."""
    out = {}
    for i in range(n):
        px = o + (c1030 - o) * min(i, 60) / 60.0
        out[hm(i)] = (px, px + 0.05, px - 0.05, px, vol)
    return out


def sessions_before(d, n):
    out, x = [], d
    while len(out) < n:
        x -= timedelta(days=1)
        if MC.is_trading_day(x):
            out.append(x)
    return out


def sess(prior0_n, prior0_day, with_days=True, o=100.0, c=100.5):
    pd = [prior0_day] + [x for x in sessions_before(prior0_day, 5)]
    pr = [flat(99.0, prior0_n)] + [flat(99.0) for _ in range(5)]
    out = {"today": today(o, c), "prior": pr}
    if with_days:
        out["prior_days"] = pd
    return out


def prior_short(lst):
    return [s for s in lst if "prior session from" in s]


def ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def main():
    print("check_park_half_day_prior")
    pmb = getattr(PP, "prior_min_bars", lambda s: config.PARK_COMMIT_MIN_PRIOR_BARS)
    # D1
    n_, p_ = sess(210, D1224), sess(210, D1224, o=676.11, c=676.4201)
    s1 = PP.tape_short(n_) + PP.tape_short(p_)
    check("D1 THE 12-28 SHAPE: a complete 12-24 half day (210 bars) is a complete prior session on the name and the pair",
          not prior_short(s1) and not s1, f"short {s1}")
    # D2
    s190, s189 = PP.tape_short(sess(190, D1224)), PP.tape_short(sess(189, D1224))
    check("D2 THE HALF DAY'S OWN ALLOWANCE: 190 of 210 complete, 189 STARVED; prior_min_bars 190 on 12-24 and 11-27",
          not prior_short(s190) and prior_short(s189) == ["prior session from 189 bars"]
          and pmb({"prior_days": [D1224]}) == 190 and pmb({"prior_days": [D1127]}) == 190,
          f"190 {s190} 189 {s189} min {pmb({'prior_days': [D1224]})} / {pmb({'prior_days': [D1127]})}")
    # D3
    s369, s370, s210f = (PP.tape_short(sess(369, D1223)), PP.tape_short(sess(370, D1223)),
                         PP.tape_short(sess(210, D1223)))
    check("D3 A FULL DAY IS UNCHANGED: 369 STARVED, 370 complete, 210 STARVED; prior_min_bars 370 on 12-23",
          prior_short(s369) == ["prior session from 369 bars"] and not prior_short(s370)
          and prior_short(s210f) == ["prior session from 210 bars"] and pmb({"prior_days": [D1223]}) == 370,
          f"{s369} {s370} {s210f}")
    # D4
    s_old = PP.tape_short(sess(210, D1224, with_days=False))
    check("D4 NO DATE, NO RELIEF: no 'prior_days' -> 370 (210 bars STARVED); prior_min_bars({}) == 370",
          prior_short(s_old) == ["prior session from 210 bars"] and pmb({}) == 370 and pmb(None) == 370, f"{s_old}")
    # D5
    g_half, g_full = PP.tape_gaps(sess(210, D1224), (10, 15)), PP.tape_gaps(sess(210, D1223), (10, 15))
    check("D5 THE EARLY WATCH AGREES: tape_gaps names no prior-session gap after the half day, and one after a full day",
          not prior_short(g_half) and prior_short(g_full) == ["prior session from 210 bars"], f"{g_half} {g_full}")
    # D6
    feed = os.environ["OT_FEED_DB"]
    c = sqlite3.connect(feed)
    c.execute("CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER "
              "NOT NULL, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, "
              "ts_epoch_ms))")
    rows = []
    days = [(D1228, today(100.0, 100.6))] + [(D1224, flat(99.0, 210))] + [(d, flat(99.0))
                                                                          for d in sessions_before(D1224, 6)]
    for sym in ("CVX", "QQQ"):
        for d, bars in days:
            for k, (o, h, l, cl, v) in bars.items():
                rows.append((sym, "1m", ms(d, int(k[:2]), int(k[3:])), o, h, l, cl, v))
    c.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()
    ns, ps = PP.session_bars("CVX", D1228), PP.session_bars("QQQ", D1228)
    want = [D1224] + sessions_before(D1224, 5)
    g = PP.commitment_gate(ns, ps, "long") if isinstance(ns, dict) and isinstance(ps, dict) else {"short": ["unread"]}
    check("D6 THROUGH THE STORE: session_bars returns prior_days [12-24, 12-23, ...] aligned with prior (210, 390 ...); "
          "commitment_gate has no shortfall",
          isinstance(ns, dict) and ns.get("prior_days") == want and len(ns["prior"][0]) == 210
          and len(ns["prior"][1]) == 390 and not g["short"],
          f"days {isinstance(ns, dict) and ns.get('prior_days')} want {want} short {g.get('short')}")
    # D7 - QQQ's real 12-28 first hour (warehouse 1m: 09:30 open, 10:30 close)
    q = sess(210, D1224, o=676.11, c=676.4201)
    g7 = PP.commitment_gate(sess(210, D1224, o=100.0, c=100.6), q, "long")
    mv = PP.read_name(q["today"], q["prior"])["move_pct"]
    check("D7 THE 12-28 DECISION STILL FAILS: QQQ +0.046% (676.11 -> 676.4201) < PARK_MOVE_PCT -> pair_agrees False, "
          "passes False, nothing short (refused at pair_agrees, not STARVED)",
          mv is not None and abs(mv - 0.046) < 0.001 and not g7["pair_agrees"] and not g7["passes"] and not g7["short"],
          f"move {mv} gate {g7}")
    # D8
    cfg = open(os.path.join(ROOT, "config.py")).read()
    conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    src = open(os.path.join(ROOT, "strategy", "park_plan.py")).read()
    keys = set(re.findall(r"^(PARK_COMMIT_[A-Z_]+)\s*=", cfg, re.M))
    check("D8 NO KNOB: PARK_COMMIT_MIN_PRIOR_BARS 370; the PARK_COMMIT_* keys are r238's; no env / configure.sh key; the "
          "relief reads market_calendar.close_shift_minutes",
          config.PARK_COMMIT_MIN_PRIOR_BARS == 370
          and keys == {"PARK_COMMIT_SKIP", "PARK_COMMIT_HOUR_ET", "PARK_COMMIT_WICK", "PARK_COMMIT_PART_ET",
                       "PARK_COMMIT_LOOKBACK", "PARK_COMMIT_PART_MIN", "PARK_COMMIT_PART_SANE",
                       "PARK_COMMIT_MIN_HOUR_BARS", "PARK_COMMIT_MIN_PART_BARS", "PARK_COMMIT_MIN_PRIOR",
                       "PARK_COMMIT_MIN_PRIOR_BARS"}
          and "PARK_COMMIT" not in conf and not re.search(r"(environ|getenv)[^\n]*HALF", src)
          and (not HAVE or "close_shift_minutes" in src), f"keys {sorted(keys)}")
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — a complete half-day prior session reads complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
