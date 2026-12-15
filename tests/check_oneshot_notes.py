#!/usr/bin/env python3
"""
tests/check_oneshot_notes.py  v5.0
v5.0  2026-12-15  OTV5 r200 (LOG.7 (a) + (b)) — new. LOG ONLY: A SPENT ONE-SHOT FIRE IS A NOTICE, NOT "Entry order failed"
      AT ERROR, AND A RE-ASK THAT TENDS THE RESTING ORDER SAYS SO (execution/entry_engine v5.26; REC-20261214-2: 12-14
      SOFI / AMZN / SPX / GOOGL logged the ERROR on spent re-fires, and every re-ask logged "DIRECTIONAL ENTRY ... N
      contract(s)" as if a new order went out).

  N1  enter() with THIS fire SPENT (_SPENT holds its pin on this side) and no fill: ONE INFO "[oneshot] <strategy> no
      entry - the fire is SPENT (<why>); one shot, no re-post - no position recorded", NO ERROR; returns None
  N2  a real no-fill (nothing spent or resting / another pin spent / the other side spent): the ERROR "Entry order failed
      — no confirmed fill, no position recorded" exactly as before, no SPENT notice
  N3  a re-ask while THIS fire's order rests: the "[MODE] DIRECTIONAL ENTRY re-ask: <strategy> tending the resting order
      - <occ> BUY <n> @ <limit> (order <id>, posted .. s ago); no new order" line IN PLACE OF "DIRECTIONAL ENTRY: <side>
      <strike> N contract(s)"; r197's RESTING line still follows; no ERROR
  N4  a fresh fire (nothing resting): the "[MODE] DIRECTIONAL ENTRY: CALL 500.0 2 contract(s) mark=$1.23" line exactly as
      before, no "re-ask" line
  N5  spent_note / tending_note never raise (garbage -> ''), read _SPENT / _RESTING only (unchanged after), no broker
      call; enter() still calls _place_single_leg once with the sized contracts in every case (no order change)
Born red on r199 (no spent_note / tending_note; the ERROR at N1, "DIRECTIONAL ENTRY: ... contract(s)" at N3).
Run:  python3 tests/check_oneshot_notes.py
"""
import logging
import os
import sys
import tempfile
import time
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_oneshot_notes_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "QQQ"
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    from execution import entry_engine as EE
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - {type(exc).__name__}: {exc}")
    sys.exit(2)

if not (hasattr(EE, "spent_note") and hasattr(EE, "tending_note")):
    print("RED - execution/entry_engine has no spent_note / tending_note (r199)")


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))


def sig(strategy="RunawayContinuation", side="call", direction="long"):
    return NS(strategy_name=strategy, option_side=side, direction=direction, strike=500.0, entry_premium=1.23,
              contract=NS(symbol="QQQ   261214C00500000"))


PIN = ("RunawayContinuation", "call", "long")
WANT_ERR = "Entry order failed — no confirmed fill, no position recorded"


def run_enter(paper, resting=None, spent=None):
    EE._RESTING.clear()
    EE._SPENT.clear()
    EE._RESTING.update(resting or {})
    EE._SPENT.update(spent or {})
    eng = EE.EntryEngine.__new__(EE.EntryEngine)
    eng.paper_trading = paper
    eng._timing_fire = lambda s: None
    calls = []

    def _psl(s, n):
        calls.append(n)
        return None, "", 0
    eng._place_single_leg = _psl
    eng._book_fill = lambda *a, **k: (_ for _ in ()).throw(AssertionError("booked"))
    cap = Cap()
    EE.logger.addHandler(cap)
    EE.logger.setLevel(logging.DEBUG)
    old_open, EE.entries_open = EE.entries_open, (lambda: True)
    from utils import blind_reacquire as BR
    old_hold, BR.hold = BR.hold, (lambda *a, **k: "")
    try:
        out = eng.enter(sig(), NS(contracts=2))
    finally:
        EE.entries_open = old_open
        BR.hold = old_hold
        EE.logger.removeHandler(cap)
    snap = (dict(EE._RESTING), {k: dict(v) for k, v in EE._SPENT.items()})
    EE._RESTING.clear()
    EE._SPENT.clear()
    return out, cap.recs, snap, calls


def rest(oid="ORD-1", age=0.8, occ="QQQ   261214C00500000", limit=1.25, n=2):
    return NS(occ=occ, limit=limit, contracts=n, oid=oid, t_post=time.time() - age)


def errs(recs):
    return [m for lv, m in recs if lv >= logging.ERROR]


# N1
sp = {("L",) + PIN: {"seen": time.monotonic(), "why": "ONE_SHOT_GONE_RAN"}}
out, recs, snap, calls = run_enter(False, spent=sp)
notes = [m for lv, m in recs if lv == logging.INFO and "SPENT" in m]
check("N1 spent: one INFO '[oneshot] RunawayContinuation no entry - the fire is SPENT (ONE_SHOT_GONE_RAN); one shot, "
      "no re-post - no position recorded', no ERROR, returns None",
      out is None and not errs(recs) and len(notes) == 1
      and notes[0] == ("[oneshot] RunawayContinuation no entry - the fire is SPENT (ONE_SHOT_GONE_RAN); one shot, "
                       "no re-post - no position recorded") and calls == [2], f"out={out} recs={recs} calls={calls}")
out_p, recs_p, _s, _c = run_enter(True, spent={("P",) + PIN: {"seen": time.monotonic(), "why": "ONE_SHOT_SKIP_WIDE"}})
check("N1b paper the same (its own P pin, its own why)",
      out_p is None and not errs(recs_p) and any("SPENT (ONE_SHOT_SKIP_WIDE)" in m for _, m in recs_p), f"{recs_p}")

# N2
cases = {"none": {}, "other pin": {("L", "PARK", "call", "long"): {"seen": 0.0, "why": "x"}},
         "other side": {("P",) + PIN: {"seen": 0.0, "why": "x"}}}
bad = {}
for k, seed in cases.items():
    _o, rc, _s, _c = run_enter(False, spent=seed)
    if errs(rc) != [WANT_ERR] or any("SPENT" in m for _, m in rc):
        bad[k] = rc
check("N2 a real no-fill (nothing spent / another pin / the paper side on a live engine) keeps the ERROR exactly",
      not bad, f"{bad}")

# N3
r1 = rest()
out, recs, snap, calls = run_enter(False, resting={("L",) + PIN: r1})
first = [m for lv, m in recs if lv == logging.INFO and "DIRECTIONAL ENTRY" in m]
check("N3 re-ask: '[LIVE] DIRECTIONAL ENTRY re-ask: RunawayContinuation tending the resting order - <occ> BUY 2 @ 1.25 "
      "(order ORD-1, posted .. s ago); no new order' in place of the contracts line; RESTING follows; no ERROR",
      out is None and not errs(recs) and len(first) == 1
      and first[0].startswith("[LIVE] DIRECTIONAL ENTRY re-ask: RunawayContinuation tending the resting order - "
                              "QQQ   261214C00500000 BUY 2 @ 1.25 (order ORD-1, posted 0.")
      and first[0].endswith("; no new order") and "contract(s)" not in first[0]
      and any("entry order RESTING" in m for _, m in recs) and snap[0] == {("L",) + PIN: r1} and calls == [2],
      f"recs={recs} calls={calls}")

# N4
out, recs, snap, calls = run_enter(True)
first = [m for lv, m in recs if lv == logging.INFO and "DIRECTIONAL ENTRY" in m]
check("N4 a fresh fire: '[PAPER] DIRECTIONAL ENTRY: CALL 500.0 2 contract(s) mark=$1.23 ' exactly as before",
      first == ["[PAPER] DIRECTIONAL ENTRY: CALL 500.0 2 contract(s) mark=$1.23 "] and calls == [2],
      f"{first} calls={calls}")

# N5
errs5 = []
try:
    EE._RESTING.clear()
    EE._SPENT.clear()
    EE._RESTING[("L",) + PIN] = NS(occ=None)
    EE._SPENT[("L",) + PIN] = "garbage"
    before = (dict(EE._RESTING), dict(EE._SPENT))
    vals = [EE.tending_note(False, sig()), EE.tending_note(False, object()), EE.tending_note(False, None),
            EE.spent_note(False, sig()), EE.spent_note(False, object()), EE.spent_note(False, None)]
    after = (dict(EE._RESTING), dict(EE._SPENT))
except Exception as exc:                                        # noqa: BLE001
    errs5.append(repr(exc))
    vals, before, after = ["x"], 1, 2
EE._RESTING.clear()
EE._SPENT.clear()
src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
bodies = []
for fn in ("def tending_note(", "def spent_note("):
    i = src.find(fn)
    bodies.append(src[i:src.find("\ndef ", i + 10)] if i >= 0 else "")
check("N5 tending_note / spent_note never raise (garbage -> ''), read _RESTING / _SPENT only, no broker call",
      not errs5 and all(v == "" for v in vals) and before == after and all(bodies)
      and not any(t in b for b in bodies for t in ("get_session", "get_account", "_RESTING[", "_SPENT[", ".pop(",
                                                     "place_order")),
      f"errs={errs5} vals={vals}")

print(f"\n{'GREEN' if not FAILED else 'RED'} — {len(RAN)} checks, {len(FAILED)} failed")
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
