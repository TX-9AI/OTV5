"""
strategy/plan_state.py  v5.16
v5.16  2026-12-30  OTV5 r246 (FADE.3) — NEW row FADE ("", FLAG, HOUR): the 15:45 trend fade's state is its box flag `fade`
      (utils/box_flags v5.7, default off): paper_only -> ACTIVE (asked; the router walls it), off / unset / bad ->
      DORMANT (never asked, writes nothing). Only deploy/box_flags/SPX says paper_only. Every other row unchanged.
v5.15  2026-12-17  OTV5 r207 (BOXF.9) — A SWITCHED PLAN WITH A LANE KEY: RunawayContinuation keeps its OT_RUNAWAY switch
      (active / log / off, unset = active) and gains utils/box_flags' `runaway` lane (default on). state() reads the lane
      FIRST: off (or a bad / unreadable flag, fail closed) is DORMANT, named on the [plans] line as a flagged plan's;
      on or paper_only hands the answer to the switch exactly as before (paper_only is asked; the router walls it).
v5.14  2026-11-26  OTV5 r161 (LANE.1) — A FLAGGED PLAN IS ACTIVE ON `on` AND ON `paper_only`: plan_state answers only
      "is this plan asked" (ACTIVE / DORMANT); WHICH LANE its order takes (the box's account or the paper wall) is
      execution/order_router's, never this module's. off, a bad value or an unreadable flag still read DORMANT.
v5.13  2026-11-24  OTV5 r155 (BOXF.2, M4) — PARK'S STATE COMES FROM ITS BOX FLAG, IN ONE PLACE. The operator, 2026-11-24:
      "Yes" (the design's M4: PARK switchable OFF per box before the C5 equity boxes go live with Runaway only). PARK's
      row is ("", FLAG, HOUR): the default lives in utils/box_flags.SCHEMA (`park`, default on) and nowhere here, and
      state("PARK") is ACTIVE when the box's effective `park` is on, DORMANT otherwise (never asked, writes nothing; the
      [plans] line names "PARK dormant: box flag park=off"). The PARK special case that read config.PARK_MODE is deleted
      with PARK_MODE itself, and main._attempt_park's own `PARK_MODE == "off"` return is gone (it asks this module), so
      the switch is decided once. OT_PARK is no longer read (a unit line is named IGNORED on the [flags] start line).
      PARK has no LOG state any more (the flag values are on / off; the operator's rule is fix, not log-only). Fails
      CLOSED like every flagged plan: an unreadable flag reads DORMANT. An open PARK row is still managed to its exit (a
      /manage plan is ACTIVE, the exit engine reads no plan state). Every other row unchanged.
v5.12  2026-11-23  OTV5 r153 (TRIM.2) — THE HUNT AND OGAP ARE RETIRED: DORMANT, WITH NO SWITCH, ON EVERY BOX. The operator,
      2026-11-23: "The hunt & OGAP are trash. Retire them both after this session today. And include them in the coming
      purge. I think we're going to stick with the runaway & park going forward". Breakout's r110 pattern: LiquidityHunt's
      row is ("", DORMANT, HOUR) and OT_HUNT is no longer read (a box env that still sets it is ignored, as OT_BREAKOUT
      is); OGAP's row is ("", DORMANT, HOUR) - its FLAG default is gone with the `ogap` key (utils/box_flags v5.2 SCHEMA
      is empty again), so no box file and no env value can turn either back on. Never asked (main._safe_strategy),
      writes nothing (strategy/plan); an OPEN Hunt / OGAP row is still managed to its exit (a /manage plan is ACTIVE,
      the exit engine reads no plan state). RETIRED names them on the [plans] start line. Their code stays for the
      purge (BACKLOG TRIM.2 holds the map). The FLAG mechanism stays for the next schema key. Every other row unchanged.
v5.11  2026-11-22  OTV5 r150 (OGAP.5) — THE LIVE-BOX DORMANT RULE GOES: OGAP's state is its box flag on every box, cash or
      paper (on -> ACTIVE, anything else -> DORMANT, fails closed). On a LIVE box an ACTIVE OGAP books on the walled
      paper book (execution/paper_wall: paper_trade = 1 at the mark, zero broker calls), so there is nothing to sit out.
      The operator, 2026-11-22: "I want it paper trading even on the cash boxes. It's under evaluation. Why the fuck would
      I want to stop evaluating it?" Every other row unchanged.
v5.10  2026-11-22  OTV5 r149 (OGAP.4) — OGAP'S STATE COMES FROM ITS BOX FLAG, AND OGAP SITS OUT ON A LIVE BOX. The operator,
      2026-11-22: "I honestly want it paper Trading on all of them" and, on interaction, "No trade set up should block or
      impede any of its cousins. Each one fires and manages on its own merits." Its TABLE row's default is FLAG: the
      default lives in utils/box_flags.SCHEMA (`ogap`, default on) and nowhere here, so there is no second copy;
      state("OGAP") is ACTIVE when the box's effective `ogap` is on and DORMANT when off. ON A LIVE BOX
      (config.PAPER_TRADING False; 2026-12-04 is QQQ live for one session) it is DORMANT whatever the flag says: never
      asked, writes nothing, and the [plans] line names why (the before-cash audit 2026-11-22 F2). That rule is
      replaced later by the flag value paper_only (delivery P, after 2026-12-04). Fails CLOSED: an error reading the
      flag or the paper/live mode reads DORMANT for a flagged plan (never ACTIVE by accident). Every other row unchanged.
v5.9  2026-11-14  OTV5 (OGAP.1) — the OGAP row: ACTIVE, an hour plan, no switch key (no study toggle; OGAP_SYMBOLS keeps it to QQQ).
v5.8  2026-11-14  OTV5 r110 (WS.3 TRIM) — BREAKOUT IS DORMANT, WITH NO SWITCH: its row is ("", DORMANT, HOUR), like the condor's, so it is never asked, writes nothing, and no env value turns it back on (OT_BREAKOUT is no longer read). Its code stays for a revisit. The operator, 2026-11-14: "Concur" (WS.3: the fitted gates failed blind; window EV -$11.73/trade [-59.33, +41.68], n=120).
v5.7  2026-11-09  OTV5 r103 (RETIRE.5 step 2) — the GEXPinButterfly row, its OT_GEX_BUTTERFLY read and the _FLAG table (the fly was its last entry) with its config-flag branch go with the GEX pin butterfly. The live rows read exactly as before. The operator, 2026-11-08: "I concur on both, in that order".
v5.6  2026-11-08  OTV5 r97 (RETIRE.5) — GEXPinButterfly defaults DORMANT and a flag-read plan whose default is DORMANT has no LOG state: with config.GEX_BUTTERFLY_ENABLED False (code) it is DORMANT whatever OT_GEX_BUTTERFLY says, so the cut fly is never asked and writes nothing. The operator, 2026-11-08: "I concur on both, in that order" (cut from 11-09; code removed after that close).
v5.5  2026-11-08  OTV5 r88 (RETIRE.3) — the TrendCreditSpread row, its OT_TCS_ACTIVE read and its _FLAG entry go with the TCS. The operator, 2026-11-08: "Delete" (the TCS shadow, which never fired: its own gates declined every candidate 11-02..11-06).
v5.4  2026-11-08  OTV5 r76 (RETIRE.1) — the removed trades leave the table (ATPButterfly, VOLT, ORBStrategy, OpeningRangeCreditSpread, SweepCreditSpread), with their switches (OT_ATP_BUTTERFLY, OT_VOLT, OT_ORB_TRADE, OT_ORCS, OT_SWEEP_CS), their _FLAG entries and the ORB / SweepForLeg2 aliases. The live rows are unchanged. The operator, 2026-11-07: "Running dead code and logging dead code activity is unnecessary drag. Yes, I want all of those things fixed."
v5.3  2026-10-31  OTV5 r67 (PARC.4) — PARC LEAVES THE TABLE (its row and its config.PARC_MODE
      branch): PARC is removed. The operator, 2026-10-31: "On PARC, no. It was an idea. It failed. It's done." and "Yes" to removing its code. Every other plan's
      state is unchanged. Gate tests/check_no_parc.py.
v5.2  2026-10-30  OTV5 r57 (TCS.LOG1) — TrendCreditSpread's DEFAULT IS LOG: OT_TCS_ACTIVE unset (or empty, or "log", or
      a value nobody recognises, which is named) -> log; "0" / "off" / "dormant" -> dormant; "1" (config.TREND_CREDIT_ACTIVE)
      -> active, unchanged. In LOG the TCS signal runs the real entry and books a SHADOW trade (execution/shadow_book.py),
      never an order. The operator, 2026-10-30: "Can you reactivate TCS Monday as 'log only'? But do not trade it." then
      "Make sure TCS logs everything an executable trade logs." Gate tests/check_tcs_shadow.py.
v5.1  2026-10-27  OTV5 r46 (PARC.1) — PARC joins the table: ("OT_PARC", ACTIVE, HOUR), its state read from
      config.PARC_MODE as PARK's is from PARK_MODE (trade -> active, log -> log, off -> dormant). The operator,
      2026-10-27: "Call it PARC"; "No shadow mode. We're paper. It trades tomorrow." Gate tests/check_parc.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
EVERY PLAN HAS ONE OF THREE STATES - ACTIVE, LOG ONLY, DORMANT - AND ONE GATING CATEGORY (PSTATE.1).

v1.0  2026-10-19  OTV4TEST r303 (PSTATE.1). The operator, 2026-10-19 08:34 ET: "Going forward, I want all the
      trades that are turned off to stop writing to the plan Log"; 08:43 ET: "The intent is dormant plans should
      not write to the ledger, unless we are studying them as 'log only' - I would like each plan to have 3
      states: active, dormant or log only, they can be further categorized as hour-gated or conditional gated";
      08:45 ET, on this design: "That looks right to me". ORCS is included ("1. Yes" - it reverses r249's
      "the plan keeps recording"), and CondorManagement / CreditRoll leave the [plans] line while no credit
      position is open ("2. Yes").

THE THREE STATES
  active   evaluated, written, trades - exactly as before.
  log      evaluated and written; anything it would fire is recorded LOG-ONLY and never executed (the r254
           observe mechanism: PlanTick.take() writes LOG-ONLY and opens no plan_ledger row; main.py's
           _log_only doors and the credit door in _execute_condor_leg refuse the signal).
  dormant  NOT evaluated (main._safe_strategy never calls it) and writes NOTHING: no plan_tick, plan_check,
           plan_ledger or plan_heartbeat row, and it is left off the per-minute [plans] line. One line at start
           (main.py) and data/plan_states.json name every plan's state, so the silence is explained (WA §0.5).

THE SWITCH. Each plan keeps the env key it already had; the values are active | log | off. The old spellings
keep their meaning: "1" (and "trade") = active; for a default-OFF trade anything but active/log stays dormant,
exactly as "only the literal 1" did; for a default-ON plan "0" / "off" = dormant. A value nobody recognises
leaves the plan at its DEFAULT state and is named (refused()), never silently obeyed. r149: a FLAG row's state
is its box flag (utils/box_flags; r155: PARK's `park`, on -> active, off -> dormant). The config flags (ORCS_ENABLED,
SWEEP_CS_ENABLED, TREND_CREDIT_ACTIVE, ATP_BUTTERFLY_ENABLED, GEX_BUTTERFLY_ENABLED) still decide ACTIVE, so a
checker that flips one still flips the trade; "log" is read from the same key at call time.

THE CATEGORIES (declared, read by the startup line, the board and tests/check_plan_states.py)
  hour       asked only inside its clock window (config.ENTRY_WINDOWS).
  condition  asked only while its condition holds, whatever the hour: a management plan while a position of
             its own is open; CondorManagement / CreditRoll while a credit position is open; the condor, which
             has no entry of its own.

⚠️ NOTHING HERE DECIDES A TRADE. With every switch unset the states are today's roster, so no plan that traded
yesterday is stopped and none that was off is started. Never raises: an unreadable state reads as the plan's
DEFAULT (state()), which is the shipped behaviour.
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Dict, Tuple

logger = logging.getLogger(__name__)

GATES = {}      # WA §36: this file owns no gate constant

ACTIVE, LOG, DORMANT = "active", "log", "dormant"
STATES = (ACTIVE, LOG, DORMANT)
HOUR, CONDITION = "hour", "condition"
FLAG = "flag"       # r149 (OGAP.4): a TABLE default that lives in utils/box_flags.SCHEMA, not here

# name -> (switch key shown to the operator, default state, category)
TABLE: Dict[str, Tuple[str, str, str]] = {
    "RunawayContinuation":      ("OT_RUNAWAY",        ACTIVE,  HOUR),
    "Breakout":                 ("",                  DORMANT, HOUR),        # r110 (WS.3 TRIM): off the roster
    "LiquidityHunt":            ("",                  DORMANT, HOUR),        # r153 (TRIM.2): retired, no switch
    "PARK":                     ("",                  FLAG,    HOUR),        # r155 (M4): box flag `park` (default on)
    "OGAP":                     ("",                  DORMANT, HOUR),        # r153 (TRIM.2): retired, no flag key
    "FADE":                     ("",                  FLAG,    HOUR),        # r246 (FADE.3): box flag `fade` (default off)
    "IronCondorStrategy":       ("",                  DORMANT, CONDITION),   # no entry of its own (r249)
    "CondorManagement":         ("",                  ACTIVE,  CONDITION),
    "CreditRoll":               ("",                  ACTIVE,  CONDITION),
}
# r153 (TRIM.2) — retired setups: DORMANT rows above with no switch and no flag key; the [plans] start line names them.
# Their code is kept until the purge (BACKLOG TRIM.2).
RETIRED: Dict[str, str] = {
    "LiquidityHunt": "r153 TRIM.2",
    "OGAP":          "r153 TRIM.2",
}
# dispatch labels -> the plan they write under (strategy/plan.DISPATCH_ALIAS, kept in step)
ALIAS = {"CondorPlan": "IronCondorStrategy", "CondorLeg": "IronCondorStrategy"}

_ON = ("1", "active", "trade", "on")
_OFF = ("0", "off", "dormant")

_REFUSED: Dict[str, str] = {}
_WHY: Dict[str, str] = {}           # r149: why a flagged plan is DORMANT this process (the [plans] line names it)


def _flag_key(name: str) -> str:
    """The box flag key that decides plan `name` ("" when none). Read from utils/box_flags.SCHEMA (the one roster)."""
    from utils import box_flags as _bf
    for k, row in _bf.SCHEMA.items():
        if row.setup == name:
            return k
    return ""


def _flagged_state(name: str) -> str:
    """r149 — a FLAG row's state: the box flag (on -> ACTIVE, anything else -> DORMANT), on every box. r150 (OGAP.5): no
    live-box rule here; a live box books OGAP on execution/paper_wall. Fails CLOSED: any error -> DORMANT."""
    try:
        from utils import box_flags as _bf
        key = _flag_key(name)
        v = _bf.value(key) if key else ""
        if v in (_bf.ON, getattr(_bf, "PAPER_ONLY", _bf.ON)):    # r161 (LANE.1): paper_only is asked; the router walls it
            _WHY.pop(name, None)
            return ACTIVE
        _WHY[name] = "box flag %s=%s" % (key or "?", v or "unset")
        return DORMANT
    except Exception as exc:                                    # noqa: BLE001
        _WHY[name] = "flag unreadable (%s): fails closed" % type(exc).__name__
        return DORMANT


def _raw(key: str) -> str:
    """The switch's value as set, read NOW. Each key is read by a literal call so tests/gen_env_doc.py
    documents it where it is read."""
    if key == "OT_RUNAWAY":                                     # r153 (TRIM.2): OT_HUNT is no longer read
        v = os.environ.get("OT_RUNAWAY", "")
    else:
        v = ""
    return str(v or "").strip().lower()


def base(name: str) -> str:
    """'Breakout/manage' -> 'Breakout/manage' (a management plan is its own row); aliases resolve."""
    n = str(name or "")
    return ALIAS.get(n, n)


def known(name: str) -> bool:
    return base(name) in TABLE or base(name).endswith("/manage")


def category(name: str) -> str:
    n = base(name)
    if n.endswith("/manage"):
        return CONDITION
    return TABLE.get(n, ("", ACTIVE, HOUR))[2]


def default(name: str) -> str:
    n = base(name)
    d = TABLE.get(n, ("", ACTIVE, HOUR))[1]
    if d == FLAG:                                               # r149: the schema's default, never a copy here
        try:
            from utils import box_flags as _bf
            row = _bf.SCHEMA.get(_flag_key(n))
            return ACTIVE if row is not None and row.default == _bf.ON else DORMANT
        except Exception:                                       # noqa: BLE001
            return DORMANT
    return d


def switch(name: str) -> str:
    return TABLE.get(base(name), ("", ACTIVE, HOUR))[0]


def state(name: str) -> str:
    """active | log | dormant for `name`, read now. Unknown names and management plans are ACTIVE (they have
    no switch; a management plan is condition-gated, never switched). Never raises: an error reads DEFAULT."""
    n = base(name)
    try:
        if n.endswith("/manage") or n not in TABLE:
            return ACTIVE
        key, dflt, _cat = TABLE[n]
        if dflt == FLAG:                                        # r149 (OGAP.4): the box flag decides
            return _flagged_state(n)
        if _flag_key(n) and _flagged_state(n) == DORMANT:       # r207 (BOXF.9): a switched plan with a lane key
            return DORMANT                                      # (Runaway's `runaway`): off is dormant, then its switch
        if not key:
            return dflt
        raw = _raw(key)
        if raw == "log":
            return LOG
        if raw in _ON or (dflt == ACTIVE and raw == ""):
            return ACTIVE
        if raw in _OFF or raw == "":
            return DORMANT
        _note(n, key, raw)
        return dflt
    except Exception:                                           # noqa: BLE001
        if TABLE.get(n, ("", ACTIVE, HOUR))[1] == FLAG:
            return DORMANT                                      # r149: a flagged plan fails closed
        return default(n)


def _note(name: str, key: str, raw: str) -> None:
    if name not in _REFUSED:
        _REFUSED[name] = f"{key}={raw!r}"
        logger.warning("[plans] %s=%r is not active / log / off - %s stays %s (its default)",
                       key, raw, name, default(name))


def refused() -> Dict[str, str]:
    """Switch values that were not understood this process (name -> 'KEY=value')."""
    return dict(_REFUSED)


def is_dormant(name: str) -> bool:
    return state(name) == DORMANT


def is_log(name: str) -> bool:
    return state(name) == LOG


def summary(names=None) -> str:
    """One line for the log: every plan's state and category, grouped."""
    rows = sorted(set(TABLE) | set(names or ()))
    groups = {ACTIVE: [], LOG: [], DORMANT: []}
    for n in rows:
        groups[state(n)].append(f"{n}({category(n)})")
    out = " · ".join(f"{s}: {', '.join(groups[s]) or '-'}" for s in STATES)
    bad = refused()
    if bad:
        out += " · REFUSED: " + ", ".join(bad.values())
    ret = [n for n in rows if n in RETIRED and state(n) == DORMANT]
    if ret:                                                     # r153 (TRIM.2): the retired setups, named
        out += " · retired (dormant, no switch): " + ", ".join("%s (%s)" % (n, RETIRED[n]) for n in ret)
    why = {n: w for n, w in _WHY.items() if n in rows and state(n) == DORMANT}
    if why:                                                     # r149: why a flagged plan is dormant
        out += " · " + ", ".join("%s dormant: %s" % (n, w) for n, w in sorted(why.items()))
    return out


def write_states_file(path: str = "", names=None) -> bool:
    """data/plan_states.json - what the devtools plans panel reads (it cannot see the unit's environment).
    Never raises; False when it could not be written (and says so)."""
    try:
        if not path:
            path = os.environ.get("OT_PLAN_STATES_FILE", "") or os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "plan_states.json")
        rows = sorted(set(TABLE) | set(names or ()))
        doc = {"written_epoch": time.time(), "pid": os.getpid(),
               "plans": {n: {"state": state(n), "category": category(n), "switch": switch(n)} for n in rows},
               "refused": refused()}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(doc, fh, indent=1, sort_keys=True)
        os.replace(tmp, path)
        return True
    except Exception as exc:                                    # noqa: BLE001
        logger.warning("[plans] plan_states.json not written (%s: %s) - the plans panel will not know which "
                       "plans are dormant", type(exc).__name__, exc)
        return False


def read_states_file(path: str = "") -> dict:
    """The bot's last published states ({} when absent or unreadable)."""
    try:
        if not path:
            path = os.environ.get("OT_PLAN_STATES_FILE", "") or os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "plan_states.json")
        with open(path) as fh:
            return json.load(fh)
    except Exception:                                           # noqa: BLE001
        return {}
