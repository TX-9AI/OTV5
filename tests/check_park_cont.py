#!/usr/bin/env python3
"""
tests/check_park_cont.py  v5.0
v5.0  2026-12-30  OTV5 r245 (PARK.11 CONT) — new (QQQ live and the box's risk per the operator's 2026-12-30 decision). The operator, 2026-12-30: "change the spec on the park trade ... make it
      live on SPX. It will paper trade the other symbols ... stick with the one contract maximum on SPX ... then make live
      on SPX cash allowed." PARK's entry and exit are the operator's CONT rules (strategy/park v5.7, strategy/park_plan
      v5.16, execution/exit_engine v5.51 _evaluate_park, main v5.72 _apply_park_cont_size, config v5.36, data/candle_feed
      v5.17, tools/manifold_health v5.2, deploy/box_flags/SPX). Every rule is one check, driven through the real plan on
      a fixture feed store (the box's symbol and its partner, closed 1m bars only):
  C1  THE MOVE: (10:30 close - 09:30 open) / 09:30 open +0.20% -> a CALL is sought (and with the threshold set to the
      fixture's own float move, an EQUAL move still qualifies: >=, not >); +0.19% refused at
      first_hour_move; -0.20% -> a PUT is sought
  C2  THE GAP FILTER: W = the 09:30-09:44 high - low; a gap up >= 0.25 W refuses a put (gap_filter), a gap up just under
      0.25 W does not; a gap down >= 0.25 W refuses a call; a gap up >= 0.25 W does not refuse a call; W from fewer than
      10 bars is NO PLAN (no trade)
  C3  THE PARTNER: QQQ's partner is SPX and SPX's is QQQ (an equity's QQQ); the partner +0.25% agrees; +0.10% and
      -0.30% are refused at partner_agrees; NO partner bars on the box = NO PLAN, never ready, one WARNING a day naming it
  C4  THE REST-BREAK: a new-high close at 10:31 resets (and a later new high without 2 rests resets the count again:
      new, rest, new, rest, new never triggers); two rests (10:32, 10:33) then 10:34 closing above the high since
      10:30 triggers; a new high after only ONE rest does not; the forming bar is never read (10:34:30 holds, 10:35:05
      fires); a put mirrors on the low
  C5  THE 12:30 CUTOFF: a trigger on the 12:29 bar fires at 12:30:10; the same shape one bar later (12:30) never
      triggers and 12:31 refuses at rest_break
  C6  THE 3-MINUTE LATE SKIP: the 10:34 trigger closes 10:35:00; 10:38:00 (180 s) fires, 10:38:01 refuses at not_late
  C7  QQQ BAND AND SIZE ON THE BOX'S OWN RISK (config.RISK_PER_TRADE_USD = OT_RISK_USD; the operator 2026-12-30
      replaced the spec's fixed $500): at $1,050 ask 1.62 -> 6 (round(1050 / 162)); 1.40 -> 8 (7.5 rounds up); 0.50 ->
      21; 5.00 -> 2; at $200 ask 5.00 -> 1 (at least 1); 0.45 and 5.10 refused at contract; the signal carries
      park_contracts and main._apply_park_cont_size books it
  C8  SPX EXACTLY 1, NO BAND: ask 31.40 fires with 1 contract; the plan's own count is 1 on SPX at $1,050 / 1.62 (6 on
      QQQ); main._apply_park_cont_size books 1 when the sizer said 7
      and the signal said 4 (hard cap); _execute_entry_signal calls it after _apply_box_count and before the allowed
      check
  C9  ATM: QQQ the strike nearest the trigger close rounded to the dollar (702.50 -> 702, 702.60 -> 703); SPX the nearest
      LISTED strike (7012.4 -> 7010 on a 5-point chain)
  C10 THE 15:45 EXIT ONLY: _evaluate_park holds at 15:44 with the mark at 10% of entry (no stop), at 3x entry (no lock /
      target), |delta| 0.05 at 12:00 (no delta floor), a row with park_stop_level and the underlying through it (no X1);
      15:45 exits park_close_15:45_ET
  C11 SPX AND QQQ LIVE: deploy/box_flags/SPX has no `park` line (on: route LIVE on the live box) and keeps
      park_contracts = 1; deploy/box_flags/QQQ has no `park` line either (the operator 2026-12-30: QQQ PARK goes live;
      route LIVE, not walled); Runaway stays on on both; an equity box (CVX) stays park = paper_only
  C12 THE WINDOW AND THE DAY: ENTRY_WINDOWS["PARK"] = 10:31-12:34 (dormant at 10:30 and 12:34); one try per session
      (position_manager admission); PARK is not a half-day setup (time_utils.HALF_DAY_ENTRY_SETUPS)
  C13 THE PARTNER FEED: candle_feed._park_partner_symbol SPX -> QQQ, QQQ -> SPX, NVDA -> QQQ; the equity refill's
      _park_pair_symbol is still "" on an index box; manifold_health._box_pair names the same partner
  C14 THE OLD READS ARE RETIRED: a READY CONT fire never calls commitment_read, c8_read, stop_fire_read, watch_tape or
      the park_shadow stash, and its signal carries no park_stop_level
  C15 THE RULE-SET TAG (the coordinator, 2026-12-30: history must never pool old PARK with CONT): a CONT PARK entry
      booked through EntryEngine._book_fill writes trades.notes beginning "park_rules=CONT" (strategy stays "PARK");
      every PARK plan tick carries the note "park_rules=CONT" and the plan check park_rules with that note (written
      with the row's check notes). A row without it is the old rules
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas).
"""
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_park_cont_")
for k, v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"), ("OT_LOG_FILE", "bot.log"),
             ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf")):
    os.environ[k] = os.path.join(_TD, v)
os.environ["OT_DECAY_STOP"] = "0"
FEED = os.environ["OT_FEED_DB"]
ET = ZoneInfo("America/New_York")
DAY, PREV = date(2026, 12, 16), date(2026, 12, 15)
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def bars(o930, move_pct, gap, w=2.0, post=(), w_bars=15, first=None):
    """{(h, m): (o, h, l, c)} for one symbol's day: the 09:30 bar opens at o930; 09:30-09:44 span exactly W (unless
    w_bars < 15: only that many of them exist); 09:45-10:29 flat; 10:30 closes at o930 x (1 + move); `post` is a list of
    (high, low, close) from 10:31 on, one a minute. Returns (bars, prior close)."""
    c1030 = round(o930 * (1 + move_pct / 100.0), 4)
    out = {}
    for i in range(15):
        if i >= w_bars:
            continue
        hi, lo = (o930 + w / 2, o930 - w / 2) if i == 0 else (o930 + 0.1, o930 - 0.1)
        out[(9, 30 + i)] = (o930, hi, lo, o930)
    for m in range(45, 90):
        h, mm = 9 + (m // 60), m % 60
        out[(h, mm)] = (o930, o930 + 0.05, o930 - 0.05, o930 + (c1030 - o930) * (m - 45) / 45.0)
    out[(10, 30)] = (c1030, c1030 + 0.05, c1030 - 0.05, c1030)
    for i, (h, l, c) in enumerate(post):
        m = 10 * 60 + 31 + i
        out[(m // 60, m % 60)] = (c, h, l, c)
    return out, o930 - gap


def feed(sym, b, prior, partner=None, pb=None, pprior=None):
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, "
              "open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    rows = []
    for s, bb, pc in ((sym, b, prior), (partner, pb, pprior)):
        if not s or bb is None:
            continue
        rows += [(s, "1m", _ms(DAY, h, m), o, hi, lo, cl, 100) for (h, m), (o, hi, lo, cl) in bb.items()]
        rows.append((s, "1m", _ms(PREV, 15, 59), pc, pc, pc, pc, 100))
    c.executemany("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()


class K:
    def __init__(self, strike, bid, ask, side):
        self.strike, self.bid, self.ask, self.delta = strike, bid, ask, 0.5 if side == "C" else -0.5
        self.mark, self.expiry, self.streamer_symbol = (bid + ask) / 2, DAY.isoformat(), f".X{side}{strike:g}"
        self.option_type = side


class Chain:
    def __init__(self, center, step=1.0, bid=1.58, ask=1.62, n=8):
        ks = [center + step * (i - n // 2) for i in range(n + 1)]
        self.calls = [K(s, bid, ask, "C") for s in ks]
        self.puts = [K(s, bid, ask, "P") for s in ks]
        self.expiry = DAY.isoformat()


UP = [(702.2, 702.0, 702.15), (702.1, 701.9, 702.0), (702.1, 701.95, 702.05), (702.6, 702.1, 702.5)]
# 10:30 bar: c1030 = 701.4 (o930 700, +0.20%), high 701.45. 10:31 closes 702.15 > 701.45: a new high with 0 rests (reset).
# 10:32 / 10:33 close at or below the high 702.2: rests. 10:34 closes 702.5 > 702.2 with 2 rests: THE TRIGGER.


def main():
    print("check_park_cont")
    try:
        import pandas  # noqa: F401
        import config
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
        return 2
    try:
        from strategy.park import Park
        from strategy import park_plan as PP
        for n in ("partner_of", "gap_filter", "rest_break", "late_seconds", "cont_contracts", "in_band", "pick_atm"):
            getattr(PP, n)
    except Exception as exc:                                    # noqa: BLE001
        check("C0 the CONT plan exists (strategy/park_plan partner_of / gap_filter / rest_break / ...)", False,
              f"{type(exc).__name__}: {exc}")
        print("\nRED — 1 of 1 failed: C0")
        return 1
    P = Park()

    def prep(sym, now, chain=None, center=702.0, step=1.0):
        return P.prepare(price_now=center, now_et=now, chain=chain or Chain(center, step), day=DAY, symbol=sym)

    def ask(sym, now, chain=None, center=702.0, step=1.0):
        return P.generate_signal(price_now=center, now_et=now, chain=chain or Chain(center, step), day=DAY, symbol=sym)

    SPXB = bars(7000.0, 0.30, 0.0, w=10.0)

    def qqq(move=0.20, gap=0.0, w=2.0, post=UP, pmove=0.25, partner=True, w_bars=15):
        b, pc = bars(700.0, move, gap, w=w, post=post, w_bars=w_bars)
        pb, ppc = bars(7000.0, pmove, 0.0, w=10.0)
        feed("QQQ", b, pc, "SPX" if partner else None, pb if partner else None, ppc)

    # ── C1 the move ──
    qqq(move=0.20)
    s1 = ask("QQQ", "10:35:05")
    # THE EDGE: the threshold set to the fixture's own float move, so ">= 0.20" and "> 0.20" differ (equal moves)
    _mv = (round(700.0 * 1.002, 4) / 700.0 - 1.0) * 100.0
    _m0 = config.PARK_MOVE_PCT
    try:
        config.PARK_MOVE_PCT = _mv
        s1e = ask("QQQ", "10:35:05")
    finally:
        config.PARK_MOVE_PCT = _m0
    qqq(move=0.19)
    p1b = prep("QQQ", "10:35:05")
    DN = [(697.7, 697.5, 697.55), (697.8, 697.6, 697.7), (697.75, 697.62, 697.65), (697.5, 697.0, 697.1)]
    qqq(move=-0.20, post=DN, pmove=-0.25)
    s1c = ask("QQQ", "10:35:05")
    check("C1 the move: +0.20% exactly -> a CALL; +0.19% refused at first_hour_move; -0.20% -> a PUT",
          s1 is not None and s1.option_side == "call" and s1e is not None and not p1b.ready
          and p1b.unmet == ["first_hour_move"]
          and s1c is not None and s1c.option_side == "put",
          f"s1={s1 and s1.option_side} p1b={p1b.unmet} s1c={s1c and s1c.option_side}")

    # ── C2 the gap filter (W = 2.0: 0.25 W = 0.50) ──
    qqq(move=-0.20, post=DN, pmove=-0.25, gap=0.50)
    p2a = prep("QQQ", "10:35:05")
    qqq(move=-0.20, post=DN, pmove=-0.25, gap=0.49)
    p2b = prep("QQQ", "10:35:05")
    qqq(move=0.20, gap=-0.50)
    p2c = prep("QQQ", "10:35:05")
    qqq(move=0.20, gap=0.80)
    p2d = prep("QQQ", "10:35:05")
    qqq(move=0.20, w_bars=9)
    p2e = prep("QQQ", "10:35:05")
    check("C2 the gap filter: a put on a gap up of 0.25 W refused, 0.245 W passes; a call on a gap down of 0.25 W "
          "refused; a call on a big gap up passes; W from 9 bars = NO PLAN",
          (not p2a.ready and p2a.unmet == ["gap_filter"] and p2b.ready and not p2c.ready
           and p2c.unmet == ["gap_filter"] and p2d.ready and not p2e.ready and not p2e.unmet
           and P._plan.planner is not None),
          f"a={p2a.unmet} b={p2b.ready} c={p2c.unmet} d={p2d.ready} e={p2e.ready}/{p2e.unmet}")

    # ── C3 the partner ──
    lg = logging.getLogger("strategy.park_plan")
    seen = []

    class _H(logging.Handler):
        def emit(self, r):
            seen.append(r.getMessage())
    h = _H()
    lg.addHandler(h)
    try:
        qqq(pmove=0.25)
        p3a = prep("QQQ", "10:35:05")
        qqq(pmove=0.10)
        p3b = prep("QQQ", "10:35:05")
        qqq(pmove=-0.30)
        p3c = prep("QQQ", "10:35:05")
        qqq(partner=False)
        p3d = prep("QQQ", "10:35:05")
        s3d = ask("QQQ", "10:35:20")
    finally:
        lg.removeHandler(h)
    warn = [x for x in seen if "partner SPX" in x and "never guessed" in x]
    check("C3 the partner: QQQ<->SPX, NVDA->QQQ; +0.25% agrees; +0.10% / -0.30% refused at partner_agrees; no "
          "partner bars = NO PLAN, no signal, ONE warning naming SPX",
          (PP.partner_of("QQQ") == "SPX" and PP.partner_of("spx") == "QQQ" and PP.partner_of("NVDA") == "QQQ"
           and p3a.ready and p3b.unmet == ["partner_agrees"] and p3c.unmet == ["partner_agrees"]
           and not p3d.ready and not p3d.unmet and s3d is None and len(warn) == 1),
          f"a={p3a.ready} b={p3b.unmet} c={p3c.unmet} d={p3d.ready}/{p3d.unmet} s={s3d} warn={warn}")

    # ── C4 the rest-break ──
    qqq()
    p4a = prep("QQQ", "10:34:30")        # the 10:34 bar is forming: not read
    s4b = ask("QQQ", "10:35:05")
    ONE = [(702.2, 702.0, 702.15), (702.1, 701.9, 702.0), (702.6, 702.1, 702.5)]   # 1 rest, then a new high: no trigger
    qqq(post=ONE)
    p4c = prep("QQQ", "10:34:05")
    # the new high at 10:33 RESETS the count: rest (10:34), new high (10:35) is one rest only - no trigger by 10:36
    RST = ONE + [(702.5, 702.3, 702.4), (702.9, 702.5, 702.8)]
    qqq(post=RST)
    p4d = prep("QQQ", "10:36:05")
    r4 = PP.rest_break({"10:30": (1, 10.0, 9.0, 9.5), "10:31": (9.5, 9.9, 8.8, 9.0), "10:32": (9, 9.5, 8.9, 9.2),
                        "10:33": (9, 9.0, 8.5, 8.6)}, "short", (10, 33))
    check("C4 the rest-break: two rests then a close above the high triggers 10:34 (fires 10:35:05, held while the "
          "10:34 bar forms); one rest then a new high does not; a put mirrors on the low",
          (not p4a.ready and s4b is not None and getattr(P._plan, "planner", None) is not None and not p4c.ready
           and not p4d.ready and not p4d.unmet
           and r4.get("trigger") == "10:33" and r4.get("close") == 8.6),
          f"a={p4a.ready} b={s4b is not None} c={p4c.ready}/{p4c.unmet} d={p4d.ready}/{p4d.unmet} r4={r4}")

    # ── C5 the 12:30 cutoff ──
    def late_post(n_flat, trig):
        p = [(702.2, 702.0, 702.15)] + [(702.1, 701.9, 702.0)] * n_flat
        return p + [(702.6, 702.1, 702.5)] if trig else p
    n29 = (12 * 60 + 29) - (10 * 60 + 32)                      # bars 10:32 .. 12:28 rest, 12:29 triggers
    qqq(post=late_post(n29, True))
    s5a = ask("QQQ", "12:30:10")
    qqq(post=late_post(n29 + 1, True))                         # the trigger close lands on the 12:30 bar
    p5b = prep("QQQ", "12:31:05")
    check("C5 the cutoff: a 12:29 trigger fires at 12:30:10; one bar later (12:30) never triggers - 12:31 refuses at "
          "rest_break",
          s5a is not None and not p5b.ready and p5b.unmet == ["rest_break"], f"a={s5a is not None} b={p5b.unmet}")

    # ── C6 the late skip ──
    qqq()
    s6a = ask("QQQ", "10:38:00")
    p6b = prep("QQQ", "10:38:01")
    check("C6 the late skip: the 10:34 trigger closed 10:35:00; 10:38:00 (180 s) fires, 10:38:01 refuses at not_late",
          s6a is not None and not p6b.ready and p6b.unmet == ["not_late"], f"a={s6a is not None} b={p6b.unmet}")

    # ── C7 QQQ band + size ──
    import main as M
    from risk.risk_manager import SizingResult
    qqq()
    sz = {}
    _risk0 = config.RISK_PER_TRADE_USD
    try:
        config.RISK_PER_TRADE_USD = 1050.0
        for a in (1.62, 1.40, 0.50, 5.00, 0.45, 5.10):
            pr = prep("QQQ", "10:35:05", chain=Chain(702.0, bid=round(a - 0.04, 2), ask=a))
            sz[a] = pr.contracts if pr.ready else ("refused", tuple(pr.unmet))
        s7 = ask("QQQ", "10:35:05")
        z7 = M._apply_park_cont_size(s7, SizingResult(contracts=9, allowed=True), log=False) if s7 is not None else None
        config.RISK_PER_TRADE_USD = 200.0
        lo7 = PP.cont_contracts("QQQ", 5.00)
    finally:
        config.RISK_PER_TRADE_USD = _risk0
    check("C7 QQQ on the box's risk: $1,050 -> 1.62: 6, 1.40: 8, 0.50: 21, 5.00: 2; $200 @ 5.00 -> 1; 0.45 / 5.10 "
          "refused at contract; main books the plan's 6",
          (sz == {1.62: 6, 1.40: 8, 0.50: 21, 5.00: 2, 0.45: ("refused", ("contract",)),
                  5.10: ("refused", ("contract",))} and lo7 == 1
           and s7 is not None and getattr(s7, "park_contracts", None) == 6 and z7 is not None
           and z7.allowed and z7.contracts == 6),
          f"sz={sz} sig={getattr(s7, 'park_contracts', None)} z={z7 and (z7.allowed, z7.contracts)}")

    # ── C8 SPX exactly 1, no band ── (SPX partner QQQ)
    # SPX 10:30 closes 7014.00 (+0.20%), high 7014.05; 10:31 a new high (reset), 10:32 / 10:33 rest, 10:34 closes 7016.40
    SPXUP = [(7015.0, 7014.0, 7014.8), (7014.9, 7014.2, 7014.5), (7014.8, 7014.3, 7014.6), (7016.6, 7015.0, 7016.4)]
    b, pc = bars(7000.0, 0.15, 0.0, w=10.0, post=SPXUP)
    qb, qpc = bars(700.0, 0.25, 0.0)
    feed("SPX", b, pc, "QQQ", qb, qpc)
    p8x = prep("SPX", "10:35:05", chain=Chain(7010.0, step=5.0, bid=31.0, ask=31.4), center=7010.0)
    b, pc = bars(7000.0, 0.20, 0.0, w=10.0, post=SPXUP)
    feed("SPX", b, pc, "QQQ", qb, qpc)
    _cfg_inst = config.INSTRUMENT
    s8 = ask("SPX", "10:35:05", chain=Chain(7010.0, step=5.0, bid=31.0, ask=31.4), center=7010.0)
    try:
        M.INSTRUMENT = "SPX"
        if s8 is not None:
            s8.park_contracts = 4
        z8 = M._apply_park_cont_size(s8, SizingResult(contracts=7, allowed=True), log=False) if s8 is not None else None
    finally:
        M.INSTRUMENT = _cfg_inst
    import ast as _ast
    _msrc = open(os.path.join(ROOT, "main.py")).read()
    _fn = next(x for x in _ast.parse(_msrc).body if isinstance(x, _ast.FunctionDef) and x.name == "_execute_entry_signal")
    _seg = _ast.get_source_segment(_msrc, _fn)
    _wired = ("sizing = _apply_park_cont_size(signal, sizing)" in _seg and "sizing = _apply_box_count(signal, sizing)" in _seg
              and _seg.index("sizing = _apply_box_count(signal, sizing)")
              < _seg.index("sizing = _apply_park_cont_size(signal, sizing)") < _seg.index("if not sizing.allowed:"))
    _r8 = config.RISK_PER_TRADE_USD
    try:
        config.RISK_PER_TRADE_USD = 1050.0
        n8 = (PP.cont_contracts("SPX", 1.62), PP.cont_contracts("QQQ", 1.62))
    finally:
        config.RISK_PER_TRADE_USD = _r8
    check("C8 SPX: +0.15% refused; ask 31.40 fires with exactly 1 contract (no band); main books 1 when the sizer "
          "said 7 and the signal 4; _execute_entry_signal applies it after the box count, before the allowed check",
          (not p8x.ready and s8 is not None and PP.one_contract("SPX") and z8 is not None and z8.allowed
           and z8.contracts == 1 and _wired and n8 == (1, 6)),
          f"p8x={p8x.unmet} s8={s8 is not None} z8={z8 and (z8.allowed, z8.contracts)} wired={_wired} n8={n8}")

    # ── C9 ATM ──
    check("C9 ATM: QQQ 702.50 -> 702, 702.60 -> 703 (nearest dollar); SPX 7012.4 -> 7010 (nearest listed, 5-pt); the "
          "C8 SPX signal's strike 7015 (trigger close 7016.40), the C1 QQQ call's strike 702",
          (PP.atm_target("QQQ", 702.5) == 702.0 and PP.atm_target("QQQ", 702.6) == 703.0
           and float(PP.pick_atm(Chain(7010.0, step=5.0).calls, PP.atm_target("SPX", 7012.4)).strike) == 7010.0
           and s8 is not None and float(s8.strike) == 7015.0 and s1 is not None and float(s1.strike) == 702.0),
          f"s8={s8 and s8.strike} s1={s1 and s1.strike}")

    # ── C10 the 15:45 exit only ──
    import execution.exit_engine as XE
    from execution.exit_engine import ExitEngine
    XE.is_hard_close_time = lambda: False
    _real_now = XE.now_et
    eng = ExitEngine(paper_trading=True)

    def ev(h, m, mark, **kw):
        XE.now_et = lambda: datetime(DAY.year, DAY.month, DAY.day, h, m, 5, tzinfo=ET)
        r = {"trade_id": "C10-%d%d" % (h, m), "strategy": "PARK", "symbol": "QQQ", "option_side": "call",
             "entry_premium": 2.00, "contracts": 3, "entry_time": datetime(DAY.year, DAY.month, DAY.day, 10, 35,
                                                                            tzinfo=ET).isoformat()}
        r.update(kw)
        return eng._evaluate_park(r, mark)
    try:
        e_a = ev(15, 44, 0.20)
        e_b = ev(15, 44, 6.00, max_premium_seen=6.5)
        e_c = ev(12, 0, 1.10, current_delta=0.05)
        b_stop, pcs = bars(700.0, 0.2, 0.0)
        feed("QQQ", b_stop, pcs)
        e_d = ev(14, 0, 1.50, park_stop_level=705.0)
        e_e = ev(15, 45, 2.10)
    finally:
        XE.now_et = _real_now
    check("C10 the exit: 15:44 holds at 10% of entry, at 3x entry, |delta| 0.05 at 12:00, with park_stop_level through "
          "the underlying; 15:45 exits park_close_15:45_ET",
          (not e_a.should_exit and not e_b.should_exit and not e_c.should_exit and not e_d.should_exit
           and e_e.should_exit and e_e.exit_reason == "park_close_15:45_ET"),
          f"{[(x.should_exit, x.exit_reason) for x in (e_a, e_b, e_c, e_d, e_e)]}")

    # ── C11 SPX live, QQQ walled ──
    from utils import box_flags as BF
    from execution import order_router as OR
    spx = BF.load("SPX", path=os.path.join(ROOT, "deploy", "box_flags", "SPX"))
    qf = BF.load("QQQ", path=os.path.join(ROOT, "deploy", "box_flags", "QQQ"))
    txt = open(os.path.join(ROOT, "deploy", "box_flags", "SPX")).read()
    has_park_line = any(l.split("#")[0].split("=")[0].strip() == "park" for l in txt.splitlines()
                        if l.strip() and not l.lstrip().startswith("#"))
    qtxt = open(os.path.join(ROOT, "deploy", "box_flags", "QQQ")).read()
    q_line = any(l.split("#")[0].split("=")[0].strip() == "park" for l in qtxt.splitlines()
                 if l.strip() and not l.lstrip().startswith("#"))
    cvx = BF.load("CVX", path=os.path.join(ROOT, "deploy", "box_flags", "CVX"))
    check("C11 SPX: no park line, park=on -> LIVE on the live box, park_contracts 1; QQQ: no park line, park=on -> "
          "LIVE (not walled); Runaway on on both; CVX stays paper_only",
          (not has_park_line and spx.value("park") == "on" and OR.route("PARK", False, flag=spx.value("park")) == "LIVE"
           and spx.count("PARK") == 1 and not q_line and qf.status == "ok" and qf.value("park") == "on"
           and OR.route("PARK", False, flag=qf.value("park")) == "LIVE" and qf.value("runaway") == "on"
           and spx.value("runaway") == "on" and cvx.value("park") == "paper_only"),
          f"line={has_park_line} spx={spx.value('park')} cnt={spx.count('PARK')} qqq={qf.value('park')}/{q_line} "
          f"cvx={cvx.value('park')}")

    # ── C12 window / day ──
    from execution import position_manager as PM
    from utils import time_utils as TU
    qqq()
    p12a, p12b = prep("QQQ", "10:30:30"), prep("QQQ", "12:34:00")
    rule = PM.ADMISSION.get("PARK") if hasattr(PM, "ADMISSION") else None
    if rule is None:
        rule = next((v for k, v in vars(PM).items() if isinstance(v, dict) and "PARK" in v
                     and hasattr(v.get("PARK"), "max_tries_per_session")), {}).get("PARK")
    check("C12 the window 10:31-12:34 (dormant 10:30:30 and 12:34:00); one try per session; not a half-day setup",
          (tuple(map(tuple, config.ENTRY_WINDOWS["PARK"])) == ((10, 31), (12, 34)) and not p12a.ready
           and not p12a.unmet and not p12b.ready and rule is not None and rule.max_tries_per_session == 1
           and "PARK" not in TU.HALF_DAY_ENTRY_SETUPS),
          f"win={config.ENTRY_WINDOWS['PARK']} rule={rule}")

    # ── C13 the partner feed ──
    import data.candle_feed as CF
    import tools.manifold_health as MH
    got = {}
    _inst = CF.INSTRUMENT
    try:
        for s in ("SPX", "QQQ", "NVDA"):
            CF.INSTRUMENT = s
            got[s] = (CF._park_partner_symbol(), CF._park_pair_symbol(), MH._box_pair(s))
    finally:
        CF.INSTRUMENT = _inst
    check("C13 the feed: SPX subscribes QQQ, QQQ subscribes SPX, NVDA QQQ; the equity refill stays off the index boxes; "
          "the manifold names the same partner",
          got == {"SPX": ("QQQ", "", "QQQ"), "QQQ": ("SPX", "", "SPX"), "NVDA": ("QQQ", "QQQ", "QQQ")}, f"{got}")

    # ── C14 the old reads are retired ──
    called = []
    saved = {}
    for n in ("commitment_read", "c8_read", "stop_fire_read", "watch_tape", "read_first_hour"):
        if hasattr(PP, n):
            saved[n] = getattr(PP, n)
            setattr(PP, n, (lambda _n: (lambda *a, **k: called.append(_n)))(n))
    from strategy import park_shadow as PS
    _nf, _nr = PS.note_fire, PS.note_refused
    PS.note_fire = lambda *a, **k: called.append("note_fire")
    PS.note_refused = lambda *a, **k: called.append("note_refused")
    try:
        qqq()
        s14 = ask("QQQ", "10:35:05")
        b14, pc14 = bars(700.0, 0.20, 0.0, post=UP)
        pb14, ppc14 = bars(7000.0, 0.25, 0.0, w=10.0)
        feed("NVDA", b14, pc14, "QQQ", bars(700.0, 0.25, 0.0)[0], 700.0)
        s14e = ask("NVDA", "10:35:05")
    finally:
        for n, f in saved.items():
            setattr(PP, n, f)
        PS.note_fire, PS.note_refused = _nf, _nr
    check("C14 retired: a QQQ and an equity CONT fire call none of commitment_read / c8_read / stop_fire_read / "
          "watch_tape / read_first_hour / the shadow stash; no park_stop_level on the signal",
          (s14 is not None and s14e is not None and not called and getattr(s14, "park_stop_level", None) is None),
          f"s14={s14 is not None} s14e={s14e is not None} called={called}")

    # ── C15 the rule-set tag ──
    ok15, d15 = False, ""
    try:
        import database.trade_logger as TL
        import execution.entry_engine as ENE
        tdb = os.path.join(_TD, "trades_c15.db")
        TL._trade_logger = TL.TradeLogger(db_path=tdb, paper_trading=True)
        qqq()
        s15 = ask("QQQ", "10:35:05")
        r15 = ENE.EntryEngine(paper_trading=True)._book_fill(s15, float(s15.entry_premium), "PAPER-C15", 3, 3)
        note = sqlite3.connect(tdb).execute("SELECT notes, strategy FROM trades WHERE trade_id=?",
                                            (r15["trade_id"],)).fetchone()
        ok15 = (PP.PARK_RULES_TAG == "park_rules=CONT" and note is not None and note[1] == "PARK"
                and str(note[0] or "").split(" | ")[0] == "park_rules=CONT")
        pr15 = prep("QQQ", "10:35:05")
        ok15 = (ok15 and "park_rules=CONT" in list(pr15.tick.notes)
                and (pr15.tick.check_notes or {}).get("park_rules") == "park_rules=CONT")
        d15 = f"row={note} plan_notes={list(pr15.tick.notes)[:2]}"
    except Exception as exc:                                    # noqa: BLE001
        d15 = f"{type(exc).__name__}: {exc}"
    check("C15 the rule set: a CONT PARK entry booked through _book_fill writes trades.notes 'park_rules=CONT' "
          "(strategy stays PARK); every PARK plan tick carries it (note + check park_rules)", ok15, d15)

    n, f = len(RAN), len(FAILED)
    print(("\nGREEN — %d of %d passed" % (n, n)) if not f else ("\nRED — %d of %d failed: %s" % (f, n, ", ".join(FAILED))))
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
