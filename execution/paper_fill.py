"""
execution/paper_fill.py  v5.4
v5.4  2026-12-30  OTV5 r246 (FADE.3) — A TWO-LEG DEBIT SPREAD IS ONE PAPER ORDER. NEW spread_debit_fill(long_quote,
      short_quote, limit): buy the long leg and sell the short leg as one order, each leg at its far touch (the strict
      rule per leg: a buy at the ask, a sell at the bid) - the spread's natural debit = long ask - short bid, the
      worst case, never the mid and never better; it fills when that debit is above 0 and at or below the limit (limit
      None = posted at the natural debit), at the natural debit (never above the limit). Unusable quotes (missing, NaN,
      ask <= 0, bid < 0, bid > ask) or a debit <= 0 do not fill, named. NEW record_spread(): the one paper_orders row
      for it (both legs in option_symbol "+LONG -SHORT", posted = the limit, bid / ask at post = the spread's natural
      bid (long bid - short ask) / ask, filled, seconds 0, the caller's detail). Used only by strategy/fade (FADE, paper
      only); every single-leg path above is unchanged.
v5.3  2026-12-16  OTV5 r203 (PAPER.4) — A PAPER CLOSE FILLS NO LATER THAN ITS 3rd POST, AT THAT POST'S OWN PRICE (the
      liquid-chain model). The operator, 2026-12-16: "These chains are liquid... It probably would've closed on the very
      first mark posting... I guarantee we would probably get it by the second or the third. There's no way we would
      chase it all the way to the bid." / "I don't want inflated results, but I don't want inherently bad ones
      either." 12-15 GOOGL 4430d048: the close posted 108 mark orders over five minutes (2.33 / 2.37 / 2.37 / ... /
      2.09) and the strict touch test filled it at 2.09, near the bid; 12-10 CVX posted 1,869. Evidence for EXITS ONLY
      (LIVE_PAPER_GAP_20261204: live closes on wide quotes filled within ~3 posts and ~30 s, while live ENTRIES did
      miss and arrive late - the reason r181 exists), so ENTRIES ARE UNCHANGED. THE SPLIT: FORCED_POST = 3 and
      FORCED_KINDS = {"exit"} (module constants, no config / env / configure.sh key); forced(kind, post_n) is the one
      test; rest(..., post_n=, kind=) applies it. A close's posts 1 and 2 keep the touch test exactly; its post 3 (and
      any later) rests one read (LIVE_FILL_POLL_SECONDS, the normal paper latency): a quote that reaches it there, or
      the previous order's cancel race, fills by the touch rule as before (never worse than posted, possibly better);
      otherwise it fills AT ITS POSTED PRICE, seconds = that read, rule "liquid_chain_post3", detail "paper fill at
      post <n> @ <price> (liquid-chain model; ...)". Never worse than posted: the forced price IS the posted price.
      post_n is the caller's count of posts for one close (exit_engine counts per position across passes). An entry
      passes no kind and never forces. Adding entries later = adding "entry" to FORCED_KINDS (and a count there).
v5.2  2026-12-10  OTV5 r186 (PAPER.2) — A MARKETABLE PAPER ORDER FILLS AT THE MARKET, NOT AT ITS LIMIT. r185's one-shot
      entry posts the predicted arrival ask plus a q90 cushion, so its limit is usually ABOVE the ask; v5.1 booked the
      fill at the posted limit, overstating cost (12-10: QQQ limit 2.40 vs ask 2.33 at the fill, UNH 3.90 vs 3.70, TSLA
      5.35 vs 5.15, GOOGL 3.60 vs 3.35). An exchange fills a marketable buy limit at the best ask (never above the
      limit) and a marketable sell at the best bid (never below it). fill_price(): a buy fills at min(limit, ask), a
      sell at max(limit, bid), of THE QUOTE THAT TRIGGERS THE FILL (the first quote received after the post that
      reaches the limit - first_touch, unchanged). Every outcome carries .fill_price (rest, settle; entries and exits
      alike); the engines book it instead of the posted price. Unchanged: the trigger (strict_fills), post-time-only
      quotes, freshness, no fill while the ask is above the limit, whole-or-nothing fills. paper_orders unchanged:
      posted is the limit, fill_bid / fill_ask the triggering quote, and the fill price (= min(posted, fill_ask) /
      max(posted, fill_bid)) is in detail ("paper strict fill @ <fill> (limit <posted>; ...)").
v5.1  2026-12-10  OTV5 r184 (LEAD.1; REC-20261208-6, approved 2026-12-08) — A PAPER ORDER MATCHES ONLY QUOTES RECEIVED AT
      OR AFTER ITS POST. SPX 2026-12-08 09:51:04: a buy 10.60 "filled at the post" against the 1.8 s old 10.50 / 10.60 it
      was priced on while the stream already showed 10.60 / 10.80 (nothing <= 10.60 until +2.4 s). rest() no longer
      fills on the quote the order was priced on (read 1); quotes_between() reads quote_series only (the chain_marks row
      is written every 0.25 s from r184 and is not a received-quote tape); flushed_through() is the newest flush start
      / quote_series arrival (quote_series completeness - no longer chain_marks). Entries and exits alike (one rest()).
v5.0  2026-12-04  OTV5 r181 (PAPER.1) — new. PAPER FILLS ONLY WHEN THE MARKET REACHES THE POSTED PRICE (strict fill).
      REC-20261204-4, approved 2026-12-04: "PAPER STRICT FILL: the paper engine fills only when the opposite quote
      reaches the posted price (the studies' strict-fill model), so paper misses where live misses". From Mon 12-07
      every box is PAPER and paper must forecast cash honestly: live went 2 of 15 while paper filled ~48% more trades,
      because paper filled every order at once at its own price (LIVE_PAPER_GAP_20261204). r178 (MARK.2) made paper
      book the PRICE live posts; this makes paper fill only when the market actually trades through that price.

THE RULE (every paper order: entries and exits, every strategy, single leg; r203: a close's 3rd post - below):
  * a BUY posted at P fills only when an ASK <= P is seen at or after the post; a SELL posted at P fills only when a
    BID >= P is seen at or after the post - strict_fills(). v5.2 (r186): the fill price is that triggering quote's
    ask (buy) / bid (sell), capped at P - fill_price(): min(P, ask) / max(P, bid). (v5.0 / v5.1 booked P itself.)
  * the quotes are the stream live prices on: the quote the order was priced on (the quote at the post), then every
    Quote event the candle feed stored for that contract after the post (feed_store.db quote_series, the full-fidelity
    tape, ts_epoch = the event's arrival) and its chain_marks row. Local reads only - no broker call, ever.
  * the order rests on live's own clock (rest()): read at the post, then every LIVE_FILL_POLL_SECONDS until its
    deadline (MARK_ORDER_DEADLINE_S = 2 s for a mark order, the rung / close deadline for a ladder plan), then it is
    cancelled at that instant and the next order posts at once - live's cadence, order for order. The feed stores
    quotes up to FLUSH_INTERVAL_S (2 s) late, so the tail of a missed order's window is judged when it is stored
    (settle(): live's cancel race): during the next order's rest, or, after the last order of a call, by waiting at
    most SETTLE_MAX_S for the store to pass the cancel. A late-seen touch means live would have filled that order and
    posted nothing after it: the earlier order is booked and the later one never existed.
  * an unfilled paper order is handled by the SAME code path as an unfilled live order: entry_engine re-posts at the
    new mark / next rung, under the same stops (_walk_stop: the window, MAX_ORDERS_PER_TICK, the tick budget) and
    hands back to the next tick; exit_engine re-posts inside the pass (MARK.2's loop: MAX_ORDERS_PER_TICK, one tick
    budget) and the position stays open until a close fills. A stale quote posts nothing, as live.
  * NOT MODELLED, stated plainly: partial fills (a paper order fills whole or not at all), queue position (a buy
    resting AT the bid is not filled by a seller hitting it - only the ask reaching it fills it) and size at the touch.
    The end-of-day 15:55 cross (EOD.1, the operator's 2026-09-26 paper rule) still books its mark / settled best case.
  * r203 (PAPER.4) THE LIQUID-CHAIN MODEL, EXITS ONLY: a paper close's posts 1 and 2 take the rule above unchanged; its
    3rd post (FORCED_POST, counted per position across passes by exit_engine) fills on its first read: by the touch if a
    quote reaches it (or post 2 filled in its cancel race), else AT ITS OWN POSTED PRICE (never worse), seconds = that
    read (LIVE_FILL_POLL_SECONDS after the post). paper_orders has no rule column: the rule is in detail ("paper fill
    at post 3 @ ... (liquid-chain model; ...)" vs "paper strict fill @ ..."). Entries are untouched (no kind passed).

RECORD (so the scoreboard can show the paper fill rate): one trades.db paper_orders row per paper order -
database/trade_logger.log_paper_order: posted price, the quote at the post (bid / ask / why), filled 0 / 1, seconds
to fill (the arrival of the quote that reached it, from the post), the quote that filled it, the order's place in its
call (n), its deadline, kind (entry / exit), strategy, contract, trade id (exits), reason. Pushed by s3_push
(datatype paper_order). Never raises; a failed write never touches the order.

SHARED WITH LIVE: the price (mark_order.mark_limit / the ladder / exit_engine._exit_limit + _round_to_tick), the
quote rules (mark_order.quote_fresh, entry_engine._mark_quote / _fresh_quote, exit_engine._post_mark), the stops and
the clock constants are the live functions themselves. The fill decision has no live twin to share (the broker
decides a live fill); tests/check_paper_strict.py drives the live loop against a broker whose market fills with this
same strict_fills() and requires paper and live to post the same prices and fill / miss the same orders.
"""

from __future__ import annotations

import logging
import sqlite3
import time as _time
from types import SimpleNamespace
from typing import Callable, List, Optional, Tuple

logger = logging.getLogger(__name__)

POST_EPS_S = 1e-6                 # r184: a quote must be received AFTER the post (the priced-on quote never fills it)
STRICT_EPS = 1e-9                 # float tolerance on the price comparison (prices are on a cent / nickel grid)
# THE PRE-r181 INSTANT PAPER FILL, FOR CHECKS ONLY. False on every box (no config, env or configure.sh key). A check
# whose fixture uses the paper engine as a harness and pins the old instant fill sets it True (the r178 precedent:
# mark_order.PLAN_MODULE = {} pins the ladder); entry_engine._paper_fill_instant / the old simulated close then run.
INSTANT = False
PAPER_KEY_PREFIX = "PAPER:"       # a paper ladder walk's ladder_registry key never collides with a live walk's
# r203 (PAPER.4) THE LIQUID-CHAIN MODEL: a paper order of a FORCED_KINDS kind fills no later than its FORCED_POST-th post,
# at that post's own price. Exits only (the operator's 2026-12-16 ruling, scoped to closes the same day). No config, env
# or configure.sh key: a fill model, not a dial.
FORCED_POST = 3
FORCED_KINDS = frozenset({"exit"})
RULE_TOUCH = "touch"
RULE_FORCED = "liquid_chain_post3"


def forced(kind, post_n) -> bool:
    """r203 (PAPER.4): True when this post of this kind fills at its own price if no quote reaches it on its first read -
    kind in FORCED_KINDS (exits) and post_n >= FORCED_POST. Unreadable post_n / any other kind: False (the touch test)."""
    try:
        return str(kind or "") in FORCED_KINDS and post_n is not None and int(post_n) >= FORCED_POST
    except (TypeError, ValueError):
        return False

_WARNED: set = set()


def _warn_once(where: str, exc) -> None:
    if where not in _WARNED:
        _WARNED.add(where)
        logger.debug("paper_fill (%s) skipped: %s: %s - the order is unaffected", where, type(exc).__name__, exc)


def strict_fills(side: str, posted, bid, ask) -> bool:
    """THE STRICT FILL DECISION. A buy at `posted` fills when ask > 0 and ask <= posted; a sell when bid > 0 and
    bid >= posted. side 'buy' | 'sell' (else ValueError). Unreadable numbers: False."""
    sd = str(side or "").strip().lower()
    if sd not in ("buy", "sell"):
        raise ValueError("strict_fills: side must be 'buy' or 'sell', got %r" % (side,))
    try:
        p, b, a = float(posted), float(bid or 0.0), float(ask or 0.0)
    except (TypeError, ValueError):
        return False
    if not (p == p and b == b and a == a) or p <= 0:
        return False
    if sd == "buy":
        return a > 0 and a <= p + STRICT_EPS
    return b > 0 and b >= p - STRICT_EPS


def fill_price(side: str, posted, bid, ask) -> float:
    """v5.2 (r186) THE PAPER FILL PRICE of a quote that strict_fills: a buy at min(posted, ask), a sell at
    max(posted, bid) - a marketable limit fills at the touch, never worse than its limit. Unreadable / non-positive
    touch: the posted price (strict_fills never passes such a quote)."""
    sd = str(side or "").strip().lower()
    if sd not in ("buy", "sell"):
        raise ValueError("fill_price: side must be 'buy' or 'sell', got %r" % (side,))
    p = float(posted)
    try:
        t = float(ask if sd == "buy" else bid)
    except (TypeError, ValueError):
        return p
    if not (t == t) or t <= 0:
        return p
    return round(min(p, t), 4) if sd == "buy" else round(max(p, t), 4)


def first_touch(side: str, posted, quotes) -> Optional[Tuple[float, float, float]]:
    """The first (ts, bid, ask) in time order that strict_fills, or None."""
    for q in sorted(quotes, key=lambda r: float(r[0])):
        if strict_fills(side, posted, q[1], q[2]):
            return float(q[0]), float(q[1] or 0.0), float(q[2] or 0.0)
    return None


def quotes_between(streamer_symbol: str, t0: float, t1: float,
                   db_path: Optional[str] = None) -> List[Tuple[float, float, float]]:
    """[(ts_epoch, bid, ask)] the feed stored for one contract with t0 <= arrival <= t1: every quote_series event (r184:
    the chain_marks row is not a received-quote tape and is not read). READ-ONLY, local; [] on any failure or no symbol."""
    out: List[Tuple[float, float, float]] = []
    if not streamer_symbol:
        return out
    try:
        if db_path is None:
            from utils.paths import feed_db_path
            db_path = feed_db_path()
        c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.0)
        try:
            try:
                out.extend((float(r[0]), float(r[1] or 0.0), float(r[2] or 0.0)) for r in c.execute(
                    "SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? "
                    "AND ts_epoch >= ? AND ts_epoch <= ? ORDER BY ts_epoch", (streamer_symbol, t0, t1)))
            except sqlite3.Error as exc:
                _warn_once("quote_series", exc)
        finally:
            c.close()
    except Exception as exc:                                   # noqa: BLE001
        _warn_once("quotes_between", exc)
    return out


def _poll_s() -> float:
    try:
        import config as _c
        return max(0.0, float(getattr(_c, "LIVE_FILL_POLL_SECONDS", 2.0)))
    except Exception:                                          # noqa: BLE001
        return 2.0


SETTLE_MAX_S = 2.5               # the feed flushes every FLUSH_INTERVAL_S (2 s); the longest a window waits to be seen
SETTLE_STEP_S = 0.25


def flushed_through(db_path: Optional[str] = None) -> float:
    """The arrival instant quote_series is complete up to: its newest stored arrival (any contract) or the newest
    flush's start (r179 flush_series), whichever is later (r184: not chain_marks, written every 0.25 s). A flush drains the whole buffer, so every quote that arrived
    before this instant is stored. 0.0 when unreadable."""
    best = 0.0
    try:
        if db_path is None:
            from utils.paths import feed_db_path
            db_path = feed_db_path()
        c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.0)
        try:
            for q in ("SELECT MAX(ts_epoch) FROM quote_series WHERE ts_epoch >= ?",
                      "SELECT MAX(start_epoch) FROM flush_series WHERE ts_epoch >= ?"):
                try:
                    r = c.execute(q, (_time.time() - 3600.0,)).fetchone()
                    if r and r[0] is not None:
                        best = max(best, float(r[0]))
                except sqlite3.Error:
                    pass
        finally:
            c.close()
    except Exception as exc:                                   # noqa: BLE001
        _warn_once("flushed_through", exc)
    return best


def _filled(side, posted, t_post, ts, b, a, how) -> SimpleNamespace:
    px = fill_price(side, posted, b, a)
    return SimpleNamespace(filled=True, seconds=round(max(0.0, float(ts) - float(t_post)), 3), fill_bid=b, fill_ask=a,
                           fill_price=px, detail=f"paper strict fill @ {px:.2f} (limit {float(posted):.2f}; {how})",
                           t_post=t_post, window=None, prior_hit=None, rule=RULE_TOUCH)


def _forced_fill(posted, t_post, ts, b, a, post_n) -> SimpleNamespace:
    """r203 (PAPER.4): the liquid-chain fill of post `post_n` - AT THE POSTED PRICE (never worse), at `ts` (its first
    read). fill_bid / fill_ask: the newest quote seen (else the quote at the post), for the record."""
    p = float(posted)
    return SimpleNamespace(filled=True, seconds=round(max(0.0, float(ts) - float(t_post)), 3), fill_bid=b, fill_ask=a,
                           fill_price=p, rule=RULE_FORCED,
                           detail=(f"paper fill at post {int(post_n)} @ {p:.2f} (liquid-chain model; no quote reached "
                                   f"it in {max(0.0, float(ts) - float(t_post)):.1f} s; quote {float(b or 0):.2f} / "
                                   f"{float(a or 0):.2f})"),
                           t_post=t_post, window=None, prior_hit=None)


def settle(window, clock=None, wait: bool = True, db_path: Optional[str] = None) -> Optional[SimpleNamespace]:
    """The cancel race of a missed order, decided once its whole window is stored: did a quote that arrived between
    its post and its cancel reach it? (live: the order filled while the cancel was in flight). wait=True sleeps (on
    `clock`, SETTLE_STEP_S at a time, at most SETTLE_MAX_S) until the store is complete past the cancel; wait=False
    reads what is stored now. The filled outcome, or None (a miss, or no streamed contract to read)."""
    if window is None or not window.sym:
        return None
    clk = clock if clock is not None else _time
    if wait:
        waited = 0.0
        while flushed_through(db_path) < window.t_cancel and waited < SETTLE_MAX_S:
            clk.sleep(SETTLE_STEP_S)
            waited += SETTLE_STEP_S
    hit = first_touch(window.side, window.posted, quotes_between(window.sym, window.t_post + POST_EPS_S, window.t_cancel,
                                                                 db_path))
    if hit is None:
        return None
    return _filled(window.side, window.posted, window.t_post, hit[0], hit[1], hit[2],
                   f"reached before the cancel: {hit[1]:.2f} / {hit[2]:.2f}")


def rest(side: str, posted: float, quote_at_post: Tuple[float, float], deadline_s: float,
         streamer_symbol: str = "", clock=None, reread: Optional[Callable[[], Optional[Tuple[float, float]]]] = None,
         db_path: Optional[str] = None, touch: Optional[Callable[[], None]] = None,
         prior=None, post_n: Optional[int] = None, kind: Optional[str] = None) -> SimpleNamespace:
    """Rest ONE paper order on live's clock and say whether the market reached it.

    Live's grid (order_confirm.confirm_order_fill / the close's poll loop): read at the post, then every
    LIVE_FILL_POLL_SECONDS; at the first read past the deadline the order is cancelled and read dead at once, and the
    next order posts. Paper keeps that cadence exactly: a miss returns at the cancel with its `window` (side, posted,
    t_post, t_cancel, sym) for the caller to settle() - the feed stores quotes up to FLUSH_INTERVAL_S late, so the
    last part of a window is judged once it is stored, while the next order already rests. `prior` is the previous
    order's unsettled window: if a quote that reached IT turns up during this rest, live would have filled that order
    in its cancel race and never posted this one - the outcome says so (prior_hit) and this order did not exist.

    Returns SimpleNamespace(filled, seconds, fill_bid, fill_ask, detail, t_post, window, prior_hit) and, on a fill,
    fill_price (v5.2: min(posted, ask) for a buy / max(posted, bid) for a sell, of the triggering quote). `clock` supplies
    monotonic / time / sleep (the calling engine's `time`, so a test's fake clock drives both); `reread` is the
    current quote when the contract has no streamer symbol (each read sees it as a quote arriving at that instant).

    r203 (PAPER.4): post_n / kind - when forced(kind, post_n) (a close's 3rd post or later), the FIRST read decides: the
    previous order's cancel race and a touch fill as always, else the liquid-chain fill at the posted price
    (_forced_fill, rule "liquid_chain_post3"). Without them (every entry) nothing changes."""
    clk = clock if clock is not None else _time
    poll = _poll_s() or 0.5                                    # a 0 s grid would spin; live's is 2 s
    t_post = float(clk.time())
    m0 = float(clk.monotonic())
    b0, a0 = (float(quote_at_post[0] or 0.0), float(quote_at_post[1] or 0.0)) if quote_at_post else (0.0, 0.0)
    # r184 (REC-20261208-6): NO read-1 fill on the quote the order was priced on (b0 / a0, received before the post).
    # Only a quote RECEIVED at or after the post can fill it - the first poll reads them.
    deadline = m0 + float(deadline_s)
    while True:
        if touch is not None:
            try:
                touch()
            except Exception:                                  # noqa: BLE001
                pass
        clk.sleep(poll)                                        # the next read on live's 2 s grid
        now = float(clk.time())
        if prior is not None:
            ph = settle(prior, clk, wait=False, db_path=db_path)
            if ph is not None:
                return SimpleNamespace(filled=False, seconds=None, fill_bid=None, fill_ask=None, t_post=t_post,
                                       window=None, prior_hit=ph,
                                       detail="never posted: the previous order filled in its cancel race")
        qs = quotes_between(streamer_symbol, t_post + POST_EPS_S, now, db_path) if streamer_symbol else []
        if not streamer_symbol and reread is not None:
            try:
                q = reread()
                if q is not None:
                    qs.append((now, float(q[0] or 0.0), float(q[1] or 0.0)))
            except Exception as exc:                           # noqa: BLE001
                _warn_once("reread", exc)
        hit = first_touch(side, posted, qs)
        if hit is not None:
            return _filled(side, posted, t_post, hit[0], hit[1], hit[2],
                           f"the market reached it: {hit[1]:.2f} / {hit[2]:.2f}")
        if forced(kind, post_n):                               # r203 (PAPER.4): the liquid-chain fill, at the posted price
            last = max(qs, key=lambda r: float(r[0])) if qs else (now, b0, a0)
            return _forced_fill(posted, t_post, now, last[1], last[2], post_n)
        if float(clk.monotonic()) >= deadline:
            break
    t_cancel = float(clk.time())                               # cancelled here and read dead at once, as live
    return SimpleNamespace(filled=False, seconds=None, fill_bid=None, fill_ask=None, t_post=t_post, prior_hit=None,
                           window=SimpleNamespace(side=side, posted=float(posted), t_post=t_post, t_cancel=t_cancel,
                                                  sym=str(streamer_symbol or "")),
                           detail=(f"not filled: the {'ask' if side == 'buy' else 'bid'} did not reach "
                                   f"{float(posted):.2f} in {t_cancel - t_post:.1f} s (paper strict fill)"))


def record(kind: str, side: str, posted: float, quote_at_post, quote_why: str, outcome, n: int, deadline_s: float,
           strategy: str = "", option_symbol: str = "", trade_id: str = "", reason: str = "",
           pricing: str = "", order_id: str = "", symbol: str = "") -> None:
    """One paper_orders row (trades.db). Never raises."""
    try:
        from database.trade_logger import get_trade_logger
        from utils.time_utils import ts_for_db
        if not symbol:
            from config import INSTRUMENT as symbol            # noqa: N811
        b, a = (quote_at_post or (None, None))[:2]
        get_trade_logger().log_paper_order({
            "ts": ts_for_db(), "symbol": str(symbol or ""), "kind": str(kind), "strategy": str(strategy or ""),
            "option_symbol": str(option_symbol or ""), "trade_id": str(trade_id or "") or None,
            "reason": str(reason or "")[:120] or None, "pricing": str(pricing or "") or None, "side": str(side),
            "order_id": str(order_id or "") or None, "n": int(n), "posted": float(posted),
            "bid_at_post": None if b is None else float(b), "ask_at_post": None if a is None else float(a),
            "quote_why": str(quote_why or "")[:120] or None, "filled": 1 if outcome.filled else 0,
            "seconds_to_fill": outcome.seconds, "fill_bid": outcome.fill_bid, "fill_ask": outcome.fill_ask,
            "deadline_s": float(deadline_s), "post_epoch": float(getattr(outcome, "t_post", 0.0) or 0.0),
            "detail": str(outcome.detail or "")[:160],
        })
    except Exception as exc:                                   # noqa: BLE001
        _warn_once("record", exc)


# ── r246 (FADE.3): the two-leg debit spread, one paper order ──────────────────────────────────────────────────────
def _leg(q):
    try:
        b, a = float(q[0]), float(q[1])
    except (TypeError, ValueError, IndexError):
        return None
    if not (b == b and a == a) or a <= 0 or b < 0 or b > a + STRICT_EPS:
        return None
    return b, a


def spread_debit_fill(long_quote, short_quote, limit=None) -> SimpleNamespace:
    """r246 (FADE.3) THE PAPER FILL OF A TWO-LEG DEBIT SPREAD (buy long, sell short; ONE order). long_quote /
    short_quote = (bid, ask). Natural debit = long ask - short bid (each leg at its far touch, the strict rule);
    fills when 0 < debit <= limit (limit None: posted at the debit) at the debit. -> filled, fill_price, posted,
    spread_bid, spread_ask, fill_bid, fill_ask, seconds, detail. Never raises."""
    lq, sq = _leg(long_quote), _leg(short_quote)
    out = SimpleNamespace(filled=False, fill_price=None, posted=limit, spread_bid=None, spread_ask=None, fill_bid=None,
                          fill_ask=None, seconds=None, t_post=0.0, detail="")
    if lq is None or sq is None:
        out.detail = "paper spread NOT filled: unusable leg quote (long %s, short %s)" % (long_quote, short_quote)
        return out
    debit = round(lq[1] - sq[0], 4)
    out.spread_bid, out.spread_ask = round(lq[0] - sq[1], 4), debit
    try:
        posted = debit if limit is None else round(float(limit), 4)
    except (TypeError, ValueError):
        posted = None
    out.posted = posted
    if debit <= 0:
        out.detail = "paper spread NOT filled: natural debit %.2f <= 0" % debit
        return out
    if posted is None or not (posted == posted) or debit > posted + STRICT_EPS:
        out.detail = "paper spread NOT filled: natural debit %.2f above the limit %s" % (debit, posted)
        return out
    out.filled, out.fill_price, out.seconds = True, debit, 0.0
    out.fill_bid, out.fill_ask = out.spread_bid, out.spread_ask
    out.detail = ("paper spread fill @ %.2f (limit %.2f; long ask %.2f - short bid %.2f, each leg at its far touch)"
                  % (debit, posted, lq[1], sq[0]))
    return out


def record_spread(kind: str, strategy: str, symbol: str, long_sym, short_sym, outcome, trade_id: str = "",
                  post_epoch: float = 0.0, reason: str = "", detail: str = "") -> None:
    """r246 (FADE.3): the one paper_orders row of a spread order (spread_debit_fill's outcome). Never raises."""
    try:
        from database.trade_logger import get_trade_logger
        from utils.time_utils import ts_for_db
        get_trade_logger().log_paper_order({
            "ts": ts_for_db(), "symbol": str(symbol or ""), "kind": str(kind), "strategy": str(strategy or ""),
            "option_symbol": "+%s -%s" % (long_sym or "?", short_sym or "?"), "trade_id": str(trade_id or "") or None,
            "reason": str(reason or "")[:120] or None, "pricing": "spread_natural", "side": "buy",
            "order_id": None, "n": 1, "posted": outcome.posted, "bid_at_post": outcome.spread_bid,
            "ask_at_post": outcome.spread_ask, "quote_why": "legs at/before the instant", "filled": 1 if outcome.filled
            else 0, "seconds_to_fill": outcome.seconds, "fill_bid": outcome.fill_bid, "fill_ask": outcome.fill_ask,
            "deadline_s": 0.0, "post_epoch": float(post_epoch or 0.0),
            "detail": str(detail or outcome.detail or "")[:16000],
        })
    except Exception as exc:                                   # noqa: BLE001
        _warn_once("record_spread", exc)
