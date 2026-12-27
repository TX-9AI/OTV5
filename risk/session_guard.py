"""
risk/session_guard.py  v5.5
v5.5  2026-12-26  OTV5 r227 (HALF.2; study L-123; the operator 2026-12-26 "yes") — ON A 13:00 HALF DAY can_enter NO LONGER REFUSES THE WHOLE PASS: time_utils.HALF_DAY_ENTRY_SETUPS (RunawayContinuation) may open under their normal rules, so the dispatch runs; every other setup is refused one by one with HALF_DAY_REASON (main._safe_strategy asks time_utils.no_entries_today(now, name)), and the order choke points refuse them too. The "[half-day]" INFO line (once per date) says which setups open and that every position is flattened at 12:00 ET. HALF_DAY_REASON's text names the per-setup rule. Full days unchanged. If HALF_DAY_ENTRY_SETUPS were empty the r145 refusal would stand as before.
v5.4  2026-11-22  OTV5 r145 (HALF.1) — ON A 13:00 HALF DAY can_enter REFUSES, AS ON A BANK HOLIDAY. The operator, 2026-11-22: "given our trading system, I don't think we should trade on half days"; ruling: "Yes, just treat them as bank holidays. No trading." The first gate asks time_utils.no_entries_today() (the same predicate entries_open() asks at the order choke points) and refuses with one fixed reason, HALF_DAY_REASON (no clock in it, r73), in a trading pass and a rehearsal alike, so main.attempt_new_entry asks no setup all session (one plan row per strategy, edge-triggered, gate entry_blocked) and no setup picks a contract. The first refusal of each date logs one INFO line, "[half-day] <date> is a 13:00 early close: NO ENTRIES TODAY ...", for the daily review. Full days: the gate is never reached past its test; every other gate, reason and the rehearsal are unchanged. Gate tests/check_no_half_day_entries.py.
v5.3  2026-11-21  OTV5 r140 (MACRO.2) — THE VIX CRISIS GATE IS DELETED, the second copy of the gate the operator removed on 2026-09-17 ("VIX crisis — get rid of it. That is major opportunity."; restated 2026-11-21: "VIX 'CRISIS' is something that I view as an opportunity not as something we sit out."). can_enter refused every new entry while MacroSnapshot.new_entries_allowed was False (VIX >= 30): on Friday 2026-11-20 from 12:17 ET, VIX 39.53, it blocked every entry on all 14 boxes. The branch goes (and the field with it, macro_data v5.4); the RTH, 09:35 floor and hard-close gates and the rehearsal are unchanged. can_enter keeps its macro parameter, accepted and unused, so no caller breaks. Gate tests/check_no_vix_gate.py.
v5.2  2026-11-14  OTV5 r119 (HYG §5.5, HYG.24) — must_close_all, seconds_to_open and log_session_state go (uncalled), and the seconds_until_rth_open import only seconds_to_open used. can_enter is unchanged. No caller anywhere (OTV5 code, tests, tools, docs, dtp: token scan + grep on r118). Nothing else changes; the module's behaviour is identical.
v5.1  2026-11-09  OTV5 r103 (RETIRE.5 step 2) — config.BUTTERFLY_ENTRY_CUTOFF_ET and _BUTTERFLY_CUTOFF go with the GEX pin butterfly: they gated nothing since r209. can_enter keeps its is_butterfly parameter, accepted and unused, so no caller breaks. The operator, 2026-11-08: "I concur on both, in that order".
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.4  2026-10-03  OTV4TEST r209 (EXIT.4) — THE BUTTERFLY CUTOFF BRANCH IS DELETED. It could never run (no caller has ever
      passed is_butterfly=True) and its 14:00 contradicted the butterflies' own 12:00-15:00 window in
      config.ENTRY_WINDOWS, which is what actually bounds them. The parameter stays, accepted and unused, so
      no caller breaks; config.BUTTERFLY_ENTRY_CUTOFF_ET and _BUTTERFLY_CUTOFF stay defined (check_one_window_table pins
      both) and gate nothing.
      The header text below that describes a butterfly cutoff is history.
v4.3  2026-09-21  OTV4TEST r73 — NO CLOCK IN A REFUSAL REASON. Two strings
      here ended with `fmt_et_short()`, which made every tick a DIFFERENT
      reason and silently defeated r41's edge-triggered INACTIVE row. Measured:
      327 distinct INACTIVE reasons all-time, 306 of them (94%) clock-variants
      of ONE message; strip the clock and 327 collapse to 22. The row already
      carries `ts_epoch` — the clock was a duplicate of the column the reader
      sorts by, bought at the cost of the rule it broke.
      ⚠️ THE LOG lines below keep their clock; only the REASONS lost it.
v4.2  2026-08-24  r102: can_enter(rehearsal=True) evaluates every gate instead
      of short-circuiting at RTH, so the outside-RTH dispatch pass reaches the
      strategies. The verdict stays honest — outside RTH a pass is reported as
      "rehearsal", never as permission, and placement is refused at the order
      choke points, not here.

v4.1  2026-08-21  r60: the unauthorized global 14:00 entry cutoff deleted;
      butterfly keeps its own reviewed cutoff. See the doctrine at the site.
RTH gating and session boundaries.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

risk/session_guard.py — Session boundary enforcement.
DOC SYNC (no logic change). The header claimed a 3:00 PM ET
        butterfly cutoff. That was never reachable (main.py never passes
        is_butterfly=True) and 14:00 is the intended rule; config v3.1 sets
        BUTTERFLY_ENTRY_CUTOFF_ET = (14, 0) to match live behaviour.
ORB-formation lockout: no entries until the 9:30–9:35 ET
        opening-range candle has CLOSED (is_orb_complete → time >= 9:35:00).
        Universal floor across ALL strategies that guarantees nothing fires
        during the opening candle (9:30:00–9:34:59). Closes the sweep-reversal
        hole specifically: the sweep's ORB-break gate returns True while the
        range is still unestablished — i.e. exactly this window — so without
        this floor a sweep could pass can_enter() and fire pre-9:35. The gate
        is a FLOOR, not a delay: it opens the instant the range candle closes
        (9:35:00 sharp), so a break registered on/after that close is
        unaffected and every strategy that hinges on the opening-range candle
        still fires on time.
v1.0 — original release
use BUTTERFLY_ENTRY_CUTOFF_ET from config (15:00)
        instead of hardcoded 15:30
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
Entry gates (evaluated in order; first failing gate blocks):
  - RTH — 9:30–16:00 ET, weekdays
  - ORB-formation lockout — no entries before 9:35 ET (opening range must close)
  - Hard close — no new entries at/after 15:45 ET
  - Entry cutoff — 2:00 PM ET for ALL strategies (butterfly included, v3.1:
    BUTTERFLY_ENTRY_CUTOFF_ET is now 14:00). Post-14:00 tape turns erratic on
    dealer hedging. NOTE: main.py calls can_enter() without is_butterfly=True,
    so that branch is inert; it is retained only as a future hook.
  - (no macro gate: the VIX-crisis lockout is deleted, r140 MACRO.2 — the operator's
    ruling 2026-09-17, restated 2026-11-21; a high VIX is an opportunity, not a sit-out)
"""

import logging
from typing import Optional

from utils.time_utils import (
    is_rth, is_orb_complete, is_hard_close_time,
    now_et, fmt_et_short, no_entries_today
)
from utils import time_utils as _tu      # r145: the module's clock, the one is_rth reads (and a check pins)
from data.macro_data import MacroSnapshot

logger = logging.getLogger(__name__)

# r145 (HALF.1) — the refusal on a 13:00 half day. Fixed text, no clock (r73), so the
# edge-triggered plan row says it once per strategy.
HALF_DAY_REASON = ("half day (13:00 ET close) — this setup opens nothing today (r145; r227: only RunawayContinuation "
                   "opens on a half day, everything flattens at 12:00 ET)")
_half_day_said: set = set()     # the dates whose one [half-day] line has been logged


def _say_half_day_once(d) -> None:
    """The one INFO line per half-day date (not per tick)."""
    key = d.isoformat()
    if key in _half_day_said:
        return
    _half_day_said.add(key)
    from utils.time_utils import HALF_DAY_ENTRY_SETUPS as _HDS, HALF_DAY_FLATTEN as _HDF
    logger.info("[half-day] %s is a 13:00 early close: ONLY %s may open (its normal rules and window); every other "
                "setup opens nothing (r145 HALF.1 / r227 HALF.2, study L-123), and EVERY open position is flattened "
                "at %s ET. The bot runs and records market data.", key, ", ".join(_HDS) or "no setup",
                _HDF.strftime("%H:%M:%S"))



class SessionGuard:
    """
    Gate keeper for all session-level rules.
    Called at the start of each attempt_new_entry() loop.
    """

    def can_enter(self, macro: Optional[MacroSnapshot] = None,
                  is_butterfly: bool = False,
                  rehearsal: bool = False) -> tuple:
        """
        Check all pre-entry gates.

        Args:
            macro:        accepted and unused (r140 MACRO.2: no gate reads the macro snapshot)
            is_butterfly: accepted and unused (r209; the cutoff it named is removed, r103)
            rehearsal:    r102 — evaluate EVERY gate instead of stopping at the
                          RTH one, for the outside-RTH dispatch pass. The verdict
                          is still honest: a rehearsal that would be blocked
                          reports blocked, and the RTH refusal is reported LAST
                          so the caller learns what else would have stopped it.

        Returns:
            (allowed: bool, reason: str)
        """
        # ── RTH gate ──────────────────────────────────────────────────────────
        # 🔴 r102 — THIS LINE ENDED THE REHEARSAL ONE CALL SHORT OF ANYTHING
        # WORTH REHEARSING. r101 ran the dispatch outside RTH so a never-called
        # path would surface at 07:40 instead of 09:30:01; the pass reached
        # here, took the short-circuit, and returned at DEBUG. Measured on all
        # 15 boxes 2026-08-24 16:53: decided=0 chain=0 — the pass was running
        # and proving nothing.
        # ⚠️ THE SHORT-CIRCUIT IS RIGHT FOR TRADING AND WRONG FOR REHEARSING.
        # Under `rehearsal` the remaining gates are evaluated and reported; the
        # RTH refusal is appended rather than substituted, so nothing reads a
        # rehearsal as permission. ORDER PLACEMENT IS NOT GATED HERE AT ALL —
        # it is refused at the two order choke points, which check is_rth()
        # themselves. A gate that says "no" is not what stops a fill; the
        # choke point is.
        # ⚠️ ONLY THE CLOCK GATES ARE DEFERRED. A rehearsal exists precisely
        # because the session is not running, so "outside RTH" and "past the
        # hard close" are the two refusals it cannot honour and still test
        # anything. They are COLLECTED and reported, never dropped. Every other
        # gate below stays terminal — the 09:35 floor refuses a rehearsal
        # exactly as it refuses a trading pass, because that is the answer we
        # want tested. (The butterfly cutoff went at r209, the VIX crisis gate
        # at r140.)
        # 🔴 r73 — NO CLOCK IN A REFUSAL REASON. These two strings used to end
        # with `fmt_et_short()`, and that ONE REDUNDANT DETAIL produced the
        # operator's "20,000 rows of inactive".
        # r41 made the INACTIVE row EDGE-TRIGGERED, latched on
        # (trading-day, verdict, reason, gate) — his ruling 2026-09-18:
        # *"Because we know a plan is inactive outside its window, I don't need
        # 10k rows explaining why. I just need 1, so I'm aware it at least
        # KNOWS."* A clock inside the reason makes every tick a DIFFERENT
        # reason, so the latch re-announces on every pass and the rule is
        # defeated without ever failing.
        # MEASURED on the live store: 327 distinct INACTIVE reasons all-time,
        # 306 of them (94%) clock-variants of THIS ONE MESSAGE; strip the clock
        # and 327 collapse to 22. On 2026-09-21 that was 65 rows per strategy
        # before 09:35, x9 strategies, every session.
        # ⚠️ THE ROW ALREADY CARRIES `ts_epoch`. The clock in the text was never
        # information — it was a duplicate of the column the reader sorts by,
        # bought at the cost of the rule it silently broke.
        # ⚠️ AND THE FIX IS THE PATTERN, NOT THE STRING (§20): check_inactive_once
        # refuses ANY refusal reason carrying a clock, so the next one cannot
        # reintroduce this by writing a different message.
        # ── r145 (HALF.1) — A 13:00 HALF DAY IS A BANK HOLIDAY FOR TRADING ────
        # The operator, 2026-11-22: "Yes, just treat them as bank holidays. No
        # trading." Terminal in a trading pass AND a rehearsal: nothing opens
        # today, so nothing rehearses opening. The order choke points refuse on
        # the same predicate (entries_open), so this gate only saves the
        # dispatch: no setup is asked, no contract is picked. Full days: False.
        # r227 (HALF.2): only time_utils.HALF_DAY_ENTRY_SETUPS (Runaway) open on a half day - the pass runs and every
        # other setup is refused by name (main._safe_strategy, HALF_DAY_REASON) and at the order choke points.
        _n = _tu.now_et()
        if no_entries_today(_n):
            _say_half_day_once(_n.date())
            if not _tu.HALF_DAY_ENTRY_SETUPS:
                return False, HALF_DAY_REASON

        _noted: list = []
        if not is_rth():
            if not rehearsal:
                return False, "outside RTH"
            _noted.append("outside RTH")

        # ── ORB-formation lockout ─────────────────────────────────────────────
        # No entries until the 9:30–9:35 ET opening-range candle has CLOSED.
        # This is the universal floor for EVERY strategy: the ORB itself cannot
        # fire pre-9:35 (no established range), but the sweep reversal otherwise
        # could — its ORB-break gate (_sweep_broke_orb) returns True while the
        # range is unestablished, i.e. exactly this window. is_orb_complete() is
        # True at >= 9:35:00, so this OPENS the gate the instant the opening
        # candle closes and never delays a break registered on/after that close.
        if not is_orb_complete():
            return False, "opening range still forming (<9:35 ET) — no entries"

        # ── Hard close ────────────────────────────────────────────────────────
        if is_hard_close_time():
            if not rehearsal:
                return False, "past 15:45 ET hard close — no new entries"
            _noted.append("past the hard close")

        # ── Entry cutoff ──────────────────────────────────────────────────────
        # r60 (2026-08-21): the GLOBAL 14:00 block is DELETED — an unauthorized
        # v3 hardcode (full provenance in config.py) that silently vetoed every
        # strategy's afternoon, logged only at DEBUG, and helped produce the
        # 15-box zero-trade session of 2026-08-21. Each structure's own
        # operator-set window bounds entries now, as designed. The butterfly's
        # cutoff below is ITS OWN reviewed constant and stays.
        # r209: the butterfly cutoff that stood here could never run and is deleted;
        # config.ENTRY_WINDOWS (12:00-15:00) bounds the butterflies.

        # ── No macro gate ─────────────────────────────────────────────────────
        # ⚠️ THE VIX CRISIS GATE IS GONE, and that is a ruling, not an omission
        # (r140 MACRO.2; the same ruling as position_manager.decide's note).
        # Operator, 2026-09-17: *"VIX crisis — get rid of it. That is major
        # opportunity."*; 2026-11-21: *"VIX 'CRISIS' is something that I view
        # as an opportunity not as something we sit out."* This copy survived
        # the admission rewrite and on 2026-11-20 (VIX 39.53 from 12:17 ET)
        # refused every entry on all 14 boxes. The VIX band is recorded
        # (macro_data, vix_band, vix_at_entry); nothing refuses an entry on it.
        # tests/check_no_vix_gate.py keeps it out.

        # r102 — every substantive gate passed. If any CLOCK gate was deferred,
        # this is a REHEARSAL PASS and never a permission: the reason names each
        # deferral so neither a caller nor a log reader can mistake the two.
        if _noted:
            return True, ("rehearsal (%s — %s)"
                          % (", ".join(_noted), fmt_et_short()))

        return True, ""


_session_guard: Optional[SessionGuard] = None


def get_session_guard() -> SessionGuard:
    global _session_guard
    if _session_guard is None:
        _session_guard = SessionGuard()
    return _session_guard
