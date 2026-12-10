#!/usr/bin/env python3
"""
tests/check_oneshot_lead.py  v5.3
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
  O2  a fresh quote posts exactly ONE led order (live and paper the same price), LIMIT, at lead_entry.led_price
  O3  led price: the arrival ask moves with delta x (underlying + v x L - underlying at the quote) + 1/2 gamma dU^2;
      + Q90 of premium (index vs equity); rounded UP to the tick; floor the mid; ceiling the ask + CEIL_PCT of premium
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
  O12 r185: the buffer constants and the open bump's ET window (EST and EDT), applied by led_price
  O13 r186: a marketable paper order fills at the touch of the quote that triggers it - min(limit, ask) for a buy,
      max(limit, bid) for a sell - in rest(), settle() and the one-shot's booking; the trigger rules are unchanged
  O14 r187: a resting fill is booked inside the end-of-tick sleep's first ~2 s slice (paper and live), once; zero
      broker calls with nothing resting; live <= 1 get_order per slice while resting; cancels stay on the tick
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
    c = _qs()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()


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
    want = LE.led_price(book(), CLOCK.time(), "SOFI")[0]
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
def o3():
    base = LE.led_price(book(), 1000.0, "SOFI")[0]
    up = LE.led_price(book(delta=0.5, u=13.10, u_rx=1000.0, u_at_q=13.00, v=0.05), 1000.0, "SOFI")
    pa = 3.50 + 0.5 * ((13.10 + LE.VELOCITY_GAIN * 0.05 * LE.ORDER_LATENCY_S) - 13.00)
    exp = round(pa + LE.Q90_EQUITY * 3.45 + 0.004999, 2)
    check("O3a the arrival ask moves with delta x (underlying + VELOCITY_GAIN x v x L - underlying at the quote): "
          "3.50 + 0.5 x 0.1 = 3.55 (gain 0), + Q90 x premium, up to the cent; VELOCITY_GAIN is OFF (0.0)",
          abs(up[0] - exp) < 1e-9 and up[0] > base and LE.VELOCITY_GAIN == 0.0, f"{up} exp {exp}")
    down = LE.led_price(book(delta=0.5, u=12.0, u_rx=1000.0, u_at_q=13.0, v=0.0), 1000.0, "SOFI")[0]
    ceil = LE.led_price(book(delta=0.9, u=20.0, u_rx=1000.0, u_at_q=13.0, v=0.0), 1000.0, "SOFI")[0]
    check("O3b floor at the fresh mid (an underlying that fell): 3.45; ceiling the ask + 15% of premium (a bad tick): "
          "<= 3.50 + 0.5175", down == 3.45 and ceil <= 3.50 + LE.CEIL_PCT * 3.45 + 1e-9 and ceil >= 3.95,
          f"floor {down} ceil {ceil}")
    g = LE.predicted_ask(book(delta=0.5, gamma=0.1, u=14.0, u_rx=1000.0, u_at_q=13.0, v=0.0))
    check("O3c gamma: + 1/2 gamma dU^2 (3.50 + 0.5 + 0.05 = 4.05)", abs(g - 4.05) < 1e-9, f"{g}")
    check("O3d Q90 per class: index (SPX, QQQ) Q90_INDEX, equity Q90_EQUITY; both > 0 (err to the fill)",
          LE.q90_for("SPX") == LE.Q90_INDEX and LE.q90_for("QQQ") == LE.Q90_INDEX and LE.q90_for("SOFI") == LE.Q90_EQUITY
          and LE.Q90_INDEX > 0 and LE.Q90_EQUITY > 0)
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
    lim = LE.led_price(book(), CLOCK.time(), "SOFI")[0]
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
        CLOCK.market = Tape(b, [(0, 3.40, 3.50)])
        lim = LE.led_price(book(), CLOCK.time(), "SOFI")[0]
        r = EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    check("O6a the paper order does NOT fill on the quote it was priced on (received at / before the post)",
          r == (None, "", 0) and len(EE._RESTING) == 1, f"{r}")
    with H.bind(b, EE):
        CLOCK.sleep(15.0)
        recs = EE.EntryEngine(paper_trading=True).tend_resting()
    want = min(lim, 3.50)                                          # r186: the triggering ask, capped at the limit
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
            CLOCK.market = Tape(b, [(0, 3.40, 3.50)])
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
    lim = LE.led_price(book(), CLOCK.time(), "SOFI")[0]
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


# ── O12 ── r185 (LEAD.2): the buffer and the open bump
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
          and '"posted": float(posted)' in pf and "execution/paper_fill.py  v5.2" in pf)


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
        CLOCK.market = Tape(b, [(0, 3.40, 3.50)])
        lim = LE.led_price(book(), CLOCK.time(), "SOFI")[0]
        eng._post_fill_hook = lambda rec: got.append((CLOCK.t, rec))
        first = eng.enter(H.signal(H.contract(3.40, 3.50)), sizing)
        eng._post_fill_hook = None
        t0 = CLOCK.t
        _sleep14(eng, 15.0)
        t_end = CLOCK.t
        left = eng.tend_resting()                              # the main tick after it
    ok_a = (first is None and len(got) == 1 and got[0][0] - t0 <= W + 1e-6
            and abs(float(got[0][1].get("entry_premium")) - min(lim, 3.50)) < 1e-9 and not EE._RESTING)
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
        CLOCK.market = Tape(b, [(0, 3.40, 3.50)])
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
          "_tend_resting_entries(state, fills_only=True), which returns before any read when has_resting() is False",
          b.calls() == 0 and len(per) == 8 and not EE._RESTING
          and "slice_fn=lambda: _tend_resting_entries(state, fills_only=True)" in msrc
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


def main():
    print("check_oneshot_lead")
    for fn in (o1, o2, o3, o4, o5, o6, o7, o8, o9, o10, o11, o12, o13, o14):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — one fresh-quote led entry order that rests; no chase; strict post-time paper fills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
