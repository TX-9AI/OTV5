#!/usr/bin/env python3
"""
tests/check_orb_replay_resume.py  v5.0
v5.0  2026-12-14  OTV5 r199 (ORB.11; REC-20261128-2, the CTL-0005 review of PRO U01 Q15 fact 4) — NEW.

THE RESTART REPLAY STARTS WHERE THE RESUMED STATE ENDS. Before r199 rebuild_from_tape() re-walked the whole session on
top of the state load_state_file() resumed (last_bar_ts written and restored, never read), so a restart fed 09:3x bars
to an engine that was already ARMED on a later attempt: close-inside, re-arm, attempt + 1, a fabricated count.

  RR1  a restart mid-session (state file written by a continuously-live engine, then resumed and replayed to the
       present) lands on the SAME state, attempt and latches as the engine that never stopped, tick for tick after it
  RR2  the replay walks only the closed bars after the file's last_bar_ts (its log line), not the session
  RR3  the live engine's last_bar_ts is the closed bar its tick read, once the reach-back is done
  RR4  while a reach-back is owed (resumed, not yet replayed) update() does NOT move last_bar_ts, so the gap is still
       walked in full by the replay that follows
  RR5  no stamp / another day's stamp / an unparseable stamp: the whole session is replayed, as before r199
  RR6  a second replay of the same tape walks nothing and changes nothing

Drives the real engine (WORKING_AGREEMENT 21); red on r196 at RR1 RR2 RR3 RR6. Plain script (WORKING_AGREEMENT 36).
Run:  python3 tests/check_orb_replay_resume.py
"""
from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.venv_guard import require_venv                         # noqa: E402  (stdlib only)
require_venv('pandas')

import pandas as pd                                               # noqa: E402
import analysis.orb_engine as oe                                  # noqa: E402

FAILURES: list = []
CLOCK = {"t": datetime(2026, 8, 24, 9, 35, 10)}
oe.now_et = lambda: CLOCK["t"]                                    # deterministic session clock
TMP = tempfile.mkdtemp()

ORB_HIGH, ORB_LOW, ORB_WIDTH = 702.0, 700.0, 2.0


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _bar(hh, mm, o, h, l, c):
    return (datetime(2026, 8, 24, hh, mm), o, h, l, c)


# check_orb_restart's NFLX 2026-08-24 shape, longer: break, close inside (re-arm #2), break, close inside (re-arm #3),
# break #3 ARMED and holding outside without a retest, then quiet. A replay that re-walks 09:36-09:39 on top of the
# ARMED attempt-3 state reads 09:37's close inside as a fresh invalidation.
TAPE = [
    _bar(9, 30, 700.5, 702.0, 700.0, 701.0),
    _bar(9, 31, 701.0, 701.8, 700.2, 700.6),
    _bar(9, 32, 700.6, 701.5, 700.1, 701.2),
    _bar(9, 33, 701.2, 701.9, 700.4, 701.5),
    _bar(9, 34, 701.5, 702.0, 701.0, 701.7),
    _bar(9, 35, 701.7, 701.9, 701.1, 701.4),
    _bar(9, 36, 701.6, 702.5, 701.5, 702.2),      # BREAK #1
    _bar(9, 37, 702.2, 702.4, 701.5, 701.6),      # close INSIDE -> re-arm #2
    _bar(9, 38, 701.6, 702.4, 701.5, 702.1),      # BREAK #2
    _bar(9, 39, 702.1, 702.3, 701.4, 701.5),      # close INSIDE -> re-arm #3
    _bar(9, 40, 701.5, 702.5, 701.4, 702.4),      # BREAK #3
    _bar(9, 41, 702.4, 702.7, 702.2, 702.5),      # holds outside, no retest
    _bar(9, 42, 702.5, 702.8, 702.3, 702.6),
    _bar(9, 43, 702.6, 702.8, 702.3, 702.5),
    _bar(9, 44, 702.5, 702.8, 702.3, 702.6),
    _bar(9, 45, 702.6, 702.8, 702.3, 702.5),
    _bar(9, 46, 702.5, 702.8, 702.3, 702.6),
]


def _frame(rows):
    return pd.DataFrame(
        [{"open": o, "high": h, "low": l, "close": c, "volume": 1000} for _, o, h, l, c in rows],
        index=pd.DatetimeIndex([t for t, *_ in rows]))


DF = _frame(TAPE)


def _armed(engine):
    d = engine._data
    d.orb_high, d.orb_low, d.orb_width = ORB_HIGH, ORB_LOW, ORB_WIDTH
    d.state = oe.ORBState.WAITING_FOR_BREAK
    engine._range_date = "2026-08-24"
    return engine


def _at(i):
    """The tick 10 s into bar i: bar i is forming, bar i-1 is the newest closed."""
    CLOCK["t"] = datetime(2026, 8, 24, TAPE[i][0].hour, TAPE[i][0].minute, 10)
    return DF.iloc[:i + 1]


def _tick(engine, i):
    """One run_analysis tick: the owed reach-back first, then update()."""
    sub = _at(i)
    if engine.needs_tape_rebuild:
        engine.rebuild_from_tape(sub)
    engine.update(None, sub, float(TAPE[i][4]), None)


def _view(engine):
    d = engine.data
    return (str(d.state), d.attempt_number, engine.broke_high, engine.broke_low, d.break_direction)


class _Grab(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, rec):
        self.lines.append(rec.getMessage())


GRAB = _Grab()
oe.logger.addHandler(GRAB)
oe.logger.setLevel(logging.INFO)

# ── the engine that never stopped: up from 09:35, live to 09:46 ─────────────────
A = _armed(oe.ORBEngine())
CUT = 12                                            # the restart: the 09:42 tick wrote the file, then the process died
snap_path = os.path.join(TMP, "orb_state.json")
views_a = {}
for i in range(5, len(TAPE)):
    _tick(A, i)
    views_a[i] = _view(A)
    if i == CUT:
        with open(snap_path, "w") as f:
            json.dump(A.state_snapshot(float(TAPE[i][4])), f)
        stamp_at_cut = A._last_bar_ts

check("RR0 the fixture moves: the continuous engine re-armed twice and is ARMED on attempt 3 at the cut",
      views_a[CUT][1] == 3 and "ARMED" in views_a[CUT][0], f"{views_a[CUT]}")

# ── RR3 the live stamp is the closed bar the tick read ────────────────────────
check("RR3 a live engine's last_bar_ts is the newest CLOSED bar its tick read (09:41 at the 09:42 tick)",
      bool(stamp_at_cut) and pd.Timestamp(stamp_at_cut) == pd.Timestamp(TAPE[CUT - 1][0]), f"stamp={stamp_at_cut!r}")

# ── RR1/RR2 the restart: resume the file at 09:45, replay, then live ──────────
RESTART = 15
B = oe.ORBEngine()
CLOCK["t"] = datetime(2026, 8, 24, 9, 45, 5)
ok_load = B.load_state_file(snap_path)
B.mark_rebuild_owed()
GRAB.lines.clear()
same = []
for i in range(RESTART, len(TAPE)):
    _tick(B, i)
    same.append((i, _view(B) == views_a[i], _view(B), views_a[i]))
check("RR1 a resumed-then-replayed engine matches the continuous one on every tick after the restart",
      ok_load and all(s for _, s, *_ in same),
      "; ".join(f"{TAPE[i][0]:%H:%M} B={b} A={a}" for i, s, b, a in same if not s) or "")
line = next((m for m in GRAB.lines if m.startswith("ORB reach-back: resumed through")), "")
check("RR2 the replay walks only the bars after the file's last_bar_ts (09:42-09:44 of a 09:30-09:45 frame)",
      "resumed through 09:41" in line and "replaying 3 bar(s)" in line and "12 already walked" in line,
      f"line={line!r}")

# ── RR4 an owed reach-back freezes the stamp ─────────────────────────────────
C = oe.ORBEngine()
CLOCK["t"] = datetime(2026, 8, 24, 9, 45, 5)
C.load_state_file(snap_path)
C.mark_rebuild_owed()
sub = _at(RESTART)
C.update(None, sub, float(TAPE[RESTART][4]), None)              # a tick whose deep fetch failed: no replay ran
check("RR4 while the reach-back is owed, update() leaves last_bar_ts at the file's stamp",
      C._last_bar_ts == stamp_at_cut and C.needs_tape_rebuild, f"{C._last_bar_ts!r} vs {stamp_at_cut!r}")

# ── RR5 no usable stamp: the whole session, as before ────────────────────────
for label, val in (("none", ""), ("another day", "2026-08-21 09:41:00"), ("garbage", "not-a-time")):
    D = _armed(oe.ORBEngine())
    D._last_bar_ts = val or None
    D._rebuild_owed = True
    GRAB.lines.clear()
    sub = _at(8)
    D.rebuild_from_tape(sub)
    resumed = any(m.startswith("ORB reach-back: resumed through") for m in GRAB.lines)
    E = _armed(oe.ORBEngine())
    E.rebuild_from_tape(sub)
    check(f"RR5 stamp {label}: the whole session is replayed (same state as a fresh replay, no resume line)",
          not resumed and _view(D) == _view(E), f"{_view(D)} vs {_view(E)} resumed={resumed}")

# ── RR6 a second replay of the same tape walks nothing ───────────────────────
F = _armed(oe.ORBEngine())
sub = _at(12)
F.rebuild_from_tape(sub)
v1, s1 = _view(F), F._last_bar_ts
F._rebuild_owed = True
F._rebuilt_date = None                              # a new process holding the same state (the date guard is per process)
GRAB.lines.clear()
F.rebuild_from_tape(sub)
line = next((m for m in GRAB.lines if m.startswith("ORB reach-back: resumed through")), "")
check("RR6 a second replay of the same tape walks 0 bars and changes nothing",
      "replaying 0 bar(s)" in line and _view(F) == v1 and F._last_bar_ts == s1,
      f"line={line!r} {v1} -> {_view(F)}")

print(f"\n{'PASS' if not FAILURES else 'FAIL'}: {len(FAILURES)} problem(s) {FAILURES}")
sys.exit(1 if FAILURES else 0)
