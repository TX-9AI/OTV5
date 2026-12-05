"""
execution/limit_ladder.py  v5.1
v5.1  2026-12-04  OTV5 r177 (ROUND.1) — limit_at_mark SNAPS TOWARD THE FILL SIDE THROUGH tick_size.snap_fill, THE ONE
      HELPER, and its side is REQUIRED ("buy" / "sell", else ValueError - never guessed; it defaulted to "buy").
      REVERSES the 2026-08-24 operator rule "always round in our favour" (tick_size.snap sold UP): SOFI's live sell
      close 2026-12-04 at mark 0.075 posted 0.08 and missed twice; the operator, 2026-12-04: "Yes, investigate it. Fix
      it." With a symbol the tick is tick_size.resolve's; without one it is the cent (was round(px, 2), nearest). Never
      past the opposite quote when bid / ask are passed. paper_fill_price takes symbol / side / bid / ask and books what
      live posts at the mark. The dead FRC.2 helpers price_increment, round_to_increment and entry_ladder_prices (no
      caller since the r104 ladder; their in-our-favour snaps were the third copy of the reversed rule) are removed.
      paper_fill_credit (4dp, deliberate) and hard_close_order_mode are unchanged. Gate tests/check_round_fill_side.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.3  2026-10-11  OTV4TEST r268 (DEP.12, mirror of otv4 r478) - hard_close_order_mode() moves its two EOD_SCHEDULE times (15:50 limit,
      15:55 market) to the day's bell: 12:50 / 12:55 on a 13:00 close. A bare time argument carries no date and is a full day.
v4.2  2026-10-03  OTV4TEST r216 (HYG.14): comments only - the two references to the deleted fill_model are reworded; the rule stays (paper never books a fill from an inside-the-spread rung).
v4.1  2026-09-26  OTV4TEST r149 (EOD.1): the ladder's two times come from config.EOD_SCHEDULE — limit from 15:50 (EOD_LADDER_AT_ET), market from 15:55 (EOD_CROSS_AT_ET). Were literals 15:40 / 15:45. Assignment-risk positions rest from 15:45 on a best-case price (exit_engine); this function governs the ladder they share at the cross.
Escalating limit ladder for fills.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

execution/limit_ladder.py — Mid-anchored limit pricing for entries and exits.
SINGLE PAPER-PRICING AUTHORITY (audit defect T). Paper
        friction was split: singles/butterflies booked the bare mark (v1.2)
        while condor legs and rolled verticals still applied a 1% haircut in
        their own call sites. Both credit and debit paper fills now route
        through this module and honour ONE knob
        (config.PAPER_FILL_SLIPPAGE_PCT, default 0.0) applied AGAINST the
        trade. New: paper_fill_credit() — the credit-side twin of
        paper_fill_price(). Read at CALL time so the knob is monkeypatchable
        and env changes need no restart of this module.
hard-close escalation: 15:40 mark-limits -> 15:45 MARKET.
simplified to MARK-REPRICING (no synthetic tick-walk).
WHY THIS EXISTS
Before this, single-leg entries AND single-leg exits were MARKET orders, and
spread closes used a fixed $0.10 buffer past mark. On a $0.20 0DTE contract
with a $0.05 spread that is ~25% of premium round-trip — larger than any edge
the strategies are trying to capture. Every price in this system is derived
from mark ((bid+ask)/2), so the DECISION was made at mid while the FILL paid
the touch on both sides.
THE POLICY
We never cross the spread. We post AT THE MARK and re-post at the NEW mark
every tick (~15s) until filled.
  OPENS   Post at mark and let it sit. Re-priced to the current mark each tick.
          An entry that never fills costs nothing — the trade simply is not
          taken and the strategy re-signals next tick.
  CLOSES  Post at mark, and RE-PRICE to the current mark every tick until it
          fills. This is the important property: because the limit re-anchors
          to the live mark on every retry, it CHASES a falling market down
          instead of parking at a stale price. A stop triggered at 0.60 does
          not sit at 0.60 while the contract prints 0.40 — the next tick posts
          at the new mark, and the next, until it fills.
  The exit TRIGGER (e.g. -40%) decides WHEN to start closing. It NEVER anchors
  WHERE the limit sits. That separation is the whole point.
  THE ONE EXCEPTION — end-of-day flatten. 15:40 ET starts mark-limit reposts;
  15:45 ET sends a MARKET order, no exceptions, because an unfilled 0DTE at the
  bell is an expiry (and an assignment on a short leg), not an overnight hold.
  See hard_close_order_mode().
v1.1 NOTE: v1.0 shaded the limit one tick further past the mark on each urgent
attempt to synthesise a walk toward the touch. That was dropped — bid/ask are
not plumbed through to the exit path (only a combined mark is), so the shade
was guesswork about a spread we cannot see. Re-pricing at a live mark achieves
the same "follow the market" behaviour honestly and never pays a spread we
have not measured.
"""
from __future__ import annotations

from datetime import time as _time
from typing import Optional

# ── HARD-CLOSE ESCALATION — the ONE exception to "never cross" ────────────────
# Everything else in this module posts at the mark and waits. The end-of-day
# flatten cannot wait: an unfilled 0DTE at the bell does not become an
# overnight hold, it becomes an EXPIRY (and, for a short leg, an assignment).
# So the flatten gets a five-minute mark-limit window and then a market order.
#
#   15:40 ET  begin posting mark-limits, re-priced every tick (~15s)
#   15:45 ET  MARKET order. No exceptions. The position closes.
#
# NB this MOVES the start of the flatten sweep earlier (it was a single 15:45
# market sweep). The extra five minutes is what buys the chance of a mark fill.
from config import EOD_LADDER_AT_ET as _LAD, EOD_CROSS_AT_ET as _XAT   # r149: the one EOD table
HARD_CLOSE_LIMIT_START_ET = _time(*_LAD)     # 15:50
HARD_CLOSE_MARKET_AT_ET   = _time(*_XAT)     # 15:55


def hard_close_order_mode(now_et) -> str:
    """'limit' | 'market' | 'none' for the end-of-day flatten.

    now_et : timezone-aware ET datetime (or a datetime.time)

    'none'   before 15:40 — the flatten window has not opened.
    'limit'  15:40-15:44  — post at the mark, re-price each tick, try to fill
                            without paying the spread.
    'market' 15:45 onward — the position MUST close; cross and be done.
    """
    t = now_et.time() if hasattr(now_et, "time") else now_et
    # r478 / DEP.12 — 12:40 / 12:45 on a 13:00 close. Module constants are read
    # at call time, so a test that pins them (check_buyback_side B5) still works.
    _cross, _start = HARD_CLOSE_MARKET_AT_ET, HARD_CLOSE_LIMIT_START_ET
    if hasattr(now_et, "date"):
        from utils.time_utils import close_anchored
        _cross = close_anchored(_cross, now_et)
        _start = close_anchored(_start, now_et)
    if t >= _cross:
        return "market"
    if t >= _start:
        return "limit"
    return "none"


def limit_at_mark(mark: float,
                  cap: Optional[float] = None,
                  floor: Optional[float] = None,
                  symbol: str = "", side: str = "",
                  bid: float = 0.0, ask: float = 0.0) -> float:
    """The limit price to post this attempt: the CURRENT mark, on the grid, TOWARD THE FILL SIDE.

    mark  : live mark ((bid+ask)/2, or the combined mark for a spread)
    cap   : optional hard ceiling — a vertical can never be worth more than its
            width, so a close is bounded even if the mark is garbage
    floor : optional hard floor — never post below one tick
    side  : REQUIRED, "buy" or "sell" (r177 ROUND.1): a buy rounds UP, a sell DOWN
    symbol: the grid symbol (tick_size.resolve); none -> the cent grid
    bid / ask : the opposite-quote clamp (a buy never above the ask, a sell never below the bid)

    Callers re-invoke this every retry tick with a FRESH mark; that re-anchoring
    is what makes the order track the market instead of going stale.
    """
    if mark is None or mark < 0:
        raise ValueError("limit_at_mark: mark must be a non-negative number")
    px = float(mark)
    if cap is not None:
        px = min(px, float(cap))
    if floor is not None:
        px = max(px, float(floor))
    # v1.4 — SNAP TO THE VENUE GRID: an unpostable limit is rejected or SILENTLY
    # ADJUSTED. r177 (ROUND.1) — THE SNAP GOES TOWARD THE FILL SIDE. The 2026-08-24
    # rule ("always round in our favour") sold UP: SOFI 2026-12-04, a sell close at
    # mark 0.075 posted 0.08 and missed twice, then LIVE.6 sold at the bid 0.06.
    # Reversed by the operator 2026-12-04. Degrades to the cent grid (still toward
    # the fill side) if the resolver is unavailable.
    from execution.tick_size import snap_fill
    inc = None
    if symbol:
        try:
            from execution.tick_size import resolve as _resolve
            inc, _src = _resolve(symbol, px, bid, ask)
        except Exception:                                      # noqa: BLE001
            inc = None
    return snap_fill(px, side, inc=inc if inc else 0.01, bid=bid, ask=ask)


def _paper_friction() -> float:
    """config.PAPER_FILL_SLIPPAGE_PCT, read at CALL time, clamped to >= 0.

    Imported inside the function on purpose: this module stays a pure pricing
    primitive at import time (no config dependency to break a cold import),
    and a call-time read means a monkeypatched or re-loaded config takes
    effect immediately. Any failure degrades to 0.0 — the frictionless mark,
    which is the documented default anyway.
    """
    try:
        from config import PAPER_FILL_SLIPPAGE_PCT as _pct
        pct = float(_pct)
        return pct if pct > 0.0 else 0.0
    except Exception:
        return 0.0


def paper_fill_price(mark: float,
                     cap: Optional[float] = None,
                     floor: Optional[float] = None,
                     symbol: str = "", side: str = "buy",
                     bid: float = 0.0, ask: float = 0.0) -> float:
    """The price PAPER books — the same mark-limit live would have posted.

    Paper previously filled exits at exact mark with ZERO friction while live
    sent MARKET orders, so paper P&L was optimistic by roughly half the spread
    on every exit. Under the mark-limit policy live also targets the mark, so
    paper and live now trade on the same principle.

    LIMITATION, stated plainly: paper assumes the mark-limit FILLS on the
    attempt it is posted. Live may sit unfilled for several ticks, or never
    fill if the mark keeps running away. So paper is now honest about PRICE but
    still optimistic about FILL RATE — the residual gap to model later is
    no-fill risk, not slippage.

    v1.3: honours config.PAPER_FILL_SLIPPAGE_PCT (default 0.0 = book the
    mark). Non-zero pays MORE on a debit — friction always runs against the
    trade. Use it to stress paper against measured live fill quality.
    """
    # r177 (ROUND.1): the price live posts at the mark - on the grid, TOWARD THE FILL SIDE (a buy UP).
    return limit_at_mark(float(mark) * (1.0 + _paper_friction()),
                         cap=cap, floor=floor, symbol=symbol, side=side, bid=bid, ask=ask)


def paper_fill_credit(mark: float,
                      cap: Optional[float] = None,
                      floor: Optional[float] = None) -> float:
    """The CREDIT paper books — the credit-side twin of paper_fill_price.

    v1.3: condor legs and rolled verticals receive premium rather than pay it,
    so friction runs the other way: a non-zero knob means RECEIVING LESS than
    the mark. At the default 0.0 this books the mark, matching the mid-credit
    limit live actually posts.

    Before v1.3 these two paths applied the haircut inline in main.py and
    condor_roll.py while singles/butterflies did not — the friction model was
    split across strategies. It is one authority now.

    NOTE the precision difference from paper_fill_price: credits are booked to
    4dp, not rounded to a postable 2dp tick. A condor credit feeds max-loss
    and risk-free-roll arithmetic where the extra precision matters, and the
    pre-v1.3 call sites booked 4dp — preserved deliberately.
    """
    px = float(mark) * (1.0 - _paper_friction())
    if cap is not None:
        px = min(px, float(cap))
    if floor is not None:
        px = max(px, float(floor))
    return round(px, 4)



# r177 (ROUND.1) — the FRC.2 entry limit ladder (price_increment, round_to_increment, entry_ladder_prices) is removed:
# no caller since the r104 ladder (execution/entry_ladder.py), and its in-our-favour snaps were a copy of the
# 2026-08-24 rule reversed 2026-12-04. Every order price is snapped by execution/tick_size.snap_fill.
