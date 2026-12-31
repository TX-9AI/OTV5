#!/usr/bin/env python3
"""
tests/check_oneshot_lead.py  v5.9
v5.9  2026-12-30  OTV5 r246 (FADE.3) — O13j's version pin follows paper_fill to v5.4 (the two-leg spread fill added beside
      the single-leg paths); its content pins are unchanged.
v5.8  2026-12-20  OTV5 r209 (ENTRY.12) — O14d RE-POINTED, NOT WEAKENED: _observer_slice's test is now
      `if _RP.ARMED or _RP.AUDIT:` (a pointer fire's candle audit keeps the slice calling fire_armed after a new tick
      disarms the matrix); still a dict test when nothing is staged or pending. Every other assertion unchanged.
v5.7  2026-12-17  OTV5 r205 (ARMED) — O14d RE-POINTED, NOT WEAKENED: main's slice_fn is now _observer_slice(state)
      (the ARMED fire first, then _tend_resting_entries(state, fills_only=True) exactly as before); O14d asserts that
      wiring, that _observer_slice does nothing but a dict test when nothing is staged (`if _RP.ARMED:`), and every
      assertion it made (zero broker calls over 15 s, 8 slices, has_resting() returns first) is unchanged.
v5.6  2026-12-16  OTV5 r203 (PAPER.4) — O13j's version pin follows paper_fill to v5.3 (the liquid-chain close); its
      content pins are unchanged.
v5.5  2026-12-15  OTV5 r199 — TEST CLOCK ONLY: setup() pins the fake clock's epoch (CLOCK.base) to the scenario's ET start,
      as now_et() already was. It was the real wall clock, so O5c went red whenever the suite ran inside the open bump
      (09:30-09:45 ET real time: the bump widened the limit past the RAN tape). No assertion changed or dropped.
v5.4  2026-12-11  OTV5 r188 (LEAD.4, THE HYBRID) — entries post lead_entry.lead_limit: a quote <= SPREAD_TIGHT_PCT 5% wide at
      r185's led_price exactly; wider at the price map's predicted MARK + half-spread x (CUSHION_MIN 0 + (CUSHION_MAX 0.8
      - CUSHION_MIN) x speed), speed = |v| / ATR_1m-per-s / SPEED_FULL 0.5 (FROZEN_V5), floor the mid, one tick under
      the ask above 2 ticks; no skip at any width. O2 / O5d / O6 / O9 / O11 / O14 read lead_limit; paper fills ride
      TAPE_DOWN. O3 re-written (the map on the map path; O3d the hybrid: 12-10 QQQ / SPX / TSLA priced exactly as r185).
      O12a-c keep r185's pins (the tight price); NEW O12d no open bump on the map path. NEW O15a-j: slow tape = the
      predicted mark; fast tape = mark + CUSHION_MAX x half-spread < ask; speed scales it; a 1-2 tick wide quote may
      post the ask; NEW O15k + pin: the wide cap (<= the fresh mid + WIDE_CAP_FRAC 0.5 x half-spread, down to the tick, on
      > 2-tick wide quotes; CVX fast 1.41); no skip (CVX 21.6% posts under the ask; the dormant skip branch still spends the fire if set); RAN
      not triggered at the post on a wide quote; the post line's components; the pin (> 5% wide, > 2 ticks: never >=
      the ask; the one-shot prices only through lead_limit); atr_per_s = FROZEN_V5 atr_s; the constants.
v5.3  2026-12-10  OTV5 r187 (LEAD.3) — NEW O14: a resting one-shot fill is booked within ONE ~2 s observer slice
      (fill_observers.sleep_observing slice_fn -> tend_resting(fills_only=True)), not on the next 15 s tick; the tick's
      tend afterwards books nothing more; a held _TEND_LOCK books nothing; zero broker calls when nothing rests; live: at
      most one get_order per slice while it rests, none past ONESHOT_MAX_REST_S, and no slice ever cancels.
v5.2  2026-12-10  OTV5 r186 (PAPER.2) — O6b: the resting paper buy is booked at the triggering quote's ask capped at its
      limit (min(limit, ask), paper_fill v5.2), not at the limit. NEW O13: a marketable paper order fills at the touch
      (buy above the ask -> the ask; the ask moving up but under the limit -> the new ask; the ask above the limit -> no
      fill; a sell mirrors at max(limit, bid); a close at the mark that is not marketable fills at the mark as before;
      the cancel race and the one-shot's later-tick booking carry the same price; paper_orders.posted stays the limit).
v5.1  2026-12-10  OTV5 r185 (LEAD.2) — NEW O12 pins Q90_INDEX 0.020 / Q90_EQUITY 0.027 / OPEN_BUMP 0.010 / 0.020 and the
      half-open 09:30:00-09:44:59 ET window on a winter (EST) and a summer (EDT) date, and that led_price applies it;
      expected led prices are computed at the fake clock's own time (the bump depends on the time of day).
v5.0  2026-12-10  OTV5 r184 (LEAD.1) — new. ONE SHOT, ONE KILL: A FRESH QUOTE, A LED PRICE, ONE RESTING ENTRY ORDER.
      The operator, 2026-12-10: "Stop fucking bidding on stale quotes. We are supposed to be leading the mark. One shot,
      one kill." / "Lead it and let it rest. Don't chase it. Don't cancel it unless it's not coming back." / "Lead it
      precisely." / "A few cents over on 2 SPX contracts is better than 2 bucks chasing it."
DRIVEN THROUGH THE REAL PATHS (EntryEngine._place_single_leg -> _oneshot_entry / tend_resting, live against
tests/broker_harness via check_mark_rapid's harness and fake clock; paper through execution/paper_fill).
  O1  a stale quote posts NOTHING: a quote whose store is not current within MAX_QUOTE_AGE_S (and stays so for
      FRESH_WAIT_S) -> no order, zero broker calls; a contract whose own newest quote is over QUOTE_HARD_CAP_S -> none
  O2  a fresh quote posts exactly ONE led order (live and paper the same price), LIMIT, at lead_entry.lead_limit
  O3  r188 led price: the predicted MARK moves with delta x (underlying + v x L - underlying at the quote) + 1/2 gamma
      dU^2; rounded UP to the tick; floor the mid; cap one tick under the ask; r185 exactly on <= 5% wide quotes (the hybrid)
  O4  a miss is never re-posted or re-priced: the order rests through more asks of the fire and a moving tape; after
      a cancel the fire is SPENT (nothing posts while the plan keeps asking; PIN_IDLE_S idle = a new fire)
  O5  cancels only when not coming back: THESIS (the plan stopped asking ASK_GRACE_S), WINDOW (entry window ended),
      TIMEOUT (ONESHOT_MAX_REST_S 60 s), RAN (predicted mark > limit x (1 + RUNAWAY_PCT 5%): at once, no late fills);
      a fill in the cancel race is booked
  O6  paper strict fill: only quotes RECEIVED after the post fill (the priced-on quote never fills its own order);
      a resting paper order filled on a later tick is booked by tend_resting
  O7  the feed: _flush_marks writes chain_marks + marks_flush between flushes; a Greeks upsert no longer moves a quote's
      updated_epoch; lead_entry.known_through reads marks_flush; mark_order.stream_epoch == known_through
  O8  no config / env / configure.sh key; constants in code
  O9  a resting fill booked on a later tick goes through main._post_entry_fill (the immediate fill's path) and its
      trade row equals the enter()-booked one; enter() books the fire's contract, not a re-pick
  O10 while an entry rests, no other entry posts on the box
  O11 a live partial fill on the resting order: remainder cancelled, filled quantity booked and armed at once
  O12 r185's buffer constants and open-bump window (EST and EDT), applied by led_price (the r188 fallback); O12d no
      open bump on the map path
  O13 r186: a marketable paper order fills at the touch of the quote that triggers it - min(limit, ask) for a buy,
      max(limit, bid) for a sell - in rest(), settle() and the one-shot's booking; the trigger rules are unchanged
  O14 r187: a resting fill is booked inside the end-of-tick sleep's first ~2 s slice (paper and live), once; zero
      broker calls with nothing resting; live <= 1 get_order per slice while resting; cancels stay on the tick
  O15 r188: > 5% wide: lead from the map, the tape's speed and the quote's width; never >= the ask above 2 ticks; no skip
Red on r181 (119a0a7): every section (no execution/lead_entry). No broker is reached.
Run:  python3 tests/check_oneshot_lead.py   (needs the venv's tastytrade)
"""
import datetime as _dt
import os
import re
import sqlite3
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import tempfile                                                 # noqa: E402
_TD = tempfile.mkdtemp(prefix="check_oneshot_lead.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "SOFI"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_mark_rapid as H                                # the harness: clock, market, broker
    from execution import lead_entry as LE
    from execution import paper_fill as PF
except SystemExit:
    print("NOT RUN - tests/check_mark_rapid could not import its harness")
    sys.exit(2)
except Exception as exc:                                        # noqa: BLE001
    print(f"RED - execution/lead_entry missing: {type(exc).__name__}: {exc}")
    sys.exit(1)
EE, STREAM, CLOCK = H.EE, H.STREAM, H.CLOCK


def _qs():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, "
              "event_time REAL, sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, "
              "ask_time REAL, ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    return c


def qs_add(sym, t, b, a):
    c = _qs()
    c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES (?,?,?,?)",
              (sym, CLOCK.base + t, b, a))
    c.commit()
    c.close()


class Tape(H.Market):
    """H.Market that also stores every quote step in quote_series (the paper strict tape)."""
    def step(self, t):
        super().step(t)
        q = self.quote(t)
        if q is not None:
            qs_add(STREAM, t, q[0], q[1])


def setup(start=H.ENTRY_ET):
    H._setup(start)
    # v5.5 (r199): ONE CLOCK. H._setup pins now_et() to `start` but leaves CLOCK.base at the REAL wall clock, so every
    # epoch the product reads (time.time() -> lead_entry.q90_for -> in_open_bump) was today's wall time, not `start`.
    # Between 09:30 and 09:45 ET real time the open bump widened the limit and O5c's 3.75 / 3.85 tape no longer ran
    # 5% past it (red on r198 / r199 at 09:40 ET 2026-12-15, green before 09:30). The epoch is now `start` itself.
    H.CLOCK.base = start.timestamp()
    c = _qs()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()


# r188 (LEAD.4): a slow tape posts at the predicted mark (3.45 on 3.40 / 3.50), so a paper fill needs the ask to come
# down to it: the priced-on 3.40 / 3.50, then 3.40 / 3.45 received 0.5 s after the post.
TAPE_DOWN = [(0, 3.40, 3.50), (0.5, 3.40, 3.45)]


def book(**kw):
    d = dict(sym=STREAM, bid=3.40, ask=3.50, q_rx=1000.0, delta=0.0, gamma=0.0, known=1000.0, u=None, u_rx=None,
             u_at_q=None, v=0.0)
    d.update(kw)
    return NS(**d)


def live_call(b, q):
    with H.bind(b, EE):
        return EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(q[0], q[1])), 1)


# ── O1 ──
def o1():
    setup()
    b = H.CountingBroker()
    H.set_quote(STREAM, 3.40, 3.50, epoch=CLOCK.time() - 1.0)      # received 1 s ago, nothing newer stored since
    r = live_call(b, (3.40, 3.50))
    check("O1a a quote whose store is not current within 0.5 s (and stays so for the 1 s wait) posts NOTHING, zero "
          "broker calls", r == (None, "", 0) and b.calls() == 0 and CLOCK.t <= LE.FRESH_WAIT_S + 0.11,
          f"{r} {b.n} t {CLOCK.t}")
    setup()
    b = H.CountingBroker()
    H.set_quote(STREAM, 3.40, 3.50, epoch=CLOCK.time() - 5.0)
    H.set_quote(".OTHER", 1.0, 1.1)                                   # the store is current (another row fresh)
    r = live_call(b, (3.40, 3.50))
    check("O1b the contract's own newest quote 5 s old (over QUOTE_HARD_CAP_S) posts nothing on a current store",
          r == (None, "", 0) and b.calls() == 0, f"{r} {b.n}")
    ok1 = LE.fresh(book(q_rx=999.9, known=999.8), 1000.0)[0]
    ok2 = not LE.fresh(book(q_rx=998.0, known=999.0), 1000.0)[0]
    ok3 = LE.fresh(book(q_rx=998.0, known=999.7), 1000.0)[0]
    ok4 = not LE.fresh(None, 1000.0)[0]
    check("O1c lead_entry.fresh: 0.1 s fresh; store current only to 1 s ago stale; an unchanged 2 s quote on a store "
          "current to 0.3 s fresh; no book stale", ok1 and ok2 and ok3 and ok4, f"{ok1} {ok2} {ok3} {ok4}")


# ── O2 ──
def o2():
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.50)])
        r = EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    want = LE.lead_limit(book(), CLOCK.time(), "SOFI")[0]
    check("O2a a fresh quote posts exactly ONE LIMIT order at lead_entry.led_price (it rests: one working order)",
          r == (None, "", 0) and H.posts(b) == [want] and b.types == ["Limit"] and len(b.working()) == 1,
          f"{r} posts {H.posts(b)} want {want}")
    setup()
    with H.bind(H.CountingBroker(), EE):
        CLOCK.market = H.Market(H.CountingBroker(), [(0, 3.40, 3.50)])
        EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    pr = [round(x.limit, 4) for x in EE._RESTING.values()]
    check("O2b paper posts the same ONE price", pr == [want], f"{pr} want {want}")


# ── O3 ──
def _inc(bid, ask, px=None):
    from execution.entry_ladder import _increment
    return _increment("SOFI", (bid + ask) / 2.0 if px is None else px, bid, ask)


def _up(px, inc):
    import math
    return round(math.ceil(px / inc - 1e-9) * inc, 4)


def o3():
    keep3 = LE.SPREAD_TIGHT_PCT
    LE.SPREAD_TIGHT_PCT = 0.0                                   # O3a / O3b read the MAP path on a 3.40 / 3.50 quote
    try:
        _o3_map()
    finally:
        LE.SPREAD_TIGHT_PCT = keep3
    _o3_rest()


def _o3_map():
    inc = _inc(3.40, 3.50)
    up = LE.lead_limit(book(delta=0.5, u=13.04, u_rx=1000.0, u_at_q=13.00, v=0.0), 1000.0, "SOFI")
    upv = LE.lead_limit(book(delta=0.5, u=13.04, u_rx=1000.0, u_at_q=13.00, v=0.02), 1000.0, "SOFI")
    pmv = 3.45 + 0.5 * ((13.04 + LE.VELOCITY_GAIN * 0.02 * LE.ORDER_LATENCY_S) - 13.00)
    check("O3a r188 THE MAP: the predicted MARK moves with delta x (the underlying at send + VELOCITY_GAIN x v x L - "
          "the underlying at the quote): v 0 -> 3.45 + 0.5 x 0.04 = 3.47; v 0.02/s -> 3.45 + 0.5 x (0.04 + gain x 0.04); "
          "no ATR = speed 0 = no cushion",
          up[2] == "POST" and abs(up[0] - 3.47) < 1e-9 and abs(upv[0] - min(_up(pmv, inc), 3.49, _wcap(3.40, 3.50, inc))) < 1e-9
          and "map: u at send" in up[1], f"{up} {upv} pmv {pmv} inc {inc}")
    down = LE.lead_limit(book(delta=0.5, u=12.0, u_rx=1000.0, u_at_q=13.0, v=0.0), 1000.0, "SOFI")[0]
    ceil = LE.lead_limit(book(delta=0.9, u=20.0, u_rx=1000.0, u_at_q=13.0, v=0.0), 1000.0, "SOFI")[0]
    cap = 3.50 if round(0.10 / inc) <= LE.CAP_AT_ASK_TICKS else min(round(3.50 - inc, 4), _wcap(3.40, 3.50, inc))
    check("O3b floor at the fresh mid (an underlying that fell): 3.45; a predicted mark past the ask is CAPPED (one "
          "tick under the ask, then the wide cap mid + 0.5 x half-spread, on a > 2-tick spread: 3.47)", down == 3.45 and ceil == cap and ceil < 3.50 + 1e-9,
          f"floor {down} ceil {ceil} cap {cap}")


def _o3_rest():
    g = LE.predicted_mark(book(delta=0.5, gamma=0.1, u=14.0, u_rx=1000.0, u_at_q=13.0, v=0.0))
    check("O3c gamma: + 1/2 gamma dU^2 on the mark (3.45 + 0.5 + 0.05 = 4.00)", abs(g - 4.00) < 1e-9, f"{g}")
    fx = [book(bid=2.25, ask=2.26, delta=0.28, u=648.22, u_at_q=648.0, v=0.147),        # QQQ 12-10
          book(bid=17.60, ask=17.80, delta=-0.26, u=6718.0, u_at_q=6718.475, v=-0.167),   # SPX 12-10
          book(bid=4.95, ask=5.10, delta=0.45, u=440.005, u_at_q=440.0, v=0.116),         # TSLA 12-10
          book(bid=3.40, ask=3.50)]
    on = [(LE.lead_limit(b, 1000.0, "QQQ"), LE.led_price(b, 1000.0, "QQQ")[0], LE.spread_pct(b)) for b in fx]
    wide = LE.lead_limit(book(bid=1.30, ask=1.49), 1000.0, "SOFI")[1]
    keep = LE.SPREAD_TIGHT_PCT
    try:
        LE.SPREAD_TIGHT_PCT = 0.0
        off = [LE.lead_limit(b, 1000.0, "SOFI")[1].startswith("lead: mid") for b in fx]
    finally:
        LE.SPREAD_TIGHT_PCT = keep
    ok_on = all(r[2] <= 0.05 and r[0][0] == r[1] and r[0][1].startswith("r185 TIGHT") for r in on)
    check("O3d THE HYBRID: SPREAD_TIGHT_PCT 0.05 - the 12-10 QQQ / SPX / TSLA quotes and 3.40 / 3.50 (all <= 5% wide) "
          "are priced EXACTLY as r185's led_price (arrival ask + q90 [+ bump], floor mid, ceiling); a wider quote is "
          "map-led; 0.0 = map-led everywhere", LE.SPREAD_TIGHT_PCT == 0.05 and ok_on and wide.startswith("lead: mid")
          and all(off), f"on {[(r[0][0], r[1], round(r[2], 4)) for r in on]} off {off}")
    v = LE.velocity([(0.0, 10.0), (1.0, 10.1), (2.0, 10.2), (2.5, 15.0), (3.0, 10.3), (4.0, 10.4)], 4.0)
    check("O3e velocity is the median of >= 1 s slopes (one bad tick does not move it): ~0.1 / s", abs(v - 0.1) < 0.05,
          f"{v}")


# ── O4 ──
def _ask_again(b, n, paper=False):
    out = []
    for _ in range(n):
        CLOCK.sleep(15.0)
        with H.bind(b, EE):
            q = CLOCK.market.quote(CLOCK.t)
            out.append(EE.EntryEngine(paper_trading=paper)._place_single_leg(H.signal(H.contract(q[0], q[1])), 1))
    return out


def o4():
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.50), (3.0, 3.50, 3.60), (20.0, 3.55, 3.65)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    _ask_again(b, 3)
    check("O4a a miss on a tape drifting up (under the 5% RAN line) is NEVER re-posted or re-priced: one post over four "
          "asks (45 s)",
          len(H.posts(b)) == 1 and b.n["delete"] == 0, f"posts {H.posts(b)} {b.n}")
    # cancel by THESIS, then the fire is spent
    CLOCK.sleep(25.0)
    with H.bind(b, EE):
        EE.EntryEngine(paper_trading=False).tend_resting()
    _ask_again(b, 2)
    check("O4b after a cancel the fire is SPENT: the plan asking again posts nothing", len(H.posts(b)) == 1
          and b.n["delete"] == 1 and not EE._RESTING, f"posts {H.posts(b)} {b.n}")
    CLOCK.sleep(EE.PIN_IDLE_S + 1.0)
    _ask_again(b, 1)
    check("O4c idle PIN_IDLE_S = a new fire: it may post ONE new order", len(H.posts(b)) == 2, f"posts {H.posts(b)}")


# ── O5 ──
def o5():
    res = {}
    # THESIS
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.50), (1.0, 3.60, 3.70)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
        CLOCK.sleep(EE.ASK_GRACE_S + 1)
        EE.EntryEngine(paper_trading=False).tend_resting()
    res["thesis"] = (b.n["delete"], not EE._RESTING, list(EE._SPENT.values())[0]["why"] if EE._SPENT else "")
    # WINDOW: Runaway's window ends at RUNAWAY_END
    setup(_dt.datetime(2026, 12, 4, 10, 29, 50, tzinfo=H._ET))
    b2 = H.CountingBroker()
    with H.bind(b2, EE):
        CLOCK.market = H.Market(b2, [(0, 3.40, 3.50), (1.0, 3.60, 3.70)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    _ask_again(b2, 1)
    res["window"] = (b2.n["delete"], list(EE._SPENT.values())[0]["why"] if EE._SPENT else "")
    # RAN: the predicted mark more than 5% over the limit -> cancelled at once (no late fills)
    setup()
    b3 = H.CountingBroker()
    with H.bind(b3, EE):
        CLOCK.market = H.Market(b3, [(0, 3.40, 3.50), (1.0, 3.75, 3.85)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    _ask_again(b3, 1)
    res["ran"] = (b3.n["delete"], list(EE._SPENT.values())[0]["why"] if EE._SPENT else "", CLOCK.t)
    # TIMEOUT: a static book under the limit's reach, the plan still asking: cancelled at 60 s, not before
    setup()
    b5 = H.CountingBroker()
    with H.bind(b5, EE):
        CLOCK.market = H.Market(b5, [(0, 3.40, 3.70)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)
    _ask_again(b5, 3)
    d45 = b5.n["delete"]
    _ask_again(b5, 1)
    res["timeout"] = (d45, b5.n["delete"], list(EE._SPENT.values())[0]["why"] if EE._SPENT else "")
    check("O5a THESIS: the plan stopped asking ASK_GRACE_S -> cancelled ONE_SHOT_GONE_THESIS, the fire spent",
          res["thesis"][0] == 1 and res["thesis"][1] and res["thesis"][2] == "ONE_SHOT_GONE_THESIS", f"{res['thesis']}")
    check("O5b WINDOW: the entry window ended -> ONE_SHOT_GONE_WINDOW", res["window"] == (1, "ONE_SHOT_GONE_WINDOW"),
          f"{res['window']}")
    check("O5c RAN: the predicted mark more than 5% of premium over the limit -> ONE_SHOT_GONE_RAN at the next read "
          "(no 60 s wait, no late fill)", res["ran"][:2] == (1, "ONE_SHOT_GONE_RAN") and res["ran"][2] <= 16.0,
          f"{res['ran']}")
    check("O5e TIMEOUT: not filled within ONESHOT_MAX_REST_S (60 s) -> ONE_SHOT_GONE_TIMEOUT (not at 45 s)",
          res["timeout"] == (0, 1, "ONE_SHOT_GONE_TIMEOUT") and EE.ONESHOT_MAX_REST_S == 60.0
          and EE.RUNAWAY_PCT == 0.05, f"{res['timeout']}")
    # a fill in the cancel race is booked
    setup()
    b4 = H.CountingBroker()
    lim = LE.lead_limit(book(), CLOCK.time(), "SOFI")[0]
    with H.bind(b4, EE):
        CLOCK.market = H.Market(b4, [(0, 3.40, 3.50)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
        oid = b4.working()[0]
        CLOCK.sleep(EE.ASK_GRACE_S + 1)
        b4.fill(oid, lim)
        recs = EE.EntryEngine(paper_trading=False).tend_resting()
    check("O5d a resting live order filled between reads is BOOKED by tend_resting (one record, the broker's price)",
          len(recs) == 1 and abs(float(recs[0].get("entry_premium")) - lim) < 1e-9 and not EE._RESTING,
          f"{[r.get('entry_premium') for r in recs]} {b4.n}")


# ── O6 ──
def o6():
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = Tape(b, TAPE_DOWN)
        lim = LE.lead_limit(book(), CLOCK.time(), "SOFI")[0]
        r = EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    check("O6a the paper order does NOT fill on the quote it was priced on (received at / before the post)",
          r == (None, "", 0) and len(EE._RESTING) == 1, f"{r}")
    with H.bind(b, EE):
        CLOCK.sleep(15.0)
        recs = EE.EntryEngine(paper_trading=True).tend_resting()
    want = min(lim, 3.45)                                          # r186: the triggering ask, capped at the limit
    check("O6b ... and is filled by the first quote RECEIVED after it (ask <= limit) and booked on the next tick at "
          "min(limit, that ask)",
          len(recs) == 1 and abs(float(recs[0].get("entry_premium")) - want) < 1e-9 and b.calls() == 0,
          f"{[x.get('entry_premium') for x in recs]} want {want} (limit {lim}) calls {b.calls()}")
    src = open(os.path.join(ROOT, "execution", "paper_fill.py")).read()
    check("O6c paper_fill.quotes_between reads quote_series only (no chain_marks row); rest() has no read-1 fill on the "
          "priced-on quote", "FROM chain_marks WHERE streamer_symbol" not in src and "marketable at the post" not in src)


# ── O7 ──
def o7():
    from data import candle_feed as CF
    path = os.path.join(_TD, "feed_o7.db")
    st = CF.FeedStore(path)
    st.upsert_chain_quotes([(".X", 1.0, 1.1, 100.0)])
    st.upsert_chain_greeks([(".X", 0.5, 0.01, -0.1, 0.1, 0.3, 200.0)])
    st.commit()
    r = sqlite3.connect(path).execute("SELECT bid, ask, delta, updated_epoch FROM chain_marks WHERE streamer_symbol='.X'"
                                      ).fetchone()
    check("O7a a Greeks upsert keeps the quote's updated_epoch (100, not 200) and still writes delta",
          r == (1.0, 1.1, 0.5, 100.0), f"{r}")
    feed = CF.CandleFeed.__new__(CF.CandleFeed)
    feed.store = st
    feed._quotes_buf = {".Y": (".Y", 2.0, 2.1, 300.0)}
    n = feed._flush_marks()
    c = sqlite3.connect(path)
    y = c.execute("SELECT bid, ask, updated_epoch FROM chain_marks WHERE streamer_symbol='.Y'").fetchone()
    mf = c.execute("SELECT start_epoch, n_quotes FROM marks_flush WHERE id = 1").fetchone()
    check("O7b _flush_marks writes the buffered quote to chain_marks and stamps marks_flush (n 1); the buffer empties",
          n == 1 and y == (2.0, 2.1, 300.0) and mf and mf[1] == 1 and not feed._quotes_buf, f"{n} {y} {mf}")
    check("O7c lead_entry.known_through reads marks_flush; mark_order.stream_epoch is the same instant",
          abs(LE.known_through(path) - mf[0]) < 1e-9 and abs(H.MO.stream_epoch(path) - mf[0]) < 1e-9,
          f"{LE.known_through(path)} {mf}")
    src = open(os.path.join(ROOT, "data", "candle_feed.py")).read()
    check("O7d the run loop waits on candles at most MARKS_INTERVAL_S (0.25 s) and writes marks between flushes",
          CF.MARKS_INTERVAL_S == 0.25 and "timeout=MARKS_INTERVAL_S" in src and "self._flush_marks()" in src)


# ── O8 ──
def o8():
    cfg = open(os.path.join(ROOT, "config.py")).read()
    sh = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    le = open(os.path.join(ROOT, "execution", "lead_entry.py")).read()
    keys = re.findall(r"MAX_QUOTE_AGE|RUNAWAY_PCT|ONESHOT_MAX_REST|Q90_|ASK_GRACE|ORDER_LATENCY|OT_LEAD|OT_ONESHOT", cfg + sh)
    check("O8 no config / env / configure.sh key; lead_entry reads no environment; MAX_QUOTE_AGE_S = 0.5",
          not keys and "environ" not in le and "getenv" not in le and LE.MAX_QUOTE_AGE_S == 0.5, f"{keys}")


# ── O9 ── a resting fill takes the immediate fill's post-fill path and writes the same trade row
def _rows(tid):
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM trades WHERE trade_id = ?", (tid,)).fetchone()
    c.close()
    return dict(r) if r else None


def o9():
    sizing = NS(contracts=1, total_cost=356.0)
    recs = {}
    for how in ("enter", "tend"):
        setup()
        b = H.CountingBroker()
        got = []
        eng = EE.EntryEngine(paper_trading=True)
        with H.bind(b, EE):
            CLOCK.market = Tape(b, TAPE_DOWN)
            eng._post_fill_hook = got.append
            first = eng.enter(H.signal(H.contract(3.40, 3.50)), sizing)
            eng._post_fill_hook = None
            CLOCK.sleep(15.0)
            if how == "enter":                                  # the fire asks again: enter() finds the fill
                rec = eng.enter(H.signal(H.contract(3.30, 3.40)), sizing)   # (a re-pick: the booking names the fire)
                left = []
            else:                                               # the plan did not ask: the tick's tend books it
                left = eng.tend_resting()
                rec = got[0] if got else None
        recs[how] = (first, rec, got, left)
    e, t = recs["enter"][1], recs["tend"][1]
    ok = e is not None and t is not None and recs["tend"][2] and not recs["tend"][3] and recs["enter"][0] is None
    re_, rt = (_rows(e.get("trade_id")) if e else None), (_rows(t.get("trade_id")) if t else None)
    skip = {"id", "trade_id", "entry_time", "entry_fire_ts", "entry_submit_ts", "entry_fill_ts", "entry_latency_ms",
            "entry_submit_latency_ms", "entry_order_id", "created_at", "updated_at", "ts", "entry_ts", "order_id"}
    diff = {k: (re_[k], rt.get(k)) for k in (re_ or {}) if k not in skip and re_[k] != (rt or {}).get(k)} \
        if re_ and rt else {"missing": (re_ is None, rt is None)}
    check("O9a a resting fill booked by tend_resting goes through the SAME post-fill hook (main._post_entry_fill) "
          "and nothing is left for the bare hand-over", bool(ok), f"{recs}")
    check("O9b its trade row is identical to the fill booked by enter() (same contract, premium, stop / target, plan "
          "columns; ids and times aside), and the enter() path books the FIRE's contract, not a re-pick",
          ok and not diff and e.get("option_symbol") == H.OCC and e.get("stop_premium") is not None, f"{diff}")
    msrc = open(os.path.join(ROOT, "main.py")).read()
    check("O9c main: enter()'s fill and the resting fill share _post_entry_fill (snapshots, position manager = stops / "
          "thesis / exit plan armed, entry alert, journal)",
          "_post_entry_fill(record, signal, ctx, state, sizing, _sigj, additive, _walled)" in msrc
          and "_post_entry_fill(rec, _s, _c, state, _z, _j, _a, _w)" in msrc and "entry_eng._post_fill_hook = (" in msrc)


# ── O10 ── one working entry per box
def o10():
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.50)])
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
        r = EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50), "PARK"), 1)
        H.RP.PRICING = "ladder"                                 # a ladder entry is blocked too
        r2 = EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
        H.RP.PRICING = "mark"
    check("O10 while a Runaway entry rests, a PARK entry (and any ladder entry) on the box posts nothing - one place "
          "call in all", r == (None, "", 0) and r2 == (None, "", 0) and b.n["place"] == 1
          and "resting on this box" in EE.resting_block(False), f"{r} {r2} {b.n}")


# ── O11 ── a partial fill on a resting live order
def o11():
    setup()
    b = H.CountingBroker()
    lim = LE.lead_limit(book(), CLOCK.time(), "SOFI")[0]
    got = []
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.50)])
        eng = EE.EntryEngine(paper_trading=False)
        eng._post_fill_hook = got.append
        eng._place_single_leg(H.signal(H.contract(3.40, 3.50)), 5)
        eng._post_fill_hook = None
        oid = b.working()[0]
        b.fill(oid, lim, qty=3)
        CLOCK.sleep(15.0)
        left = eng.tend_resting()
    rec = got[0] if got else None
    check("O11 a partial (3 of 5) on the resting order: the remainder is cancelled at once, the 3 are BOOKED and handed "
          "to the post-fill path (stops armed on 3); nothing left working, the position is 3",
          rec is not None and int(rec.get("contracts")) == 3 and not b.working() and b.position(H.OCC) == 3
          and b.n["delete"] == 1 and not left and not EE._RESTING, f"rec {rec and rec.get('contracts')} {b.n} "
          f"working {b.working()} pos {b.position(H.OCC)}")


# ── O12 ── r185 (LEAD.2): the buffer and the open bump - kept for the r185 fallback (SPREAD_TIGHT_PCT > 0)
def o12():
    from datetime import datetime
    from utils.time_utils import ET
    vals = (LE.Q90_INDEX, LE.Q90_EQUITY, LE.OPEN_BUMP_INDEX, LE.OPEN_BUMP_EQUITY, LE.OPEN_BUMP_ET)
    check("O12a constants: Q90_INDEX 0.020, Q90_EQUITY 0.027, OPEN_BUMP_INDEX 0.010, OPEN_BUMP_EQUITY 0.020, window "
          "[09:30:00, 09:45:00) ET", vals == (0.020, 0.027, 0.010, 0.020, ((9, 30, 0), (9, 45, 0))), f"{vals}")

    def ep(y, mo, d, h, mi, se):
        return ET.localize(datetime(y, mo, d, h, mi, se)).timestamp()
    bad = []
    for (y, mo, d) in ((2026, 12, 10), (2026, 7, 15), (2026, 3, 9), (2026, 11, 2)):   # EST, EDT, after both DST shifts
        for (h, mi, se), want in (((9, 29, 59), False), ((9, 30, 0), True), ((9, 44, 59), True), ((9, 45, 0), False),
                                  ((14, 30, 0), False)):
            t = ep(y, mo, d, h, mi, se)
            got = LE.in_open_bump(t)
            qe, qi = LE.q90_for("SOFI", t), LE.q90_for("SPX", t)
            we = 0.027 + (0.020 if want else 0.0)
            wi = 0.020 + (0.010 if want else 0.0)
            if got != want or abs(qe - we) > 1e-12 or abs(qi - wi) > 1e-12:
                bad.append(((y, mo, d, h, mi, se), got, qe, qi))
    check("O12b the bump applies 09:30:00-09:44:59 ET only (not 09:29:59, not 09:45:00), on EST and EDT dates; equity "
          "0.047 / index 0.030 inside, 0.027 / 0.020 outside; q90_for without a time = no bump", not bad
          and LE.q90_for("SOFI") == 0.027 and LE.q90_for("QQQ") == 0.020, f"{bad}")
    t_in, t_out = ep(2026, 12, 10, 9, 35, 0), ep(2026, 12, 10, 10, 5, 0)
    b = book(bid=3.40, ask=3.50)
    p_in, p_out = LE.led_price(b, t_in, "SOFI")[0], LE.led_price(b, t_out, "SOFI")[0]
    check("O12c led_price applies it: SOFI 3.40 / 3.50 -> 3.50 + 0.047 x 3.45 = 3.67 at 09:35 ET, 3.50 + 0.027 x 3.45 "
          "= 3.60 at 10:05 ET", (p_in, p_out) == (3.67, 3.60), f"{p_in} {p_out}")
    bad = []
    for bk in (book(bid=3.40, ask=3.70), book(bid=1.30, ask=1.49, v=0.02, atr_s=0.01),
               book(bid=0.18, ask=0.19, v=0.2, atr_s=0.05)):
        p_in, p_out = LE.lead_limit(bk, ep(2026, 12, 10, 9, 35, 0), "SOFI")[0], \
            LE.lead_limit(bk, ep(2026, 12, 10, 10, 5, 0), "SOFI")[0]
        if p_in != p_out:
            bad.append((bk.bid, bk.ask, p_in, p_out))
    check("O12d r188: no open bump on the MAP path (> 5% wide quotes) - the same quote and tape price the same at 09:35 "
          "ET and 10:05 ET", not bad, f"{bad}")


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


# ── O13 ── (r186 PAPER.2: a marketable paper order fills at the touch, never worse than its limit)
def _rest13(side, posted, path, q_at_post, deadline=2.0):
    """paper_fill.rest on the fake clock against quote_series events at (t from now, bid, ask); a miss is settled."""
    setup()
    t0 = CLOCK.t
    for t, b, a in path:
        qs_add(STREAM, t0 + t, b, a)
    out = PF.rest(side, posted, q_at_post, deadline, streamer_symbol=STREAM, clock=CLOCK)
    if not out.filled and out.window is not None:
        out = PF.settle(out.window, CLOCK, wait=True) or out
    return out


def o13():
    u = [PF.fill_price("buy", 2.40, 2.20, 2.26) == 2.26, PF.fill_price("buy", 2.40, 2.30, 2.40) == 2.40,
         PF.fill_price("sell", 1.15, 1.20, 1.25) == 1.20, PF.fill_price("sell", 1.10, 1.10, 1.20) == 1.10,
         PF.fill_price("buy", 2.40, 2.20, None) == 2.40, PF.fill_price("sell", 1.15, 0.0, 1.25) == 1.15]
    try:
        PF.fill_price("", 1.0, 1.0, 1.1)
        u.append(False)
    except ValueError:
        u.append(True)
    check("O13a fill_price: a buy at min(limit, ask), a sell at max(limit, bid); an unreadable touch keeps the limit; "
          "a bad side raises", all(u), f"{u}")
    o = _rest13("buy", 2.40, [(-0.3, 2.20, 2.26), (0.6, 2.20, 2.26)], (2.20, 2.26))
    check("O13b a buy limit 2.40 ABOVE the ask (2.26) fills at the ask 2.26, not at 2.40 (QQQ 12-10)",
          o.filled and abs(o.fill_price - 2.26) < 1e-9 and "@ 2.26 (limit 2.40" in o.detail, f"{o}")
    o = _rest13("buy", 2.40, [(-0.3, 2.20, 2.26), (0.4, 2.27, 2.33), (1.1, 2.18, 2.24)], (2.20, 2.26))
    check("O13c the ask moves UP to 2.33 but stays under the limit: the first post-time quote (2.33) triggers and fills "
          "it at 2.33 - not the priced-on 2.26, not the later 2.24, not the limit",
          o.filled and abs(o.fill_price - 2.33) < 1e-9 and abs(o.seconds - 0.4) < 1e-6, f"{o}")
    o = _rest13("buy", 2.40, [(-0.3, 2.20, 2.26), (0.5, 2.38, 2.45), (1.5, 2.40, 2.50)], (2.20, 2.26))
    check("O13d the ask ABOVE the limit (2.45, 2.50 over 2.40) through the rest and the cancel race: NO fill",
          not o.filled and getattr(o, "fill_price", None) is None, f"{o}")
    o = _rest13("buy", 2.40, [(-0.3, 2.20, 2.26), (0.5, 2.38, 2.45), (1.2, 2.30, 2.36), (1.6, 2.20, 2.25)],
                (2.20, 2.26))
    check("O13e the ask above the limit, then 2.36: the first quote that reaches it (2.36 at +1.2 s) fills at 2.36",
          o.filled and abs(o.fill_price - 2.36) < 1e-9 and abs(o.seconds - 1.2) < 1e-6, f"{o}")
    o = _rest13("sell", 1.15, [(-0.3, 1.10, 1.20), (0.7, 1.20, 1.25)], (1.10, 1.20))
    check("O13f sell mirror: a sell limit 1.15 BELOW the bid (1.20) fills at the bid 1.20",
          o.filled and abs(o.fill_price - 1.20) < 1e-9, f"{o}")
    o = _rest13("sell", 1.15, [(-0.3, 1.10, 1.20), (0.7, 1.12, 1.20), (1.4, 1.14, 1.22)], (1.10, 1.20))
    check("O13g sell mirror: the bid under the limit (1.12, 1.14 < 1.15): NO fill", not o.filled, f"{o}")
    o = _rest13("sell", 1.10, [(-0.3, 1.00, 1.20), (0.9, 1.10, 1.20)], (1.00, 1.20))
    o2 = _rest13("buy", 3.45, [(-0.3, 3.40, 3.50), (0.9, 3.40, 3.45)], (3.40, 3.50))
    check("O13h a close / entry at the MARK that is not marketable is unchanged: a sell at the mark 1.10 fills at 1.10 "
          "when the bid reaches 1.10; a buy at 3.45 at 3.45 when the ask comes down to it",
          o.filled and abs(o.fill_price - 1.10) < 1e-9 and o2.filled and abs(o2.fill_price - 3.45) < 1e-9,
          f"{o} / {o2}")
    setup()
    w = NS(side="buy", posted=2.40, t_post=CLOCK.time(), t_cancel=CLOCK.time() + 2.0, sym=STREAM)
    qs_add(STREAM, CLOCK.t + 1.9, 2.30, 2.35)
    ph = PF.settle(w, CLOCK, wait=False)
    check("O13i the cancel race (settle) books the same price: a buy 2.40 touched by 2.35 inside its window -> 2.35",
          ph is not None and abs(ph.fill_price - 2.35) < 1e-9, f"{ph}")
    pf = open(os.path.join(ROOT, "execution", "paper_fill.py")).read()
    ee = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    xe = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    check("O13j no paper path books the posted limit: the one-shot (_tend / _cancel) and _paper_fill_single return the "
          "outcome's fill_price; _paper_close_strict books it; paper_fill.record still writes posted = the limit",
          "return r.limit, r.oid, r.contracts" not in ee and "net_price=r.limit" not in ee
          and "return float(o.limit), o.oid" not in ee and "return o.fill_price, r.oid, r.contracts" in ee
          and "fill_price=float(o.posted)" not in xe and "fill_price=px" in xe
          and '"posted": float(posted)' in pf and "execution/paper_fill.py  v5.4" in pf)


# ── O14 ── (r187 LEAD.3: a resting fill is booked within one ~2 s observer slice, not the 15 s tick)
def _sleep14(eng, seconds, b=None, per=None):
    """Drive the REAL fill_observers.sleep_observing on the fake clock with main's slice_fn shape."""
    from execution import fill_observers as F

    def _slice():
        g0 = b.n["get_order"] if b is not None else 0
        eng.tend_resting(fills_only=True)
        if per is not None:
            per.append((round(CLOCK.t, 3), b.n["get_order"] - g0))
    return F.sleep_observing(seconds, lambda: [], lambda: None, _sleep=CLOCK.sleep, _clock=CLOCK.time,
                             slice_fn=_slice)


def o14():
    from execution import fill_observers as F
    W = F.WATCH_EVERY_S
    sizing = NS(contracts=1, total_cost=356.0)
    # (a) paper: booked in the first slice, through the post-fill hook, at min(limit, ask)
    setup()
    b = H.CountingBroker()
    got = []
    eng = EE.EntryEngine(paper_trading=True)
    with H.bind(b, EE):
        CLOCK.market = Tape(b, TAPE_DOWN)
        lim = LE.lead_limit(book(), CLOCK.time(), "SOFI")[0]
        eng._post_fill_hook = lambda rec: got.append((CLOCK.t, rec))
        first = eng.enter(H.signal(H.contract(3.40, 3.50)), sizing)
        eng._post_fill_hook = None
        t0 = CLOCK.t
        _sleep14(eng, 15.0)
        t_end = CLOCK.t
        left = eng.tend_resting()                              # the main tick after it
    ok_a = (first is None and len(got) == 1 and got[0][0] - t0 <= W + 1e-6
            and abs(float(got[0][1].get("entry_premium")) - min(lim, 3.45)) < 1e-9 and not EE._RESTING)
    check("O14a a resting PAPER fill is booked by the first observer slice (<= WATCH_EVERY_S after the post, not the "
          "15 s tick), through the post-fill hook, at min(limit, ask)", ok_a and abs(t_end - t0 - 15.0) < 1e-6,
          f"first {first} got {[(round(t, 3), r.get('entry_premium')) for t, r in got]} t0 {t0} lim {lim}")
    check("O14b no double book: the main tick's tend after the slice books nothing (one record in all), zero broker "
          "calls in paper", left == [] and len(got) == 1 and b.calls() == 0, f"left {left} got {len(got)} {b.n}")
    # (c) a held lock (a tend already running) books nothing; released, the fill is booked exactly once
    setup()
    b = H.CountingBroker()
    got = []
    eng = EE.EntryEngine(paper_trading=True)
    with H.bind(b, EE):
        CLOCK.market = Tape(b, TAPE_DOWN)
        eng._post_fill_hook = lambda rec: got.append(rec)
        eng.enter(H.signal(H.contract(3.40, 3.50)), sizing)
        eng._post_fill_hook = None
        CLOCK.sleep(W)
        with EE._TEND_LOCK:
            held = eng.tend_resting(fills_only=True) + eng.tend_resting()
            n_held = len(got)
        after = eng.tend_resting(fills_only=True)
        again = eng.tend_resting(fills_only=True) + eng.tend_resting()
    check("O14c re-entrancy: while a tend holds _TEND_LOCK a slice and a tick book nothing; released, ONE booking, "
          "then nothing more", held == [] and n_held == 0 and len(got) == 1 and after == [] and again == []
          and not EE._RESTING, f"held {held} n_held {n_held} got {len(got)} after {after} again {again}")
    # (d) nothing resting: zero broker calls through a whole sleep (live), and a cheap no-op
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        eng = EE.EntryEngine(paper_trading=False)
        per = []
        _sleep14(eng, 15.0, b, per)
    msrc = open(os.path.join(ROOT, "main.py")).read()
    check("O14d nothing resting: zero broker calls over a 15 s sleep (8 slices); main's slice_fn is "
          "_observer_slice(state) (r205: the ARMED fire, a dict test when nothing is staged) then "
          "_tend_resting_entries(state, fills_only=True), which returns before any read when has_resting() is False",
          b.calls() == 0 and len(per) == 8 and not EE._RESTING
          and "slice_fn=lambda: _observer_slice(state)" in msrc                     # r205: the ARMED fire, then ...
          and "    _tend_resting_entries(state, fills_only=True)\n" in msrc and "if _RP.ARMED or _RP.AUDIT:" in msrc   # r209: + a pending candle audit
          and "tend_resting(fills_only=fills_only)" in msrc and "if not _ee.has_resting():" in msrc,
          f"calls {b.n} slices {len(per)}")
    # (e) live, resting (no touch): <= 1 get_order per slice, none past ONESHOT_MAX_REST_S, no slice cancels
    setup()
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.70)])
        eng = EE.EntryEngine(paper_trading=False)
        eng._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)
        per = []
        _sleep14(eng, EE.ONESHOT_MAX_REST_S + 20.0, b, per)
        n_del_slices = b.n["delete"]
        resting = len(EE._RESTING)
        eng.tend_resting()                                     # the tick: its own cancel rules (THESIS / TIMEOUT)
    early = [n for t, n in per if t < EE.ONESHOT_MAX_REST_S - 1e-6]
    late = [n for t, n in per if t >= EE.ONESHOT_MAX_REST_S + 1e-6]
    check("O14e live, resting: at most ONE get_order per slice while it rests, none after ONESHOT_MAX_REST_S (the "
          "tick's TIMEOUT owns it), and no slice ever cancels; the tick then cancels it (spent)",
          early and max(early) == 1 and all(n <= 1 for _t, n in per) and late and max(late) == 0
          and n_del_slices == 0 and resting == 1 and b.n["delete"] == 1 and not EE._RESTING and EE._SPENT,
          f"per {per} del {n_del_slices}/{b.n['delete']} resting {resting} spent {list(EE._SPENT.values())}")
    # (f) live fill between reads: booked by the next slice (<= 2 s), once; the tick after adds no read and no book
    setup()
    b = H.CountingBroker()
    got = []
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.70), (0.19, 3.30, 3.40)], touch="buy")
        eng = EE.EntryEngine(paper_trading=False)
        eng._post_fill_hook = lambda rec: got.append((CLOCK.t, rec))
        eng._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)
        eng._post_fill_hook = None
        t0 = CLOCK.t
        per = []
        _sleep14(eng, 15.0, b, per)
        g_after = b.n["get_order"]
        left = eng.tend_resting()
    check("O14f live: a fill on the resting order is booked by the first slice after it (<= WATCH_EVERY_S, one "
          "get_order), exactly once; the main tick afterwards makes no read and books nothing",
          len(got) == 1 and got[0][0] - t0 <= W + 1e-6 and per and per[0][1] == 1 and sum(n for _t, n in per) == 1
          and left == [] and b.n["get_order"] == g_after and not EE._RESTING and b.position(H.OCC) == 1,
          f"got {[(round(t, 3), r.get('entry_premium')) for t, r in got]} per {per} left {left} {b.n}")



# ── O15 ── (r188 LEAD.4: lead from the speed of the tape and the width of the quote; never pay the spread)
class _Cap:
    def __init__(self, name):
        import logging
        self.lg, self.rows = logging.getLogger(name), []
        self.h = logging.Handler()
        self.h.emit = lambda rec: self.rows.append(rec.getMessage())

    def __enter__(self):
        import logging
        self.lvl = self.lg.level
        self.lg.setLevel(logging.INFO)
        self.lg.addHandler(self.h)
        return self.rows

    def __exit__(self, *a):
        self.lg.removeHandler(self.h)
        self.lg.setLevel(self.lvl)


def _cap_of(b, a, inc):
    import math
    return a if round((a - b) / inc) <= LE.CAP_AT_ASK_TICKS else round((math.ceil(a / inc - 1e-9) - 1) * inc, 4)


def _down(px, inc):
    import math
    return round(math.floor(px / inc + 1e-9) * inc, 4)


def _wcap(b, a, inc):
    """r188: the wide cap - the fresh mid + WIDE_CAP_FRAC x half-spread, DOWN to the tick (only above 2 ticks)."""
    if round((a - b) / inc) <= LE.CAP_AT_ASK_TICKS:
        return a
    return _down((a + b) / 2.0 + LE.WIDE_CAP_FRAC * (a - b) / 2.0, inc)


def _want(bk):
    """The spec, written out: max(up(pm + cushion), up(mid)), capped at the ask cap, then the wide cap."""
    b, a = bk.bid, bk.ask
    mid, half = (a + b) / 2.0, (a - b) / 2.0
    pm = LE.predicted_mark(bk)
    spd = LE.speed(bk)[0]
    inc = _inc(b, a, max(pm + half * (LE.CUSHION_MIN + (LE.CUSHION_MAX - LE.CUSHION_MIN) * spd), mid))
    tgt = pm + half * (LE.CUSHION_MIN + (LE.CUSHION_MAX - LE.CUSHION_MIN) * spd)
    return round(min(max(_up(tgt, inc), _up(mid, inc)), _cap_of(b, a, inc), _wcap(b, a, inc)), 4), pm, inc


def o15():
    setup()                                                    # the harness's SOFI venue tick (0.01)
    W = (1.30, 1.49)                                           # 13.6% wide, 19 ticks
    slow = book(bid=W[0], ask=W[1], v=0.0, atr_s=0.01)
    ps, ds, cs = LE.lead_limit(slow, 1000.0, "SOFI")
    pm = LE.predicted_mark(slow)
    check("O15a a SLOW tape on a WIDE quote (1.30 / 1.49, v 0) posts at the predicted mark (1.395 -> 1.40 up to the "
          "tick): no cushion, < ask", cs == "POST" and ps == _want(slow)[0] and abs(ps - pm) <= _inc(*W) + 1e-9
          and ps < W[1], f"{ps} {ds}")
    fast = book(bid=W[0], ask=W[1], v=0.05, atr_s=0.01)        # |v| / ATR/s = 5 -> speed 1
    pf, df, cf = LE.lead_limit(fast, 1000.0, "SOFI")
    want = _up(1.395 + LE.CUSHION_MAX * 0.095, _inc(*W))
    wc = _wcap(*W, _inc(*W))
    check("O15b a FAST tape on the same quote: predicted mark + CUSHION_MAX x half-spread "
          f"(1.395 + {LE.CUSHION_MAX} x 0.095 -> {want:.2f}), then the WIDE CAP mid + {LE.WIDE_CAP_FRAC} x half-spread "
          f"down to the tick ({wc:.2f}); < ask", cf == "POST" and LE.speed(fast)[0] == 1.0
          and pf == min(want, _cap_of(*W, _inc(*W)), wc) and pf < W[1] and "wide cap mid + " in df, f"{pf} {df}")
    half = book(bid=W[0], ask=W[1], v=0.005 * LE.SPEED_FULL, atr_s=0.01)   # speed 0.5
    ph = LE.lead_limit(half, 1000.0, "SOFI")[0]
    check("O15c speed scales the cushion: speed 0.5 -> CUSHION_MIN + half the range; ps <= ph <= pf",
          abs(LE.speed(half)[0] - 0.5) < 1e-9 and ph == _want(half)[0] and ps <= ph <= pf, f"{ps} {ph} {pf}")
    one = book(bid=0.18, ask=0.19, v=0.2, atr_s=0.01)          # SOFI 12-10: 1 tick, 5.4% wide, fast
    po = LE.lead_limit(one, 1000.0, "SOFI")[0]
    two = book(bid=0.30, ask=0.32, v=0.3, atr_s=0.01)          # 2 ticks, 6.5%, fast
    pt = LE.lead_limit(two, 1000.0, "SOFI")[0]
    three = book(bid=0.30, ask=0.33, v=0.3, atr_s=0.01, delta=0.5, u=20.0, u_at_q=19.0)   # 3 ticks, ran
    p3 = LE.lead_limit(three, 1000.0, "SOFI")[0]
    check("O15d a 1-tick wide quote (0.18 / 0.19, fast) MAY post the ask (0.19); a 2-tick one too (0.32); 3 ticks: never "
          "the ask (0.32 at most)", po == 0.19 and pt == 0.32 and p3 == 0.32, f"{po} {pt} {p3}")
    cvx = book(bid=1.20, ask=1.49, v=0.01, atr_s=0.01)         # CVX 12-10: 21.6%
    pc, dc, cc = LE.lead_limit(cvx, 1000.0, "CVX")
    pw, dw, cw = LE.lead_limit(book(bid=0.50, ask=1.50, v=0.0, atr_s=0.01), 1000.0, "SOFI")     # 100% wide
    keep = LE.SPREAD_SKIP_PCT
    try:
        LE.SPREAD_SKIP_PCT = 0.20
        sk = LE.lead_limit(cvx, 1000.0, "CVX")
    finally:
        LE.SPREAD_SKIP_PCT = keep
    check("O15e NO SKIP at any width (SPREAD_SKIP_PCT None): CVX 1.20 / 1.49 (21.6%) POSTS below the ask, at or above "
          "the mid (1.345 + speed x 0.8 x 0.145, under 1.49); a 100% wide 0.50 / 1.50 posts 1.00 (slow tape); set to "
          "0.20 the skip branch returns SKIP naming bid / ask / spread",
          LE.SPREAD_SKIP_PCT is None and cc == "POST" and 1.345 <= pc < 1.49 and cw == "POST" and pw == 1.00
          and sk[2] == "SKIP" and sk[0] is None and "bid 1.20 ask 1.49 spread 21.6% > 20%" in sk[1], f"{pc} {dc} {pw} {sk}")
    cf_ = LE.lead_limit(book(bid=1.20, ask=1.49, v=0.05, atr_s=0.01), 1000.0, "CVX")
    check("O15k the WIDE CAP (operator 12-11): CVX 1.20 / 1.49 on a FAST tape (speed 1: mark 1.345 + 0.8 x 0.145 = "
          "1.461) is capped at the FRESH mid + WIDE_CAP_FRAC 0.5 x half-spread = 1.4175 rounded DOWN -> 1.41",
          LE.WIDE_CAP_FRAC == 0.5 and cf_[0] == 1.41 and cf_[2] == "POST", f"{cf_}")
    # through the real path: CVX posts ONE order under the ask (no SKIP line); with the skip set it spends the fire
    res = {}
    for paper in (False, True):
        for skip in (None, 0.20):
            setup()
            b = H.CountingBroker()
            keep = LE.SPREAD_SKIP_PCT
            LE.SPREAD_SKIP_PCT = skip
            try:
                with _Cap("execution.entry_engine") as rows, H.bind(b, EE):
                    CLOCK.market = H.Market(b, [(0, 1.20, 1.49)])
                    r1 = EE.EntryEngine(paper_trading=paper)._place_single_leg(H.signal(H.contract(1.20, 1.49)), 1)
                    lim = [x.limit for x in EE._RESTING.values()]
                    spent = [v["why"] for v in EE._SPENT.values()]
            finally:
                LE.SPREAD_SKIP_PCT = keep
            skips = [x for x in rows if x.startswith("[oneshot] SKIP wide quote")]
            res[(paper, skip)] = (r1, b.n["place"], lim, len(skips), spent)
    ok = all(res[(p, None)][3] == 0 and len(res[(p, None)][2]) == 1 and res[(p, None)][2][0] < 1.49
             and res[(p, None)][2][0] >= 1.345 for p in (False, True)) and res[(False, None)][1] == 1 \
        and res[(True, None)][1] == 0 \
        and all(res[(p, 0.20)][1] == 0 and res[(p, 0.20)][3] == 1 and res[(p, 0.20)][4] == ["ONE_SHOT_SKIP_WIDE"]
                and not res[(p, 0.20)][2] for p in (False, True))
    check("O15f the real path (live and paper): CVX 1.20 / 1.49 posts ONE order under the ask, no SKIP line (live: one "
          "place call); the skip branch (SPREAD_SKIP_PCT set to 0.20) posts nothing, logs ONE SKIP line and spends the "
          "fire (ONE_SHOT_SKIP_WIDE)", ok, f"{res}")
    # RAN is not triggered at the post on a wide quote; the post line carries the components
    setup()
    b = H.CountingBroker()
    with _Cap("execution.entry_engine") as rows, H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.70)])          # 8.5% wide: limit at the mark, far under the ask
        EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)
        r = next(iter(EE._RESTING.values()), None)
        ran0 = EE._ran(r) if r is not None else None
        _ask_again(b, 1)
    post = [x for x in rows if "BUY 1 order @" in x]
    check("O15g RAN is NOT triggered at the post on a wide quote (3.40 / 3.70: the limit sits at the predicted mark, "
          "under the ask; RAN's basis is that same predicted mark): no cancel at the next read, still resting",
          r is not None and r.limit < 3.70 and ran0 is False and b.n["delete"] == 0 and len(EE._RESTING) == 1,
          f"limit {r and r.limit} ran {ran0} {b.n}")
    comp = ["mid 3.550", "spread 0.30", "predicted_mark 3.550", "speed 0.00", "cushion 0.000", "limit 3.55"]
    check("O15h the [oneshot] post line logs mid, spread, predicted_mark, speed, cushion and limit",
          len(post) == 1 and all(c in post[0] for c in comp), f"{post}")
    # the pin: no path posts >= the ask on a spread over 2 ticks
    import random
    rnd = random.Random(188)
    bad = []
    npin = [0]
    for _ in range(4000):
        inc = rnd.choice((0.01, 0.05))
        bid = round(rnd.choice((0.05, 0.3, 1.0, 3.0, 8.0, 20.0)) * rnd.uniform(0.5, 2.0) / inc) * inc
        ticks = rnd.randint(LE.CAP_AT_ASK_TICKS + 1, 60)
        ask = round(bid + ticks * inc, 4)
        bk = book(bid=round(bid, 4), ask=ask, delta=rnd.uniform(-1, 1), gamma=rnd.uniform(0, 0.5),
                  u=100.0 + rnd.uniform(-5, 5), u_at_q=100.0, v=rnd.uniform(-2, 2), atr_s=rnd.choice((None, 0.001, 0.05)))
        if (LE.spread_pct(bk) or 0.0) <= LE.SPREAD_TIGHT_PCT + 1e-12:
            continue                                            # <= 5% wide is r185's (the hybrid), not pinned here
        npin[0] += 1
        from execution import tick_size as _TS
        _TS.cache_venue_rule("PIN", [NS(threshold=None, value=inc)])
        px, _d, cls = LE.lead_limit(bk, 1000.0, "PIN")
        if cls == "POST" and px is not None and (px >= ask - 1e-9 or px <= 0
                                                 or px > (bk.bid + ask) / 2 + LE.WIDE_CAP_FRAC * (ask - bk.bid) / 2 + 1e-9):
            bad.append((bk.bid, ask, inc, px))
    ee = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    one_shot = ee[ee.index("def _oneshot_entry("):ee.index("def resting_block(")]
    le = open(os.path.join(ROOT, "execution", "lead_entry.py")).read()
    check("O15i PIN: of 4,000 random quotes over 2 ticks, every one WIDER THAN 5% (the map path; any delta / gamma / "
          "move / speed, penny and nickel grids) posts under the ask AND at or under the fresh mid + WIDE_CAP_FRAC x "
          "half-spread; _oneshot_entry prices ONLY through _LE.lead_limit "
          "and posts only its price; lead_limit caps one tick under the ask above 2 ticks; r185 only <= SPREAD_TIGHT_PCT",
          not bad and npin[0] > 1000 and one_shot.count("_LE.lead_limit(") == 1 and "led_price" not in one_shot
          and "price=Decimal(str(-float(limit)))" in one_shot and "if scls == \"SKIP\":" in one_shot
          and 'cap = snap_fill(a - 0.5 * inc, "sell", inc=inc)' in le and "if SPREAD_TIGHT_PCT > 0 and sp <= SPREAD_TIGHT_PCT" in le
          and LE.SPREAD_TIGHT_PCT == 0.05, f"{bad[:5]} n {npin[0]}")
    # the ATR read (FROZEN_V5 atr_s)
    path = os.path.join(_TD, "feed_o15.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, ask_price REAL)")
    t0 = 1_000_000_020.0 - (1_000_000_020.0 % 60)               # a minute boundary
    mids = {0: (10.00, 10.20, 10.10), 1: (10.10, 10.40, 10.30), 2: (10.30, 10.30, 10.25)}
    for k, ms in mids.items():
        for i, m in enumerate(ms):
            c.execute("INSERT INTO quote_series VALUES ('SOFI', ?, ?, ?)", (t0 + 60 * k + 10 * i, m - 0.01, m + 0.01))
    c.execute("INSERT INTO quote_series VALUES ('SOFI', ?, ?, ?)", (t0 - 400, 1.0, 1.02))     # outside 300 s
    c.commit()
    now = t0 + 60 * 2 + 30
    a = LE.atr_per_s(c, "SOFI", now)
    n = LE.atr_per_s(c, "XXX", now)
    c.close()
    want = ((10.20 - 10.00) + (10.40 - 10.10) + (10.30 - 10.25)) / 3 / 60.0   # bucket 1 widened by prev 10.10
    check("O15j atr_per_s = FROZEN_V5 atr_s: the underlying's quote mids over the last 300 s in minute buckets (the "
          "forming one included), each range widened to the previous bucket's last mid, mean / 60; no quotes -> None "
          "(speed 0); constants CUSHION_MIN 0.0 / CUSHION_MAX 0.8 / SPEED_FULL 0.5 / SPREAD_TIGHT_PCT 0.05 / no skip / "
          "WIDE_CAP_FRAC 0.5",
          a is not None and abs(a - want) < 1e-12 and n is None and LE.speed(book(v=0.1, atr_s=None))[0] == 0.0
          and (LE.CUSHION_MIN, LE.CUSHION_MAX, LE.SPEED_FULL, LE.SPREAD_TIGHT_PCT, LE.SPREAD_SKIP_PCT)
          == (0.0, 0.8, 0.5, 0.05, None) and LE.WIDE_CAP_FRAC == 0.5, f"{a} want {want} {n}")


def main():
    print("check_oneshot_lead")
    for fn in (o1, o2, o3, o4, o5, o6, o7, o8, o9, o10, o11, o12, o13, o14, o15):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — one fresh-quote led entry order that rests; no chase; strict post-time paper fills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
