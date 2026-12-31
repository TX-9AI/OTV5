#!/usr/bin/env python3
"""
tests/check_runaway_entry_thesis.py  v5.4
v5.4  2026-12-31  OTV5 r247 (PARK.12) — E5 RE-POINTED, NOT WEAKENED: PARK's TIMEOUT still spends the fire, but r247's one
      PARK fallback appends why it did not post to the spent reason (this fixture's signal carries no CONT late-window
      deadline, so no fallback is posted); E5 reads PARK's reason by its prefix ONE_SHOT_GONE_TIMEOUT, exactly one spent
      pin. Every Runaway assertion is unchanged; the fallback's own gate is tests/check_park_ask_cap.py.
v5.3  2026-12-20  OTV5 r209 (ENTRY.12) — E1 RE-POINTED, NOT DROPPED: on the fresh 3.45 / 3.55 quote the staged fire posts the
      LIVE formula (runaway_plan.live_limit: min(mid + 0.5 x half, ask - 1 tick) = 3.52) in the same call, "capped no",
      still with one read_book + one fresh and zero rest_quote; the stale half (4.7 s: nothing posts, ASKCAP_REFUSED,
      not spent, zero broker calls, one read: the store's known_through never advances, so the bounded wait re-reads
      nothing) is unchanged.
v5.2  2026-12-18  OTV5 r208 (ENTRY.11; the operator 2026-12-18 "Yes": every staged Runaway post is capped at the live ask
      read at the post; never bid off a stale quote) — E1 RE-POINTED, NOT DROPPED: the staged fire on the same 4.7 s-old
      stored quote now posts NOTHING (live-ask cap refused: stale under lead_entry.fresh), with zero rest_quote calls,
      zero broker calls, ONE read_book + ONE fresh call, a MATRIX_MISS of kind ASKCAP_REFUSED on the move's post ledger,
      the fire NOT spent; the same staged signal priced 3.60 on a FRESH 3.45 / 3.55 quote posts 3.55 (capped at the live
      ask) IN THE SAME CALL (the clock does not move) with one read_book + one fresh and zero rest_quote; an unstaged
      fire on a fresh quote still takes no snapshot. E2-E7 unchanged.
v5.1  2026-12-17  OTV5 r205 (ARMED) — E1 / E2 RE-POINTED, NOT DROPPED: r205 takes r204's fire-time REST snapshot off the
      fire path (the brief's ruling 7: the snapshot is the plan's, at BUILD time only - strategy/runaway_plan._basis;
      a Runaway fire posts the plan's staged price). E1 now proves the fire posts WITHOUT a read: a staged Runaway
      signal on the same 4.7 s-old stream posts the staged limit IN THE SAME CALL (the clock does not move), ZERO
      rest_quote calls, ZERO lead_entry.read_book / fresh calls; an unstaged Runaway signal takes no snapshot either.
      E2 keeps its every assertion but the snapshot count, which is now ZERO (was one): a stale quote without a staged
      price -> no post, zero broker calls, the fire NOT spent, the LOG.8 notice, the stream wait exactly as PARK's.
      E3-E7 unchanged (rest_quote itself, B, C, D, the wiring).
v5.0  2026-12-16  OTV5 r204 (ENTRY.9) — new. THE RUNAWAY ONE-SHOT ENTERS ON ITS FIRE AND STAYS IN WHILE ITS THESIS HOLDS
      (execution/entry_engine v5.28, execution/lead_entry v5.3, strategy/runaway_plan v5.6; the operator order 2026-12-16
      18:46 ET). 12-16 UNH: the 50 accepted 09:41:03; no post (quote 4.7 s old); the next post cancelled ONE_SHOT_GONE_THESIS
      on a contract-gate flicker; the fire SPENT; the entry at 10:08:06.

Driven through the REAL EntryEngine._place_single_leg -> _oneshot_entry / tend_resting on check_mark_rapid's harness (fake
clock, scratch feed store, counting broker); lead_entry.rest_quote is the only stub where a REST read would go out.

  E1  (r208) a STAGED Runaway fire on a 4.7 s-old stored quote posts NOTHING (the live-ask cap refuses a stale quote; a
      MATRIX_MISS ASKCAP_REFUSED; not spent; zero rest_quote / broker calls); on a fresh quote it posts min(staged, live
      ask) IN THE SAME CALL (the clock does not move) with one read_book + one fresh and zero rest_quote; an unstaged
      Runaway fire on a fresh quote posts lead_limit and takes no snapshot
  E2  (r205) an unstaged Runaway fire on a stale quote (whatever a REST read would answer) -> no post, zero broker calls,
      the fire NOT spent, the LOG.8 notice, ZERO snapshots; PARK with a stale quote waits on the stream exactly as before
      and never takes a snapshot
  E3  (A) lead_entry.rest_quote itself: no open session -> refused with no login attempt; a reply slower than its bound ->
      refused within the bound; crossed / locked / zero-ask replies refused; a good reply -> (bid, ask) and its latency;
      REST_QUOTE_TIMEOUT_S 1.0, REST_QUOTE_STRATEGIES == ("RunawayContinuation",)
  E4  (B) a resting LIVE Runaway order whose plan stops asking: while the plan's thesis report holds, tend_resting never
      cancels it (past ASK_GRACE_S, one "thesis holds" line); the report turning false -> ONE_SHOT_GONE_THESIS with the
      plan's reason, the fire spent; no report for ASK_GRACE_S -> ONE_SHOT_GONE_UNASKED (spent); PARK (no thesis report)
      -> ONE_SHOT_GONE_THESIS as before
  E5  (C) a Runaway order cancelled ONE_SHOT_GONE_TIMEOUT or ONE_SHOT_GONE_RAN does NOT spend the fire: the next fire posts
      again (one working order at a time: never two resting); PARK's TIMEOUT still spends
  E6  (D) a PAPER one-shot BUY fills AT ITS LIMIT on the 3rd consecutive quote after the post whose mark <= limit (a mark
      above resets the count; 2 are not enough); an ask that touches first fills by the strict rule (never above the
      limit); a mark-hold fill is never better than the limit; live is not touched (a live resting order is not filled by
      the mark rule)
  E7  (B) WIRING: runaway_plan.prepare reports a lost thesis on each early return of the window / direction /
      re-validation / acceptance / held gates and a holding thesis right after the held check, before the contract pick
Born red on r203 (no thesis_note / rest_quote / _mark_hold): E1-E7.
Run:  python3 tests/check_runaway_entry_thesis.py   (needs the venv's tastytrade)
"""
import ast
import logging
import os
import sys
import time as _real_time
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
H = S.H                                     # the harness: clock, market, broker, records
EE, LE = H.EE, H.LE
HAVE = all(hasattr(EE, n) for n in ("thesis_note", "_THESIS", "_mark_hold")) and hasattr(LE, "rest_quote")
if not HAVE:
    print("RED - no thesis_note / _mark_hold / lead_entry.rest_quote (r203)")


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


def reset(start=H.ENTRY_ET):
    S.setup(start)
    for n in ("_THESIS", "_NOQUOTE"):
        getattr(EE, n, {}).clear()
    CAP.recs.clear()


def logs(needle):
    return [m for _, m in CAP.recs if needle in m]


class RestStub:
    def __init__(self, reply):
        self.reply, self.n = reply, 0

    def __call__(self, occ, timeout_s=None):
        self.n += 1
        return self.reply


def with_rest(reply):
    saved = getattr(LE, "rest_quote", None)
    stub = RestStub(reply)
    LE.rest_quote = stub
    return stub, (lambda: setattr(LE, "rest_quote", saved) if saved is not None else None)


def stale(bid, ask, age=4.7):
    H.set_quote(H.STREAM, bid, ask, epoch=H.CLOCK.time() - age)


def main():
    if not HAVE:
        for n in ("E1", "E2", "E3", "E4", "E5", "E6", "E7"):
            check(f"{n} (r204 ENTRY.9 not present)", False, "r203")
        return 1

    # ── E1 (r208: the staged fire is capped at the live ask read at the post; a stale quote posts nothing) ─────────
    reset()
    EE._MOVE_POSTS.clear()
    stale(3.40, 3.70)
    stub, undo = with_rest(((3.45, 3.55), 0.18))
    reads = {"read_book": 0, "fresh": 0}
    _rb, _fr = LE.read_book, LE.fresh

    def _cnt(n, f):
        def g(*a, **k):
            reads[n] += 1
            return f(*a, **k)
        return g

    def staged_sig(limit):
        sg = H.signal(H.contract(3.40, 3.70))
        sg.staged = NS(limit=limit, book=NS(sym=H.STREAM, bid=3.45, ask=3.60, q_rx=H.CLOCK.time(),
                                            known=H.CLOCK.time(), delta=0.0, gamma=0.0, u=None, u_at_q=None, v=0.0,
                                            atr_s=None), why="ARMED row S 13.00 (test)", lwhy="staged", S=13.0,
                       m_star=limit, ask_cap=3.60)
        return sg
    LE.read_book, LE.fresh = _cnt("read_book", _rb), _cnt("fresh", _fr)
    b = H.CountingBroker()
    try:
        with H.bind(b, EE):
            sg = staged_sig(3.55)
            r_st = EE.EntryEngine(paper_trading=False)._place_single_leg(sg, 1)
    finally:
        LE.read_book, LE.fresh = _rb, _fr
    rk = ("L",) + EE._pin_id(sg)
    led = (EE._MOVE_POSTS.get(rk) or {}).get("posts") or []
    ok_stale = (r_st == (None, "", 0) and stub.n == 0 and b.n["place"] == 0 and sum(b.n.values()) == 0
                and reads == {"read_book": 1, "fresh": 1} and rk not in EE._SPENT and not EE._RESTING
                and len(led) == 1 and "stale" in str(led[0].get("refused")) and (led[0].get("miss") or {}).get("kind")
                == "ASKCAP_REFUSED" and logs("live-ask cap refused"))
    reset()
    EE._MOVE_POSTS.clear()
    H.set_quote(H.STREAM, 3.45, 3.55)
    reads = {"read_book": 0, "fresh": 0}
    LE.read_book, LE.fresh = _cnt("read_book", _rb), _cnt("fresh", _fr)
    b = H.CountingBroker()
    want = 3.52                 # r209: the live formula on 3.45 / 3.55 (min(3.50 + 0.025 -> 3.52, 3.54)), not the cap
    try:
        with H.bind(b, EE):
            sg = staged_sig(3.60)
            t0 = H.CLOCK.t
            r = EE.EntryEngine(paper_trading=False)._place_single_leg(sg, 1)
            t1 = H.CLOCK.t
    finally:
        undo()
        LE.read_book, LE.fresh = _rb, _fr
    posted = H.posts(b)
    ok1 = (ok_stale and stub.n == 0 and b.n["place"] == 1 and t1 == t0 and posted and abs(posted[0] - want) < 1e-9
           and reads == {"read_book": 1, "fresh": 1} and not logs("REST snapshot")
           and any("(live formula), capped no" in x for x in logs("ASK CAP")))
    EE._RESTING.clear()
    EE._MOVE_POSTS.clear()
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    stub2, undo = with_rest(((9.0, 9.1), 0.1))
    b2 = H.CountingBroker()
    try:
        with H.bind(b2, EE):
            EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.45, 3.55)), 1)
    finally:
        undo()
    check("E1 (r208) a STAGED Runaway fire on a 4.7 s-old quote posts NOTHING (live-ask cap: stale; ASKCAP_REFUSED miss; "
          "not spent; zero REST / broker calls); on a fresh quote it posts (r209) the live formula 3.52 in the same call "
          "with one read_book + one fresh and zero rest_quote; an unstaged fire on a fresh quote takes no snapshot",
          ok1 and stub2.n == 0 and b2.n["place"] == 1,
          f"stale ok {ok_stale} ret {r_st} ledger {led} | rest {stub.n} reads {reads} place {b.n} t {t0}->{t1} "
          f"posted {posted} want {want} | fresh rest {stub2.n} place {b2.n}")
    EE._RESTING.clear()
    EE._MOVE_POSTS.clear()

    # ── E2 ─────────────────────────────────────────────────────────────────────
    bad = {}
    for label, reply in (("no reply", (None, "REST quote failed after 1.00 s (TimeoutError: )")),
                         ("crossed", (None, "REST quote unusable (3.6 / 3.5, 0.10 s)"))):
        reset()
        stale(3.40, 3.70)
        stub, undo = with_rest(reply)
        b = H.CountingBroker()
        try:
            with H.bind(b, EE):
                eng = EE.EntryEngine(paper_trading=False)
                eng._timing_fire = lambda s: None
                eng._book_fill = lambda *a, **k: None
                from utils import blind_reacquire as BR
                oh, BR.hold = BR.hold, (lambda *a, **k: "")
                try:
                    out = eng.enter(H.signal(H.contract(3.40, 3.70)), NS(contracts=1))
                finally:
                    BR.hold = oh
        finally:
            undo()
        if not (out is None and b.calls() == 0 and not EE._SPENT and not EE._RESTING and stub.n == 0   # r205: no snapshot
                and logs("no entry - BUY not posted, no fresh quote")):
            bad[label] = (out, b.n, dict(EE._SPENT), stub.n, CAP.recs[-3:])
    reset()
    stale(3.40, 3.70, age=10.0)
    stub, undo = with_rest(((3.45, 3.55), 0.1))
    b = H.CountingBroker()
    try:
        with H.bind(b, EE):
            r = EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(3.40, 3.70), "PARK"), 1)
    finally:
        undo()
    park_ok = r == (None, "", 0) and stub.n == 0 and H.CLOCK.t >= LE.FRESH_WAIT_S - 1e-6 and b.calls() == 0
    check("E2 (r205) an unstaged Runaway fire on a stale quote -> no post, zero broker calls, the fire NOT spent, the "
          "LOG.8 notice, ZERO snapshots (whatever REST would answer); PARK on a stale quote waits FRESH_WAIT_S on the "
          "stream and takes no snapshot",
          not bad and park_ok, f"{bad} park={r} rest={stub.n} t={H.CLOCK.t} calls={b.n}")

    # ── E3 ─────────────────────────────────────────────────────────────────────
    import asyncio
    import data.tasty_client as TC
    import tastytrade.market_data as TMD
    real_rq = LE.rest_quote
    saved_sess, saved_gmd = TC._session, TMD.get_market_data
    res = {}
    try:
        TC._session = None
        logins = []
        saved_cs = TC._create_session
        TC._create_session = lambda: logins.append(1) or (_ for _ in ()).throw(RuntimeError("login"))
        res["no session"] = (real_rq("UNH   261218C00340000"), list(logins))
        TC._create_session = saved_cs
        TC._session = NS(fake=True)

        def gmd(reply, delay=0.0):
            async def f(session, symbol, itype):
                if delay:
                    await asyncio.sleep(delay)
                return NS(bid=reply[0], ask=reply[1])
            return f
        TMD.get_market_data = gmd((3.70, 4.10))
        res["good"] = real_rq("UNH   261218C00340000")
        TMD.get_market_data = gmd((3.70, 4.10), delay=3.0)
        w0 = _real_time.time()
        res["slow"] = (real_rq("UNH   261218C00340000", timeout_s=0.3), _real_time.time() - w0)
        for lab, q in (("crossed", (4.2, 4.1)), ("locked", (4.1, 4.1)), ("zero ask", (0.0, 0.0)),
                       ("missing", (None, 4.1))):
            TMD.get_market_data = gmd(q)
            res[lab] = real_rq("UNH   261218C00340000")
    finally:
        TC._session, TMD.get_market_data = saved_sess, saved_gmd
    ok3 = (res["no session"][0][0] is None and "no TastyTrade session" in res["no session"][0][1]
           and not res["no session"][1] and res["good"][0] == (3.70, 4.10) and 0 <= res["good"][1] < 1.0
           and res["slow"][0][0] is None and res["slow"][1] < 0.9
           and all(res[k][0] is None for k in ("crossed", "locked", "zero ask", "missing"))
           and LE.REST_QUOTE_TIMEOUT_S == 1.0 and LE.REST_QUOTE_STRATEGIES == ("RunawayContinuation",))
    check("E3 (A) rest_quote: no open session -> refused, no login; slower than its bound -> refused inside it; crossed / "
          "locked / zero / missing refused; a good reply -> (bid, ask), latency; 1.0 s, Runaway only", ok3, f"{res}")

    # ── E4 ─────────────────────────────────────────────────────────────────────
    def rest_live(strategy="RunawayContinuation", thesis=True):
        """a LIVE one-shot resting on a static book under its limit's reach; returns (broker, engine)."""
        reset()
        b = H.CountingBroker()
        eng = EE.EntryEngine(paper_trading=False)
        eng._book_fill = lambda *a, **k: None
        eng._window_open = lambda name: (True, "")              # PARK's own window is 11:01-11:03: held open here
        sig = H.signal(H.contract(3.40, 3.70), strategy)
        if thesis is not None and strategy == "RunawayContinuation":
            EE.thesis_note(strategy, "short", True, "the 50 accepted and held (test)")
        with H.bind(b, EE):
            H.CLOCK.market = H.Market(b, [(0, 3.40, 3.70)])
            eng._place_single_leg(sig, 1)
        return b, eng, sig

    def tick(b, eng, secs, every=5.0, report=None):
        n = int(secs / every)
        with H.bind(b, EE):
            for _ in range(n):
                H.CLOCK.sleep(every)
                if report is not None:
                    report()
                eng.tend_resting()

    res4 = {}
    b, eng, sig = rest_live()
    tick(b, eng, 40, report=lambda: EE.thesis_note("RunawayContinuation", "short", True, "the 50 held (test)"))
    res4["holds"] = (b.n["delete"], len(EE._RESTING), len(logs("its thesis holds")))
    tick(b, eng, 10, report=lambda: EE.thesis_note("RunawayContinuation", "short", False, "the 50 191.62 is not held now"))
    res4["lost"] = (b.n["delete"], len(EE._RESTING), [v["why"] for v in EE._SPENT.values()],
                    bool(logs("ONE_SHOT_GONE_THESIS (the 50 191.62 is not held now)")))
    b, eng, sig = rest_live()
    tick(b, eng, 25)                                            # no report after the post
    res4["unasked"] = (b.n["delete"], [v["why"] for v in EE._SPENT.values()])
    b, eng, sig = rest_live("PARK", thesis=None)
    tick(b, eng, 25)
    res4["park"] = (b.n["delete"], [v["why"] for v in EE._SPENT.values()])
    ok4 = (res4["holds"] == (0, 1, 1) and res4["lost"][:3] == (1, 0, ["ONE_SHOT_GONE_THESIS"]) and res4["lost"][3]
           and res4["unasked"] == (1, ["ONE_SHOT_GONE_UNASKED"]) and res4["park"] == (1, ["ONE_SHOT_GONE_THESIS"]))
    check("E4 (B) a resting Runaway order is never cancelled while the plan's thesis report holds (40 s, the plan not "
          "asking; one 'thesis holds' line); a lost thesis -> THESIS with the plan's reason (spent); no report -> "
          "UNASKED (spent); PARK -> THESIS as before", ok4, f"{res4}")

    # ── E5 ─────────────────────────────────────────────────────────────────────
    res5 = {}
    b, eng, sig = rest_live()
    tick(b, eng, 65, report=lambda: EE.thesis_note("RunawayContinuation", "short", True, "held"))
    res5["timeout"] = (b.n["delete"], dict(EE._SPENT), len(EE._RESTING))
    with H.bind(b, EE):
        eng._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)
    res5["again"] = (b.n["place"], len(EE._RESTING))
    with H.bind(b, EE):
        eng._place_single_leg(H.signal(H.contract(3.40, 3.70)), 1)   # the same fire asks again: tends, never a 2nd
    res5["one working"] = (b.n["place"], len(EE._RESTING))
    # RAN: the book runs far above the limit
    b, eng, sig = rest_live()
    with H.bind(b, EE):
        H.CLOCK.market = H.Market(b, [(0, 3.40, 3.70), (2.0, 4.60, 4.80)])
    EE.thesis_note("RunawayContinuation", "short", True, "held")
    tick(b, eng, 5, report=lambda: EE.thesis_note("RunawayContinuation", "short", True, "held"))
    res5["ran"] = (b.n["delete"], dict(EE._SPENT), bool(logs("ONE_SHOT_GONE_RAN")))
    b, eng, sig = rest_live("PARK", thesis=None)
    with H.bind(b, EE):
        for _ in range(13):
            H.CLOCK.sleep(5.0)
            eng._place_single_leg(sig, 1)                       # PARK keeps asking: its TIMEOUT
    res5["park"] = [v["why"] for v in EE._SPENT.values()]
    ok5 = (res5["timeout"][0] == 1 and not res5["timeout"][1] and res5["timeout"][2] == 0
           and res5["again"] == (2, 1) and res5["one working"] == (2, 1)
           and res5["ran"][0] == 1 and not res5["ran"][1] and res5["ran"][2]
           and len(res5["park"]) == 1 and str(res5["park"][0]).startswith("ONE_SHOT_GONE_TIMEOUT"))
    check("E5 (C) a Runaway TIMEOUT / RAN cancel does NOT spend the fire: the next fire posts again (one working order "
          "at a time); PARK's TIMEOUT still spends", ok5, f"{res5}")

    # ── E6 ─────────────────────────────────────────────────────────────────────
    def paper(path, n_reads=6):
        reset()
        m0 = S.last_id()
        b = H.CountingBroker()
        with H.bind(b, EE):
            H.CLOCK.market = S.Tape(b, path, touch=None)
            eng = EE.EntryEngine(paper_trading=True)
            r = eng._place_single_leg(H.signal(H.contract(path[0][1], path[0][2])), 1)
            lim = list(EE._RESTING.values())[0].limit if EE._RESTING else None
            got = None
            booked = []
            eng._book_fill = lambda sig, px, *a, **k: booked.append(float(px))
            for _ in range(n_reads):
                if r is not None and r[0] is not None:
                    got = (r[0], H.CLOCK.t)
                    break
                H.CLOCK.sleep(1.5)
                EE.tend_resting(eng, fills_only=True)
                if booked:
                    got = (booked[0], H.CLOCK.t)
                    break
        EE._RESTING.clear()
        return lim, got, S.rows_since(m0)
    # the post on 3.40 / 3.70 (limit ~3.55-3.60); then quotes whose mid stays <= limit with the ask above it
    lim, got, rows = paper([(0, 3.40, 3.70), (0.5, 3.40, 3.68), (2.0, 3.41, 3.68), (3.5, 3.40, 3.69),
                            (5.0, 3.42, 3.68)])
    held_ok = (lim is not None and got is not None and abs(float(got[0]) - lim) < 1e-9
               and any("mark-hold fill" in str(x.get("detail", "")) for x in rows))
    lim2, got2, _r2 = paper([(0, 3.40, 3.70), (0.5, 3.40, 3.68), (2.0, 3.41, 3.68), (3.5, 3.80, 4.10),
                             (5.0, 3.80, 4.10), (6.5, 3.80, 4.10)])
    reset_ok = got2 is None
    lim3, got3, rows3 = paper([(0, 3.40, 3.70), (0.5, 3.10, 3.40)])
    touch_ok = got3 is not None and float(got3[0]) <= lim3 + 1e-9 and any("strict fill" in str(x.get("detail", ""))
                                                                          for x in rows3)
    hold_bad = []
    for b_, a_ in ((3.40, 3.68), (3.10, 3.62), (3.00, 3.80)):
        r_ = NS(limit=3.55)
        h_ = EE._mark_hold(r_, [(1.0, b_, a_), (2.0, b_, a_), (3.0, b_, a_)])
        if ((b_ + a_) / 2 <= 3.55) != (h_ is not None):
            hold_bad.append((b_, a_, h_))
    # live: a live resting order is never filled by the mark rule (only the broker fills it)
    b, eng, sig = rest_live()
    with H.bind(b, EE):
        H.CLOCK.market = H.Market(b, [(0, 3.40, 3.70), (0.5, 3.40, 3.68)])
    tick(b, eng, 10, report=lambda: EE.thesis_note("RunawayContinuation", "short", True, "held"))
    live_ok = len(EE._RESTING) == 1
    check("E6 (D) paper BUY fills AT its limit on the 3rd consecutive mark <= limit (not before; a mark above resets); an "
          "ask touch first fills strictly (<= limit); live is never filled by the mark rule",
          held_ok and reset_ok and touch_ok and not hold_bad and live_ok and EE.ENTRY_MARK_HOLDS == 3,
          f"held lim={lim} got={got} | reset got={got2} | touch lim={lim3} got={got3} | hold_bad={hold_bad} "
          f"live={live_ok}")
    EE._RESTING.clear()

    # ── E7 ─────────────────────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "strategy", "runaway_plan.py")).read()
    tree = ast.parse(src)
    prep = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "prepare"][0]
    seg = ast.get_source_segment(src, prep)
    want = ["the clock could not be read", "entry cutoff", "before the entry window", "no break direction",
            "_thesis(direction, False, why_not)", "is not accepted", "is not held now", "_thesis(direction, True"]
    pos = [seg.find(w) for w in want]
    pick = seg.find("gamma_leverage_pick(")
    ok7 = all(p >= 0 for p in pos) and pos[-1] < pick and pos[-2] < pos[-1]
    check("E7 (B) runaway_plan.prepare reports a lost thesis on each early return (window, direction, re-validation, "
          "not accepted, not held) and a holding thesis right after the held check, before the contract pick",
          ok7, f"{dict(zip(want, pos))} pick {pick}")
    print(f"\n{'GREEN' if not FAILED else 'RED'} — 7 checks, {len(FAILED)} failed")
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
