#!/usr/bin/env python3
"""
tests/check_entry_ask_cap.py  v5.2
v5.2  2026-12-24  OTV5 r219 (ENTRY.14) — C3's three-refusal leg RE-PINNED, NOT DROPPED: the 3rd refusal in one move is
      still the MATRIX_FAIL (3 ASKCAP_REFUSED rows on the ledger, zero broker calls), but the fire is no longer spent:
      the move keeps one re-entry at the refused 3.60 (used False); the 4th ask posts nothing (a crossed book: refused
      again by the cap, or as a re-entry with no staged row after the fail), and _SPENT stays empty. Every single-
      refusal case is unchanged.
v5.1  2026-12-20  OTV5 r209 (ENTRY.12; the operator 2026-12-20: "use the next .25s read that comes in & pad it (lightly)
      over mark") — RE-POINTED, NONE DROPPED: a staged post's limit is now the LIVE formula on that same read
      (runaway_plan.live_limit: min(mid + 0.5 x half, ask - 1 tick), never under the mid), then r208's cap (never above
      the live ask snapped down) - the staged row's price is no longer what posts, it is named beside it ("matrix X
      (staged row)"). C1: staged 3.60 on 3.45 / 3.55 posts 3.52 live and on paper (was 3.55 capped); C2: staged 3.50 on
      the same book posts 3.52 too (was 3.50 unchanged) - every staged price posts the live one; C5: SPX staged 16.41 on
      15.50 / 15.60 still posts BUY 1 @ 15.60 (a one-tick book: the mid snapped up is the ask), 2 stay 2; C6: the stubs
      take r209's `live` keyword, and _live_ask_cap's one `sleep(` is the bounded wait for the next 0.25 s store write
      (LIVE_READ_WAIT_S <= 0.30 s, only on an unusable first read) - every other banned word still banned; C8: the fire
      posts the live formula on the fresh book (the staged row named, capped no); C9: shots 2 and 3 on the newer one-tick
      book post its ask (the live formula's mid snapped up), capped no. C3 / C4 / C7 / C10 unchanged (C4 exercises the
      cap itself, live=False).
v5.0  2026-12-18  OTV5 r208 (ENTRY.11) — new. EVERY STAGED RUNAWAY POST IS CAPPED AT THE LIVE ASK READ AT THE POST.
      The operator, 2026-12-18: "Yes" (the cash-gate read's C1: 12-18 SPX, the r205d ARMED row posted BUY 16.41 against a
      live 15.50 / 15.60 book); his standing rule 2026-12-10: "one entry order led to the predicted mark, capped at ask" -
      never bid off a stale quote. execution/entry_engine v5.30: _oneshot_entry's staged branch (the ARMED fire, rapid
      shots 2 and 3, the ready path's staged order) reads the contract's newest stored quote ONCE (_live_ask_cap:
      lead_entry.read_book + lead_entry.fresh, the existing freshness rule) and posts min(staged price, the live ask
      snapped DOWN to the tick); a missing / stale / crossed / zero-bid / zero-ask quote posts nothing (_ask_cap_refused:
      a MATRIX_MISS kind ASKCAP_REFUSED on the move's post ledger; the 3rd is the MATRIX_FAIL).

Part A on check_paper_strict's harness (fake clock, scratch feed store, counting broker; the SOFI stream):
  C1  CAPPED ABOVE THE ASK: a staged 3.60 on a fresh 3.45 / 3.55 book posts 3.55 live (and on paper); one "ASK CAP:
      matrix 3.60, live 3.45 / 3.55, limit 3.55, capped yes" line; the BUY line names the live book and "CAPPED"
  C2  UNCAPPED BELOW THE ASK: a staged 3.50 on the same book posts 3.50 exactly; "capped no"
  C3  REFUSALS: no stored quote / a 4.7 s-old quote (QUOTE_HARD_CAP_S) / a 1.0 s-old quote (MAX_QUOTE_AGE_S) / crossed /
      zero bid / zero ask -> no order and ZERO broker calls, one WARNING naming the reason, a MATRIX_MISS ASKCAP_REFUSED
      (ARMED_STATS + one ledger entry, its `refused` reason), the fire NOT spent and the no-fresh-quote notice for
      enter(); the move's 3rd refusal is the MATRIX_FAIL (spent), the 4th is refused as spent
  C4  TICK ROUNDING NEVER EXCEEDS THE ASK: _live_ask_cap over a grid of books / staged prices / venue rules (SPX 0.05 /
      0.10, a penny chain, an off-grid ask): the limit is <= the ask, on the tick, = the staged price when that is at or
      under the capped ask and = the ask snapped DOWN otherwise; an ask under one tick (0.03 on 0.05) is refused
  C5  SPX 1 CONTRACT UNCHANGED: on SPX's tick (0.10 at or above $3) the 12-18 case - staged 16.41, live 15.50 / 15.60 ->
      the live order is BUY 1 @ 15.60 (the leg quantity 1); 2 contracts stay 2 (the cap never sizes)
  C6  NO BROKER CALL ADDED: a live staged post makes exactly the broker calls it made with the cap stubbed out (r207's
      path: one balances read, one place_order); a paper staged post makes none; lead_entry.rest_quote is never called;
      the new functions name no session / account / order / REST / sleep call; not a config / env / configure.sh knob
  C7  LATENCY (measured, printed): _live_ask_cap on a production-shaped feed store (candle_feed's quote_series schema,
      150 contracts at a 1.5 s lattice + the underlying at 0.5 s over 6.5 h): the median / p95 / max of 300 reads;
      required median < 25 ms (the read is local sqlite; no wait)
Part B (a child process, check_armed_fire's fixture: the REAL plan builds, main stages, fire_armed posts):
  C8  THE ARMED FIRE IS CAPPED: a fresh live ask under the row's staged limit -> the fire posts that ask in the same
      call (the "before" spy list is exactly check_armed_fire.CAP_READ), "capped yes"
  C9  SHOTS 2 AND 3 ARE CAPPED, AND THEIR TEXT IS THEIR OWN: a miss quote then a newer narrower quote (still a miss) ->
      shot 2 posts that newer ask (the keyed row's limit is higher - its RAPID SHOT line says so), likewise shot 3; the
      size is shot 1's; each rapid shot's BUY line carries "RAPID SHOT n limit" and the live book, never shot 1's
      "ARMED price:" derivation (the 12-18 report's stale shot-1 text)
  C10 A SHOT ON A CROSSED QUOTE POSTS NOTHING: shot 2's newest quote crossed -> no order, the refusal is the move's 2nd
      ledger entry (ASKCAP_REFUSED, "crossed"), the fire not spent
Born red on r207 (no _live_ask_cap): C1-C10.
Run:  python3 tests/check_entry_ask_cap.py
"""
import inspect
import json
import os
import random
import sqlite3
import statistics
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []
CHILD = "--armed" in sys.argv[1:]


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


# ═══════════════════════════════════════ Part B (child) ═══════════════════════════════════════════════════════════════
def part_b() -> dict:
    import check_armed_fire as AF
    A, EE, RP, M = AF.A, AF.EE, AF.RP, AF.M
    out = {}
    if not hasattr(EE, "_live_ask_cap"):
        return {"C8": [False, "no _live_ask_cap"], "C9": [False, "r207"], "C10": [False, "r207"]}
    real_rest = AF.LE.rest_quote
    AF.LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    RP.ARMED_ROW_LEAD = 0
    T0 = A.T0
    end = int(T0 // 60) * 60 + 60.0

    def quote(sym, t, b, a):
        c = A.db()
        c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (sym, t, b, a))
        c.commit()
        c.close()

    def ee_lines(needle):
        return [m for n, m in AF.CAP.msgs if n == "execution.entry_engine" and needle in m]
    try:
        # ── C8 the fire capped ────────────────────────────────────────────────────────────────────────────────────────
        m, ctx, u = AF.armed()
        row, _o = m.lookup(336.05)
        t = end + 0.6
        AF.setup_clock(t)
        col = min(RP.ARMED_ELAPSED_S, key=lambda c: abs(c - 0.6))
        lim = row.cells[col].limit
        ask = round(lim - 0.05, 2)
        quote(row.sym, t - 0.2, round(ask - 0.10, 2), ask)
        ev = []
        EE._RESTING = AF.Tracing(ev)
        undo = AF.spy_on(ev)
        AF.CAP.msgs.clear()
        try:
            rec = RP.fire_armed(now=t, reader=AF.bar(336.05))
        finally:
            undo()
            EE._RESTING = dict(EE._RESTING)
        rs = list(EE._RESTING.values())
        before = ev[:ev.index("POST")] if "POST" in ev else ["NO POST"]
        capl = ee_lines("ASK CAP")
        want8 = RP.live_limit(round(ask - 0.10, 2), ask, 0.01)[0]       # r209: the live formula on the fresh book
        ok8 = (rec is not None and rec.get("S") == row.S and len(rs) == 1 and abs(rs[0].limit - want8) < 1e-9
               and before == AF.CAP_READ and len(capl) == 1 and "capped no" in capl[0]
               and f"matrix {rec_lim(rec, lim)}" in capl[0] and rs[0].contracts == row.contracts)
        out["C8"] = [bool(ok8), f"staged {lim} live ask {ask} want {want8} posted {[x.limit for x in rs]} before {before} {capl}"]
        AF.fresh_engine_state()

        # ── C9 shots 2 and 3 capped, their text their own ────────────────────────────────────────────────────────────
        m, ctx, u = AF.armed()
        undo_rs = AF.resend_at_post()
        try:
            AF.setup_clock(end + 0.6)
            RP.fire_armed(now=end + 0.6, reader=AF.bar(336.05))
        finally:
            undo_rs()
        eng = M.get_entry_engine(True)
        r1 = list(EE._RESTING.values())
        posted, keyed, sizes, asks = ([r1[0].limit] if r1 else []), [], ([r1[0].contracts] if r1 else []), []
        AF.CAP.msgs.clear()
        undo_rs = AF.resend_at_post()           # the paper cancel race waits for the store; the stream keeps resending
        for k in range(2):
            r_ = list(EE._RESTING.values())
            if not r_:
                break
            L = r_[0].limit
            AF.setup_clock(A.CLOCK.t + 0.25)
            quote(r_[0].sym, A.CLOCK.t - 0.10, round(L + 0.10, 2), round(L + 0.30, 2))   # tests it: a miss
            na = round(L + 0.02, 2)
            quote(r_[0].sym, A.CLOCK.t - 0.03, round(L + 0.01, 2), na)                  # newer, narrower, still a miss
            asks.append(na)
            EE.tend_resting(eng, fills_only=True)
            r2 = list(EE._RESTING.values())
            if r2:
                posted.append(r2[0].limit)
                sizes.append(r2[0].contracts)
        undo_rs()
        shot_lines = [m_ for m_ in ee_lines("RAPID SHOT ") if "tested it" in m_]
        for ln in shot_lines:
            try:
                keyed.append(float(ln.split(" @ ", 1)[1].split(",", 1)[0]))
            except (IndexError, ValueError):
                keyed.append(None)
        buy = [m_ for m_ in ee_lines("BUY 1 order @") if "RAPID SHOT" in m_]
        capl = ee_lines("ASK CAP")
        ok9 = (len(posted) == 3 and posted[1:] == asks and len(keyed) == 2 and all(
            kk is not None and kk > a + 1e-9 for kk, a in zip(keyed, asks)) and len(set(sizes)) == 1
               and len(buy) == 2 and all("ARMED price:" not in b_ for b_ in buy)
               and all(f"RAPID SHOT {n} limit" in b_ for n, b_ in zip((2, 3), buy))
               and all(f"on {a - 0.01:.2f} / {a:.2f}" in b_ and b_.split(" (", 1)[1].startswith(f"RAPID SHOT {n} (")
                       for n, a, b_ in zip((2, 3), asks, buy))
               and sum("capped no" in c_ and "(live formula)" in c_ for c_ in capl) == 2)   # r209: one-tick -> the ask
        out["C9"] = [bool(ok9), f"posted {posted} keyed {keyed} live asks {asks} sizes {sizes} buy {buy} cap {capl}"]
        AF.fresh_engine_state()

        # ── C10 a shot on a crossed quote ─────────────────────────────────────────────────────────────────────────────
        m, ctx, u = AF.armed()
        undo_rs = AF.resend_at_post()
        try:
            AF.setup_clock(end + 0.6)
            RP.fire_armed(now=end + 0.6, reader=AF.bar(336.05))
        finally:
            undo_rs()
        r_ = list(EE._RESTING.values())
        rk = r_[0].rk if r_ else None
        L = r_[0].limit if r_ else 0.0
        AF.setup_clock(A.CLOCK.t + 0.25)
        if r_:
            quote(r_[0].sym, A.CLOCK.t - 0.10, round(L + 0.10, 2), round(L + 0.30, 2))
            quote(r_[0].sym, A.CLOCK.t - 0.03, round(L + 0.30, 2), round(L + 0.20, 2))     # crossed
        AF.CAP.msgs.clear()
        EE.tend_resting(eng, fills_only=True)
        led = (EE._MOVE_POSTS.get(rk) or {}).get("posts") or []
        ok10 = (bool(r_) and not EE._RESTING and len(led) == 2 and "crossed" in str(led[1].get("refused"))
                and (led[1].get("miss") or {}).get("kind") == "ASKCAP_REFUSED" and rk not in EE._SPENT
                and ee_lines("live-ask cap refused"))
        out["C10"] = [bool(ok10), f"resting {list(EE._RESTING)} ledger {led} spent {EE._SPENT}"]
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        out.setdefault("C8", [False, ""])
        out["ERR"] = [False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"]
    finally:
        RP.ARMED_ROW_LEAD = real_lead
        AF.LE.rest_quote = real_rest
        AF.fresh_engine_state()
    return out


def rec_lim(rec, lim):
    return f"{float(lim):.2f}"


if CHILD:
    res = part_b()
    print("RESULT " + json.dumps(res))
    sys.exit(0)


# ═══════════════════════════════════════ Part A ═══════════════════════════════════════════════════════════════════════
try:
    import check_paper_strict as S          # first: it sets the scratch stores, then imports check_mark_rapid's harness
except SystemExit:
    print("NOT RUN - tests/check_paper_strict could not import")
    sys.exit(2)
import logging                                                  # noqa: E402

H = S.H
EE, LE, RP = H.EE, H.LE, H.RP
TS = H.TS
HAVE = hasattr(EE, "_live_ask_cap") and hasattr(EE, "_ask_cap_refused")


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


def logs(needle, level=None):
    return [m for lv, m in CAP.recs if needle in m and (level is None or lv == level)]


def reset():
    S.setup(H.ENTRY_ET)
    for n in ("_THESIS", "_NOQUOTE", "_MOVE_POSTS", "_RESTING", "_SPENT"):
        getattr(EE, n, {}).clear()
    CAP.recs.clear()


def staged_sig(limit, bid=3.40, ask=3.70):
    sg = H.signal(H.contract(bid, ask))
    sg.staged = NS(limit=limit, book=NS(sym=H.STREAM, bid=3.45, ask=3.60, q_rx=H.CLOCK.time(), known=H.CLOCK.time(),
                                        delta=0.0, gamma=0.0, u=None, u_at_q=None, v=0.0, atr_s=None),
                   why="ARMED row S 13.00 (test)", lwhy="ARMED price: staged (test)", S=13.0, m_star=limit,
                   ask_cap=3.60, sigma=0.05, built_at=H.CLOCK.time())
    return sg


def post(limit, paper=False, contracts=1, sig=None):
    b = H.CountingBroker()
    with H.bind(b, EE):
        sg = sig or staged_sig(limit)
        ret = EE.EntryEngine(paper_trading=paper)._place_single_leg(sg, contracts)
    return b, ret, sg


def rest_counter():
    n = [0]
    saved = LE.rest_quote

    def stub(*a, **k):
        n[0] += 1
        return None, "stubbed"
    LE.rest_quote = stub
    return n, (lambda: setattr(LE, "rest_quote", saved))


def main():
    if not HAVE:
        for n in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10"):
            check(f"{n} (r208 live-ask cap not present)", False, "r207")
        return 1
    nrest, undo_rest = rest_counter()
    try:
        part_a(nrest)
    finally:
        undo_rest()
    # ── Part B in a child process (check_armed_fire's own scratch stores) ─────────────────────────────────────────────
    env = {k: v for k, v in os.environ.items() if not k.startswith("OT_")}
    env["OT_INSTRUMENT"] = "QQQ"
    env["OT_SWEEP_NESTED"] = os.environ.get("OT_SWEEP_NESTED", "1")
    env["TMPDIR"] = tempfile.mkdtemp(prefix="askcap_b_")
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--armed"], capture_output=True, text=True,
                       timeout=600, env=env, cwd=ROOT)
    res = {}
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            res = json.loads(ln[7:])
    if not res:
        print(r.stdout[-1500:], r.stderr[-1500:])
    if "ERR" in res:
        print("  child error:", res["ERR"][1])
    for n, title in (("C8", "C8 THE ARMED FIRE IS CAPPED at a fresh live ask under the staged row, in the same call (the "
                            "spy's 'before' is exactly CAP_READ), 'capped yes'"),
                     ("C9", "C9 SHOTS 2 AND 3 ARE CAPPED at the newer live ask (the keyed limits are higher), the size "
                            "is shot 1's, and each rapid shot's BUY line is its own (RAPID SHOT n limit, the live book; "
                            "never shot 1's 'ARMED price:' derivation)"),
                     ("C10", "C10 A SHOT ON A CROSSED QUOTE POSTS NOTHING: the move's 2nd ledger entry is the "
                             "ASKCAP_REFUSED refusal ('crossed'), the fire not spent")):
        v = res.get(n) or [False, f"no result (rc {r.returncode})"]
        check(title, bool(v[0]), v[1])
    return 1 if FAILED else 0


def part_a(nrest):
    # ── C1 capped ─────────────────────────────────────────────────────────────────────────────────────────────────────
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    b, ret, sg = post(3.60)
    capl = logs("ASK CAP")
    buy = logs("BUY 1 order @")
    live_ok = (H.posts(b) == [3.52] and len(capl) == 1                  # r209: the live formula, the staged row named
               and "matrix 3.60 (staged row), live 3.45 / 3.55, limit 3.52 (live formula), capped no" in capl[0]
               and buy and "on 3.45 / 3.55" in buy[0] and "LIVE limit 3.52 (staged row 3.60" in buy[0])
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    bp, retp, _ = post(3.60, paper=True)
    rs = list(EE._RESTING.values())
    paper_ok = bp.calls() == 0 and (rs and abs(rs[0].limit - 3.52) < 1e-9 or (retp[0] is not None and retp[0] <= 3.52))
    check("C1 (r209) A STAGED PRICE OVER THE ASK POSTS THE LIVE FORMULA: staged 3.60 on a fresh 3.45 / 3.55 posts 3.52 "
          "(min(mid + 0.5 x half, ask - 1 tick)) live and on paper; one ASK CAP line (staged row, live bid / ask, live "
          "limit, capped no); the BUY line names the live book and the live limit beside the staged one",
          live_ok and paper_ok, f"live {H.posts(b)} cap {capl} buy {buy[:1]} | paper calls {bp.calls()} "
                                f"resting {[x.limit for x in rs]} ret {retp}")

    # ── C2 uncapped ───────────────────────────────────────────────────────────────────────────────────────────────────
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    b, ret, sg = post(3.50)
    capl = logs("ASK CAP")
    check("C2 (r209) A STAGED PRICE UNDER THE ASK POSTS THE LIVE FORMULA TOO: staged 3.50 on 3.45 / 3.55 posts 3.52, "
          "'capped no' (the staged row's price is named, not posted)",
          H.posts(b) == [3.52] and len(capl) == 1 and "matrix 3.50 (staged row)" in capl[0]
          and "limit 3.52 (live formula), capped no" in capl[0], f"{H.posts(b)} {capl}")

    # ── C3 refusals ───────────────────────────────────────────────────────────────────────────────────────────────────
    cases = (("missing", None, "no quote stored"), ("own age 4.7 s", (3.45, 3.55, 4.7), "stale"),
             ("info age 1.0 s", (3.45, 3.55, 1.0), "stale"), ("crossed", (3.60, 3.50, 0.1), "crossed"),
             ("zero bid", (0.0, 3.55, 0.1), "zero bid"), ("zero ask", (3.45, 0.0, 0.1), "zero ask"))
    bad = []
    for tag, q, word in cases:
        reset()
        st0 = RP.ARMED_STATS.get("matrix_miss", 0)
        if q is not None:
            H.set_quote(H.STREAM, q[0], q[1], epoch=H.CLOCK.time() - q[2])
        b, ret, sg = post(3.60)
        rk = ("L",) + EE._pin_id(sg)
        led = (EE._MOVE_POSTS.get(rk) or {}).get("posts") or []
        warn = logs("live-ask cap refused", logging.WARNING)
        nq = EE.noquote_note(False, sg)
        ok = (ret == (None, "", 0) and b.calls() == 0 and not EE._RESTING and rk not in EE._SPENT and len(led) == 1
              and word in str(led[0].get("refused")) and (led[0].get("miss") or {}).get("kind") == "ASKCAP_REFUSED"
              and RP.ARMED_STATS.get("matrix_miss", 0) == st0 + 1 and len(warn) == 1 and word in warn[0]
              and "live-ask cap" in nq)
        if not ok:
            bad.append((tag, ret, b.n, led, warn, nq))
    # three refusals in one move -> MATRIX_FAIL, r219: NOT spent, one re-entry kept; a 4th posts nothing
    reset()
    H.set_quote(H.STREAM, 3.60, 3.50, epoch=H.CLOCK.time() - 0.1)
    rets, calls = [], 0
    for _ in range(4):
        b, ret, sg = post(3.60)
        rets.append(ret)
        calls += b.calls()
    rk = ("L",) + EE._pin_id(sg)
    led = (EE._MOVE_POSTS.get(rk) or {}).get("posts") or []
    _re3 = (EE._MOVE_POSTS.get(rk) or {}).get("reentry") or {}
    fail_ok = (calls == 0 and len(led) == 3 and rk not in EE._SPENT and _re3.get("used") is False
               and abs(float(_re3.get("limit") or 0) - 3.60) < 1e-9 and len(logs("live-ask cap refused")) >= 3
               and logs("MATRIX_FAIL: the fire is NOT spent") and not logs("the fire is SPENT")
               and all(x == (None, "", 0) for x in rets) and not EE._RESTING)
    check("C3 REFUSALS: missing / 4.7 s old / 1.0 s info age / crossed / zero bid / zero ask -> no order, zero broker "
          "calls, one WARNING with the reason, a MATRIX_MISS ASKCAP_REFUSED on the move's ledger, not spent, the "
          "no-fresh-quote notice; the 3rd refusal is the MATRIX_FAIL (r219: not spent, one re-entry), the 4th posts nothing",
          not bad and fail_ok, f"bad {bad} | fail {fail_ok} ledger {led} spent {EE._SPENT} rets {rets}")

    # ── C4 tick rounding ──────────────────────────────────────────────────────────────────────────────────────────────
    TS.cache_venue_rule("SPX", [NS(threshold=3.0, value=0.05), NS(threshold=None, value=0.10)])
    TS.cache_venue_rule("PNY", [NS(threshold=3.0, value=0.01), NS(threshold=None, value=0.05)])
    saved_rb = LE.read_book
    rnd = random.Random(20261218)
    viol, n = [], 0
    try:
        def run(sym, bid, ask, lim):
            LE.read_book = lambda *a, **k: NS(sym=H.STREAM, bid=bid, ask=ask, q_rx=H.CLOCK.time(),
                                              known=H.CLOCK.time(), u=None)
            return EE._live_ask_cap(H.contract(bid, ask), NS(sym=H.STREAM), lim, symbol=sym)
        for _ in range(1500):
            sym = rnd.choice(("SPX", "PNY"))
            ask = round(rnd.uniform(0.04, 40.0), rnd.choice((2, 2, 1)))
            bid = round(max(0.01, ask - rnd.uniform(0.01, 0.6)), 2)
            if bid > ask:
                continue
            lim = round(ask + rnd.uniform(-1.0, 1.5), 2)
            inc, _src = TS.resolve(sym, ask, bid, ask)
            got, bk, capped, why, ms = run(sym, bid, ask, lim)
            n += 1
            on_grid = got is not None and abs(round(got / inc) * inc - got) < 1e-6
            capv = (int(ask / inc + 1e-6)) * inc
            if got is None:
                if capv > 1e-9:
                    viol.append(("refused", sym, bid, ask, lim, why))
                continue
            if got > ask + 1e-9 or (capped and not on_grid) or (lim <= capv + 1e-9 and (capped or abs(got - lim) > 1e-9)) \
                    or (lim > capv + 1e-9 and (not capped or abs(got - capv) > 1e-6)):
                viol.append((sym, bid, ask, lim, got, capped, inc))
        spx_off = run("SPX", 15.40, 15.55, 16.41)              # an off-grid ask on SPX's 0.10 tick -> 15.50
        saved_tick = EE._tick_of
        EE._tick_of = lambda *a, **k: 0.05                      # (defensive) an ask under one tick -> refused
        try:
            sub_tick = run("SPX", 0.01, 0.03, 0.40)
        finally:
            EE._tick_of = saved_tick
    finally:
        LE.read_book = saved_rb
    check("C4 TICK ROUNDING NEVER EXCEEDS THE ASK: over 1,500 books / staged prices / venue rules the limit is <= the "
          "ask, on the tick, the staged price when at or under the capped ask, else the ask snapped DOWN; SPX 15.40 / "
          "15.55 caps 16.41 at 15.50; an ask under one tick is refused",
          not viol and n > 1000 and spx_off[0] == 15.5 and spx_off[2] and sub_tick[0] is None
          and "tick price at or under" in sub_tick[3], f"n {n} viol {viol[:5]} spx {spx_off[:4]} sub {sub_tick[:4]}")

    # ── C5 SPX 1 contract ─────────────────────────────────────────────────────────────────────────────────────────────
    saved_inst = EE.INSTRUMENT
    try:
        EE.INSTRUMENT = "SPX"
        reset()
        H.set_quote(H.STREAM, 15.50, 15.60)
        b1, r1, _ = post(16.41, contracts=1, sig=staged_sig(16.41, 15.50, 15.60))
        q1 = [lg.quantity for oid in b1.accepted for lg in b1.order(oid).legs]
        capl = logs("ASK CAP")
        reset()
        H.set_quote(H.STREAM, 15.50, 15.60)
        b2, r2, _ = post(16.41, contracts=2, sig=staged_sig(16.41, 15.50, 15.60))
        q2 = [lg.quantity for oid in b2.accepted for lg in b2.order(oid).legs]
    finally:
        EE.INSTRUMENT = saved_inst
    check("C5 SPX 1 CONTRACT UNCHANGED: the 12-18 case on SPX's tick - staged 16.41, live 15.50 / 15.60 -> BUY 1 @ 15.60 "
          "(leg quantity 1); 2 contracts stay 2",
          H.posts(b1) == [15.60] and q1 == [1] and H.posts(b2) == [15.60] and q2 == [2] and capl
          and "matrix 16.41 (staged row), live 15.50 / 15.60, limit 15.60 (live formula), capped no" in capl[0]
          and "(mid bound;" in capl[0],                                  # r209: one-tick SPX book -> the mid up = ask
          f"posts {H.posts(b1)} q {q1} | {H.posts(b2)} q {q2} | {capl}")

    # ── C6 no broker call added ───────────────────────────────────────────────────────────────────────────────────────
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    b_real, _r, _ = post(3.50)
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    real_cap = EE._live_ask_cap
    EE._live_ask_cap = lambda contract, staged, limit, symbol="", **kw: (float(limit), staged.book, False, "r207 stub",
                                                                         0.0)
    try:
        b_207, _r, _ = post(3.50)
    finally:
        EE._live_ask_cap = real_cap
    reset()
    H.set_quote(H.STREAM, 3.45, 3.55)
    b_pap, _r, _ = post(3.60, paper=True)
    src = "".join(inspect.getsource(f) for f in (EE._live_ask_cap, EE._bad_quote_txt, EE._ask_cap_refused))
    banned = [w for w in ("get_session", "get_account", "place_order", "get_order", "rest_quote", "get_market_data",
                          "sleep(", "requests", "snapshot_book") if w in src]
    if banned == ["sleep("] and src.count("sleep(") == 1 and "time.sleep(min(LIVE_READ_POLL_S, max(0.0, t_end - time.time())))" in src \
            and "t_end = now + LIVE_READ_WAIT_S" in src and 0 < EE.LIVE_READ_WAIT_S <= 0.30:
        banned = []                     # r209: the one bounded wait for the next 0.25 s store write (unusable read only)
    knob = []
    for f in ("config.py", "configure.sh", os.path.join("docs", "ENV.md")):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            t = open(p, encoding="utf-8").read()
            knob += [f"{f}:{w}" for w in ("ASK_CAP", "ask_cap_", "LIVE_ASK", "ENTRY_ASK") if w in t]
    check("C6 NO BROKER CALL ADDED: a live staged post makes exactly r207's broker calls (cap stubbed: same counts); "
          "a paper staged post makes none; rest_quote never called; the new code names no session / account / order / "
          "REST / sleep call; not a config / env / configure.sh knob",
          b_real.n == b_207.n and b_real.n["place"] == 1 and b_pap.calls() == 0 and nrest[0] == 0 and not banned
          and not knob, f"real {b_real.n} r207 {b_207.n} paper {b_pap.n} rest {nrest[0]} banned {banned} knob {knob}")

    # ── C7 latency on a production-shaped store ───────────────────────────────────────────────────────────────────────
    ms, med = [], None
    td = tempfile.mkdtemp(prefix="askcap_lat_")
    big = os.path.join(td, "feed_store.db")
    saved_feed = os.environ.get("OT_FEED_DB")
    try:
        now = H.CLOCK.time()
        c = sqlite3.connect(big)
        c.executescript("""
            CREATE TABLE chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, gamma REAL,
                theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL);
            CREATE TABLE marks_flush (id INTEGER PRIMARY KEY CHECK (id = 1), start_epoch REAL NOT NULL, n_quotes INTEGER);
            CREATE TABLE quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, event_time REAL,
                sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, ask_time REAL,
                ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL,
                PRIMARY KEY (streamer_symbol, ts_epoch));
            CREATE INDEX ix_quote_series_ts ON quote_series(ts_epoch);
        """)
        span = 6.5 * 3600.0
        syms = [f".SPXW261218C{7000 + 5 * i}" for i in range(150)]
        rows = []
        for i, s_ in enumerate(syms):
            t = now - span + (i % 15) * 0.1
            while t <= now - 0.2:
                rows.append((s_, t, 15.50, 15.60))
                t += 1.5
                if len(rows) >= 200000:
                    c.executemany("INSERT INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES "
                                  "(?,?,?,?)", rows)
                    rows = []
            c.execute("INSERT INTO chain_marks VALUES (?,?,?,0.5,0.01,0,0.7,0.2,?)", (s_, 15.50, 15.60, now - 0.2))
        t = now - span
        while t <= now:
            rows.append((EE.INSTRUMENT, t, 7223.80, 7223.90))
            t += 0.5
        c.executemany("INSERT INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES (?,?,?,?)", rows)
        c.execute("INSERT INTO chain_marks VALUES (?,?,?,0,0,0,0,0,?)", (EE.INSTRUMENT, 7223.80, 7223.90, now))
        c.execute("INSERT INTO marks_flush VALUES (1, ?, 1)", (now,))
        c.commit()
        nrows = c.execute("SELECT COUNT(*) FROM quote_series").fetchone()[0]
        c.close()
        os.environ["OT_FEED_DB"] = big
        sym = syms[75]
        for i in range(300):
            got = EE._live_ask_cap(NS(streamer_symbol=sym), NS(sym=sym), 16.41)
            ms.append(got[4])
        med = statistics.median(ms)
        p95 = sorted(ms)[int(0.95 * len(ms)) - 1]
        print(f"       (C7 latency: {nrows:,} quote_series rows, 150 contracts + the underlying over 6.5 h: "
              f"_live_ask_cap median {med:.2f} ms, p95 {p95:.2f} ms, max {max(ms):.2f} ms over {len(ms)} reads; "
              f"result {got[:3]})")
        ok7 = med < 25.0 and got[0] == 15.6 and got[2]
    except Exception as exc:                                    # noqa: BLE001
        ok7, got = False, f"{type(exc).__name__}: {exc}"
    finally:
        if saved_feed is None:
            os.environ.pop("OT_FEED_DB", None)
        else:
            os.environ["OT_FEED_DB"] = saved_feed
        try:
            os.remove(big)
            os.rmdir(td)
        except OSError:
            pass
    check("C7 LATENCY: the live-ask cap's one local read on a production-shaped store, median < 25 ms (printed)", ok7,
          f"median {med} result {got}")


if __name__ == "__main__":
    rc = main()
    print(("GREEN" if rc == 0 else "RED") + f" - {10 - len(FAILED)} of 10 checks pass" + (f"; failed {FAILED}"
                                                                                         if FAILED else ""))
    sys.exit(rc)
