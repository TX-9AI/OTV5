#!/usr/bin/env python3
"""
tests/check_index_stop.py  v5.0
v5.0  2026-12-23  OTV5 r216b (LEAD.6) — NEW. AN INDEX STOP-CLASS CLOSE POSTS ONE MARKETABLE LIMIT ONE TICK UNDER THE
      FRESH BID, AND IS REPLACED IN PLACE WHEN THE BID MOVES; EVERY OTHER CLOSE KEEPS r216. The operator's decision
      variant of LEAD.5 (needs his yes: it reverses "never post below the bid" for index stops only). Part C (arrival fill
      model, 12-07..12-22, INDEX exits n 21): one tick under the bid +$8.33 / contract, 90% CI [+3.71, +13.19] vs the mark
      post; equities no gain. 12-22 SPX b730f5d4: 7.30 at 10:15:04.3 fills 7.30 on the next quote (+$80 vs the 6.50 fill).

  OFFLINE, on check_lead_exit's harness (the real ExitEngine, check_exit_replace's broker with replace_order, the fake
  clock, a scratch feed store with greeks and the underlying).
  IS1  the pure price: lead_matrix.stop_limit = snap_down(bid - 1 tick): SPX 7.40 / 7.60 -> 7.30, QQQ 1.25 / 1.27 -> 1.24,
       QQQ 0.01 / 0.02 -> 0.01 (never $0); None on an equity, a zero bid, a crossed book, a spread over
       STOP_MAX_SPREAD_TICKS (3)
  IS2  live, a QQQ runaway_floor_35 close on a falling 0.30 / 0.32 book: the FIRST order is 0.29 (one tick UNDER the bid,
       not clamped to it), LIMIT, one working close
  IS3  live, the bid falls: the stop is REPLACED in place at each new bid - 1 tick (0.26 at 1 s ...), never a second
       working close
  IS4  a walk exit (runaway_fizzle) on QQQ keeps r216: never under the bid
  IS5  an EQUITY stop (SOFI runaway_floor_35) keeps r216: never under the bid
  IS6  a QQQ stop on a wide book (0.30 / 0.40, 10 ticks) keeps r216: never under the bid
  IS7  a stale read (the contract's own quote 5 s old): no index stop price, no lead state left on the record
  IS8  paper posts the live price: _paper_post_price for a QQQ stop is 0.29
  IS9  the 12-22 SPX tape: the stop at 10:15:04.31 posts 7.30; on the ARRIVAL model the 10:15:05.66 quote (7.30 / 7.50)
       fills it at 7.30: +$80 against the actual 6.50, -$20 against the trigger mark 7.50
  IS10 not a knob; only a stop-class reason (lead_matrix.is_stop_reason: runaway_floor_, runaway_structure_, hard /
       level stops, delta floors; never fizzle / lock / trail / handoff / thesis / backstop / EOD) reaches
       _stop_close_px (in _exit_limit and the poll loop's re-read)
Red on r216 (ff1f28a): no lead_matrix.stop_limit / ExitEngine._stop_close_px.
Run:  python3 tests/check_index_stop.py   (needs the venv's tastytrade)
"""
import os
import re
import sys
from types import SimpleNamespace as N

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_lead_exit as LX
    from execution import lead_matrix as LM
    if not hasattr(LM, "stop_limit") or not hasattr(LX.XE.ExitEngine, "_stop_close_px"):
        raise ImportError("no lead_matrix.stop_limit / ExitEngine._stop_close_px")
except (SystemExit, ImportError) as exc:
    print(f"RED - NOT RUN: {exc}")
    sys.exit(1)
XR, H, XE, MO = LX.XR, LX.H, LX.XE, LX.MO
OCC, CLOCK = H.OCC, H.CLOCK
STOP = "runaway_floor_35 pnl=-42.0%"


def _ticks():
    import execution.tick_size as TS
    TS.cache_venue_rule("SPX", [N(threshold=3.0, value=0.05), N(threshold=None, value=0.10)])
    TS.cache_venue_rule("QQQ", [N(threshold=None, value=0.01)])
    TS.cache_venue_rule("SOFI", [N(threshold=None, value=0.01)])


def rec_for(sym):
    r = H.record()
    r["symbol"] = sym
    return r


def under_bid(b):
    """(t, price, bid at t) of every order priced under the book's bid at its post"""
    out = []
    for t, p in zip(XR.order_times(b), XR.prices(b)):
        q = CLOCK.market.quote(t)
        if p < q[0] - 1e-9:
            out.append((t, p, q[0]))
    return out


def is1():
    _ticks()
    sl = LM.stop_limit
    got = {"spx": sl(N(bid=7.40, ask=7.60), "SPX")[0], "spxw": sl(N(bid=7.40, ask=7.60), "SPXW")[0],
           "qqq": sl(N(bid=1.25, ask=1.27), "QQQ")[0], "penny": sl(N(bid=0.01, ask=0.02), "QQQ")[0],
           "equity": sl(N(bid=1.25, ask=1.27), "SOFI")[0], "zero": sl(N(bid=0.0, ask=0.05), "QQQ")[0],
           "crossed": sl(N(bid=1.30, ask=1.25), "QQQ")[0], "wide": sl(N(bid=1.20, ask=1.24), "QQQ")[0],
           "three": sl(N(bid=1.20, ask=1.23), "QQQ")[0]}
    want = {"spx": 7.30, "spxw": 7.30, "qqq": 1.24, "penny": 0.01, "equity": None, "zero": None, "crossed": None,
            "wide": None, "three": 1.19}
    check("IS1 stop_limit = snap_down(bid - 1 tick) on SPX / SPXW / QQQ, never $0; None on an equity, a zero bid, a "
          "crossed book, a spread over 3 ticks (3 ticks still posts)", got == want, got)


FALL = LX.FALL


def is2_3():
    _ticks()
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    LX.lead_pass(b, rec_for("QQQ"), STOP, FALL, LX.rising)
    pr = XR.prices(b)
    check("IS2 a QQQ runaway_floor_35 close: the FIRST order is 0.29 - one tick UNDER the 0.30 bid (not clamped), LIMIT, "
          "one working close", pr[:1] == [0.29] and all(t == "Limit" for t in b.types)
          and XR.STATS["max_working"] <= 1, f"prices {pr} types {b.types}")
    check("IS3 the bid falls: the stop is REPLACED in place at each new bid - 1 tick (0.26 at 1 s, 0.23 at 3 s)",
          b.n["place"] == 1 and b.n["replace"] >= 2 and pr[1:3] == [0.26, 0.23], f"n {b.n} prices {pr} "
          f"times {XR.order_times(b)}")


def is4_6():
    _ticks()
    res = {}
    for name, sym, reason, path in (("walk", "QQQ", "runaway_fizzle: lower_high_broken", FALL),
                                    ("equity", "SOFI", STOP, FALL),
                                    ("wide", "QQQ", STOP, [(0, 0.30, 0.40), (1.0, 0.27, 0.37), (3.0, 0.24, 0.34)])):
        H._setup(H.EXIT_ET)
        b = XR.RB()
        b.hold(OCC, 1, 0.40)
        LX.lead_pass(b, rec_for(sym), reason, path, LX.rising)
        res[name] = (XR.prices(b), under_bid(b))
        LX._drop_store()
    check("IS4 a walk exit (runaway_fizzle) on QQQ keeps r216: never under the bid", res["walk"][0][:1] == [0.30]
          and not res["walk"][1], res["walk"])
    check("IS5 an EQUITY stop (SOFI runaway_floor_35) keeps r216: never under the bid", res["equity"][0][:1] == [0.30]
          and not res["equity"][1], res["equity"])
    check("IS6 a QQQ stop on a 10-tick book keeps r216: never under the bid", res["wide"][0] and not res["wide"][1],
          res["wide"])


def is7():
    _ticks()
    H._setup(H.EXIT_ET)
    c = LX._store()
    now = CLOCK.time()
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, delta, gamma, updated_epoch) VALUES "
              "(?,?,?,?,?,?)", (H.STREAM, 0.30, 0.32, -0.40, 0.0, now - 5.0))
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
              (LX.UND, 500.0, 500.01, now))
    c.commit()
    c.close()
    rec = rec_for("QQQ")
    rec["_mark_legs"] = [(H.STREAM, 1)]
    rec["_exit_lead"] = {"stop": True}                           # a stale flag from an earlier pass
    px, how = XE.ExitEngine._stop_close_px(rec, "sell")
    check("IS7 a stale read: no index stop price and no lead state left on the record (the tick snap clamps to the "
          "bid again)", px is None and "_exit_lead" not in rec, f"{px} {how!r} {rec.get('_exit_lead')}")


def is8():
    _ticks()
    H._setup(H.EXIT_ET)
    LX._drop_store()
    rec = rec_for("QQQ")
    x = XE.ExitEngine(paper_trading=True)
    with H.bind(XR.RB(), XE):
        LX._prime(LX.rising, FALL)
        CLOCK.market = LX.LeadMkt(XR.RB(), FALL, LX.rising)
        m = x._post_mark(rec, 0.31)
        px, why, _c = x._paper_post_price(rec, STOP, float(m or 0.31), "sell")
    check("IS8 paper posts the live price for a QQQ stop: 0.29 (marketable stop)",
          px is not None and abs(px - 0.29) < 1e-9 and "marketable stop" in why, f"{px} {why!r}")


def is9():
    _ticks()
    t_post = 4.31
    q = LX._state(t_post)
    px, how = LM.stop_limit(N(bid=q[1], ask=q[2]), "SPX")
    nxt = [z for z in LX.SPX_TAPE if z[0] > t_post + 0.3]
    fill = next((z for z in nxt if z[1] >= px - 1e-9), None)
    mark0 = MO.mark_limit(q[1], q[2], "sell", "SPX")
    ok = (abs(px - 7.30) < 1e-9 and fill is not None and abs(fill[0] - 5.66) < 1e-9 and abs(fill[1] - 7.30) < 1e-9
          and round((fill[1] - 6.50) * 100) == 80 and round((fill[1] - mark0) * 100) == -20)
    check("IS9 the 12-22 SPX tape: the stop at 10:15:04.31 posts 7.30 and the 10:15:05.66 quote (7.30 / 7.50) fills it "
          "on the arrival model: +$80 vs the actual 6.50, -$20 vs the trigger mark 7.50", ok, f"{px} {how} fill {fill}")


def is10():
    rd = lambda *p: open(os.path.join(ROOT, *p)).read() if os.path.exists(os.path.join(ROOT, *p)) else ""
    cfg, conf, lm, xe = rd("config.py"), rd("configure.sh"), rd("execution", "lead_matrix.py"), rd("execution", "exit_engine.py")
    knob = re.findall(r"STOP_UNDER_BID|STOP_MAX_SPREAD|OT_[A-Z_]*STOP_UNDER", cfg + conf)
    calls = [m.start() for m in re.finditer(r"self\._stop_close_px\(", xe)]
    gated = all("is_stop_reason(reason)" in xe[max(0, c - 300):c] for c in calls)
    cls = {r: LM.is_stop_reason(r) for r in (
        "runaway_floor_35 pnl=-42.0%", "runaway_structure_fvg5: 5m close 7300.43 through the 5m FVG far edge",
        "hard_stop_20%", "park_stop: 11:00 close - ATR5", "delta_floor: |delta| 0.03 <= 0.05",
        "park_delta_floor: |delta| 0.03", "runaway_fizzle: lower_high_broken", "runaway_profit_lock: +40%",
        "park_lock: mark 1.67 <= 1.75", "orb_trail_stop", "handoff: hard_stop", "hard_close 15:50",
        "runaway_thesis_dead", "runaway_backstop")}
    want = {r: i < 6 for i, r in enumerate(cls)}
    check("IS10 not a knob (no config / configure.sh key, lead_matrix reads no environment); _stop_close_px is reached "
          "only for a stop-class reason (two call sites); the class: the floor, the r190 structure exit, hard / level "
          "stops and the delta floors - NOT the fizzle, the locks, the trails, a handoff, the thesis / backstop exits, "
          "the EOD close", not knob and "environ" not in lm and len(calls) == 2 and gated and cls == want,
          f"knob {knob} calls {len(calls)} gated {gated} class {[(k, v) for k, v in cls.items() if v != want[k]]}")


def main():
    print("check_index_stop")
    for fn in (is1, is2_3, is4_6, is7, is8, is9, is10):
        LX.run(fn)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — an index stop posts one marketable limit one tick under the bid; every other close keeps r216")
    return 0


if __name__ == "__main__":
    sys.exit(main())
