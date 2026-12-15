#!/usr/bin/env python3
"""
tests/check_fizzle_floor_label.py  v5.0
v5.0  2026-12-15  OTV5 r200 (LOG.7 (c)) — new. LABEL ONLY: A FLOOR EXIT THAT FINISHES A LATCHED FIZZLE BOOKS THE
      FIZZLE'S REASON (execution/exit_engine v5.42 booked_reason, position_manager v5.49; REC-20261214-2: 12-14 GOOGL
      25f428e0 runaway_fizzle latched 09:46, its closes missed, the -35% floor's close filled and the row read
      runaway_floor_35 - the 12-10 stop-label artifact).

  DRIVEN THROUGH THE REAL PATHS with tests/check_exit_latch's rig (PositionManager._manage_one / _execute_exit,
  ExitEngine.place_exit_order, paper _paper_close_strict on a scripted quote tape; one tick = 15 s).
  F1  paper: runaway_fizzle fires on tick 1 (unfilled), runaway_floor_35 fires on tick 2 and its close fills -> the row's
      exit_reason is the fizzle's reason; the closes went out as [fizzle, floor] (the floor still decides)
  F2  a floor that finishes its own latched floor books the floor's reason; a latched runaway_thesis_dead finished by a floor
      books the FLOOR (only a fizzle is kept)
  F3  prices unchanged: the floor tick's posted prices are the same whether it finishes a latched fizzle, a latched
      thesis_dead or its own earlier floor, on the same tape
  F4  restart: fizzle latched on tick 1, a new engine + manager on the re-read row, the floor fires on tick 2 (unfilled)
      -> the row's latch carries kept = the fizzle; tick 3 fills -> the fizzle is booked
  F5  booked_reason never raises (garbage record / reason -> the reason) and returns the reason when the kept note names
      another reason; position_manager books _booked_reason into log_exit and the alert keeps decision.exit_reason
Born red on r199 (F1 / F4 book runaway_floor_35; no booked_reason).
Run:  python3 tests/check_fizzle_floor_label.py   (needs the venv's tastytrade; exit 0 green, 1 red)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_exit_latch as L                                # its rig: clock, tape, broker, records, manager
except SystemExit:
    print("NOT RUN - tests/check_exit_latch could not import its harness")
    sys.exit(2)
H, XE = L.H, L.XE
FIZZLE = "runaway_fizzle: higher_low_broken 274.06<274.30; vwap_recross 274.06 vs 274.60"
FLOOR = "runaway_floor_35 pnl=-36.4%"
THESIS = L.THESIS
STATIC = L.STATIC
CVX = L.CVX


def two_ticks(first, second, tape2):
    """first on tick 1 (STATIC: unfilled), second on tick 2 on tape2. Returns (rec, rig, tick-2 rows, keep2)."""
    L.setup()
    b = H.CountingBroker()
    H.CLOCK.market = L.Tape(b, STATIC, touch=None)
    g = L.Rig()
    rec = L.new_record()
    tid = rec["trade_id"]
    g.trig[0] = (True, first)
    g.tick(rec, b)
    n1 = len(L.rows(tid))
    H.CLOCK.market = L.Tape(b, tape2, touch=None)
    g.trig[0] = (True, second)
    k2 = g.tick(rec, b)
    return rec, g, L.rows(tid)[n1:], k2


def f1_f3():
    tape = [(0, 0.97, 1.49), (14.0, 1.00, 1.49), (20.5, 1.24, 1.49), (22.0, 1.21, 1.49)]
    rec, g, r2, k2 = two_ticks(FIZZLE, FLOOR, tape)
    row = L.reread(rec["trade_id"])
    check("F1 paper: fizzle latched (tick 1), the floor fires and fills (tick 2) -> exit_reason is the fizzle's; the "
          "closes went out as [fizzle, floor]",
          k2 is False and row.get("status") == "closed" and row.get("exit_reason") == FIZZLE
          and g.reasons == [FIZZLE, FLOOR],
          f"keep={k2} row={row.get('status')} {row.get('exit_reason')!r} reasons={g.reasons}")
    posted_fz = [round(float(r["posted"]), 4) for r in r2]

    rec2, g2, r2b, k2b = two_ticks(FLOOR, FLOOR, tape)
    row2 = L.reread(rec2["trade_id"])
    rec3, g3, _r3, k3 = two_ticks(THESIS, FLOOR, tape)
    row3 = L.reread(rec3["trade_id"])
    check("F2 a floor latched on tick 1 and filled on tick 2 books the floor; a latched thesis_dead finished by the floor books the FLOOR",
          row2.get("exit_reason") == FLOOR and row3.get("exit_reason") == FLOOR and k2b is False and k3 is False,
          f"alone={row2.get('exit_reason')!r} thesis={row3.get('exit_reason')!r}")
    posted_fl = [round(float(r["posted"]), 4) for r in r2b]
    posted_th = [round(float(r["posted"]), 4) for r in _r3]
    check("F3 the floor tick posts the same prices whether it finishes a latched fizzle, a latched thesis_dead or its "
          "own earlier floor",
          posted_fz and posted_fz == posted_th == posted_fl, f"fizzle {posted_fz} thesis {posted_th} floor {posted_fl}")


def f4():
    L.setup()
    b = H.CountingBroker()
    H.CLOCK.market = L.Tape(b, STATIC, touch=None)
    g = L.Rig()
    rec = L.new_record()
    tid = rec["trade_id"]
    g.trig[0] = (True, FIZZLE)
    g.tick(rec, b)
    g2 = L.Rig()                                                # the restart
    rec2 = L.reread(tid)
    g2.trig[0] = (True, FLOOR)
    k2 = g2.tick(rec2, b)
    st = L.reread(tid).get("live_exit_state")
    latch = (json.loads(st) or {}).get("latch") if st else None
    H.CLOCK.market = L.Tape(b, [(0, 0.97, 1.49), (29.0, 1.00, 1.49), (35.5, 1.24, 1.49), (37.0, 1.21, 1.49)],
                            touch=None)      # tick 3 (t=30): the CVX jump, 15 s later
    k3 = g2.tick(rec2, b)
    row = L.reread(tid)
    check("F4 restart: fizzle latched, re-read, the floor fires (unfilled) -> the row's latch keeps the fizzle; the fill "
          "books the fizzle",
          k2 is True and isinstance(latch, dict) and latch.get("reason") == FLOOR and latch.get("kept") == FIZZLE
          and k3 is False and row.get("exit_reason") == FIZZLE,
          f"keep={k2}/{k3} latch={latch!r} row={row.get('status')} {row.get('exit_reason')!r}")


def f5():
    X = XE.ExitEngine
    bad = []
    try:
        for rec, why in ((None, FLOOR), ("x", FLOOR), ({}, FLOOR), ({"_exit_reason_kept": "junk"}, FLOOR),
                         ({"_exit_reason_kept": ("other", FIZZLE)}, FLOOR), ({"_exit_reason_kept": (FLOOR, "")}, FLOOR)):
            if X.booked_reason(rec, why) != why:
                bad.append((rec, why))
        ok_k = X.booked_reason({"_exit_reason_kept": (FLOOR, FIZZLE)}, FLOOR) == FIZZLE
        ok_n = X._kept_fizzle({"reason": FIZZLE}, "runaway_profit_lock 1.20") is None and \
            X._kept_fizzle({"reason": FIZZLE}, "hard_stop_20% pnl=-30%") == FIZZLE and \
            X._kept_fizzle({"reason": FLOOR, "kept": FIZZLE}, FLOOR) == FIZZLE and X._kept_fizzle(None, FLOOR) is None
    except Exception as exc:                                    # noqa: BLE001
        bad.append(repr(exc))
        ok_k = ok_n = False
    src = open(os.path.join(ROOT, "execution", "position_manager.py")).read()
    i = src.find("self._trade_logger.log_exit(")
    call = src[i:src.find(")", i + 30)]
    check("F5 booked_reason never raises and keeps only its own reason's note; log_exit books _booked_reason; the alert "
          "still reports decision.exit_reason",
          not bad and ok_k and ok_n and "exit_reason = _booked_reason" in call
          and "reason        = decision.exit_reason," in src, f"bad={bad} k={ok_k} n={ok_n} call={call!r}")


def main():
    print("check_fizzle_floor_label")
    if not hasattr(XE.ExitEngine, "booked_reason"):
        print("RED - execution/exit_engine has no booked_reason (r199)")
    L._wire()
    try:
        for fn in (f1_f3, f4, f5):
            try:
                fn()
            except Exception as exc:                            # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")
    finally:
        L._unwire()
    if FAILED:
        print(f"\nRED — {len(FAILED)} failed: {', '.join(FAILED)}")
        return 1
    print("\nGREEN — a floor that finishes a latched fizzle books the fizzle; prices and decisions unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
