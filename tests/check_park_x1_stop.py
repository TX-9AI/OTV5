#!/usr/bin/env python3
"""
tests/check_park_x1_stop.py  v5.5
v5.5  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): the X1 stop is RETIRED from PARK (CONT: "no stop, no
      profit target, no trailing exit"); park_plan.stop_fire_read / stop_close_read / atr5_from_bars and
      ExitEngine._park_stop_read stay, uncalled, for the purge. X1-X3: the kept arithmetic is byte for byte the study's
      (ATR5 / stop_level repr equal; _park_stop_read names the study's exit tick and bar, one cent inside holds, the
      completed bar only, the prior session never read) - and evaluate() NEVER exits a PARK row on any of those ticks,
      level crossed or not. X4, X9 unchanged. X5: _park_stop_read still produces the park_stop reason, and a park_stop
      reason is still priced as a floor exit (LIVE: LIMIT 1.00 x3, MARKET; the hard stop's calls) - no CONT exit now
      produces one; park_lock / delta / close keep the walk policy. X6 / X7: the paper SPX path is CONT (10:34
      rest-break trigger, partner QQQ in the store): the fire carries no park_stop_level (the row's column NULL, no
      "[park] stop_level" line), a close far through the old level at 11:10 and a restart (new logger + manager, SELECT
      *) hold, and 15:45 books park_close_15:45_ET at the mark. X8: Runaway's r190 digests unchanged; a PARK row
      without a level no longer runs the lock / delta floor (both paths HOLD) and closes at 15:45, asserted tick by tick
      (and its digest is no longer r162's PARK_NOLEVEL_DIGEST 2a799f10a8bcf1be). X10 / WALL (a LIVE QQQ box, park = paper_only): the CONT
      PARK books paper on the wall with no level, holds through the old stop's bar and a restart + recover, closes
      park_close_15:45_ET at the mark, ZERO broker calls.
v5.4  2026-12-11  OTV5 r190 (STRUCTURE.1) — X8 RE-POINTED (not dropped): the Runaway's decisions changed BY DESIGN at r190
      (the -20% stop became the -35% floor; the premium profit lock), so its digest is r190's, measured with this harness
      for EACH winner-side setting CONTROL may choose before the land (execution/runaway_structure RATCHET_ENABLED x
      WINNER_MODE), each run with the constants pinned and restored. The PARK-without-a-level digest is r162's,
      unchanged. X8 still proves PARK's X1 stop leaves the Runaway's path exactly as its own code decides it.
v5.3  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.2  2026-12-04  OTV5 r178 (MARK.2) — the LADDER is pinned for this check (execution/mark_order.PLAN_MODULE = {}): its Runaway / PARK records now post rapid mark orders by their plan files (PRICING = "mark"); the mechanics pinned here are the ladder plans' and every assertion is unchanged. The mark path: tests/check_mark_rapid.py.
v5.1  2026-12-04  OTV5 r177 (ROUND.1) — X5 REWRITTEN TO THE NEW DIRECTION, NOT DELETED: the sale's mark 1.005 on 1.00 / 1.01
      rounds DOWN, toward the fill side (the operator 2026-12-04 reversed the 2026-08-24 "always round in our favour"
      rule), so park_stop posts LIMIT 1.00, LIMIT 1.00, LIMIT AT THE BID 1.00, MARKET with the hard stop's broker calls,
      and park_lock's walk opens at r98's 1.01 then posts the mark rung (the bid 1.00 on a one-tick book). The policies,
      LIVE.6's steps and the broker calls are unchanged.
v5.0  2026-11-26  OTV5 r166 (PARK.6) — new. PARK'S X1 UNDERLYING STOP, EXACTLY THE SEALED STUDY'S FROZEN RULE, INDEX ONLY.
      The study ~/reviews/studies/PARK_EXHAUSTION_20261126 (arm X1_atr5_1.0, the only finalist that passed every
      pre-registered bar); the operator, 2026-11-26: "Yes to land". At the fire PARK stores stop_level = the 11:00 1m
      close - ATR5 for a call (+ ATR5 for a put), ATR5 = the mean true range of the eighteen 5-minute bars 09:30-10:59
      built from the 1m bars (the first bar's TR = high - low); from the first tick after entry it exits "park_stop"
      when the last COMPLETED 1m close is at or beyond the level (a call: close <= level; a put: close >= level),
      priced as a stop (exit_engine._FLOOR_REASONS: the mark, the mark, the bid, MARKET). QQQ and SPX only. This
      process is a PAPER SPX box (OT_INSTRUMENT=SPX); X10 runs in a child process as a LIVE QQQ box with
      park = paper_only, reusing tests/check_park_paper_wall.py's fake broker.

  X1  ATR5 FROM THE 1m BARS IS THE STUDY'S, BYTE FOR BYTE, ON THREE REAL STORED DAYS (QQQ 2026-11-04 call, SPX
      2026-10-02 call, QQQ 2026-11-25 put; the study's own 1m bars, written to a scratch feed store and read back
      through park_plan.stop_fire_read -> session_bars): ATR5 and stop_level are the study's features.Day numbers
      (repr equal, embedded), 90 1m / 18 5m bars; on each day's real bars after 11:00 the stop holds on every tick up
      to the study's X1 exit tick and fires on that tick, on that bar (11:06 / 11:06 / 12:02). When the study folder
      is on this machine its code recomputes the same numbers (else said, not failed)
  X2  THE LEVEL, EXACTLY: a call whose last completed close is ONE CENT INSIDE the level holds, AT the level exits; a put
      likewise (one cent inside holds, at the level exits); the reason names the bar, the close and the level
  X3  THE COMPLETED BAR ONLY: with the forming bar (the current minute's) beyond the level in the store and the last
      completed one inside, every tick of that minute holds (:03, :30, :59); the first tick of the next minute exits on
      that bar; a bar from the prior session is never read; no completed bar today holds
  X4  EQUITIES NEVER ARM: the scope is named (park_plan.STOP_SYMBOLS == ("QQQ", "SPX")); stop_fire_read on NVDA gives no
      level; an NVDA PARK row carrying a level with a close far beyond it never exits park_stop; a fire's signal on
      an out-of-scope symbol carries no park_stop_level; an ATR5 of zero arms nothing (the study's `if u`)
  X5  PRICED AS A STOP: _exit_policy is "floor" for a real park_stop reason and "walk" for park_lock / park_delta_floor /
      park_close (unchanged); LIVE on a one-tick book (1.00 / 1.01, a stub broker whose every order dies unfilled)
      park_stop posts LIMIT 1.00, LIMIT 1.00, LIMIT AT THE BID 1.00, MARKET (r177; was 1.01, 1.01) with exactly the hard stop's broker calls;
      park_lock still walks; the "park_stop" key matches no other PARK reason
  X6  THE PAPER SPX PATH: the real Park plan fires a SPX CALL at 11:01 (the "[park] stop_level ... (11:00 close ...,
      ATR5 ...)" line logged), the paper EntryEngine books it with park_stop_level on the row (the level the fire
      read), the paper PositionManager holds through a one-cent-inside close and books park_stop at the tick's mark
      when the completed close reaches the level; the row is closed, exit_reason park_stop, P&L at the mark
  X7  A RESTART MID-POSITION KEEPS stop_level: a new TradeLogger and a new PositionManager load the open row from the
      store (get_open_trades, SELECT *), the record carries the same park_stop_level, and the stop fires on the same bar
  X8  RUNAWAY BYTE-IDENTICAL: a RunawayContinuation row's evaluate() decisions over a fixed path digest
      RUNAWAY_DIGESTS_R190 (r190 re-point, per winner-side setting; RUNAWAY_DIGEST was r162 9f2cdeb's); and a PARK row WITHOUT a level (lock / delta floor / close paths) digests
      PARK_NOLEVEL_DIGEST, also r162's
  X9  THE COLUMN: trades has park_stop_level REAL with no default (NULL on a row that carries none); a Runaway row booked
      through _book_fill leaves it NULL
  X10 THE WALL (child process, LIVE QQQ box, park = paper_only, check_park_paper_wall's fake broker): the 11:01 PARK
      books paper on the wall with park_stop_level; a one-cent-inside close holds, the forming bar at the level holds;
      a RESTART (paper_wall.reset + recover) resumes the row with the same level; the next tick exits park_stop at the
      mark; the fake broker saw ZERO calls from the entry to the close; the live manager never held it
Born red on r162 (9f2cdeb): no stop exists there (X1-X7, X9, X10 fail); X8's digests are r162's own.
Revert mutants red (the land spec): the forming bar read, the comparison's side swapped, the ATR window changed, the
floor pricing removed, the row write removed, the scope opened to every symbol.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas).
Run:  python3 tests/check_park_x1_stop.py
"""
import hashlib
import importlib.util
import json
import logging
import os
import sqlite3
import subprocess
import sys
import tempfile
import types
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
# r178 (MARK.2): this check pins the LADDER-plan mechanics; Runaway / PARK now post rapid mark orders by their plan files
# (tests/check_mark_rapid.py). An empty PLAN_MODULE prices every strategy by the ladder, as before r178.
import execution.mark_order as _MO178
_MO178.PLAN_MODULE = {}
WALL = "--wall" in sys.argv[1:]
ET = ZoneInfo("America/New_York")
FAILED = []
STUDY = "/home/ubuntu/reviews/studies/PARK_EXHAUSTION_20261126"
RUNAWAY_DIGEST = "3d2afa8219b6494c"         # X8: measured on r162 9f2cdeb with this harness (history; r190 re-pointed)
# X8: (RATCHET_ENABLED, WINNER_MODE) -> digest, measured on the r190 build. Without the profit lock the path is r162's
# exactly (the engine's FVG trail exits at 1.70); with it the lock (1.90 off the 2.40 peak) takes the same tick first.
RUNAWAY_DIGESTS_R190 = {(True, "both"): "6d3655088f75a03e", (True, "profit_lock"): "6d3655088f75a03e",
                        (True, "swing5"): RUNAWAY_DIGEST, (False, "both"): RUNAWAY_DIGEST}
PARK_NOLEVEL_DIGEST = "2a799f10a8bcf1be"     # X8: r162 9f2cdeb's; r245 asserts the CONT paths explicitly and that it moved

if not WALL:
    _TD = tempfile.mkdtemp(prefix="check_park_x1_stop_")
    FEED = os.path.join(_TD, "f.db")
    for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
                   ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
                   ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
                   ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws")):
        os.environ[_k] = os.path.join(_TD, _f)
    for _k in ("OT_DAILY_LOSS_LIMIT", "OT_BROKER_RECONCILE", "OT_PARK", "OT_RUNAWAY"):
        os.environ.pop(_k, None)
    os.environ["OT_INSTRUMENT"] = "SPX"          # A PAPER SPX BOX
    os.environ["OT_PAPER_TRADING"] = "True"
    os.environ["OT_RISK_USD"] = "5000"


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def dg(obj) -> str:
    return hashlib.sha256(json.dumps(obj, default=str, sort_keys=True).encode()).hexdigest()[:16]


def _ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def _hm(m):
    return "%02d:%02d" % (m // 60, m % 60)


def feed_write(path, sym, d, bars, prev=None, clear=True):
    """bars: [("HH:MM", o, h, l, c), ...] of day d; prev: (date, close) - one prior-session 15:59 bar."""
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER "
              "NOT NULL, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, "
              "ts_epoch_ms))")
    if clear:
        c.execute("DELETE FROM candles WHERE symbol=?", (sym,))
    rows = [(sym, "1m", _ms(d, int(k[:2]), int(k[3:5])), o, h, l, cl, 1.0) for k, o, h, l, cl in bars]
    if prev is not None:
        rows.append((sym, "1m", _ms(prev[0], 15, 59), prev[1], prev[1], prev[1], prev[1], 1.0))
    c.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()


def synth_morning(base, step, spread_hi, spread_lo, c1030, c1100):
    """09:30-11:00 1m bars: a ten-minute saw (o = base + (i % 10) x step), the 10:30 close c1030, the 11:00 close c1100;
    the 10:59 close stays under the 09:30-10:29 high (C8 not extended)."""
    out = []
    for i in range(90):
        k = _hm(570 + i)
        o = round(base + (i % 10) * step, 2)
        out.append((k, o, round(o + spread_hi, 2), round(o - spread_lo, 2), round(o + step / 10, 2)))
    out[60] = ("10:30", round(c1030 - step / 2, 2), round(c1030 + step, 2), round(c1030 - step, 2), c1030)
    out.append(("11:00", round(c1100 - step, 2), round(c1100 + step, 2), round(c1100 - 2 * step, 2), c1100))
    return out


def cont_morning(sym, o, move_pct=0.40, direction="long"):
    """r245: [("HH:MM", o, h, l, c)] 09:30-10:34 of a CONT day: the 10:30 close o x (1 + move), then 10:31 a new extreme,
    10:32 / 10:33 rests, 10:34 THE TRIGGER (as tests/check_park_cont.py)."""
    w = o * 0.004
    c = round(o * (1 + move_pct / 100.0), 4)
    out = [("09:30", o, o + w / 2, o - w / 2, o)]
    for i in range(1, 60):
        p = o + (c - o) * i / 60.0
        out.append((_hm(570 + i), p, p + .01, p - .01, p))
    out.append(("10:30", c, c + .05, c - .05, c))
    sg = 1.0 if direction == "long" else -1.0
    for k, (a, b, cl) in (("10:31", (.6, .1, .55)), ("10:32", (.5, .2, .3)), ("10:33", (.5, .2, .35)),
                          ("10:34", (1.2, .5, 1.0))):
        x, y = c + sg * a, c + sg * b
        out.append((k, c + sg * b, max(x, y), min(x, y), c + sg * cl))
    return out


def oracle_atr5(bars):
    """The study's own ATR5 (PARK_EXHAUSTION_20261126 code/features.py bars5 + Day.atr5, copied verbatim as this check's
    oracle): [("HH:MM", o, h, l, c), ...] -> ATR5 over 09:30-10:59."""
    b = {k: (o, h, l, c) for k, o, h, l, c in bars}
    ks = [k for k in sorted(b) if "09:30" <= k <= "10:59"]
    b5 = []
    for i in range(0, len(ks), 5):
        g = [b[k] for k in ks[i:i + 5]]
        b5.append((g[0][0], max(x[1] for x in g), min(x[2] for x in g), g[-1][3]))
    trs = [b5[0][1] - b5[0][2]] + [max(h - l, abs(h - pc), abs(l - pc)) for (_, h, l, _c), (_o, _h, _l, pc) in
                                     zip(b5[1:], b5[:-1])]
    return sum(trs) / len(trs)


# ── X1: three real stored days (the study's own 1m bars, 09:30 to the X1 trigger bar), generated by the build ──────
REAL_DAYS = [
    {"day": '2026-11-04', "sym": 'QQQ', "side": 'call', "c1100": 693.89, "atr5": 2.6277277777777623,
     "level": 691.2622722222222, "exit_tick": '11:06',
     "trigger_bar": '11:05', "bars": [
        ('09:30', 688.41, 690.755, 688.41, 690.705), ('09:31', 690.61, 691.43, 690.165, 690.73),
        ('09:32', 690.73, 691.07, 689.2, 689.2), ('09:33', 689.235, 689.69, 688.5, 688.59),
        ('09:34', 688.49, 689.09, 687.9, 688.1), ('09:35', 688.16, 689.83, 688.16, 689.41),
        ('09:36', 689.435, 690.44, 689.22, 690.44), ('09:37', 690.47, 692.32, 690.4688, 692.06),
        ('09:38', 692.03, 693.11, 692.0, 693.0801), ('09:39', 693.12, 693.81, 692.46, 693.8068),
        ('09:40', 693.78, 694.54, 693.69, 694.3501), ('09:41', 694.3698, 695.78, 694.2, 695.41),
        ('09:42', 695.41, 695.52, 694.55, 695.31), ('09:43', 695.33, 696.7799, 695.11, 696.74),
        ('09:44', 696.73, 697.63, 696.59, 697.59), ('09:45', 697.575, 697.86, 696.67, 697.265),
        ('09:46', 697.3, 698.73, 697.14, 698.67), ('09:47', 698.68, 698.84, 698.3, 698.7),
        ('09:48', 698.678, 698.99, 697.82, 698.04), ('09:49', 698.04, 698.46, 697.4101, 697.915),
        ('09:50', 697.92, 697.92, 696.38, 696.88), ('09:51', 696.87, 697.38, 696.67, 696.7899),
        ('09:52', 696.75, 696.97, 696.145, 696.51), ('09:53', 696.54, 697.82, 696.54, 696.8401),
        ('09:54', 696.9117, 697.0445, 695.7, 695.9), ('09:55', 695.9137, 696.51, 695.33, 696.07),
        ('09:56', 696.22, 696.77, 695.03, 695.037), ('09:57', 695.07, 696.73, 694.75, 696.4396),
        ('09:58', 696.47, 697.2, 696.47, 696.98), ('09:59', 697.0, 697.75, 697.0, 697.68),
        ('10:00', 697.73, 699.2, 697.21, 699.1299), ('10:01', 699.1527, 699.5, 698.805, 698.83),
        ('10:02', 698.84, 699.26, 698.12, 698.4499), ('10:03', 698.4, 698.8272, 698.03, 698.4),
        ('10:04', 698.41, 699.23, 698.41, 698.805), ('10:05', 698.85, 699.19, 698.4903, 699.03),
        ('10:06', 699.0, 699.18, 698.33, 698.86), ('10:07', 698.88, 699.42, 698.79, 699.1886),
        ('10:08', 699.11, 699.8, 698.91, 699.53), ('10:09', 699.5, 699.57, 698.81, 699.5),
        ('10:10', 699.55, 699.8, 698.92, 698.9474), ('10:11', 698.95, 699.0, 698.35, 698.73),
        ('10:12', 698.79, 700.12, 698.67, 699.72), ('10:13', 699.68, 700.47, 699.67, 700.37),
        ('10:14', 700.4, 700.84, 700.12, 700.705), ('10:15', 700.77, 701.45, 700.56, 700.695),
        ('10:16', 700.73, 701.16, 700.4, 700.63), ('10:17', 700.615, 701.0, 700.46, 700.6),
        ('10:18', 700.52, 700.54, 699.925, 700.1), ('10:19', 700.0992, 700.44, 699.41, 699.635),
        ('10:20', 699.6599, 699.95, 699.29, 699.43), ('10:21', 699.54, 700.0599, 698.8, 698.84),
        ('10:22', 698.89, 698.89, 697.44, 698.21), ('10:23', 698.21, 698.38, 697.2337, 697.52),
        ('10:24', 697.53, 697.61, 697.0, 697.38), ('10:25', 697.41, 697.61, 696.265, 696.4937),
        ('10:26', 696.51, 697.0, 696.3111, 696.86), ('10:27', 696.89, 697.36, 696.0, 697.12),
        ('10:28', 697.12, 697.28, 696.1818, 696.65), ('10:29', 696.66, 697.74, 696.66, 697.74),
        ('10:30', 697.7, 697.79, 696.9994, 697.29), ('10:31', 697.3, 697.41, 696.5714, 696.6175),
        ('10:32', 696.6475, 696.76, 695.82, 696.355), ('10:33', 696.33, 697.12, 695.915, 697.06),
        ('10:34', 697.02, 697.2, 696.21, 696.4895), ('10:35', 696.46, 696.51, 695.76, 696.16),
        ('10:36', 696.18, 697.04, 695.9, 697.04), ('10:37', 697.02, 697.69, 696.98, 697.6),
        ('10:38', 697.67, 698.29, 697.61, 697.81), ('10:39', 697.815, 697.8195, 696.99, 697.22),
        ('10:40', 697.26, 697.61, 696.51, 696.97), ('10:41', 696.96, 697.54, 696.93, 697.28),
        ('10:42', 697.3, 697.47, 696.97, 697.0266), ('10:43', 697.04, 697.04, 695.195, 695.24),
        ('10:44', 695.24, 695.4, 694.265, 694.76), ('10:45', 694.7, 694.7742, 693.88, 694.578),
        ('10:46', 694.5606, 694.68, 693.2901, 693.5369), ('10:47', 693.53, 693.9, 693.23, 693.84),
        ('10:48', 693.81, 694.19, 693.44, 694.005), ('10:49', 694.01, 694.27, 693.13, 693.31),
        ('10:50', 693.28, 693.39, 692.74, 693.24), ('10:51', 693.23, 693.27, 692.05, 692.1),
        ('10:52', 692.09, 693.12, 691.75, 693.06), ('10:53', 693.056, 693.62, 692.95, 693.25),
        ('10:54', 693.23, 693.7, 692.785, 693.2), ('10:55', 693.255, 693.37, 692.35, 692.9148),
        ('10:56', 692.8857, 693.34, 692.28, 692.85), ('10:57', 692.89, 694.33, 692.76, 693.3788),
        ('10:58', 693.45, 693.55, 692.59, 692.8499), ('10:59', 692.715, 693.16, 692.61, 693.14),
        ('11:00', 693.14, 694.11, 693.1075, 693.89), ('11:01', 693.8, 694.16, 693.66, 693.81),
        ('11:02', 693.88, 694.268, 693.21, 693.41), ('11:03', 693.41, 693.7099, 691.95, 692.1303),
        ('11:04', 692.1, 692.27, 691.4051, 691.79), ('11:05', 691.79, 691.82, 690.0934, 690.78),
     ]},
    {"day": '2026-10-02', "sym": 'SPX', "side": 'call', "c1100": 7737.7, "atr5": 9.36111111111111,
     "level": 7728.3388888888885, "exit_tick": '11:06',
     "trigger_bar": '11:05', "bars": [
        ('09:30', 7726.24, 7737.16, 7726.24, 7730.78), ('09:31', 7731.07, 7733.11, 7725.65, 7725.72),
        ('09:32', 7724.99, 7731.22, 7724.92, 7731.22), ('09:33', 7730.88, 7731.33, 7726.38, 7727.06),
        ('09:34', 7727.21, 7735.92, 7727.21, 7734.7), ('09:35', 7735.08, 7736.2, 7730.99, 7734.25),
        ('09:36', 7734.21, 7735.65, 7732.99, 7735.65), ('09:37', 7736.23, 7739.6, 7735.7, 7738.95),
        ('09:38', 7739.18, 7739.18, 7734.06, 7736.76), ('09:39', 7736.99, 7737.61, 7733.78, 7737.2),
        ('09:40', 7737.1, 7737.24, 7733.42, 7734.34), ('09:41', 7733.95, 7735.58, 7731.88, 7735.58),
        ('09:42', 7735.28, 7740.52, 7734.8, 7739.73), ('09:43', 7739.69, 7744.66, 7739.67, 7742.27),
        ('09:44', 7742.13, 7745.45, 7739.74, 7745.45), ('09:45', 7745.36, 7750.08, 7744.86, 7747.23),
        ('09:46', 7747.1, 7749.63, 7746.58, 7748.34), ('09:47', 7748.63, 7749.3, 7746.98, 7747.94),
        ('09:48', 7747.76, 7748.32, 7741.75, 7744.32), ('09:49', 7744.71, 7746.0, 7741.47, 7743.12),
        ('09:50', 7742.87, 7746.43, 7742.19, 7745.87), ('09:51', 7744.99, 7745.16, 7740.83, 7742.25),
        ('09:52', 7742.17, 7743.11, 7740.1, 7740.79), ('09:53', 7740.98, 7740.98, 7735.79, 7736.37),
        ('09:54', 7736.24, 7737.68, 7731.0, 7731.0), ('09:55', 7731.12, 7731.12, 7724.92, 7725.43),
        ('09:56', 7725.61, 7725.61, 7721.51, 7722.85), ('09:57', 7722.98, 7729.64, 7720.14, 7728.71),
        ('09:58', 7727.93, 7733.98, 7727.91, 7733.98), ('09:59', 7734.02, 7734.83, 7730.38, 7734.53),
        ('10:00', 7734.45, 7734.45, 7728.58, 7732.35), ('10:01', 7732.39, 7738.61, 7732.18, 7737.1),
        ('10:02', 7737.36, 7741.46, 7737.04, 7739.84), ('10:03', 7740.02, 7742.72, 7738.8, 7742.39),
        ('10:04', 7742.6, 7744.94, 7741.28, 7744.94), ('10:05', 7745.01, 7746.09, 7743.19, 7743.7),
        ('10:06', 7743.85, 7744.76, 7742.94, 7743.3), ('10:07', 7743.04, 7743.7, 7741.17, 7741.46),
        ('10:08', 7740.92, 7743.87, 7739.3, 7742.79), ('10:09', 7742.91, 7743.32, 7740.59, 7740.59),
        ('10:10', 7740.4, 7744.82, 7739.82, 7744.06), ('10:11', 7743.85, 7743.85, 7736.62, 7736.91),
        ('10:12', 7736.94, 7741.52, 7736.62, 7741.52), ('10:13', 7741.68, 7744.59, 7741.48, 7743.51),
        ('10:14', 7743.47, 7744.92, 7742.63, 7743.69), ('10:15', 7743.7, 7745.67, 7742.31, 7742.31),
        ('10:16', 7742.4, 7744.0, 7741.0, 7743.63), ('10:17', 7743.79, 7747.09, 7743.7, 7746.5),
        ('10:18', 7746.37, 7749.02, 7746.34, 7747.39), ('10:19', 7747.66, 7748.67, 7747.12, 7748.67),
        ('10:20', 7748.71, 7751.07, 7748.71, 7749.53), ('10:21', 7749.23, 7750.25, 7748.51, 7748.51),
        ('10:22', 7748.44, 7748.7, 7746.93, 7748.27), ('10:23', 7748.42, 7749.58, 7746.05, 7746.08),
        ('10:24', 7746.31, 7752.4, 7745.99, 7752.4), ('10:25', 7752.27, 7752.54, 7750.34, 7750.5),
        ('10:26', 7750.43, 7752.88, 7749.86, 7752.74), ('10:27', 7752.71, 7753.93, 7751.06, 7751.06),
        ('10:28', 7751.0, 7752.16, 7750.88, 7751.91), ('10:29', 7752.04, 7752.21, 7749.59, 7749.59),
        ('10:30', 7749.69, 7749.96, 7745.31, 7746.07), ('10:31', 7746.01, 7746.01, 7743.87, 7745.36),
        ('10:32', 7745.51, 7746.72, 7743.77, 7743.77), ('10:33', 7743.58, 7744.34, 7742.58, 7744.25),
        ('10:34', 7744.41, 7746.3, 7743.06, 7746.28), ('10:35', 7746.5, 7748.47, 7745.89, 7748.43),
        ('10:36', 7748.16, 7748.58, 7745.8, 7748.12), ('10:37', 7748.27, 7749.2, 7746.86, 7746.86),
        ('10:38', 7746.84, 7750.15, 7746.84, 7750.15), ('10:39', 7750.49, 7750.49, 7748.76, 7749.66),
        ('10:40', 7749.75, 7750.95, 7749.64, 7750.87), ('10:41', 7750.88, 7752.67, 7749.97, 7752.67),
        ('10:42', 7752.81, 7754.67, 7752.11, 7752.46), ('10:43', 7752.22, 7752.22, 7748.38, 7749.09),
        ('10:44', 7749.1, 7750.36, 7748.03, 7750.36), ('10:45', 7750.3, 7750.3, 7747.25, 7747.53),
        ('10:46', 7747.73, 7749.9, 7747.44, 7749.62), ('10:47', 7749.76, 7751.03, 7748.53, 7750.82),
        ('10:48', 7750.54, 7753.28, 7750.54, 7753.28), ('10:49', 7753.16, 7753.16, 7749.93, 7749.93),
        ('10:50', 7749.83, 7749.83, 7744.85, 7746.18), ('10:51', 7746.05, 7747.3, 7745.43, 7747.15),
        ('10:52', 7747.07, 7747.07, 7740.27, 7740.38), ('10:53', 7740.43, 7741.72, 7739.78, 7740.65),
        ('10:54', 7740.7, 7741.42, 7737.45, 7738.45), ('10:55', 7738.35, 7742.12, 7737.79, 7742.12),
        ('10:56', 7742.56, 7743.25, 7741.97, 7743.25), ('10:57', 7743.33, 7744.39, 7742.84, 7743.5),
        ('10:58', 7743.57, 7744.99, 7738.19, 7738.39), ('10:59', 7738.43, 7738.99, 7737.08, 7738.34),
        ('11:00', 7738.37, 7739.4, 7737.13, 7737.7), ('11:01', 7737.7, 7739.35, 7737.12, 7739.15),
        ('11:02', 7739.16, 7739.16, 7733.48, 7733.48), ('11:03', 7733.4, 7733.44, 7728.79, 7729.55),
        ('11:04', 7729.78, 7730.57, 7728.21, 7728.64), ('11:05', 7728.6, 7728.74, 7725.88, 7725.88),
     ]},
    {"day": '2026-11-25', "sym": 'QQQ', "side": 'put', "c1100": 611.2099, "atr5": 3.2363833333333534,
     "level": 614.4462833333333, "exit_tick": '12:02',
     "trigger_bar": '12:01', "bars": [
        ('09:30', 617.1, 617.74, 615.92, 616.24), ('09:31', 616.235, 616.24, 613.77, 614.26),
        ('09:32', 614.28, 615.9372, 614.06, 615.685), ('09:33', 615.715, 615.72, 613.87, 613.88),
        ('09:34', 613.9, 614.03, 612.23, 612.245), ('09:35', 612.245, 612.78, 611.88, 612.0),
        ('09:36', 611.9493, 612.11, 611.155, 611.18), ('09:37', 611.25, 612.95, 611.065, 612.69),
        ('09:38', 612.68, 612.97, 611.3701, 611.85), ('09:39', 611.84, 612.27, 611.02, 611.47),
        ('09:40', 611.55, 612.41, 610.34, 610.43), ('09:41', 610.43, 610.68, 609.83, 610.0),
        ('09:42', 610.02, 610.45, 609.68, 609.86), ('09:43', 609.86, 610.1, 608.88, 608.8806),
        ('09:44', 608.92, 609.29, 608.54, 608.665), ('09:45', 608.625, 610.03, 607.76, 609.9),
        ('09:46', 609.9, 610.73, 609.02, 610.33), ('09:47', 610.21, 611.98, 610.06, 611.81),
        ('09:48', 611.86, 612.33, 610.98, 611.035), ('09:49', 611.13, 611.4, 610.26, 610.372),
        ('09:50', 610.36, 610.44, 609.5622, 609.865), ('09:51', 609.82, 611.0505, 609.53, 610.45),
        ('09:52', 610.49, 611.16, 609.98, 610.67), ('09:53', 610.71, 612.608, 610.28, 612.52),
        ('09:54', 612.53, 613.86, 612.1, 613.33), ('09:55', 613.26, 614.73, 612.93, 614.57),
        ('09:56', 614.61, 615.735, 614.2428, 615.68), ('09:57', 615.55, 617.29, 614.86, 617.17),
        ('09:58', 617.18, 618.01, 616.33, 617.9101), ('09:59', 617.94, 618.565, 617.48, 618.235),
        ('10:00', 618.06, 619.38, 616.11, 616.63), ('10:01', 616.58, 618.35, 616.5, 617.82),
        ('10:02', 617.76, 617.84, 616.9355, 617.29), ('10:03', 617.205, 618.94, 617.075, 618.39),
        ('10:04', 618.32, 618.61, 617.81, 618.28), ('10:05', 618.24, 618.24, 616.81, 616.96),
        ('10:06', 617.02, 618.45, 616.94, 617.8), ('10:07', 617.82, 617.84, 616.3, 616.76),
        ('10:08', 616.65, 617.355, 615.7575, 615.7575), ('10:09', 615.78, 616.22, 615.41, 615.4562),
        ('10:10', 615.46, 615.67, 614.63, 614.74), ('10:11', 614.74, 616.0999, 614.55, 615.75),
        ('10:12', 615.61, 616.15, 614.96, 615.13), ('10:13', 615.0, 615.74, 614.53, 615.35),
        ('10:14', 615.35, 615.7, 614.5712, 615.25), ('10:15', 615.18, 615.18, 613.645, 613.76),
        ('10:16', 613.715, 614.0, 612.17, 612.215), ('10:17', 612.21, 613.55, 612.17, 612.92),
        ('10:18', 612.87, 614.14, 612.29, 612.34), ('10:19', 612.51, 612.8095, 611.17, 611.32),
        ('10:20', 611.4, 611.8083, 610.7, 611.01), ('10:21', 610.981, 612.76, 610.885, 612.31),
        ('10:22', 612.27, 612.38, 611.37, 611.565), ('10:23', 611.58, 611.74, 611.03, 611.03),
        ('10:24', 611.01, 611.44, 610.15, 610.1801), ('10:25', 610.13, 610.64, 609.85, 610.53),
        ('10:26', 610.53, 610.92, 609.85, 610.27), ('10:27', 610.3, 611.14, 609.85, 609.93),
        ('10:28', 609.95, 610.41, 609.78, 610.12), ('10:29', 610.11, 610.82, 609.73, 610.5),
        ('10:30', 610.32, 611.76, 610.12, 611.685), ('10:31', 611.685, 612.25, 611.06, 611.57),
        ('10:32', 611.64, 611.76, 610.03, 610.8538), ('10:33', 610.86, 613.32, 610.81, 613.32),
        ('10:34', 613.17, 613.42, 612.34, 613.37), ('10:35', 613.3361, 614.09, 612.525, 613.98),
        ('10:36', 613.9203, 614.98, 613.78, 613.82), ('10:37', 613.84, 614.34, 613.23, 614.03),
        ('10:38', 614.12, 614.18, 612.79, 612.87), ('10:39', 612.89, 613.06, 611.28, 611.31),
        ('10:40', 611.19, 611.71, 610.86, 611.04), ('10:41', 611.07, 611.87, 610.75, 611.07),
        ('10:42', 611.155, 611.9899, 611.03, 611.03), ('10:43', 611.11, 611.49, 610.45, 611.029),
        ('10:44', 610.99, 611.4, 610.68, 610.69), ('10:45', 610.63, 610.81, 609.34, 609.555),
        ('10:46', 609.54, 610.28, 609.38, 609.8691), ('10:47', 609.87, 610.28, 609.725, 609.91),
        ('10:48', 609.97, 611.78, 609.91, 611.631), ('10:49', 611.52, 612.27, 610.97, 611.2),
        ('10:50', 611.22, 611.87, 610.59, 610.8), ('10:51', 610.87, 611.4673, 610.06, 611.315),
        ('10:52', 611.28, 611.94, 610.93, 611.235), ('10:53', 611.04, 612.25, 610.6635, 612.25),
        ('10:54', 612.29, 612.38, 611.15, 611.36), ('10:55', 611.175, 612.89, 611.025, 612.6995),
        ('10:56', 612.81, 612.81, 611.3, 611.87), ('10:57', 611.89, 611.94, 610.44, 611.39),
        ('10:58', 611.44, 611.44, 610.85, 611.055), ('10:59', 611.045, 611.145, 610.41, 610.41),
        ('11:00', 610.39, 611.23, 610.19, 611.2099), ('11:01', 611.205, 611.35, 610.08, 610.37),
        ('11:02', 610.4, 610.41, 609.51, 609.82), ('11:03', 609.85, 611.03, 609.7601, 610.56),
        ('11:04', 610.56, 610.91, 609.96, 610.7), ('11:05', 610.605, 610.61, 609.54, 609.82),
        ('11:06', 609.76, 611.03, 609.76, 610.96), ('11:07', 610.95, 610.99, 609.78, 610.13),
        ('11:08', 610.18, 610.69, 609.63, 610.4601), ('11:09', 610.375, 610.45, 608.95, 609.14),
        ('11:10', 609.11, 609.54, 608.925, 609.26), ('11:11', 609.255, 610.58, 609.23, 609.29),
        ('11:12', 609.285, 609.68, 609.04, 609.16), ('11:13', 609.2, 610.19, 608.84, 609.95),
        ('11:14', 610.1, 610.76, 609.79, 610.57), ('11:15', 610.5399, 610.5399, 609.2, 609.245),
        ('11:16', 609.196, 609.5494, 609.02, 609.41), ('11:17', 609.465, 609.465, 608.67, 608.81),
        ('11:18', 608.86, 609.43, 608.86, 609.11), ('11:19', 609.06, 609.62, 608.955, 609.37),
        ('11:20', 609.4, 610.28, 609.1, 610.09), ('11:21', 610.129, 611.285, 609.98, 610.78),
        ('11:22', 610.81, 611.711, 610.72, 611.46), ('11:23', 611.63, 611.6316, 610.75, 610.91),
        ('11:24', 610.8, 611.79, 610.64, 611.7), ('11:25', 611.71, 612.86, 611.25, 612.54),
        ('11:26', 612.54, 612.83, 612.02, 612.68), ('11:27', 612.59, 612.84, 611.74, 611.747),
        ('11:28', 611.766, 612.32, 611.38, 611.42), ('11:29', 611.4183, 611.73, 610.9, 611.25),
        ('11:30', 611.3, 611.75, 610.72, 611.2), ('11:31', 611.14, 611.24, 610.36, 610.37),
        ('11:32', 610.34, 610.88, 610.21, 610.45), ('11:33', 610.5, 611.28, 610.33, 610.414),
        ('11:34', 610.415, 610.66, 610.06, 610.09), ('11:35', 610.06, 610.37, 609.59, 609.715),
        ('11:36', 609.675, 610.678, 609.5, 610.0969), ('11:37', 610.13, 610.13, 609.68, 609.7),
        ('11:38', 609.89, 609.96, 609.365, 609.41), ('11:39', 609.465, 610.71, 609.44, 610.69),
        ('11:40', 610.58, 611.21, 610.465, 610.86), ('11:41', 610.85, 610.9382, 610.13, 610.47),
        ('11:42', 610.56, 610.68, 609.845, 610.18), ('11:43', 610.1904, 610.23, 609.38, 609.5),
        ('11:44', 609.48, 609.66, 608.91, 609.38), ('11:45', 609.21, 611.0, 609.06, 610.69),
        ('11:46', 610.565, 611.36, 610.27, 611.2), ('11:47', 611.1207, 611.14, 610.2799, 610.4145),
        ('11:48', 610.47, 610.585, 609.73, 609.7501), ('11:49', 609.8, 610.82, 609.79, 610.44),
        ('11:50', 610.43, 611.14, 610.31, 610.75), ('11:51', 610.65, 611.44, 610.565, 611.087),
        ('11:52', 611.08, 611.15, 610.25, 610.5), ('11:53', 610.42, 610.89, 610.13, 610.5),
        ('11:54', 610.64, 612.41, 610.58, 611.85), ('11:55', 611.76, 612.55, 611.33, 612.5201),
        ('11:56', 612.4505, 612.85, 611.6, 612.79), ('11:57', 612.76, 613.23, 612.4, 613.11),
        ('11:58', 613.13, 614.09, 613.07, 613.6), ('11:59', 613.6, 614.4599, 613.5, 613.95),
        ('12:00', 613.85, 614.135, 613.2599, 613.78), ('12:01', 613.75, 614.8, 613.235, 614.8),
     ]},
]


def pin_factory(mods_dt, real_dt=datetime):
    """pin(dt): every loaded module's now_et / now_utc (by identity) and the `datetime` of `mods_dt` read dt."""
    import utils.time_utils as TU
    real = {"now_et": TU.now_et, "now_utc": TU.now_utc}

    def pin(dt):
        fake = {"now_et": lambda: dt, "now_utc": lambda: dt.astimezone(timezone.utc)}
        sw = [(m, n) for m in list(sys.modules.values()) for n in real
              if m is not None and getattr(m, n, None) is real[n]]
        for m, n in sw:
            setattr(m, n, fake[n])

        class _FDT(real_dt):
            @classmethod
            def now(cls, tz=None):
                return dt.astimezone(tz) if tz is not None else dt.replace(tzinfo=None)
        dts = [m for m in mods_dt if getattr(m, "datetime", None) is real_dt]
        for m in dts:
            m.datetime = _FDT
        return sw, dts

    def unpin(p):
        sw, dts = p
        for m, n in sw:
            setattr(m, n, real[n])
        for m in dts:
            m.datetime = real_dt
    return pin, unpin


# ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def main():
    print("check_park_x1_stop")
    try:
        import pandas  # noqa: F401
        import config
        import utils.time_utils as TU  # noqa: F401
        import database.trade_logger as TL
        import execution.exit_engine as EE
        import execution.position_manager as PMM
        import execution.entry_engine as ENE
        import risk.risk_manager as RM
        import strategy.management as MG
        from strategy import park_plan as PP
        from strategy.park import Park
        from utils import box_flags as BF
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    for _h in logging.getLogger().handlers:
        if isinstance(_h, logging.StreamHandler) and not isinstance(_h, logging.FileHandler):
            _h.setLevel(logging.CRITICAL + 1)
    BF.reset()
    BF._EFFECTIVE["flags"] = BF.load("SPX", path=os.path.join(_TD, "no_flags_file"))   # defaults: park on
    EE.is_hard_close_time = lambda: False
    HAS = hasattr(PP, "stop_fire_read")
    pin, unpin = pin_factory((EE, PMM, MG))

    CAPS = []

    class _Cap(logging.Handler):
        def emit(self, r):
            try:
                CAPS.append(r.getMessage())
            except Exception:                                   # noqa: BLE001
                pass
    _cap = _Cap(logging.DEBUG)
    for lg in ("strategy.park_plan", "execution.exit_engine"):
        logging.getLogger(lg).addHandler(_cap)
        logging.getLogger(lg).setLevel(logging.DEBUG)

    paper = EE.ExitEngine(paper_trading=True)

    def ev(rec, mark, dt, eng=None):
        p = pin(dt)
        try:
            return (eng or paper).evaluate(rec, mark)
        finally:
            unpin(p)

    def prec(tid, sym, side, level=None, **kw):
        r = {"trade_id": tid, "strategy": "PARK", "symbol": sym, "direction": "long" if side == "call" else "short",
             "option_side": side, "entry_premium": 2.0, "contracts": 3, "stop_premium": 0.0, "current_delta": 0.5,
             "entry_time": "2026-11-20T16:01:05+00:00", "option_symbol": "X", "is_butterfly": 0}
        if level is not None:
            r["park_stop_level"] = level
        r.update(kw)
        return r

    # ── X1 three real days ──────────────────────────────────────────────────────────────────────────────────────
    ok1, d1 = False, ""
    try:
        res = []
        for R in REAL_DAYS:
            dd = date.fromisoformat(R["day"])
            morning = [b for b in R["bars"] if b[0] <= "11:00"]
            feed_write(FEED, R["sym"], dd, morning)
            st = PP.stop_fire_read(R["sym"], dd, R["c1100"], R["side"])
            num = (repr(st["atr5"]) == repr(R["atr5"]) == repr(oracle_atr5(morning))
                   and repr(st["level"]) == repr(R["level"])
                   and st["n1m"] == 90 and st["n5m"] == 18)
            # the real bars after 11:00, tick by tick (hh:mm:03) to the study's exit tick
            seq = []
            last = int(R["trigger_bar"][:2]) * 60 + int(R["trigger_bar"][3:])
            rec = prec("x1-" + R["day"] + R["sym"], R["sym"], R["side"], st["level"])
            evx = []
            for m in range(11 * 60 + 1, last + 2):
                feed_write(FEED, R["sym"], dd, [b for b in R["bars"] if b[0] == _hm(m - 1)], clear=False)
                now_ = datetime(dd.year, dd.month, dd.day, m // 60, m % 60, 3, tzinfo=ET)
                d = ev(rec, 2.0, now_)                          # r245: evaluate() never exits on the old stop
                evx.append(bool(d.should_exit))
                why = paper._park_stop_read(rec, now_)          # the kept arithmetic, uncalled by _evaluate_park
                seq.append((_hm(m), bool(why), str(why or "")[:24]))
            fired = [s for s in seq if s[1]]
            good = (num and len(fired) == 1 and fired[0][0] == R["exit_tick"]
                    and fired[0][2].startswith("park_stop: " + R["trigger_bar"]) and seq[-1][1] and not any(evx))
            res.append((R["day"], R["sym"], good, st.get("atr5"), st.get("level"), fired[:1]))
        study_note = "study folder absent: the embedded numbers stand"
        if os.path.isdir(os.path.join(STUDY, "code")):
            try:
                sys.path.insert(0, os.path.join(STUDY, "code"))
                import lib as _sl            # noqa: E402  (the study's own code)
                import features as _sf       # noqa: E402
                S = {(x["day"], x["sym"]): x for x in json.load(open(os.path.join(_sl.D, "signals_idx.json")))}
                again = [repr(_sf.Day(S[(R["day"], R["sym"])]).atr5) == repr(R["atr5"]) for R in REAL_DAYS]
                study_note = "the study's code recomputes %d of 3 equal" % sum(again)
                if not all(again):
                    res.append(("study", "recompute", False, again, None, None))
            except Exception as exc:                            # noqa: BLE001
                study_note = "study code unreadable here (%s) - the embedded numbers stand" % type(exc).__name__
            finally:
                if os.path.join(STUDY, "code") in sys.path:
                    sys.path.remove(os.path.join(STUDY, "code"))
        print("        X1 note: " + study_note)
        ok1 = HAS and all(r[2] for r in res)
        d1 = str(res)
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d1 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}"
    check("X1 ATR5 and stop_level from the 1m bars are the study's (repr equal) on QQQ 11-04, SPX 10-02, QQQ 11-25; the "
          "kept _park_stop_read names the study's X1 exit tick and bar; (r245) evaluate() never exits on any of them",
          ok1, d1)

    # ── X2 / X3 / X4 on a synthetic QQQ day ────────────────────────────────────────────────────────────────────
    DQ = date(2026, 11, 20)

    def at(h, m, s=3, d=DQ):
        return datetime(d.year, d.month, d.day, h, m, s, tzinfo=ET)

    def bar(k, c):
        return (k, c, c + 0.05, c - 0.05, c)

    ok2, d2 = False, ""
    try:
        L = 700.10
        out = []
        for side, inside, at_lvl in (("call", round(L + 0.01, 2), L), ("put", round(L - 0.01, 2), L)):
            feed_write(FEED, "QQQ", DQ, [bar("11:00", 702.4), bar("11:14", inside)])
            r = prec("x2-" + side, "QQQ", side, L)
            a = paper._park_stop_read(r, at(11, 15))
            ea = ev(r, 1.5, at(11, 15)).should_exit
            feed_write(FEED, "QQQ", DQ, [bar("11:15", at_lvl)], clear=False)
            b = paper._park_stop_read(r, at(11, 16))
            eb = ev(r, 1.5, at(11, 16)).should_exit
            out.append((side, bool(a), bool(b), b, ea, eb))
        ok2 = (out[0][1] is False and out[0][2] is True
               and out[0][3] == "park_stop: 11:15 1m close 700.10 <= stop_level 700.10"
               and out[1][1] is False and out[1][2] is True
               and out[1][3] == "park_stop: 11:15 1m close 700.10 >= stop_level 700.10"
               and not any(o[4] or o[5] for o in out))
        d2 = str(out)
    except Exception as exc:                                    # noqa: BLE001
        d2 = f"{type(exc).__name__}: {exc}"
    check("X2 the kept read: a call one cent inside the level reads nothing, at the level reads park_stop; a put likewise; "
          "the reason names the bar, the close and the level; (r245) evaluate() exits on neither", ok2, d2)

    ok3, d3 = False, ""
    try:
        L = 700.10
        feed_write(FEED, "QQQ", DQ, [bar("11:00", 702.4), bar("11:19", 700.30), bar("11:20", 699.00)],
                   prev=(date(2026, 11, 19), 650.0))
        r = prec("x3", "QQQ", "call", L)
        holds = [bool(paper._park_stop_read(r, at(11, 20, s))) for s in (3, 30, 59)]
        nxt = paper._park_stop_read(r, at(11, 21, 3))
        ev_any = ev(r, 1.5, at(11, 21, 3)).should_exit                 # r245: evaluate() never exits on it
        # the prior session's bar (650.00, far below) is never read; no completed bar today holds
        feed_write(FEED, "QQQ", DQ, [], prev=(date(2026, 11, 19), 650.0))
        r2 = prec("x3-empty", "QQQ", "call", L)
        empty = bool(paper._park_stop_read(r2, at(11, 2, 3)))
        rd = PP.stop_close_read("QQQ", at(11, 2, 3))
        ok3 = (holds == [False, False, False] and str(nxt).startswith("park_stop: 11:20 1m close 699.00")
               and empty is False and rd == "no completed 1m bar today" and ev_any is False)
        d3 = f"holds={holds} next={nxt!r} empty={empty} read={rd!r} ev={ev_any}"
    except Exception as exc:                                    # noqa: BLE001
        d3 = f"{type(exc).__name__}: {exc}"
    check("X3 the kept read, the completed bar only: the forming bar beyond the level reads nothing at :03, :30 and :59; "
          "the next minute's first tick reads it; the prior session is never read; (r245) evaluate() never exits", ok3, d3)

    ok4, d4 = False, ""
    try:
        feed_write(FEED, "NVDA", DQ, synth_morning(180.0, 0.1, 0.3, 0.2, 181.0, 181.2) + [bar("11:10", 100.0)])
        st = PP.stop_fire_read("NVDA", DQ, 181.2, "call")
        r = prec("x4-nvda", "NVDA", "call", 181.0)
        e1 = ev(r, 1.5, at(11, 11))
        prep = PP.ParkPreparation(types.SimpleNamespace(take=lambda s: s, check=lambda *a, **k: None),
                                  types.SimpleNamespace(CONDITIONS={}))
        prep.direction, prep.side, prep.move_pct, prep.gap, prep.spot = "long", "call", 0.3, 1.0, 181.2
        prep.contract = types.SimpleNamespace(strike=181.0, expiry="2026-11-20", delta=0.5)
        prep.premium, prep.bid, prep.ask, prep.price_now, prep.ready = 1.6, 1.58, 1.62, 181.2, True
        prep.stop = dict(PP.stop_fire_read("NVDA", DQ, 181.2, "call"), symbol="NVDA")
        sig = prep.emit("PARK")
        # an ATR5 of zero (every 09:30-10:59 bar flat) arms nothing
        flat = [(_hm(570 + i), 500.0, 500.0, 500.0, 500.0) for i in range(90)]
        feed_write(FEED, "SPX", DQ, flat)
        z = PP.stop_fire_read("SPX", DQ, 500.0, "call")
        ok4 = (tuple(PP.STOP_SYMBOLS) == ("QQQ", "SPX") and PP.stop_in_scope("qqq") and PP.stop_in_scope("SPX")
               and not PP.stop_in_scope("NVDA") and st["level"] is None and "scope" in st["why"]
               and not e1.should_exit and getattr(sig, "park_stop_level", None) is None
               and z["level"] is None and z["atr5"] == 0.0)
        d4 = f"st={st} e1={e1.exit_reason!r} sig={getattr(sig, 'park_stop_level', None)} zero={z}"
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d4 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-500:]}"
    check("X4 equities never arm: the scope is QQQ/SPX by name; NVDA reads no level, an NVDA row with a level never "
          "exits park_stop, its signal carries none; an ATR5 of zero arms nothing", ok4, d4)

    # ── X5 priced as a stop ─────────────────────────────────────────────────────────────────────────────────────
    ok5, d5 = False, ""
    try:
        feed_write(FEED, "QQQ", DQ, [bar("11:00", 702.4), bar("11:30", 700.0)])
        rr = prec("x5-reason", "QQQ", "call", 700.10)
        reason = paper._park_stop_read(rr, at(11, 31)) or ""         # r245: the kept read; no CONT exit produces it
        ev5 = ev(rr, 1.5, at(11, 31)).should_exit
        pol = EE.ExitEngine._exit_policy
        rec0 = {"strategy": "PARK", "option_symbol": "QQQ   261120C00702000"}
        walks = ["park_lock: mark 1.01 <= 1.68 after +60%", "park_delta_floor: |delta| 0.280 <= 0.30",
                 "park_close_15:45_ET"]
        pols = (pol(rec0, reason), [pol(rec0, w) for w in walks])
        keyhits = [w for w in walks if "park_stop" in w.lower()]
        _cfg_poll, _cfg_dl = config.LIVE_FILL_POLL_SECONDS, config.LIVE_FILL_DEADLINE_SECONDS
        config.LIVE_FILL_POLL_SECONDS = 0.0
        config.LIVE_FILL_DEADLINE_SECONDS = 0.0
        from execution import ladder_registry as LR

        class _Acct:
            def __init__(self):
                self.orders, self.calls = [], []

            def place_order(self, session, order, dry_run=False):
                self.calls.append("place_order")
                self.orders.append(order)
                return types.SimpleNamespace(errors=None, order=types.SimpleNamespace(id=f"O{len(self.orders)}"))

            def get_order(self, session, oid):
                self.calls.append("get_order")
                from tastytrade.order import OrderStatus
                return types.SimpleNamespace(id=oid, status=OrderStatus.CANCELLED, legs=[], reject_reason=None)

            def delete_order(self, session, oid):
                self.calls.append("delete_order")
                return None
        acct = {"a": _Acct()}
        s_gs, s_ga, s_now = EE.get_session, EE.get_account, EE.now_et
        EE.get_session, EE.get_account = (lambda: "S"), (lambda: acct["a"])
        live = EE.ExitEngine(paper_trading=False)
        live._alert_live_exit_once = lambda tid, kind, msg: None
        tl = TL.get_trade_logger()

        def single(tid, strategy):
            r = TL.make_record(trade_id=tid, symbol="QQQ", strategy=strategy, setup_type="park_long",
                               direction="long", option_side="call", contracts=2, entry_premium=1.40,
                               total_cost=280.0, max_loss=280.0, stop_premium=0.0, strike=702.0,
                               option_symbol="QQQ   261120C00702000", expiry="2026-11-20", paper_trade=0)
            tl.log_entry(r)
            return r

        def passes(rec, why, n=4):
            acct["a"] = _Acct()
            LR.reset_all()
            for _ in range(n):
                rec["_exit_bid"], rec["_exit_ask"] = 1.00, 1.01
                live._confirm_and_book_live_exit(rec, why, 1.005)
            return [(str(getattr(o.order_type, "value", o.order_type)),
                     None if getattr(o, "price", None) is None else abs(float(o.price))) for o in acct["a"].orders], \
                list(acct["a"].calls)
        pp = pin(at(11, 31, 5))
        try:
            g_stop, c_stop = passes(single("x5-park-stop", "PARK"), reason)
            g_hard, c_hard = passes(single("x5-hard", "RunawayContinuation"), "hard_stop_20% pnl=-21.0%")
            g_lock, _ = passes(single("x5-park-lock", "PARK"), "park_lock: mark 1.01 <= 1.68 after +60%")
        finally:
            unpin(pp)
            EE.get_session, EE.get_account, EE.now_et = s_gs, s_ga, s_now
            config.LIVE_FILL_POLL_SECONDS, config.LIVE_FILL_DEADLINE_SECONDS = _cfg_poll, _cfg_dl
        ok5 = (reason.startswith("park_stop: ") and ev5 is False and pols == ("floor", ["walk", "walk", "walk"]) and not keyhits
               and "park_stop" in EE.ExitEngine._FLOOR_REASONS
               and len(g_stop) == 4 and g_stop[:3] == [("Limit", 1.00), ("Limit", 1.00), ("Limit", 1.00)]
               and g_stop[3][0] == "Market" and c_stop == c_hard
               and len(g_lock) == 4 and all(t == "Limit" for t, _ in g_lock) and g_lock[0][1] == 1.01
               and all(p == 1.00 for _, p in g_lock[1:]))                # r177: the opener, then the mark rung
        d5 = f"reason={reason!r} pols={pols} stop={g_stop} hard={g_hard} lock={g_lock} calls={len(c_stop)}/{len(c_hard)}"
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d5 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}"
    check("X5 a park_stop reason is still priced as a stop (kept; r245: no CONT exit produces one, evaluate() holds): "
          "policy floor (lock / delta floor / close walk); LIVE on 1.00/1.01 it posts LIMIT 1.00, LIMIT 1.00, LIMIT AT THE "
          "BID 1.00, MARKET with the hard stop's broker calls; park_lock still walks", ok5, d5)

    # ── X6 / X7 the paper SPX path, and a restart ──────────────────────────────────────────────────────────────
    DS, PS_ = date(2026, 11, 20), date(2026, 11, 19)
    DSs = DS.isoformat()

    class Kc:
        def __init__(self, strike, bid, ask, side):
            self.strike, self.bid, self.ask, self.expiry = strike, bid, ask, DSs
            self.mark = round((bid + ask) / 2, 2)
            self.delta = 0.5 if side == "C" else -0.5
            self.iv, self.theta = 0.2, -0.5
            self.option_type = side
            self.symbol = f"SPXW  {DSs.replace('-', '')[2:]}{side}{int(strike * 1000):08d}"
            self.streamer_symbol = self.symbol

    class SChain:
        def __init__(self, bid, ask):
            self.expiry = DSs
            self.calls = [Kc(float(s), bid, ask, "C") for s in range(7000, 7055, 5)]
            self.puts = [Kc(float(s), bid, ask, "P") for s in range(7000, 7055, 5)]
            self.spot_price = self.spot = 7024.0
            self.atm_iv = 0.2

    ALERTS = []

    class _Alerts:
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda *a, **kw: ALERTS.append((name, a, kw))
    PMM.get_alert_manager = lambda *a, **k: _Alerts()

    ok6, d6, ok7, d7 = False, "", False, ""
    try:
        tdb = os.path.join(_TD, "trades_x6.db")
        TL._trade_logger = TL.TradeLogger(db_path=tdb, paper_trading=True)
        RM._risk_manager = None
        morning = cont_morning("SPX", 7000.0)                  # r245: the CONT day; 10:34 triggers at 7029.00
        feed_write(FEED, "SPX", DS, morning, prev=(PS_, 7000.0))
        feed_write(FEED, "QQQ", DS, cont_morning("QQQ", 700.0), prev=(PS_, 700.0))    # the partner
        want = None
        old_level = 7029.0 - 10.0                               # a close far through where an 11:00 X1 level would sit
        CAPS.clear()
        p = pin(datetime(2026, 11, 20, 10, 35, 5, tzinfo=ET))
        try:
            sig = Park().generate_signal(price_now=7029.0, now_et="10:35:05", chain=SChain(19.9, 20.1),
                                         prior_close=7000.0, day=DS, symbol="SPX")
            sz = RM.get_risk_manager().size_for("long_debit", premium=float(sig.entry_premium), grade="UNGRADED")
            rec = ENE.EntryEngine(paper_trading=True).enter(sig, sz)
        finally:
            unpin(p)
        fire_lines = [c for c in CAPS if c.startswith("[park] stop_level ")]
        _c = sqlite3.connect(tdb)
        _c.row_factory = sqlite3.Row
        _r = _c.execute("SELECT * FROM trades").fetchone()
        row = dict(_r) if _r is not None else {}
        _c.close()
        n = int(rec["contracts"])
        pm = PMM.PositionManager(paper_trading=True)
        pm.set_open_positions([rec])
        lvl = rec.get("park_stop_level")
        feed_write(FEED, "SPX", DS, [bar("11:09", old_level)], clear=False)
        p = pin(datetime(2026, 11, 20, 11, 10, 3, tzinfo=ET))
        try:
            pm.manage_open_position(chain=SChain(17.9, 18.1))
        finally:
            unpin(p)
        open_after_inside = len(pm.get_open_records())
        # X7: the process restarts here - a new logger and a new manager load the open row from the store
        TL._trade_logger = TL.TradeLogger(db_path=tdb, paper_trading=True)
        pm2 = PMM.PositionManager(paper_trading=True)
        loaded = TL._trade_logger.get_open_trades()
        lvl_loaded = loaded[0].get("park_stop_level") if loaded else "none-loaded"
        feed_write(FEED, "SPX", DS, [bar("13:59", old_level - 20.0)], clear=False)
        p = pin(datetime(2026, 11, 20, 14, 0, 3, tzinfo=ET))
        try:
            pm2.manage_open_position(chain=SChain(9.9, 10.1))
        finally:
            unpin(p)
        open_after_restart = len(pm2.get_open_records())
        p = pin(datetime(2026, 11, 20, 15, 45, 3, tzinfo=ET))
        try:
            pm2.manage_open_position(chain=SChain(14.9, 15.1))
        finally:
            unpin(p)
        c = sqlite3.connect(tdb)
        c.row_factory = sqlite3.Row
        fin = dict(c.execute("SELECT status, exit_reason, exit_premium, pnl_usd, park_stop_level, paper_trade "
                             "FROM trades").fetchone())
        c.close()
        ok6 = (sig is not None and float(sig.strike) == 7030.0 and getattr(sig, "park_stop_level", None) is None
               and not fire_lines and row.get("park_stop_level") is None and lvl is None and open_after_inside == 1
               and fin["status"] == "closed" and fin["exit_reason"] == "park_close_15:45_ET"
               and fin["exit_premium"] == 15.0 and round(fin["pnl_usd"], 2) == round((15.0 - 20.0) * 100 * n, 2)
               and fin["paper_trade"] == 1)
        d6 = f"sig={sig and (sig.strike, getattr(sig, 'park_stop_level', None))} lines={fire_lines} " \
             f"row={row.get('park_stop_level')} open_after_inside={open_after_inside} fin={fin}"
        ok7 = (lvl_loaded is None and len(loaded) == 1 and open_after_restart == 1 and fin["status"] == "closed"
               and fin["exit_reason"] == "park_close_15:45_ET")
        d7 = f"loaded={lvl_loaded} open_after_restart={open_after_restart} fin={fin}"
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d6 = d7 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}"
    check("X6 (r245) the paper SPX path: the CONT plan fires a CALL with NO stop_level (no line, the row's column NULL); "
          "a close far through the old level holds; 15:45 books park_close_15:45_ET at the mark", ok6, d6)
    check("X7 (r245) a restart mid-position: a new logger and manager load the row (SELECT *) with no level, it holds at "
          "14:00, and closes at 15:45", ok7, d7)

    # ── X8 Runaway byte-identical; PARK without a level is r162's ──────────────────────────────────────────────
    ok8, d8 = False, ""
    try:
        feed_write(FEED, "QQQ", DQ, [bar("11:00", 702.4), bar("11:05", 650.0)])     # far beyond any level
        rw = {"trade_id": "x8-run", "strategy": "RunawayContinuation", "symbol": "QQQ", "direction": "long",
              "option_side": "call", "entry_premium": 1.40, "contracts": 3, "stop_premium": 1.05,
              "trail_activation": 1.75, "target_premium": 0.0, "underlying_stop": 0.0, "current_delta": 0.5,
              "entry_time": "2026-11-20T15:00:05+00:00", "option_symbol": "X", "is_butterfly": 0,
              "orb_range_high": 703.0, "orb_range_low": 701.0, "park_stop_level": 701.0}
        path = [(10, 1, 1.40), (10, 5, 1.55), (10, 10, 1.90), (10, 20, 2.40), (10, 30, 2.10), (10, 40, 1.70),
                (10, 50, 1.20), (11, 0, 1.00), (11, 10, 0.95)]
        import execution.runaway_structure as _RS
        _keep = (_RS.RATCHET_ENABLED, _RS.WINNER_MODE)
        got_rs, seqs = {}, {}
        try:
            for cfg in ((True, "both"), (True, "profit_lock"), (True, "swing5"), (False, "both")):
                _RS.RATCHET_ENABLED, _RS.WINNER_MODE = cfg
                rwc = dict(rw, trade_id=f"x8-run-{int(cfg[0])}-{cfg[1]}")
                seq = []
                for h, m, px in path:
                    d = ev(rwc, px, at(h, m))
                    seq.append((h, m, px, bool(d.should_exit), str(d.exit_reason).replace(rwc["trade_id"], ""),
                                d.new_trail_stop))
                    if d.should_exit:
                        break
                got_rs[cfg], seqs[cfg] = dg(seq), seq
        finally:
            _RS.RATCHET_ENABLED, _RS.WINNER_MODE = _keep
        pk = []
        for tag, extra, marks in (("lock", {}, [(11, 5, 1.70), (11, 20, 3.30), (11, 40, 2.30)]),
                                  ("delta", {"current_delta": 0.25}, [(11, 29, 1.80), (11, 30, 1.80)]),
                                  ("close", {"current_delta": 0.45}, [(15, 44, 1.9), (15, 45, 1.9)])):
            r = prec("x8-" + tag, "QQQ", "call", None, **extra)
            for h, m, px in marks:
                d = ev(r, px, at(h, m))
                pk.append((tag, h, m, px, bool(d.should_exit), d.exit_reason))
        got_p = dg(pk)
        # r245: the lock and delta paths HOLD on every tick; the close path holds at 15:44 and exits at 15:45
        park_ok = ([x[4] for x in pk if x[0] in ("lock", "delta")] == [False] * 5
                   and [(x[4], x[5]) for x in pk if x[0] == "close"] == [(False, ""), (True, "park_close_15:45_ET")])
        ok8 = got_rs == RUNAWAY_DIGESTS_R190 and park_ok and got_p != PARK_NOLEVEL_DIGEST
        d8 = (f"runaway={got_rs} (want {RUNAWAY_DIGESTS_R190}) park={got_p} (r162 was {PARK_NOLEVEL_DIGEST}) "
              f"seq={seqs} pk={pk}")
        print(f"        X8 digests: runaway {got_rs}  park_nolevel {got_p}")
    except Exception as exc:                                    # noqa: BLE001
        d8 = f"{type(exc).__name__}: {exc}"
    check("X8 Runaway's exit decisions are its own code's byte for byte (r190 digest per winner-side setting), and (r245) "
          "a PARK row without a level holds the old lock / delta paths and closes only at 15:45", ok8, d8)

    # ── X9 the column ───────────────────────────────────────────────────────────────────────────────────────────
    ok9, d9 = False, ""
    try:
        tdb = os.path.join(_TD, "trades_x9.db")
        TL._trade_logger = TL.TradeLogger(db_path=tdb, paper_trading=True)
        info = {r[1]: (r[2], r[4]) for r in sqlite3.connect(tdb).execute("PRAGMA table_info(trades)")}
        from strategy.base_strategy import OptionsSignal
        s = OptionsSignal(strategy_name="RunawayContinuation", setup_type="runaway", direction="long",
                          option_side="call", underlying_entry=702.4, strike=702.0, expiry="2026-11-20",
                          entry_premium=1.40, stop_loss_pct=0.25)
        s.contract = types.SimpleNamespace(symbol="QQQ   261120C00702000", strike=702.0)
        r = ENE.EntryEngine(paper_trading=True)._book_fill(s, 1.40, "PAPER-X9", 2, 2)
        v = sqlite3.connect(tdb).execute("SELECT park_stop_level FROM trades WHERE trade_id=?",
                                         (r["trade_id"],)).fetchone()
        ok9 = info.get("park_stop_level") == ("REAL", None) and v == (None,) and "park_stop_level" not in r
        d9 = f"col={info.get('park_stop_level')} value={v}"
    except Exception as exc:                                    # noqa: BLE001
        d9 = f"{type(exc).__name__}: {exc}"
    check("X9 trades.park_stop_level is REAL with no default; a Runaway row booked through _book_fill leaves it NULL",
          ok9, d9)

    # ── X10 the wall, in a child process (a LIVE QQQ box) ───────────────────────────────────────────────────────
    env = {k: v for k, v in os.environ.items() if not k.startswith("OT_")}
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--wall"], cwd=ROOT, env=env, capture_output=True,
                       text=True, timeout=900, stdin=subprocess.DEVNULL)
    lines = [ln for ln in p.stdout.splitlines() if ln.strip().startswith(("PASS", "FAIL", "WALL"))]
    for ln in lines:
        print("  " + ln.strip())
    check("X10 (r245) the wall (child: a LIVE QQQ box, park = paper_only): the CONT entry with no level, the old stop's "
          "bar holds, restart + recover resumes it, park_close_15:45_ET at the mark, ZERO broker calls", p.returncode == 0,
          f"rc={p.returncode} {p.stdout[-600:]} {p.stderr[-600:]}")

    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — r245: PARK's X1 stop is retired (CONT never exits on it, on the box or the wall, across a restart); "
          "its kept arithmetic is still the study's frozen rule; Runaway is byte-identical (X1-X10)")
    return 0


# ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def wall_main():
    """X10 — a LIVE QQQ box (check_park_paper_wall's environment and fake broker), park = paper_only."""
    spec = importlib.util.spec_from_file_location("check_park_paper_wall_x10",
                                                  os.path.join(ROOT, "tests", "check_park_paper_wall.py"))
    W = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(W)                 # its environment: a LIVE box, scratch stores, OT_INSTRUMENT=QQQ
    try:
        import pandas  # noqa: F401
        import config
        W.install_fake_broker()
        import main as MN
        W.repatch()
        import database.trade_logger as TL
        import execution.position_manager as PMM
        import execution.exit_engine as EE
        import risk.risk_manager as RM
        import strategy.management as MG
        from strategy import park_plan as PP
        from strategy.park import Park
        from utils import box_flags as BF
        from analysis.orb_engine import get_orb_engine
        W.repatch()
    except Exception as exc:                                    # noqa: BLE001
        print(f"WALL NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    for _h in logging.getLogger().handlers:
        if isinstance(_h, logging.StreamHandler) and not isinstance(_h, logging.FileHandler):
            _h.setLevel(logging.CRITICAL + 1)
    if config.PAPER_TRADING is not False:
        print("WALL NOT RUN: not a live box")
        return 2
    PW = MN._paper_wall
    EE.get_exit_engine()
    fl = os.path.join(W._TD, "QQQ_x10")
    with open(fl, "w", encoding="utf-8") as fh:
        fh.write("park = paper_only  # fixture\n")
    BF.reset()
    BF._EFFECTIVE["flags"] = BF.load("QQQ", path=fl)
    EE.is_hard_close_time = lambda: False
    pin, unpin = pin_factory((EE, PMM, MG, MN))
    ALERTS = []

    class _Alerts:
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda *a, **kw: ALERTS.append((name, a, kw))

        def send_entry_alert(self, record):
            ALERTS.append(("entry", "PAPER" if record.get("paper_trade") else "LIVE", record.get("strategy")))

        def send_exit_alert(self, **kw):
            ALERTS.append(("exit", kw.get("setup_type"), kw.get("reason")))
    _al = _Alerts()
    for mod in (MN, PMM):
        mod.get_alert_manager = lambda *a, **k: _al
    import notifications.alert_manager as AM
    AM.get_alert_manager = lambda *a, **k: _al
    tdb = os.path.join(W._TD, "trades_x10.db")
    TL._trade_logger = TL.TradeLogger(db_path=tdb, paper_trading=False)
    PW.reset()
    RM._risk_manager = None
    MN._observe.clear()
    MN._set_admission(None)
    DAY, PREV, D = W.DAY, W.PREV, W.D
    morning = cont_morning("QQQ", 700.0)                       # r245: the CONT day; 10:34 triggers at 703.80
    feed_write(W.FEED, "QQQ", DAY, morning, prev=(PREV, 700.0))
    feed_write(W.FEED, "SPX", DAY, cont_morning("SPX", 7000.0), prev=(PREV, 7000.0))   # the partner
    old_level = 701.0
    eng = get_orb_engine()
    eng.data.orb_high, eng.data.orb_low = 703.0, 701.0
    st = MN.BotState()
    st.paper_trading = False
    s_fz, s_hb = MN._freeze_contract, MN._hand_booked_to_manager
    MN._freeze_contract = lambda s, paper: False
    MN._hand_booked_to_manager = lambda s: []

    def mchain(mark):
        return W.Chain(D, 700, 705, round(mark - 0.02, 2), round(mark + 0.02, 2))

    def manage_at(h, m, s, chain):
        p = pin(datetime(DAY.year, DAY.month, DAY.day, h, m, s, tzinfo=ET))
        try:
            MN._paper_wall_pass({"chain": chain, "price": 702.4, "df_1m": None, "df_5m": None}, st)
        finally:
            unpin(p)

    def rows():
        c = sqlite3.connect(tdb)
        c.row_factory = sqlite3.Row
        out = [dict(r) for r in c.execute("SELECT * FROM trades")]
        c.close()
        return out

    def bar(k, c):
        return (k, c, c + 0.05, c - 0.05, c)
    ok, det = False, ""
    try:
        W.CALLS.clear()
        fire = datetime(DAY.year, DAY.month, DAY.day, 10, 35, 5, tzinfo=ET)
        p = pin(fire)
        try:
            sig = Park().generate_signal(price_now=703.8, now_et="10:35:05", chain=W.Chain(D, 700, 705, 1.58, 1.62),
                                         prior_close=700.0, day=DAY, symbol="QQQ")
            MN._execute_entry_signal(sig, {"price": 703.8, "macro": {}, "chain": W.Chain(D, 700, 705, 1.58, 1.62)},
                                     None, st, None, additive=True)
        finally:
            unpin(p)
        r0 = rows()
        feed_write(W.FEED, "QQQ", DAY, [bar("11:01", old_level)], clear=False)
        manage_at(11, 2, 5, mchain(1.40))
        feed_write(W.FEED, "QQQ", DAY, [bar("11:02", old_level - 2.0)], clear=False)
        manage_at(11, 2, 40, mchain(1.30))
        open_mid = [r["status"] for r in rows()]
        PW.reset()                                               # the process restarts
        p = pin(datetime(DAY.year, DAY.month, DAY.day, 11, 2, 50, tzinfo=ET))
        try:
            resumed = PW.recover()
        finally:
            unpin(p)
        held = [r.get("park_stop_level") for r in PW.book().get_open_records()]
        manage_at(11, 3, 5, mchain(1.20))
        mid2 = [r["status"] for r in rows()]
        manage_at(15, 45, 5, mchain(1.10))
        fin = rows()
        live_pm = PMM.get_position_manager(False)
        n = int(fin[0]["contracts"]) if fin else 0
        f0 = fin[0] if fin else {}
        ok = (len(r0) == 1 and r0[0]["paper_trade"] == 1 and r0[0]["park_stop_level"] is None
              and open_mid == ["open"] and resumed == 1 and held == [None] and mid2 == ["open"] and len(fin) == 1
              and f0["status"] == "closed" and f0["exit_reason"] == "park_close_15:45_ET"
              and f0["exit_premium"] == 1.10 and round(f0["pnl_usd"], 2) == round((1.10 - 1.60) * 100 * n, 2)
              and W.CALLS == [] and len(live_pm.get_open_records()) == 0
              and ("entry", "PAPER", "PARK") in ALERTS)
        det = (f"r0={[(r['paper_trade'], r['park_stop_level']) for r in r0]} mid={open_mid} "
               f"resumed={resumed} held={held} mid2={mid2} "
               f"fin={[(r['status'], r['exit_reason'], r['exit_premium']) for r in fin]} calls={W.CALLS[:6]}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        det = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
    finally:
        MN._freeze_contract, MN._hand_booked_to_manager = s_fz, s_hb
    print(f"  {'PASS' if ok else 'FAIL'}  WALL (r245) the CONT PARK on the wall: no stop, the 15:45 close, zero broker calls" + ("" if ok else f"  — {det}"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(wall_main() if WALL else main())
