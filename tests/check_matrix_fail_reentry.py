#!/usr/bin/env python3
"""
tests/check_matrix_fail_reentry.py  v5.0
v5.0  2026-12-24  OTV5 r219 (ENTRY.14; REC-20261218-5) — new. A MATRIX_FAIL NO LONGER BURNS THE DAY'S RUNAWAY FIRE; IT
      LEAVES ONE STRICTLY BETTER-PRICED RE-ENTRY. The operator, 2026-12-02: "I could live with a delay causing a lower risk
      (better priced) entry, but not a delayed higher risk entry." 12-18 TSLA: shots 2.41 / 2.43 / 2.58 on the 382.5C all
      missed (MATRIX_FAIL 09:40:19) and every re-fire to 09:56 logged "the fire is SPENT". DRIVEN THROUGH THE REAL PATHS
      (EntryEngine._place_single_leg -> _oneshot_entry / tend_resting, live against tests/broker_harness via
      check_paper_strict's copy of check_mark_rapid's harness; staged Runaway signals as tests/check_entry_ask_cap).
  R1  the move's 3rd miss (three live-ask-cap refusals) is the MATRIX_FAIL - and the fire is NOT spent: the move's ledger
      keeps ONE re-entry = the last missed shot (contract, price 3.60, right P, strike 13, breakeven 9.40, used False)
  R2  a later fire priced WORSE (the live formula on 3.60 / 3.70 -> over 3.60) posts nothing, zero broker calls, one
      "RE-ENTRY not posted" line, enter()'s notice, the fire still open (not spent, re-entry unused)
  R3  a staged row built BEFORE the fail, or no staged row, posts nothing (the setup must qualify on the bars after it)
  R4  a fire priced STRICTLY better (3.45 / 3.55 -> 3.52 < 3.60) posts exactly ONE LIMIT order, its line says "RE-ENTRY
      after MATRIX_FAIL", it carries no rapid shots and is not on the move's post ledger; the re-entry is used
  R5  the re-entry ends unfilled (RAN) -> the fire is SPENT ("MATRIX_FAIL: the one re-entry is used"); a further, even
      better, fire posts nothing - also after the spend's idle expiry (PIN_IDLE_S) and on a new move's 50
  R6  the re-entry that fills is booked (paper, the market comes to it) and nothing else posts that day
  R7  _reentry_better: same contract -> strictly lower price only (equal refused); another strike -> breakeven K + p
      lower for a call, K - p higher for a put; the other right / an unreadable symbol -> refused
  R8  THE 12-18 TSLA REPLAY: the last missed shot 382.5C @ 2.58 (breakeven 385.08); every one of the 199 staged rows the
      box logged 09:40:19-10:29:48 ET (from the journal) is refused - the lowest breakeven was 386.99 (385C @ 1.99,
      09:41:33) - so r219 would not have re-entered TSLA that day (the market never came back below the miss)
  R9  a new ET day forgets the re-entry; PARK and an unstaged one-shot never get one
  R10 pins: ARMED_MAX_POSTS 3 and the shots 1-3 path unchanged; no env / config / configure.sh key; the 3rd RAN in
      _cancel and the 3rd refusal in _ask_cap_refused both call _note_matrix_fail and neither writes _SPENT
Red on r218: R1-R10 (no _reentry_of; the 3rd miss spends the fire). No broker is reached.
Run:  python3 tests/check_matrix_fail_reentry.py   (needs the venv's tastytrade)
"""
import logging
import os
import re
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
    import check_paper_strict as S          # first: it sets the scratch stores, then imports check_mark_rapid's harness
except SystemExit:
    print("NOT RUN - tests/check_paper_strict could not import")
    sys.exit(2)
H = S.H
EE, LE, RP = H.EE, H.LE, H.RP
HAVE = hasattr(EE, "_reentry_of") and hasattr(EE, "_reentry_better") and hasattr(EE, "_note_matrix_fail")


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))


CAP = Cap()
EE.logger.addHandler(CAP)
EE.logger.setLevel(logging.INFO)
EE.logger.propagate = False
logging.getLogger("strategy.runaway_plan").setLevel(logging.CRITICAL)


def logs(needle):
    return [m for _lv, m in CAP.recs if needle in m]


def reset():
    S.setup(H.ENTRY_ET)
    for n in ("_THESIS", "_NOQUOTE", "_MOVE_POSTS", "_RESTING", "_SPENT"):
        getattr(EE, n, {}).clear()
    CAP.recs.clear()
    EE.thesis_note("RunawayContinuation", "short", True, "test thesis")   # a RAN / TIMEOUT keeps an ordinary fire


def staged_sig(limit, built_at=None, tp50=13.10, strategy="RunawayContinuation"):
    sg = H.signal(H.contract(3.40, 3.70), strategy)
    sg.underlying_tp50 = tp50
    sg.staged = NS(limit=limit, book=NS(sym=H.STREAM, bid=3.45, ask=3.60, q_rx=H.CLOCK.time(), known=H.CLOCK.time(),
                                        delta=0.0, gamma=0.0, u=None, u_at_q=None, v=0.0, atr_s=None),
                   why="ARMED row S 13.00 (test)", lwhy="ARMED price: staged (test)", S=13.0, m_star=limit,
                   ask_cap=3.60, sigma=0.05, built_at=H.CLOCK.time() if built_at is None else built_at)
    return sg


def post(sg, paper=False):
    b = H.CountingBroker()
    with H.bind(b, EE):
        ret = EE.EntryEngine(paper_trading=paper)._place_single_leg(sg, 1)
    return b, ret


def rk_of(sg, paper=False):
    return ("P" if paper else "L",) + EE._pin_id(sg)


def fail_move(paper=False):
    """three live-ask-cap refusals (a crossed book) in one move -> the MATRIX_FAIL. Returns the signal of the 3rd."""
    H.set_quote(H.STREAM, 3.60, 3.50, epoch=H.CLOCK.time() - 0.1)
    sg = None
    for _ in range(3):
        sg = staged_sig(3.60)
        post(sg, paper)
        H.CLOCK.sleep(1.0)
    return sg


def reentry(sg, paper=False):
    return (EE._MOVE_POSTS.get(rk_of(sg, paper)) or {}).get("reentry")


def r1():
    reset()
    sg = fail_move()
    re_ = reentry(sg) or {}
    check("R1 the 3rd miss is the MATRIX_FAIL and the fire is NOT spent: one re-entry = the last missed shot (3.60, P, "
          "strike 13, breakeven 9.40, unused)",
          rk_of(sg) not in EE._SPENT and re_.get("used") is False and abs(re_.get("limit", 0) - 3.60) < 1e-9
          and re_.get("right") == "P" and re_.get("strike") == 13.0 and abs(re_.get("be", 0) - 9.40) < 1e-9
          and logs("MATRIX_FAIL: the fire is NOT spent") and len(logs("live-ask cap refused")) == 3,
          f"spent {EE._SPENT} reentry {re_} lines {logs('MATRIX_FAIL')[:1]}")


def r2():
    reset()
    fail_move()
    H.set_quote(H.STREAM, 3.60, 3.70)
    sg = staged_sig(3.70)
    b, ret = post(sg)
    re_ = reentry(sg) or {}
    nq = EE.noquote_note(False, sg)
    check("R2 a worse-priced later fire posts nothing (zero broker calls), says RE-ENTRY not posted, gives enter()'s "
          "notice, and the fire stays open (not spent, re-entry unused)",
          ret == (None, "", 0) and b.calls() == 0 and not EE._RESTING and rk_of(sg) not in EE._SPENT
          and re_.get("used") is False and logs("RE-ENTRY not posted") and "re-entry not better" in nq,
          f"ret {ret} calls {b.n} lines {logs('RE-ENTRY')[-1:]} nq {nq!r} reentry {re_}")


def r3():
    reset()
    fail_move()
    H.set_quote(H.STREAM, 3.45, 3.55)
    old = staged_sig(3.60, built_at=H.CLOCK.time() - 30.0)           # built before the fail
    b1, ret1 = post(old)
    uns = staged_sig(3.60)
    uns.staged = None
    b2, ret2 = post(uns)
    re_ = reentry(old) or {}
    check("R3 a staged row built before the fail, or no staged row, posts nothing; the re-entry stays unused",
          ret1 == (None, "", 0) and ret2 == (None, "", 0) and b1.calls() == 0 and b2.calls() == 0
          and not EE._RESTING and re_.get("used") is False and len(logs("no staged row built on the bars after")) == 2,
          f"{ret1} {ret2} {b1.n} {b2.n} {re_} {logs('RE-ENTRY')}")


def r4(say=True):
    reset()
    sg0 = fail_move()
    n_led = len((EE._MOVE_POSTS.get(rk_of(sg0)) or {}).get("posts") or [])
    H.set_quote(H.STREAM, 3.45, 3.55)
    sg = staged_sig(3.60)
    b, ret = post(sg)
    rs = list(EE._RESTING.values())
    re_ = reentry(sg) or {}
    line = " ".join(logs("BUY 1 order @"))
    (check if say else (lambda *a, **k: None))("R4 a strictly better fire (3.52 < 3.60) posts exactly ONE LIMIT order, says RE-ENTRY after MATRIX_FAIL, no "
          "rapid shots, off the move's ledger; the re-entry is used",
          H.posts(b) == [3.52] and b.types == ["Limit"] and len(rs) == 1 and not getattr(rs[0], "shots", None)
          and getattr(rs[0], "reentry", False) and "RE-ENTRY after MATRIX_FAIL" in line and re_.get("used") is True
          and len((EE._MOVE_POSTS.get(rk_of(sg)) or {}).get("posts") or []) == n_led == 3,
          f"posts {H.posts(b)} types {b.types} resting {[(x.limit, getattr(x, 'shots', None)) for x in rs]} {re_} "
          f"{line[-200:]}")
    return b


def r5():
    b = r4(say=False)
    eng = None
    real_ran = EE._ran
    EE._ran = lambda r: True
    try:
        with H.bind(b, EE):
            eng = EE.EntryEngine(paper_trading=False)
            for r_ in EE._RESTING.values():
                r_.last_ask = H.CLOCK.t
            H.CLOCK.sleep(3.0)
            EE.tend_resting(eng)
    finally:
        EE._ran = real_ran
    sg = staged_sig(3.40)
    sp = dict(EE._SPENT.get(rk_of(sg)) or {})
    H.set_quote(H.STREAM, 3.30, 3.40)
    b1, ret1 = post(staged_sig(3.40))
    EE._SPENT.clear()                                            # the spend's idle expiry (PIN_IDLE_S)
    H.CLOCK.sleep(EE.PIN_IDLE_S + 15.0)
    H.set_quote(H.STREAM, 3.30, 3.40)
    b2, ret2 = post(staged_sig(3.40, tp50=13.40))                # a new move's 50
    check("R5 the re-entry ends unfilled (RAN) -> SPENT 'MATRIX_FAIL: the one re-entry is used'; a better fire posts "
          "nothing, also after the idle expiry and on a new move",
          not EE._RESTING and "re-entry is used" in str(sp.get("why")) and ret1 == (None, "", 0)
          and ret2 == (None, "", 0) and b1.calls() == 0 and b2.calls() == 0 and logs("RE-ENTRY"),
          f"spent {sp} {ret1} {ret2} {b1.n} {b2.n} resting {list(EE._RESTING)}")


def r6():
    reset()
    fail_move(paper=True)
    H.set_quote(H.STREAM, 3.45, 3.55)
    sg = staged_sig(3.60)
    b = H.CountingBroker()
    got = None
    with H.bind(b, EE):
        H.CLOCK.market = S.Tape(b, [(0, 3.45, 3.55), (0.5, 3.40, 3.50), (1.0, 3.40, 3.49), (1.5, 3.40, 3.48),
                                    (2.0, 3.40, 3.48)], touch=None)
        eng = EE.EntryEngine(paper_trading=True)
        got = eng._place_single_leg(sg, 1)
        for _ in range(4):
            if got is not None and got[0] is not None:
                break
            H.CLOCK.sleep(1.0)
            got = eng._place_single_leg(sg, 1)
    H.CLOCK.market = None
    H.set_quote(H.STREAM, 3.30, 3.40)
    b2, ret2 = post(staged_sig(3.35), paper=True)
    re_ = reentry(sg, True) or {}
    check("R6 a re-entry that fills is booked (paper, the market comes to it) and nothing else posts that day",
          got is not None and got[0] is not None and got[0] <= 3.52 + 1e-9 and re_.get("used") is True
          and ret2 == (None, "", 0) and not EE._RESTING,
          f"got {got} reentry {re_} ret2 {ret2} resting {list(EE._RESTING)}")


def r7():
    rb = EE._reentry_better
    c = {"occ": "TSLA  261218C00382500", "limit": 2.58, "right": "C", "strike": 382.5, "be": 385.08}
    p = {"occ": "QQQ   261222P00667000", "limit": 1.46, "right": "P", "strike": 667.0, "be": 665.54}
    cases = [
        (rb(c, "TSLA  261218C00382500", 2.57)[0], True), (rb(c, "TSLA  261218C00382500", 2.58)[0], False),
        (rb(c, "TSLA  261218C00382500", 2.60)[0], False), (rb(c, "TSLA  261218C00385000", 2.04)[0], False),
        (rb(c, "TSLA  261218C00380000", 4.00)[0], True), (rb(c, "TSLA  261218C00385000", 0.07)[0], True),
        (rb(c, "TSLA  261218P00382500", 1.00)[0], False), (rb(c, "garbage", 1.00)[0], False),
        (rb(c, "TSLA  261218P00400000", 1.00)[0], False),     # a put whose K - p (399) would "beat" 385.08: other right
        (rb(p, "QQQ   261222C00600000", 1.00)[0], False),     # a call whose K + p (601) would "beat" 665.54 for a put
        (rb(p, "QQQ   261222P00667000", 1.45)[0], True), (rb(p, "QQQ   261222P00668000", 2.40)[0], True),
        (rb(p, "QQQ   261222P00668000", 2.50)[0], False), (rb(p, "QQQ   261222P00666000", 0.40)[0], True),
    ]
    check("R7 _reentry_better: same contract strictly lower only; other strikes by breakeven (call K + p lower, put K - p "
          "higher); the other right / unreadable refused",
          all(a == b for a, b in cases), f"{[(i, a, b) for i, (a, b) in enumerate(cases) if a != b]}")


# 12-18 TSLA: every staged row the box logged 09:40:19-10:29:48 ET after the MATRIX_FAIL (its journal copy, control's
# ~/reviews/daily_brief/botlogs/2026-12-18/TSLA.journal.gz: "[armed] RunawayContinuation STAGED at the price S: ... FIRE
# TSLA 261218C<strike> m* .. limit <p>"), in time order, as strike:limit (all calls, expiry 2026-12-18).
TSLA_1218 = (
    "385:2.04 385:2.35 387.5:1.65 387.5:1.61 387.5:1.53 385:1.99 385:2.24 387.5:1.68 387.5:1.79 390:1.41 390:1.58 "
    "390:1.43 390:1.54 392.5:1.04 392.5:1.09 392.5:1.06 392.5:1.10 392.5:1.05 392.5:1.20 392.5:1.21 392.5:1.06 "
    "392.5:1.02 392.5:0.94 390:1.48 392.5:0.95 392.5:0.97 395:0.96 397.5:0.68 397.5:0.69 397.5:0.79 397.5:0.68 "
    "397.5:0.77 400:0.56 397.5:0.81 400:0.65 400:0.67 400:0.64 402.5:0.46 402.5:0.48 402.5:0.51 400:0.74 400:0.79 "
    "400:0.79 400:0.79 400:0.76 400:0.78 402.5:0.48 402.5:0.51 402.5:0.45 402.5:0.43 402.5:0.42 402.5:0.36 "
    "400:0.51 400:0.50 400:0.48 402.5:0.34 402.5:0.35 400:0.48 400:0.44 397.5:0.78 397.5:0.65 397.5:0.68 "
    "397.5:0.65 397.5:0.59 395:0.81 395:0.78 395:0.72 395:0.79 395:0.79 397.5:0.57 397.5:0.54 397.5:0.56 395:0.85 "
    "397.5:0.49 397.5:0.57 397.5:0.50 397.5:0.48 397.5:0.47 397.5:0.45 397.5:0.46 397.5:0.54 397.5:0.61 397.5:0.56 "
    "397.5:0.55 395:0.74 397.5:0.46 395:0.70 395:0.74 395:0.68 395:0.68 395:0.73 395:0.65 395:0.57 395:0.57 "
    "395:0.56 395:0.54 392.5:0.89 395:0.57 395:0.60 395:0.60 395:0.59 395:0.58 395:0.57 395:0.59 395:0.57 395:0.51 "
    "392.5:0.79 392.5:0.78 392.5:0.79 392.5:0.85 392.5:0.87 395:0.51 395:0.48 395:0.54 392.5:0.87 392.5:0.89 "
    "392.5:0.82 392.5:0.82 392.5:0.86 395:0.52 395:0.50 395:0.48 395:0.48 392.5:0.83 392.5:0.76 392.5:0.69 "
    "392.5:0.69 392.5:0.69 392.5:0.79 392.5:0.78 395:0.45 395:0.44 395:0.49 395:0.61 395:0.60 397.5:0.32 "
    "397.5:0.35 397.5:0.36 397.5:0.37 397.5:0.38 397.5:0.35 397.5:0.34 397.5:0.31 397.5:0.34 397.5:0.31 397.5:0.31 "
    "397.5:0.32 397.5:0.38 397.5:0.35 397.5:0.37 397.5:0.33 397.5:0.28 395:0.52 395:0.50 395:0.40 395:0.35 "
    "395:0.44 395:0.45 395:0.48 395:0.47 395:0.44 395:0.38 395:0.40 395:0.44 395:0.44 395:0.43 395:0.47 395:0.48 "
    "395:0.49 395:0.50 395:0.46 395:0.45 395:0.43 395:0.47 395:0.45 395:0.51 395:0.48 395:0.50 397.5:0.27 "
    "397.5:0.26 397.5:0.28 397.5:0.26 397.5:0.26 397.5:0.24 395:0.49 397.5:0.25 397.5:0.24 397.5:0.27 397.5:0.28 "
    "397.5:0.27 397.5:0.28 397.5:0.27 397.5:0.29 397.5:0.29 397.5:0.25 397.5:0.25 397.5:0.23 397.5:0.24 397.5:0.23 "
)


def _tsla_rows():
    return [(f"TSLA  261218C{int(round(float(k) * 1000)):08d}", float(px))
            for k, px in (t.split(":") for t in TSLA_1218.split())]


def r8():
    re_ = {"occ": "TSLA  261218C00382500", "limit": 2.58, "right": "C", "strike": 382.5, "be": 385.08}
    rows = _tsla_rows()
    ok_any = [r for r in rows if EE._reentry_better(re_, r[0], r[1])[0]]
    bes = [EE._be_of(o, px)[2] for o, px in rows]
    check(f"R8 12-18 TSLA replay: the {len(rows)} staged rows after the 382.5C @ 2.58 MATRIX_FAIL are all refused "
          f"(lowest breakeven {min(bes) if bes else None} > 385.08)",
          len(rows) == 199 and not ok_any and bes and abs(min(bes) - 386.99) < 1e-9,
          f"n {len(rows)} better {ok_any[:3]} min {min(bes) if bes else None}")
    print(f"        12-18 TSLA: {len(rows)} staged rows refused; lowest breakeven {min(bes):.2f} (needed < 385.08)")


def r9():
    reset()
    sg = fail_move()
    ok1 = EE._reentry_of(rk_of(sg)) is not None
    real = EE.now_et
    import datetime as _dt
    EE.now_et = lambda: H.ENTRY_ET + _dt.timedelta(days=1)
    try:
        ok2 = EE._reentry_of(rk_of(sg)) is None and reentry(sg) is None
    finally:
        EE.now_et = real
    reset()
    fail_move()
    park = staged_sig(3.60, strategy="PARK")
    park.staged = None
    ok3 = EE._move_of(rk_of(park), park) is None and EE._reentry_of(rk_of(park)) is None
    check("R9 a new ET day forgets the re-entry; PARK / an unstaged one-shot never get one", ok1 and ok2 and ok3,
          f"{ok1} {ok2} {ok3}")


def r10():
    src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    canc = src[src.index("def _cancel("):src.index("_TEND_LOCK = threading.Lock()")]
    askr = src[src.index("def _ask_cap_refused("):src.index("def _read_live_order(")]
    fail_blk = askr[askr.index("if len(mv[\"posts\"]) >= ARMED_MAX_POSTS:"):]
    ok_pins = (EE.ARMED_MAX_POSTS == 3 and "_note_matrix_fail(r.rk, mv[\"posts\"], r.occ, r.limit)" in canc
               and "spent = False if _fail else _spends(r, gone)" in canc
               and "_note_matrix_fail(rk, mv[\"posts\"], occ, limit)" in fail_blk
               and "_SPENT[rk] = {\"seen\": now_m, \"why\": \"MATRIX_FAIL\"}" not in fail_blk[:600])
    cfg = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    ok_knob = (not re.search(r"(environ|getenv)[^\n]*(REENTRY|RE_ENTRY)", src) and "REENTRY" not in cfg)
    check("R10 pins: ARMED_MAX_POSTS 3; the 3rd RAN and the 3rd refusal call _note_matrix_fail, neither spends; no env / "
          "config / configure.sh key", ok_pins and ok_knob, f"pins {ok_pins} knob {ok_knob}")


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised {type(exc).__name__}: {exc}", False)


def main():
    print("check_matrix_fail_reentry")
    if not HAVE:
        for n in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R10"):
            check(f"{n} (r219 re-entry not present)", False, "r218")
        print("RED — no _reentry_of / _reentry_better / _note_matrix_fail")
        return 1
    for fn in (r1, r2, r3, r4, r5, r6, r7, r8, r9, r10):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — a MATRIX_FAIL keeps the fire for ONE strictly better-priced re-entry; a fill latches; no chase")
    return 0


if __name__ == "__main__":
    sys.exit(main())
