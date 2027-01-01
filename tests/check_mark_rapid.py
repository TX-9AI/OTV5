#!/usr/bin/env python3
"""
tests/check_mark_rapid.py  v5.8
v5.8  2027-01-01  OTV5 r248 (EOD.4) — M5 RE-POINTED, NOT DROPPED: _paper_out's record is hand-built (its stamp popped, the
      quote set by hand) and now names no option_symbol, so _post_mark keeps its escape for it; r248's tripwire refuses an
      unstamped MARK close of a record that names its contract (tests/check_eod_chain_pass G3). Every price and
      assertion is unchanged.
v5.7  2026-12-31  OTV5 r247 (PARK.12) — M1b AND M3b RE-PINNED, NOT DROPPED: the r218 mark cap is removed (the operator
      2026-12-31 "I think the mark cap is a defect"); a PARK entry still posts exactly ONE order after the 1 s stream wait,
      now at its led price capped at the live ask (lead_entry.ask_cap): on 3.40 / 3.50 (2.9%, r185 TIGHT, led 3.60) the
      post is the ask 3.50 (was the mark 3.45). _park(bid, ask) = ask_cap(_led).
      Every Runaway and exit assertion unchanged; the cap's own gate is tests/check_park_ask_cap.py.
v5.6  2026-12-24  OTV5 r218 (PARK.8) — M1b AND M3b RE-PINNED, NOT DROPPED: a PARK entry still posts exactly ONE order
      after the 1 s stream wait, now at its led price capped at the postable mark (lead_entry.mark_cap: the fresh mid up
      to the tick, never above the ask; the operator 2026-10-30 "never worse than mark"): 3.45 on 3.40 / 3.50 (the led
      3.50 was over the mark). NEW helper _park(bid, ask) = mark_cap(_led). Every Runaway and exit assertion unchanged;
      the cap's own gate is tests/check_park_mark_cap.py.
v5.5  2026-12-21  OTV5 r214 (EXIT.21) — THE LIVE CLOSES' BROKER NOW HOLDS THE POSITION THEY CLOSE (close_passes seeds the
      record's contracts on its option when the broker holds none): r214's hard cap reads the broker's book and positions
      before every fresh close and posts nothing past what is held, and this fixture's broker held nothing (every exit
      here was a sale into no position). M8b re-pinned: per close order one place, one cancel, <= 4 status reads AND the
      cap's one book + one positions read (was: no book / position read); no balance read. Every price, order count and
      other assertion is unchanged. The fixture's broker has no replace_order, so these closes run r178's cancel-confirm-
      dead path (r214's fallback); the replace path is tests/check_exit_replace.py.
v5.4  2026-12-16  OTV5 r204 (ENTRY.9 A) — M3b RE-POINTED TO PARK: it proves the 1 s stream wait (a row turning fresh at
      0.5 s posts its led price), and since r204 only plans outside lead_entry.REST_QUOTE_STRATEGIES wait on the stream -
      a Runaway fire takes ONE REST snapshot instead (tests/check_runaway_entry_thesis E1-E3). Same tape, same price,
      same assertion; M3a (Runaway: no post, zero broker calls, inside the wait bound) unchanged.
v5.3  2026-12-11  OTV5 r188 (LEAD.4) — entries post lead_entry.lead_limit (the predicted mark + a speed-scaled share of
      the half-spread, under the ask): _led reads it; M1c's tape brings the ask down to the mark-led 3.48 (3.41 / 3.47,
      was 3.44 / 3.50 - the r185 limit sat above the ask). Every other assertion unchanged (M5's 0.00 / 0.05 is a
      VERY WIDE skip on both paper and live: None == None == None).
v5.2  2026-12-10  OTV5 r184 (LEAD.1) — a mark plan's ENTRY is ONE led order that rests (execution/lead_entry): M1 / M2a /
      M3b / M5 / M6a / M8a / M8c assert one post at lead_entry.led_price, no re-price, no second order; M3c: an
      unchanged 10 s row is refused for an entry (QUOTE_HARD_CAP_S). _setup clears _RESTING / _SPENT; signal() carries
      the fields _book_fill reads (a resting fill is booked by tend_resting). Every exit assertion unchanged.
v5.1  2026-12-04  OTV5 r181 (PAPER.1) — M5 compares the price paper POSTS (its first paper_orders row) with live's post:
      since r181 a paper order fills only when the market reaches it (execution/paper_fill), so a sale on a zero bid or a
      buy below the ask is posted and not booked. The paper entry reads the streamed quote (set first, under 2 s old)
      as live does. Every assertion's prices are unchanged.
v5.0  2026-12-04  OTV5 r178 (MARK.2) — new. RUNAWAY AND PARK ENTRIES AND EXITS ARE RAPID MARK ORDERS, NOT THE LADDER.
      The operator, 2026-12-04: "I think rapid firing Mark orders to open and close is better than what we're doing";
      "Our ladder isn't saving any money if it's walking rungs on a tape that's moving against us"; "losing exits post
      at the mark, never walk to the bid".
DRIVEN THROUGH THE REAL PATHS: EntryEngine._place_single_leg (order_guard, buying_power, order_confirm) and
ExitEngine._confirm_and_book_live_exit / place_exit_order (_post_mark, _exit_limit, _round_to_tick, the poll loop),
against tests/broker_harness.MisbehavingBroker, the streamed quote read from a scratch feed_store.db chain_marks row.
TIME IS FAKE: one clock serves time.monotonic / time.time / sleep in entry_engine, order_confirm and exit_engine and
exit_engine's now_utc seam; it moves only when the code sleeps, and each sleep steps a scripted book (a strict-touch
market when asked: a working buy fills at its limit once the ask is at or below it). SOFI, venue rule 0.01.
  M1  a Runaway entry posts AT THE MARK, no opener: 3.40 / 3.50 -> 3.45 (the ladder's first rung was 3.42); unfilled,
      it re-posts 3.45 at once, every order a LIMIT at the mark, about 2 s apart; at most MAX_ORDERS_PER_TICK per call;
      a PARK entry likewise
  M2  a moving tape re-posts at each NEW mark: entry 3.40/3.50 -> 3.45/3.55 -> 3.50/3.60 posts 3.45, 3.50, 3.55; a close
      on a falling book 0.30/0.32 -> 0.27/0.29 -> 0.24/0.26 posts 0.31, 0.28, 0.25
  M3  a stale quote is refused and re-read: a row 10 s old on a silent store posts nothing (entry and exit; three reads
      each, no broker call, no NO MARK page); the same row turning fresh at the re-read posts; an unchanged row on a
      live stream (another row under 2 s) is accepted; mark_order.quote_fresh unit cases
  M4  a stop never goes to the bid: hard_stop on 1.00 / 1.20 over three passes posts only LIMIT 1.10 (never the bid
      1.00, never MARKET), as do runaway_thesis_dead and park_stop; the 90 s still-unfilled CRITICAL page still fires
      (and alert_route classes it critical)
  M5  paper posts the same price live posts (r181: its first paper_orders row; it books it only when reached): entry SOFI 0.06 / 0.07 -> 0.07 (live's first post 0.07); close 0.07 /
      0.08 -> 0.07 (live's first close post 0.07); a sweep of quotes: paper == mark_limit == the live post
  M6  THE SOFI 2026-12-04 SEQUENCE: the 09:49:33 entry BUY on 0.06 / 0.07 posts 0.07 (r177's ladder: 0.06, the opener);
      the 09:51:22 hard_stop_20% close on 0.07 / 0.08 posts 0.07 and keeps posting 0.07 (r177: 0.07, 0.07, then LIVE.6
      at the bid 0.06)
  M7  the ladder is still selectable in a plan file: runaway_plan.PRICING = "ladder" walks the entry (3.42 first) and
      the stop escalates (LIVE.6: the bid, then MARKET); unknown strategies and unknown values price by the ladder;
      both plan files declare PRICING = "mark" (AST)
  M8  broker calls are bounded: per entry order one place, <= 4 status reads, one cancel; one balance read per call on
      a static book; per call <= MAX_ORDERS_PER_TICK orders; the same per close order; a refused (stale) quote makes
      ZERO broker calls (entry and exit)
  M10 the close's safety paths hold under rapid re-posts: 3 of 5 fill and the order dies -> the remainder 2 re-posts
      at once and the close books 5 at the weighted average, never two orders working, never short; a LOST close
      reply ends the pass after ONE post (nothing posts beside a possibly-live order), and the next pass reads the
      broker's book first - never two working, never short
  M9  wiring: MARK_ORDER_DEADLINE_S = 2 s, on the LIVE_FILL_POLL_SECONDS grid; MARK_QUOTE_MAX_AGE_S = 2 s; no env /
      config / configure.sh key for any of it; mark_limit never past the opposite quote, never $0.00, side required
Red on r177 (13e6d83): every section (no execution/mark_order, no PRICING; the ladder posts its opener, LIVE.6 sells the
bid). No broker is reached.
Run:  python3 tests/check_mark_rapid.py   (needs the venv's tastytrade)
"""
import ast
import datetime as _dt
import logging
import os
import re
import sqlite3
import sys
import tempfile
import time as _real_time
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TD = tempfile.mkdtemp(prefix="check_mark_rapid.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
               ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
    os.environ.setdefault(_k, os.path.join(_TD, _v))
os.environ["OT_INSTRUMENT"] = "SOFI"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import config                                               # noqa: E402
    from execution import entry_engine as EE                    # noqa: E402
    from execution import exit_engine as XE                     # noqa: E402
    from execution import order_confirm as OC                   # noqa: E402
    from execution import ladder_registry as LR                 # noqa: E402
    from execution import order_guard as OG                     # noqa: E402
    from execution import buying_power as BP                    # noqa: E402
    from execution import tick_size as TS                       # noqa: E402
    from data.options_chain import OptionContract               # noqa: E402
    import database.trade_logger as TL                          # noqa: E402
    from broker_harness import MisbehavingBroker, bind          # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
    sys.exit(2)
try:
    from execution import mark_order as MO                      # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    MO = None
    check("M0 execution/mark_order imports", False, f"{type(exc).__name__}: {exc}")
from execution import lead_entry as LE                          # noqa: E402  r184 (LEAD.1)
from strategy import runaway_plan as RP                         # noqa: E402
from strategy import park_plan as PP                            # noqa: E402

try:
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo("America/New_York")
except Exception:                                               # noqa: BLE001
    _ET = _dt.timezone(_dt.timedelta(hours=-5))
_UTC = _dt.timezone.utc

OCC, STREAM = "SOFI  261204P00013000", ".SOFI261204P13"
for _n in ("execution.order_confirm", "execution.order_guard", "execution.tick_size", "execution.buying_power",
           "execution.mark_order", "execution.exit_engine", "execution.entry_engine", "data.options_chain"):
    logging.getLogger(_n).setLevel(logging.CRITICAL)


# ── the fake clock ───────────────────────────────────────────────────────────
class Clock:
    def __init__(self):
        self.t, self.base, self.market, self.sleeps = 0.0, _real_time.time(), None, 0

    def monotonic(self):
        return self.t

    def time(self):
        return self.base + self.t

    def sleep(self, s):
        self.sleeps += 1
        if self.sleeps > 20000:
            raise RuntimeError("fake clock: runaway sleep loop")
        self.t += max(0.0, float(s))
        if self.market is not None:
            self.market.step(self.t)


CLOCK = Clock()


def _feed():
    c = sqlite3.connect(os.environ["OT_FEED_DB"])
    c.execute("CREATE TABLE IF NOT EXISTS chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, "
              "delta REAL, gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
    return c


def set_quote(stream, bid, ask, epoch=None):
    c = _feed()
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
              (stream, bid, ask, CLOCK.time() if epoch is None else epoch))
    c.commit()
    c.close()


class Market:
    """path: [(from_t, bid, ask)]. touch: 'buy' fills a working buy when ask <= limit; 'sell' fills a working sale
    when bid >= limit; None never fills. Each step re-writes the row (a live stream) unless frozen."""

    def __init__(self, broker, path, touch=None, refresh=True):
        self.b, self.path, self.touch, self.refresh = broker, sorted(path), touch, refresh
        self.cur = None
        self.step(CLOCK.t)

    def quote(self, t):
        q = None
        for t0, b, a in self.path:
            if t >= t0 - 1e-9:
                q = (b, a)
        return q

    def step(self, t):
        q = self.quote(t)
        if q is not None and (self.refresh or q != self.cur):
            set_quote(STREAM, *q)
            self.cur = q
        if self.touch is None or q is None:
            return
        for oid in self.b.working():
            o = self.b.order(oid)
            if o.price is None:
                continue
            lim = abs(float(o.price))
            if (self.touch == "buy" and q[1] <= lim + 1e-9) or (self.touch == "sell" and q[0] >= lim - 1e-9):
                self.b.fill(oid, lim)


class CountingBroker(MisbehavingBroker):
    def __init__(self):
        super().__init__()
        self.n = {"place": 0, "get_order": 0, "delete": 0, "balances": 0, "live_orders": 0, "positions": 0}
        self.post_t, self.types = [], []

    async def place_order(self, session, order, dry_run=False):
        self.n["place"] += 1
        self.post_t.append(CLOCK.t)
        self.types.append(str(getattr(getattr(order, "order_type", None), "value", getattr(order, "order_type", ""))))
        return await super().place_order(session, order, dry_run)

    async def get_order(self, session, oid):
        self.n["get_order"] += 1
        return await super().get_order(session, oid)

    async def delete_order(self, session, oid):
        self.n["delete"] += 1
        return await super().delete_order(session, oid)

    async def get_balances(self, session, currency="USD"):
        self.n["balances"] += 1
        return await super().get_balances(session, currency)

    async def get_live_orders(self, session):
        self.n["live_orders"] += 1
        return await super().get_live_orders(session)

    async def get_positions(self, session, **kw):
        self.n["positions"] += 1
        return await super().get_positions(session, **kw)

    def calls(self):
        return sum(self.n.values())


def posts(b):
    return [None if p is None else round(abs(float(p)), 4) for p in b.placed_prices]


# ── wiring ───────────────────────────────────────────────────────────────────
PAGES = []
ENTRY_ET = _dt.datetime(2026, 12, 4, 9, 49, 33, tzinfo=_ET)
EXIT_ET = _dt.datetime(2026, 12, 4, 9, 51, 22, tzinfo=_ET)


def _setup(start_et=ENTRY_ET):
    CLOCK.t, CLOCK.sleeps, CLOCK.market = 0.0, 0, None
    CLOCK.base = _real_time.time()
    OC.time = CLOCK
    EE.time = CLOCK
    XE.time = CLOCK
    EE.now_et = lambda: start_et + _dt.timedelta(seconds=CLOCK.t)
    XE.now_et = lambda: start_et + _dt.timedelta(seconds=CLOCK.t)
    XE.now_utc = lambda: _dt.datetime.fromtimestamp(CLOCK.time(), _UTC)
    EE.entries_open = lambda: True
    EE._hb_touch = lambda *a, **k: True
    XE._hb_touch = lambda *a, **k: True
    EE.EntryEngine._page_if_working = staticmethod(lambda fill, what: PAGES.append(("working", what)))
    OG._page = lambda text: PAGES.append(("guard", text))
    OG.reset(boot_clean=True)
    BP.reset()
    LR.reset_all()
    EE._PINS.clear()
    getattr(EE, "_RESTING", {}).clear()                         # r184 (LEAD.1): no resting entry / spent fire carries over
    getattr(EE, "_SPENT", {}).clear()
    PAGES.clear()
    RP.PRICING = "mark"
    PP.PRICING = "mark"
    config.LIVE_FILL_POLL_SECONDS = 2.0
    TS.cache_venue_rule("SOFI", [SimpleNamespace(threshold=None, value=0.01)])
    c = _feed()
    c.execute("DELETE FROM chain_marks")
    c.commit()
    c.close()


def contract(bid, ask, stream=STREAM):
    return OptionContract(symbol=OCC, underlying="SOFI", expiry="2026-12-04", option_type="P", strike=13.0,
                          bid=bid, ask=ask, mark=round((bid + ask) / 2, 4), streamer_symbol=stream)


def signal(c, strategy="RunawayContinuation"):
    return SimpleNamespace(contract=c, strike=c.strike, expiry=c.expiry, entry_premium=c.mark,
                           strategy_name=strategy, setup_type="t", direction="short", option_side="put",
                           underlying_entry=13.0, underlying_stop=13.5, underlying_target=12.5, vix_at_signal=18.0,
                           is_fed_day=False, is_orb=False, notes="", orb_range_high=None, orb_range_low=None,
                           stop_premium=lambda: 0.5 * c.mark, target_premium=lambda: 1.5 * c.mark,
                           trail_activation_premium=lambda: None)       # r184: a resting fill is booked by tend_resting


def enter(b, path, strategy="RunawayContinuation", touch=None, refresh=True, start_et=ENTRY_ET):
    with bind(b, EE):
        CLOCK.market = Market(b, path, touch=touch, refresh=refresh)
        q = path[0]
        return EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(q[1], q[2]), strategy), 1)


_TL = None
_N = [0]


def record(strategy="RunawayContinuation", **kw):
    global _TL
    if _TL is None:
        _TL = TL.get_trade_logger()
    _N[0] += 1
    r = TL.make_record(trade_id=f"MARK{_N[0]:04d}-{strategy[:6]}", symbol="SOFI", strategy=strategy,
                       setup_type="runaway", direction="short", option_side="put", contracts=1, entry_premium=0.10,
                       total_cost=10.0, max_loss=10.0, stop_premium=0.08, strike=13.0, option_symbol=OCC,
                       expiry="2026-12-04")
    r.update(kw)
    _TL.log_entry(r)
    r["_mark_legs"] = [(STREAM, 1)]
    r["_mark_epoch"] = CLOCK.time()
    return r


def live_exit():
    x = XE.ExitEngine(paper_trading=False)
    x._alert_live_exit_once = lambda tid, kind, msg: PAGES.append((kind, msg))
    return x


def close_passes(b, rec, reason, n, path, touch=None, refresh=True, via_place=False):
    x = live_exit()
    _sym = str(rec.get("option_symbol") or OCC)
    if b.position(_sym) == 0:                                   # r214: the broker holds what the close sells
        b.hold(_sym, int(rec.get("contracts") or 1), 0.10)
    res = []
    with bind(b, XE):
        CLOCK.market = Market(b, path, touch=touch, refresh=refresh)
        for _ in range(n):
            m = CLOCK.market.quote(CLOCK.t)
            mk = round((m[0] + m[1]) / 2, 4)
            r = x.place_exit_order(rec, reason, mk) if via_place else x._confirm_and_book_live_exit(rec, reason, mk)
            res.append(r)
            if getattr(r, "confirmed", False):
                break
            CLOCK.sleep(15.0 - (CLOCK.t % 15.0) if CLOCK.t % 15.0 else 0.001)   # the next tick
    return res


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


# ── M1 ── (r184 LEAD.1: a mark plan's ENTRY is ONE led order that rests; MARK.2's entry re-post loop is gone)
def _again(b, n, path_t=None):
    """n more enter() calls of the same fire, one tick apart (the plan keeps asking)."""
    out = []
    for _ in range(n):
        CLOCK.sleep(15.0)
        with bind(b, EE):
            q = CLOCK.market.quote(CLOCK.t)
            out.append(EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(q[0], q[1])), 1))
    return out


def m1():
    _setup()
    b = CountingBroker()
    r = enter(b, [(0, 3.40, 3.50)])
    more = _again(b, 3)
    p = posts(b)
    check("M1a (r184) a Runaway entry on a still 3.40/3.50 posts ONE LIMIT at the led price (r188: no underlying, no "
          "ATR: the predicted mark, up to the tick), it RESTS (still working) and three more asks of the same fire post nothing",
          r == (None, "", 0) and p == [_led(3.40, 3.50)] and b.types == ["Limit"] and len(b.working()) == 1
          and all(x == (None, "", 0) for x in more), f"posts {p} ret {r} more {more} working {b.working()}")
    _setup()
    b = CountingBroker()
    enter(b, [(0, 3.40, 3.50)], strategy="PARK", start_et=_dt.datetime(2026, 12, 4, 11, 1, 5, tzinfo=_ET))
    check("M1b a PARK entry likewise posts ONE order, at the led price capped at the ask (r247: led over the ask -> 3.50)",
          posts(b) == [_park(3.40, 3.50)] and _park(3.40, 3.50) == 3.50 < _led(3.40, 3.50), f"posts {posts(b)}")
    _setup()
    b = CountingBroker()
    r = enter(b, [(0, 3.40, 3.55), (5.0, 3.41, 3.47)], touch="buy")   # r188: the ask comes down to the mark-led 3.48
    more = _again(b, 1)
    check("M1c the resting order filled by the market (the ask comes to it later) is booked at the broker's price on the "
          "next ask of the fire",
          r[0] is None and more[0][0] == _led(3.40, 3.55) and more[0][2] == 1 and b.position(OCC) == 1
          and posts(b) == [_led(3.40, 3.55)],
          f"ret {r} more {more} posts {posts(b)}")


# ── M2 ───────────────────────────────────────────────────────────────────────
def m2():
    _setup()
    b = CountingBroker()
    enter(b, [(0, 3.40, 3.50), (1.0, 3.45, 3.55), (3.0, 3.50, 3.60)])
    _again(b, 2)
    p = posts(b)
    check("M2a (r184) entry on a tape moving up is NEVER re-priced: one order (3.50), nothing chases 3.55 / 3.60",
          p == [_led(3.40, 3.50)], f"posts {p} at {b.post_t}")
    _setup(EXIT_ET)
    b = CountingBroker()
    rec = record()
    close_passes(b, rec, "runaway_fizzle: higher_low_broken", 1, [(0, 0.30, 0.32), (1.0, 0.27, 0.29), (3.0, 0.24, 0.26)])
    p = posts(b)
    check("M2b a close on a falling book re-posts at each new mark inside one pass: 0.31, 0.28, 0.25 (sales, LIMIT)",
          p[:3] == [0.31, 0.28, 0.25] and all(t == "Limit" for t in b.types), f"posts {p} at {b.post_t} {b.types}")


# ── M3 ───────────────────────────────────────────────────────────────────────
def m3():
    _setup()
    b = CountingBroker()
    set_quote(STREAM, 3.40, 3.50, epoch=CLOCK.time() - 10.0)
    with bind(b, EE):
        r = EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(3.40, 3.50)), 1)
    check("M3a entry: a row 10 s old on a silent store posts NOTHING after the re-reads, with zero broker calls",
          r == (None, "", 0) and b.calls() == 0 and CLOCK.t <= LE.FRESH_WAIT_S + LE.FRESH_POLL_S + 1e-6,
          f"ret {r} calls {b.n} t {CLOCK.t}")

    _setup()
    b = CountingBroker()
    set_quote(STREAM, 3.40, 3.50, epoch=CLOCK.time() - 10.0)

    class Fresh:
        def step(self, t):
            if t >= 0.5 - 1e-9:
                set_quote(STREAM, 3.40, 3.50)
    with bind(b, EE):
        CLOCK.market = Fresh()
        _wb = EE.EntryEngine.__dict__["_walk_budget_s"]
        EE.EntryEngine._walk_budget_s = staticmethod(lambda: 3.0)
        try:
            EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(3.40, 3.50), "PARK"), 1)   # r204
        finally:
            EE.EntryEngine._walk_budget_s = _wb
    check("M3b the same row turning fresh at 0.5 s (inside the 1 s wait) posts its led price capped at the ask "
          "(PARK: the stream wait; r247 ask cap)", posts(b)[:1] == [_park(3.40, 3.50)] and _park(3.40, 3.50) == 3.50,
          f"posts {posts(b)}")

    _setup()
    b = CountingBroker()
    set_quote(STREAM, 3.40, 3.50, epoch=CLOCK.time() - 10.0)
    set_quote(".SOFI261204C14", 0.50, 0.52)
    with bind(b, EE):
        _wb = EE.EntryEngine.__dict__["_walk_budget_s"]
        EE.EntryEngine._walk_budget_s = staticmethod(lambda: 3.0)
        try:
            EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(3.40, 3.50)), 1)
        finally:
            EE.EntryEngine._walk_budget_s = _wb
    check("M3c (r184) an unchanged row 10 s old is REFUSED for an entry even on a live store (the contract's own newest "
          "quote is over lead_entry.QUOTE_HARD_CAP_S): nothing posts, zero broker calls",
          posts(b) == [] and b.calls() == 0, f"posts {posts(b)} calls {b.n}")

    _setup(EXIT_ET)
    b = CountingBroker()
    rec = record()
    set_quote(STREAM, 0.07, 0.08, epoch=CLOCK.time() - 10.0)
    rec["_mark_epoch"] = CLOCK.time() - 10.0                  # the tick's stamp is the row's own time (position_manager)
    x = live_exit()
    with bind(b, XE):
        res = x._confirm_and_book_live_exit(rec, "hard_stop_20% pnl=-30.0%", 0.075)
    pg = [k for k, _ in PAGES]
    check("M3d exit: a 10 s row on a silent store posts nothing, zero broker calls, no NO MARK page, says why",
          not res.confirmed and b.calls() == 0 and "nomark" not in pg and "mark: no quote under 2 s" in res.detail,
          f"{res} calls {b.n} pages {pg}")
    q = MO.quote_fresh
    n = 1000.0
    cases = [q(999.0, 0.0, n)[0], q(997.9, 0.0, n)[0], q(990.0, 999.5, n)[0], q(990.0, 997.0, n)[0], q(0.0, 999.9, n)[0],
             q(998.0, 0.0, n)[0]]
    check("M3e quote_fresh: 1 s fresh; 2.1 s on a silent store stale; 10 s unchanged on a live stream fresh; on a "
          "3 s-silent stream stale; unknown quote time stale; exactly 2 s fresh",
          cases == [True, False, True, False, False, True], f"{cases}")


# ── M4 ───────────────────────────────────────────────────────────────────────
def m4():
    out = {}
    for name, strat, reason in (("hard_stop", "RunawayContinuation", "hard_stop_20% pnl=-21.0%"),
                                ("thesis", "RunawayContinuation", "runaway_thesis_dead: 1m close back through"),
                                ("park_stop", "PARK", "park_stop: 1m close 12.40 through 12.42")):
        _setup(EXIT_ET)
        b = CountingBroker()
        rec = record(strategy=strat)
        close_passes(b, rec, reason, 3, [(0, 1.00, 1.20)])
        out[name] = (posts(b), list(b.types))
    ok = all(p and set(p) == {1.10} and set(t) == {"Limit"} and len(p) >= 4 for p, t in out.values())
    check("M4a a stop (hard_stop / runaway_thesis_dead / park_stop) over three passes posts only LIMIT 1.10 - never the "
          "bid 1.00, never MARKET", ok, f"{out}")

    _setup(EXIT_ET)
    b = CountingBroker()
    rec = record()
    PAGES.clear()
    close_passes(b, rec, "hard_stop_20% pnl=-21.0%", 9, [(0, 1.00, 1.20)], via_place=True)
    msgs = [m for k, m in PAGES if k == "still-unfilled"]
    from notifications import alert_route as AR
    crit = bool(msgs) and bool(AR.CRITICAL_RE.search(msgs[0]))
    check("M4b the 90 s still-unfilled page still fires for a mark close that keeps missing, and is CRITICAL; no "
          "LIVE.6 page; no MARKET", bool(msgs) and crit and not any(k.startswith("stop-") for k, _ in PAGES)
          and "Market" not in b.types and set(posts(b)) == {1.10}, f"pages {[k for k, _ in PAGES]} types {set(b.types)}")


# ── M5 ───────────────────────────────────────────────────────────────────────
def _paper_posted(fn):
    """r181 (PAPER.1): the price of the FIRST paper order fn() posts (trades.db paper_orders), whatever its fill."""
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    try:
        m0 = c.execute("SELECT COALESCE(MAX(id), 0) FROM paper_orders").fetchone()[0]
    except sqlite3.Error:
        m0 = None
    c.close()
    fn()
    if m0 is None:
        return None
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    r = c.execute("SELECT posted FROM paper_orders WHERE id > ? ORDER BY id LIMIT 1", (m0,)).fetchone()
    c.close()
    return None if r is None else round(float(r[0]), 4)


def _paper_in(bid, ask):
    """r184: the price of the ONE paper entry order (it rests: read from entry_engine._RESTING, or its row if it ended)."""
    set_quote(STREAM, bid, ask)
    got = []
    _paper_posted(lambda: got.append(EE.EntryEngine(paper_trading=True)._place_single_leg(signal(contract(bid, ask)), 1)))
    rs = list(EE._RESTING.values())
    if rs:
        return round(rs[0].limit, 4)
    return got[0][0] if got and got[0][0] is not None else None


def _led(bid, ask):
    from types import SimpleNamespace as _NS
    bk = _NS(sym=STREAM, bid=bid, ask=ask, q_rx=CLOCK.time(), delta=0.0, gamma=0.0, known=CLOCK.time(), u=None,
             u_rx=None, u_at_q=None, v=0.0, ov=0.0)
    return LE.lead_limit(bk, CLOCK.time(), "SOFI")[0]                # r188 (LEAD.4)


def _park(bid, ask):
    """r247 (PARK.12): a PARK entry's post = the led price capped at the live ask (r218's mark cap removed)."""
    from types import SimpleNamespace as _NS
    return LE.ask_cap(_NS(bid=bid, ask=ask), _led(bid, ask))[0]


def _paper_out(bid, ask, reason, mark):
    r = record()
    r["_exit_bid"], r["_exit_ask"] = bid, ask
    r.pop("_mark_legs", None)
    r.pop("_mark_epoch", None)
    r["option_symbol"] = ""     # r248 (EOD.4): a hand-built record (no stamp, no contract) keeps _post_mark's escape
    return _paper_posted(lambda: XE.ExitEngine(paper_trading=True).place_exit_order(r, reason, mark))


def m5():
    _setup()
    paper_in = _paper_in(0.06, 0.07)
    b = CountingBroker()
    enter(b, [(0, 0.06, 0.07)])
    live_in = posts(b)[0] if posts(b) else None
    _setup(EXIT_ET)
    paper_out = _paper_out(0.07, 0.08, "hard_stop_20% pnl=-30.0%", 0.075)
    b2 = CountingBroker()
    close_passes(b2, record(), "hard_stop_20% pnl=-30.0%", 1, [(0, 0.07, 0.08)])
    live_out = posts(b2)[0] if posts(b2) else None
    check("M5a paper posts what live posts: entry 0.06/0.07 -> paper 0.07 = live 0.07 (r184: the led one-shot); close "
          "0.07/0.08 -> paper 0.07 = live 0.07", paper_in == live_in == 0.07 and paper_out == live_out == 0.07,
          f"entry paper {paper_in} live {live_in}; close paper {paper_out} live {live_out}")
    bad = []
    for bid, ask in ((0.00, 0.05), (0.06, 0.07), (0.07, 0.08), (1.00, 1.01), (2.98, 3.03), (3.40, 3.50), (12.31, 12.48)):
        _setup()
        pp = _paper_in(bid, ask)
        b = CountingBroker()
        enter(b, [(0, bid, ask)])
        lp = posts(b)[0] if posts(b) else None
        ml = _led(bid, ask)                                     # r188: entries post lead_entry.lead_limit
        if not (pp == lp == ml):
            bad.append(("buy", bid, ask, pp, lp, ml))
        _setup(EXIT_ET)
        po = _paper_out(bid, ask, "runaway_fizzle: x", round((bid + ask) / 2, 4))
        b2 = CountingBroker()
        close_passes(b2, record(), "runaway_fizzle: x", 1, [(0, bid, ask)])
        lo = posts(b2)[0] if posts(b2) else None
        ms = MO.mark_limit(bid, ask, "sell", "SOFI")
        if not (po == lo == ms):
            bad.append(("sell", bid, ask, po, lo, ms))
    check("M5b over a sweep of quotes: paper's posted price == live's posted price == lead_entry.lead_limit (buy) / "
          "mark_limit (sell)", not bad,
          f"{bad}")


# ── M6 ───────────────────────────────────────────────────────────────────────
def m6():
    _setup(ENTRY_ET)
    b = CountingBroker()
    enter(b, [(0, 0.06, 0.07)])
    mark_entry = posts(b)
    _setup(ENTRY_ET)
    RP.PRICING = "ladder"
    b = CountingBroker()
    enter(b, [(0, 0.06, 0.07)])
    ladder_entry = posts(b)
    check("M6a SOFI 12-04 09:49:33: the entry BUY on 0.06/0.07 posts 0.07 at once, ONE order (r177's ladder: 0.06, the "
          "opener)", mark_entry == [0.07] and ladder_entry[:1] == [0.06],
          f"mark {mark_entry} ladder {ladder_entry}")
    _setup(EXIT_ET)
    b = CountingBroker()
    close_passes(b, record(), "hard_stop_20% pnl=-30.0%", 3, [(0, 0.07, 0.08)])
    mark_exit = (posts(b), list(b.types))
    _setup(EXIT_ET)
    RP.PRICING = "ladder"
    b = CountingBroker()
    close_passes(b, record(), "hard_stop_20% pnl=-30.0%", 4, [(0, 0.07, 0.08)])
    ladder_exit = (posts(b), list(b.types))
    check("M6b SOFI 12-04 09:51:22: the hard_stop_20% close on 0.07/0.08 posts 0.07 and only 0.07, LIMIT, over three "
          "ticks (r177: 0.07, 0.07, then LIVE.6's bid step, then MARKET on the fourth pass)",
          mark_exit[0][:1] == [0.07] and set(mark_exit[0]) == {0.07} and set(mark_exit[1]) == {"Limit"}
          and len(mark_exit[0]) >= 4 and ladder_exit[1][-1:] == ["Market"] and len(ladder_exit[0]) == 4,
          f"mark {mark_exit} ladder {ladder_exit}")


# ── M7 ───────────────────────────────────────────────────────────────────────
def m7():
    _setup()
    RP.PRICING = "ladder"
    b = CountingBroker()
    enter(b, [(0, 3.40, 3.50)])
    walk = posts(b)
    _setup(EXIT_ET)
    RP.PRICING = "ladder"
    b2 = CountingBroker()
    close_passes(b2, record(), "hard_stop_20% pnl=-21.0%", 4, [(0, 1.00, 1.20)])
    esc = (posts(b2), list(b2.types))
    check("M7a runaway_plan.PRICING = 'ladder' restores the walk (3.42 first) and LIVE.6 (the bid 1.00, then MARKET)",
          walk[:1] == [3.42] and 1.00 in esc[0] and "Market" in esc[1], f"walk {walk} esc {esc}")
    RP.PRICING = "bogus"
    v = (MO.pricing_for("RunawayContinuation"), MO.pricing_for("LiquidityHunt"), MO.pricing_for(""),
         MO.pricing_for(None))
    RP.PRICING = "mark"
    v2 = (MO.pricing_for("RunawayContinuation"), MO.pricing_for("PARK"))
    check("M7b an unknown value, an unknown strategy and no strategy price by the ladder; mark when the plan says so",
          v == ("ladder",) * 4 and v2 == ("mark", "mark"), f"{v} {v2}")
    decl = {}
    for f in ("strategy/runaway_plan.py", "strategy/park_plan.py"):
        t = ast.parse(open(os.path.join(ROOT, f)).read())
        for node in t.body:
            if isinstance(node, ast.Assign) and any(getattr(x, "id", "") == "PRICING" for x in node.targets):
                decl[f] = getattr(node.value, "value", None)
    check("M7c both plan files declare PRICING = 'mark' at module level", decl == {"strategy/runaway_plan.py": "mark",
                                                                                    "strategy/park_plan.py": "mark"},
          f"{decl}")


# ── M8 ───────────────────────────────────────────────────────────────────────
def m8():
    _setup()
    b = CountingBroker()
    with bind(b, EE):
        CLOCK.market = Market(b, [(0, 3.40, 3.50)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(3.40, 3.50)), 1)
    n1 = dict(b.n)
    _again(b, 2)
    check("M8a (r184) entry: ONE place, ONE balance read, one status read per ask of the fire, no cancel while it rests, "
          "no book / position read",
          n1["place"] == 1 and n1["balances"] == 1 and n1["get_order"] == 1 and n1["delete"] == 0
          and b.n["place"] == 1 and b.n["get_order"] == 3 and b.n["live_orders"] == 0 and b.n["positions"] == 0,
          f"{n1} then {b.n}")
    _setup(EXIT_ET)
    b = CountingBroker()
    close_passes(b, record(), "runaway_fizzle: x", 1, [(0, 0.30, 0.32)])
    k = b.n["place"]
    check("M8b close, static book, one pass: per order one place, one cancel, <= 4 status reads, one book + one "
          "position read (r214's cap); no balance read; <= MAX_ORDERS_PER_TICK orders",
          1 <= k <= MO.MAX_ORDERS_PER_TICK and b.n["delete"] == k and b.n["get_order"] <= 4 * k
          and b.n["balances"] == 0 and b.n["live_orders"] == k and b.n["positions"] == k, f"{b.n}")
    _setup()
    b = CountingBroker()
    with bind(b, EE):
        CLOCK.market = Market(b, [(0, 3.40, 3.50), (5.0, 3.60, 3.70)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(signal(contract(3.40, 3.50)), 1)
    _again(b, 2)
    check("M8c (r184) the market moving away never re-prices the resting order (3.50 stays, no second post, one "
          "balance read)", b.n["balances"] == 1 and b.n["place"] == 1 and posts(b) == [_led(3.40, 3.50)], f"{b.n} posts {posts(b)}")


# ── M9 ───────────────────────────────────────────────────────────────────────
def m9():
    poll = float(getattr(config, "LIVE_FILL_POLL_SECONDS", 2.0))
    d = MO.MARK_ORDER_DEADLINE_S
    check("M9a MARK_ORDER_DEADLINE_S = 2 s, on the poll grid; MARK_QUOTE_MAX_AGE_S = 2 s",
          d == 2.0 and abs((d / poll) - round(d / poll)) < 1e-9 and MO.MARK_QUOTE_MAX_AGE_S == 2.0, f"{d} {poll}")
    src = open(os.path.join(ROOT, "execution/mark_order.py")).read()
    cfg = open(os.path.join(ROOT, "config.py")).read()
    sh = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    keys = re.findall(r"\bMARK_[A-Z_]+|\bPRICING\s*=|OT_MARK|OT_PRICING", cfg + sh)
    check("M9b no env / config / configure.sh key: mark_order reads no environment; config.py and configure.sh name "
          "no MARK_ / PRICING key", "environ" not in src and "getenv" not in src and not keys, f"{keys}")
    bad = []
    for b in [i / 100 for i in range(0, 60)]:
        for w in (0.01, 0.02, 0.05, 0.10, 0.25):
            a = round(b + w, 2)
            for side in ("buy", "sell"):
                p = MO.mark_limit(b, a, side, "SOFI")
                if p is None or p <= 0 or (side == "buy" and p > a + 1e-9) or (side == "sell" and b > 0 and p < b - 1e-9):
                    bad.append((side, b, a, p))
                m = (a + b) / 2
                if side == "buy" and p < m - 1e-9 and p != 0.01:
                    bad.append(("buy below mark", b, a, p))
                if side == "sell" and p > m + 1e-9 and p != 0.01:
                    bad.append(("sell above mark", b, a, p))
    try:
        MO.mark_limit(1.0, 1.1, "", "SOFI")
        side_ok = False
    except ValueError:
        side_ok = True
    check("M9c mark_limit: never past the opposite quote, never $0.00, a buy never below / a sale never above the mark "
          "(save the one-increment $0.00 exception); side required; unusable quotes -> None",
          not bad and side_ok and MO.mark_limit(1.0, 0.0, "buy") is None and MO.mark_limit(1.2, 1.1, "sell") is None,
          f"{bad[:6]} side_ok={side_ok}")


# ── M10 ──────────────────────────────────────────────────────────────────────
def m10():
    _setup(EXIT_ET)
    b = CountingBroker()
    b.hold(OCC, 5, 0.10)
    rec = record(contracts=5)
    seen = {"max_working": 0, "min_pos": 5}

    class Part(Market):
        def step(self, t):
            super().step(t)
            w = self.b.working()
            seen["max_working"] = max(seen["max_working"], len(w))
            if len(self.b.accepted) == 1 and w and self.b.order(w[0]).legs[0].fills == []:
                self.b.fill(w[0], 1.10, qty=3)                  # 3 of 5 at the mark; the rest never fills
            if len(self.b.accepted) == 2 and w:
                self.b.fill(w[0], 1.20)                         # the remainder: the broker fills it at 1.20
            seen["min_pos"] = min(seen["min_pos"], self.b.position(OCC))
    x = live_exit()
    with bind(b, XE):
        CLOCK.market = Part(b, [(0, 1.00, 1.20)])
        r = x._confirm_and_book_live_exit(rec, "hard_stop_20% pnl=-21.0%", 1.10)
        CLOCK.market.step(CLOCK.t)
    qty = [int(b.order(o).legs[0].quantity) for o in b.accepted]
    check("M10a 3 of 5 fill and the order dies: the remainder 2 re-posts at once in the same pass, books 5 at the "
          "weighted average, never two working, never short",
          getattr(r, "confirmed", False) and qty[:2] == [5, 2] and b.position(OCC) == 0 and seen["min_pos"] >= 0
          and seen["max_working"] <= 1 and abs(float(r.fill_price) - (3 * 1.10 + 2 * 1.20) / 5) < 1e-6,
          f"{r} qty {qty} pos {b.position(OCC)} seen {seen} posts {posts(b)}")

    _setup(EXIT_ET)
    b = CountingBroker()
    b.hold(OCC, 1, 0.10)
    b.script_place("lost")
    rec = record()
    x = live_exit()
    with bind(b, XE):
        CLOCK.market = Market(b, [(0, 1.00, 1.20)])
        r1 = x._confirm_and_book_live_exit(rec, "hard_stop_20% pnl=-21.0%", 1.10)
        p1 = b.n["place"]
        CLOCK.sleep(15.0)
        r2 = x._confirm_and_book_live_exit(rec, "hard_stop_20% pnl=-21.0%", 1.10)
    check("M10b a LOST close reply: ONE post that pass and nothing beside it; the next pass reads the book first "
          "(adopts / cancels), never two working, never short",
          p1 == 1 and not r1.confirmed and len(b.working()) <= 1 and b.position(OCC) >= 0 and b.n["live_orders"] >= 1,
          f"r1 {r1.detail!r} p1 {p1} r2 {r2.detail!r} n {b.n} working {b.working()} pos {b.position(OCC)}")


def main():
    print("check_mark_rapid")
    if MO is None:
        print("RED — execution/mark_order is absent")
        return 1
    for fn in (m1, m2, m3, m4, m5, m6, m7, m8, m9, m10):
        run(fn)
    RP.PRICING = "mark"
    PP.PRICING = "mark"
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — Runaway and PARK post rapid mark orders: no opener, no rungs, no bid; paper books the same price")
    return 0


if __name__ == "__main__":
    sys.exit(main())
