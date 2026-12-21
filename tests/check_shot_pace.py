#!/usr/bin/env python3
"""
tests/check_shot_pace.py  v5.0
v5.0  2026-12-21  OTV5 r211 (ENTRY.13) — new. A RAPID SHOT GOES ON THE READ THAT SHOWS THE MISS, AND THE ROW IS KEYED BY THE
      FRESH S. The operator 2026-12-21: "it's important we figure that out. Today it was only one trade, in the future it
      will be more." The 12-21 diagnosis (CVX / TSLA paper, QQQ cash): r209's miss test was fast (_marks_row reached, the
      contract's chain_marks row written within 0.3 s of each quote), but paper _cancel slept in paper_fill.settle(wait=
      True) until the 2 s flush stored the cancel instant (CVX shot 3 2.3 s after a miss read at +0.2 s), live
      confirm_order_fill slept LIVE_FILL_POLL_SECONDS 2 s after a cancel not confirmed on its first re-read, and
      runaway_plan.fresh_obs keyed the posted row by the 2 s-flushed quote_series S (QQQ 09:42:00: S age 1.54 s, three
      steps off the pointer's row). execution/entry_engine v5.32 (_paper_race, _settle_priors, r.priors,
      SHOT_CANCEL_POLL_S), execution/order_confirm v5.4 (poll_s), strategy/runaway_plan v5.10 (fresh_obs + chain_marks).

On check_armed_fire's fixture (check_armed_matrix's scratch store and clock; the REAL plan builds, main's REAL stager
stages, fire_armed posts through a paper EntryEngine; the fixture clock's sleep advances it, so a wait shows as clock time):
  SP1 PAPER SHOT AT THE MISS READ: a chain_marks write with mark and ask above the resting limit -> the slice's tend posts
      the next shot with the clock advanced no more than LIVE_READ_WAIT_S (r209: + 2.5 s of settle per shot), twice;
      3 posts for the move
  SP2 THE CANCEL RACE IS STILL DECIDED - A TOUCH: a quote that reached shot 1 inside its window, stored only after shot 2
      went out -> while the flush has not stored shot 1's window nothing books; once it has, the next tend books SHOT 1's
      fill (its order id, at its limit), withdraws shot 2 as never posted (ledger "withdrawn", nothing booked for it), one
      "filled in its cancel race" line
  SP3 ... A MISS: no quote reached shot 1 -> once stored, its miss record (reason ONE_SHOT_GONE_SHOT, its order id) is
      written then and shot 2 keeps resting with no prior left; a non-shot cancel of a shot with an undecided prior
      settles it first (the old wait)
  SP4 LIVE SHOT CANCEL RE-READS AT SHOT_CANCEL_POLL_S: entry_engine._cancel passes poll_s = SHOT_CANCEL_POLL_S (0.25 s)
      for gone "SHOT" and None for every other cancel; order_confirm.confirm_order_fill on the misbehaving broker (a
      cancel read "Cancel Requested" once, then Cancelled): sleeps [0.25] with poll_s, [LIVE_FILL_POLL_SECONDS] without
  SP5 THE ROW IS KEYED BY THE FRESH S: a pointer fire with a 1.45 s-old quote_series S three+ steps off -> the posted row
      is the pointer's (lookup of the pointer mid), keyed "S" at the pointer's age, no MATRIX_DISAGREE (r209: the stale
      row and a disagreement)
  SP6 fresh_obs: the newer of chain_marks and quote_series per variable; a chain_marks row older than the newest
      quote_series event -> the quote_series value; a store with no chain_marks table -> quote_series as before
  SP7 ZERO BROKER CALLS ON PAPER, NOT A KNOB: SP1's paper shots reach no session / account; SHOT_CANCEL_POLL_S is a
      module float, in no config / configure.sh / ENV.md; confirm_order_fill's poll_s defaults to None
  SP8 THE REAL r211 LINES: _cancel's paper branch decides a SHOT on wait=not defer_miss; _rapid_shot hands the undecided
      window to the next shot; _tend's paper branch settles priors first
Born red on r209/r210: SP1 SP2 SP3 SP4 SP5 SP7 SP8 (SP6's fallback half passes there).
Run:  python3 tests/check_shot_pace.py
"""
import inspect
import os
import sqlite3
import sys
import tempfile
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
    import check_armed_fire as AF
except SystemExit:
    print("NOT RUN - tests/check_armed_fire could not import")
    sys.exit(2)
A, EE, RP, M, LE, PF = AF.A, AF.EE, AF.RP, AF.M, AF.LE, AF.PF
HAVE = hasattr(EE, "SHOT_CANCEL_POLL_S") and hasattr(EE, "_settle_priors")
T0 = A.T0
END = int(T0 // 60) * 60 + 60.0


def under(bid, ask, t, kt=None):
    c = A.db()
    c.execute("INSERT OR REPLACE INTO chain_marks VALUES (?,?,?,0,0,0,0,0,?)", (A.SYM, bid, ask, t))
    c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (t if kt is None else kt,))
    c.commit()
    c.close()


def opt_mark(sym, bid, ask, t):
    c = A.db()
    c.execute("UPDATE chain_marks SET bid = ?, ask = ?, updated_epoch = ? WHERE streamer_symbol = ?", (bid, ask, t, sym))
    c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (t,))
    c.commit()
    c.close()


def qs_row(sym, t, bid, ask):
    c = A.db()
    c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (sym, t, bid, ask))
    c.commit()
    c.close()


def fresh():
    AF.fresh_engine_state()
    RP.AUDIT.clear()


def fire():
    """a pointer fire at END + 0.1 (shot 1 resting); (m, eng, r1)."""
    fresh()
    m, ctx, u = AF.armed()
    under(336.04, 336.06, END + 0.02)
    AF.setup_clock(END + 0.1)
    RP.fire_armed(now=END + 0.1)
    eng = M.get_entry_engine(True)
    rs = list(EE._RESTING.values())
    return m, eng, (rs[0] if rs else None)


def miss(eng):
    """a chain_marks read 0.25 s on showing the resting shot missed; tend once. (clock advance in the tend, new r)."""
    r = list(EE._RESTING.values())[0]
    AF.setup_clock(A.CLOCK.t + 0.25)
    opt_mark(r.sym, round(r.limit + 0.04, 2), round(r.limit + 0.10, 2), A.CLOCK.t - 0.05)
    t0 = A.CLOCK.t
    EE.tend_resting(eng, fills_only=True)
    rs = list(EE._RESTING.values())
    return A.CLOCK.t - t0, (rs[0] if rs else None)


def main():
    if not HAVE:
        for n in ("SP1", "SP2", "SP3", "SP4", "SP5", "SP6", "SP7", "SP8"):
            check(f"{n} (r211 shot pace not present)", False, "r209 / r210")
        return 1
    real_rest = LE.rest_quote
    LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    RP.ARMED_ROW_LEAD = 0
    undo_resend = AF.resend_at_post()
    try:
        return _main()
    finally:
        undo_resend()
        RP.ARMED_ROW_LEAD = real_lead
        LE.rest_quote = real_rest
        fresh()


def _main():
    # ── SP1 + SP7a: the paper shot posts on the miss read, no flush wait, no broker call ───────────────────────────
    hits = []
    saved = (EE.get_session, EE.get_account)

    def boom(name):
        def f(*a, **k):
            hits.append(name)
            raise RuntimeError(name)
        return f
    EE.get_session, EE.get_account = boom("get_session"), boom("get_account")
    try:
        m, eng, r1 = fire()
        dts, posted = [], []
        for _ in range(2):
            dt, rn = miss(eng)
            dts.append(round(dt, 3))
            posted.append(rn is not None and int(getattr(rn, "shot_n", 0) or 0))
        mv = list(EE._MOVE_POSTS.values())
        n1 = len(mv[0]["posts"]) if mv else 0
    finally:
        EE.get_session, EE.get_account = saved
    check("SP1 PAPER SHOT AT THE MISS READ: each chain_marks miss -> the next shot posts in the same tend with the clock "
          f"advanced <= LIVE_READ_WAIT_S ({EE.LIVE_READ_WAIT_S} s), twice; 3 posts for the move",
          r1 is not None and posted == [2, 3] and all(d <= EE.LIVE_READ_WAIT_S + 1e-9 for d in dts) and n1 == 3,
          f"advance {dts} shots {posted} posts {n1}")

    # ── SP2: a touch inside shot 1's window, stored after shot 2 went out ────────────────────────────────────────────
    real_pft = PF._time
    PF._time = A.CLOCK                               # flushed_through's 1 h window on the fixture's clock
    booked = []
    try:
        m, eng, r1 = fire()
        eng._book_fill = lambda sig, px, oid, qty, n: booked.append((round(float(px), 2), str(oid)))
        L1, oid1, tp1 = r1.limit, r1.oid, r1.t_post
        dt, r2 = miss(eng)
        t_c1 = getattr(r1, "race_win", NS(t_cancel=None)).t_cancel
        qs_row(r1.sym, tp1 + 0.05, round(L1 - 0.05, 2), L1)              # it reached shot 1 (ask = its limit)
        AF.setup_clock(A.CLOCK.t + 0.25)
        AF.CAP.msgs.clear()
        EE.tend_resting(eng, fills_only=True)
        before = (list(booked), r2 is not None and EE._RESTING.get(r2.rk) is r2)
        qs_row(A.SYM, A.CLOCK.t, 336.04, 336.06)                         # the flush has stored past shot 1's cancel
        AF.setup_clock(A.CLOCK.t + 0.25)
        EE.tend_resting(eng, fills_only=True)
        mv = list(EE._MOVE_POSTS.values())
        wd = [e.get("withdrawn") for e in (mv[0]["posts"] if mv else [])]
        ok2 = (r2 is not None and t_c1 is not None and before == ([], True) and booked == [(round(L1, 2), oid1)]
               and not EE._RESTING and wd[:1] == [None] and bool(wd[1:2] and wd[1]) and AF.msgs("filled in its cancel race"))
    finally:
        PF._time = real_pft
    check("SP2 THE CANCEL RACE IS STILL DECIDED - A TOUCH: nothing books before the flush stores shot 1's window; then "
          "shot 1's fill books (its id, its limit), shot 2 is withdrawn as never posted",
          ok2, f"before {before} booked {booked} want {(round(L1, 2), oid1)} resting {len(EE._RESTING)} withdrawn {wd} "
               f"t_c1 {t_c1}")

    # ── SP3: no touch -> the deferred miss record; a non-shot cancel settles an undecided prior first ───────────────
    PF._time = A.CLOCK
    recs = []
    real_rec = PF.record

    def spy_rec(*a, **k):
        recs.append((str(k.get("order_id")), str(k.get("reason", ""))))
        return real_rec(*a, **k)
    PF.record = spy_rec
    try:
        m, eng, r1 = fire()
        eng._book_fill = lambda *a, **k: None
        oid1 = r1.oid
        dt, r2 = miss(eng)
        pre = [x for x in recs if x[0] == oid1]
        qs_row(A.SYM, A.CLOCK.t, 336.04, 336.06)
        AF.setup_clock(A.CLOCK.t + 0.25)
        EE.tend_resting(eng, fills_only=True)
        post = [x for x in recs if x[0] == oid1]
        ok3a = (r2 is not None and pre == [] and post == [(oid1, "ONE_SHOT_GONE_SHOT")]
                and EE._RESTING.get(r2.rk) is r2 and not getattr(r2, "priors", None))
        # a non-shot cancel (THESIS) of a shot with an undecided prior: the prior is decided first
        recs.clear()
        m, eng, r1 = fire()
        eng._book_fill = lambda *a, **k: None
        oid1 = r1.oid
        dt, r2 = miss(eng)
        pend = list(getattr(r2, "priors", None) or []) if r2 is not None else []
        EE._cancel(eng, r2, "THESIS")
        ok3b = (len(pend) == 1 and pend[0] is r1 and [x for x in recs if x[0] == oid1] == [(oid1, "ONE_SHOT_GONE_SHOT")]
                and not getattr(r2, "priors", None))
    finally:
        PF.record = real_rec
        PF._time = real_pft
    check("SP3 ... A MISS: once stored, shot 1's miss record (ONE_SHOT_GONE_SHOT, its id) is written then and shot 2 "
          "rests with no prior; a THESIS cancel of shot 2 decides the undecided prior first",
          ok3a and ok3b, f"pre {pre} post {post} a {ok3a} b {ok3b} pend {len(pend)}")

    # ── SP4: live SHOT cancel poll ──────────────────────────────────────────────────────────────────────────────────
    calls = []
    real_cof = EE.confirm_order_fill

    class Stop(Exception):
        pass

    def cap(*a, **k):
        calls.append(k.get("poll_s", "absent"))
        raise Stop()
    EE.confirm_order_fill = cap
    try:
        for g in ("SHOT", "THESIS", "RAN", "WINDOW"):
            r = NS(signal=NS(), live=True, session=None, account=None, placed=None, occ="X", limit=1.0, sym="",
                   t_post=0.0)
            try:
                EE._cancel(NS(), r, g, defer_miss=(g == "SHOT"))
            except Stop:
                pass
    finally:
        EE.confirm_order_fill = real_cof
    from execution import order_confirm as OC
    import config as _cfg
    from broker_harness import MisbehavingBroker
    from tastytrade.order import OrderStatus

    def run_cof(poll_s):
        b = MisbehavingBroker()
        b.cancel_mode = "pending"
        leg = NS(instrument_type=None, symbol="QQQ   261221P00676000", action="Buy to Open", quantity=1)
        resp = OC.sdk_result(b.place_order(None, NS(legs=[leg], price=-2.0), dry_run=False))
        placed = resp.order
        oid = placed.id
        real_get = b.get_order
        n = {"after": 0}

        async def get_order(session, o):
            if b.deleted:
                n["after"] += 1
                if n["after"] >= 2:
                    b.set_status(oid, OrderStatus.CANCELLED)
            return await real_get(session, o)
        b.get_order = get_order
        sl = []
        clk = NS(t=1000.0)
        fake = NS(monotonic=lambda: clk.t, time=lambda: clk.t,
                  sleep=lambda s: (sl.append(round(float(s), 3)), setattr(clk, "t", clk.t + float(s))))
        real_t = OC.time
        OC.time = fake
        try:
            kw = {} if poll_s is None else {"poll_s": poll_s}
            f = OC.confirm_order_fill(None, b, placed, [(leg.symbol, 1, +1)], what="test", deadline_s=0.0, **kw)
        finally:
            OC.time = real_t
        return sl, bool(getattr(f, "filled", True))
    try:
        sl_shot, f1 = run_cof(EE.SHOT_CANCEL_POLL_S)
        sl_def, f2 = run_cof(None)
        cof_err = ""
    except Exception as exc:                                    # noqa: BLE001
        sl_shot = sl_def = None
        f1 = f2 = True
        cof_err = f"{type(exc).__name__}: {exc}"
    dflt = float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0))
    check("SP4 LIVE SHOT CANCEL RE-READS AT SHOT_CANCEL_POLL_S: _cancel passes poll_s 0.25 for SHOT, None otherwise; "
          "confirm_order_fill sleeps [0.25] with it, [LIVE_FILL_POLL_SECONDS] without (a cancel read pending once)",
          calls == [EE.SHOT_CANCEL_POLL_S, None, None, None] and EE.SHOT_CANCEL_POLL_S == 0.25
          and sl_shot == [0.25] and sl_def == [round(dflt, 3)] and not f1 and not f2,
          f"poll_s {calls} sleeps shot {sl_shot} default {sl_def} filled {f1} {f2} {cof_err}")

    # ── SP5: the row is keyed by the fresh S ────────────────────────────────────────────────────────────────────────
    fresh()
    m, ctx, u = AF.armed()
    prow, _o = m.lookup(336.05)
    rows = m.rows_of(prow.occ) if prow is not None else []
    stale = None
    if prow is not None and prow in rows:
        i = rows.index(prow)
        far = [x for x in rows[i + 3:] if x.fire]
        stale = far[0].S if far else None
    if stale is not None:
        qs_row(A.SYM, END - 1.45, round(stale - 0.01, 4), round(stale + 0.01, 4))   # the 2 s flush's S, 1.55 s old
    under(336.04, 336.06, END + 0.02)
    AF.setup_clock(END + 0.1)
    AF.CAP.msgs.clear()
    d0 = RP.ARMED_STATS.get("disagree", 0)
    rec = RP.fire_armed(now=END + 0.1)
    ok5 = (stale is not None and rec is not None and rec.get("S") is not None and abs(rec["S"] - prow.S) < 1e-9
           and rec.get("keyed") == "S" and rec.get("key_age") is not None and rec["key_age"] <= 0.1 + 1e-9
           and RP.ARMED_STATS.get("disagree", 0) == d0 and not AF.msgs("MATRIX_DISAGREE"))
    check("SP5 THE ROW IS KEYED BY THE FRESH S: a 1.55 s-old quote_series S 3+ steps off -> the posted row is the "
          "pointer's, keyed S at the pointer's age, no MATRIX_DISAGREE",
          ok5, f"pointer row {prow and prow.S} stale S {stale} rec {rec and {k: rec.get(k) for k in ('S', 'keyed', 'key_age')}} "
               f"disagree {AF.msgs('MATRIX_DISAGREE')[:1]}")

    # ── SP6: fresh_obs sources ──────────────────────────────────────────────────────────────────────────────────────
    td = tempfile.mkdtemp(prefix="sp6_", dir=os.environ.get("TMPDIR") or None)
    p1, p2 = os.path.join(td, "a.db"), os.path.join(td, "b.db")
    c = sqlite3.connect(p1)
    c.executescript("CREATE TABLE quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, ask_price REAL);"
                    "CREATE TABLE chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, "
                    "gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL);")
    c.executemany("INSERT INTO quote_series VALUES (?,?,?,?)", [("U", 100.0, 9.99, 10.01), ("O", 100.0, 1.00, 1.02)])
    c.execute("INSERT INTO chain_marks VALUES ('U', 10.09, 10.11, 0,0,0,0,0, 101.5)")     # newer -> wins
    c.execute("INSERT INTO chain_marks VALUES ('O', 1.50, 1.52, 0,0,0,0,0, 99.0)")       # older -> quote_series
    c.commit()
    c.close()
    c = sqlite3.connect(p2)
    c.execute("CREATE TABLE quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, ask_price REAL)")
    c.executemany("INSERT INTO quote_series VALUES (?,?,?,?)", [("U", 100.0, 9.99, 10.01), ("O", 100.0, 1.00, 1.02)])
    c.commit()
    c.close()
    o1 = {k: (round(v, 4), t) for k, v, t in RP.fresh_obs("U", "O", 102.0, db_path=p1)}
    o2 = {k: (round(v, 4), t) for k, v, t in RP.fresh_obs("U", "O", 102.0, db_path=p2)}
    for p in (p1, p2):
        os.remove(p)
    os.rmdir(td)
    check("SP6 fresh_obs: the newer of chain_marks and quote_series per variable; an older chain_marks row or none -> "
          "quote_series as before",
          o1 == {"S": (10.1, 101.5), "mid": (1.01, 100.0)} and o2 == {"S": (10.0, 100.0), "mid": (1.01, 100.0)},
          f"with marks {o1} without {o2}")

    # ── SP7: not a knob ─────────────────────────────────────────────────────────────────────────────────────────────
    knob = []
    for f in ("config.py", "configure.sh", os.path.join("docs", "ENV.md")):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            knob += [f"{f}:SHOT_CANCEL" for _ in [0] if "SHOT_CANCEL" in open(p, encoding="utf-8").read()]
    sig = inspect.signature(OC.confirm_order_fill)
    check("SP7 ZERO BROKER CALLS ON PAPER, NOT A KNOB: SP1's paper shots reach no session / account; "
          "SHOT_CANCEL_POLL_S is a module float in no config / configure.sh / ENV.md; poll_s defaults to None",
          not hits and not knob and isinstance(EE.SHOT_CANCEL_POLL_S, float)
          and "poll_s" in sig.parameters and sig.parameters["poll_s"].default is None,
          f"hits {hits} knob {knob} sig {sig}")

    # ── SP8: the real r211 lines ────────────────────────────────────────────────────────────────────────────────────
    src_c, src_r, src_t = (inspect.getsource(EE._cancel), inspect.getsource(EE._rapid_shot),
                           inspect.getsource(EE._tend))
    check("SP8 THE REAL r211 LINES: a SHOT's paper race on wait=not defer_miss; the undecided window rides the next shot; "
          "_tend settles priors first",
          "_paper_race(r, t_end, wait=not defer_miss)" in src_c and "nxt.priors = pend" in src_r
          and "_settle_priors(eng, r, wait=False)" in src_t
          and "poll_s=SHOT_CANCEL_POLL_S if gone == \"SHOT\" else None" in src_c,
          "a line is missing")
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("GREEN" if not FAILED else f"RED — {len(FAILED)} failed: {FAILED}")
    sys.exit(rc)
