"""
execution/tick_size.py  v5.2
v5.2  2026-12-29  OTV5 r242 (TICK.4; HYG.15 #6, operator yes 2026-12-28) — THE FALLBACK KNOWS THE ALL-PENNY CLASSES, AND A
      FAILED VENUE-RULE FETCH IS RETRIED. (1) With no venue rule and no off-nickel quote, resolve() priced QQQ / SPY /
      IWM as any penny class: 0.01 under $3, 0.05 at $3 and up - but these quote on the penny at every premium, so a
      buy at $3+ on a nickel-grid quote snapped UP to the nickel (up to $0.04 a contract each way). NEW: a symbol in
      config.PENNY_ALL resolves 0.01 at any premium (source "list"); SPX and every other class are unchanged. (2)
      mark_fetch_failed() latched for the life of the process, so one transient failure at boot left the whole session
      on the fallback. _FETCH_FAILED now holds the failure's monotonic time and needs_venue_rule() answers True again
      once FETCH_RETRY_S (600 s) has passed - at most one retry per symbol per 10 minutes, never a hot loop; a success
      (cache_venue_rule) clears the failure. Every other path is unchanged.
v5.1  2026-12-04  OTV5 r177 (ROUND.1) — ONE ROUNDING HELPER FOR EVERY ORDER PRICE, AND IT ROUNDS TOWARD THE FILL SIDE.
      REVERSES the 2026-08-24 operator rule "always round in our favour" (buy DOWN / sell UP) for every price snapped to
      the venue grid. The operator, 2026-12-04, on SOFI's live day ("Yes, investigate it. Fix it"): a SELL close with
      mark 0.075 posted 0.08 (above the mark) and missed twice before LIVE.6 sold at the bid 0.06; the entry BUY on
      0.06 / 0.07 (mark 0.065) posted 0.06, missed, and the plan re-fired higher. NEW snap_fill(price, side, inc=None,
      symbol="", bid=0, ask=0): a BUY rounds UP to the tick, a SELL rounds DOWN, never beyond the current opposite quote
      (a buy never above the ask, a sell never below the bid), never $0.00 (one increment, the r164 exception); a price
      already on the grid is unchanged. side is required ("buy" / "sell", else ValueError). snap() is now a thin
      wrapper over it (same (price, source) return). The tick is resolve()'s, unchanged (venue rule, quote proof,
      PENNY_CLASSES: penny 0.01 < $3 / 0.05 at or above; non-penny incl. SPX 0.05 < $3 / 0.10 at or above).
      Gate tests/check_round_fill_side.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.1  2026-10-03  OTV4TEST r216 (HYG.14) — docstring only: the reference to the deleted fill_model is removed.
Venue tick-size rules per symbol and price band.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

execution/tick_size.py — options_trader_v3 — (FRC.3)
THE VENUE'S PRICE GRID — ONE RESOLVER, USED BY EVERY ORDER PATH.
Operator: *"some contracts allow one cent increments others are five cents and
even a few other are $.10"* and *"that should extend to all orders
unambiguously."*
An unpostable limit is not a rounding nit. The venue either REJECTS it — the
order never exists and the setup passes — or SILENTLY ADJUSTS it, which is a
fill at a price nobody chose, with nothing in our logs to explain the
difference. The second is worse, because it looks like it worked.
⚠️ THIS REPLACED A GUESS. The first version keyed off a hardcoded
`PENNY_CLASSES` set. Membership of the Penny Interval Program is a BROKER/OCC
fact that changes over time and is not derivable from anything on this box, so
that list was flagged unverified the day it was written. The venue publishes the
real rule; this reads it.
────────────────────────────────────────────────────────────────────────────
RESOLUTION ORDER — and the point is that ORDER TIME NEVER GUESSES
────────────────────────────────────────────────────────────────────────────
  1. VENUE RULE — `NestedOptionChain.tick_sizes`, a list of
     `TickSize(value, threshold, symbol)`. `threshold` expresses the $3.00
     boundary GENERICALLY, so nothing here hardcodes 3.00 or assumes a single
     breakpoint. Static instrument metadata, so it is fetched once per symbol
     per session and cached.
  2. QUOTE PROOF — a bid of 2.13 PROVES a penny grid. ASYMMETRIC: an off-nickel
     price proves penny, but an on-nickel price proves nothing (0.05 is a
     multiple of 0.01). So this can only ever REFINE downward, never coarsen.
     Free, and a live cross-check on the cached rule.
  3. FALLBACK LIST — `config.PENNY_CLASSES`, last resort, and it LOGS when
     reached so "how often are we still guessing" is a number rather than an
     assumption.
EVERY RESOLUTION CARRIES ITS SOURCE. If a fill ever returns at a price we did
not post, the log must say whether we priced off the venue rule, an inference,
or the guess — otherwise the silent-adjustment failure is undiagnosable.
UNKNOWN STAYS COARSE. No rule and no proof means the widest plausible increment:
a valid price at a slightly worse level beats a rejected or silently adjusted
one.
"""

import logging
import time
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# symbol -> [(threshold_or_None, value)], sorted with None (the catch-all) last
_VENUE_RULES: dict = {}
_FETCH_FAILED: dict = {}       # v5.2 (r242): symbol -> time.monotonic() of the last failed fetch
FETCH_RETRY_S = 600.0          # v5.2 (r242): a failed venue-rule fetch is retried at most once per this many seconds

COARSE_DEFAULT = 0.10


def cache_venue_rule(symbol: str, tick_sizes) -> bool:
    """Store the venue's rule for a symbol. Returns True if usable.

    `tick_sizes` is the SDK's list of TickSize(value, threshold, symbol).
    A rule with a threshold applies BELOW that threshold; the entry without one
    is the catch-all above it.
    """
    try:
        rules = []
        for t in (tick_sizes or []):
            val = float(getattr(t, "value", 0) or 0)
            if val <= 0:
                continue
            thr = getattr(t, "threshold", None)
            rules.append((float(thr) if thr is not None else None, val))
        if not rules:
            return False
        rules.sort(key=lambda r: (r[0] is None, r[0] if r[0] is not None else 0))
        _VENUE_RULES[str(symbol).upper()] = rules
        _FETCH_FAILED.pop(str(symbol).upper(), None)           # v5.2 (r242): a success ends the failure
        logger.info("[tick] venue rule for %s: %s", symbol,
                    " · ".join(f"<{t}:{v}" if t else f"else:{v}" for t, v in rules))
        return True
    except Exception as exc:                                   # noqa: BLE001
        logger.debug("[tick] could not cache rule for %s: %s", symbol, exc)
        return False


def needs_venue_rule(symbol: str) -> bool:
    """True only if we have neither a cached rule NOR a recorded failure.

    ⚠️ THIS GUARD IS LOAD-BEARING. Without it the fetcher fired an SDK call on
    every `fetch_chain()`, which the tick loop calls from three places —
    hundreds of needless requests per box per session and real rate-limit
    exposure on a live path.

    A FAILED attempt counts as answered. Retrying a broken fetch every tick is
    the same hot loop with a worse error rate, and the fallback already logs a
    warning each time it prices off the guess.
    """
    sym = str(symbol or "").upper()
    if sym in _VENUE_RULES:
        return False
    t = _FETCH_FAILED.get(sym)
    # v5.2 (r242): a failure is answered for FETCH_RETRY_S, then retried once (never every tick, never for the session)
    return t is None or time.monotonic() - t >= FETCH_RETRY_S


def mark_fetch_failed(symbol: str) -> None:
    """Record a failed venue-rule fetch now (v5.2, r242: its time - the retry waits FETCH_RETRY_S from here)."""
    _FETCH_FAILED[str(symbol).upper()] = time.monotonic()


def _from_venue(symbol: str, price: float) -> Optional[float]:
    rules = _VENUE_RULES.get(str(symbol).upper())
    if not rules:
        return None
    for thr, val in rules:
        if thr is None or price < thr:
            return val
    return rules[-1][1]


def _proves_penny(*prices) -> bool:
    """True if any observed price is OFF the nickel grid.

    ASYMMETRIC BY CONSTRUCTION. An off-nickel quote proves a penny grid; an
    on-nickel quote proves nothing, because every nickel is also a valid penny.
    So this only ever refines an increment DOWNWARD and can never coarsen one.
    """
    for p in prices:
        try:
            v = float(p)
        except (TypeError, ValueError):
            continue
        if v <= 0:
            continue
        if abs(round(v / 0.05) * 0.05 - v) > 1e-6:
            return True
    return False


def resolve(symbol: str, price: float,
            bid: float = 0.0, ask: float = 0.0) -> Tuple[float, str]:
    """(increment, source). Source is one of venue / quote / list / default."""
    try:
        px = float(price)
    except (TypeError, ValueError):
        return COARSE_DEFAULT, "default"

    venue = _from_venue(symbol, px)
    if venue is not None:
        # A venue rule can still be REFINED by direct evidence: if the book is
        # quoting off-nickel, the grid is finer than a cached rule suggests.
        if venue > 0.01 and _proves_penny(bid, ask):
            logger.debug("[tick] %s venue says %.2f but the quote is off-nickel "
                         "— refining to 0.01", symbol, venue)
            return 0.01, "quote"
        return venue, "venue"

    if _proves_penny(bid, ask):
        return 0.01, "quote"

    try:
        from config import PENNY_CLASSES, PRICE_INCREMENT_BOUNDARY
        sym = str(symbol).upper()
        if sym in _FETCH_FAILED or sym not in _VENUE_RULES:
            logger.warning("[tick] NO VENUE RULE for %s — falling back to the "
                           "PENNY_CLASSES guess. This is the path that should "
                           "never price a live order.", symbol)
        try:
            from config import PENNY_ALL                       # v5.2 (r242): penny at every premium
        except Exception:                                      # noqa: BLE001
            PENNY_ALL = ()
        if sym in PENNY_ALL:
            return 0.01, "list"
        penny = sym in PENNY_CLASSES
        bound = float(PRICE_INCREMENT_BOUNDARY)
        if penny:
            return (0.01 if px < bound else 0.05), "list"
        return (0.05 if px < bound else 0.10), "list"
    except Exception:                                          # noqa: BLE001
        return COARSE_DEFAULT, "default"


# ═════════════════════════════════════════════════════════════════════════════
#  THE ONE ROUNDING HELPER — r177 (ROUND.1), 2026-12-04
# ═════════════════════════════════════════════════════════════════════════════
# 🔴 REVERSES THE 2026-08-24 RULE. The operator then: "always round in our favour"
# (a buy snapped DOWN, a sell snapped UP). Measured LIVE 2026-12-04 on SOFI: a sell
# close at mark 0.075 posted 0.08 - ABOVE the mark - missed twice, and LIVE.6 then
# sold at the bid 0.06; the entry buy at mark 0.065 (0.06 / 0.07) posted 0.06, missed,
# and the plan re-fired higher. A price rounded AWAY from the fill side on a one-tick
# market is a price at the far quote's wrong side: it never fills, and what replaces
# it is worse. The operator, 2026-12-04: "Yes, investigate it. Fix it." So EVERY
# order price snapped to the grid - entry rungs, the mark rung, exit "mark, no walk",
# floors, trail / stop closes, PARK / X1, paper - goes through snap_fill, which rounds
# TOWARD THE FILL SIDE: buys UP, sells DOWN, and never past the opposite quote.
_GRID_EPS = 1e-6          # in TICKS: a float a millionth of a tick off the grid IS on it


def snap_fill(price: float, side: str, inc: Optional[float] = None, symbol: str = "",
              bid: float = 0.0, ask: float = 0.0) -> float:
    """THE grid snap for an order price. Rounds TOWARD THE FILL SIDE.

    side  : "buy" -> UP to the tick, never above a positive ask
            "sell" -> DOWN to the tick, never below a positive bid
            anything else raises ValueError (the side is never guessed)
    inc   : the tick; None -> resolve(symbol, price, bid, ask)
    A price already on the grid is returned unchanged. Never <= 0: a result at or below
    zero is ONE INCREMENT (the r164 rule, "we can NEVER bid or ask $0.00").
    """
    import math
    sd = str(side or "").strip().lower()
    if sd not in ("buy", "sell"):
        raise ValueError("snap_fill: side must be 'buy' or 'sell', got %r" % (side,))
    px = float(price)
    if inc is None:
        inc, _src = resolve(symbol, px, bid, ask)
    inc = float(inc) if inc and float(inc) > 0 else 0.01
    n = px / inc
    k = math.ceil(n - _GRID_EPS) if sd == "buy" else math.floor(n + _GRID_EPS)
    out = k * inc
    try:
        b, a = float(bid or 0.0), float(ask or 0.0)
    except (TypeError, ValueError):
        b, a = 0.0, 0.0
    if sd == "buy" and a > 0 and out > a + 1e-9:
        out = math.floor(a / inc + _GRID_EPS) * inc       # never above the ask (onto the grid at or below it)
    elif sd == "sell" and b > 0 and out < b - 1e-9:
        out = math.ceil(b / inc - _GRID_EPS) * inc        # never below the bid (onto the grid at or above it)
    if out <= 1e-9:
        out = inc
    return round(out, 4)


def snap(price: float, symbol: str, side: str,
         bid: float = 0.0, ask: float = 0.0) -> Tuple[float, str]:
    """(price, source): snap_fill on resolve()'s tick, with the tick's source for the log.

    r177 (ROUND.1): was "ALWAYS in the trader's favour" (buy DOWN, sell UP - the 2026-08-24
    rule); now TOWARD THE FILL SIDE through snap_fill, the one helper.
    """
    try:
        px = float(price)
    except (TypeError, ValueError):
        return 0.0, "default"
    inc, src = resolve(symbol, px, bid, ask)
    return snap_fill(px, side, inc=inc, bid=bid, ask=ask), src
