#!/usr/bin/env python3
"""
tests/check_park_entry_mark.py  v5.7
v5.7  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): PARK is the CONT plan. The fixture is the same CVX
      10-30 day and 235C quote (0.97 / 1.56), laid as a CONT tape (_cont_tape: CVX 09:30 open 234.07 -> 10:30 close 235.57,
      +0.641%; QQQ, the partner, +0.30%; a rest-break triggering on the 10:34 bar, close 235.75 -> ATM 235) and asked at
      10:35:03 (the wall clock pinned there). M1 / M2 / M4-M6b unchanged (the mark 1.27, the FIRE line, paper, the
      ladder, the fallback). M3: the size is CONT's round(RISK_PER_TRADE_USD / (ask x 100)) on the box's own $1,050 =
      round(6.73) = 7 (signal.park_contracts), was floor($1,050 / 127) = 8 on the risk sizer. M7: the window ends the
      walk at the CONT limits - 10:38:01 (181 s after the 10:34 trigger closed) is skipped at not_late and 12:34 is
      dormant, no signal either way. M8: ask 0.45 is refused at contract (the 0.50-5.00 band).
v5.6  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.5  2026-12-04  OTV5 r178 (MARK.2) — the LADDER is pinned for this check (execution/mark_order.PLAN_MODULE = {}): its Runaway / PARK records now post rapid mark orders by their plan files (PRICING = "mark"); the mechanics pinned here are the ladder plans' and every assertion is unchanged. The mark path: tests/check_mark_rapid.py.
v5.4  2026-12-04  OTV5 r177 (ROUND.1) — REWRITTEN TO THE NEW DIRECTION, NOT DELETED: the mark 1.265 rounds TOWARD THE FILL
      SIDE - a buy UP to the tick, 1.27, never above the ask 1.56 (the operator 2026-12-04 reversed the 2026-08-24 "always
      round in our favour" rule that floored it to 1.26). M1 / M2 / M4 / M6 read 1.27 (POST); M3 floor($1,050 / 127.00)
      = 8 (unchanged count); M5: no rung above POST, the walk ends at POST, still never the ask. M6b-M8 unchanged.
v5.3  2026-11-26  OTV5 r162 (FILL.4) — RE-POINTED, NOT CHANGED: the live first rung is now priced on the streamed quote
      (entry_engine v5.13), so M5 writes the 235C's chain_marks row (the same 0.97 / 1.56) before it walks; M6's
      no-usable-quote contract carries no streamer symbol (the r132 shape, where the tick's quote is still the one priced)
      and still posts the fallback at the mark 1.26. NEW M6b: the same contract WITH its streamer symbol and no streamed
      row posts nothing (the walk's rule when no fresh quote is there). M1-M8 assert exactly what they did.
v5.2  2026-11-15  OTV5 r123 (HYG.27) — OT_RESTING_DB leaves the scratch env (r118 deleted execution/resting_orders.py, its only reader).
v5.1  2026-11-03  OTV5 r72 (PARK.5) — RE-POINTED, NOT CHANGED: CVX is an equity, so PARK now also reads the commitment
      gate (park_plan v5.4), and the four-bar fixture starved it ("no signal; the rest cannot run"). _committed_tape()
      lays a full CVX + QQQ tape that passes the gate under the four fixture bars (prices unchanged; their volume is the
      tape's, 2000 / 1000, was 1); M1-M8 assert
      exactly what they did (the mark, the FIRE line, the size, paper, the ladder, the fallback, the window, the floor).
v5.0  2026-10-30  OTV5 r60 (PARK.4) — new. PARK IS BOUGHT AT THE MARK, NEVER WORSE. The operator, 2026-10-30, on CVX's
      PARK (235C bought at the ask 1.56 on a 0.97/1.56 quote; -$657 booked, -$480 at the mark 1.265): "That's not my
      spec… you know park is a borrowed trade. To match my spec, we ladder in from aggressive to mark & never worse
      than mark". The fixture is CVX 2026-10-30 at 11:01 ET: 09:30 open 234.07, 10:30 close 235.57 (+0.641%), 11:00
      close 235.33, prior close 231.45 (gap +2.62); the 235C quoted 0.97 / 1.56 (mark 1.265).
  M1  the plan picks the 235C and its signal's entry_premium is the mark 1.265 floored to the cent, 1.26 (was the ask
      1.56). Floored, as entry_engine._mark_cap prices a buy (r224 FLY.1): the raw float 1.2650000000000001 booked
      1.27 through limit_at_mark's round(px, 2), a half-cent ABOVE the mark
  M2  the FIRE line names the mark and the quote: "@ 1.26 (mark, bid/ask 0.97/1.56)"
  M3  the size is floor($1,050 / (mark x 100)) = 8 (RiskManager.size_for long_debit; it was 6 on the ask)
  M4  PAPER: EntryEngine._paper_fill_single books the mark, 1.26 - never above 1.265
  M5  LIVE: EntryEngine._place_single_leg (the broker stubbed, no order can leave) walks the r104 ladder on the PARK
      signal: rung 1 is 25% in from the bid (>= 0.97, < 1.265), each refused rung steps toward the mark, NO rung is
      ever above the mark 1.265, and the walk ends at the mark snapped in our favour (1.26) - never the ask
  M6  LIVE, no usable quote at post time: the fallback price is limit_at_mark(signal.entry_premium) - the mark
      1.26, never above 1.265 (it was the ask 1.56)
  M6b LIVE, a streamer symbol and no fresh streamed row (r162 FILL.4): nothing posts - never the tick's quote
  M7  the window ends the walk: at 11:03 PARK is dormant (no signal), so an unfilled ladder is no trade - nothing
      is ever posted worse than the mark to "get it done"
  M8  the feasibility bar is unchanged: a 0.40 / 0.45 quote (ask < PARK_MIN_ASK 0.50) is still refused
THE WALL CLOCK IS PINNED to 2026-10-30 11:01 ET (utils.time_utils.datetime, as tests/check_decay_stop.py pins it): the
lander runs CHECKs after the close. The broker is never reached: get_session / get_account / place_order /
confirm_order_fill / order_guard / buying_power are stubbed in entry_engine's namespace.
Born red on 6543fdc at M1, M2, M3, M4 and M6; a raw-mark build (no floor) was red at M4 and M6 (1.27). M5, M7 and M8
pass on 6543fdc: the live ladder already prices off the quote.
Run:  python3 tests/check_park_entry_mark.py
"""
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
# r178 (MARK.2): this check pins the LADDER-plan mechanics; Runaway / PARK now post rapid mark orders by their plan files
# (tests/check_mark_rapid.py). An empty PLAN_MODULE prices every strategy by the ladder, as before r178.
import execution.mark_order as _MO178
_MO178.PLAN_MODULE = {}
_TD = tempfile.mkdtemp(prefix="check_park_entry_mark.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
               ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ.pop("OT_PARK", None)
SYM = "CVX"
os.environ["OT_INSTRUMENT"] = SYM
ET = ZoneInfo("America/New_York")
DAY, PREV = date(2026, 10, 30), date(2026, 10, 29)
FEED = os.environ["OT_FEED_DB"]
BID, ASK = 0.97, 1.56
MARK = (BID + ASK) / 2.0          # 1.265
POST = 1.27                       # r177 (ROUND.1): the mark on the grid toward the fill side (a buy UP), never above ASK
FAILED = []

try:
    import utils.time_utils as _tu                              # noqa: E402
    _REAL_DT = _tu.datetime

    class _Pinned(_REAL_DT):
        @classmethod
        def now(cls, tz=None):
            t = _REAL_DT(2026, 10, 30, 10, 35, 3, tzinfo=_tu.ET)      # r245: the CONT fire minute
            return t.astimezone(tz) if tz is not None else t.replace(tzinfo=None)
    _tu.datetime = _Pinned
    import pandas  # noqa: F401,E402
    import config                                               # noqa: E402
    from strategy.park import Park                              # noqa: E402
    from execution import entry_engine as EE                    # noqa: E402
    from execution import ladder_registry as LR                 # noqa: E402
    from risk.risk_manager import RiskManager                   # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
    sys.exit(2)


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILED.append(name.split()[0])


def _ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def _cont_tape():
    """v5.7 (r245) - 1m RTH rows for a CONT day: CVX 09:30-10:30 rising 234.07 -> 235.57 (+0.641%), the rest-break
    10:31 (a new high: reset), 10:32 / 10:33 (rests), 10:34 (close 235.75 above the high 235.70: the trigger); QQQ, the
    partner, 700.00 -> 702.10 (+0.30%); one prior-session 15:59 bar each (CVX 231.45, QQQ 699.00)."""
    out = []
    for sym, o, c in (("CVX", 234.07, 235.57), ("QQQ", 700.0, 702.1)):
        for i in range(61):
            a = o + (c - o) * max(0, i - 1) / 60.0
            b = o + (c - o) * i / 60.0
            out.append((sym, "1m", _ms(DAY, 9 + (30 + i) // 60, (30 + i) % 60), a, max(a, b) + 0.01,
                        min(a, b) - 0.01, b, 2000.0))
    for hm, (h, l, c) in (("10:31", (235.70, 235.50, 235.65)), ("10:32", (235.60, 235.00, 235.10)),
                          ("10:33", (235.20, 234.90, 235.00)), ("10:34", (235.90, 235.10, 235.75))):
        out.append(("CVX", "1m", _ms(DAY, int(hm[:2]), int(hm[3:])), c, h, l, c, 2000.0))
    out.append(("CVX", "1m", _ms(PREV, 15, 59), 231.5, 231.5, 231.4, 231.45, 1000.0))
    out.append(("QQQ", "1m", _ms(PREV, 15, 59), 699.0, 699.0, 699.0, 699.0, 1000.0))
    return out


def _feed():
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, "
              "ts_epoch_ms INTEGER NOT NULL, open REAL, high REAL, low REAL, close REAL, volume REAL, "
              "PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    # v5.7 (r245): the CONT tape (the first hour, the partner, the rest-break). Nothing here is about CONT's gates -
    # check_park_cont tests them; M1-M8 test the mark.
    c.executemany("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", _cont_tape())
    c.commit()
    c.close()


class K:
    def __init__(self, strike, bid, ask, delta, side):
        self.strike, self.bid, self.ask, self.delta = float(strike), bid, ask, delta
        self.mark, self.expiry, self.option_type = (bid + ask) / 2, str(DAY), side
        self.symbol = f"{SYM:<6}{DAY:%y%m%d}{side}{int(strike * 1000):08d}"
        self.streamer_symbol = f".{SYM}{DAY:%y%m%d}{side}{strike:g}"


class Chain:
    def __init__(self, bid=BID, ask=ASK):
        self.calls = [K(232.5, 2.60, 3.10, 0.75, "C"), K(235, bid, ask, 0.56, "C"), K(237.5, 0.30, 0.45, 0.30, "C")]
        self.puts = [K(232.5, 0.20, 0.30, -0.2, "P"), K(235, 0.90, 1.30, -0.44, "P"), K(237.5, 2.2, 2.7, -0.7, "P")]
        self.expiry = str(DAY)


def main():
    print("check_park_entry_mark")
    _feed()
    config.PARK_MODE = "trade"
    P = Park()
    lines = []

    class _Grab(logging.Handler):
        def emit(self, r):
            lines.append(r.getMessage())
    logging.getLogger("strategy.park_plan").addHandler(_Grab())
    logging.getLogger("strategy.park_plan").setLevel(logging.INFO)

    config.RISK_PER_TRADE_USD = 1050.0                          # r245: CONT sizes on the box's own risk
    sig = P.generate_signal(price_now=235.33, now_et="10:35:03", chain=Chain(), prior_close=None, day=DAY, symbol=SYM)
    ep = float(getattr(sig, "entry_premium", 0) or 0) if sig is not None else None
    check("M1 the CVX 10-30 235C signal's entry_premium is the mark 1.265 rounded UP to the tick (r177), 1.27 (bid 0.97 / "
          "ask 1.56), not the ask",
          sig is not None and float(sig.strike) == 235 and sig.option_side == "call" and abs(ep - POST) < 1e-9,
          f"{sig and (sig.strike, sig.option_side)} entry_premium={ep}")
    fire = [x for x in lines if "[park] FIRE" in x]
    check("M2 the FIRE line names the mark and the quote: '@ 1.27 (mark, bid/ask 0.97/1.56)'",
          bool(fire) and "@ 1.27 (mark, bid/ask 0.97/1.56)" in fire[-1], f"{fire[-1:]}")
    if sig is None:
        print("\nRED — no signal; the rest cannot run")
        return 1

    n = int(getattr(sig, "park_contracts", 0) or 0)            # r245: CONT's size, booked exactly by main
    check("M3 sized (r245 CONT): round($1,050 / (ask 1.56 x 100)) = 7 on the signal (park_contracts)", n == 7,
          f"contracts={n}")

    eng = EE.EntryEngine(paper_trading=True)
    px, _oid, q = eng._paper_fill_single(sig, 8)
    check("M4 PAPER books the mark on the grid toward the fill side: 1.27, never above the ask",
          abs(px - POST) < 1e-9 and px <= ASK + 1e-9 and q == 8, f"fill={px} qty={q}")

    # ── LIVE, the broker stubbed in entry_engine's namespace: nothing can leave this process ──
    posted = []

    class _Acct:
        def place_order(self, session, order, dry_run=False):
            posted.append(-float(order.price))
            return SimpleNamespace(errors=[], order=SimpleNamespace(id="T"))
    EE.get_session = lambda: object()
    EE.get_account = lambda: _Acct()
    EE.sdk_result = lambda r: r
    EE.Leg = lambda **kw: SimpleNamespace(**kw)
    EE.NewOrder = lambda **kw: SimpleNamespace(**kw)
    EE.confirm_order_fill = lambda *a, **k: SimpleNamespace(filled=False, net_price=None, working_order_id=None,
                                                            detail="stub: refused", order_id="", quantity=0)
    EE._guard.clear_to_post = lambda *a, **k: (True, "")
    EE._guard.after_failure = lambda *a, **k: None
    EE._bp.affordable = lambda *a, **k: (True, "")
    EE.EntryEngine._page_if_working = staticmethod(lambda *a, **k: None)
    LR.clear(LR.intent_key(sig.contract.symbol, "open", "single"))
    import time as _t                                            # v5.3 (r162 FILL.4): the stream's row, the same quote
    _c = sqlite3.connect(FEED)
    _c.execute("CREATE TABLE IF NOT EXISTS chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, "
               "delta REAL, gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
    _c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
               (sig.contract.streamer_symbol, BID, ASK, _t.time()))
    _c.commit()
    _c.close()
    live = EE.EntryEngine(paper_trading=False)
    res = [live._place_single_leg(sig, 8) for _ in range(40)]
    above = [p for p in posted if p > POST + 1e-9]
    check("M5 LIVE walks the ladder on the PARK signal: rung 1 in from the bid, steps up, NO rung above the mark rung "
          "1.27 (toward the fill side), ends at 1.27, never the ask",
          len(posted) == 40 and not above and BID <= posted[0] < MARK and posted == sorted(posted)
          and abs(posted[-1] - POST) < 1e-9 and all(r[2] == 0 for r in res),
          f"rungs {posted[:3]}..{posted[-2:]} above-mark {above} first-8 ticks {posted[:8]}")

    posted.clear()
    bad = SimpleNamespace(**{**vars(sig.contract), "bid": 0.0, "ask": 0.0, "symbol": sig.contract.symbol + "X",
                             "streamer_symbol": ""})              # v5.3: the r132 shape (no stream to re-read)
    _c, sig.contract = sig.contract, bad
    try:
        live._place_single_leg(sig, 8)
    finally:
        sig.contract = _c
    check("M6 LIVE with no usable quote posts the fallback at the mark 1.27, never above it (was the ask 1.56)",
          len(posted) == 1 and abs(posted[0] - POST) < 1e-9, f"posted {posted}")

    posted.clear()                                               # v5.3 (r162 FILL.4): M6b
    nofresh = SimpleNamespace(**{**vars(sig.contract), "symbol": sig.contract.symbol + "Y",
                                 "streamer_symbol": sig.contract.streamer_symbol + "9"})
    _c, sig.contract = sig.contract, nofresh
    try:
        r6b = live._place_single_leg(sig, 8)
    finally:
        sig.contract = _c
    check("M6b LIVE with a streamer symbol and no fresh streamed row posts nothing (never the tick's quote)",
          posted == [] and r6b == (None, "", 0), f"posted {posted} ret {r6b}")

    p7 = P.prepare(price_now=235.33, now_et="10:38:01", chain=Chain(), prior_close=None, day=DAY, symbol=SYM)
    s7 = P.generate_signal(price_now=235.33, now_et="12:34:00", chain=Chain(), prior_close=None, day=DAY, symbol=SYM)
    check("M7 the window ends the walk (r245): 181 s after the 10:34 trigger closed is skipped at not_late, 12:34 is "
          "dormant - an unfilled ladder is no trade",
          not p7.ready and p7.unmet == ["not_late"] and s7 is None, f"p7={p7.unmet} s7={s7}")

    p8 = P.prepare(price_now=235.33, now_et="10:35:03", chain=Chain(bid=0.40, ask=0.45), prior_close=None, day=DAY,
                   symbol=SYM)
    check("M8 feasibility: ask 0.45 under the 0.50-5.00 band is still refused at contract",
          not p8.ready and "contract" in p8.unmet, f"ready={p8.ready} unmet={p8.unmet}")

    if FAILED:
        print(f"\nRED — {len(FAILED)} failed: {', '.join(FAILED)}")
        return 1
    print("\nGREEN — 9 of 9")
    return 0


if __name__ == "__main__":
    sys.exit(main())
