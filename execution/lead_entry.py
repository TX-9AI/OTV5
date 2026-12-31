"""
execution/lead_entry.py  v5.6
v5.6  2026-12-31  OTV5 r247 (PARK.12; the operator 2026-12-31: "I think the mark cap is a defect") — A PARK ENTRY IS THE
      LED ONE-SHOT, CAPPED AT THE LIVE ASK; THE r218 MARK CAP GOES. 12-31 QQQ 11:02 ET 661P: led 1.72 on 1.65 / 1.67 (r185
      TIGHT: arrival ask 1.685 + q90 0.033, ceiling 1.92 = the ask + 15%), r218 posted the mark 1.66, the quote ran 1.68
      -> 1.84 and the order was cancelled ONE_SHOT_GONE_RAN after 13 s. The standing entry rule (12-10: one order, led to
      the predicted mark, capped at the ask, no chase) and the CONT spec (buy at the ask; the L-142 backtest's fills)
      both put the ceiling at the ask, not the mark. MARK_CAP_STRATEGIES and mark_cap() are removed (no other caller).
      NEW ASK_CAP_STRATEGIES ("PARK",) and ask_cap(book, limit): a buy over the fresh quote's ask comes down to the ask;
      at / under it is unchanged. The shared lead_limit is NOT bounded by the ask on a TIGHT quote (led_price's ceiling
      is the ask + CEIL_PCT 15% of the premium, a guard only), so the cap is needed for PARK; on a wide quote lead_limit
      already caps at the ask / ask - 1 tick and ask_cap never binds. lead_limit, led_price, every constant and
      Runaway's price are unchanged.
v5.5  2026-12-24  OTV5 r218 (PARK.8; REC-20261222-4; the operator 2026-10-30: "we ladder in from aggressive to mark &
      never worse than mark") — A PARK ENTRY NEVER POSTS ABOVE THE MARK. 12-22 QQQ's paper PARK posted BUY 7 @ 1.48 on a
      1.44 / 1.45 quote (r185 TIGHT: arrival ask 1.45 + q90 0.029): over the ask and $0.035 over the 1.445 mark. NEW
      MARK_CAP_STRATEGIES ("PARK",) and mark_cap(book, limit, symbol, side): a buy is capped at the POSTABLE mark =
      tick_size.snap_fill(mid, "buy") on the fresh quote's own tick (r177 ROUND.1's mark rung: up to the tick, never
      above the ask); a sell would be floored at snap_fill(mid, "sell") (no PARK entry sells to open today: the one-shot
      posts BUY_TO_OPEN only). entry_engine applies it to the one-shot's price for MARK_CAP_STRATEGIES after lead_limit
      (and after a staged price, which PARK never has). lead_limit, led_price, every constant and the Runaway price are
      unchanged; the one order still rests, is never re-priced and is cancelled only when it is not coming back.
v5.4  2026-12-17  OTV5 r205 (ARMED) — DOCS AND ONE COMMENT: rest_quote is no longer called at a fire. Since r205 a Runaway
      fire posts its plan's staged price (strategy/runaway_plan: the ARMED matrix row, or the ready path's staged
      order) and entry_engine._lead_book waits on the stream for every plan; REST_QUOTE_STRATEGIES now names the plans
      whose BUILD may refresh a truly dead basis quote (> runaway_plan.ARMED_BASIS_DEAD_S 10 s, crossed, missing) with
      ONE rest_quote while the matrix is built. rest_quote, snapshot_book, lead_limit, fresh() and every constant are
      unchanged. r205b: read_book's book also carries the chain row's vega and iv (chain_marks vega / iv, one guarded
      read; None when the row or the columns are missing) for the ARMED matrix's IV term (strategy/runaway_plan
      iv_term); no other field changes.
v5.3  2026-12-16  OTV5 r204 (ENTRY.9 A; the operator 2026-12-16: "Get a fucking fresh quote to align with our trigger.") —
      A RUNAWAY FIRE WHOSE STREAMED QUOTE IS NOT FRESH TAKES A FRESH ONE AT THAT MOMENT: one TastyTrade REST market-data
      read of the contract (GET /market-data/Equity Option/`occ` - the SDK's get_market_data, the call the bot already
      makes for the underlying every minute in data/market_data.fetch_quote), bounded by REST_QUOTE_TIMEOUT_S 1.0 s; the
      fire posts off it in the same tick. 12-16 UNH 09:41:05: the 340C's own newest streamed quote was 4.7 s old
      (QUOTE_HARD_CAP_S 3 s) and the fire posted nothing. The stream does resend UNCHANGED quotes (UNH 12-16, four
      strikes: 74-84% of consecutive quote events are identical, on a ~1.5 s lattice), so a 4.7 s silence is a gap in
      delivery, not "no change" - the age test stands and the answer is a snapshot, not a wait. NEW REST_QUOTE_STRATEGIES
      ("RunawayContinuation"), REST_QUOTE_TIMEOUT_S, rest_quote(occ) -> (bid, ask, latency) or (None, why), and
      snapshot_book(): the stored book (its greeks and the underlying) with the REST bid / ask received NOW (q_rx = known =
      the reply time, u_at_q = the newest underlying) - a crossed, locked, zero-ask or missing reply is refused. No reply
      within 1 s -> no post this tick (the fire is not spent). fresh(), FRESH_WAIT_S, QUOTE_HARD_CAP_S and every other
      caller (PARK, RAN) are unchanged.
v5.2  2026-12-11  OTV5 r188 (LEAD.4) — THE HYBRID ONE-SHOT: r185 ON TIGHT QUOTES, THE PRICE MAP + TAPE SPEED x QUOTE WIDTH
      ON WIDER ONES; NEVER THE ASK ON A WIDE QUOTE. The operator, 2026-12-10: "Bidding the ask on a wide quote is wholly
      unacceptable. That's not even a fitted solution--it's ass." / "Lead it based on the speed of the tape & the width
      of the quote. Don't pay the full fucking spread and then tell me you 'led the Mark.'" / "We have the ability to
      map out a properly led quote... the execution needs to leverage that." (CVX 12-10: 1.20 / 1.49 posted 1.54); 12-11
      he picked the HYBRID. NEW lead_limit(), the one entry price: spread_pct = (ask - bid) / mid <= SPREAD_TIGHT_PCT
      0.05 -> r185's led_price EXACTLY (arrival ask at R185_VELOCITY_GAIN 0 + q90 [+ open bump], floor mid, ceiling ask
      + 15%); wider -> ONE map-led limit = the PRICE MAP's predicted arrival MARK (the fresh mid moved through the live
      delta + 1/2 gamma dU^2 to the underlying expected at arrival = the newest underlying at send + VELOCITY_GAIN 1.0 x
      v x L; L-64 LM1 + the velocity lead; OTV5 had no in-bot map, utils/predict_log is record-only) + half_spread x
      (CUSHION_MIN 0.0 + (CUSHION_MAX 0.8 - CUSHION_MIN) x speed), speed = min(1, |v| / ATR_1m-per-s / SPEED_FULL 0.5)
      (FROZEN_V5 of LEAD_SPREAD_AWARE_20261211; atr_per_s is its atr_s exactly); floor the mid; HARD CAP one tick under
      the fresh ask (the ask itself only on a <= CAP_AT_ASK_TICKS 2-tick spread), then the WIDE CAP: <= the FRESH mid +
      WIDE_CAP_FRAC 0.5 x half_spread, down to the tick, on spreads over 2 ticks (operator 12-11; it wins over the mid
      floor; on 1-2 ticks it would round to the bid, so the 2-tick exception stays). NO SKIP at any width (SPREAD_SKIP_PCT
      None; a number re-enables the no-post skip). RAN never used q90 / the bump; its basis is predicted_mark (the map).
      read_book also reads the underlying's 1 m ATR (atr_s). Differences from the V5 sim: + 1/2 gamma dU^2 in the map
      (V5: delta only); a <= 2-tick cap is the ask (V5: max(ask, ask + shift)).
v5.1  2026-12-10  OTV5 r185 (LEAD.2) — WIDER BUFFER, AND WIDER STILL AT THE OPEN. ONESHOT_FILLRATE_OOS_20261210 (232 fires
      11-02..12-09, strict 2 s fills): index 93.8%, equity 87.5%, the first 15 min 83.6% (equity 81.6%) against the
      operator's >= 90% ("a few cents over" beats a miss). Q90_EQUITY 0.013 -> 0.027; NEW OPEN_BUMP: 09:30:00-09:44:59 ET
      (half-open [09:30:00, 09:45:00), the epoch read in ET by utils.time_utils.ET, DST-safe) adds OPEN_BUMP_EQUITY
      0.020 / OPEN_BUMP_INDEX 0.010 of premium to the buffer. Q90_INDEX stays 0.020. Constants only.
v5.0  2026-12-10  OTV5 r184 (LEAD.1) — new. ONE SHOT, ONE KILL: A FRESH QUOTE, A LED PRICE, ONE ORDER.
      The operator, 2026-12-10 ~20:30 ET: "1. Stop fucking bidding on stale quotes. 2. We are supposed to be leading the
      mark. One shot, one kill." Then: "One shot. One kill. Lead the fucking thing. Stat." REC-20261209-4 (stand down
      instead of chasing; SPX 12-09 chased 20.10 -> 22.10, $400) taken to its limit; REC-20261208-6 (strict paper fill
      on post-time quotes) rides with it in execution/paper_fill.

ENTRY ORDERS ONLY, for every plan whose plan file says PRICING = "mark" (Runaway, PARK). Exits keep their own rules
(patient exits post the mark; losing exits post the anticipated mark) - nothing here is called by exit_engine.

1. FRESHNESS GUARD - fresh_book(). A quote is priced on only when we KNOW no newer quote for this contract exists more
   than MAX_QUOTE_AGE_S (0.5 s) back: the feed writes chain_marks every MARKS_INTERVAL_S (0.25 s, data/candle_feed) and
   stamps marks_flush.start_epoch = the instant every quote received before it is stored. known_through() is that
   instant; the quote's information age = now - max(quote receipt, known_through). Over MAX_QUOTE_AGE_S -> re-read every
   FRESH_POLL_S for at most FRESH_WAIT_S; still old -> NOTHING POSTS (logged). Backstop: the contract's own newest
   receipt must be under QUOTE_HARD_CAP_S (3 s; its upstream lattice is ~1.5 s, unchanged quotes are resent), so a
   contract whose own stream has stopped is never priced on a "current" store.
2. LEAD IT - lead_limit() (r188 LEAD.4, THE HYBRID). spread_pct = (ask - bid) / mid of the fresh quote; <=
   SPREAD_TIGHT_PCT (0.05) -> r185's led_price (the arrival ask + q90 [+ the open bump], floor mid, ceiling the ask +
   15%); over SPREAD_SKIP_PCT (None = never) -> no post. Else ONE map-led limit:
     predicted_mark = THE PRICE MAP: the fresh mid + delta x dU + 1/2 gamma x dU^2 (the chain's live greeks), dU =
                      (the freshest underlying mid known at send + VELOCITY_GAIN (1.0) x v x L) - the underlying at the
                      option quote's receipt (L-64 LM1 + the velocity lead);
     speed          = min(1, (|v| / ATR_1m-per-second) / SPEED_FULL 0.5): v = the median >= 1 s underlying slope over
                      the last 5 s (velocity()), ATR_1m = atr_per_s (FROZEN_V5: the underlying's quote mids over 300 s
                      in minute buckets, mean range / 60); no ATR -> speed 0 (post at the mark);
     cushion        = half_spread x (CUSHION_MIN + (CUSHION_MAX - CUSHION_MIN) x speed): a slow tape posts near the
                      predicted mark, a fast one leads up to CUSHION_MAX (80%) of the half-spread - never the spread;
     limit          = predicted_mark + cushion, up to the tick; floor the fresh mid (up to the tick); HARD CAP one tick
                      under the fresh ask (never >= the ask), except a spread of <= CAP_AT_ASK_TICKS (2) ticks, where the
                      cap is the ask (a 1-2 tick index quote can still fill); then the WIDE CAP <= the FRESH mid +
                      WIDE_CAP_FRAC (0.5) x half_spread, down to the tick, on > 2-tick spreads. The caps win over the floor.
   PARK (r247 ASK_CAP_STRATEGIES): the price above, then min(it, the fresh ask) - ask_cap(); never above the ask.
3. LET IT REST (the operator, 2026-12-10: "Lead it and let it rest. Don't chase it. Don't cancel it unless it's not
   coming back"). entry_engine posts exactly ONE order and never re-prices or re-posts it; it is cancelled only when it
   is not coming back: ONE_SHOT_GONE_THESIS (the plan stopped asking), _WINDOW (the entry window ended), _TIMEOUT (60 s),
   _RAN (the predicted mark more than 5% of premium above the limit: no late fills). The fire is then spent.

Constants in code, no config / env / configure.sh key (each a one-line edit: SPREAD_TIGHT_PCT, SPREAD_SKIP_PCT,
CUSHION_MIN, CUSHION_MAX, SPEED_FULL, VELOCITY_GAIN, ATR_WINDOW_S, CAP_AT_ASK_TICKS). MAX_QUOTE_AGE_S is meant to be re-set from
~/reviews/studies/QUOTE_STALENESS_20261210 (measured quote ages). Local READ-ONLY reads of feed_store.db; no broker call.
"""

from __future__ import annotations

import logging
import time
import sqlite3
from types import SimpleNamespace
from typing import Optional

logger = logging.getLogger(__name__)

MAX_QUOTE_AGE_S = 0.5        # the operator's spec: never price an entry on a quote older than this
QUOTE_HARD_CAP_S = 3.0       # backstop: the contract's own newest receipt (upstream lattice ~1.5 s)
FRESH_WAIT_S = 1.0           # how long to wait for a fresh quote (4 marks writes at 0.25 s), then post nothing
FRESH_POLL_S = 0.05          # re-read step while waiting (local sqlite read)
REST_QUOTE_STRATEGIES = ("RunawayContinuation",)   # r205: a dead basis -> one REST snapshot at the plan's BUILD (never the fire)
REST_QUOTE_TIMEOUT_S = 1.0   # r204: the snapshot's bound; no reply inside it -> no post this tick (not spent)
ORDER_LATENCY_S = 2.0        # post -> book L: no recorded post->ack on a paper week, so the 2 s paper value
VELOCITY_GAIN = 1.0          # r188: THE MAP's underlying at arrival = the newest underlying at send + this x v x L (the
                             # operator: "map out a properly led quote"); 0.0 = L-64's LM1 exactly (the underlying at
                             # send, no drift: best 2 s mark error 1.29 c on 12-10; LM10 with drift best chain $).
R185_VELOCITY_GAIN = 0.0     # the r185 fallback's arrival-ask lead as landed (v x L predicted the ask WORSE than the
                             # fresh ask, 0.86% vs 0.63% of premium, 5,275 points 12-07..12-09)
VELOCITY_WINDOW_S = 5.0      # underlying velocity: median of short-window slopes over the last 5 s ...
VELOCITY_MIN_SPAN_S = 1.0    # ... each slope over >= 1 s (averages the bid / ask bounce)
# r185 (LEAD.2) - THE TIGHT-QUOTE PRICE of the hybrid (spread_pct <= SPREAD_TIGHT_PCT 0.05):
INDEX_SYMBOLS = ("SPX", "SPXW", "QQQ", "SPY", "NDX", "XSP", "IWM")
# THE BUFFER: limit = predicted arrival ask + Q90 x premium. Q90 = the 90th percentile of (actual arrival ask -
# predicted arrival ask) / mid, calibrated on the 12-07..12-09 recorded streams (replay/calibrate.py; pooled decision
# points, see the r184 land notes). The smallest buffer that fills ~90% by construction.
Q90_INDEX = 0.020               # R185_VELOCITY_GAIN 0: max(dense index q90 0.0173 n 2007, all-pooled 0.0123), rounded UP (6 real index orders: 0.047)
Q90_EQUITY = 0.027              # r185: out-of-sample equity strict 2 s fills 87.5% at 0.013 (ONESHOT_FILLRATE_OOS)
OPEN_BUMP_INDEX = 0.010         # r185: + this share of premium for an index during OPEN_BUMP_ET
OPEN_BUMP_EQUITY = 0.020        # r185: + this share of premium for an equity during OPEN_BUMP_ET
OPEN_BUMP_ET = ((9, 30, 0), (9, 45, 0))   # half-open [09:30:00, 09:45:00) ET: the first 15 min filled 83.6% OOS
CEIL_PCT = 0.15              # hard ceiling: never above the fresh ask + 15% of the premium
# r188 (LEAD.4) - THE LEAD: one line each to re-set (LEAD_SPREAD_AWARE_20261211 may revise them tonight).
SPREAD_TIGHT_PCT = 0.05      # THE HYBRID (operator's pick 12-11): spread_pct <= this -> r185's led_price exactly (arrival
                             # ask + q90 [+ open bump], floor mid, ceiling ask + 15%); wider -> map-led; 0.0 = map-led everywhere
SPREAD_SKIP_PCT = None       # NO SKIP at any width (operator 12-11); a number re-enables: spread_pct over it -> no post
CUSHION_MIN = 0.0            # cushion share of the HALF-spread at speed 0 (a dead tape posts at the predicted mark)
CUSHION_MAX = 0.8            # cushion share of the half-spread at speed 1 (never the full spread); FROZEN_V5 cmax
SPEED_FULL = 0.5             # normalized speed (|v| / ATR_1m per second) at which the full cushion applies; FROZEN_V5 sf
ATR_WINDOW_S = 300.0         # the 1 m ATR's look-back (FROZEN_V5 atr_s: underlying quote mids, minute buckets)
CAP_AT_ASK_TICKS = 2         # a spread of <= this many ticks may post AT the ask; wider: one tick under it at most
WIDE_CAP_FRAC = 0.5          # operator 12-11: a > 5% wide quote's limit <= the FRESH mid + this x half-spread (down to the
                             # tick), applied after the ask cap; it wins over the mid floor; not on <= CAP_AT_ASK_TICKS
                             # spreads (there it would round down to the bid: SOFI 12-04 0.06 / 0.07 posted the bid, missed)


def _feed_db(db_path: Optional[str]) -> str:
    if db_path is not None:
        return db_path
    from utils.paths import feed_db_path
    return feed_db_path()


def _ro(db_path: Optional[str]):
    return sqlite3.connect(f"file:{_feed_db(db_path)}?mode=ro", uri=True, timeout=1.0)


def _one(c, sql, args=()):
    try:
        return c.execute(sql, args).fetchone()
    except sqlite3.Error:
        return None


def known_through(db_path: Optional[str] = None, conn=None) -> float:
    """The instant through which the store holds every quote received: marks_flush.start_epoch (candle_feed v5.13,
    every 0.25 s); a store without it (an older feed, a test fixture) falls back to the newest of chain_marks'
    updated_epoch and flush_series.start_epoch (one flush drains the whole buffer). 0.0 when unreadable."""
    try:
        c = conn or _ro(db_path)
        try:
            r = _one(c, "SELECT start_epoch FROM marks_flush WHERE id = 1")
            if r and r[0]:
                return float(r[0])
            best = 0.0
            for q in ("SELECT MAX(updated_epoch) FROM chain_marks", "SELECT MAX(start_epoch) FROM flush_series"):
                r = _one(c, q)
                if r and r[0] is not None:
                    best = max(best, float(r[0]))
            return best
        finally:
            if conn is None:
                c.close()
    except Exception:                                          # noqa: BLE001
        return 0.0


def _mid(b, a):
    try:
        b, a = float(b or 0.0), float(a or 0.0)
    except (TypeError, ValueError):
        return None
    if a > 0 and b > 0 and a >= b:
        return (a + b) / 2.0
    return None


def velocity(rows, t_end: float) -> float:
    """Robust underlying velocity ($/s): the MEDIAN of slopes over the last VELOCITY_WINDOW_S, each from a sample to the
    first sample >= VELOCITY_MIN_SPAN_S later. rows [(ts, mid)] in time order. 0.0 when too few samples."""
    w = [(t, m) for t, m in rows if t_end - VELOCITY_WINDOW_S - VELOCITY_MIN_SPAN_S <= t <= t_end + 1e-9]
    sl = []
    j = 0
    for i in range(len(w)):
        while j < len(w) and w[j][0] - w[i][0] < VELOCITY_MIN_SPAN_S:
            j += 1
        if j >= len(w):
            break
        sl.append((w[j][1] - w[i][1]) / (w[j][0] - w[i][0]))
    if not sl:
        return 0.0
    sl.sort()
    n = len(sl)
    return sl[n // 2] if n % 2 else 0.5 * (sl[n // 2 - 1] + sl[n // 2])


def atr_per_s(c, underlying: str, now: float) -> Optional[float]:
    """r188 (LEAD.4): the underlying's 1 m ATR per second, EXACTLY the frozen LEAD_SPREAD_AWARE_20261211 V5 definition
    (code/v5.py atr_s): the underlying's quote mids over the last ATR_WINDOW_S (300 s) bucketed by minute (epoch // 60,
    the forming minute included); each bucket with >= 2 mids has range max - min, widened to the previous bucket's
    last mid; ATR = the mean range / 60. None with no such bucket, a zero mean, or unreadable."""
    if not underlying:
        return None
    try:
        rows = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                         "ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch",
                         (underlying, float(now) - ATR_WINDOW_S, float(now))).fetchall()
    except sqlite3.Error:
        return None
    bars = {}
    for t, b, a in rows:
        m = _mid(b, a)
        if m is not None:
            bars.setdefault(int(float(t) // 60), []).append(m)
    tr, prev = [], None
    for k in sorted(bars):
        v = bars[k]
        if len(v) >= 2:
            hi, lo = max(v), min(v)
            if prev is not None:
                hi, lo = max(hi, prev), min(lo, prev)
            tr.append(hi - lo)
        prev = v[-1]
    if not tr:
        return None
    atr = sum(tr) / len(tr)
    return atr / 60.0 if atr > 0 else None


def read_book(streamer_symbol: str, underlying: str, now: float, db_path: Optional[str] = None):
    """The freshest option quote (bid, ask, q_rx, delta, gamma) and underlying (u, u_rx, u_at_q, v, atr_s = its 1 m ATR
    per second, r188) the store holds, with known_through. None when the option has no usable row. READ-ONLY, never raises."""
    try:
        c = _ro(db_path)
    except Exception:                                          # noqa: BLE001
        return None
    try:
        kt = known_through(conn=c)
        r = _one(c, "SELECT bid, ask, delta, gamma, updated_epoch FROM chain_marks WHERE streamer_symbol = ?",
                 (streamer_symbol,))
        bid = ask = q_rx = None
        delta = gamma = 0.0
        if r:
            bid, ask, delta, gamma, q_rx = r[0], r[1], float(r[2] or 0.0), float(r[3] or 0.0), float(r[4] or 0.0)
        s = _one(c, "SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND ts_epoch >= ? "
                    "AND ts_epoch <= ? ORDER BY ts_epoch DESC LIMIT 1", (streamer_symbol, now - 60.0, now))
        if s and (q_rx is None or float(s[0]) > q_rx):
            q_rx, bid, ask = float(s[0]), s[1], s[2]
        try:
            bid, ask = float(bid or 0.0), float(ask or 0.0)
        except (TypeError, ValueError):
            return None
        if q_rx is None or ask <= 0 or bid < 0 or ask < bid:
            return None
        # the underlying: quote_series history + its chain_marks row (the fast store)
        rows = []
        if underlying:
            try:
                rows = [(float(t), _mid(b, a)) for t, b, a in c.execute(
                    "SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND ts_epoch >= ? "
                    "AND ts_epoch <= ? ORDER BY ts_epoch", (underlying, now - VELOCITY_WINDOW_S - 10.0, now))]
            except sqlite3.Error:
                rows = []
            u = _one(c, "SELECT bid, ask, updated_epoch FROM chain_marks WHERE streamer_symbol = ?", (underlying,))
            if u and u[2] and _mid(u[0], u[1]) is not None and (not rows or float(u[2]) > rows[-1][0]):
                rows.append((float(u[2]), _mid(u[0], u[1])))
        rows = [x for x in rows if x[1] is not None]

        def at(t):
            got = None
            for ts, m in rows:
                if ts <= t + 1e-9:
                    got = (ts, m)
                else:
                    break
            return got
        u_now = rows[-1] if rows else None
        u_q = at(q_rx)
        v = velocity(rows, u_now[0]) if u_now is not None else 0.0
        vega = iv = None                                       # r205b: the chain row's vega / iv (the ARMED IV term)
        try:
            gv = _one(c, "SELECT vega, iv FROM chain_marks WHERE streamer_symbol = ?", (streamer_symbol,))
            if gv:
                vega = float(gv[0]) if gv[0] is not None else None
                iv = float(gv[1]) if gv[1] is not None else None
        except (sqlite3.Error, TypeError, ValueError):
            vega = iv = None
        return SimpleNamespace(sym=streamer_symbol, bid=bid, ask=ask, q_rx=q_rx, delta=delta, gamma=gamma,
                               known=kt, u=u_now[1] if u_now else None, u_rx=u_now[0] if u_now else None,
                               u_at_q=u_q[1] if u_q else None, v=v, atr_s=atr_per_s(c, underlying, now),
                               vega=vega, iv=iv)
    finally:
        c.close()


def info_age(book, now: float) -> float:
    """now - the instant through which this quote is known to be the contract's newest."""
    return max(0.0, float(now) - max(float(book.q_rx or 0.0), float(book.known or 0.0)))


def fresh(book, now: float):
    """(ok, why) - the freshness guard (header 1)."""
    if book is None:
        return False, "no usable quote for the contract"
    own = float(now) - float(book.q_rx or 0.0)
    if own > QUOTE_HARD_CAP_S:
        return False, f"the contract's own newest quote is {own:.1f} s old (over {QUOTE_HARD_CAP_S:.0f} s)"
    a = info_age(book, now)
    if a > MAX_QUOTE_AGE_S:
        return False, f"quote {a:.2f} s old (over {MAX_QUOTE_AGE_S:.2f} s; store current to {float(now) - book.known:.2f} s ago)"
    return True, f"quote {a:.2f} s old (received {own:.2f} s ago)"


def rest_quote(occ: str, timeout_s: float = None):
    """r204 (ENTRY.9 A) - ONE TastyTrade REST market-data read of an equity option: ((bid, ask), latency_s) or (None, why).
    The SDK's get_market_data on the bot's OPEN session (never a login) and loop (data/tasty_client), bounded by REST_QUOTE_TIMEOUT_S; a
    timeout cancels the request. A crossed / locked / zero-ask / missing quote is refused. Never raises."""
    import asyncio
    t0 = time.time()
    fut = None
    try:
        from tastytrade.market_data import get_market_data
        from tastytrade.order import InstrumentType
        from data import tasty_client as _tc
        session = _tc._session                                  # the bot's OPEN session only: never a login here
        if session is None:
            return None, "no TastyTrade session open (no REST snapshot)"
        get_loop = _tc.get_loop
        fut = asyncio.run_coroutine_threadsafe(get_market_data(session, str(occ), InstrumentType.EQUITY_OPTION),
                                               get_loop())
        md = fut.result(timeout=REST_QUOTE_TIMEOUT_S if timeout_s is None else float(timeout_s))
        b = float(md.bid) if getattr(md, "bid", None) is not None else None
        a = float(md.ask) if getattr(md, "ask", None) is not None else None
        lat = time.time() - t0
        if b is None or a is None or a <= 0 or b < 0 or a <= b:
            return None, f"REST quote unusable ({b} / {a}, {lat:.2f} s)"
        return (b, a), lat
    except Exception as exc:                                   # noqa: BLE001
        if fut is not None:
            try:
                fut.cancel()
            except Exception:                                  # noqa: BLE001
                pass
        return None, f"REST quote failed after {time.time() - t0:.2f} s ({type(exc).__name__}: {exc})"


def snapshot_book(base, sym: str, bid: float, ask: float, rx: float):
    """r204 (ENTRY.9 A) - a book whose quote is the REST snapshot received at rx: the stored book's greeks and underlying
    (base may be None: no greeks, no underlying -> the map moves nothing), bid / ask from the snapshot, q_rx = known =
    rx, the underlying at the quote = the newest underlying."""
    if base is None:
        return SimpleNamespace(sym=sym, bid=float(bid), ask=float(ask), q_rx=float(rx), delta=0.0, gamma=0.0,
                               known=float(rx), u=None, u_rx=None, u_at_q=None, v=0.0, atr_s=None)
    out = SimpleNamespace(**vars(base))
    out.bid, out.ask, out.q_rx, out.known = float(bid), float(ask), float(rx), float(rx)
    out.u_at_q = base.u
    return out


def _shift(book, gain: Optional[float] = None):
    """THE PRICE MAP's move (L-64 LM1 + the velocity lead): delta x dU + 1/2 gamma x dU^2, dU = (the freshest
    underlying mid known at send + gain x v x L) - the underlying at the option quote's receipt; gain None =
    VELOCITY_GAIN (the map), R185_VELOCITY_GAIN for the r185 fallback. (dU, shift); 0 without an underlying or a sane
    delta."""
    if book.u is None or book.u_at_q is None:
        return 0.0, 0.0
    d = float(book.delta or 0.0)
    if not (-1.0 <= d <= 1.0):
        d = 0.0
    g = float(book.gamma or 0.0)
    if not (0.0 <= g < 1.0):
        g = 0.0
    k = VELOCITY_GAIN if gain is None else float(gain)
    du = (float(book.u) + k * float(book.v or 0.0) * ORDER_LATENCY_S) - float(book.u_at_q)
    return du, d * du + 0.5 * g * du * du


def predicted_mark(book, now: float = 0.0):
    """The predicted arrival MARK from THE PRICE MAP: the fresh mid (anchor at the option quote's receipt) moved by
    _shift to the underlying expected at arrival (the newest underlying at send + VELOCITY_GAIN x v x L) through the
    contract's live delta + 1/2 gamma dU^2. The lead's base and RAN's clock. None on an unusable book."""
    try:
        if float(book.ask) <= 0 or float(book.bid) < 0 or float(book.ask) < float(book.bid):
            return None
        return 0.5 * (float(book.bid) + float(book.ask)) + _shift(book)[1]
    except Exception:                                          # noqa: BLE001
        return None


# ─── r185 (LEAD.2): the hybrid's tight-quote price (spread_pct <= SPREAD_TIGHT_PCT) ───
def predicted_ask(book):
    """r185 (the hybrid's tight price): the predicted ARRIVAL ASK: the fresh ask moved by _shift at R185_VELOCITY_GAIN (the whole quote
    moves; no spread is guessed)."""
    return float(book.ask) + _shift(book, R185_VELOCITY_GAIN)[1]


def in_open_bump(now) -> bool:
    """True when epoch `now` falls in OPEN_BUMP_ET ([09:30:00, 09:45:00) ET), read in ET by utils.time_utils.ET (the
    bot's own zone object: DST-safe). Unreadable -> False."""
    try:
        from datetime import datetime
        from utils.time_utils import ET
        t = datetime.fromtimestamp(float(now), ET)
        hms = (t.hour, t.minute, t.second)
        return OPEN_BUMP_ET[0] <= hms < OPEN_BUMP_ET[1]
    except Exception:                                          # noqa: BLE001
        return False


def q90_for(symbol: str, now=None) -> float:
    """The buffer (share of premium): Q90_INDEX / Q90_EQUITY, + OPEN_BUMP_INDEX / OPEN_BUMP_EQUITY in OPEN_BUMP_ET."""
    idx = str(symbol or "").upper() in INDEX_SYMBOLS
    q = Q90_INDEX if idx else Q90_EQUITY
    if now is not None and in_open_bump(now):
        q += OPEN_BUMP_INDEX if idx else OPEN_BUMP_EQUITY
    return q


ASK_CAP_STRATEGIES = ("PARK",)    # r247 (PARK.12): these plans' one-shot BUY is the led price, never above the live ask


def ask_cap(book, limit):
    """r247 (PARK.12) - (price, capped, ask). A buy limit above the fresh quote's ask comes down to the ask (capped
    True); at / under it, unchanged (capped False). The ask is a listed price (the venue's own quote), so the result is
    on the tick. An unusable quote or no limit -> (limit, False, None): the caller's own refusal paths decide. Pure,
    never raises."""
    try:
        if limit is None:
            return limit, False, None
        b, a = float(book.bid), float(book.ask)
        if a <= 0 or b < 0 or a < b:
            return limit, False, None
        lim = float(limit)
        if lim > a + 1e-9:
            return round(a, 4), True, a
        return lim, False, a
    except Exception:                                          # noqa: BLE001
        return limit, False, None


def led_price(book, now: float, symbol: str = ""):
    """r185 - the hybrid's TIGHT price (spread_pct <= SPREAD_TIGHT_PCT only). (price, detail) - limit = the predicted arrival ask + q90 x
    premium, up to the tick; floor the fresh
    mid; ceiling the fresh ask + CEIL_PCT of the premium (a guard only). price None on an unusable book."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    b, a = float(book.bid), float(book.ask)
    if a <= 0 or b < 0 or a < b:
        return None, "unusable quote"
    mid = (a + b) / 2.0
    du, sh = _shift(book, R185_VELOCITY_GAIN)
    pa = a + sh
    buf = q90_for(symbol, now) * mid
    ceiling = a + CEIL_PCT * mid
    target = min(max(pa + buf, mid), ceiling)
    inc = _increment(symbol, target, b, a)
    price = round(snap_fill(target, "buy", inc=inc, bid=b, ask=ceiling), 4)
    det = (f"lead: ask {a:.2f} + d {float(book.delta or 0):+.2f} x dU {du:+.3f} (v {float(book.v or 0):+.3f}/s x "
           f"{ORDER_LATENCY_S:.0f} s) = arrival ask {pa:.3f} + q90 {buf:.3f} -> {price:.2f} (floor mid {mid:.3f}, "
           f"ceiling {ceiling:.2f})")
    return price, det


def spread_pct(book):
    """(ask - bid) / mid of the fresh quote, or None on an unusable one."""
    try:
        b, a = float(book.bid), float(book.ask)
    except Exception:                                          # noqa: BLE001
        return None
    m = _mid(b, a)
    if m is None or m <= 0:
        return None
    return (a - b) / m


def speed(book):
    """(speed in [0, 1], normalized |v| / ATR_1m-per-second or None): the tape's speed. No ATR / no velocity -> 0."""
    try:
        v = abs(float(getattr(book, "v", 0.0) or 0.0))
        atr_s = float(getattr(book, "atr_s", 0.0) or 0.0)
    except (TypeError, ValueError):
        return 0.0, None
    if atr_s <= 0 or SPEED_FULL <= 0:
        return 0.0, None
    raw = v / atr_s
    return max(0.0, min(1.0, raw / SPEED_FULL)), raw


def lead_limit(book, now: float, symbol: str = ""):
    """(price, detail, cls) - THE one-shot entry price (header 2). cls 'POST' with a price; 'SKIP' (only when
    SPREAD_SKIP_PCT is set and exceeded: no post, the caller spends the fire) with price None; None on an unusable
    quote."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    try:
        b, a = float(book.bid), float(book.ask)
    except Exception:                                          # noqa: BLE001
        return None, "unusable quote", None
    if a <= 0 or b < 0 or a < b or a + b <= 0:
        return None, "unusable quote", None
    mid = (a + b) / 2.0
    spread = a - b
    sp = spread / mid
    if SPREAD_SKIP_PCT is not None and sp > SPREAD_SKIP_PCT + 1e-12:
        return None, f"bid {b:.2f} ask {a:.2f} spread {100.0 * sp:.1f}% > {100.0 * SPREAD_SKIP_PCT:.0f}%", "SKIP"
    if SPREAD_TIGHT_PCT > 0 and sp <= SPREAD_TIGHT_PCT + 1e-12:             # the hybrid: r185 on a tight quote
        p, d = led_price(book, now, symbol)
        return p, f"r185 TIGHT {100.0 * sp:.1f}% <= {100.0 * SPREAD_TIGHT_PCT:.0f}%: {d}", ("POST" if p is not None else None)
    du, sh = _shift(book)
    pm = mid + sh
    spd, raw = speed(book)
    cushion = 0.5 * spread * (CUSHION_MIN + (CUSHION_MAX - CUSHION_MIN) * spd)
    target = pm + cushion
    inc = _increment(symbol, max(target, mid), b, a)
    inc = float(inc) if inc and float(inc) > 0 else 0.01
    ticks = int(round(spread / inc + 1e-9))
    if ticks <= CAP_AT_ASK_TICKS:
        cap = a
    else:
        cap = snap_fill(a - 0.5 * inc, "sell", inc=inc)       # the highest grid price strictly under the ask
    if cap <= 1e-9:
        return None, f"no price under the ask {a:.2f} on the {inc:.2f} tick", None
    price = max(snap_fill(target, "buy", inc=inc, bid=b, ask=a), snap_fill(mid, "buy", inc=inc, bid=b, ask=a))
    price = round(min(price, cap), 4)
    wcap = None
    if ticks > CAP_AT_ASK_TICKS:                               # the 1-2 tick exception stays (the cap would be the bid)
        wcap = snap_fill(mid + WIDE_CAP_FRAC * 0.5 * spread, "sell", inc=inc)   # r188: the wide cap, DOWN to the tick
        price = round(min(price, wcap), 4)
    det = (f"lead: mid {mid:.3f} spread {spread:.2f} ({100.0 * sp:.1f}%, {ticks} tick) + d {float(book.delta or 0):+.2f}"
           f" x dU {du:+.3f} (map: u at send + {VELOCITY_GAIN:g} x v x {ORDER_LATENCY_S:g} s) = predicted_mark {pm:.3f}; speed {spd:.2f} (|v| {abs(float(book.v or 0)):.3f}/s, "
           + (f"{raw:.2f} ATR/s" if raw is not None else "no ATR") +
           f") -> cushion {cushion:.3f} ({CUSHION_MIN + (CUSHION_MAX - CUSHION_MIN) * spd:.2f} x half-spread) -> "
           f"limit {price:.2f} (floor mid, cap {'ask' if ticks <= CAP_AT_ASK_TICKS else 'ask - 1 tick'} {cap:.2f}, "
           + (f"wide cap mid + {WIDE_CAP_FRAC:g} x half {wcap:.2f})" if wcap is not None else "no wide cap on <= 2 ticks)"))
    return price, det, "POST"
