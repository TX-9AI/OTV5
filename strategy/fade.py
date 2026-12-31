"""
strategy/fade.py  v5.0
v5.0  2026-12-30  OTV5 r246 (FADE.3; lead L-120, study FADE_1545_L120_20261223 PASS for A, B and C on its primary-independent
      read; the operator 2026-12-30: variant A paper-traded on the SPX box, "I would like it built respecting the
      strategy/plan separation, even though the design is very simple") — new. THE "15:45 TREND FADE" AS A PAPER-TRADED
      SETUP NAMED FADE: the specification and the trade's behaviour. strategy/fade_plan.py decides (the record's own
      decision code, variant A); this file books what the plan decided and settles it. It picks nothing.

      THE TRADE. Every full session (no 13:00 half day) at 15:45 ET on SPX: SPX's 15:44 1m close vs the prior session's
      last 1m close before its bell: up -> PUT debit spread, down -> CALL debit spread (against the day); 15 points
      wide; long = the nearest $5 strike (half up), short 15 points further OTM; 0DTE SPXW; exactly 1 spread; held to
      cash settlement at the 16:00 close. No stop, no target, no early exit, no overnight carry.

      PAPER ONLY, ON EVERY BOX, THE LIVE SPX BOX INCLUDED (the rule: a setup under evaluation stays paper on every box,
      cash boxes included). Four walls: (1) utils/box_flags key `fade` allows only off | paper_only (default off; `fade
      = on` is REFUSED and reads off), and only deploy/box_flags/SPX says paper_only; (2) execution/order_router.NEVER_LIVE
      holds FADE, so route() can never answer LIVE for it, whatever the flag; (3) run() books only when route("FADE")
      is PAPER and the box is SPX, else nothing; (4) this file and fade_plan import no broker, session, order, entry,
      exit or position module: the fill is execution/paper_fill.spread_debit_fill on the store's 15:45:00 quotes and
      the books are two trades.db writes, so no path here can reach the broker (tests/check_fade_paper.py P3).

      THE ORDER (15:45:05-15:59:00, the plan's TAKE): ONE order for the spread, buy the long leg / sell the short leg,
      posted at the plan's debit limit (long ask - short bid at 15:45:00) and filled by the paper model's strict
      two-leg rule (execution/paper_fill.spread_debit_fill: each leg at its far touch, debit = long ask - short bid,
      never better). One paper_orders row (kind entry, strategy FADE, both legs named, the legs' quotes in detail).
      Nothing is open in `trades` while it waits for the bell, so no exit, hard close, wall recovery, reconcile or
      startup path can see or touch it.

      THE SETTLEMENT (from 16:00:05 ET; a late box: the next morning's pass): intrinsic at the OFFICIAL SPX close (the
      vendor Summary's day_close_price for the session, fade_record._official); if it is not published by 16:03:05
      (SETTLE_FALLBACK_S 180 s, before the 16:05 conductor), SPX's 15:59 1m close (the record's and EXP.1's
      settlement close), named in exit_reason. payoff = clamp(intrinsic, 0, 15) (fade_record.intrinsic, the record's
      own); pnl = (payoff - debit) x 100. ONE trades row, written whole and closed (TradeLogger.log_closed_paper):
      trade_id FADE-<yyyymmdd>-SPX (one a day; a second write is refused by the key), strategy FADE, paper_trade 1,
      both legs (long_strike / short_strike / long_symbol / short_symbol, spread_width 15, net_debit), entry_time
      15:45:00 ET, exit_time 16:00:00 ET, notes "fade_rule=fade_1545_v1 variant=A | paper_only (FADE.3 r246) | ...".
      Its P&L is in the day's paper totals (a paper row); a live box's cash books and caps read only paper_trade = 0
      rows, so it never touches them.

      ONLY THE SPX BOX PLANS IT (config.INSTRUMENT SPX and box flag fade = paper_only; every other box: DORMANT, never
      asked, nothing written). The record (utils/fade_record, r217 / r221) is untouched and keeps writing as before.
      RECORD ONLY (decides nothing): the L-143f prereg record (utils/fade_gate.record, its names) rides in the
      "[fade] DECISION" line (gate={json}) and the trade's notes ("| gate {json}"); the settlement adds "| settle_rec
      {json}" (the prereg's outcome block: settle = the 15:59 close, payoff, pnl, ev_usd, win, z_real, mid1555, and
      trade_settle_px / trade_settle_src = what this paper trade booked) and the PAPER SETTLED line's settle={json}. dtp's daily brief draws the marker from them.
      main v5.73 _fade_pass(state) runs run() right after each _fade_record_pass(). Never raises.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

NAME = "FADE"
SYMBOL = "SPX"
WIDTH = 15.0
CONTRACTS = 1
SETTLE_FROM = (16, 0, 5)
SETTLE_FALLBACK_S = 180.0           # the official close not out by 16:03:05 -> SPX's 15:59 1m close
DETAIL_PREFIX = "fade_spread "

# WA 36 - the trade's identity (the side against the day, the 15-wide nearest spread, held to the settlement) and the
# one-a-day / paper-only walls.
GATES = {
    "WIDTH":      "FOUNDATIONAL",
    "CONTRACTS":  "FEASIBILITY",
    "SYMBOL":     "FOUNDATIONAL",
}


class Fade:
    """The specification. `fade_plan.FadePlan` satisfies it or stays silent."""

    name = NAME

    CONDITIONS = {
        "full_session":  "a full trading session (no 13:00 half day, no holiday): utils/fade_record._full_session",
        "spx_box":       "the SPX box only, box flag fade = paper_only (every other box: off, never asked)",
        "decision_time": "15:45:05-15:59:00 ET (the 15:44 1m bar final; the store flushed past 15:45:00, else forced at "
                         "15:50:05 with what is there)",
        "direction":     "SPX 15:44 1m close vs the prior session's last 1m close before its bell: above -> PUT debit "
                         "spread, below -> CALL debit spread, equal -> no trade",
        "strikes":       "variant A: long = the nearest $5 strike (half up), short 15 points further OTM; 0DTE SPXW",
        "quotes":        "each leg's last valid quote at/before 15:45:00, at most 300 s old, the stream live across 15:45",
        "debit":         "debit = long ask - short bid at 15:45:00 (the worst case) and above 0",
        "one_per_day":   "one FADE per session (trade_id FADE-<yyyymmdd>-SPX)",
    }

    from utils.fade_gate import FIELDS as _GATE_FIELDS     # r246: the L-143f prereg record fields (record only)
    PLAN_CHECKS = tuple(CONDITIONS) + (
        "fade_rule", "spx1544", "prior_close", "side", "long_strike", "short_strike", "long_bid", "long_ask",
        "long_age_s", "short_bid", "short_ask", "short_age_s", "spread_bid", "spread_ask", "debit_limit",
    ) + tuple(_GATE_FIELDS)

    def __init__(self):
        from strategy.fade_plan import FadePlan
        self._plan = FadePlan()

    @property
    def plan(self):
        return self._plan

    def prepare(self, day, t: float, conn=None):
        """The plan decides. This file never searches."""
        return self._plan.decide(day, t, conn=conn)


# ── the walls ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _symbol() -> str:
    try:
        import config
        return str(getattr(config, "INSTRUMENT", "") or "").upper()
    except Exception:                                           # noqa: BLE001
        return ""


def lane_ok(paper_box) -> bool:
    """True only when FADE may book here: the SPX box, plan_state ACTIVE (box flag fade = paper_only) and the router
    answers PAPER. LIVE can never be the answer (order_router.NEVER_LIVE); anything but PAPER books nothing."""
    try:
        if _symbol() != SYMBOL:
            return False
        from strategy import plan_state as _ps
        if _ps.is_dormant(NAME):
            return False
        from execution import order_router as _r
        return _r.route(NAME, paper_box) == _r.PAPER
    except Exception:                                           # noqa: BLE001
        return False


# ── ids, times ────────────────────────────────────────────────────────────────────────────────────────────────────
def trade_id(day: date) -> str:
    return "FADE-%s-%s" % (day.strftime("%Y%m%d"), SYMBOL)


def _dollars(usd: float) -> float:
    """A record's dollar figure to the cent (P&L, cost, max loss / profit). Never an order price: FADE posts no order
    but its paper spread, priced by execution/paper_fill."""
    return round(float(usd), 2)


def _iso_utc(epoch: float) -> str:
    from datetime import timezone
    return datetime.fromtimestamp(float(epoch), tz=timezone.utc).isoformat()


_STATE = {"said": set(), "entered": set(), "settled": set()}
_SPEC: dict = {}


def reset() -> None:
    """Tests: a restart (forget this process's state and plan)."""
    _STATE.update(said=set(), entered=set(), settled=set())
    _SPEC.clear()


def _say_once(key, level, msg, *a) -> None:
    if key in _STATE["said"]:
        return
    _STATE["said"].add(key)
    try:
        logger.log(level, "[fade] " + msg, *a)
    except Exception:                                           # noqa: BLE001
        pass


def spec() -> Fade:
    if "s" not in _SPEC:
        _SPEC["s"] = Fade()
    return _SPEC["s"]


# ── the books (trades.db, paper only) ────────────────────────────────────────────────────────────────────────────
def _logger():
    from database.trade_logger import get_trade_logger
    return get_trade_logger()


def entry_order(day: date) -> Optional[dict]:
    """The day's FADE entry paper_orders row (filled), or None."""
    tl = _logger()
    with tl._db() as conn:
        r = conn.execute("SELECT * FROM paper_orders WHERE strategy=? AND kind='entry' AND trade_id=? AND filled=1 "
                         "ORDER BY id LIMIT 1", (NAME, trade_id(day))).fetchone()
    return dict(r) if r is not None else None


def booked(day: date) -> bool:
    tl = _logger()
    with tl._db() as conn:
        return conn.execute("SELECT 1 FROM trades WHERE trade_id=?", (trade_id(day),)).fetchone() is not None


def detail_of(order: dict) -> Optional[dict]:
    d = str((order or {}).get("detail") or "")
    if not d.startswith(DETAIL_PREFIX):
        return None
    try:
        return json.loads(d[len(DETAIL_PREFIX):])
    except ValueError:
        return None


def enter(prep, t: float) -> bool:
    """Book the plan's TAKE: one paper spread order filled by the strict two-leg rule. Returns True when filled and
    recorded. Never more than one a day (the paper_orders row keyed by trade_id is the day's fact)."""
    from execution import paper_fill as PF
    day = prep.day
    if entry_order(day) is not None:
        _STATE["entered"].add(day.isoformat())
        return False
    lq, sq = prep.long_q or {}, prep.short_q or {}
    out = PF.spread_debit_fill((lq.get("bid"), lq.get("ask")), (sq.get("bid"), sq.get("ask")), limit=prep.debit)
    body = {"day": day.isoformat(), "side": prep.side, "K": prep.long_strike, "Ks": prep.short_strike,
            "width": WIDTH, "contracts": CONTRACTS, "debit": out.fill_price, "limit": prep.debit,
            "spx1544": prep.spx1544, "prior_close": prep.prior_close, "gate": getattr(prep, "gate", None) or {},
            "long": {k: lq.get(k) for k in ("sym", "bid", "ask", "age_s", "ts")},
            "short": {k: sq.get(k) for k in ("sym", "bid", "ask", "age_s", "ts")}}
    from utils import fade_record as FR
    PF.record_spread(kind="entry", strategy=NAME, symbol=SYMBOL, long_sym=lq.get("sym"), short_sym=sq.get("sym"),
                     outcome=out, trade_id=trade_id(day), post_epoch=FR._ep(day, FR.ENTRY_AT),
                     reason="fade 15:45 %s debit spread" % prep.option_side(),
                     detail=DETAIL_PREFIX + json.dumps(body, default=str))
    if not out.filled:
        _say_once((day.isoformat(), "nofill"), logging.WARNING, "%s NOT FILLED (%s) - no trade today", day, out.detail)
        return False
    _STATE["entered"].add(day.isoformat())
    logger.info("[fade] PAPER ENTRY %s: buy 1 x %g/%g %s debit spread @ %.2f (long %s ask %s - short %s bid %s at "
                "15:45:00); settles at the 16:00 close", day, prep.long_strike, prep.short_strike,
                prep.option_side().upper(), out.fill_price, lq.get("sym"), lq.get("ask"), sq.get("sym"), sq.get("bid"))
    return True


def settle_price(c, day: date, t: float):
    """(price, source) for the session's settlement, or (None, why): the official close (vendor Summary) when
    published; from 16:00:05 + SETTLE_FALLBACK_S, SPX's 15:59 1m close."""
    from utils import fade_record as FR
    off = FR._official(c, day)
    if off is not None and off.get("close") is not None:
        return float(off["close"]), "official"
    if t < FR._ep(day, SETTLE_FROM) + SETTLE_FALLBACK_S:
        return None, "official close not published yet"
    b = FR._bar(c, SYMBOL, FR._ep(day, FR.SETTLE_BAR + (0,)))
    if b is not None and b[3] is not None:
        return float(b[3]), "spx1559"
    return None, "no official close and no SPX 15:59 bar"


def settle(day: date, t: float, conn=None) -> bool:
    """Book the day's FADE trade at the settlement (one closed trades row). True when booked."""
    if booked(day):
        _STATE["settled"].add(day.isoformat())
        return False
    order = entry_order(day)
    d = detail_of(order) if order else None
    if d is None:
        return False
    from utils import fade_record as FR
    own = conn is None
    c = FR._conn() if own else conn
    try:
        st, src = settle_price(c, day, t)
    finally:
        if own:
            c.close()
    if st is None:
        _say_once((day.isoformat(), "unsettled", src), logging.INFO, "%s waiting to settle: %s", day, src)
        return False
    from utils import fade_gate as G
    try:                                                        # r246: the L-143f outcome block (record only)
        _c2 = FR._conn()
        try:
            _b59 = FR._bar(_c2, SYMBOL, FR._ep(day, FR.SETTLE_BAR + (0,)))
            _m55 = G.mid_1555(_c2, day, {"v": {"A": {"long": d.get("long"), "short": d.get("short")}}})
        finally:
            _c2.close()
    except Exception:                                           # noqa: BLE001
        _b59, _m55 = None, None
    sf = G.outcome(d.get("gate"), _b59[3] if _b59 else None, _m55, st, src)
    side, k, ks, debit = d["side"], float(d["K"]), float(d["Ks"]), float(d["debit"])
    pay = round(FR.intrinsic(side, k, st), 4)
    pnl = _dollars((pay - debit) * 100.0 * CONTRACTS)
    ret = (pay - debit) / debit if debit > 0 else 0.0
    lq, sq = d.get("long") or {}, d.get("short") or {}
    rec = {
        "trade_id": trade_id(day), "symbol": SYMBOL, "strategy": NAME,
        "setup_type": "fade_put" if side == "P" else "fade_call",
        "direction": "short" if side == "P" else "long", "option_side": "put" if side == "P" else "call",
        "strike": k, "long_strike": k, "short_strike": ks, "spread_width": WIDTH, "expiry": day.isoformat(),
        "contracts": CONTRACTS, "entry_premium": debit, "net_debit": debit, "total_cost": _dollars(debit * 100.0),
        "max_loss": _dollars(debit * 100.0 * CONTRACTS), "max_profit": _dollars((WIDTH - debit) * 100.0 * CONTRACTS),
        "exit_premium": pay, "pnl_usd": pnl, "pnl_pct": round(ret, 6), "underlying_entry": d.get("spx1544"),
        "option_symbol": lq.get("sym"), "long_symbol": lq.get("sym"), "short_symbol": sq.get("sym"),
        "is_short_position": 0, "after_cap": 0,
        "entry_bid": order.get("bid_at_post"), "entry_ask": order.get("ask_at_post"),
        "entry_time": _iso_utc(FR._ep(day, FR.ENTRY_AT)), "exit_time": _iso_utc(FR._ep(day, (16, 0, 0))),
        "exit_reason": "fade_settled_" + src,
        "notes": ("fade_rule=fade_1545_v1 variant=A | paper_only (FADE.3 r246) | %s %g/%g debit %.2f (long ask %s - "
                  "short bid %s at 15:45:00) | settle %s %.2f payoff %.2f" % (
                      "PUT" if side == "P" else "CALL", k, ks, debit, lq.get("ask"), sq.get("bid"), src, st, pay)
                  + " | gate " + gate_json(d.get("gate")) + " | settle_rec " + gate_json(sf)),
    }
    ok = _logger().log_closed_paper(rec)
    if ok:
        _STATE["settled"].add(day.isoformat())
        logger.info("[fade] PAPER SETTLED %s: %g/%g %s debit %.2f, SPX %s %.2f -> payoff %.2f, pnl $%+.2f settle=%s", day,
                    k, ks, "PUT" if side == "P" else "CALL", debit, src, st, pay, pnl, gate_json(sf))
    return ok


def gate_json(g) -> str:
    return json.dumps(g or {}, separators=(",", ":"), sort_keys=True, default=str)


def decision_line(prep) -> str:
    """The one parseable daily line (dtp's daily brief reads it from the bot.log extract to say what FADE did or why
    it did not trade): "DECISION <day> TAKE PUT|CALL <K>/<Ks> debit <x> spx1544 <x> prior <x>" or
    "DECISION <day> DECLINE|NO PLAN <why>"."""
    g = (" gate=" + gate_json(prep.gate)) if getattr(prep, "gate", None) else ""
    if prep.ready:
        return "DECISION %s TAKE %s %g/%g debit %.2f spx1544 %.2f prior %.2f%s" % (
            prep.day.isoformat(), prep.option_side().upper(), prep.long_strike, prep.short_strike, prep.debit,
            prep.spx1544, prep.prior_close, g)
    return "DECISION %s %s %s%s" % (prep.day.isoformat(), prep.verdict or "NO PLAN", prep.why or "unnamed", g)


def say_decision(prep) -> None:
    _say_once((prep.day.isoformat(), "decision"), logging.INFO, "%s", decision_line(prep))


def _target(n) -> Optional[date]:
    """The session a pass works on: today from 15:45:05 on a full session, else the previous full session (its
    settlement catch-up), as the record."""
    from utils import fade_record as FR
    return FR._target(n)


def run(paper_box, now=None) -> None:
    """main's one call (after each _fade_record_pass): decide + book inside 15:45:05-15:59:00, settle from 16:00:05 (and
    a late box's catch-up the next morning). Never raises."""
    try:
        _run(paper_box, now)
    except Exception as exc:                                    # noqa: BLE001
        _say_once(("pass", type(exc).__name__), logging.WARNING, "pass failed (%s: %s) - paper only, nothing else "
                  "affected", type(exc).__name__, exc)


def _run(paper_box, now) -> None:
    if _symbol() != SYMBOL:
        return
    from utils import fade_record as FR
    from utils.time_utils import ET, now_et
    n = now or now_et()
    if n.tzinfo is None:
        n = FR._at(n.date(), (n.hour, n.minute, n.second))
    n = n.astimezone(ET)
    d = _target(n)
    if d is None:
        return
    if not lane_ok(paper_box):
        _say_once(("lane", d.isoformat()), logging.INFO, "not on this box (lane %s) - nothing booked", _lane_text())
        return
    iso, t = d.isoformat(), n.timestamp()
    if iso in _STATE["settled"]:
        return
    s = spec()
    if iso not in _STATE["entered"] and d == n.date() and s.plan.in_window(d, t):
        if entry_order(d) is not None:
            _STATE["entered"].add(iso)
        else:
            prep = s.prepare(d, t)
            if prep is not None:
                say_decision(prep)
                if prep.ready:
                    enter(prep, t)
                else:
                    _STATE["settled"].add(iso)                  # no trade today: nothing to settle
                    return
    if t >= FR._ep(d, SETTLE_FROM) or d != n.date():
        if not settle(d, t) and iso not in _STATE["settled"] and entry_order(d) is None:
            _STATE["settled"].add(iso)                          # nothing was entered that day: nothing to settle


def _lane_text() -> str:
    try:
        from execution import order_router as _r
        return _r.lane(NAME) or "unreadable"
    except Exception:                                           # noqa: BLE001
        return "unreadable"
