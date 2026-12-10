"""
execution/mark_order.py  v5.1
v5.1  2026-12-10  OTV5 r184 (LEAD.1) — THE "UNCHANGED ON A LIVE STREAM" CLAUSE READS WHETHER THE STORE IS CURRENT FOR THE
      CONTRACT, NOT ANY CONTRACT'S NEWEST ROW. stream_epoch() is execution/lead_entry.known_through(): the instant every
      quote received before it is in chain_marks (candle_feed v5.13 marks_flush, every 0.25 s) - so an old row passes only
      when no newer quote for that contract can exist past that instant (QUOTE_STALENESS_20261210 item 2). Exits read it
      (_post_mark); entries no longer use this module's clock (lead_entry's freshness guard, r184).
v5.0  2026-12-04  OTV5 r178 (MARK.2) — new. RAPID MARK ORDERS: THE PRICE, THE CLOCK AND THE PLAN-FILE CHOICE.
      The operator, 2026-12-04 (~12:00 ET): "Yes, and I'm not saying there's not a place for the ladder but I think
      rapid firing Mark orders to open and close is better than what we're doing"; earlier: "Our ladder isn't saving
      any money if it's walking rungs on a tape that's moving against us" and "losing exits post at the mark, never
      walk to the bid". LIVE SOFI 2026-12-04: the entry BUY on 0.06 / 0.07 opened at the bid 0.06 (the ladder's opener)
      and missed while the tape left; the stop close then walked 0.08, 0.08, the bid 0.06 (LIVE.6).

THE RULE, for every plan whose plan file says PRICING = "mark" (Runaway and PARK), entries AND exits, every exit
reason including the stops:
  * each order is priced at the CURRENT mark of the freshest streamed quote, snapped TOWARD THE FILL SIDE by r177's
    tick_size.snap_fill (a buy UP, a sell DOWN, never past the opposite quote, never $0.00) - mark_limit();
  * a quote older than MARK_QUOTE_MAX_AGE_S (2 s) is refused and re-read (MARK_QUOTE_REREADS more reads,
    MARK_REREAD_SLEEP_S apart); still old -> nothing posts this pass - quote_fresh();
  * each order rests MARK_ORDER_DEADLINE_S (2 s), then is cancelled and its race resolved exactly as before
    (order_confirm.confirm_order_fill / the exit poll loop, unchanged), and the next order posts AT ONCE at the new
    current mark, until it fills or the existing give-up conditions end the attempt;
  * no opener rung, no better-than-mark rung, no escalation to the bid or to a MARKET order for a stop (LIVE.6 is
    off for these plans); the end-of-day 15:55 cross (an unfilled 0DTE at the bell is an expiry) is unchanged.
PAPER books mark_limit() of the same quote, so paper and live price identically.

WHY 2 s. The broker is read on the LIVE_FILL_POLL_SECONDS (2 s) grid: confirm_order_fill reads the order once at the
post and then every 2 s, and checks its deadline after each read. A 2 s deadline therefore rests the order one full
poll interval (reads at +0 s and +2 s), then cancels; the cancel reads dead on the next poll (+4 s). A 3 s deadline
is NOT 3 s: the deadline is first seen at the +4 s read, so the order would rest 4 s and the cycle take ~6 s - one
extra stale read on a moving tape for no extra chance at the same price. So: ~4 s per order, about three orders per
15 s tick, at most MAX_ORDERS_PER_TICK.

WHY THE QUOTE CLOCK HAS A STREAM CLAUSE. dxFeed is event-driven: a book that has not changed sends nothing, so a
quiet one-tick book (SOFI 0.06 / 0.07) can sit unchanged for many seconds and its chain_marks row age with it. A row
older than 2 s is accepted ONLY while the stream itself is demonstrably live - the feed store's newest row (any
contract) is under 2 s old - i.e. the book is unchanged, not unseen. A dead or stalled feed (every row old) is
refused. The log names which clause passed.

BROKER CALLS (the operator's 2026-11-21 rule: polling deliberate, no extra calls when idle). Per order: one place, one
cancel and at most four status reads (at the post, at +2 s, right after the cancel, and at +4 s while a cancel is still
pending); per entry call one balance read (re-read only when a re-post needs more than the last read covered); a
close reads no balance. Nothing
here runs without a signal or an exit decision: an idle box makes no call. The quote reads are local (feed_store.db).

PLAN-FILE CHOICE. pricing_for(strategy) reads PRICING ("ladder" | "mark") from the strategy's plan module
(PLAN_MODULE); a strategy with no plan module listed, an unreadable one or any other value is "ladder" (the r104 /
r133 walk, unchanged). No config, env or configure.sh key.
"""

from __future__ import annotations

import importlib
import logging
import sqlite3
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

MARK_ORDER_DEADLINE_S = 2.0      # one LIVE_FILL_POLL_SECONDS interval; see the header
MARK_QUOTE_MAX_AGE_S = 2.0       # the operator's spec: refuse a quote older than 2 s
MARK_QUOTE_REREADS = 2           # re-reads after a refused quote, MARK_REREAD_SLEEP_S apart
MARK_REREAD_SLEEP_S = 0.5
MAX_ORDERS_PER_TICK = 4          # a ceiling under the 15 s tick budget (~3 at 2 s + the cancel read)

PRICINGS = ("ladder", "mark")
# strategy name -> the plan module whose PRICING decides how its orders are priced
PLAN_MODULE = {
    "RunawayContinuation": "strategy.runaway_plan",
    "PARK": "strategy.park_plan",
}

_WARNED: set = set()


def pricing_for(strategy) -> str:
    """'mark' or 'ladder' for a strategy name, from its plan file's PRICING. Never raises."""
    name = str(strategy or "")
    mod = PLAN_MODULE.get(name)
    if not mod:
        return "ladder"
    try:
        p = str(getattr(importlib.import_module(mod), "PRICING", "ladder") or "ladder").strip().lower()
    except Exception as exc:                                   # noqa: BLE001
        if name not in _WARNED:
            _WARNED.add(name)
            logger.warning("[mark] %s: plan file %s unreadable (%s: %s) - priced by the ladder",
                           name, mod, type(exc).__name__, exc)
        return "ladder"
    return p if p in PRICINGS else "ladder"


def is_mark(strategy) -> bool:
    return pricing_for(strategy) == "mark"


def mark_limit(bid, ask, side: str, symbol: str = "") -> Optional[float]:
    """The price of ONE rapid mark order: the quote's mark snapped toward the fill side on the venue grid
    (entry_ladder._increment -> tick_size.resolve, the underlying's rule), never past the opposite quote, never $0.00.
    None on an unusable quote (missing, non-positive ask, crossed). side 'buy' | 'sell' (else ValueError)."""
    sd = str(side or "").strip().lower()
    if sd not in ("buy", "sell"):
        raise ValueError("mark_limit: side must be 'buy' or 'sell', got %r" % (side,))
    try:
        b, a = float(bid), float(ask)
    except (TypeError, ValueError):
        return None
    if not (b == b and a == a) or b < 0 or a <= 0 or a < b:      # NaN, a missing ask, a crossed book
        return None
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    mark = (a + b) / 2.0
    inc = _increment(symbol, mark, b, a)
    return round(snap_fill(mark, sd, inc=inc, bid=b, ask=a), 4)


def quote_fresh(quote_epoch, stream_epoch, now) -> Tuple[bool, str]:
    """(fresh, why) for a quote whose row was written at quote_epoch, the feed store's newest row at stream_epoch,
    read at now (all epoch seconds; 0 / None unknown). See the header's stream clause."""
    try:
        q = float(quote_epoch or 0.0)
        s = float(stream_epoch or 0.0)
        n = float(now)
    except (TypeError, ValueError):
        return False, "quote time unreadable"
    if q > 0 and n - q <= MARK_QUOTE_MAX_AGE_S:
        return True, f"quote {max(0.0, n - q):.1f} s old"
    if q <= 0:
        return False, "quote time unknown"
    if s > 0 and n - s <= MARK_QUOTE_MAX_AGE_S:
        return True, (f"quote unchanged {n - q:.1f} s on a live stream (the store's newest row "
                      f"{max(0.0, n - s):.1f} s old)")
    return False, (f"quote {n - q:.1f} s old and the stream silent "
                   f"({'no row' if s <= 0 else '%.1f s' % (n - s)}) - over {MARK_QUOTE_MAX_AGE_S:.0f} s")


def stream_epoch(db_path: Optional[str] = None) -> float:
    """r184: the instant through which the store holds every quote received (lead_entry.known_through: marks_flush,
    else the newest chain_marks / flush start) - a quote older than that is its contract's newest. READ-ONLY, local;
    0.0 on any failure."""
    try:
        from execution.lead_entry import known_through
        return float(known_through(db_path))
    except Exception:                                          # noqa: BLE001
        return 0.0
