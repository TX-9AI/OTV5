"""
strategy/park.py  v5.7
v5.7  2026-12-30  OTV5 r245 (PARK.11 CONT) — PARK IS THE OPERATOR'S CONT SPEC; THE 11:00 TRADE IS RETIRED. The operator,
      2026-12-30: "change the spec on the park trade ... make it live on SPX. It will paper trade the other symbols ...
      stick with the one contract maximum on SPX ... update our PARK strategy & plan files, give them a version bump".
      The rules (verbatim: CONT strategy rules, 2026-12-30), every one a CONDITION below: (1) the first hour read at 10:31,
      (10:30 1m close - 09:30 1m open) / 09:30 open >= +0.20% calls, <= -0.20% puts; (2) the gap filter: |gap| >= 0.25 W
      (W = the 09:30-09:44 1m high - low) refuses puts on a gap up and calls on a gap down; (3) the partner (SPX <-> QQQ,
      SPX standing in for SPY; an equity pairs with QQQ) moved >= 0.20% the same way in its own first hour, read from this
      box's store, never guessed; (4) the rest-break from the 10:31 bar: >= 2 consecutive closes not at a new high since
      10:30 (a put: low), then the next close at one, the trigger bar starting by 12:29; (5) the order on the minute after
      the trigger bar closes, skipped when more than 3 minutes late; ATM (QQQ / equities the strike nearest the trigger
      close rounded to the dollar, SPX the nearest listed); QQQ / equities need an ask of 0.50-5.00 and take
      round(OT_RISK_USD / (ask x 100)) contracts (the box's own risk, at least 1; the operator 2026-12-30 replaced the
      spec's $500); SPX takes exactly 1 contract, no band; (6) out at 15:45 (exit_engine._evaluate_park), no
      stop, no target, no trail. GATE-G (any gap), the commitment gate, C8 and the X1 stop no longer decide a PARK
      (their read functions in park_plan stay uncalled for the purge). The entry is the existing one-shot. One per
      symbol per day; no PARK on a half day (r145).
v5.6  2026-11-26  OTV5 r166 (PARK.6) — TEXT ONLY: the v1.0 spec's exits gain the X1 underlying stop on the index (QQQ, SPX):
      at the fire stop_level = the 11:00 1m close - ATR5 for a call (+ ATR5 for a put), ATR5 the mean true range of the
      eighteen 5-minute bars 09:30-10:59 built from the 1m bars; out "park_stop" when the last completed 1m close is at or
      beyond it, priced as a stop. The sealed study PARK_EXHAUSTION_20261126 (X1_atr5_1.0); the operator, 2026-11-26: "Yes to land". The plan
      reads the level (strategy/park_plan v5.9), the exit is execution/exit_engine._evaluate_park (v5.29). The
      conditions are unchanged.
v5.5  2026-11-24  OTV5 r155 (BOXF.2, M4) — THE LOG BRANCH GOES WITH config.PARK_MODE: PARK is on or off per box by its box
      flag `park` (utils/box_flags, read by strategy/plan_state: off = DORMANT, never asked), so generate_signal has no
      "OT_PARK=log" door and writes no park_signal.jsonl row. The operator, 2026-11-24: "Yes" (the design's M4; the
      flag values are on / off, fix not log-only). A READY trigger fires exactly as before.
v5.4  2026-11-21  OTV5 r137 (CAP.10 + LOCK.1) — TEXT ONLY, two lines of the v1.0 spec below are superseded: PARK is no longer
      outside the catastrophic cap (its closes count toward it and the cap refuses its entry, config v5.26), and the
      +60% / +20% lock reads the MARK, not the bid (execution/exit_engine v5.25). The operator, 2026-11-21: "both trades
      should fall under the catastrophic cap & any profit locks need to be on mark". The conditions are unchanged.
v5.3  2026-11-08  OTV5 r93 (C8.1) — NOT AFTER THE FIRST HOUR HAS ALREADY BEEN OUTRUN. The operator, 2026-11-08: "Yes, to
      both". One more condition, index and equity alike: c8_first_hour_extended - a call needs the 10:59 1m close NOT
      above the 09:30-10:29 high, a put NOT below their low (unknown fails open). BLIND (18 sealed days, frozen
      2026-11-08 18:57 UTC): skips 13 of 77 (3 W / 10 L), +$4,074 [+982, +7,924]; window 08-25..11-06: skips 63 of
      254, +$10,128 [-12,022, +30,590]. Picked after the design results; sensitive to the first-hour length (30/45 min
      flips it negative). The plan is park_plan v5.7; gate tests/check_park_c8.py.
v5.2  2026-11-03  OTV5 r72 (PARK.5) — ON AN EQUITY, THE MARKET MUST HAVE COMMITTED. The operator, 2026-11-03: "Let's modify
      the park trade on equities using the new filters — add a gate in the code 'is an index=false' and start trading it
      Monday." Two conditions, asked only when the symbol is NOT an index (config.PARK_INDEXES: SPX, QQQ - an index trades
      exactly as before): pair_agrees (QQQ's own first hour moved >= PARK_MOVE_PCT the same way) and commitment (fewer
      than 2 of the three leans - the open not beyond yesterday's range, a rejection wick on the 10:00 hour, below-normal
      first-90-minute volume - against on the name AND on QQQ). A tape too thin to read is no trade (fails closed).
      MEASURED (~/cont_study, PARK's 197 real-quote equity fires 08-25..11-02): kept 27 +$13,596, skipped 170 -$11,668;
      Aug-Sep kept 7 +$1,375 / skipped -$4,046, Oct-Nov kept 20 +$12,221 / skipped -$7,622. The plan is park_plan v5.4.
v5.1  2026-10-30  OTV5 r60 (PARK.4) — THE ENTRY IS THE MARK, NOT THE ASK. The operator, 2026-10-30: "That's not my
      spec… you know park is a borrowed trade. To match my spec, we ladder in from aggressive to mark & never worse
      than mark". The spec below now reads: bought AT THE MARK ((bid + ask) / 2, floored to the cent) - paper books
      the mark, live walks the r104 ladder from the bid toward the mark and never posts above it, unfilled by 11:03 =
      no trade; sized on the mark. The contract bar (two-sided, ask >= PARK_MIN_ASK) and the window are unchanged.
      The plan is strategy/park_plan.py v5.2; gate tests/check_park_entry_mark.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v1.0  2026-10-18  OTV4TEST r288 (PARK.1) — PARK, THE 11:00 FIRST-HOUR CONTINUATION: THE SPECIFICATION. The
      operator, 2026-10-17 18:21 ET: "Trade it, don't just log it. Paper is free. Call it PARK (named after my
      friend)"; on SPX: "Use our actual numbers, trade it—don't log it"; 18:30 ET: "Make sure when you build it
      it's divided properly between the strategy and the plan."

      THE SPLIT (as breakout.py / breakout_plan.py): THIS file says what must be true and confirms it on the
      tick it fires; strategy/park_plan.py READS the tape, picks the contract and builds the signal. This file
      searches nothing.

      THE TRADE (his friend's CONT11, frozen in /var/tmp/sat_1017/cont11/PREREG_CONT11.md, cell C0):
        - the first hour moved: the 10:30 1m bar's CLOSE against the 09:30 1m bar's OPEN, |move| >= 0.20%;
        - GATE-G: never against the opening gap (09:30 open vs the prior close);
        - the strike nearest the 11:00 1m bar's close, today's expiry, bought AT THE MARK 11:01-11:02 (v5.1;
          was the ask): paper books the mark, live ladders in from the bid to the mark, never worse than mark;
        - sized flat on the box's own risk: floor(RISK_PER_TRADE_USD / (mark x 100)) - $1,050 on QQQ-TEST,
          $2,500 on SPX-TEST ("That whole budget goes to contracts", 10-17);
        - its own budget: outside the catastrophic cap both ways (config.CAP_EXCLUDED_STRATEGIES);
        - one per session.
      Exits live in execution/exit_engine._evaluate_park (v5.6, r166: first the X1 underlying stop on QQQ / SPX - see
      above): the +60% / +20% lock on the bid, the delta floor
      |delta| <= 0.30 from 11:30 (PARK.X, picks sha 85dca420: QQQ n11 +10,550 -> +11,786, SPX n14 +13,320 ->
      +16,370, every winner kept), else the 15:45 close. No premium stop, no trail.

      MEASURED (read-only, fit week 10-12..16 reported separately): QQQ 41 days n11 +10,550 at $1,050, +1,590
      without the fit week; SPX 39 days n14 +13,320 at $2,500. Small n - the book rests on 2-3 days a month.
"""

from __future__ import annotations

import logging

import config

logger = logging.getLogger(__name__)

EARLIEST_ET = "%02d:%02d" % tuple(config.ENTRY_WINDOWS["PARK"][0])
LATEST_ET = "%02d:%02d" % tuple(config.ENTRY_WINDOWS["PARK"][1])
MOVE_PCT = float(config.PARK_MOVE_PCT)

# WA 36 - every gate and its category (r245, CONT). The window, the gap filter, the partner and the rest-break define the
# trade (a CONT without its partner or before its rest-break is a different trade); the move threshold and the band
# are the spec's numbers.
GATES = {
    "EARLIEST_ET":  "FOUNDATIONAL",
    "LATEST_ET":    "FOUNDATIONAL",
    "MOVE_PCT":     "SELECTION",
    "GAP_W_FRAC":   "FOUNDATIONAL",
    "PARTNER":      "FOUNDATIONAL",
    "REST_BREAK":   "FOUNDATIONAL",
    "LATE_S":       "FEASIBILITY",
    "PRICE_BAND":   "FEASIBILITY",
}


def _hm(t) -> str:
    return "%02d:%02d" % tuple(t)


class Park:
    """The specification (r245: the operator's CONT). `park_plan.ParkPlan` satisfies it or stays silent."""

    name = "PARK"

    # ── WHAT MUST BE TRUE. name -> what "true" means ─────────────────────────
    CONDITIONS = {
        "entry_window":     f"{EARLIEST_ET}-{LATEST_ET} ET (the first hour is read from 10:31)",
        "first_hour_move":  (f"(10:30 1m close - 09:30 1m open) / 09:30 open: >= +{config.PARK_MOVE_PCT:.2f}% calls, "
                             f"<= -{config.PARK_MOVE_PCT:.2f}% puts"),
        "gap_filter":       (f"gap = 09:30 open - prior close, W = the {_hm(config.PARK_GAP_W_ET[0])}-"
                             f"{_hm(config.PARK_GAP_W_ET[1])} 1m high - low: |gap| >= {config.PARK_GAP_W_FRAC:.2f} W "
                             f"refuses puts on a gap up and calls on a gap down; a smaller gap refuses nothing"),
        "partner_agrees":   (f"the partner (SPX <-> QQQ; any other symbol: {config.PARK_PAIR_SYMBOL}) moved >= "
                             f"{config.PARK_MOVE_PCT:.2f}% the same way in its own first hour, from this box's store; no "
                             f"partner bars = no PARK (never guessed)"),
        "rest_break":       (f"from the {_hm(config.PARK_TRIGGER_FROM_ET)} bar: >= {config.PARK_REST_BARS} consecutive 1m "
                             f"closes NOT at a new high since 10:30 (a put: low), then a close at one; the trigger bar "
                             f"starts by {_hm(config.PARK_TRIGGER_LAST_ET)}"),
        "not_late":         (f"the order goes on the minute after the trigger bar closes; more than "
                             f"{int(config.PARK_LATE_S)} s after that close = skipped"),
        "contract":         (f"ATM, today's expiry, two-sided (QQQ / equities: the strike nearest the trigger close "
                             f"rounded to the dollar, ask {config.PARK_PRICE_BAND[0]:.2f}-{config.PARK_PRICE_BAND[1]:.2f}, "
                             f"round(OT_RISK_USD / (ask x 100)) contracts, at least 1; "
                             f"{'/'.join(config.PARK_ONE_CONTRACT)}: the nearest listed strike, exactly 1 contract, no band)"),
    }

    # Live state re-read on the firing tick: none. Every bar above is a CLOSED 1m bar of the store; the strategy still
    # confirms the quote is two-sided at fire time.
    PERSISTENT = ()

    PLAN_CHECKS = tuple(CONDITIONS) + (
        "move_pct", "gap", "open_0930", "close_1030", "prior_close", "gap_w", "gap_w_bars",
        "partner_move_pct", "trigger_bar", "trigger_close", "late_s", "rest_high", "rest_low",
        "strike", "ask", "bid", "delta", "contracts",
        "park_rules",                          # r245: the rule-set tag, its note "park_rules=CONT" on every row
    )

    def __init__(self):
        # the import stays deferred: park_plan imports this module back (as breakout.py / breakout_plan.py).
        from strategy.park_plan import ParkPlan
        self._plan = ParkPlan()

    def prepare(self, **kw):
        """The plan runs. This file never searches."""
        return self._plan.prepare(spec=self, **kw)

    def generate_signal(self, **kw):
        """CONFIRM the plan's trigger on this tick, then fire it. Picks nothing. (r155: no log mode; an off box never
        asks this.)"""
        prep = self.prepare(**kw)
        if prep is None:
            return None
        if not getattr(prep, "ready", False):
            return prep.tick.already()
        c = prep.contract
        bid, ask = getattr(c, "bid", None), getattr(c, "ask", None)
        if not (bid is not None and ask is not None and float(ask) >= float(bid) > 0):
            return prep.tick.hold("trigger incomplete — the contract's quote is not two-sided on this tick")
        return prep.emit(self.name)
