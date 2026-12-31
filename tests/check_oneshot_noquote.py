#!/usr/bin/env python3
"""
tests/check_oneshot_noquote.py  v5.7
v5.7  2026-12-31  OTV5 r247 (PARK.12) — Q4 RE-PINNED, NOT WEAKENED: r247 changes _oneshot_entry on purpose (r218's PARK mark
      cap replaced by the ask cap - lead_entry.ask_cap for ASK_CAP_STRATEGIES; the one PARK fallback's pricing branch
      (signal.park_fallback: the fresh ask) and r.fallback; tests/check_park_ask_cap A1-A14). Q4's behaviour assertion is
      unchanged (no fresh quote, no staged price -> no broker session / account / place_order reached); _oneshot_entry
      (less the lines tagged "r204 (") is pinned to r247's digest R247_ONESHOT (R219_ONESHOT kept for the record);
      enter() stays r227's.
v5.6  2026-12-26  OTV5 r227 (HALF.2) — Q4 RE-PINNED, NOT WEAKENED: r227 changes EntryEngine.enter on purpose (its order gate is now
      "entries_open() and not _half_day_open(strategy)": on a 13:00 half day RunawayContinuation may post; tests/check_half_day_runaway
      H1-H6). Q4's behaviour assertion is unchanged (no fresh quote, no staged price -> no broker session / account /
      place_order reached); enter() (less the lines tagged "r204 (") is pinned to r227's digest R227_ENTER (r203's
      17387e997343c5c2 kept in R203 for the record); _oneshot_entry stays r219's.
v5.5  2026-12-24  OTV5 r219 (ENTRY.14) — Q4 RE-PINNED, NOT WEAKENED: r219 changes _oneshot_entry on purpose (a MATRIX_FAIL keeps the fire for one strictly better-priced re-entry - _note_matrix_fail / _reentry_of / _reentry_better / _be_of, the re-entry branch of _oneshot_entry and _cancel's 3rd miss; tests/check_matrix_fail_reentry R1-R10).
      Q4's behaviour assertion is unchanged (no fresh quote, no staged price -> no broker session / account /
      place_order reached); _oneshot_entry (less the lines tagged "r204 (") is pinned to r219's digest R219_ONESHOT
      (R218_ONESHOT kept for the record); enter() stays r203's.
v5.4  2026-12-24  OTV5 r218 (PARK.8) — Q4 RE-PINNED, NOT WEAKENED: r218 changes _oneshot_entry on purpose (the PARK mark cap after the price in _oneshot_entry (lead_entry.mark_cap; tests/check_park_mark_cap K1-K7)).
      Q4's behaviour assertion is unchanged (no fresh quote, no staged price -> no broker session / account /
      place_order reached); _oneshot_entry (less the lines tagged "r204 (") is pinned to r218's digest R218_ONESHOT
      (R209_ONESHOT kept for the record); enter() stays r203's.
v5.3  2026-12-20  OTV5 r209 (ENTRY.12) — Q4 RE-PINNED, NOT WEAKENED: r209 changes _oneshot_entry on purpose (the staged
      branch calls _live_ask_cap(..., live=True): the post is priced by runaway_plan.live_limit on the live read, the
      staged row named beside it; tests/check_live_pointer_fire P6-P8, check_entry_ask_cap v5.1). Q4's behaviour
      assertion is unchanged (no fresh quote, no staged price -> no broker session / account / place_order reached);
      _oneshot_entry (less the lines tagged "r204 (") is pinned to r209's digest R209_ONESHOT (r208's kept for the
      record); enter() stays r203's.
v5.2  2026-12-18  OTV5 r208 (ENTRY.11) — Q4 RE-PINNED, NOT WEAKENED: r208 changes _oneshot_entry on purpose (the staged
      branch caps the staged price at the live ask read at the post - _live_ask_cap - and a missing / stale / crossed /
      zero-bid quote posts nothing - _ask_cap_refused; tests/check_entry_ask_cap C1-C10). Q4's behaviour assertion is
      unchanged (no fresh quote, no staged price -> no broker session / account / place_order reached); _oneshot_entry
      (less the lines tagged "r204 (") is pinned to r208's digest R208_ONESHOT (r205's 1f824dcb94ab93d5 kept for the
      record); enter() stays r203's.
v5.1  2026-12-17  OTV5 r205 (ARMED) — Q4 RE-PINNED, NOT WEAKENED: r205 changes _oneshot_entry on purpose (a staged signal
      posts the plan's price with no _lead_book / lead_limit; the 3-post ledger per accepted move; the rapid shots'
      rest; tests/check_armed_fire F1-F14). Q4's behaviour assertion is unchanged (no fresh quote, no staged price ->
      no broker session / account / place_order reached); _oneshot_entry's digest (less the lines tagged "r204 (") is
      pinned to r205's (R205_ONESHOT); enter() stays r203's.
v5.0  2026-12-16  OTV5 r204 (LOG.8) — new. LOG ONLY: THE ONE-SHOT'S NO-FRESH-QUOTE RETURN IS A NOTICE, NOT "Entry order
      failed" AT ERROR (execution/entry_engine v5.27; REC-20261216-5: 12-16 UNH 09:41:05 logged "BUY not posted - no
      fresh quote ... the next tick may fire again" and then enter()'s "Entry order failed — no confirmed fill, no
      position recorded" ERROR, though no order was ever posted). The LOG.5 (RESTING) / LOG.7 (SPENT) pattern.

  Q1  enter() -> the REAL _place_single_leg -> the REAL _oneshot_entry, no fresh quote (lead_entry's book read answers
      none), paper and live: the "[oneshot] <occ> BUY not posted - no fresh quote (<why>)" line as before, then ONE INFO
      "[oneshot] RunawayContinuation no entry - BUY not posted, no fresh quote (<why>); no order sent - no position
      recorded; the next tick may fire again", NO ERROR; returns None; nothing rests, nothing is spent, the note is
      consumed (_NOQUOTE empty after)
  Q2  every other no-fill keeps the ERROR exactly: a no-fill with no note (nothing resting / spent / no quote); the
      one-shot's led-limit refusal ("BUY not posted - <why>", lead_limit None); a no-quote note on the OTHER side
      (paper) or another pin never silences this one; a note from an earlier call is cleared by the next
      _oneshot_entry call (the next tick's limit refusal logs the ERROR)
  Q3  LOG.5 / LOG.7 keep precedence: a RESTING or SPENT note is logged in its place, unchanged
  Q4  STILL NO ORDER OFF A STALE QUOTE: with no fresh quote no broker session / account / place_order is reached (each
      raises if called), _place_single_leg returns (None, "", 0) as before; _oneshot_entry and enter are, but for the
      lines tagged "r204 (" (LOG.8; ENTRY.9 A hands _lead_book the fire's strategy), byte-identical to r203 (digests)
  Q5  noquote_note never raises (garbage -> ''), touches only _NOQUOTE (_RESTING / _SPENT unchanged), names no broker
      call; the notice is INFO (not WARNING / ERROR)
Born red on r203 (no noquote_note: the ERROR at Q1).
Run:  python3 tests/check_oneshot_noquote.py   (needs the venv's tastytrade)
"""
import ast
import hashlib
import logging
import os
import sys
import tempfile
import time
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_oneshot_noquote_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "QQQ"
FAILED, RAN = [], []

# sha256(function source)[:16] at r203 (e6937dc + paperfill1216 r203); r204 may add only lines tagged "r204 (" (LOG.8,
# ENTRY.9 A: the fire's strategy handed to _lead_book, whose stream path for other plans check_mark_rapid M3 pins)
R203 = {"_oneshot_entry": "46b36046b28bbf5e",   # r203's function less its one line ENTRY.9 replaces (tagged in r204):
        "enter": "17387e997343c5c2"}              #   "book, fwhy = _lead_book(contract)"; r203 whole = 80a0170f9a3c438c
R205_ONESHOT = "1f824dcb94ab93d5"                       # r205 (ARMED): _oneshot_entry less the "r204 (" lines, re-pinned
R208_ONESHOT = "4723348ad65b82f5"                       # r208 (ENTRY.11): + the live-ask cap in the staged branch
R209_ONESHOT = "ddedf6ffbe945c78"                       # r209 (ENTRY.12): the staged branch posts the live formula
R218_ONESHOT = "4a83918f03d479aa"                       # r218 (PARK.8): the PARK mark cap after the price
R219_ONESHOT = "ba573e0ad182ab12"                       # r219 (ENTRY.14): the MATRIX_FAIL re-entry branch
R247_ONESHOT = "d045e3637b6440fa"                       # r247 (PARK.12): the ask cap + the one PARK fallback branch
R227_ENTER = "808ff8f8134e10f4"                         # r227 (HALF.2): enter's order gate asks _half_day_open after entries_open()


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

HAVE = hasattr(EE, "noquote_note") and hasattr(EE, "_NOQUOTE")
if not HAVE:
    print("RED - execution/entry_engine has no noquote_note / _NOQUOTE (r203)")


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))


OCC = "QQQ   261216C00500000"
PIN = ("RunawayContinuation", "call", "long")
WANT_ERR = "Entry order failed — no confirmed fill, no position recorded"
WHY = "the newest quote is 4.2 s old"
WANT_NOTE = ("[oneshot] RunawayContinuation no entry - BUY not posted, no fresh quote (" + WHY + "); no order sent - "
             "no position recorded; the next tick may fire again")
BROKER = []


def sig(strategy="RunawayContinuation"):
    return NS(strategy_name=strategy, option_side="call", direction="long", strike=500.0, entry_premium=1.23,
              contract=NS(symbol=OCC, streamer_symbol=".QQQ261216C500"))


def _boom(name):
    def f(*a, **k):
        BROKER.append(name)
        raise AssertionError(f"broker call {name} on a no-fresh-quote path")
    return f


def clear():
    EE._RESTING.clear()
    EE._SPENT.clear()
    if HAVE:
        EE._NOQUOTE.clear()


def run_enter(paper, book=None, limit=None, psl=None, resting=None, spent=None, noquote=None, keep=False):
    """enter() on a fresh engine. book: what _lead_book answers ((None, why) = no fresh quote); limit: what
    lead_limit answers; psl: a stub _place_single_leg instead of the real one."""
    if not keep:
        clear()
    EE._RESTING.update(resting or {})
    EE._SPENT.update(spent or {})
    if HAVE and noquote:
        EE._NOQUOTE.update(noquote)
    eng = EE.EntryEngine.__new__(EE.EntryEngine)
    eng.paper_trading = paper
    eng._timing_fire = lambda s: None
    eng._timing_end = lambda s: None
    eng._book_fill = lambda *a, **k: (_ for _ in ()).throw(AssertionError("booked"))
    calls = []
    if psl is not None:
        def _psl(s, n):
            calls.append(n)
            return psl(s, n)
        eng._place_single_leg = _psl
    cap = Cap()
    EE.logger.addHandler(cap)
    EE.logger.setLevel(logging.DEBUG)
    saved = {k: getattr(EE, k) for k in ("entries_open", "_lead_book", "get_session", "get_account")}
    saved_ll = EE._LE.lead_limit
    from utils import blind_reacquire as BR
    old_hold, BR.hold = BR.hold, (lambda *a, **k: "")
    out, raised = "unset", None
    try:
        EE.entries_open = lambda: True
        EE._lead_book = (lambda c, *a: book) if book is not None else saved["_lead_book"]
        EE.get_session = _boom("get_session")
        EE.get_account = _boom("get_account")
        if limit is not None:
            EE._LE.lead_limit = lambda *a, **k: limit
        out = eng.enter(sig(), NS(contracts=2))
    except Exception as exc:                                    # noqa: BLE001
        raised = exc
    finally:
        for k, v in saved.items():
            setattr(EE, k, v)
        EE._LE.lead_limit = saved_ll
        BR.hold = old_hold
        EE.logger.removeHandler(cap)
    snap = (dict(EE._RESTING), dict(EE._SPENT), dict(EE._NOQUOTE) if HAVE else None)
    return NS(out=out, recs=cap.recs, snap=snap, calls=calls, raised=raised)


def errs(recs):
    return [m for lv, m in recs if lv >= logging.ERROR]


def infos(recs, needle):
    return [m for lv, m in recs if lv == logging.INFO and needle in m]


# ── Q1 ─────────────────────────────────────────────────────────────────────────
q1 = {}
for paper in (True, False):
    BROKER.clear()
    r = run_enter(paper, book=(None, WHY))
    before = [m for m in infos(r.recs, "BUY not posted - no fresh quote")]
    note = infos(r.recs, "no entry - BUY not posted")
    q1[paper] = (r.out is None and r.raised is None and not errs(r.recs) and note == [WANT_NOTE]
                 and before == [f"[oneshot] {OCC} BUY not posted - no fresh quote ({WHY}); the next tick may fire again"]
                 and r.snap[0] == {} and r.snap[1] == {} and r.snap[2] == {} and not BROKER,
                 f"out={r.out} raised={r.raised} recs={r.recs} snap={r.snap} broker={BROKER}")
check("Q1 no fresh quote through the REAL enter -> _place_single_leg -> _oneshot_entry (paper and live): the 'BUY not "
      "posted - no fresh quote' line, then ONE INFO notice in place of the ERROR; None; nothing rests / spent; the "
      "note consumed", q1[True][0] and q1[False][0], f"paper: {q1[True][1]} | live: {q1[False][1]}")

# ── Q2 ─────────────────────────────────────────────────────────────────────────
bad = {}
r = run_enter(False, psl=lambda s, n: (None, "", 0))
if errs(r.recs) != [WANT_ERR] or infos(r.recs, "no fresh quote"):
    bad["plain no-fill"] = r.recs
book = NS(sym=".QQQ261216C500", bid=1.20, ask=1.26)
r = run_enter(False, book=(book, "fresh 0.3 s"), limit=(None, "no led price (test)", "POST"))
if errs(r.recs) != [WANT_ERR] or not infos(r.recs, "BUY not posted - no led price (test)"):
    bad["lead_limit None"] = r.recs
if HAVE:
    r = run_enter(False, psl=lambda s, n: (None, "", 0), noquote={("P",) + PIN: {"why": WHY, "occ": OCC}})
    if errs(r.recs) != [WANT_ERR]:
        bad["paper note, live no-fill"] = r.recs
    r = run_enter(False, psl=lambda s, n: (None, "", 0), noquote={("L", "PARK", "call", "long"): {"why": WHY}})
    if errs(r.recs) != [WANT_ERR]:
        bad["other pin's note"] = r.recs
# an earlier call's note never reaches a later no-fill: tick 1 no quote (consumed by enter), tick 2 the limit refusal,
# and a note left by a call enter() never saw (the next _oneshot_entry clears it first)
r1 = run_enter(False, book=(None, WHY))
if HAVE:
    EE._NOQUOTE[("L",) + PIN] = {"why": "left over", "occ": OCC}
r2 = run_enter(False, book=(book, "fresh 0.3 s"), limit=(None, "no led price (test)", "POST"), keep=True)
if not (infos(r1.recs, "no entry - BUY not posted") and errs(r2.recs) == [WANT_ERR]
        and not infos(r2.recs, "no entry - BUY not posted") and (not HAVE or r2.snap[2] == {})):
    bad["next tick"] = (r1.recs, r2.recs, r2.snap)
check("Q2 every other no-fill keeps the ERROR exactly: no note, the led-limit refusal, the other side's or another "
      "pin's note, a note left by an earlier call (cleared by the next _oneshot_entry)", not bad, f"{bad}")

# ── Q3 ─────────────────────────────────────────────────────────────────────────
nq = {("L",) + PIN: {"why": WHY, "occ": OCC}}
rr = NS(occ=OCC, limit=1.25, contracts=2, oid="ORD-1", t_post=time.time() - 0.8)
a = run_enter(False, psl=lambda s, n: (None, "", 0), resting={("L",) + PIN: rr}, noquote=nq)
b = run_enter(False, psl=lambda s, n: (None, "", 0), spent={("L",) + PIN: {"seen": time.monotonic(), "why": "ONE_SHOT_GONE_RAN"}},
              noquote=nq)
ok3 = (not errs(a.recs) and infos(a.recs, "entry order RESTING") and not infos(a.recs, "no entry - BUY not posted")
       and not errs(b.recs) and infos(b.recs, "the fire is SPENT (ONE_SHOT_GONE_RAN)")
       and not infos(b.recs, "no entry - BUY not posted"))
check("Q3 LOG.5 RESTING and LOG.7 SPENT keep precedence over the no-quote notice", ok3, f"{a.recs} | {b.recs}")

# ── Q4 ─────────────────────────────────────────────────────────────────────────
BROKER.clear()
clear()
eng = EE.EntryEngine.__new__(EE.EntryEngine)
eng.paper_trading = False
eng._timing_end = lambda s: None
saved = (EE._lead_book, EE.get_session, EE.get_account)
try:
    EE._lead_book = lambda c, *a: (None, WHY)
    EE.get_session, EE.get_account = _boom("get_session"), _boom("get_account")
    ret = eng._place_single_leg(sig(), 2)
finally:
    EE._lead_book, EE.get_session, EE.get_account = saved
clear()
src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
tree = ast.parse(src)
dig, ok_d = {}, True
for nm, want in R203.items():
    fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == nm]
    seg = ast.get_source_segment(src, fn[0]) if fn else ""
    seg = "".join(ln for ln in seg.splitlines(True) if "r204 (" not in ln)
    dig[nm] = hashlib.sha256(seg.encode()).hexdigest()[:16]
    ok_d = ok_d and dig[nm] == (R247_ONESHOT if nm == "_oneshot_entry" else R227_ENTER)
check("Q4 still no order off a stale quote: live _place_single_leg -> (None, '', 0) with no broker session / account "
      "reached; enter is r227's (re-pinned) but for the lines tagged 'r204 ('; _oneshot_entry is r247's (re-pinned)",
      ret == (None, "", 0) and not BROKER and ok_d, f"ret={ret} broker={BROKER} digests={dig} want={R203}")

# ── Q5 ─────────────────────────────────────────────────────────────────────────
e5 = []
vals = ["x"]
before = after = None
if HAVE:
    try:
        clear()
        EE._RESTING[("L",) + PIN] = NS(occ=None)
        EE._SPENT[("L",) + PIN] = "garbage"
        EE._NOQUOTE[("L",) + PIN] = "garbage"
        before = (dict(EE._RESTING), dict(EE._SPENT))
        vals = [EE.noquote_note(False, sig()), EE.noquote_note(False, object()), EE.noquote_note(False, None),
                EE.noquote_note(True, sig())]
        after = (dict(EE._RESTING), dict(EE._SPENT))
    except Exception as exc:                                    # noqa: BLE001
        e5.append(repr(exc))
    clear()
i = src.find("def noquote_note(")
body = src[i:src.find("\ndef ", i + 10)] if i >= 0 else ""
lvl = q1[True][0] and q1[False][0]                               # Q1 asserted the notice at INFO and no ERROR
check("Q5 noquote_note never raises (garbage -> ''), touches only _NOQUOTE, names no broker call; the notice is INFO",
      HAVE and not e5 and all(v == "" for v in vals) and before == after and bool(body)
      and not any(t in body for t in ("get_session", "get_account", "place_order", "_RESTING", "_SPENT"))
      and lvl, f"errs={e5} vals={vals}")

print(f"\n{'GREEN' if not FAILED else 'RED'} — {len(RAN)} checks, {len(FAILED)} failed")
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
