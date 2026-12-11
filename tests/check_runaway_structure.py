#!/usr/bin/env python3
"""
tests/check_runaway_structure.py  v5.0
v5.0  2026-12-11  OTV5 r190 (STRUCTURE.1; REC-20261211-6 + REC-20261211-7) — NEW. THE RUNAWAY INVALIDATES ON A COMPLETED
      5m CLOSE THROUGH ITS STRUCTURE LINE; THE -20% STOP AND THE 1m THESIS LINE ONLY RECORD. Fixtures: SOFI 12-11 (put,
      ORB 12.653 / 12.755, entry 12.60 at 09:41:18; 1m close 12.63 at 09:42, retest 1m ~12.66 near 09:55, 5m closes
      12.64 / 12.60, run to 12.53) and NFLX 12-11 (call, ORB 58.81 / 59.55, entry 60.18 at 09:50:48, 5m FVG
      59.57-59.84, 5m closes 60.07 / 59.82, low 59.745, premium low 0.10 on 0.13).

  S1   SOFI must-hold: no 5m FVG at entry -> the line is the broken ORB edge 12.653; the 09:40 5m bar completes the
       FVG 12.645-12.653 (line 12.653, fvg5); the 1m close 12.63 at 09:42 and 1m closes ~12.66 by 09:55 never exit
       (5m closes 12.64 / 12.60), through every pass 09:42-09:59 (swing5's confirmed swing high 12.68 is looser)
  S1b  ...while the OLD rule would have: _runaway_thesis_exits returns "" for the Runaway and records
       old_thesis_dead_would_exit in runaway_structure.jsonl
  S2   SOFI variant: the 09:50 5m bar CLOSES 12.66 > 12.653 -> runaway_structure_fvg5 (base and acting walk), not
       before the bar completes
  S3   no 5m FVG ever (long; overlapping 5m bars) -> the ORB edge; a 5m close back inside -> runaway_structure_orb5
  S4   the floor: stop_premium becomes entry x 0.65 (persisted), -20% does NOT exit (evaluate + management plan),
       -35% exits as runaway_floor_35; old_stop20 / nofvg_ctrl_floor35 recorded
  S5   SOFI run to 12.53: the 5m-close BE lock (12.549 -> line 12.60) is RECORDED ONLY (be_lock_would_exit on the
       10:05 5m close 12.62); the acting walk holds
  S5b  FVG ratchet: a new tighter 5m FVG after entry moves the line to its far edge; never loosens
  S5c  RATCHET_ENABLED False: base acts (no swing5, no profit lock); swing5 / profit lock would-exits still recorded
  S6   a winner that never 5m-closes through its (ratcheted / swing) line is untouched
  S6b  swing5: a confirmed 5m pivot low tighter than the FVG ratchet line, then a 5m close below it ->
       runaway_structure_swing5
  S7   NFLX must-hold: line 59.57 (5m FVG 59.57-59.84), 5m closes 60.07 / 59.82, 1m low 59.745 -> no exit; premium
       0.10 (-23%) -> no exit (old -20% recorded); the profit lock never arms; swing5 has no leg (no trail)
  S8   frozen R2_T1 control recorded: CE of the nearest 1m FVG at entry, its 1m close past CE -> r2t1_ce_would_exit
  S9   exits post as stops post today (_exit_policy floor for every label) and r189's latch keeps them
  S10  entry log line names the line and the -35% floor; "holding: inside 5m FVG" logged once per 1m close inside
  S11  PREREG s2 geometry pinned: break bar = the LAST known 1m open-inside/close-beyond bar, nearest gap by near edge
       capped at E, unfilled-at-entry drops a gap whose far edge was touched before entry
  S12  the Hunt is untouched: a LiquidityHunt line loss still returns hunt_thesis_dead
  S13  GOOGL 12-11 (put 1.45, ORB 265.922 / 269.399, entry 263.91): no exit on the 09:47 bounce (old -20% recorded);
       the line stays the ORB edge 265.922 (the 09:45 FVG's far edge 266.18 is looser); swing5 active but no confirmed
       5m swing high (A2 pivots); no 5m close above; mark 1.87 arms the profit lock (1.66,
       logged); 1.75 holds; 1.62 exits runaway_profit_lock (a profit), not ~1.05 at the next 5m close; the recorded
       BE lock arms on the 10:00 low 262.07 (line -> 263.91 from the next bar)
  S14  WINNER_MODE: "swing5" records the profit lock instead of acting; "profit_lock" records swing5 instead of acting
       (S1-S13 run under "both" so every actor is exercised; the shipped value is restored after)
  S15  the shipped WINNER_MODE is one of the three and RATCHET_ENABLED is a bool
"""
import json
import logging
import os
import sys
import tempfile
from datetime import datetime

os.environ.setdefault("OT_COUNTERFACTUAL_DIR", tempfile.mkdtemp(prefix="cf_"))   # never the live log
_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _root)

FAILED, RAN = [], []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


class _Grab(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.lines = []

    def emit(self, rec):
        self.lines.append(rec.getMessage())


DAY = "2026-12-11"


def frame(bars):
    """bars: {"HH:MM": (o, h, l, c)} -> a tz-aware ET 1m frame (the live shape, data/market_data.py)."""
    import pandas as pd
    keys = sorted(bars)
    df = pd.DataFrame([dict(zip(("open", "high", "low", "close"), bars[k])) for k in keys])
    df.index = pd.DatetimeIndex([pd.Timestamp(f"{DAY} {k}", tz="America/New_York") for k in keys])
    df["volume"] = 0.0
    return df


def upto(bars, hhmm):
    return {k: v for k, v in bars.items() if k <= hhmm}


def at(hhmm, sec=5):
    from utils.time_utils import ET
    h, m = map(int, hhmm.split(":"))
    return ET.localize(datetime(2026, 12, 11, h, m, sec))


# ── SOFI 12-11 (put). ORB 09:30-09:34 12.653-12.755 (W 0.102). Break bar 09:39. Entry 12.60 at 09:41:18. ──────────
SOFI = {
    "09:30": (12.70, 12.755, 12.68, 12.72), "09:31": (12.72, 12.74, 12.69, 12.70), "09:32": (12.70, 12.72, 12.66, 12.67),
    "09:33": (12.67, 12.70, 12.653, 12.69), "09:34": (12.69, 12.71, 12.67, 12.70),
    "09:35": (12.70, 12.72, 12.68, 12.69), "09:36": (12.69, 12.70, 12.67, 12.68), "09:37": (12.68, 12.69, 12.66, 12.67),
    "09:38": (12.67, 12.68, 12.66, 12.665), "09:39": (12.665, 12.67, 12.60, 12.61),
    "09:40": (12.61, 12.62, 12.59, 12.60), "09:41": (12.60, 12.615, 12.595, 12.605),
    "09:42": (12.605, 12.635, 12.60, 12.63),                    # the 12-11 shake-out close
    "09:43": (12.63, 12.64, 12.62, 12.635), "09:44": (12.635, 12.645, 12.63, 12.64),   # 5m 09:40 closes 12.64
    "09:45": (12.64, 12.645, 12.61, 12.62), "09:46": (12.62, 12.63, 12.60, 12.60), "09:47": (12.60, 12.61, 12.58, 12.59),
    "09:48": (12.59, 12.61, 12.585, 12.60), "09:49": (12.60, 12.625, 12.60, 12.62),
    "09:50": (12.62, 12.65, 12.61, 12.645), "09:51": (12.645, 12.67, 12.64, 12.66), "09:52": (12.66, 12.68, 12.65, 12.66),
    "09:53": (12.66, 12.665, 12.63, 12.64), "09:54": (12.64, 12.65, 12.62, 12.64),    # 5m 09:50 closes 12.64
    "09:55": (12.64, 12.67, 12.635, 12.66), "09:56": (12.66, 12.665, 12.63, 12.635), "09:57": (12.635, 12.64, 12.61, 12.62),
    "09:58": (12.62, 12.625, 12.60, 12.61), "09:59": (12.61, 12.615, 12.59, 12.60),   # 5m 09:55 closes 12.60
    # the run to 12.53 (BE at 12.549), no new tighter 5m FVG (10:00 high 12.61 >= 09:50 low 12.61)
    "10:00": (12.60, 12.61, 12.58, 12.585), "10:01": (12.585, 12.59, 12.55, 12.56), "10:02": (12.56, 12.57, 12.53, 12.54),
    "10:03": (12.54, 12.56, 12.535, 12.55), "10:04": (12.55, 12.565, 12.54, 12.56),   # 5m 10:00 closes 12.56
    # the bounce: 5m 10:05 closes 12.62 > 12.60 (BE line), < 12.653 (base line)
    "10:05": (12.56, 12.59, 12.555, 12.58), "10:06": (12.58, 12.61, 12.57, 12.60), "10:07": (12.60, 12.63, 12.59, 12.62),
    "10:08": (12.62, 12.63, 12.61, 12.615), "10:09": (12.615, 12.625, 12.61, 12.62),
}
SOFI_REC = {"trade_id": "sofi1211", "symbol": "SOFI", "strategy": "RunawayContinuation", "direction": "short",
            "option_side": "put", "entry_premium": 0.30, "contracts": 10, "stop_premium": 0.24,
            "target_premium": 0.60, "trail_activation": 0.45, "orb_range_high": 12.755, "orb_range_low": 12.653,
            "underlying_entry": 12.60, "entry_time": "2026-12-11T09:41:18-05:00", "option_symbol": "SOFI  261211P00012500"}

# ── NFLX 12-11 (call). ORB 58.81-59.55 (W 0.74). 5m FVG c1 09:35 (high 59.57) / c3 09:45 (low 59.84). ───────────────
NFLX = {
    "09:30": (59.0, 59.55, 58.81, 59.4), "09:31": (59.4, 59.5, 59.2, 59.3), "09:32": (59.3, 59.45, 59.1, 59.2),
    "09:33": (59.2, 59.4, 59.0, 59.35), "09:34": (59.35, 59.5, 59.3, 59.45),
    "09:35": (59.45, 59.5, 59.40, 59.48), "09:36": (59.48, 59.57, 59.46, 59.56),     # break bar 09:36
    "09:37": (59.56, 59.57, 59.50, 59.52), "09:38": (59.52, 59.56, 59.49, 59.54), "09:39": (59.54, 59.57, 59.51, 59.55),
    "09:40": (59.55, 59.70, 59.50, 59.68), "09:41": (59.68, 59.85, 59.66, 59.84), "09:42": (59.84, 59.95, 59.80, 59.93),
    "09:43": (59.93, 60.02, 59.90, 60.00), "09:44": (60.00, 60.05, 59.95, 60.02),
    "09:45": (60.02, 60.10, 59.84, 60.05), "09:46": (60.05, 60.15, 60.00, 60.12), "09:47": (60.12, 60.20, 60.08, 60.18),
    "09:48": (60.18, 60.25, 60.10, 60.20), "09:49": (60.20, 60.24, 60.12, 60.16),
    "09:50": (60.16, 60.345, 60.10, 60.30), "09:51": (60.30, 60.32, 60.05, 60.10), "09:52": (60.10, 60.15, 59.98, 60.02),
    "09:53": (60.02, 60.08, 59.95, 60.05), "09:54": (60.05, 60.10, 60.00, 60.07),     # 5m 09:50 closes 60.07
    "09:55": (60.07, 60.08, 59.85, 59.90), "09:56": (59.90, 59.95, 59.745, 59.80), "09:57": (59.80, 59.90, 59.76, 59.88),
    "09:58": (59.88, 59.92, 59.80, 59.85), "09:59": (59.85, 59.90, 59.78, 59.82),     # 5m 09:55 closes 59.82
}
NFLX_REC = {"trade_id": "nflx1211", "symbol": "NFLX", "strategy": "RunawayContinuation", "direction": "long",
            "option_side": "call", "entry_premium": 0.13, "contracts": 20, "stop_premium": 0.104,
            "target_premium": 0.26, "trail_activation": 0.195, "orb_range_high": 59.55, "orb_range_low": 58.81,
            "underlying_entry": 60.18, "entry_time": "2026-12-11T09:50:48-05:00",
            "option_symbol": "NFLX  261211C00061000"}

# ── GOOGL 12-11 (put 262.5 @ 1.45). ORB 265.922-269.399 (W 3.477). Entry 263.91 at 09:47:06. 5m FVG 265.48-266.18. ────
GOOGL = {
    "09:30": (268.0, 269.399, 267.0, 267.5), "09:31": (267.5, 268.0, 266.5, 266.8), "09:32": (266.8, 267.2, 265.922, 266.5),
    "09:33": (266.5, 267.0, 266.2, 266.9), "09:34": (266.9, 267.3, 266.6, 267.0),
    "09:35": (267.0, 267.4, 266.6, 266.8), "09:36": (266.8, 267.0, 266.4, 266.5), "09:37": (266.5, 266.9, 266.3, 266.6),
    "09:38": (266.6, 266.8, 266.18, 266.3), "09:39": (266.3, 266.6, 266.2, 266.3),
    "09:40": (266.3, 266.4, 265.95, 266.0), "09:41": (266.0, 266.05, 265.5, 265.6),          # break bar 09:41
    "09:42": (265.6, 265.7, 264.9, 265.0), "09:43": (265.0, 265.1, 264.10, 264.3), "09:44": (264.3, 264.6, 264.2, 264.5),
    "09:45": (264.5, 265.48, 264.4, 265.0), "09:46": (265.0, 265.1, 263.95, 264.0),
    "09:47": (264.0, 264.1, 263.85, 263.9), "09:48": (263.9, 264.0, 263.75, 263.8),
    "09:49": (263.8, 264.3, 263.8, 264.28),                                                   # 5m 09:45 C264.28
    "09:50": (264.3, 264.9, 264.32, 264.8), "09:51": (264.8, 265.34, 264.7, 265.1), "09:52": (265.1, 265.2, 264.6, 264.7),
    "09:53": (264.7, 264.95, 264.5, 264.9), "09:54": (264.9, 265.0, 264.8, 264.88),           # 5m 09:50 C264.88
    "09:55": (264.88, 265.22, 264.5, 264.6), "09:56": (264.6, 264.6, 263.5, 263.6), "09:57": (263.6, 263.7, 263.0, 263.1),
    "09:58": (263.1, 263.2, 262.7, 262.8), "09:59": (262.8, 262.9, 262.63, 262.635),          # 5m 09:55 C262.635
    "10:00": (262.635, 262.7, 262.07, 262.6), "10:01": (262.6, 262.8, 262.3, 262.73), "10:02": (262.73, 262.9, 262.6, 262.73),
    "10:03": (262.73, 264.32, 262.7, 264.3), "10:04": (264.3, 264.70, 264.1, 264.375),        # 5m 10:00 C264.375
}
GOOGL_REC = {"trade_id": "googl1211", "symbol": "GOOGL", "strategy": "RunawayContinuation", "direction": "short",
             "option_side": "put", "entry_premium": 1.45, "contracts": 1, "stop_premium": 1.16,
             "target_premium": 2.90, "trail_activation": 2.175, "orb_range_high": 269.399, "orb_range_low": 265.922,
             "underlying_entry": 263.91, "entry_time": "2026-12-11T09:47:06-05:00",
             "option_symbol": "GOOGL 261211P00262500"}


def cf_rows(tid):
    p = os.path.join(os.environ["OT_COUNTERFACTUAL_DIR"], "runaway_structure.jsonl")
    if not os.path.exists(p):
        return []
    return [r for r in (json.loads(x) for x in open(p)) if r.get("trade_id") == tid]


def main():
    import execution.exit_engine as XE
    import execution.runaway_structure as RS
    from strategy.management import ManagementPlan
    grab = _Grab()
    XE.logger.addHandler(grab)
    XE.logger.setLevel(logging.DEBUG)
    XE.is_hard_close_time = lambda *a, **k: False
    clock = {"t": at("09:42")}
    XE.now_et = lambda: clock["t"]
    xe = XE.ExitEngine(paper_trading=True)
    # every actor is exercised under "both" (S1-S13); S14 runs each single mode; the shipped value is restored at the end
    _SHIPPED_MODE = RS.WINNER_MODE
    RS.WINNER_MODE = "both"

    def ev(rec, bars, hhmm, prem, sec=5):
        clock["t"] = at(hhmm, sec)
        df = frame(upto(bars, hhmm))
        return xe.evaluate(rec, prem, df_1m=df)

    # ── S1 SOFI must-hold ──────────────────────────────────────────────────────────────────────────────────────
    rec = dict(SOFI_REC)
    outs = []
    for mm in range(42, 60):
        hhmm = f"09:{mm:02d}"
        d = ev(rec, SOFI, hhmm, 0.27)
        outs.append((hhmm, d.should_exit, d.exit_reason))
    r = RS.read(frame(upto(SOFI, "09:59")), rec, at("10:00").timestamp(), XE.ExitEngine._entry_epoch(rec))
    check("S1 SOFI 12-11: no 5m FVG at entry -> ORB edge 12.653; the 09:40 5m bar's FVG 12.645-12.653 becomes the line;"
          " no exit 09:42-09:59 (1m 12.63, 1m ~12.66, 5m closes 12.64 / 12.60)",
          not any(o[1] for o in outs) and r["base"]["source0"] == "orb5" and abs(r["base"]["line0"] - 12.653) < 1e-9
          and r["base"]["source"] == "fvg5" and abs(r["base"]["line"] - 12.653) < 1e-9
          and abs(r["base"]["gap"]["near"] - 12.645) < 1e-9 and r["base"]["exit"] is None and r["act"]["exit"] is None
          and r["act"]["source"] == "fvg5" and abs(r["act"]["line"] - 12.653) < 1e-9
          and abs(r["act"]["swing"] - 12.68) < 1e-9,
          f"exits={[o for o in outs if o[1]]} base={ {k: r['base'][k] for k in ('line0', 'source0', 'line', 'source')} }"
          f" act={r['act']['line']} {r['act']['source']}")
    thesis = xe._runaway_thesis_exits(dict(rec), "short", 0.27, 0.30, -0.1, frame(upto(SOFI, "09:42")))
    ev_names = {x["event"] for x in cf_rows("sofi1211")}
    check("S1b the old thesis line returns nothing for the Runaway; old_thesis_dead_would_exit RECORDED",
          thesis == "" and "old_thesis_dead_would_exit" in ev_names,
          f"thesis={thesis!r} events={sorted(ev_names)}")

    # ── S2 SOFI variant: 09:50 5m bar closes 12.66 ─────────────────────────────────────────────────────────────
    v = dict(SOFI)
    v["09:54"] = (12.64, 12.665, 12.63, 12.66)
    RS.RATCHET_ENABLED = False
    try:
        rec2 = dict(SOFI_REC, trade_id="sofi-v2")
        d53 = ev(rec2, v, "09:54", 0.27)             # 09:54 still forming -> 5m bar not complete
        d55 = ev(rec2, v, "09:55", 0.25)
    finally:
        RS.RATCHET_ENABLED = True
    rec2b = dict(SOFI_REC, trade_id="sofi-v2b")
    d55b = ev(rec2b, v, "09:55", 0.25)
    check("S2 a completed 5m close 12.66 > 12.653 exits runaway_structure_fvg5, base and acting walk alike (the swing "
          "line 12.68 is looser); not before the bar completes",
          not d53.should_exit and d55.should_exit and d55.exit_reason.startswith("runaway_structure_fvg5:")
          and "12.66" in d55.exit_reason and "12.653" in d55.exit_reason
          and d55b.should_exit and d55b.exit_reason.startswith("runaway_structure_fvg5:"),
          f"{d53.exit_reason!r} / {d55.exit_reason!r} / {d55b.exit_reason!r}")

    # ── S3 ORB-edge fallback (long, no FVG ever) ───────────────────────────────────────────────────────────────
    L = {}
    px = [(100.2, 100.9, 100.0, 100.5)] * 5            # ORB 100.0-101.0 bars (hi 101.0 set below)
    for i, b in enumerate(px):
        L[f"09:3{i}"] = b
    L["09:31"] = (100.5, 101.0, 100.4, 100.8)
    seq = [("09:35", (100.8, 100.95, 100.7, 100.9)), ("09:36", (100.9, 101.2, 100.85, 101.15)),   # break 09:36
           ("09:37", (101.15, 101.25, 101.0, 101.2)), ("09:38", (101.2, 101.3, 101.1, 101.25)),
           ("09:39", (101.25, 101.3, 100.9, 101.1)),
           ("09:40", (101.1, 101.2, 100.95, 101.0)), ("09:41", (101.0, 101.1, 100.9, 101.05)),
           ("09:42", (101.05, 101.1, 100.9, 100.95)), ("09:43", (100.95, 101.0, 100.85, 100.9)),
           ("09:44", (100.9, 100.95, 100.8, 100.85))]   # 5m 09:40 closes 100.85 < 101.0
    for k, b in seq:
        L[k] = b
    rec3 = {"trade_id": "orb-edge", "symbol": "QQQ", "strategy": "RunawayContinuation", "direction": "long",
            "option_side": "call", "entry_premium": 1.00, "contracts": 1, "stop_premium": 0.80,
            "target_premium": 2.0, "trail_activation": 1.5, "orb_range_high": 101.0, "orb_range_low": 100.0,
            "underlying_entry": 101.2, "entry_time": "2026-12-11T09:37:30-05:00"}
    d43 = ev(rec3, L, "09:44", 0.85)
    d45 = ev(rec3, L, "09:45", 0.80 + 0.01)
    check("S3 no 5m FVG -> the broken ORB edge; a completed 5m close back inside exits runaway_structure_orb5",
          not d43.should_exit and d45.should_exit and d45.exit_reason.startswith("runaway_structure_orb5:"),
          f"{d43.exit_reason!r} / {d45.exit_reason!r}")

    # ── S4 floor ───────────────────────────────────────────────────────────────────────────────────────────────
    rec4 = dict(SOFI_REC, trade_id="sofi-floor")
    d = ev(rec4, SOFI, "09:43", 0.22)                    # -26.7%: past the old -20%, inside -35%
    mp = ManagementPlan()
    clock["t"] = at("09:43")
    it = mp.decide(rec4, 0.22, df_1m=frame(upto(SOFI, "09:43")), open_records=[rec4], exit_engine=xe)
    it2 = mp.decide(rec4, 0.19, df_1m=frame(upto(SOFI, "09:43")), open_records=[rec4], exit_engine=xe)
    d2 = ev(rec4, SOFI, "09:43", 0.19)
    names = {x["event"] for x in cf_rows("sofi-floor")}
    check("S4 stop_premium = entry x 0.65 (0.195); -26.7% holds (evaluate + plan); -36.7% exits runaway_floor_35 "
          "(both paths); old_stop20 + nofvg_ctrl_floor35 recorded",
          abs(rec4["stop_premium"] - 0.195) < 1e-9 and abs(rec4["_rw_struct"]["stop_old"] - 0.24) < 1e-9
          and not d.should_exit and it is not None and it.action != "CLOSE"
          and it2 is not None and it2.action == "CLOSE" and it2.reason.startswith("runaway_floor_35 ")
          and it2.condition == "hard_stop" and d2.should_exit and d2.exit_reason.startswith("runaway_floor_35 ")
          and {"old_stop20_would_exit", "nofvg_ctrl_floor35_would_exit"} <= names,
          f"stop={rec4['stop_premium']} d={d.exit_reason!r} it={getattr(it, 'action', None)} "
          f"it2={getattr(it2, 'reason', None)!r} d2={d2.exit_reason!r} names={sorted(names)}")

    # ── S5 BE lock recorded only ───────────────────────────────────────────────────────────────────────────
    rec5 = dict(SOFI_REC, trade_id="sofi-be")
    holds = [ev(rec5, SOFI, f"{h}", 0.36) for h in ("09:59", "10:03", "10:04", "10:05", "10:09", "10:10")]
    rr = RS.read(frame(SOFI), rec5, at("10:10").timestamp(), XE.ExitEngine._entry_epoch(rec5))
    names = {x["event"]: x for x in cf_rows("sofi-be")}
    be = names.get("be_lock_would_exit") or {}
    check("S5 SOFI run to 12.53: the 5m-close BE lock (12.549 -> 12.60) is RECORDED (be_lock_would_exit, 5m close "
          "12.62 at the 10:05 bar) and never acts; the acting walk and the base hold",
          not any(h.should_exit for h in holds) and rr["be_lock"]["be_armed"]
          and abs(rr["be_lock"]["be_level"] - 12.549) < 1e-9 and be.get("source") == "ratchet_be"
          and abs(float(be.get("price") or 0) - 12.62) < 1e-9 and rr["base"]["exit"] is None and rr["act"]["exit"] is None,
          f"holds={[h.exit_reason for h in holds if h.should_exit]} be={be} act={rr['act']['exit']}")

    # ── S5b ratchet FVG: a tighter 5m gap after entry (long winner) ─────────────────────────────────────────────
    W2 = dict(NFLX)
    # 10:00 bar low 60.40 > 09:50 bar high 60.345 -> a new FVG 60.345-60.40 (far 60.345, tighter than 59.57)
    W2.update({"09:55": (60.07, 60.20, 60.00, 60.15), "09:56": (60.15, 60.25, 60.10, 60.22),
               "09:57": (60.22, 60.30, 60.18, 60.28), "09:58": (60.28, 60.35, 60.25, 60.33),
               "09:59": (60.33, 60.42, 60.30, 60.40),
               "10:00": (60.40, 60.48, 60.40, 60.46), "10:01": (60.46, 60.50, 60.42, 60.47),
               "10:02": (60.47, 60.52, 60.44, 60.50), "10:03": (60.50, 60.53, 60.45, 60.49),
               "10:04": (60.49, 60.52, 60.46, 60.50)})
    rw = RS.walk(*_args(RS, W2, NFLX_REC, "10:04"), fvg_ratchet=True)
    rb = RS.walk(*_args(RS, W2, NFLX_REC, "10:04"))
    check("S5b a tighter 5m FVG completing after entry ratchets the line to its far edge (60.345); the base stays 59.57",
          abs(rw["line"] - 60.345) < 1e-9 and rw["source"] == "ratchet_fvg5" and abs(rb["line"] - 59.57) < 1e-9
          and all((mv[2] > mv[1]) for mv in rw["moves"]), f"ratchet={rw['line']} {rw['moves']} base={rb['line']}")

    # ── S5c RATCHET_ENABLED False ──────────────────────────────────────────────────────────────────────────
    RS.RATCHET_ENABLED = False
    try:
        rec5c = dict(SOFI_REC, trade_id="sofi-off", entry_premium=0.30)
        za = ev(rec5c, v, "09:55", 0.40)             # +33%: the lock would arm (not on: recorded only below)
        zb = ev(rec5c, SOFI, "09:56", 0.34)          # <= 0.35 lock: would exit
        names = {x["event"] for x in cf_rows("sofi-off")}
    finally:
        RS.RATCHET_ENABLED = True
    check("S5c RATCHET_ENABLED False: the base line acts (09:55 bar close 12.66 -> fvg5), no profit-lock exit; "
          "swing5 and profit-lock would-exits still recorded",
          za.should_exit and za.exit_reason.startswith("runaway_structure_fvg5") and not zb.should_exit
          and {"swing5_would_exit", "profit_lock_would_exit"} <= names, f"{za.exit_reason!r} {zb.exit_reason!r} "
          f"{sorted(names)}")

    # ── S6 winner untouched ────────────────────────────────────────────────────────────────────────────────────
    rec6 = dict(NFLX_REC, trade_id="nflx-win")
    wins = [ev(rec6, W2, h, 0.30) for h in ("09:55", "10:00", "10:04", "10:05")]
    check("S6 a winner that never 5m-closes through its (ratcheted) line is untouched",
          not any(w.should_exit and w.exit_reason.startswith("runaway_structure") for w in wins),
          f"{[w.exit_reason for w in wins]}")

    # ── S6b swing5: a confirmed 5m pivot low tighter than the FVG ratchet line, then a 5m close below it ────────
    W3 = dict(W2)
    W3.update({"10:05": (60.50, 60.52, 60.38, 60.45), "10:06": (60.45, 60.50, 60.40, 60.48),
               "10:07": (60.48, 60.50, 60.42, 60.46), "10:08": (60.46, 60.49, 60.41, 60.47),
               "10:09": (60.47, 60.50, 60.43, 60.49),                          # 5m 10:05: pivot low 60.38
               "10:10": (60.49, 60.60, 60.45, 60.58), "10:11": (60.58, 60.70, 60.55, 60.66),
               "10:12": (60.66, 60.68, 60.50, 60.55), "10:13": (60.55, 60.60, 60.42, 60.50),
               "10:14": (60.50, 60.55, 60.44, 60.52),                          # 5m 10:10 low 60.42 confirms it
               "10:15": (60.52, 60.53, 60.35, 60.40), "10:16": (60.40, 60.42, 60.33, 60.36),
               "10:17": (60.36, 60.40, 60.34, 60.38), "10:18": (60.38, 60.39, 60.35, 60.37),
               "10:19": (60.37, 60.38, 60.34, 60.36)})                         # 5m 10:15 closes 60.36 < 60.38
    rec6b = dict(NFLX_REC, trade_id="nflx-sw")
    e19 = ev(rec6b, W3, "10:19", 0.25)
    e20 = ev(rec6b, W3, "10:20", 0.24)
    rs = RS.read(frame(W3), rec6b, at("10:20").timestamp(), XE.ExitEngine._entry_epoch(rec6b))
    check("S6b swing5: the 10:05 5m pivot low 60.38 (confirmed at 10:15) replaces the FVG ratchet line 60.345; the 10:15 "
          "5m close 60.36 exits runaway_structure_swing5; the FVG-ratchet walk alone holds (recorded)",
          not e19.should_exit and e20.should_exit and e20.exit_reason.startswith("runaway_structure_swing5:")
          and "60.38" in e20.exit_reason and rs["fvg_ratchet"]["exit"] is None,
          f"{e19.exit_reason!r} / {e20.exit_reason!r} fvg_ratchet={rs['fvg_ratchet']['exit']}")

    # ── S7 NFLX must-hold ──────────────────────────────────────────────────────────────────────────────────────
    rec7 = dict(NFLX_REC)
    seq7 = [ev(rec7, NFLX, f"09:{m:02d}", p) for m, p in ((51, 0.12), (53, 0.10), (55, 0.11), (57, 0.10), (59, 0.11))]
    clock["t"] = at("10:00")
    d7 = xe.evaluate(rec7, 0.10, df_1m=frame(NFLX))
    rn = RS.read(frame(NFLX), rec7, at("10:00").timestamp(), XE.ExitEngine._entry_epoch(rec7))
    names = {x["event"] for x in cf_rows("nflx1211")}
    check("S7 NFLX 12-11: line 59.57 (5m FVG 59.57-59.84); 5m closes 60.07 / 59.82, 1m low 59.745, premium 0.10 "
          "(-23%) -> NO exit; old -20% recorded; no profit lock, no swing5 trail; BE 60.55 not armed",
          not any(s.should_exit for s in seq7) and not d7.should_exit and rn["act"]["source"] == "fvg5"
          and abs(rn["act"]["line"] - 59.57) < 1e-9 and abs(rn["act"]["gap"]["near"] - 59.84) < 1e-9
          and rn["act"]["swing"] is None and rec7["_rw_struct"].get("lock") is None
          and not rn["be_lock"]["be_armed"] and abs(rn["be_lock"]["be_level"] - 60.55) < 1e-9
          and abs(rec7["stop_premium"] - 0.0845) < 1e-9 and "old_stop20_would_exit" in names,
          f"exits={[s.exit_reason for s in seq7 if s.should_exit]} {d7.exit_reason!r} act={rn['act']['line']} "
          f"{rn['act']['source']} be={rn['be_lock']['be_armed']} names={sorted(names)}")

    # ── S8 R2_T1 control ───────────────────────────────────────────────────────────────────────────────────
    c = r["r2t1"]
    r8 = {x["event"]: x for x in cf_rows("sofi1211")}.get("r2t1_ce_would_exit") or {}
    check("S8 the frozen R2_T1 control (SOFI): nearest 1m FVG at entry 12.62-12.66, CE 12.64; its first 1m close past "
          "CE (12.645, 09:50) recorded as r2t1_ce_would_exit, never acted on",
          c["gap"] is not None and abs(c["gap"]["ce"] - 12.64) < 1e-9 and c["exit"] is not None
          and c["exit"][0] == 590 and abs(float(r8.get("price") or 0) - 12.645) < 1e-9
          and abs(float(r8.get("line") or 0) - 12.64) < 1e-9, f"gap={c['gap']} exit={c['exit']} row={r8}")

    # ── S9 pricing + latch ─────────────────────────────────────────────────────────────────────────────────────
    labels = [d55.exit_reason, d55b.exit_reason, d45.exit_reason, d2.exit_reason,
              "runaway_structure_ratchet: fvg5 5m close 1.00 through 1.00 (5m bar ending 10:00)",
              "runaway_profit_lock: mark 1.62 <= lock 1.66 (peak 1.87, entry 1.45, keep 50%)"]
    pol = [XE.ExitEngine._exit_policy(dict(SOFI_REC), r_) for r_ in labels]
    rec9 = dict(SOFI_REC, trade_id="sofi-latch")
    xe.latch_exit(rec9, d55.exit_reason)
    lat = xe.latched_exit(rec9)
    check("S9 the structure / floor / profit-lock labels post as stops (_exit_policy floor) and r189's latch holds them",
          pol == ["floor"] * 6 and isinstance(lat, tuple) and lat[0] == d55.exit_reason, f"pol={pol} latch={lat}")

    # ── S10 logs ───────────────────────────────────────────────────────────────────────────────────────────────
    ent = [m for m in grab.lines if "[rw-struct] ENTRY sofi1211" in m]
    hold = [m for m in grab.lines if "sofi1211" in m and "holding: inside 5m FVG 12.645-12.653" in m]
    check("S10 one entry line naming the ORB-edge line and the -35% floor (0.20); 'holding: inside 5m FVG' once per "
          "1m close inside the gap",
          len(ent) == 1 and "ORB edge 12.653" in ent[0] and "floor -35% = 0.20" in ent[0]
          and len(hold) == len(set(hold)) and len(hold) >= 1,
          f"ent={ent} hold={hold[:3]}")

    # ── S11 PREREG geometry ────────────────────────────────────────────────────────────────────────────────────
    B = {}
    for k, v_ in SOFI.items():
        h, m = map(int, k.split(":"))
        B[h * 60 + m] = v_
    b = RS.break_min(B, -1, 12.755, 12.653, 580)
    fs = [dict(near=10.0, far=9.0, c3_end=600, size=1), dict(near=10.5, far=9.5, c3_end=590, size=1),
          dict(near=10.5, far=9.8, c3_end=595, size=1)]
    nr = RS.nearest(fs, 1, 10.2)
    B2 = {580: (10, 10.1, 9.9, 10.0), 581: (10, 10.2, 10.0, 10.1), 582: (10.1, 10.6, 10.3, 10.5),
          583: (10.5, 10.6, 10.05, 10.4)}
    f_un = RS.fvgs(B2, 1, 1, 1.0, 575, 583, 583)
    f_kn = RS.fvgs(B2, 1, 1, 1.0, 575, 582, 582)
    check("S11 PREREG s2: break bar = last known open-inside/close-beyond 1m bar (09:39); nearest = near edge capped "
          "at E, ties the later; a gap touched at its far edge before entry is dropped",
          b == 579 and nr["c3_end"] == 595 and f_un == [] and len(f_kn) == 1 and abs(f_kn[0]["far"] - 10.1) < 1e-9,
          f"b={b} nearest={nr} unfilled={f_un} known={f_kn}")

    # ── S12 the Hunt untouched ─────────────────────────────────────────────────────────────────────────────────
    hrec = dict(SOFI_REC, trade_id="hunt-1", strategy="LiquidityHunt", underlying_stop=12.60)
    xe._hunt_line = lambda record, direction, boundary: boundary
    clock["t"] = at("09:43")
    hr = xe._runaway_thesis_exits(hrec, "short", 0.27, 0.30, -0.1, frame(upto(SOFI, "09:42")))
    check("S12 a LiquidityHunt line loss still returns hunt_thesis_dead (the Hunt is unchanged)",
          hr.startswith("hunt_thesis_dead"), repr(hr))

    # ── S13 GOOGL 12-11: swing5 holds, the profit lock takes the gain ───────────────────────────────────────────
    rec13 = dict(GOOGL_REC)
    path = [("09:47", 18, 1.14), ("09:48", 30, 1.20), ("09:50", 5, 1.30), ("09:55", 5, 1.60), ("09:59", 30, 1.80),
            ("10:00", 4, 1.87), ("10:01", 30, 1.75)]
    steps = [(h, ev(rec13, GOOGL, h, p, sec)) for h, sec, p in path]
    d13 = ev(rec13, GOOGL, "10:03", 1.62, 30)
    rg = RS.read(frame(GOOGL), rec13, at("10:05").timestamp(), XE.ExitEngine._entry_epoch(rec13))
    armed = [m for m in grab.lines if "googl121" in m and "profit lock ARMED" in m]
    names = {x["event"]: x for x in cf_rows("googl1211")}
    check("S13 GOOGL 12-11: no exit on the 09:47 bounce (old -20% recorded); the 09:45 FVG (far 266.18) is looser than "
          "the ORB edge 265.922, which stays the line; swing5 active, no confirmed 5m swing high (A2 pivots), no 5m close "
          "above; 1.87 arms the lock at 1.66 (logged); 1.75 holds; 1.62 exits runaway_profit_lock above the 1.45 entry;"
          " the recorded BE lock arms on the 10:00 low 262.07 (line -> 263.91 from the next 5m bar)",
          not any(d.should_exit for _, d in steps) and "old_stop20_would_exit" in names
          and rg["act"]["swing"] is None and rg["act"]["sw_active"] and rg["act"]["exit"] is None
          and abs(rg["base"]["line"] - 265.922) < 1e-9 and len(armed) == 1 and "lock 1.66" in armed[0]
          and d13.should_exit and d13.exit_reason.startswith("runaway_profit_lock: mark 1.62 <= lock 1.66")
          and rg["be_lock"]["be_armed"] and rg["be_lock"]["source"] == "ratchet_be"
          and abs(rg["be_lock"]["line"] - 263.91) < 1e-9,
          f"steps={[(h, d.exit_reason) for h, d in steps if d.should_exit]} swing={rg['act']['swing']} "
          f"base={rg['base']['line']} armed={armed} d13={d13.exit_reason!r} be={rg['be_lock']['line']} {rg['be_lock']['source']}")

    # ── S14 WINNER_MODE ─────────────────────────────────────────────────────────────────────────────────────────
    RS.WINNER_MODE = "swing5"
    try:
        r14 = dict(GOOGL_REC, trade_id="googl-sw")
        for h, sec, p in path:
            ev(r14, GOOGL, h, p, sec)
        e14 = ev(r14, GOOGL, "10:03", 1.62, 30)
        n14 = {x["event"] for x in cf_rows("googl-sw")}
        RS.WINNER_MODE = "profit_lock"
        r14b = dict(NFLX_REC, trade_id="nflx-sw-off")
        f20 = ev(r14b, W3, "10:20", 0.24)
        n14b = {x["event"] for x in cf_rows("nflx-sw-off")}
    finally:
        RS.WINNER_MODE = "both"
    check("S14 WINNER_MODE swing5: the profit lock only records (profit_lock_would_exit); profit_lock: swing5 does not "
          "act (S6b's exit) and its would-exit is recorded",
          not e14.exit_reason.startswith("runaway_profit_lock") and "profit_lock_would_exit" in n14
          and not str(f20.exit_reason).startswith("runaway_structure_swing5") and "swing5_would_exit" in n14b,
          f"{e14.exit_reason!r} {sorted(n14)} f20={f20.exit_reason!r} {sorted(n14b)}")

    RS.WINNER_MODE = _SHIPPED_MODE
    check("S15 the shipped winner mode is a known one (" + repr(_SHIPPED_MODE) + ") and RATCHET_ENABLED is a bool",
          _SHIPPED_MODE in ("profit_lock", "swing5", "both") and isinstance(RS.RATCHET_ENABLED, bool))
    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    return 1 if FAILED else 0


def _args(RS, bars, rec, hhmm):
    B = {}
    for k, v in upto(bars, hhmm).items():
        h, m = map(int, k.split(":"))
        B[h * 60 + m] = v
    from execution.exit_engine import ExitEngine
    te = ExitEngine._entry_epoch(rec)
    mid = RS.day_midnight(te)
    kl, me = RS.entry_minutes(mid, te)
    s = 1 if rec["direction"] == "long" else -1
    return B, s, rec["orb_range_high"], rec["orb_range_low"], rec["underlying_entry"], kl, me


if __name__ == "__main__":
    sys.exit(main())
