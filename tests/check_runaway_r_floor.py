#!/usr/bin/env python3
"""
tests/check_runaway_r_floor.py  v5.0
v5.0  2026-12-17  OTV5 r205 (r205c, the final build; the operator 2026-12-17 "Concur, on all points") — new; it REPLACES
      tests/check_runaway_no_r_floor.py (r205 / r205b, never landed), keeping its four declared assertions N1-N4, each
      re-pointed to the ruling: THE R >= 1.00 ENTRY FLOOR APPLIES TO RUNAWAY. r205 had removed it for Runaway
      (criteria.R_FLOOR_NONE = ("RunawayContinuation",), "NO_FLOOR"); r205c removes R_FLOOR_NONE / NO_FLOOR again -
      strategy/criteria.py and strategy/plan.py are r204's, byte for byte - and the ARMED matrix judges every cell's R*
      with the same criteria.r_verdict AT BUILD (strategy/runaway_plan v5.7 _cell -> row.r_ok / r_why, read by
      ArmedMatrix.hold_reason): the fire stays a lookup.
  N1  criteria: no R_FLOOR_NONE and no NO_FLOOR verdict; R_FLOOR 1.00; strict r_verdict(0.52) and r_verdict(None) FAIL,
      r_verdict(1.20) PASS, r_hurdle() 1.00; relaxed MUTES as before (r_hurdle() None, r_verdict(0.52) MUTED) - the r146
      1:1 rule, for Runaway as for every strategy
  N2  Plan.executable on a Runaway tick with R 0.52 -> False "R 0.52 below 1.00", the "r" check recorded False; R 1.20 ->
      True, "r" True; the same verdicts as another strategy's tick (Breakout)
  N3  the 12-16 CVX shape through the REAL RunawayPlan (the 50 accepted and held, the pick's R 0.5x) -> NOT ready: the
      structural refusal ("r", "R 0.5x below 1.00"), no contract kept, no staged order (as r204 at 09:42:03)
  N4  the ARMED matrix applies the floor with no computation at the fire: built and staged (main's real stager) on a chain
      whose R* < 1, every fire row is held "R floor: R x below 1.00" (r_ok False, worked out at BUILD); a body close beyond
      the 50 is a FIRE HELD on the R floor and posts nothing; strategy/ and execution/ name no R_FLOOR_NONE / NO_FLOOR
Born red on r205b (R_FLOOR_NONE present, Runaway NO_FLOOR): N1-N4.
Run:  python3 tests/check_runaway_r_floor.py
"""
import glob
import os
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_armed_matrix as A
    from strategy import criteria as CR
    from strategy import plan as PL
except SystemExit:
    print("NOT RUN - imports failed")
    sys.exit(2)
RP = A.RP


def main():
    # ── N1 criteria ────────────────────────────────────────────────────────────────────────────────────────────────
    real_rel = CR.relaxed_active
    res = {}
    try:
        for rel in (False, True):
            CR.relaxed_active = lambda rel=rel: rel
            res[rel] = (CR.r_verdict(0.52)[0], CR.r_verdict(None)[0], CR.r_verdict(1.20)[0], CR.r_hurdle())
    finally:
        CR.relaxed_active = real_rel
    check("N1 criteria: no R_FLOOR_NONE / NO_FLOOR; R_FLOOR 1.00; strict 0.52 and None FAIL, 1.20 PASS, hurdle 1.00; "
          "relaxed MUTED as before",
          not hasattr(CR, "R_FLOOR_NONE") and CR.R_FLOOR == 1.0 and res[False] == ("FAIL", "FAIL", "PASS", 1.0)
          and res[True] == ("MUTED", "MUTED_NO_R", "MUTED", None), f"{res} R_FLOOR {CR.R_FLOOR}")

    # ── N2 Plan.executable ─────────────────────────────────────────────────────────────────────────────────────────
    real_rel = CR.relaxed_active
    CR.relaxed_active = lambda: False
    out = {}
    try:
        for name in ("RunawayContinuation", "Breakout"):
            for r in (0.52, 1.20):
                pl = PL.Plan(name, ("r",), record_only=True, self_ledgers=True)
                t = pl.tick(336.0)
                t.r = r
                ok, why = t.executable()
                out[(name, r)] = (ok, why, t.checks.get("r"))
    finally:
        CR.relaxed_active = real_rel
    rw = out[("RunawayContinuation", 0.52)]
    check("N2 Plan.executable: Runaway R 0.52 -> False 'R 0.52 below 1.00' (r recorded False); R 1.20 -> True; the same "
          "as Breakout",
          rw[0] is False and "R 0.52 below 1.00" in rw[1] and rw[2] == (0.52, False)
          and out[("RunawayContinuation", 1.20)][0] is True and out[("RunawayContinuation", 1.20)][2] == (1.20, True)
          and all(out[("RunawayContinuation", r)][:2] == out[("Breakout", r)][:2] for r in (0.52, 1.20)), f"{out}")

    # ── N3 the CVX 12-16 shape ─────────────────────────────────────────────────────────────────────────────────────
    from strategy.runaway_plan import RunawayPlan
    ch, u = A.seed(side="P", strikes=(325.0, 327.5, 330.0, 332.5), prem_mult=2.0)
    A.set_clock(A.T0)
    real_rel = CR.relaxed_active
    CR.relaxed_active = lambda: False
    try:
        o = A.orb(state="INVALIDATED", direction="short", hi=338.0, lo=336.4, accepted=True)
        o.invalidation_reason, o.break_direction = "runaway", "short"
        px = 335.55                                              # the 50 at 335.60; run 0.85 from the 336.40 low
        p = RunawayPlan().prepare(orb=o, atr_pct=0.2, price_now=px, now_et="09:42", chain=ch,
                                  df_1m=A.df_1m(A.T0, 335.55))
    finally:
        CR.relaxed_active = real_rel
    rr = [w for g, w in p.structural if g == "r"]
    check("N3 the 12-16 CVX shape (accepted, held, R < 1): NOT ready - refused on 'r' (R below 1.00), no contract kept, "
          "no staged order",
          not p.ready and rr and "below 1.00" in rr[0] and p.contract is None and p.staged is None
          and p.tick.checks.get("r", (None, None))[1] is False,
          f"ready {p.ready} structural {p.structural} contract {p.contract} staged {p.staged} "
          f"checks r {p.tick.checks.get('r')}")

    # ── N4 the ARMED matrix + the fire ─────────────────────────────────────────────────────────────────────────────
    ok4, d4 = False, ""
    real_rest = A.LE.rest_quote
    A.LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_rel = CR.relaxed_active
    CR.relaxed_active = lambda: False
    try:
        import main as M
        from execution import entry_engine as EE
        from datetime import datetime
        from strategy.runaway_continuation import RunawayContinuationStrategy
        for n in ("_RESTING", "_SPENT", "_NOQUOTE", "_THESIS", "_MOVE_POSTS"):
            d = getattr(EE, n, None)
            if isinstance(d, dict):
                d.clear()
        RP.ARMED.clear()
        chL, uL = A.seed(prem_mult=6.0)
        A.set_clock(A.T0)
        EE.time = A.CLOCK
        EE.now_et = lambda: datetime.fromtimestamp(A.CLOCK.t, A.ET)
        M.now_et = EE.now_et
        try:
            from utils import blind_reacquire as BR
            BR.hold = lambda *a, **k: ""
        except Exception:                                       # noqa: BLE001
            pass
        RunawayContinuationStrategy().generate_signal(orb=A.orb(), atr_pct=0.2, price_now=uL, now_et="09:40",
                                                      chain=chL, df_1m=A.df_1m(A.T0, 335.9))
        m = RP.ARMED.get("RunawayContinuation")
        ctx = {"price": uL, "commitment": {"long": {"state": "COMMITTED"}, "short": {"state": "NEUTRAL"}}}
        if m is not None:
            M._stage_runaway_armed(ctx, None, NS(paper_trading=True))
        fire_rows = [r for r in (m.rows if m is not None else []) if r.fire and r.limit is not None and r.floors_ok]
        held_rows = all(r.r is not None and r.r < 1.0 and r.r_ok is False and m.hold_reason(r).startswith("R floor: R ")
                        and "below 1.00" in m.hold_reason(r) for r in fire_rows)
        end = int(A.T0 // 60) * 60 + 60.0
        A.set_clock(end + 0.6)
        real_rv = CR.r_verdict
        calls = []
        CR.r_verdict = lambda *a, **k: calls.append(a) or real_rv(*a, **k)
        try:
            rec = RP.fire_armed(now=end + 0.6, reader=lambda sym, now: ((int(A.T0 // 60) * 60, 336.05), True))
        finally:
            CR.r_verdict = real_rv
        named = []
        for f in glob.glob(os.path.join(ROOT, "strategy", "*.py")) + glob.glob(os.path.join(ROOT, "execution", "*.py")):
            t = open(f, errors="replace").read()
            if "R_FLOOR_NONE" in t or '"NO_FLOOR"' in t:
                named.append(os.path.relpath(f, ROOT))
        ok4 = (m is not None and m.staged and fire_rows and held_rows and rec is not None
               and str(rec.get("held", "")).startswith("R floor: R ") and not EE._RESTING and calls == [] and not named)
        d4 = (f"m {m is not None} rows {[(r.S, r.r, r.r_ok, m.hold_reason(r)) for r in fire_rows][:3]} "
              f"rec {rec and rec.get('held')} resting {len(EE._RESTING)} r_verdict at fire {len(calls)} named {named}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d4 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}"
    finally:
        A.LE.rest_quote = real_rest
        CR.relaxed_active = real_rel
        RP.ARMED.clear()
    check("N4 the ARMED matrix: R* < 1 rows held 'R floor: R x below 1.00' (worked out at BUILD); a body close beyond the "
          "50 -> FIRE HELD on the R floor, nothing posts, no R call at the fire; no R_FLOOR_NONE / NO_FLOOR in the code",
          ok4, d4)
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "ALL PASS")
    sys.exit(rc)
