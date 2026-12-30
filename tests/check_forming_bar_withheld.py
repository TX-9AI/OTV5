#!/usr/bin/env python3
"""
tests/check_forming_bar_withheld.py  v5.1
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): PARK decides on the CONT bars. F1 drives the real
      ParkPlan.prepare on a CONT morning (the first hour +1.2%, the partner SPX +0.43%, the rest-break trigger on the
      10:34 bar): at 10:35 +0.4 / +2 / +30 s the prepared read (READY, the trigger 10:34, strike 608) is byte-identical
      with the forming 10:35 bar absent and present (WILD), and at 10:34 the same three clocks with a WILD forming 10:34
      bar (a close that would trigger) are NOT ready and identical with it absent. F2's schedule is the CONT reads:
      PARK_SIGNAL_BAR_ET (10:30) and the gap filter's last W bar (09:44) close by the 10:31 window; the retired 11:00
      spot / C8 / X1 bars are no longer PARK reads. F3 (the X1 stop_close_read, retired but kept) and F4-F6 unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. THE LIVE SETUPS' DECISION READERS GIVE THE SAME ANSWER WHETHER OR NOT THE
      FORMING BAR IS IN THE FRAME (the gauntlet class P1 gx_closed_bar_edges, ~/reviews/otvpro/GAUNTLET.md Appendix A:
      TEST r3 "a wick that touched the 50 ended the ORB while the runaway never armed", TEST r5 "a bar trading wholly
      below a support emitted as a rejection", OTV4 r85 "a tripling of vol showed ratio 1.000 for 150 ticks", and OTV5
      r44 / r102 / r166's forming-bar reads). The existing gates (check_last_closed_bar: Breakout + BOSTracker;
      check_bar_final_grace; check_vwap_closed_bars; check_orb_establish_closed; check_fork_closed_bars;
      check_level_book; check_level_engine_book E5) pin the helper and the retired / derived readers; nothing drove the
      two setups that trade (PARK and Runaway) with a forming bar in and out of the frame. Tests only.

  Every case runs at THREE clock positions inside the forming minute: just opened (+0.4 s), inside the bar-final grace
  (+2.0 s) and mid-bar (+30 s); the forming bar carries values that would flip the decision if it were read.

  F1  PARK (strategy/park_plan, the real ParkPlan.prepare at 11:01 on a scratch feed store): the prepared read (ready,
      direction, side, first-hour move, gap, spot, every condition, the contract and premium, and on r166+ the X1 stop
      level) is byte-identical with the forming 11:01 bar absent and present (open 1.00, high 9999, low 0.01, close
      9999), at all three clocks
  F2  PARK's bar schedule: every 1m bar PARK decides on (PARK_SIGNAL_BAR_ET, PARK_SPOT_BAR_ET, C8_CLOSE_BAR and on r166+
      the end of STOP_ATR_BARS) has CLOSED (start + 1 min) at or before the entry window opens (ENTRY_WINDOWS["PARK"])
  F3  PARK's X1 stop (r166+, else a NOTE): stop_close_read at 11:20 +0.4 s / +2 s / +30 s returns the 11:19 bar with
      a forming 11:20 row at 9999 in the store, and with that row absent; never "11:20"
  F4  RUNAWAY (strategy/runaway_plan, the real RunawayPlan.prepare at "10:11", the clock read through utils.time_utils
      .now_et as live): the 50 held on the last CLOSED 1m close (601.50) while the forming 10:11 bar sits back below the
      50 (600.40, wild range) - strength / pace / acceptance are measured and identical with the forming row absent and
      present at all three clocks; the hold is never refused on the forming close
  F5  RUNAWAY re-validation: after an exit, the 50 lost and ONE close back beyond; a forming bar beyond the 50 never
      completes the two-close pair (the reason stays "pending the hold") at all three clocks, row present or absent
  F6  ORB ENGINE latches Runaway arms on (analysis/orb_engine, the as-of pinned as update() pins it): a forming 1m bar
      closing beyond the 50 (or beyond orb_high) while the last closed bar is inside leaves fifty_pending,
      fifty_accepted and broke_high all False at the three clocks
  F7  OTV4 r85 STEP CHANGE: derived/character_engine at a 15 s cadence, 3 h of realised vol 0.15 then a tripling to
      0.45: the first axis sample after the step reads vol_ratio >= 2.5 (the strided baseline), and so does the one
      10 minutes later (the spike has not walked into its own baseline)

Run:  python3 tests/check_forming_bar_withheld.py
"""
import hashlib
import json
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_forming_bar_withheld_")
FEED = os.path.join(_TD, "feed.db")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "feed.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws")):
    os.environ[_k] = os.path.join(_TD, _f)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []
OFFSETS = (0.4, 2.0, 30.0)          # just opened, inside the grace, mid-bar


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name.split()[0])
    if not ok:
        FAILED.append(name.split()[0])


def note(text):
    print(f"  NOTE  {text}")


def dg(obj) -> str:
    return hashlib.sha256(json.dumps(obj, default=str, sort_keys=True).encode()).hexdigest()[:16]


def _ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def _hm(m):
    return "%02d:%02d" % (m // 60, m % 60)


def feed_write(sym, d, bars, prev=None, clear=True):
    """bars: [("HH:MM", o, h, l, c), ...] of day d into the scratch feed store; prev: (date, close) one 15:59 bar."""
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER "
              "NOT NULL, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, "
              "ts_epoch_ms))")
    if clear:
        c.execute("DELETE FROM candles WHERE symbol=?", (sym,))
    rows = [(sym, "1m", _ms(d, int(k[:2]), int(k[3:5])), o, h, l, cl, 1000.0) for k, o, h, l, cl in bars]
    if prev is not None:
        rows.append((sym, "1m", _ms(prev[0], 15, 59), prev[1], prev[1], prev[1], prev[1], 1000.0))
    c.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()


def feed_delete(sym, d, hhmm):
    c = sqlite3.connect(FEED)
    c.execute("DELETE FROM candles WHERE symbol=? AND interval='1m' AND ts_epoch_ms=?",
              (sym, _ms(d, int(hhmm[:2]), int(hhmm[3:5]))))
    c.commit()
    c.close()


WILD = (1.0, 9999.0, 0.01, 9999.0)    # a forming bar that flips anything that reads it


def park_morning(base=600.0, step=0.12):
    """09:30-11:00 1m bars of a long first hour: a rising saw, the 10:30 close 1.2% over the open, the 10:59 close under
    the 09:30-10:29 high (C8 not extended), the 11:00 close 607.30."""
    out = []
    for i in range(90):
        o = round(base + i * step * 0.5 + (i % 7) * 0.03, 2)
        out.append((_hm(570 + i), o, round(o + 0.40, 2), round(o - 0.35, 2), round(o + 0.05, 2)))
    out[60] = ("10:30", 607.0, 607.6, 606.6, 607.2)
    out[89] = ("10:59", 603.0, 603.3, 602.7, 603.0)
    out.append(("11:00", 606.9, 607.5, 606.6, 607.30))
    return out


class _K:
    def __init__(self, strike, side, d):
        self.strike, self.bid, self.ask, self.expiry = float(strike), 2.40, 2.44, d.isoformat()
        self.mark, self.delta, self.option_type = 2.42, (0.5 if side == "C" else -0.5), side
        self.iv, self.theta, self.gamma = 0.2, -0.3, 0.05
        self.symbol = f"QQQ   {d.strftime('%y%m%d')}{side}{int(strike * 1000):08d}"
        self.streamer_symbol = self.symbol


class _Chain:
    def __init__(self, d):
        self.expiry = d.isoformat()
        self.calls = [_K(s, "C", d) for s in range(600, 615)]
        self.puts = [_K(s, "P", d) for s in range(600, 615)]
        self.spot = self.spot_price = 607.3
        self.atm_iv = 0.2


def main():
    print("check_forming_bar_withheld")
    try:
        import pandas as pd
        import config
        import utils.time_utils as TU
        from utils import box_flags as BF
        from strategy import park_plan as PP
        from strategy.park import Park
        from strategy import runaway_plan as RP
        from analysis import orb_engine as OE
        from derived import character_engine as CE
        from data.derived_store import DerivedStore
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    for _h in logging.getLogger().handlers:
        if isinstance(_h, logging.StreamHandler) and not isinstance(_h, logging.FileHandler):
            _h.setLevel(logging.CRITICAL + 1)
    BF.reset()
    BF._EFFECTIVE["flags"] = BF.load("QQQ", path=os.path.join(_TD, "no_flags_file"))    # defaults (r160 pin)
    real_now_et = TU.now_et

    def pin(dt):
        TU.now_et = lambda: dt

    def unpin():
        TU.now_et = real_now_et

    has_x1 = hasattr(PP, "stop_close_read") and hasattr(PP, "STOP_ATR_BARS")

    # ── F1 PARK prepare (r245 CONT), the forming bar absent / present ──────────────────────────────────────────────
    D1, P1 = date(2026, 11, 20), date(2026, 11, 19)
    morning = [b for b in park_morning() if b[0] <= "10:30"] + [
        ("10:31", 607.2, 607.7, 607.0, 607.65),        # a new-high close: resets
        ("10:32", 607.6, 607.6, 607.2, 607.4),         # rest
        ("10:33", 607.4, 607.5, 607.1, 607.3),         # rest
        ("10:34", 607.3, 608.2, 607.5, 608.0)]         # closes above the high 607.70 after two rests: THE TRIGGER
    partner = [(_hm(570 + i), 7000.0, 7001.0, 6999.0, 7000.0 + i * 0.5) for i in range(61)]

    def park_read(dt, forming, upto="10:34"):
        feed_write("QQQ", D1, [b for b in morning if b[0] <= upto], prev=(P1, 598.0))
        feed_write("SPX", D1, partner, prev=(P1, 7000.0))
        if forming:
            feed_write("QQQ", D1, [(forming,) + WILD], clear=False)
        pin(dt)
        try:
            prep = Park().prepare(price_now=607.3, now_et=dt.strftime("%H:%M:%S"), chain=_Chain(D1),
                                  prior_close=598.0, day=D1, symbol="QQQ")
        finally:
            unpin()
        return {"ready": prep.ready, "direction": prep.direction, "side": prep.side,
                "move": round(prep.move_pct, 9) if prep.move_pct is not None else None,
                "gap": prep.gap, "spot": prep.spot, "conditions": prep.conditions, "unmet": prep.unmet,
                "strike": getattr(prep.contract, "strike", None), "premium": prep.premium,
                "trigger": getattr(prep, "trigger", None), "contracts": getattr(prep, "contracts", None)}

    base = park_read(datetime(2026, 11, 20, 10, 35, 5, tzinfo=ET), False)
    base0 = park_read(datetime(2026, 11, 20, 10, 34, 5, tzinfo=ET), False, upto="10:33")
    diffs = []
    for off in OFFSETS:
        dt = datetime(2026, 11, 20, 10, 35, tzinfo=ET) + timedelta(seconds=off)
        ref = park_read(dt, None)                      # the same clock without the forming bar (late_s moves)
        got = park_read(dt, "10:35")
        if not ref["ready"] or dg(got) != dg(ref):
            diffs.append(f"10:35+{off}s: {got} vs {ref}")
        dt0 = datetime(2026, 11, 20, 10, 34, tzinfo=ET) + timedelta(seconds=off)
        for forming in (None, "10:34"):
            got = park_read(dt0, forming, upto="10:33")
            if dg(got) != dg(base0):
                diffs.append(f"10:34+{off}s forming={forming}: {got} vs {base0}")
    check("F1 PARK (CONT) prepare reads the same with the forming bar absent or present (3 clocks): READY on the 10:34 "
          "trigger at 10:35, never on a forming 10:34",
          (base["ready"] and base["direction"] == "long" and base["trigger"] == "10:34" and base["strike"] == 608.0
           and not base0["ready"] and not diffs),
          f"ready={base['ready']} dir={base['direction']} trig={base['trigger']} strike={base['strike']} "
          f"unmet={base['unmet']} ready0={base0['ready']}; " + "; ".join(diffs[:2]))

    # ── F2 PARK's bar schedule closes before the window opens ──────────────────────────────────────────────────────
    w0 = tuple(config.ENTRY_WINDOWS["PARK"][0])
    reads = {"PARK_SIGNAL_BAR_ET": tuple(config.PARK_SIGNAL_BAR_ET),
             "PARK_GAP_W_ET end": tuple(config.PARK_GAP_W_ET[1])}
    late = [f"{k} {v[0]:02d}:{v[1]:02d} closes {_hm(v[0] * 60 + v[1] + 1)} > window {w0[0]:02d}:{w0[1]:02d}"
            for k, v in reads.items() if v[0] * 60 + v[1] + 1 > w0[0] * 60 + w0[1]]
    check("F2 every fixed 1m bar PARK (CONT) decides on has closed when its entry window opens (the rest-break reads "
          "only closed bars: F1)", not late, "; ".join(late))

    # ── F3 PARK X1 stop: the completed close, never the forming minute ─────────────────────────────────────────────
    if has_x1:
        feed_write("QQQ", D1, morning + [(_hm(661 + i), 607.0, 607.2, 606.8, 607.0 + i / 100) for i in range(19)],
                   prev=(P1, 598.0))
        want = ("11:19", round(607.0 + 18 / 100, 10))
        bad = []
        for forming in (False, True):
            if forming:
                feed_write("QQQ", D1, [("11:20",) + WILD], clear=False)
            else:
                feed_delete("QQQ", D1, "11:20")
            for off in OFFSETS:
                r = PP.stop_close_read("QQQ", datetime(2026, 11, 20, 11, 20, tzinfo=ET) + timedelta(seconds=off))
                if not (isinstance(r, tuple) and r[0] == want[0] and abs(r[1] - want[1]) < 1e-9):
                    bad.append(f"+{off}s forming={forming}: {r}")
        check("F3 PARK X1 stop_close_read returns the 11:19 completed close, never the forming 11:20 (3 clocks)",
              not bad, "; ".join(bad[:3]))
    else:
        note("F3 not applicable: this tree has no PARK X1 stop (strategy/park_plan.stop_close_read arrives at r166)")

    # ── F4 / F5 RUNAWAY ────────────────────────────────────────────────────────────────────────────────────────────
    DR = date(2026, 11, 24)

    class _Orb:
        state = "OPEN_LONG"
        break_direction = "long"
        invalidation_reason = ""
        orb_high, orb_low, target_50pct = 600.0, 598.0, 601.0
        fifty_accepted = True
        bars_since_break = 6

    def rframe(closes, start_min, forming=None):
        """1m frame (ET-aware index) of `closes` from start_min after midnight; `forming` = (o, h, l, c) appended."""
        rows, idx = [], []
        for i, c in enumerate(closes):
            o = closes[i - 1] if i else c - 0.05
            rows.append((o, max(o, c) + 0.06, min(o, c) - 0.06, c, 5000.0))
            idx.append(datetime(DR.year, DR.month, DR.day, tzinfo=ET) + timedelta(minutes=start_min + i))
        if forming is not None:
            rows.append(tuple(forming) + (40.0,))
            idx.append(idx[-1] + timedelta(minutes=1))
        return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=pd.DatetimeIndex(idx))

    # 09:30..10:10 closed: inside the range, a break at 09:54, the 50 crossed at 10:04, the 10:10 close 601.50
    closes = [599.0 + 0.02 * (i % 5) for i in range(24)] + [600.2, 600.4, 600.6, 600.7, 600.8, 600.9, 600.95, 600.98,
                                                            600.99, 600.99, 601.1, 601.2, 601.3, 601.35, 601.4, 601.45,
                                                            601.5]
    assert len(closes) == 41
    forming_bar = (601.5, 603.9, 598.2, 600.40)     # back below the 50 with a wild range, still forming at 10:11

    def runaway_read(dt, with_forming):
        df = rframe(closes, 570, forming_bar if with_forming else None)
        pin(dt)
        try:
            prep = RP.RunawayPlan().prepare(orb=_Orb(), atr_pct=0.12, price_now=601.6, now_et=dt.strftime("%H:%M"),
                                            chain=None, df_1m=df, participation=0.5)
        finally:
            unpin()
        return {"strength": prep.strength, "pace": prep.pace, "acceptance": prep.acceptance,
                "revalidation": getattr(prep, "revalidation", None), "starved": list(prep.starved)}

    rbase = runaway_read(datetime(2026, 11, 24, 10, 11, 5, tzinfo=ET), False)
    rdiff = []
    for off in OFFSETS:
        dt = datetime(2026, 11, 24, 10, 11, tzinfo=ET) + timedelta(seconds=off)
        for wf in (False, True):
            got = runaway_read(dt, wf)
            if dg(got) != dg(rbase):
                rdiff.append(f"+{off}s forming={wf}: {got}")
    check("F4 Runaway holds on the last CLOSED close and measures the same strength, forming 10:11 absent or present",
          rbase["strength"] is not None and rbase["starved"] == ["chain"] and not rdiff,
          f"base={rbase}; " + "; ".join(rdiff[:2]))

    # F5: an exit at 10:00; 10:01..10:09 lost (below the 50); the 10:10 close back beyond (pair 1); forming 10:11 beyond
    rc = [600.2 + 0.01 * i for i in range(30)] + [601.3] + [600.6, 600.7, 600.5, 600.8, 600.6, 600.7, 600.5, 600.9,
                                                            600.8, 601.2]
    assert len(rc) == 41
    last_exit = datetime(2026, 11, 24, 10, 0, 30, tzinfo=ET).timestamp()
    rv_bad = []
    for off in OFFSETS:
        dt = datetime(2026, 11, 24, 10, 11, tzinfo=ET) + timedelta(seconds=off)
        for wf in (False, True):
            df = rframe(rc, 570, (601.2, 601.9, 601.1, 601.8) if wf else None)
            pin(dt)
            try:
                why = RP.RunawayPlan()._revalidate(("k",), 601.0, "long", df, last=last_exit, now=dt.strftime("%H:%M"))
            finally:
                unpin()
            if "pending the hold" not in why:
                rv_bad.append(f"+{off}s forming={wf}: {why!r}")
    check("F5 Runaway re-validation: a forming bar beyond the 50 never completes the two-close pair (3 clocks)",
          not rv_bad, "; ".join(rv_bad[:3]))

    # ── F6 ORB engine latches ──────────────────────────────────────────────────────────────────────────────────────
    lbad = []
    for off in OFFSETS:
        for case in ("fifty", "break"):
            e = OE.ORBEngine()
            d = OE.ORBData()
            d.orb_high, d.orb_low = 600.0, 598.0
            d.orb_width = 2.0
            if case == "fifty":
                d.state, d.break_direction, d.target_50pct = OE.ORBState.ARMED_LONG, "long", 601.0
                fr = rframe([600.5, 600.8], 600, (600.8, 602.5, 600.7, 602.2))
            else:
                d.state = OE.ORBState.WAITING_FOR_BREAK
                fr = rframe([599.2, 599.6], 600, (599.6, 600.9, 599.5, 600.7))
            e._data = d
            e._asof = datetime(2026, 11, 24, 10, 2, tzinfo=ET) + timedelta(seconds=off)
            try:
                e._update_break_latches(fr)
            finally:
                e._asof = None
            dd = e._data
            if dd.fifty_pending or dd.fifty_accepted or (case == "break" and getattr(e, "_broke_high", False)):
                lbad.append(f"+{off}s {case}: pending={dd.fifty_pending} accepted={dd.fifty_accepted} "
                            f"broke_high={getattr(e, '_broke_high', None)}")
    check("F6 the ORB engine's 50 / break latches never read the forming bar (3 clocks)", not lbad, "; ".join(lbad[:3]))

    # ── F7 OTV4 r85 step change in vol ─────────────────────────────────────────────────────────────────────────────
    clock = {"t": datetime(2026, 11, 24, 9, 35, tzinfo=ET).timestamp()}

    class _T:
        @staticmethod
        def time():
            return clock["t"]
    real_time = CE.time
    CE.time = _T
    vr = []
    try:
        st = DerivedStore(path=os.path.join(_TD, "char.db"))
        eng = CE.CharacterEngine(store=st, symbol="QQQ")
        eng._hydrated = True
        df5 = pd.DataFrame({"close": [600.0 + (i % 3) * 0.1 for i in range(60)]})
        step_at = clock["t"] + 3 * 3600
        while clock["t"] < step_at + 15 * 60:
            cc = 0.15 if clock["t"] < step_at else 0.45
            eng.derive({"realised_vol_cc": cc, "realised_vol_parkinson": cc, "df_5m": df5, "price": 600.0})
            clock["t"] += 15.0
        vr = [(ts - step_at, v) for ts, v in st.conn.execute(
            "SELECT ts_epoch, vol_ratio FROM character_axis_sample WHERE symbol='QQQ' ORDER BY ts_epoch")]
    finally:
        CE.time = real_time
    after = [(round(dt_), v) for dt_, v in vr if dt_ >= 0]
    ok7 = (len(after) >= 2 and after[0][1] is not None and after[0][1] >= 2.5
           and all(v is not None and v >= 2.5 for t_, v in after if t_ <= 600))
    check("F7 a tripling of realised vol reads vol_ratio >= 2.5 at the first sample after it and 10 minutes on",
          ok7, f"samples after the step (s, ratio): {after[:4]}")

    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
