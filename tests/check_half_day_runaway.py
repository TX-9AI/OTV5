#!/usr/bin/env python3
"""tests/check_half_day_runaway.py  v5.0
v5.0  2026-12-26  OTV5 r227 (HALF.2; study L-123 HALFDAY_RUNAWAY_NOON PASS; the operator 2026-12-26 "yes") — NEW. ON A 13:00 HALF
      DAY RUNAWAY IS ELIGIBLE UNDER ITS NORMAL RULES, PARK STAYS BLOCKED, AND EVERY OPEN POSITION IS FLATTENED AT 12:00:00
      ET AT THE MARK THROUGH THE HARD CLOSE; A FULL DAY IS UNCHANGED. The replay days are the two real half days,
      2026-11-27 and 2026-12-24; the full days 2026-11-25 and 2026-12-23. Every instant is pinned on the module clocks
      (utils.time_utils.now_et, the copies entry_engine / session_guard import, exit_engine's now_et seam).

  H1  THE PREDICATE, both half days: at 10:00 no_entries_today / entries_open say RunawayContinuation may open, PARK may
      not, and no named setup (the credit verticals' choke point) may not; HALF_DAY_ENTRY_SETUPS is exactly
      ("RunawayContinuation",); both full days: every one may open at 10:00
  H2  THE DISPATCH, both half days: SessionGuard.can_enter allows the 10:00 pass; main._safe_strategy asks Runaway at
      10:00 (its fn runs) and does NOT ask PARK at 11:02 (fn never runs, one plan skip with HALF_DAY_REASON, gate
      entry_blocked); on a full day PARK is asked at 11:02 (so the refusal is the half day's, not a dormant state)
  H3  THE ORDER, both half days: the real paper EntryEngine.enter() reaches the order for Runaway at 10:00 and holds PARK
      at 11:02 before it; the walk's re-offer (_window_open) is open for Runaway at 10:00, closed at 10:30 (its window
      still ends 10:30), closed for PARK at 11:02
  H4  THE CLOCK, both half days: is_hard_close_time and eod_close_due (both kinds) are False at 11:59:59 and True at
      12:00:00 (half_day_flatten_due); full days: False at 12:00
  H5  THE FLATTEN FIRES AT 12:00 ON A HELD POSITION, both half days: PositionManager.flatten_all at 11:59:30 holds a held
      Runaway position and a credit vertical (nothing closed), at 12:00:00 closes BOTH with the reason
      "hard_close_half_day_12:00_ET" and nothing failed; the REAL paper ExitEngine books the Runaway close at 12:00 at the
      mark (not held to the 12:55 cross; a settled deep-ITM position too: the mark, not the cross's parity price) while a full-day 15:50 hard close is still held to its 15:55 cross; the policy is
      the hard close's mark close ("debit_hard_close") at 12:00, the cross ("eod_cross") at 12:55; main's hard-close
      branch is the one that calls handle_hard_close
  H6  FULL DAYS UNCHANGED: the full days' per-minute vector (09:00-17:00) of entries_open, no_entries_today,
      is_hard_close_time and eod_close_due (both kinds) is r226's digest (R226_FULL_DIGEST)

Born red on r226 (d34bee1) at H1-H5 (nothing opens on a half day, nothing flattens before 12:45); H6 identical on both.
Revert mutants each turn a named check red.
Run:  python3 tests/check_half_day_runaway.py   (under the venv; exit 0 green, 1 red, 2 not run)
"""
from __future__ import annotations

import hashlib
import os
import sys
import tempfile
from datetime import date, datetime, time as dtime
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_half_day_runaway_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_ALERT_SPOOL", "spool.jsonl"),
               ("OT_PLAN_STATES_FILE", "plan_states.json"), ("OT_HEARTBEAT_FILE", "HB"), ("OT_WAREHOUSE_STATE", "wh")):
    os.environ.setdefault(_k, os.path.join(_TD, _f))
os.environ.setdefault("OT_INSTRUMENT", "QQQ")

FAILS: list = []
R226_FULL_DIGEST = "9f12b3eb397fae59"      # measured on r226 d34bee1 (and r227): the full days' close / entry vector
HALF = (date(2026, 11, 27), date(2026, 12, 24))
FULL = (date(2026, 11, 25), date(2026, 12, 23))
RUN, PARK = "RunawayContinuation", "PARK"


def check(name, ok, det=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {det}" if det and not ok else ""))
    if not ok:
        FAILS.append(name.split()[0])


try:
    import pandas  # noqa: F401
except ImportError as _exc:
    print(f"NOT RUN — this interpreter cannot import the trading stack ({_exc}); run under the venv")
    sys.exit(2)

import utils.time_utils as tu                                     # noqa: E402
import risk.session_guard as sg                                   # noqa: E402
import execution.entry_engine as ee                               # noqa: E402
import execution.exit_engine as XE                                # noqa: E402

ET = tu.ET
_REAL = {"tu": tu.now_et, "ee": getattr(ee, "now_et", None), "sg": getattr(sg, "now_et", None), "xe": XE.now_et}


def at(d, h, m, s=0):
    return ET.localize(datetime.combine(d, dtime(h, m, s)))


def set_clock(when):
    f = (lambda *a, **k: when)
    tu.now_et = f
    XE.now_et = f
    if _REAL["ee"] is not None:
        ee.now_et = f
    if _REAL["sg"] is not None:
        sg.now_et = f


def reset_clock():
    tu.now_et, XE.now_et = _REAL["tu"], _REAL["xe"]
    if _REAL["ee"] is not None:
        ee.now_et = _REAL["ee"]
    if _REAL["sg"] is not None:
        sg.now_et = _REAL["sg"]


class _Reached(Exception):
    pass


def _ns(**k):
    return SimpleNamespace(**k)


def main() -> int:
    print("\ncheck_half_day_runaway\n")
    hds = tuple(getattr(tu, "HALF_DAY_ENTRY_SETUPS", ()) or ())

    # ── H1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        h1 = []
        for d in HALF:
            n = at(d, 10, 0)
            h1.append((d.isoformat(), tu.entries_open(n, RUN), not tu.no_entries_today(n, RUN),
                       not tu.entries_open(n, PARK), tu.no_entries_today(n, PARK), not tu.entries_open(n)))
        f1 = [(d.isoformat(), tu.entries_open(at(d, 10, 0), RUN), tu.entries_open(at(d, 10, 0), PARK),
               tu.entries_open(at(d, 10, 0))) for d in FULL]
        ok1 = hds == (RUN,) and all(all(x[1:]) for x in h1) and all(all(x[1:]) for x in f1)
        d1 = f"setups={hds} half={h1} full={f1}"
    except Exception as exc:                                      # noqa: BLE001
        ok1, d1 = False, f"{type(exc).__name__}: {exc}"
    check("H1  half days at 10:00: Runaway may open, PARK and an unnamed setup may not; full days: all may", ok1, d1)

    # ── H2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        import main as M
        guard = sg.SessionGuard()
        skips = []
        saved_skip = M._plan_skip
        M._plan_skip = lambda name, reason, gate="": skips.append((name, reason, gate))
        out = []
        try:
            for d in HALF + FULL[:1]:
                set_clock(at(d, 10, 0))
                cv = guard.can_enter(None, rehearsal=False)
                asked = []
                M._safe_strategy(RUN, lambda: asked.append(RUN) or None, None)
                set_clock(at(d, 11, 2))
                M._safe_strategy(PARK, lambda: asked.append(PARK) or None, None)
                out.append((d, cv[0], tuple(asked)))
                reset_clock()
        finally:
            reset_clock()
            M._plan_skip = saved_skip
        half_ok = all(cv and asked == (RUN,) for d, cv, asked in out if d in HALF)
        full_ok = all(asked == (RUN, PARK) for d, cv, asked in out if d in FULL)
        sk_ok = skips == [(PARK, sg.HALF_DAY_REASON, "entry_blocked")] * len(HALF)
        ok2 = half_ok and full_ok and sk_ok
        d2 = f"{[(d.isoformat(), c, a) for d, c, a in out]} skips={skips}"
    except Exception as exc:                                      # noqa: BLE001
        import traceback
        ok2, d2 = False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-400:]}"
    check("H2  half days: can_enter allows the pass, Runaway is asked, PARK is not (one skip, HALF_DAY_REASON, "
          "entry_blocked); a full day asks PARK", ok2, d2)

    # ── H3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        from strategy.base_strategy import OptionsSignal
        from data.options_chain import OptionContract

        class _Sizing:
            allowed, contracts, total_cost = True, 1, 85.0

        def _trip(*a, **k):
            raise _Reached()

        class _Boom:
            def __getattr__(self, k):
                raise _Reached()

        def enter(name, when):
            set_clock(when)
            try:
                eng = ee.EntryEngine(paper_trading=True)
                eng._trade_logger = _Boom()
                eng._place_single_leg = _trip
                sig = OptionsSignal(strategy_name=name, setup_type="orb_long", option_side="call", strike=81.0,
                                    entry_premium=0.85, underlying_entry=80.0,
                                    contract=OptionContract(symbol="X", strike=81.0, mark=0.85))
                try:
                    r = eng.enter(sig, _Sizing())
                except _Reached:
                    return "reached"
                return "held" if r is None else "booked"
            finally:
                reset_clock()

        def reoffer(name, when):
            set_clock(when)
            try:
                return bool(ee.EntryEngine._window_open(name)[0])
            finally:
                reset_clock()
        h3 = [(d.isoformat(), enter(RUN, at(d, 10, 0)), enter(PARK, at(d, 11, 2)), reoffer(RUN, at(d, 10, 0)),
               reoffer(RUN, at(d, 10, 30)), reoffer(PARK, at(d, 11, 2))) for d in HALF]
        ok3 = all(x[1:] == ("reached", "held", True, False, False) for x in h3)
        d3 = f"{h3}"
    except Exception as exc:                                      # noqa: BLE001
        ok3, d3 = False, f"{type(exc).__name__}: {exc}"
    check("H3  half days: enter() reaches the order for Runaway at 10:00 and holds PARK at 11:02; the re-offer is open "
          "for Runaway at 10:00, closed at 10:30 and for PARK", ok3, d3)

    # ── H4 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        def four(n):
            return (tu.is_hard_close_time(n), tu.eod_close_due(True, n), tu.eod_close_due(False, n))
        h4 = [(d.isoformat(), four(at(d, 11, 59, 59)), four(at(d, 12, 0, 0))) for d in HALF]
        f4 = [(d.isoformat(), four(at(d, 12, 0, 0))) for d in FULL]
        ok4 = (all(a == (False,) * 3 and b == (True,) * 3 for _d, a, b in h4)
               and all(b == (False,) * 3 for _d, b in f4))
        d4 = f"half={h4} full={f4}"
    except Exception as exc:                                      # noqa: BLE001
        ok4, d4 = False, f"{type(exc).__name__}: {exc}"
    check("H4  half days: the flatten window and every close are due at 12:00:00, not at 11:59:59; full days: not at 12:00",
          ok4, d4)

    # ── H5 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        from execution import position_manager as PM
        run_rec = {"trade_id": "RUN00001", "strategy": RUN, "option_symbol": "QQQ   261127C00730000",
                   "entry_premium": 1.0, "contracts": 1, "symbol": "QQQ", "underlying_entry": 744.0, "option_side": "call"}
        vert = {"trade_id": "VERT0001", "strategy": "IronCondorStrategy", "short_symbol": "QQQ   261127C00750000",
                "long_symbol": "QQQ   261127C00751000", "spread_width": 1.0, "entry_premium": 0.40, "contracts": 1,
                "symbol": "QQQ"}
        res = []
        for d in HALF:
            pm = PM.PositionManager.__new__(PM.PositionManager)
            called = []
            pm._open_records = [dict(run_rec), dict(vert)]
            pm._trade_logger = None
            pm.paper_trading = True
            pm._fetch_current_premium = lambda rec, chain=None: 1.37
            pm._execute_exit = lambda rec, dec, prem, _c=called: (_c.append((rec["trade_id"], dec.exit_reason)) or True)
            try:
                set_clock(at(d, 11, 59, 30))
                f_a = pm.flatten_all(spot=745.0)
                c_a = list(called)
                set_clock(at(d, 12, 0, 0))
                f_b = pm.flatten_all(spot=745.0)
                c_b = sorted(called[len(c_a):])
            finally:
                reset_clock()
            res.append((d.isoformat(), c_a, f_a, c_b, f_b))
        lab = "hard_close_half_day_12:00_ET"
        flat_ok = all(c_a == [] and f_a == [] and c_b == [("RUN00001", lab), ("VERT0001", lab)] and f_b == []
                      for _d, c_a, f_a, c_b, f_b in res)
        eng = XE.ExitEngine(paper_trading=True)
        books = []
        for d in HALF:
            set_clock(at(d, 12, 0, 0))
            try:
                rec = dict(run_rec)
                fr = eng.place_exit_order(rec, XE._eod_label(rec), mark_price=1.37)
                deep = dict(run_rec, trade_id="RUN00002", _eod_spot=745.0, _eod_iv={}, _eod_iv_atm=0.15)
                fr_deep = eng.place_exit_order(deep, XE._eod_label(deep), mark_price=15.20)   # settled ITM: still the mark
                pol = (XE.ExitEngine._exit_policy(dict(vert), lab), XE.ExitEngine._exit_policy(dict(run_rec), lab))
            finally:
                reset_clock()
            set_clock(at(d, 12, 55, 0))
            try:
                pol2 = XE.ExitEngine._exit_policy(dict(run_rec), lab)
            finally:
                reset_clock()
            books.append((d.isoformat(), lab, bool(fr.confirmed),
                          None if fr.fill_price is None else round(float(fr.fill_price), 2), pol, pol2,
                          None if fr_deep.fill_price is None else round(float(fr_deep.fill_price), 2)))
        set_clock(at(FULL[0], 15, 50, 5))
        try:
            rec = dict(run_rec)
            full_lab = XE._eod_label(rec)
            fr_full = eng.place_exit_order(rec, full_lab, mark_price=1.37)
        finally:
            reset_clock()
        book_ok = (all(b[2] is True and b[3] == 1.37 and b[4] == ("debit_hard_close", "debit_hard_close")
                       and b[5] == "eod_cross" and b[6] == 15.2 for b in books)
                   and full_lab == "hard_close_ladder_15:50_ET" and fr_full.confirmed is False)
        msrc = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
        branch_ok = "if is_hard_close_time():\n                handle_hard_close(state)" in msrc
        ok5 = flat_ok and book_ok and branch_ok
        d5 = f"flatten={res} books={books} full=({full_lab}, {fr_full.confirmed}) branch={branch_ok}"
    except Exception as exc:                                      # noqa: BLE001
        import traceback
        ok5, d5 = False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-500:]}"
    check("H5  half days: flatten_all holds at 11:59:30 and closes every held position at 12:00:00 "
          "(hard_close_half_day_12:00_ET); paper books the Runaway close at the mark at 12:00; full-day 15:50 still held",
          ok5, d5)

    # ── H6 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
    try:
        rows = []
        for d in FULL:
            for t in range(9 * 60, 17 * 60 + 1):
                n = ET.localize(datetime.combine(d, dtime(t // 60, t % 60)))
                rows.append((d.isoformat(), t, tu.entries_open(n), tu.no_entries_today(n), tu.is_hard_close_time(n),
                             tu.eod_close_due(True, n), tu.eod_close_due(False, n)))
        dg = hashlib.sha256("\n".join(map(str, rows)).encode()).hexdigest()[:16]
        ok6, d6 = dg == R226_FULL_DIGEST, f"{dg} (pinned {R226_FULL_DIGEST})"
    except Exception as exc:                                      # noqa: BLE001
        ok6, d6 = False, f"{type(exc).__name__}: {exc}"
    check("H6  full days: the per-minute entries / close vector is r226's", ok6, d6)

    print(f"\n{'ALL GREEN' if not FAILS else 'RED: ' + ' '.join(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    import shutil
    try:
        rc = main()
    finally:
        if os.path.basename(_TD).startswith("check_half_day_runaway_"):
            shutil.rmtree(_TD, ignore_errors=True)
    sys.exit(rc)
