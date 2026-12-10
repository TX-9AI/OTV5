"""
execution/lead_entry.py  v5.1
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
2. LEAD IT PRECISELY - led_price(). The predicted ARRIVAL ASK: the fresh ask + delta x dU + 1/2 gamma x dU^2,
   dU = (the freshest underlying mid + VELOCITY_GAIN x v x L) - the underlying at the option quote's receipt; v = the
   median of the underlying's >= 1 s slopes over the last 5 s; L = ORDER_LATENCY_S (2 s, no post->ack recorded on a
   paper week); VELOCITY_GAIN = 0 (OFF: the drift term predicted worse than the fresh ask on the 12-07..12-09 streams);
   delta / gamma = the chain's live greeks (chain_marks). The whole quote moves, no spread is guessed. LIMIT = that +
   Q90 x premium (the 90th percentile of actual - predicted arrival ask, calibrated on 12-07..12-09, per index /
   equity, rounded UP: "a few cents over is better than two bucks chasing it"; r185: equity 0.027 and + OPEN_BUMP in
   the first 15 min, from the 232-fire out-of-sample check), up to the tick; floor the fresh mid;
   CEILING the fresh ask + CEIL_PCT (15%) of the premium (a guard only).
3. LET IT REST (the operator, 2026-12-10: "Lead it and let it rest. Don't chase it. Don't cancel it unless it's not
   coming back"). entry_engine posts exactly ONE order and never re-prices or re-posts it; it is cancelled only when it
   is not coming back: ONE_SHOT_GONE_THESIS (the plan stopped asking), _WINDOW (the entry window ended), _TIMEOUT (60 s),
   _RAN (the predicted mark more than 5% of premium above the limit: no late fills). The fire is then spent.

Constants in code, no config / env / configure.sh key. MAX_QUOTE_AGE_S is meant to be re-set from
~/reviews/studies/QUOTE_STALENESS_20261210 (measured quote ages). Local READ-ONLY reads of feed_store.db; no broker call.
"""

from __future__ import annotations

import logging
import sqlite3
from types import SimpleNamespace
from typing import Optional

logger = logging.getLogger(__name__)

MAX_QUOTE_AGE_S = 0.5        # the operator's spec: never price an entry on a quote older than this
QUOTE_HARD_CAP_S = 3.0       # backstop: the contract's own newest receipt (upstream lattice ~1.5 s)
FRESH_WAIT_S = 1.0           # how long to wait for a fresh quote (4 marks writes at 0.25 s), then post nothing
FRESH_POLL_S = 0.05          # re-read step while waiting (local sqlite read)
ORDER_LATENCY_S = 2.0        # post -> book L: no recorded post->ack on a paper week, so the 2 s paper value
VELOCITY_GAIN = 0.0          # OFF: v x L predicted the arrival ask WORSE than the fresh ask (0.86% vs 0.63% of premium,
                             # 5,275 pooled points 12-07..12-09); the calibrated Q90 buffer does the leading. v is still
                             # computed (and logged); 1.0 turns the drift term back on.
VELOCITY_WINDOW_S = 5.0      # underlying velocity: median of short-window slopes over the last 5 s ...
VELOCITY_MIN_SPAN_S = 1.0    # ... each slope over >= 1 s (averages the bid / ask bounce)
INDEX_SYMBOLS = ("SPX", "SPXW", "QQQ", "SPY", "NDX", "XSP", "IWM")
# THE BUFFER: limit = predicted arrival ask + Q90 x premium. Q90 = the 90th percentile of (actual arrival ask -
# predicted arrival ask) / mid, calibrated on the 12-07..12-09 recorded streams (replay/calibrate.py; pooled decision
# points, see the r184 land notes). The smallest buffer that fills ~90% by construction.
Q90_INDEX = 0.020               # VELOCITY_GAIN 0: max(dense index q90 0.0173 n 2007, all-pooled 0.0123), rounded UP (6 real index orders: 0.047)
Q90_EQUITY = 0.027              # r185: out-of-sample equity strict 2 s fills 87.5% at 0.013 (ONESHOT_FILLRATE_OOS)
OPEN_BUMP_INDEX = 0.010         # r185: + this share of premium for an index during OPEN_BUMP_ET
OPEN_BUMP_EQUITY = 0.020        # r185: + this share of premium for an equity during OPEN_BUMP_ET
OPEN_BUMP_ET = ((9, 30, 0), (9, 45, 0))   # half-open [09:30:00, 09:45:00) ET: the first 15 min filled 83.6% OOS
CEIL_PCT = 0.15              # hard ceiling: never above the fresh ask + 15% of the premium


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


def read_book(streamer_symbol: str, underlying: str, now: float, db_path: Optional[str] = None):
    """The freshest option quote (bid, ask, q_rx, delta, gamma) and underlying (u, u_rx, u_at_q, v) the store holds,
    with known_through. None when the option has no usable row. READ-ONLY, never raises."""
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
        return SimpleNamespace(sym=streamer_symbol, bid=bid, ask=ask, q_rx=q_rx, delta=delta, gamma=gamma,
                               known=kt, u=u_now[1] if u_now else None, u_rx=u_now[0] if u_now else None,
                               u_at_q=u_q[1] if u_q else None, v=v)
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


def _shift(book):
    """The option quote's shift to arrival: delta x dU + 1/2 gamma x dU^2, dU = (freshest underlying + v x L) -
    the underlying at the option quote's receipt. (dU, shift); 0 without an underlying or a sane delta."""
    if book.u is None or book.u_at_q is None:
        return 0.0, 0.0
    d = float(book.delta or 0.0)
    if not (-1.0 <= d <= 1.0):
        d = 0.0
    g = float(book.gamma or 0.0)
    if not (0.0 <= g < 1.0):
        g = 0.0
    du = (float(book.u) + VELOCITY_GAIN * float(book.v or 0.0) * ORDER_LATENCY_S) - float(book.u_at_q)
    return du, d * du + 0.5 * g * du * du


def predicted_ask(book):
    """The predicted ARRIVAL ASK: the fresh ask moved by _shift (the whole quote moves; no spread is guessed)."""
    return float(book.ask) + _shift(book)[1]


def predicted_mark(book, now: float = 0.0):
    """The predicted arrival mid (RAN's clock), or None on an unusable book."""
    try:
        if float(book.ask) <= 0 or float(book.bid) < 0 or float(book.ask) < float(book.bid):
            return None
        return 0.5 * (float(book.bid) + float(book.ask)) + _shift(book)[1]
    except Exception:                                          # noqa: BLE001
        return None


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


def led_price(book, now: float, symbol: str = ""):
    """(price, detail) - limit = the predicted arrival ask + q90 x premium (header 2), up to the tick; floor the fresh
    mid; ceiling the fresh ask + CEIL_PCT of the premium (a guard only). price None on an unusable book."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    b, a = float(book.bid), float(book.ask)
    if a <= 0 or b < 0 or a < b:
        return None, "unusable quote"
    mid = (a + b) / 2.0
    du, sh = _shift(book)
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
