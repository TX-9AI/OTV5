#!/usr/bin/env python3
"""
tests/check_live_pointer_fire.py  v5.1
v5.1  2026-12-24  OTV5 r219 (ENTRY.14) — P8 RE-PINNED, NOT DROPPED: the 3rd post's RAN is still the MATRIX_FAIL (3 posts,
      nothing resting), but the fire is no longer spent: the move's ledger carries the one re-entry (used False) and
      _SPENT holds nothing (tests/check_matrix_fail_reentry.py).
v5.0  2026-12-20  OTV5 r209 (ENTRY.12) — new. THE ARMED FIRE DOES NOT WAIT FOR THE CANDLE; THE POST IS PRICED ON THE LIVE
      0.25 s READ. The operator 2026-12-20: "Dont wait the 2 seconds then. You're giving up the speed and accuracy we
      already have." / "At the close event (trigger) use the next .25s read that comes in & pad it (lightly) over mark.
      Don't wait 1 or 2 seconds, and rapid fire if you have to chase. Our bot is faster than the tape."
      strategy/runaway_plan v5.9 (pointer_1m, audit_armed, AUDIT, live_limit, LIVE_LIMIT_TERMS, ARMED_POINTER_POLL_S,
      ARMED_AUDIT_S; fire_armed / next_due), execution/entry_engine v5.31 (_live_ask_cap live=True, LIVE_READ_WAIT_S,
      _marks_row in _shot_tested), main v5.61 (the slice runs while an audit is pending).

On check_armed_fire's fixture (check_armed_matrix's scratch store and clock; the REAL plan builds, main's REAL stager
stages, fire_armed posts through a paper EntryEngine):
  P1  FIRES WITHOUT THE CANDLE: no candle row for the closing bar; the underlying's chain_marks row written just after the
      boundary with its mid beyond the 50 -> fire_armed posts at boundary + 0.1 s, keyed "pointer", the row lookup(mid)
      names, the 0 s column; the candle reader is never called; next_due looks every ARMED_POINTER_POLL_S after the
      boundary
  P2  USES A FRESH POINTER ONLY: pointer_1m answers the chain_marks mid only when the store is current past the boundary
      (known_through >= b) and lead_entry.fresh passes; before any post-boundary write -> None
  P3  FALLS BACK WHEN STALE: a 4 s-old underlying row (own age) / a 1 s-old store (info age) / a crossed or zero quote ->
      pointer None and the fire takes today's candle path (keyed by the candle close); with neither -> no fire, the
      matrix stands (never a refusal)
  P4  THE AUDIT LINE: once the bar's final row lands (closed_1m), one "[armed] POINTER AUDIT" line with the pointer and
      candle prices, both rows, both acceptances and the step difference; the audit survives a disarm (next_due keeps
      polling; main's slice runs on `_RP.ARMED or _RP.AUDIT`); none by ARMED_AUDIT_S -> one "not audited" line
  P5  DISAGREEMENT IS MATRIX_DISAGREE, RECORD ONLY: the candle not beyond the 50 (the pointer was) or a row more than one
      step away -> ARMED_STATS disagree + 1, one WARNING "MATRIX_DISAGREE", one "matrix_disagree" journal row, the
      order still resting (nothing cancelled or re-posted by the audit); within one step and the same acceptance -> no
      disagreement; the existing r205 withdraw (the plan's _armed_fire_unconfirmed on the final close) still says so
  P6  THE LIVE PRICE AND THE r208 CAP: the posted limit = min(mid + 0.5 x half, ask - 1 tick), the mid snapped up when
      that is under the mid, never above the ask (r208's cap still applied) - on the fire, and over 2,000 books incl. a
      one-tick (-> the ask), a locked (-> the ask), an SPX 0.10 two-tick (-> the mid) and wide books; the ASK CAP line
      names the staged row's price beside it
  P7  NO WAIT BEYOND THE NEXT 0.25 s READ: an unusable first read waits at most LIVE_READ_WAIT_S (<= 0.30 s) for the next
      store write: a write inside it -> posts on that read; none -> nothing posts (ASKCAP_REFUSED, not spent); a usable
      first read waits zero
  P8  RAPID FIRE AT 0.25 s: a chain_marks write (not quote_series, which rides the 2 s flush) after the post with mark and
      ask above the resting limit -> the next slice replaces it with the next shot priced by the live formula on that
      read; at most ARMED_MAX_POSTS 3 posts; the 3rd's RAN is the MATRIX_FAIL (spent)
  P9  ZERO BROKER CALLS ADDED, NOT A KNOB: a paper pointer fire + its audit make no broker call; the new functions name no
      session / account / order / REST call; no config / env / configure.sh / ENV.md key; the constants live in the
      modules
Born red on r208 (no pointer_1m / live_limit): P1-P9.
Run:  python3 tests/check_live_pointer_fire.py
"""
import inspect
import os
import random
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
    import check_armed_fire as AF
except SystemExit:
    print("NOT RUN - tests/check_armed_fire could not import")
    sys.exit(2)
A, EE, RP, M, LE = AF.A, AF.EE, AF.RP, AF.M, AF.LE
HAVE = all(hasattr(RP, n) for n in ("pointer_1m", "audit_armed", "live_limit", "AUDIT")) and \
    hasattr(EE, "LIVE_READ_WAIT_S")
T0 = A.T0
END = int(T0 // 60) * 60 + 60.0          # the boundary after the build (09:41:00; the build at 09:40:48)


def under(bid, ask, t, kt=None):
    """the underlying's chain_marks row (the 0.25 s store) and marks_flush (known_through)."""
    c = A.db()
    c.execute("INSERT OR REPLACE INTO chain_marks VALUES (?,?,?,0,0,0,0,0,?)", (A.SYM, bid, ask, t))
    c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (t if kt is None else kt,))
    c.commit()
    c.close()


def opt_mark(sym, bid, ask, t, kt=None):
    c = A.db()
    c.execute("UPDATE chain_marks SET bid = ?, ask = ?, updated_epoch = ? WHERE streamer_symbol = ?", (bid, ask, t, sym))
    c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (t if kt is None else kt,))
    c.commit()
    c.close()


def candle(start, close, hb):
    c = A.db()
    c.execute("DELETE FROM candles")
    c.execute("DELETE FROM feed_meta")
    c.execute("INSERT INTO candles VALUES (?, '1m', ?, ?, ?, ?, ?, 10)", (A.SYM, int(start * 1000), close, close + 0.05,
                                                                          close - 0.05, close))
    c.execute("INSERT INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (hb,))
    c.commit()
    c.close()


def live_px(b, a, inc=0.01):
    """the live formula worked out here, independently of runaway_plan.live_limit."""
    import math
    m, h = 0.5 * (a + b), 0.5 * (a - b)
    dn = lambda x: math.floor(x / inc + 1e-9) * inc                         # noqa: E731
    up = lambda x: math.ceil(x / inc - 1e-9) * inc                          # noqa: E731
    lim = min(dn(m + 0.5 * h + 1e-9), dn(a - 0.5 * inc))
    if lim < m - 1e-9:
        lim = up(m - 1e-9)
    return round(min(lim, dn(a)), 4)


def fresh():
    AF.fresh_engine_state()
    RP.AUDIT.clear()


class Reader:
    def __init__(self, got=None):
        self.n, self.got = 0, got

    def __call__(self, sym, now):
        self.n += 1
        return self.got


def main():
    if not HAVE:
        for n in ("P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9"):
            check(f"{n} (r209 live pointer not present)", False, "r208")
        return 1
    real_rest = LE.rest_quote
    LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    RP.ARMED_ROW_LEAD = 0
    undo_resend = AF.resend_at_post()                 # the option stream resends at the post (check_armed_fire v5.5)
    try:
        return _main()
    finally:
        undo_resend()
        RP.ARMED_ROW_LEAD = real_lead
        LE.rest_quote = real_rest
        fresh()


def _main():
    # ── P1 fires without the candle ─────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = AF.armed()
    RP.AUDIT.clear()
    AF.setup_clock(END - 1.0)
    due_pre = RP.next_due(now=END - 1.0)
    under(336.04, 336.06, END + 0.02)                 # the first write after the boundary: mid 336.05 > the 50 336.00
    AF.setup_clock(END + 0.1)
    due_post = RP.next_due(now=END + 0.1)
    rd = Reader(((END - 60.0, 335.0), True))          # a candle reader that would say "no fire" if it were asked
    AF.CAP.msgs.clear()
    real_c1m = RP.closed_1m
    RP.closed_1m = rd
    try:
        rec = RP.fire_armed(now=END + 0.1)
    finally:
        RP.closed_1m = real_c1m
    rs = list(EE._RESTING.values())
    row, _o = m.lookup(336.05)
    p1 = (rec is not None and rec.get("key_src") == "pointer" and abs(rec["close"] - 336.05) < 1e-9
          and rec["column"] == 0.0 and rd.n == 0 and len(rs) == 1 and rs[0].occ == row.occ
          and rec.get("S") is not None and abs(rec["elapsed"] - 0.1) < 1e-6
          and AF.msgs("pointer mid (quote age") and RP.AUDIT.get("RunawayContinuation") is not None
          and due_pre is not None and abs(due_pre - (END + 0.05)) < 1e-6
          and due_post is not None and abs(due_post - (END + 0.1 + RP.ARMED_POINTER_POLL_S)) < 1e-6)
    check("P1 FIRES WITHOUT THE CANDLE: the underlying's first post-boundary write (mid beyond the 50) -> the fire posts at "
          "boundary + 0.1 s keyed 'pointer', column 0 s, the candle reader never called; next_due looks every "
          "ARMED_POINTER_POLL_S after the boundary",
          p1, f"rec {rec and {k: rec.get(k) for k in ('key_src', 'close', 'column', 'elapsed', 'S')}} reader {rd.n} "
              f"resting {[(x.occ, x.limit) for x in rs]} due {due_pre} {due_post} audit {list(RP.AUDIT)}")
    fire_book = (rs[0].bid, rs[0].ask) if rs else None
    named = bool(rs and AF.msgs(f"matrix {rs[0].signal.staged.limit:.2f} (staged row)"))
    fire_lim = rs[0].limit if rs else None
    staged_lim = rs[0].signal.staged.limit if rs else None

    # ── P2 fresh pointer only ───────────────────────────────────────────────────────────────────────────────────────
    fresh()
    A.seed()
    under(336.04, 336.06, END - 0.20, kt=END - 0.10)               # no write after the boundary yet
    p_before = RP.pointer_1m(A.SYM, END + 0.05, END)
    under(336.04, 336.06, END - 0.20, kt=END + 0.03)               # the store current past b, row unchanged since
    p_unch = RP.pointer_1m(A.SYM, END + 0.05, END)
    under(336.10, 336.12, END + 0.03)
    p_new = RP.pointer_1m(A.SYM, END + 0.05, END)
    check("P2 USES A FRESH POINTER ONLY: before any post-boundary write -> None; the store current past the boundary -> "
          "the standing mid (receipt before b) or the new one (after b), with its age",
          p_before is None and p_unch is not None and abs(p_unch["close"] - 336.05) < 1e-9 and abs(p_unch["age"] - 0.25)
          < 1e-6 and p_new is not None and abs(p_new["close"] - 336.11) < 1e-9,
          f"before {p_before} unchanged {p_unch} new {p_new}")

    # ── P3 falls back when stale ────────────────────────────────────────────────────────────────────────────────────
    cases = {"own 4 s": (336.04, 336.06, END - 3.9, END + 0.05, END + 0.1),
             "info 1 s": (336.04, 336.06, END - 0.05, END + 0.0, END + 1.0),    # store current to b, read 1.0 s later
             "crossed": (336.07, 336.05, END + 0.02, END + 0.05, END + 0.1),
             "zero bid": (0.0, 336.06, END + 0.02, END + 0.05, END + 0.1)}
    nones = {}
    for k, (b, a, t, kt, now) in cases.items():
        A.seed()
        under(b, a, t, kt=kt)
        nones[k] = RP.pointer_1m(A.SYM, now, END)
    m, ctx, u = AF.armed()
    RP.AUDIT.clear()
    under(336.04, 336.06, END - 3.9, kt=END + 0.05)                 # stale pointer
    AF.setup_clock(END + 0.6)
    AF.CAP.msgs.clear()
    rec_fb = RP.fire_armed(now=END + 0.6, reader=AF.bar(336.05))
    fb_ok = (rec_fb is not None and rec_fb.get("key_src") != "pointer" and len(EE._RESTING) == 1
             and AF.msgs("body close 336.05") and not RP.AUDIT)
    m, ctx, u = AF.armed()
    under(336.04, 336.06, END - 3.9, kt=END + 0.05)
    AF.setup_clock(END + 0.3)
    rec_none = RP.fire_armed(now=END + 0.3, reader=Reader(None))
    stands = rec_none is None and not m.fired and not EE._RESTING and not EE._SPENT and not EE._MOVE_POSTS
    check("P3 FALLS BACK WHEN STALE: own age 4 s / info age 1 s / crossed / zero bid -> no pointer; the fire then takes the "
          "candle path (keyed by the body close, no audit queued); with no candle either -> no fire, no refusal, the "
          "matrix stands",
          all(v is None for v in nones.values()) and fb_ok and stands,
          f"pointers {nones} fallback {rec_fb and rec_fb.get('key_src')} {fb_ok} stands {stands}")

    # ── P4 the audit line ───────────────────────────────────────────────────────────────────────────────────────────
    fresh()
    m, ctx, u = AF.armed()
    under(336.04, 336.06, END + 0.02)
    AF.setup_clock(END + 0.1)
    rec = RP.fire_armed(now=END + 0.1)
    RP.disarm("RunawayContinuation", "a new tick")                 # the tick drops the matrix; the audit survives
    due_aud = RP.next_due(now=END + 1.0)
    AF.CAP.msgs.clear()
    candle(END - 60.0, 336.06, END + 0.2)                           # not final yet (heartbeat < end + 0.5)
    AF.setup_clock(END + 0.3)
    RP.fire_armed(now=END + 0.3)
    early = (bool(RP.AUDIT), AF.msgs("POINTER AUDIT"))
    candle(END - 60.0, 336.06, END + 2.1)                           # the 2 s flush: final
    AF.setup_clock(END + 2.2)
    RP.fire_armed(now=END + 2.2)
    aud = AF.msgs("POINTER AUDIT")
    msrc = open(os.path.join(ROOT, "main.py")).read()
    wired = ("ds = [d for d in ((_RP.next_due() if (_RP.ARMED or _RP.AUDIT) else None), _ee.next_shot_due())" in msrc
             and "        if _RP.ARMED or _RP.AUDIT:" in msrc)
    p4a = (rec is not None and due_aud is not None and abs(due_aud - (END + 1.0 + RP.ARMED_POLL_S)) < 1e-6
           and early == (True, []) and len(aud) == 1 and all(k in aud[0] for k in ("pointer 336.0500", "candle 336.0600",
                                                                                   "row S", "step(s)", "FIRE"))
           and not RP.AUDIT and rec.get("audit_close") == 336.06 and wired)
    fresh()
    m, ctx, u = AF.armed()
    under(336.04, 336.06, END + 0.02)
    AF.setup_clock(END + 0.1)
    RP.fire_armed(now=END + 0.1)
    AF.CAP.msgs.clear()
    c = A.db()
    c.execute("DELETE FROM candles")
    c.commit()
    c.close()
    AF.setup_clock(END + RP.ARMED_AUDIT_S + 0.1)
    RP.fire_armed(now=END + RP.ARMED_AUDIT_S + 0.1)
    p4b = not RP.AUDIT and len(AF.msgs("not audited")) == 1
    check("P4 THE AUDIT LINE: the bar's final candle row -> ONE 'POINTER AUDIT' line (pointer and candle prices, rows, "
          "acceptances, step difference); not before the row is final; it survives a disarm (next_due polls, main's slice "
          "runs on ARMED or AUDIT); no row by ARMED_AUDIT_S -> one 'not audited' line",
          p4a and p4b, f"rec {bool(rec)} due {due_aud} early {early} audit {aud} left {list(RP.AUDIT)} wired {wired} "
                       f"timeout {p4b}")

    # ── P5 disagreement = MATRIX_DISAGREE, record only ──────────────────────────────────────────────────────────────
    res5 = {}
    for tag, cl in (("not beyond", 335.97), ("far row", 336.05 + 3.0 * (m.step or 0.01) + 0.001), ("near", 336.05)):
        fresh()
        m, ctx, u = AF.armed()
        if tag == "far row":
            cl = 336.05 + 3.0 * m.step
        under(336.04, 336.06, END + 0.02)
        AF.setup_clock(END + 0.1)
        RP.fire_armed(now=END + 0.1)
        n0 = RP.ARMED_STATS.get("disagree", 0)
        AF.CAP.msgs.clear()
        candle(END - 60.0, cl, END + 2.1)
        AF.setup_clock(END + 2.2)
        EE_resting_before = len(EE._RESTING)
        RP.fire_armed(now=END + 2.2)
        res5[tag] = (RP.ARMED_STATS.get("disagree", 0) - n0, len(AF.msgs("MATRIX_DISAGREE")), len(EE._RESTING),
                     EE_resting_before, bool(EE._SPENT))
    import json
    jdir = os.environ.get("OT_SIGNAL_JOURNAL_DIR") or ""
    jrows = []
    for root, _d, fs in os.walk(jdir):
        for f in fs:
            if f.endswith(".jsonl"):
                for ln in open(os.path.join(root, f)):
                    try:
                        j = json.loads(ln)
                    except Exception:                          # noqa: BLE001
                        continue
                    if j.get("event") == "matrix_disagree" and (j.get("disagree") or {}).get("keyed") == "pointer":
                        jrows.append(j)
    from strategy.runaway_plan import RunawayPlan
    wd = RunawayPlan._armed_fire_unconfirmed(A.df_1m(END + 3.0, 335.97), "09:41", 336.0, "long") if RP.ARMED_LOG else ""
    p5 = (res5["not beyond"][:3] == (1, 1, 1) and res5["far row"][:3] == (1, 1, 1) and res5["near"][:2] == (0, 0)
          and all(v[2] == v[3] == 1 and not v[4] for v in res5.values()) and len(jrows) >= 2 and "withdrawn" in wd)
    check("P5 DISAGREEMENT IS MATRIX_DISAGREE, RECORD ONLY: the candle not beyond the 50 / a row 3 steps away -> disagree "
          "+1, one WARNING, a 'matrix_disagree' journal row (keyed 'pointer'), the order still resting, not spent; the same "
          "row -> none; the r205 withdraw on the final close still names it",
          p5, f"{res5} journal {len(jrows)} withdraw '{wd[:120]}'")

    # ── P6 the live price and the r208 cap ──────────────────────────────────────────────────────────────────────────
    fire_ok = (fire_book is not None and abs(fire_lim - live_px(*fire_book)) < 1e-9 and fire_lim <= fire_book[1] + 1e-9)
    rnd = random.Random(20261220)
    viol, n = [], 0
    for _ in range(2000):
        inc = rnd.choice((0.01, 0.05, 0.10))
        bk = round(rnd.uniform(0.05, 40.0) / inc) * inc
        width = rnd.choice((0, 1, 1, 2, 3, 5, 12, 40)) * inc
        b, a = round(bk, 4), round(bk + width, 4)
        lim, bound, how = RP.live_limit(b, a, inc)
        n += 1
        mid = 0.5 * (a + b)
        if lim is None or lim > a + 1e-9 or lim < mid - 1e-9 or abs(lim - live_px(b, a, inc)) > 1e-9 \
                or abs(round(lim / inc) * inc - lim) > 1e-6:
            viol.append((b, a, inc, lim, bound))
    one_tick = RP.live_limit(0.65, 0.66, 0.01)
    locked = RP.live_limit(2.00, 2.00, 0.01)
    spx2 = RP.live_limit(15.50, 15.70, 0.10)
    wide = RP.live_limit(3.45, 3.55, 0.01)
    real_rb = LE.read_book
    try:                                                         # the r208 cap still applied after the live price
        LE.read_book = lambda *a, **k: NS(sym="X", bid=15.40, ask=15.55, q_rx=EE.time.time(), known=EE.time.time(),
                                          u=None)
        cap_r = EE._live_ask_cap(NS(streamer_symbol="X"), NS(sym="X"), 16.41, symbol="SPX", live=True)
    finally:
        LE.read_book = real_rb
    check("P6 THE LIVE PRICE AND THE r208 CAP: the fire posts min(mid + 0.5 x half, ask - 1 tick) on its read (never under "
          "the mid, never above the ask); over 2,000 books on 0.01 / 0.05 / 0.10 ticks the same, on the tick; one-tick "
          "0.65 / 0.66 -> 0.66, locked 2.00 -> 2.00, SPX 15.50 / 15.70 -> 15.60, 3.45 / 3.55 -> 3.52; an off-grid ask is "
          "still capped down; the ASK CAP line names the staged row",
          fire_ok and not viol and n == 2000 and one_tick[0] == 0.66 and one_tick[1] == "mid" and locked[0] == 2.0
          and spx2[0] == 15.6 and wide[0] == 3.52 and cap_r[0] is not None and cap_r[0] <= 15.55 + 1e-9
          and abs(cap_r[0] - round(cap_r[0] / 0.05) * 0.05) < 1e-6 and named,
          f"fire {fire_book} {fire_lim} staged {staged_lim} named {named} viol {viol[:4]} one {one_tick} locked {locked} "
          f"spx {spx2} wide {wide} cap {cap_r[:4]}")

    # ── P7 no wait beyond the next 0.25 s read ──────────────────────────────────────────────────────────────────────
    res7 = {}
    real_rb, real_kt = LE.read_book, LE.known_through
    for tag in ("usable", "write inside", "no write"):
        calls = {"n": 0}
        t_start = 1797432100.0
        A.CLOCK.t = t_start
        EE.time = A.CLOCK

        def rb(*a, **k):
            calls["n"] += 1
            now = A.CLOCK.t
            if tag == "usable" or (tag == "write inside" and calls["n"] >= 2):
                return NS(sym="X", bid=3.45, ask=3.55, q_rx=now - 0.05, known=now)
            return NS(sym="X", bid=3.45, ask=3.55, q_rx=now - 4.7, known=now - 4.7)
        kt0 = {"v": t_start - 4.7}

        def kt(*a, **k):
            if tag == "write inside" and A.CLOCK.t >= t_start + 0.15:
                return A.CLOCK.t
            return kt0["v"]
        LE.read_book, LE.known_through = rb, kt
        try:
            got = EE._live_ask_cap(NS(streamer_symbol="X"), NS(sym="X"), 3.60, symbol="SOFI", live=True)
        finally:
            LE.read_book, LE.known_through = real_rb, real_kt
        res7[tag] = (got[0], round(A.CLOCK.t - t_start, 3), calls["n"], got[3][:40])
    AF.setup_clock(T0)
    w7 = live_px(3.45, 3.55, EE._tick_of("SOFI", 3.55, 3.45, 3.55))
    p7 = (res7["usable"][0] == w7 and res7["usable"][1] == 0.0 and res7["usable"][2] == 1
          and res7["write inside"][0] == w7 and 0.15 <= res7["write inside"][1] <= EE.LIVE_READ_WAIT_S + 1e-9
          and res7["write inside"][2] == 2
          and res7["no write"][0] is None and res7["no write"][1] <= EE.LIVE_READ_WAIT_S + 1e-9
          and res7["no write"][2] == 1 and 0 < EE.LIVE_READ_WAIT_S <= 0.30)
    check("P7 NO WAIT BEYOND THE NEXT 0.25 s READ: a usable read posts at once (0 s, one read); an unusable one waits for "
          "the next store write (posts on the 2nd read inside LIVE_READ_WAIT_S); no write -> nothing, after at most "
          "LIVE_READ_WAIT_S (<= 0.30 s)",
          p7, f"{res7} wait {EE.LIVE_READ_WAIT_S}")

    # ── P8 rapid fire at 0.25 s off chain_marks ─────────────────────────────────────────────────────────────────────
    fresh()
    m, ctx, u = AF.armed()
    under(336.04, 336.06, END + 0.02)
    AF.setup_clock(END + 0.1)
    RP.fire_armed(now=END + 0.1)
    eng = M.get_entry_engine(True)
    r1 = list(EE._RESTING.values())
    trail, live_ok = [r1[0].limit if r1 else None], []
    for k in range(2):
        r_ = list(EE._RESTING.values())
        if not r_:
            break
        L = r_[0].limit
        AF.setup_clock(A.CLOCK.t + 0.25)
        nb, na = round(L + 0.04, 2), round(L + 0.10, 2)
        opt_mark(r_[0].sym, nb, na, A.CLOCK.t - 0.05)           # the 0.25 s row only (no quote_series event)
        due, t_due = EE.next_shot_due(), A.CLOCK.t
        AF.CAP.msgs.clear()
        EE.tend_resting(eng, fills_only=True)
        r2 = list(EE._RESTING.values())
        trail.append(r2[0].limit if r2 else None)
        live_ok.append(bool(r2) and abs(r2[0].limit - live_px(nb, na)) < 1e-9 and due is not None
                       and abs(due - (t_due + EE.SHOT_POLL_S)) < 1e-6 and bool(AF.msgs("RAPID SHOT")))
    mv = list(EE._MOVE_POSTS.values())
    n_posts = len(mv[0]["posts"]) if mv else 0
    real_ran = EE._ran
    EE._ran = lambda r: True
    try:
        for r_ in EE._RESTING.values():
            r_.last_ask = A.CLOCK.t
        AF.setup_clock(A.CLOCK.t + 3.0)
        EE.tend_resting(eng)
    finally:
        EE._ran = real_ran
    _re8 = (list(EE._MOVE_POSTS.values()) or [{}])[0].get("reentry") or {}   # r219: not spent, one re-entry
    p8 = (live_ok == [True, True] and n_posts == 3 and not EE._RESTING
          and not EE._SPENT and _re8.get("used") is False and bool(AF.msgs("MATRIX_FAIL")) and EE.ARMED_MAX_POSTS == 3)
    check("P8 RAPID FIRE AT 0.25 s: a chain_marks write after the post with mark and ask above the limit -> the next slice "
          "posts the next shot at the live formula on that read (twice); 3 posts for the move; the 3rd's RAN is the "
          "MATRIX_FAIL (r219: the fire kept, one re-entry recorded)",
          p8, f"trail {trail} live {live_ok} posts {n_posts} spent {EE._SPENT} resting {len(EE._RESTING)}")

    # ── P9 zero broker calls added, not a knob ──────────────────────────────────────────────────────────────────────
    fresh()
    m, ctx, u = AF.armed()
    hits = []
    saved = (EE.get_session, EE.get_account)

    def boom(name):
        def f(*a, **k):
            hits.append(name)
            raise RuntimeError(name)
        return f
    EE.get_session, EE.get_account = boom("get_session"), boom("get_account")
    try:
        under(336.04, 336.06, END + 0.02)
        AF.setup_clock(END + 0.1)
        rec9 = RP.fire_armed(now=END + 0.1)
        candle(END - 60.0, 336.05, END + 2.1)
        AF.setup_clock(END + 2.2)
        RP.fire_armed(now=END + 2.2)
    finally:
        EE.get_session, EE.get_account = saved
    src = "".join(inspect.getsource(f) for f in (RP.pointer_1m, RP.audit_armed, RP.live_limit, EE._marks_row,
                                                  EE._live_ask_cap, EE._shot_tested))
    banned = [w for w in ("get_session", "get_account", "place_order", "get_order", "rest_quote", "get_market_data",
                          "requests", "snapshot_book", "delete_order") if w in src]
    knob = []
    for f in ("config.py", "configure.sh", os.path.join("docs", "ENV.md")):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            t = open(p, encoding="utf-8").read()
            knob += [f"{f}:{w}" for w in ("POINTER", "LIVE_READ", "ARMED_AUDIT", "LIVE_LIMIT") if w in t]
    consts = (isinstance(RP.ARMED_POINTER_POLL_S, float) and isinstance(RP.ARMED_AUDIT_S, float)
              and RP.LIVE_LIMIT_TERMS == ("mid+0.5half", "ask-1tick") and isinstance(EE.LIVE_READ_WAIT_S, float))
    env_read = [w for w in ("os.environ", "getenv", "config.") if w in inspect.getsource(RP.pointer_1m)
                + inspect.getsource(RP.live_limit) + inspect.getsource(RP.audit_armed)]
    check("P9 ZERO BROKER CALLS ADDED, NOT A KNOB: a paper pointer fire + its audit reach no session / account; the new "
          "code names no broker / REST call and reads no config / env; no config / configure.sh / ENV.md key; the "
          "constants live in the modules",
          rec9 is not None and not hits and not banned and not knob and consts and not env_read,
          f"rec {bool(rec9)} hits {hits} banned {banned} knob {knob} consts {consts} env {env_read}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("GREEN" if not FAILED else f"RED — {len(FAILED)} failed: {FAILED}")
    sys.exit(rc)
