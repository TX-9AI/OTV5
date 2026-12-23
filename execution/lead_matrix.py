"""
execution/lead_matrix.py  v5.1
v5.1  2026-12-23  OTV5 r216b (LEAD.6) — NEW stop_limit and is_stop_reason: the INDEX STOP (SPX / SPXW / QQQ, a
      stop-class exit reason) posts ONE marketable limit one tick under the fresh bid (STOP_UNDER_BID_TICKS 1; a book
      wider than STOP_MAX_SPREAD_TICKS 3 falls back to the r216 led close).
v5.0  2026-12-23  OTV5 r216 (LEAD.5) — NEW. THE LED ORDER - ONE PRICE FROM THE PLAN'S PRICE MATRIX AT THE
UNDERLYING EXPECTED WHEN THE ORDER RESTS, FOR EXITS (THE STOPS INCLUDED) AND RUNAWAY ENTRIES.

The operator, 2026-12-22: "So you know what the price should be, and you know that it's moving. What part am I
missing here?" / "We have a matrix & millisecond confirmation--use it." / (the SPX 12-22 floor exit) "It looked
panicked and did not have the calm cool one shot precision that I was expecting." Standing orders: 12-04 "lead the
target" + "losing exits ... anticipating mark so we're not playing catch up" (REC-20261204-3 (2), never built until
now); 12-10 "one entry order led to the predicted mark, capped at ask".

THE MATRIX (an exit-side twin of runaway_plan's ARMED matrix, built on the contract's own live 0.25 s read):
  rows      S_i = S_now + i x STEP, STEP = the underlying move worth ONE option tick = tick / |delta| (never under one
            underlying cent), so adjacent rows differ by one option tick and "the underlying crossed to the next row"
            is "the led price moved one tick";
  row price m_i = mid + delta x (S_i - S_at_quote) + 1/2 gamma x (S_i - S_at_quote)^2 (runaway_plan.price_row's
            projection; no theta / IV term over ~1 s);
  the pick  S_rest = S_now + v x LATENCY_S (v = lead_entry.velocity, the underlying's median 5 s slope; LATENCY_S
            the measured post -> rest time of the class) -> the nearest row: VELOCITY ONLY PICKS THE ROW.
THE PRICE (pure; one function for paper and live):
  sell (an exit): min(today's mark order price, the row's price DOWN to the tick), NEVER UNDER THE FRESH BID;
  buy  (an entry): max(today's price, the row's price UP to the tick), NEVER OVER THE FRESH ASK.
  The lead only ever moves the price TOWARD the fill - a still or favourable tape posts exactly today's price (r178
  mark_order.mark_limit / r209 live_limit). A delta that cannot move the map (|delta| < MIN_DELTA), a missing
  underlying, a stale or unusable quote -> no lead (today's price, said in the line).
THE ORDER'S LIFE (exit_engine v5.45): a led close rests at least LATENCY_S x MIN_LIFE_X (it cannot have rested before);
  after that it is REPLACED in place (r214's replace_order) only when the led price moves to another row; an
  unchanged row keeps resting (no time-loop re-price). The tick's order ceiling and budget are r178's / r214's.
READ-ONLY, local (lead_entry.read_book on the feed store); no broker call, no knob (code constants, set from the
r216 measurement ~/otv5_builds/lead1222/replay/ and the Part C read 12-07..12-22: option-mark velocity over 3-15 s
does NOT predict the mark 1-3 s ahead (k = 0 had the lowest error in every class); the value is moving the price toward
the fill side on a moving map, bounded by the bid and the mark).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Optional

# ─── constants (code, not knobs; the r216 measurement) ───────────────────────────────────────────────────────────────
INDEX_SYMBOLS = ("SPX", "SPXW", "QQQ", "SPY", "NDX", "XSP", "IWM")
LATENCY_S = {"index": 1.0, "equity": 1.0}   # post -> resting + half the 1.5 s quote cadence, by class (r216 measure:
                                 # live entry post -> broker fill median 0.33 s, n 3; exit post -> fill ~2 s; quotes every
                                 # 1.5 s per contract; prediction k = 0 beat any speed gain - the lead is kept short)
MIN_LIFE_X = 1.0                 # a led close is never replaced younger than this x LATENCY_S
POLL_S = 0.5                     # a led close's poll step (get_order + one local book read)
MIN_DELTA = 0.02                 # |delta| under this cannot move the map: no lead
MAX_ROWS = 10                    # the pick never leads more than this many rows (option ticks) past today's price
UNDERLYING_TICK = 0.01
# r216b (LEAD.6) - THE INDEX STOP: ONE marketable limit ONE tick under the fresh bid (it executes at the live bid or better;
# one tick is the most it can give up against the bid). Part C, arrival model, INDEX exits n 21: +$8.33 / contract, 90% CI
# [+3.71, +13.19] vs the mark post; equities no gain - so index only. Index spreads 12-07..12-22: 1-3 ticks but for two
# 10-11 tick books; a wider book than STOP_MAX_SPREAD_TICKS falls back to the r216 led close.
STOP_SYMBOLS = ("SPX", "SPXW", "QQQ")
STOP_UNDER_BID_TICKS = 1
STOP_MAX_SPREAD_TICKS = 3
# the STOP CLASS (substrings of the exit reason): the floor, the r190 structure exit, the hard / level stops and the delta
# floors. NOT the fizzle, the profit lock, the trails, a handoff, the thesis / backstop exits or the EOD closes.
STOP_REASONS = ("runaway_floor_", "runaway_structure_", "hard_stop", "stop_hit", "structure_stop", "adopted_stop",
                "park_stop", "delta_floor")
STOP_EXCLUDE = ("handoff", "hard_close", "profit_lock", "fizzle", "trail", "lock")


def is_stop_reason(reason: str) -> bool:
    """r216b - True for a stop-class exit reason (STOP_REASONS, none of STOP_EXCLUDE). Pure."""
    r = str(reason or "").lower()
    return any(k in r for k in STOP_REASONS) and not any(k in r for k in STOP_EXCLUDE)


def klass(symbol: str) -> str:
    return "index" if str(symbol or "").upper() in INDEX_SYMBOLS else "equity"


def latency_s(symbol: str) -> float:
    return float(LATENCY_S[klass(symbol)])


def min_life_s(symbol: str) -> float:
    return MIN_LIFE_X * latency_s(symbol)


def _base(bid, ask, side, symbol):
    from execution import mark_order as _MO
    return _MO.mark_limit(bid, ask, side, symbol)


def matrix_row(book, inc, latency, side=None):
    """(i, S_i, m_i, step, S_rest, why) - the exit-side matrix's row at the underlying expected at rest; i None (with
    why) when the map cannot move. Pure."""
    try:
        b, a = float(book.bid), float(book.ask)
        if a <= 0 or b < 0 or a < b:
            return None, None, None, None, None, "unusable quote"
        d = float(getattr(book, "delta", 0.0) or 0.0)
        g = float(getattr(book, "gamma", 0.0) or 0.0)
        g = g if 0.0 <= g < 1.0 else 0.0
        u, uq = getattr(book, "u", None), getattr(book, "u_at_q", None)
        if u is None or uq is None:
            return None, None, None, None, None, "no underlying in the store"
        if not (MIN_DELTA <= abs(d) <= 1.0):
            return None, None, None, None, None, f"delta {d:+.3f} cannot move the map"
        inc = float(inc) if inc and float(inc) > 0 else 0.01
        step = max(UNDERLYING_TICK, inc / abs(d))
        v = float(getattr(book, "v", 0.0) or 0.0)
        s_rest = float(u) + v * float(latency)
        i = int(round((s_rest - float(u)) / step))
        i = max(-MAX_ROWS, min(MAX_ROWS, i))
        s_i = float(u) + i * step
        ds = s_i - float(uq)
        m_i = 0.5 * (a + b) + d * ds + 0.5 * g * ds * ds
        return i, s_i, max(m_i, 0.0), step, s_rest, ""
    except Exception as exc:                                   # noqa: BLE001
        return None, None, None, None, None, f"row failed ({type(exc).__name__}: {exc})"


def led_limit(book, side: str, symbol: str, base=None, latency=None):
    """(price, how, lead) - THE LED PRICE on `book` (lead_entry.read_book's shape). side 'sell' | 'buy'. base = today's
    price for the same quote (None -> mark_order.mark_limit). lead = SimpleNamespace(row, S_rest, step, m_row, base,
    bound) for the record. price None on an unusable quote. Pure, never raises."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    sd = str(side or "").strip().lower()
    if sd not in ("buy", "sell"):
        raise ValueError("led_limit: side must be 'buy' or 'sell', got %r" % (side,))
    try:
        b, a = float(book.bid), float(book.ask)
    except Exception:                                          # noqa: BLE001
        return None, "unusable quote", None
    if a <= 0 or b < 0 or a < b:
        return None, f"unusable quote {b} / {a}", None
    if base is None:
        base = _base(b, a, sd, symbol)
    if base is None:
        return None, f"no mark price on {b:.2f} / {a:.2f}", None
    lat = latency_s(symbol) if latency is None else float(latency)
    inc = _increment(symbol, 0.5 * (a + b), b, a)
    inc = float(inc) if inc and float(inc) > 0 else 0.01
    i, s_i, m_i, step, s_rest, why = matrix_row(book, inc, lat, sd)
    lead = SimpleNamespace(row=i, S_rest=s_rest, step=step, m_row=m_i, base=float(base), bound="mark", inc=inc,
                           latency=lat, v=float(getattr(book, "v", 0.0) or 0.0))
    if i is None:
        return round(float(base), 4), f"no lead ({why}): mark {float(base):.2f}", lead
    if sd == "sell":
        p = snap_fill(m_i + 1e-9, "sell", inc=inc)
        px, lead.bound = (p, "row") if p < float(base) - 1e-9 else (float(base), "mark")
        if b > 0 and px < b - 1e-9:
            px, lead.bound = b, "bid"                          # NEVER under the fresh bid
    else:
        p = snap_fill(m_i - 1e-9, "buy", inc=inc)
        px, lead.bound = (p, "row") if p > float(base) + 1e-9 else (float(base), "mark")
        if px > a + 1e-9:
            px, lead.bound = a, "ask"                          # NEVER over the fresh ask
    how = (f"led: S {float(book.u):.2f} + v {lead.v:+.3f}/s x {lat:g} s = {s_rest:.2f} -> row {i:+d} (S {s_i:.2f}, "
           f"step {step:.3f} = tick {inc:g} / |d {float(book.delta):+.2f}|) m {m_i:.3f}; mark price {float(base):.2f}"
           f" on {b:.2f} / {a:.2f} -> {px:.2f} ({lead.bound} bound)")
    return round(float(px), 4), how, lead


def read_led(streamer_symbol: str, underlying: str, side: str, symbol: str, now: float, db_path=None):
    """(price, how, lead, book) - one local read of the contract's freshest quote (lead_entry.read_book) judged by the
    EXISTING freshness rule (lead_entry.fresh); price None when the read is unusable or stale (the caller keeps its
    own price). Never raises."""
    try:
        from execution import lead_entry as _LE
        book = _LE.read_book(str(streamer_symbol or ""), str(underlying or ""), float(now), db_path)
        ok, fwhy = _LE.fresh(book, float(now))
        if book is None or not ok:
            return None, f"no fresh read ({fwhy})", None, book
        px, how, lead = led_limit(book, side, symbol)
        return px, how, lead, book
    except Exception as exc:                                   # noqa: BLE001
        return None, f"led read failed ({type(exc).__name__}: {exc})", None, None


def stop_limit(book, symbol: str):
    """r216b (LEAD.6) - (price, how) of an INDEX STOP-CLASS close: snap_down(fresh bid - STOP_UNDER_BID_TICKS x tick),
    never under one tick; price None (how says why) off the index list, on an unusable book, a zero bid or a spread over
    STOP_MAX_SPREAD_TICKS ticks (the caller falls back to the r216 led close). Pure, never raises."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    try:
        if str(symbol or "").upper() not in STOP_SYMBOLS:
            return None, f"{symbol} is not an index stop symbol"
        b, a = float(book.bid), float(book.ask)
        if not (a >= b > 0):
            return None, f"unusable book {b} / {a}"
        inc = _increment(symbol, 0.5 * (a + b), b, a)
        inc = float(inc) if inc and float(inc) > 0 else 0.01
        ticks = int(round((a - b) / inc + 1e-9))
        if ticks > STOP_MAX_SPREAD_TICKS:
            return None, f"spread {ticks} ticks > {STOP_MAX_SPREAD_TICKS}"
        px = snap_fill(b - STOP_UNDER_BID_TICKS * inc + 1e-9, "sell", inc=inc)   # no bid passed: it may sit under it
        px = max(px, inc)
        return round(px, 4), (f"index stop: bid {b:.2f} - {STOP_UNDER_BID_TICKS} tick ({inc:g}) = {px:.2f} on "
                              f"{b:.2f} / {a:.2f} ({ticks} tick spread; marketable, fills at the live bid or better)")
    except Exception as exc:                                   # noqa: BLE001
        return None, f"stop price failed ({type(exc).__name__}: {exc})"
