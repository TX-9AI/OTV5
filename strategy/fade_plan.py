"""
strategy/fade_plan.py  v5.0
v5.0  2026-12-30  OTV5 r246 (FADE.3; lead L-120, study FADE_1545_L120_20261223 PASS for A, B and C on its primary-independent
      read; the operator 2026-12-30: scope A2 = variant A, paper-traded on the SPX box, "I would like it built respecting
      the strategy/plan separation, even though the design is very simple") — new. THE PLAN OF THE "15:45 TREND FADE":
      the day's decision, built from the store at the fixed instant 15:45:00 ET, written to the plan table (plan_tick /
      plan_check, strategy FADE), and handed to strategy/fade.py, which books it. This file decides; it orders nothing.

      THE DECISION IS THE RECORD'S, NOT A COPY OF IT. utils/fade_record (r217 FADE.1, r221 FADE.2) already writes the
      study's frozen rule down every full session on the SPX box. This plan calls the record's own entry function
      (fade_record._entry: the SPX 15:44 1m close vs the prior session's last 1m close before its bell; above -> PUT,
      below -> CALL debit spread, equal -> no trade; strikes() variant A = the nearest $5 strike, half up; short =
      long -/+ 15; leg_quote(): each leg's last valid quote_series event at/before 15:45:00, <= 300 s old, the stream
      live across 15:45; cost = long ask - short bid) on the same read-only store at the same instant, and takes
      variant A of the row it returns. So the paper trade is the trade the record writes: same side, same strikes, same
      debit, by construction (tests/check_fade_paper.py P1 replays it). fade_record.py is not edited and its rows are
      not read or written here (the record keeps its own file; nothing here touches it).

      WHEN. FadePlan.decide(now) from DECIDE_FROM 15:45:05 ET (the record's entry time: the 15:44 bar final) to
      DECIDE_BY 15:59:00 ET, on a full session (fade_record._full_session: no 13:00 half day, no holiday). The store not
      yet flushed past 15:45:00 -> nothing this pass (the record's own wait), then forced at DEFER_S (15:50:05) with what
      is there, exactly as the record. After DECIDE_BY nothing is decided that day (a missed day is not traded late).

      THE PLAN ROWS (strategy FADE; the PARK pattern, Plan(..., self_ledgers=True), no plan_ledger row: the trade is
      booked whole at settlement by strategy/fade.py, not linked through take()):
        TAKE     the decision: checks side, spx1544, prior_close, long_strike, short_strike, long_bid / long_ask /
                 short_bid / short_ask (+ ages), spread_bid, spread_ask, debit_limit (= long ask - short bid), fade_rule
                 (note fade_rule=fade_1545_v1 variant=A)
        DECLINE  no trade today, named: "equal" (SPX on the prior close), the variant's err ("stale leg", "missing leg
                 ...", "no 15:45 quote coverage", "cost<=0 ...")
        NO PLAN  an input absent: the SPX 15:44 bar or the prior-session close bar
      One decision row per session per process (a restart re-decides from the same fixed-instant store read and writes
      the same row again; the booking is once a day by trade_id, strategy/fade.py).

      RECORD ONLY ON EVERY ROW (the L-143f forward prereg, FORWARD_PREREG.md "Daily FADE record fields", its names):
      utils/fade_gate.record - trade, implied odds, morning EM, gap, snap-back, move, vol, volume, GEX, book-keeping -
      one plan_check per numeric field (dict / text fields in their notes), and in prep.gate for the DECISION line and
      the trade's notes. Computed whenever SPX 15:44 and the prior close exist; they decide nothing.

      Never raises (a failure is a WARNING once and no trade). No config key, env knob or configure.sh item.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from strategy.plan import Plan

logger = logging.getLogger(__name__)

# WA 36 - the decision clock. 15:45:05 is the record's entry instant (the 15:44 bar final); after 15:59:00 the day is
# not traded (the settlement bar is forming).
GATES = {
    "DECIDE_FROM": "FOUNDATIONAL",
    "DECIDE_BY":   "FEASIBILITY",
}
DECIDE_FROM = (15, 45, 5)
DECIDE_BY = (15, 59, 0)
VARIANT = "A"                       # the operator's scope A2 (2026-12-23 / 2026-12-30): the nearest strike
TAG = "fade_rule=fade_1545_v1 variant=A"


class FadePreparation:
    """What the plan decided. `ready` is True only for a TAKE."""
    __slots__ = ("tick", "day", "ready", "side", "spx1544", "prior_close", "long_strike", "short_strike", "long_q",
                 "short_q", "debit", "spread_bid", "spread_ask", "verdict", "why", "row", "gate")

    def __init__(self, tick, day):
        self.tick, self.day = tick, day
        self.ready = False
        self.side = ""
        self.spx1544 = self.prior_close = None
        self.long_strike = self.short_strike = None
        self.long_q = self.short_q = None
        self.debit = self.spread_bid = self.spread_ask = None
        self.verdict = ""
        self.why = ""
        self.row = None
        self.gate = {}                  # r246: the L-143f prereg record (utils/fade_gate.record), record only

    def option_side(self) -> str:
        return "put" if self.side == "P" else "call" if self.side == "C" else ""


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def due(day, hms) -> float:
    from utils import fade_record as FR
    return FR._ep(day, hms)


class FadePlan:
    name = "FADE"

    def __init__(self):
        from strategy.fade import Fade as _Spec
        self.spec = _Spec
        self.planner = Plan(self.name, _Spec.PLAN_CHECKS, self_ledgers=True)
        # Not a per-tick plan: FADE is never dispatched by the board's tick (it decides once, 15:45:05-15:59:00), so it
        # leaves the per-tick REGISTRY - close_tick would otherwise write a daily "dispatch gap" INACTIVE row and a
        # heartbeat for it. Its own decision rows are written through this planner exactly as any plan's.
        try:
            from strategy import plan as _PL
            if _PL.REGISTRY.get(self.name) is self.planner:
                _PL.REGISTRY.pop(self.name, None)
        except Exception:                                       # noqa: BLE001
            pass
        self._decided = {}          # day iso -> FadePreparation (one decision per session per process)

    def reset(self) -> None:
        self._decided = {}

    def in_window(self, day, t: float) -> bool:
        return due(day, DECIDE_FROM) <= t < due(day, DECIDE_BY)

    def decide(self, day, t: float, conn=None) -> Optional[FadePreparation]:
        """The day's decision at epoch t (inside the window), or None when the store has not caught up yet (next pass)
        or the day is already decided in this process (the decided preparation is returned again)."""
        iso = day.isoformat()
        if iso in self._decided:
            return self._decided[iso]
        from utils import fade_record as FR
        own = conn is None
        c = FR._conn() if own else conn
        try:
            row = FR._entry(c, day, t, force=t >= FR._due(day, "entry") + FR.DEFER_S)
            if row is None:
                return None
            prep = self._prepare(day, t, row, c)
        finally:
            if own:
                c.close()
        self._decided[iso] = prep
        return prep

    def _gate(self, prep, c) -> None:
        """r246: RECORD ONLY - the L-143f forward prereg's daily record (utils/fade_gate.record, its field names), one
        plan_check per numeric field (the dict / text fields in their notes). Decides nothing."""
        from utils import fade_gate as G
        try:
            g = G.record(c, prep.day, prep.row, VARIANT)
        except Exception as exc:                                # noqa: BLE001
            g = {"schema_version": G.SCHEMA_VERSION, "na": {"record": "failed: %s" % type(exc).__name__}}
        prep.gate = g
        for k in G.NUMERIC:
            v = g.get(k)
            prep.tick.check(k, None if isinstance(v, bool) else v, None)
        for k in G.TEXT:
            if g.get(k) not in (None, {}, ""):
                prep.tick.check(k, None, None, note=json.dumps(g.get(k), separators=(",", ":"), default=str)
                                if isinstance(g.get(k), dict) else str(g.get(k)))

    def _prepare(self, day, t: float, row: dict, c=None) -> FadePreparation:
        tk = self.planner.tick(row.get("spx1544"))
        tk.ts = float(t)                                        # the decision's own instant (no board tick after 15:45)
        prep = FadePreparation(tk, day)
        prep.row = row
        prep.spx1544, prep.prior_close = _f(row.get("spx1544")), _f(row.get("prior_close"))
        tk.note(TAG)
        tk.check("fade_rule", None, None, note=TAG)
        tk.check("full_session", None, True)
        tk.check("spx_box", None, True)
        tk.check("decision_time", None, True)
        tk.check("spx1544", prep.spx1544, None)
        tk.check("prior_close", prep.prior_close, None, note="prior bar %s" % row.get("prior_bar"))
        if c is not None and prep.spx1544 is not None and prep.prior_close is not None:
            self._gate(prep, c)
        skip = row.get("skip")
        if skip in ("no SPX 15:44 bar", "no prior-session close bar"):
            prep.verdict, prep.why = "NO PLAN", skip
            tk.starved("spx1544" if "15:44" in skip else "prior_close")
            return prep
        if skip:
            prep.verdict, prep.why = "DECLINE", skip
            tk.check("direction", None, False, note="SPX %s the prior close: no trade" % skip)
            tk.refuse("direction", "no trade today - SPX 15:44 %s equal to the prior close %s" % (
                row.get("spx1544"), row.get("prior_close")))
            return prep
        prep.side = row.get("side") or ""
        tk.direction = "short" if prep.side == "P" else "long"
        tk.check("direction", None, True, note="%s debit spread (SPX %s the prior close)" % (
            prep.option_side().upper(), "above" if prep.side == "P" else "below"))
        tk.check("side", None, None, note=prep.option_side())
        v = (row.get("v") or {}).get(VARIANT) or {}
        prep.long_strike, prep.short_strike = v.get("K"), v.get("Ks")
        lq, sq = v.get("long") or {}, v.get("short") or {}
        prep.long_q, prep.short_q = lq, sq
        tk.check("long_strike", prep.long_strike, None, note=lq.get("sym") or "")
        tk.check("short_strike", prep.short_strike, None, note=sq.get("sym") or "")
        tk.check("strikes", prep.long_strike, prep.long_strike is not None,
                 note="variant A nearest; on_strike=%s" % row.get("on_strike"))
        for k, q in (("long", lq), ("short", sq)):
            tk.check(k + "_bid", _f(q.get("bid")), None)
            tk.check(k + "_ask", _f(q.get("ask")), None)
            tk.check(k + "_age_s", _f(q.get("age_s")), None)
        err = v.get("err")
        if err:
            prep.verdict, prep.why = "DECLINE", err
            gate = "debit" if str(err).startswith("cost") else "quotes"
            if gate == "debit":
                tk.check("quotes", None, True)
            tk.check(gate, _f(v.get("cost")), False, note=str(err))
            tk.refuse(gate, "no trade today - variant A: %s" % err)
            return prep
        tk.check("quotes", None, True)
        prep.debit = _f(v.get("cost"))
        prep.spread_bid = round(_f(lq.get("bid")) - _f(sq.get("ask")), 4)
        prep.spread_ask = round(_f(lq.get("ask")) - _f(sq.get("bid")), 4)
        tk.check("spread_bid", prep.spread_bid, None)
        tk.check("spread_ask", prep.spread_ask, None)
        tk.check("debit_limit", prep.debit, None, note="long ask - short bid at 15:45:00 (worst case)")
        tk.check("debit", prep.debit, True)
        tk.check("one_per_day", None, True)
        prep.verdict, prep.why, prep.ready = "TAKE", "", True
        tk.hold("%s; buy 1 x %s %g/%g %s debit spread @ %.2f (long ask %.2f - short bid %.2f at 15:45:00), hold to the "
                "16:00 settlement - PAPER" % (TAG, day.isoformat(), prep.long_strike, prep.short_strike,
                                              prep.option_side().upper(), prep.debit, _f(lq.get("ask")),
                                              _f(sq.get("bid"))), verdict="TAKE")
        return prep
