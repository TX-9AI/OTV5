#!/usr/bin/env python3
"""
tests/check_plan_states.py  v5.17
v5.17  2026-12-30  OTV5 r246 (FADE.3) — RE-POINTED, NOTHING DROPPED: plan_state gains the FLAG row FADE (box flag `fade`,
      default off), so S1's ruled roster on the default (QQQ) box names FADE dormant. Every other assertion unchanged.
v5.16  2026-11-25  OTV5 r160 (BOXF.5) — DEFAULT BOX FLAGS: deploy/box_flags/QQQ reads `park = off` (the
      operator 2026-11-25: QQQ is a cash box from Mon 2026-11-30, Runaway only), so this run pins utils/box_flags._EFFECTIVE
      to a missing file (DEFAULTS) at import and in every fresh() interpreter, as check_park_flag does: the fixture never
      reads the real deploy/box_flags/<SYM>. What each check pins is unchanged.
v5.15  2026-11-24  OTV5 r155 (BOXF.2, M4) — RE-POINTED (WA 38.4): PARK's state is its box flag `park` (utils/box_flags,
      default on) and OT_PARK is no longer read, so S3's two OT_PARK cases ("off", "log") read active: no env value moves
      PARK (the flag file's cases are gated in tests/check_park_flag.py P3 and tests/check_box_flags.py F7). What each
      check pins is unchanged.
v5.14  2026-11-23  OTV5 r153 (TRIM.2) — RE-POINTED (WA 38.4): the Hunt and OGAP are RETIRED (DORMANT, no switch), so S1's
      ruled roster moves both to dormant; S3's OT_HUNT cases read dormant for "true", "1", "active" and "off" (no env
      turns it back on, as OT_BREAKOUT at r110) and the unknown value is named on OT_RUNAWAY ("true" keeps it active);
      D1/D2/D5's active exemplar is PARK (was the Hunt) and D10's /manage plan is PARK/manage. What each check pins is
      unchanged.
v5.13  2026-11-15  OTV5 r123 (HYG.27) — OT_RESTING_DB leaves the scratch env (r118 deleted execution/resting_orders.py, its only reader).
v5.12  2026-11-14  OTV5 (OGAP.1) — S1's ruled-active list gains OGAP (ACTIVE, no switch key). Every other check unchanged.
v5.11  2026-11-14  OTV5 r110 (WS.3 TRIM) — RE-POINTED (WA 38.4): Breakout is DORMANT with no switch, so S1's ruled roster moves it to dormant, S3's three OT_BREAKOUT cases read dormant for "1", "active" and "log" (no env turns it back on), and D1/D2/D5's ACTIVE exemplar is LiquidityHunt. What each check pins is unchanged.
v5.10  2026-11-09  OTV5 r103 (RETIRE.5 step 2) — RE-POINTED (WA 38.4): the GEX fly's plan_state row is removed, so S1's ruled roster drops it (and pins it absent) and S3's three OT_GEX_BUTTERFLY cases go. S2, S4+ unchanged.
v5.9  2026-11-08  OTV5 r97 (RETIRE.5) — RE-POINTED (WA section 38.4): the GEX pin butterfly is cut, so S1's ruled roster moves GEXPinButterfly to dormant and S3's two OT_GEX_BUTTERFLY cases read dormant for "0", "1" and "log" (a cut plan has no LOG state). What each check pins is unchanged. The operator, 2026-11-08: "I concur on both, in that order".
v5.8  2026-11-08  OTV5 r88 (RETIRE.3) — the TCS is removed: S1 has no LOG plan, S3 drops its two OT_TCS_ACTIVE cases, D6 pins that main._retired_reason is gone. Every other check unchanged.
v5.7  2026-11-08  OTV5 r76 (RETIRE.1) — RE-POINTED (WA section 38.4): the ORB trade, VOLT, ORCS, the ATP fly and the sweep
      are REMOVED, so S1's ruled dormant roster is the condor entry alone; S3 drops their switch cases and names an
      unknown value on OT_HUNT; D1/D2/D3/D8 use a switched-off Runaway (OT_RUNAWAY=off) as the dormant plan, D4 a LOG
      Runaway, D6 a LOG plan's vertical at the credit door and the TCS retired reason. What each check pins is
      unchanged. The operator, 2026-11-07: "Yes, I want all of those things fixed."
v5.6  2026-10-31  OTV5 r68 (CFG.5) — OT_RESTING_STOP_STATE leaves the scratch env: the resting stop and its state file are deleted
      (the operator, 2026-10-31: "Resting stop was a study. It failed. Get this the fuck out of here"). No check changed.
v5.5  2026-10-31  OTV5 r67 (PARC.4) — S1 / S3 RE-POINTED (WA section 38.4): PARC is removed, so the
      ruled roster's one LOG plan is TrendCreditSpread and S3 drops PARC's two cases; OT_PARC leaves SWITCHES. The operator, 2026-10-31: "On PARC, no. It was an idea. It failed. It's done." and "Yes" to removing its code.
      Every other state is unchanged.
v5.4  2026-10-30  OTV5 r57 (TCS.LOG1) — S1 RE-POINTED (WA section 38.4): TrendCreditSpread's default is now LOG (the operator:
      "Can you reactivate TCS Monday as 'log only'? But do not trade it."), so the ruled roster names PARC and TCS as the
      LOG plans; S3 adds OT_TCS_ACTIVE=0 -> dormant and =log -> log. Every other state is unchanged.
v5.3  2026-10-28  OTV5 r50 (PARC.3) — S1 RE-POINTED: PARC's default is now LOG (paused until a better stop; the operator:
      "Don't go live on the PARC tomorrow until we find a better stop placement."), so the ruled roster names PARC as the one LOG plan; every other state is unchanged.
v5.2  2026-10-27  OTV5 r46 (PARC.1) — S1 RE-POINTED (WA section 38.4): PARC is a new plan, ACTIVE by default (OT_PARC unset =
      1, the operator: "No shadow mode. We're paper. It trades tomorrow."), so the ruled active roster names it; S3 adds
      OT_PARC=0 -> dormant and OT_PARC=log -> log. Nothing else changed.
v5.1  2026-10-25  OTV5 r19 (VIEW.2) — D8 RE-POINTED (WA section 38.4): the plans panel now HIDES a switched-off plan
      (the operator: "Can we suppress retired or paused plans from displaying here?"), so a DORMANT plan must not appear
      in the panel at all - and so never as STALE or NOT RUNNING - and the panel says how many are hidden.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v1.1  2026-10-19  OTV4TEST r305 (GATE.3) — D8/D10 write their heartbeat rows under the symbol the plans panel READS
      (query.INSTRUMENT, which takes the live unit's OT_INSTRUMENT before the checker's), not a literal 'QQQ': on
      SPX-TEST the panel filters WHERE symbol='SPX', so D10 saw no row and went RED 12/13 (found by SPX-TEST,
      MSG-SPX-1019-06; a scratch copy with only that literal changed was GREEN 13/13). Test-only.
EVERY PLAN IS ACTIVE, LOG ONLY OR DORMANT, AND DORMANT WRITES NOTHING (PSTATE.1).

v1.0  2026-10-19  OTV4TEST r303 (PSTATE.1). The operator, 2026-10-19 08:34 ET: "Going forward, I want all the
      trades that are turned off to stop writing to the plan Log"; 08:43 ET: "The intent is dormant plans should
      not write to the ledger, unless we are studying them as 'log only' - I would like each plan to have 3
      states: active, dormant or log only, they can be further categorized as hour-gated or conditional gated";
      08:45 ET: "That looks right to me". ORCS included; CondorManagement / CreditRoll off the [plans] line while
      no credit position is open.

  S1  defaults, fresh interpreter, every switch unset: active = Runaway, Hunt, PARK (r110: Breakout dormant),
      CondorManagement, CreditRoll; log = TCS (r57); dormant = the condor entry (r76: the retired trades are removed)
  S2  every plan the bot registers (import main) has a state and a category (hour / condition)
  S3  the switch values: "1" / "active" = active, "log" = log, "true" on a default-off trade = dormant (and the
      value is named), OT_GEX_BUTTERFLY=0 dormant / =log log, OT_PARK=off dormant / =log log, OT_RUNAWAY=off /
      =log, ORCS via its config flag (a checker's flip still flips the trade)
  D1  a DORMANT plan through a whole board tick (main._plan_skip + close_tick + heartbeat + board_line) writes
      NO plan_tick row, NO plan_heartbeat row and is not on the [plans] line
  D2  a DORMANT plan is never asked: main._safe_strategy does not call it
  D3  the ledger door: PlanLedger.open_plan for the dormant ORB trade returns None and writes no row (the ORB
      rows main.run_analysis writes from the opening-range ENGINE)
  D4  LOG: take() writes LOG-ONLY, opens no plan_ledger row, and main._log_only refuses the signal
  D5  ACTIVE is unchanged: take() writes TAKE and opens the plan_ledger row
  D6  the credit door: a LOG sweep's vertical stops at the top of main._execute_condor_leg; _retired_reason lets a
      LOG sweep be asked and still refuses the default
  D7  CondorManagement is off the [plans] line with 0 legs, on it with 2
  D8  the plans panel (query.show_decisions) reads data/plan_states.json: a dormant plan's old heartbeat is listed
      as DORMANT, not STALE, and an absent one is not NOT RUNNING
  D9  CONDITION-gated silence (the operator, 09:54 ET: "Yes"): on a flat tick a /manage plan and CondorManagement
      write no row and no heartbeat (no "nothing to manage", no "dispatch gap"); CondorManagement's legs=0 HOLD is
      not written, its legs=2 row is
  D10 the panel: a /manage plan's old heartbeat reads IDLE (nothing to manage) with no open position of its
      strategy, and STALE while one is open
D1-D10 drive the real code on scratch stores and run on the previous HEAD too (where each is RED).
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas).
"""
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_plan_states_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_WAREHOUSE_STATE", "ws"), ("OT_PLAN_STATES_FILE", "plan_states.json")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
import tempfile as _r160_tf  # noqa: E402
from utils import box_flags as _r160_bf  # noqa: E402  r160 (BOXF.5): DEFAULT box flags, never this box's real file
_r160_bf._EFFECTIVE["flags"] = _r160_bf.load(os.environ.get("OT_INSTRUMENT", "QQQ"),
                                             path=os.path.join(_r160_tf.mkdtemp(), "NO_FLAGS"))
SWITCHES = ("OT_GEX_BUTTERFLY", "OT_PARK", "OT_RUNAWAY", "OT_BREAKOUT", "OT_HUNT")
for _k in SWITCHES:
    os.environ.pop(_k, None)
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []
PY = sys.executable


def check(name, ok, detail=""):
    RAN.append(name)
    print(("  PASS  " if ok else "  FAIL  ") + name + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name)


def fresh(code, env_extra=None):
    """Run `code` in a fresh interpreter with every switch unset (plus env_extra); its last stdout line, JSON."""
    env = {k: v for k, v in os.environ.items() if k not in SWITCHES}
    env.update(env_extra or {})
    pin = ("import os, tempfile\nfrom utils import box_flags as BF\n"     # r160 (BOXF.5): DEFAULT box flags
           "BF._EFFECTIVE['flags'] = BF.load('QQQ', path=os.path.join(tempfile.mkdtemp(), 'NO_FLAGS'))\n")
    p = subprocess.run([PY, "-c", "import sys; sys.path.insert(0, %r)\n%s%s" % (ROOT, pin, code)],
                       capture_output=True, text=True, env=env, cwd=ROOT, timeout=120)
    out = (p.stdout or "").strip().splitlines()
    try:
        return json.loads(out[-1]) if out else {"err": p.stderr[-400:]}
    except Exception:                                           # noqa: BLE001
        return {"err": (p.stderr or p.stdout)[-400:]}


class _Sig:
    def __init__(self, name, side="call"):
        self.strategy_name = name
        self.option_side = side
        self.direction = "long"
        self.strike = 700.0
        self.entry_premium = 1.0
        self.underlying_stop = 699.0


def rows(dc, sql, args=()):
    try:
        return dc.execute(sql, args).fetchall()
    except Exception:                                           # noqa: BLE001
        return []


def main():
    try:
        import main as M
        from strategy import plan as P
        from data.derived_store import get_derived_store
        from derived.plan_ledger import PlanLedger
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    store = get_derived_store()
    P.bind_store(store)
    P.ensure_tables(store)
    try:
        PlanLedger(store, "QQQ")
    except Exception:                                           # noqa: BLE001
        pass
    dc = store.conn

    # ── S1-S3: the states, read in fresh interpreters (config reads several switches at import) ──
    ruled_active = ["CondorManagement", "CreditRoll",
                    "PARK", "RunawayContinuation"]  # r110 (WS.3 TRIM): Breakout is dormant; r153 (TRIM.2): the Hunt and OGAP
    ruled_log = []                                         # r88 (RETIRE.3): the TCS, the last LOG plan, is removed
    ruled_dormant = ["Breakout", "FADE", "IronCondorStrategy", "LiquidityHunt", "OGAP"]   # r110: Breakout; r153: Hunt,
    #                                                                     OGAP; r246: FADE (flag `fade` default off, QQQ)
    st = fresh("import json\nfrom strategy import plan_state as S\n"
               "print(json.dumps({n: S.state(n) for n in S.TABLE}))")
    act = sorted(k for k, v in st.items() if v == "active")
    dor = sorted(k for k, v in st.items() if v == "dormant")
    lg = sorted(k for k, v in st.items() if v == "log")
    check("S1 defaults = today's roster (active / dormant as ruled; no LOG plan since r88)",
          act == ruled_active and dor == ruled_dormant and lg == ruled_log and "GEXPinButterfly" not in st, f"{st}")

    try:
        from strategy import plan_state as S
        names = sorted(P.REGISTRY)
        bad = [n for n in names if not S.known(n) or S.category(n) not in (S.HOUR, S.CONDITION)]
        check("S2 every registered plan has a state and a category", names and not bad, f"unknown {bad} of {names}")
    except Exception as exc:                                    # noqa: BLE001
        check("S2 every registered plan has a state and a category", False, f"{type(exc).__name__}: {exc}")

    probe = ("import json\nfrom strategy import plan_state as S\n"
             "print(json.dumps([S.state(%r), S.refused()]))")
    cases = [("Breakout", {"OT_BREAKOUT": "1"}, "dormant"), ("Breakout", {"OT_BREAKOUT": "active"}, "dormant"),
             ("Breakout", {"OT_BREAKOUT": "log"}, "dormant"),          # r110: no switch, no env turns it back on
             ("LiquidityHunt", {"OT_HUNT": "true"}, "dormant"),   # r153 (TRIM.2): retired, no switch
             ("LiquidityHunt", {"OT_HUNT": "1"}, "dormant"),
             ("LiquidityHunt", {"OT_HUNT": "active"}, "dormant"),
             ("LiquidityHunt", {"OT_HUNT": "off"}, "dormant"),
             ("RunawayContinuation", {"OT_RUNAWAY": "true"}, "active"),   # r153: the unknown value, named
             ("PARK", {"OT_PARK": "off"}, "active"), ("PARK", {"OT_PARK": "log"}, "active"),   # r155: not read
             ("RunawayContinuation", {"OT_RUNAWAY": "off"}, "dormant"),
             ("RunawayContinuation", {"OT_RUNAWAY": "log"}, "log")]      # r88: the TCS rows removed with it
    got = [(n, e, fresh(probe % n, e)) for n, e, _w in cases]
    miss = [(n, e, g) for (n, e, g), (_n, _e, w) in zip(got, cases) if not (isinstance(g, list) and g[0] == w)]
    true_named = next((g for n, e, g in got if e == {"OT_RUNAWAY": "true"}), None)
    check("S3 the switch values (legacy '1', active, log, off, the config flags) and an unknown value is named",
          not miss and isinstance(true_named, list) and "OT_RUNAWAY='true'" in json.dumps(true_named[1]),
          f"wrong: {miss}; 'true' -> {true_named}")

    # ── D1: a dormant (switched-off) Runaway through a whole board tick writes nothing ──
    for k in SWITCHES:
        os.environ.pop(k, None)
    DORM = "RunawayContinuation"
    os.environ["OT_RUNAWAY"] = "off"
    P.begin_tick(time.time())
    M._plan_skip(DORM, "switched off by test", gate="retired")
    P.close_tick(store, "QQQ")
    n_tick = len(rows(dc, "SELECT 1 FROM plan_tick WHERE strategy=?", (DORM,)))
    n_hb = len(rows(dc, "SELECT 1 FROM plan_heartbeat WHERE plan=?", (DORM,)))
    line = P.board_line()
    check("D1 a DORMANT plan writes no plan_tick / plan_heartbeat row and is not on the [plans] line",
          n_tick == 0 and n_hb == 0 and f"{DORM}=" not in line and "PARK=" in line,
          f"plan_tick {n_tick}, heartbeat {n_hb}, line has {DORM}={f'{DORM}=' in line}")

    # ── D2: a dormant plan is never asked ──
    called = []
    M._set_admission(None)
    M._safe_strategy(DORM, lambda: called.append(1))
    M._safe_strategy("PARK", lambda: called.append(2))     # r110: the active exemplar; r153: PARK (the Hunt retired)
    check("D2 main._safe_strategy never asks a DORMANT plan (an active one still is)",
          called == [2], f"called {called}")

    # ── D3: the ledger door ──
    led = PlanLedger(store, "QQQ")
    pid = led.open_plan(DORM, "CONFIRMED", {"price": 700.0}, direction="LONG")
    n_led = len(rows(dc, "SELECT 1 FROM plan_ledger WHERE strategy=?", (DORM,)))
    check("D3 PlanLedger.open_plan writes nothing for a DORMANT plan", pid is None and n_led == 0,
          f"pid {pid}, rows {n_led}")
    os.environ.pop("OT_RUNAWAY", None)

    # ── D4: LOG ──
    os.environ["OT_RUNAWAY"] = "log"
    P.begin_tick(time.time())
    vplan = P.REGISTRY.get(DORM) or P.Plan(DORM, ("r",))
    r4 = vplan.tick(700.0, "long").take(_Sig(DORM))
    v_rows = rows(dc, "SELECT verdict FROM plan_tick WHERE strategy=? AND verdict IN ('TAKE','LOG-ONLY')", (DORM,))
    v_led = len(rows(dc, "SELECT 1 FROM plan_ledger WHERE strategy=?", (DORM,)))
    refused = M._log_only(_Sig(DORM), {})
    check("D4 LOG: take() writes LOG-ONLY, opens no plan_ledger row, and main._log_only refuses the signal",
          r4 is not None and [v for (v,) in v_rows] == ["LOG-ONLY"] and v_led == 0 and refused,
          f"rows {v_rows}, ledger {v_led}, _log_only {refused}")

    # ── D5: ACTIVE unchanged ──
    P.begin_tick(time.time())
    bplan = P.REGISTRY.get("PARK")                         # r110: the active exemplar; r153: PARK (the Hunt retired)
    if bplan is not None:
        bplan.tick(700.0, "long").take(_Sig("PARK"))
    b_rows = rows(dc, "SELECT verdict FROM plan_tick WHERE strategy='PARK' AND verdict IN ('TAKE','LOG-ONLY')")
    b_led = len(rows(dc, "SELECT 1 FROM plan_ledger WHERE strategy='PARK'"))
    check("D5 ACTIVE: take() writes TAKE and opens the plan_ledger row; main._log_only lets it through",
          [v for (v,) in b_rows] == ["TAKE"] and b_led == 1 and not M._log_only(_Sig("PARK"), {}),
          f"rows {b_rows}, ledger {b_led}")

    # ── D6: the credit door (a LOG plan's vertical; OT_RUNAWAY=log is still set from D4) ──
    seen = []

    class _Stop(Exception):
        pass

    def _rec(*a, **k):
        seen.append(1)
        raise _Stop()
    orig = M.entries_open                                    # the first step AFTER the credit door
    M.entries_open = _rec
    try:
        st_ = M.BotState()
        st_.paper_trading = True
        try:
            M._execute_condor_leg(_Sig(DORM, "put"), st_, {})
        except _Stop:
            pass
    finally:
        M.entries_open = orig
    os.environ.pop("OT_RUNAWAY", None)
    check("D6 a LOG plan's vertical stops at the top of _execute_condor_leg (r88: the TCS and _retired_reason removed)",
          not seen and not hasattr(M, "_retired_reason"),
          f"reached the order path {bool(seen)}, _retired_reason present {hasattr(M, '_retired_reason')}")

    # ── D7: CondorManagement on the line only while it has legs ──
    cm = P.REGISTRY.get("CondorManagement") or P.Plan("CondorManagement", ("legs",), self_ledgers=True)
    P.begin_tick(time.time())
    t = cm.tick(700.0)
    t.check("legs", 0, False)
    t.hold("no credit verticals open — nothing to manage")
    off_line = "CondorManagement=" not in P.board_line()
    P.begin_tick(time.time())
    t = cm.tick(700.0)
    t.check("legs", 2, True)
    t.hold("both legs open")
    on_line = "CondorManagement=" in P.board_line()
    check("D7 CondorManagement is off the [plans] line with 0 legs and on it with 2", off_line and on_line,
          f"off with 0: {off_line}, on with 2: {on_line}")

    # ── D8: the plans panel ──
    os.environ["OT_RUNAWAY"] = "off"
    try:
        from strategy import plan_state as S
        S.write_states_file()
    except Exception:                                           # noqa: BLE001
        pass
    os.environ.pop("OT_RUNAWAY", None)
    pdb = os.path.join(_TD, "panel.db")
    pc = sqlite3.connect(pdb)
    pc.execute("CREATE TABLE plan_heartbeat (symbol TEXT, plan TEXT, ts_epoch REAL, tick_id INTEGER, state TEXT,"
               " gate TEXT, verdict TEXT, watching TEXT, PRIMARY KEY (symbol, plan))")
    now = datetime.now(ET).replace(hour=10, minute=0, second=0, microsecond=0)
    pc.execute("INSERT INTO plan_heartbeat VALUES ('QQQ','RunawayContinuation',?,1,'IDLE','enabled','DORMANT','old')",
               (now.timestamp() - 3600,))
    pc.execute("INSERT INTO plan_heartbeat VALUES ('QQQ','Breakout',?,9,'EVALUATING','','DECLINE','fresh')",
               (now.timestamp() - 5,))
    pc.commit()
    try:
        import query as Q
        _psym = Q.INSTRUMENT if Q.INSTRUMENT and Q.INSTRUMENT != "UNSET" else "QQQ"   # r305: the panel's symbol
        pc.execute("UPDATE plan_heartbeat SET symbol=?", (_psym,))
        pc.commit()
        Q.now_et = lambda: now
        buf = io.StringIO()
        with redirect_stdout(buf):
            Q.show_decisions(pc)
        out = buf.getvalue()
    except Exception as exc:                                    # noqa: BLE001
        out = f"RAISED {type(exc).__name__}: {exc}"
    volt_lines = [ln for ln in out.splitlines() if "RunawayContinuation" in ln and "/manage" not in ln]
    check("D8 a DORMANT plan is hidden from the plans panel (never STALE, never NOT RUNNING) and the hidden count is said",
          not volt_lines and "switched-off plan(s) hidden" in out,
          f"dormant plan lines: {volt_lines[:4]}")

    # ── D9: condition-gated silence ──
    mg = P.REGISTRY.get("Breakout/manage") or P.Plan("Breakout/manage", ("legs",), self_ledgers=True)
    cm2 = P.REGISTRY.get("CondorManagement") or P.Plan("CondorManagement", ("legs",), self_ledgers=True)
    dc.execute("DELETE FROM plan_tick WHERE strategy IN ('Breakout/manage','CondorManagement')")
    dc.execute("DELETE FROM plan_heartbeat WHERE plan IN ('Breakout/manage','CondorManagement')")
    store.commit()
    P.begin_tick(time.time())
    M._plan_skip_management("no open position — nothing to manage")
    P.close_tick(store, "QQQ")
    P.begin_tick(time.time())
    t = cm2.tick(700.0)
    t.check("legs", 0, False)
    t.hold("no credit verticals open — nothing to manage")
    P.close_tick(store, "QQQ")
    flat_rows = rows(dc, "SELECT strategy, verdict FROM plan_tick WHERE strategy IN ('Breakout/manage','CondorManagement')")
    flat_hb = rows(dc, "SELECT plan FROM plan_heartbeat WHERE plan IN ('Breakout/manage','CondorManagement')")
    P.begin_tick(time.time())
    t = cm2.tick(700.0)
    t.check("legs", 2, True)
    t.hold("both legs open - managing")
    live_rows = rows(dc, "SELECT verdict FROM plan_tick WHERE strategy='CondorManagement'")
    check("D9 a condition-gated plan writes nothing while its condition is absent, and writes once it holds",
          not flat_rows and not flat_hb and [v for (v,) in live_rows] == ["HOLD"],
          f"flat rows {flat_rows}, flat heartbeats {flat_hb}, with legs {live_rows}")

    # ── D10: the panel - IDLE vs STALE for a /manage plan ──
    try:
        import query as Q
        tc = sqlite3.connect(Q.DB_PATH)
        tc.execute("CREATE TABLE IF NOT EXISTS trades (trade_id TEXT PRIMARY KEY, strategy TEXT, status TEXT, "
                   "is_condor_leg INTEGER DEFAULT 0, credit_received REAL)")
        tc.commit()
        _psym = Q.INSTRUMENT if Q.INSTRUMENT and Q.INSTRUMENT != "UNSET" else "QQQ"   # r305: the panel's symbol
        pc.execute("INSERT OR REPLACE INTO plan_heartbeat VALUES (?,'PARK/manage',?,1,'IDLE','','INACTIVE','old')",
                   (_psym, now.timestamp() - 7200))
        pc.commit()

        def panel():
            b = io.StringIO()
            with redirect_stdout(b):
                Q.show_decisions(pc)
            return [ln for ln in b.getvalue().splitlines() if "PARK/manage" in ln]
        idle = panel()
        tc.execute("INSERT INTO trades (trade_id, strategy, status) VALUES ('h1', 'PARK', 'OPEN')")
        tc.commit()
        stale = panel()
        tc.execute("DELETE FROM trades WHERE trade_id='h1'")
        tc.commit()
        ok10 = (any("IDLE" in ln for ln in idle) and not any("STALE" in ln for ln in idle)
                and any("STALE" in ln for ln in stale))
    except Exception as exc:                                    # noqa: BLE001
        idle, stale, ok10 = [f"RAISED {type(exc).__name__}: {exc}"], [], False
    check("D10 a /manage plan's old heartbeat is IDLE with nothing open, STALE while its position is open",
          ok10, f"no position: {idle[:2]}; position open: {stale[:2]}")

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} of {len(RAN)} failed: {', '.join(n.split()[0] for n in FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
