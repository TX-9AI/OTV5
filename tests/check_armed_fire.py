#!/usr/bin/env python3
"""
tests/check_armed_fire.py  v5.7
v5.7  2026-12-24  OTV5 r219 (ENTRY.14; REC-20261218-5; the operator 2026-12-02: after a refusal only a better-priced
      later entry) — F12 AND F14 RE-PINNED, NOT DROPPED: the move's 3rd miss still logs MATRIX_FAIL (every post's projected
      vs realised, one 'matrix_fail' journal row) and the 3 posts / no 4th shot are unchanged, but the fire is no longer
      SPENT: the last missed shot is kept as the move's one re-entry (its contract and price, used False). F12's 4th ask
      of the SAME pre-fail staged row still posts nothing - now refused as a re-entry that is not strictly better
      ("RE-ENTRY not posted"), not as "post 4 refused"; F14's fail_ok reads the re-entry instead of _SPENT. The re-entry
      itself: tests/check_matrix_fail_reentry.py.
v5.6  2026-12-20  OTV5 r209 (ENTRY.12; the operator 2026-12-20: "Dont wait the 2 seconds then." / "use the next .25s read
      that comes in & pad it (lightly) over mark ... rapid fire if you have to chase") — RE-POINTED, NONE DROPPED.
      (1) F1-F15 are the CANDLE path, which r209 keeps as the fallback when no fresh live pointer exists: main() stubs
      runaway_plan.pointer_1m to None for them (the pointer path, its audit and disagreement are tests/
      check_live_pointer_fire P1-P5). (2) A staged post's limit is now the LIVE formula on the read at the post
      (runaway_plan.live_limit: min(mid + 0.5 x half, ask - 1 tick), never under the mid, capped at the ask), so F1 /
      F3 / F10 / F13 assert the posted limit = live_px(the resting record's live book), worked out here, and that the
      ASK CAP line names the looked-up / keyed / column cell's staged price ("matrix X (staged row)") - the lookup, the
      column pick and the keying they prove are unchanged; F14 / F15 assert the keyed / led rows as the shots' STAGED
      prices (signal.staged.limit) and every posted shot at the live formula. (3) F8's next-tick quote moves the mark
      above the live limit (chain_shift 0.10): at mid + a quarter spread an unchanged quote now touches the order on
      paper (MARK_TOUCH), which would fill it before the withdraw F8 proves. resend_at_post's wrapper passes r209's
      `live` keyword through. F2 / F14 / F15's spied "before" lists are still exactly CAP_READ.
v5.5  2026-12-18  OTV5 r208 (ENTRY.11; the operator 2026-12-18 "Yes": every staged Runaway post is capped at the live ask
      read at the post, and a missing / stale / crossed / zero-bid quote posts nothing) — F2 RE-POINTED, NOT WEAKENED,
      AND THE FIXTURE'S STREAM RESENDS AT THE POST. The fire path now reads ONE quote at the post (execution/
      entry_engine._live_ask_cap: lead_entry.read_book + lead_entry.fresh, the existing freshness rule); F2's spied set
      is unchanged and its "before" list must now be EXACTLY ["LE.read_book", "LE.fresh"] (that one read and its
      judgement - still no rest_quote / lead_limit / pricing / greeks / R / sizing / COMMIT.2 call before the order
      rests). NEW resend_at_post(): the live stream resends unchanged quotes on a ~1.5 s lattice (UNH 12-16: 74-84% of
      quote events identical), so right before each staged post (wrapping the REAL _live_ask_cap) the fixture store
      receives the contract's newest stored quote AGAIN, unchanged, 0.3 s before the post, and marks_flush = the post
      instant; nothing is priced differently (every fixture limit is under its ask: no cap binds). Installed for
      F1-F15 by main() and by check_box_flag_runaway R5; the cap itself is tests/check_entry_ask_cap's. F14's two
      spied shot posts and F15's fire and shot likewise read exactly CAP_READ (was nothing). Every other assertion
      unchanged.
v5.4  2026-12-17  OTV5 r205 (r205d LEAD; the operator 2026-12-17: "lead the Mark by padding which row of the matrix we
      select based on our impression of the tape speed... We have to lead it by one or more rows to properly one-shot
      it.") — NEW F15 (the row lead at the fire and on a keyed shot, both lookups, spied); F1-F14 run on the matrix built
      with k = 0 (ARMED_ROW_LEAD = 0, the unled matrix they were written on - with a lead the fixture's 1.71 / 2.01
      quote fills F8's order before its withdraw); every F1-F14 assertion unchanged.
v5.3  2026-12-17  OTV5 r205 (r205d; the operator's rule "Whatever the freshest variable we have will line up with a row on
      our matrix... We act on the earliest clue of what row we're on.") — F14 RE-POINTED, NOTHING DROPPED: shots 2 and 3
      are keyed to the matrix row of the quote that tested the previous shot (runaway_plan._ladder / shot_from_ladder,
      entry_engine._keyed_shot: the miss quote's mid against each row's cell m* in the shot's column; a row not ahead of
      the current shot's -> +1 row, as r205c). F14 now works out the expected row independently and asserts the posted
      limit and row S, that one ladder per contract is built at BUILD and shared by its cells, the S / delta fallback
      and the +1 rule by direct calls, and the spy (the F2 set + runaway_plan.fresh_obs) records nothing before the next
      shot rests. Every other F14 assertion and F1-F13 unchanged.
v5.2  2026-12-17  OTV5 r205 (r205c, the final build; the operator 2026-12-17 "Concur, on all points") — F14 RE-POINTED TO
      QUOTE-DRIVEN SHOTS, NOTHING DROPPED: the next pre-staged shot goes out the moment a NEW quote shows the resting shot
      missed, never on a clock (execution/entry_engine _shot_tested / next_shot_due / SHOT_POLL_S); SHOT_REST_S is the
      backstop band (an untested shot keeps resting past it, one log line); the move's 3rd (last) post rests on a quote
      miss and its RAN is the MATRIX_FAIL. F14 still asserts the pre-staged shots, the 4.5 / 3.0 / 1.5 s bands, the
      SHOT miss records, the two RAPID SHOT posts at the pre-staged limits and MATRIX_FAIL after the 3rd; it now also
      SPIES the slice that replaces a shot (the F2 spied set: nothing between the tested quote's slice and the next
      shot resting). F1-F13 unchanged.
v5.1  2026-12-17  OTV5 r205 (the r205b fix-up: the matrix's IV term) — F2 SPIES MORE, NOTHING DROPPED: the IV term's build-time
      calls (runaway_plan.iv_slope / iv_points_fit / iv_term and fill_observers.implied_vol, the IV inversion) join the
      spied set - none may run between the slice's fire_armed call and the resting order (the IV term is a field of the
      cell, worked out at the build). Every other assertion unchanged.
v5.0  2026-12-17  OTV5 r205 (ARMED) — new. THE FIRE IS A LOOKUP AND A POST: strategy/runaway_plan v5.7 fire_armed /
      next_due / closed_1m, main v5.58 _stage_runaway_armed / _post_armed_row / _observer_slice, execution/
      fill_observers v5.4 due_fn, execution/entry_engine v5.29 (the staged post, the withdraw), analysis/commitment v5.3
      blocks. The operator, 2026-12-16: "There should be no calculation when it fires, if you worked out the
      multi-point matrix ahead of it." / "Enter immediately upon a body close over the 50 & take our chances." /
      "Keep the commitment gate".

On check_armed_matrix's scratch store and clock, the REAL plan + strategy build the matrix, main's REAL stager stages it
(admission, COMMIT.2, sizes, the poster over a paper EntryEngine) and fire_armed posts:
  F1  SNAP: a body close beyond the 50 posts the row lookup(close) names - its contract, its staged limit, its size -
      as ONE resting paper order; nothing posts on a close that is not beyond the 50 (the matrix stands)
  F2  ZERO COMPUTATION ON THE FIRE PATH: spies on every quote read / freshness / pricing / greeks / R / sizing / COMMIT.2
      call (lead_entry.read_book, fresh, rest_quote, lead_limit, led_price, predicted_mark, _shift, entry_engine.
      _lead_book, runaway_plan.gamma_leverage_pick / build_matrix / price_row / sigma_15s / _basis / stage_one,
      criteria.r_verdict, RiskManager.size_for, commitment.blocks / gate; r205b: runaway_plan.iv_slope / iv_points_fit /
      iv_term, fill_observers.implied_vol) record NOTHING from the slice's call until
      the order is resting; the projected-vs-realised read comes after it
  F3  OFF GRID: a close beyond the grid snaps to the edge row, posts it, says OFF GRID and counts ARMED_STATS off_grid
  F4  ONCE, IN TIME: a matrix fires at most once; one older than ARMED_TTL_S never fires; a bar that closed before the
      build is ignored; a bar not yet final in the store waits (runaway_plan.closed_1m: a later row or the heartbeat
      >= its end + 0.5 s)
  F5  COMMIT.2 IS ONE ISOLATED PREDICATE: commitment.blocks() decides exactly as gate() for every state x mode; the
      matrix carries it as commit2_ok (set only from blocks() in main, read once in hold_reason); an ABANDONED side
      -> the fire is HELD ("COMMIT.2 ..."), nothing posts
  F6  THE SLICE REACTS AT THE CLOSE: fill_observers.sleep_observing with main's due_fn (runaway_plan.next_due) and a
      feed flushing every 2 s posts within ARMED_POLL_S (+ a hair) of the bar reaching the store, for flush phases
      0.1 / 1.0 / 1.9 s - never the next 15 s tick; main wires slice_fn=_observer_slice and due_fn=_armed_next_due,
      disarms at the top of every tick and stages right after the Runaway dispatch
  F7  LOGGING: the build's ARMED line, main's one STAGED line (no size line per row), the FIRE line (close, row, contract,
      limit, size, m*, cap, R) and the projected-vs-realised line (S, m, R, limit vs ask)
  F8  WITHDRAW: an ARMED fire whose bar's FINAL close (the next tick's frame) is not beyond the 50 -> the plan reports
      withdraw and the next tend (an observer slice's included) cancels ONE_SHOT_GONE_WITHDRAWN; the fire is NOT spent
  F9  ADMISSION: a DORMANT lane / the admission table refusing / the one-per-session cap -> admit_ok False with the reason
      and the fire HELD; sizes are size_for's on each row's own m*
  F10 THE TIME AXIS AT THE FIRE: the elapsed time since the close picks the column (0 / 1 / 2 / 3 s, later = 3 s LATE)
      and the post is that cell's own limit
  F11 MATRIX_MISS (the operator 2026-12-17: "If price is outrunning our matrix, that's a bot problem."): a Runaway RAN
      cancel and an off-grid acceptance close each log one WARNING with the symbol, contract, row, projected vs realised
      S, mark and ask, the miss in ticks and sigma, the matrix's age, and write one signal-journal "matrix_miss" row
  F12 THREE POSTS PER MOVE ("a second or third fire should catch it, or we need to work on that matrix"): the 2nd and
      3rd posts go out after RAN misses; the 3rd miss spends the fire and logs MATRIX_FAIL (+ a "matrix_fail" row); a
      4th post is refused
  F13 ANY COLUMN KEYS THE ROW (the operator 2026-12-17: "Whatever the freshest variable we have will line up with a row
      on our matrix. We don't need them all, we only need one"): by S, by mid and by delta the same row on a consistent
      matrix; the freshest of the underlying quote / the option quote / the greeks event keys the posted row (logged
      with its age); a second fresh observation keying a far row logs MATRIX_DISAGREE (record only, never blocks)
  F14 RAPID PRE-STAGED SHOTS ("It's like already knowing the windage & elevation... A wider spread may require a rapid
      second shot, god forbid a 3rd."): each cell's follow-ups are pre-staged; (v5.2) a shot is replaced the moment a
      NEW quote shows it missed (MATRIX_MISS SHOT) - the next shot posts in that slice with zero computation (spied);
      no quote within its spread-based SHOT_REST_S -> it keeps resting (the backstop, never cancelled untested); the
      3rd (last) post rests on a miss, MATRIX_FAIL on its RAN
  F15 (r205d) THE ROW LEAD: k = 2 -> the fire posts the keyed row's led limit (min(cell 2 rows ahead, own ask - 1 tick),
      built at BUILD) and a miss quote's shot posts its keyed row's led limit; the spy (F2's set + fresh_obs, tape_lead,
      row_lead, _apply_lead) records nothing before either order rests
Born red on r204 (no runaway_plan.fire_armed): F1-F14 (F15: red on r205d as first built, no lead).
Run:  python3 tests/check_armed_fire.py
"""
import ast
import logging
import os
import sys
from datetime import datetime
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
except SystemExit:
    print("NOT RUN - tests/check_armed_matrix could not import")
    sys.exit(2)
RP, LE = A.RP, A.LE
HAVE = hasattr(RP, "fire_armed")
if HAVE:
    import main as M
    from execution import entry_engine as EE
    from execution import fill_observers as FO
    from analysis import commitment as CM
    from strategy import criteria as CR
    from risk import risk_manager as RMm
    import execution.paper_fill as PF
    from strategy.runaway_continuation import RunawayContinuationStrategy


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.msgs = []

    def emit(self, r):
        self.msgs.append((r.name, r.getMessage()))


CAP = Cap()
for _n in ("strategy.runaway_plan", "execution.entry_engine", "__main__", "main", "risk.risk_manager"):
    logging.getLogger(_n).addHandler(CAP)
    logging.getLogger(_n).setLevel(logging.INFO)
    logging.getLogger(_n).propagate = False


def msgs(needle, name=None):
    return [m for n, m in CAP.msgs if needle in m and (name is None or n == name)]


class Tracing(dict):
    """entry_engine._RESTING stand-in: the moment an order rests is an event in the same stream as the spies."""
    def __init__(self, ev):
        super().__init__()
        self.ev = ev

    def __setitem__(self, k, v):
        self.ev.append("POST")
        super().__setitem__(k, v)


SPIED = [("LE", "read_book"), ("LE", "fresh"), ("LE", "rest_quote"), ("LE", "lead_limit"), ("LE", "led_price"),
         ("LE", "predicted_mark"), ("LE", "_shift"), ("EE", "_lead_book"), ("RP", "gamma_leverage_pick"),
         ("RP", "build_matrix"), ("RP", "price_row"), ("RP", "sigma_15s"), ("RP", "_basis"), ("RP", "stage_one"),
         ("CR", "r_verdict"), ("CM", "blocks"), ("CM", "gate"),
         ("RP", "iv_slope"), ("RP", "iv_points_fit"), ("RP", "iv_term"), ("FO", "implied_vol")]   # r205b: the IV term


CAP_READ = ["LE.read_book", "LE.fresh"]   # r208 (ENTRY.11): the live-ask cap's one read + its freshness rule, at the post


def live_px(r_):
    """r209 (ENTRY.12) - the limit a staged post must carry on its resting record's LIVE book: runaway_plan.live_limit
    (min(mid + 0.5 x half, ask - 1 tick), never under the mid) capped at the ask snapped down - worked out here
    independently of entry_engine's call."""
    from execution.entry_ladder import _increment
    from execution.tick_size import snap_fill
    b, a = float(r_.bid), float(r_.ask)
    inc = _increment(A.SYM, a, b, a)
    m, h = 0.5 * (a + b), 0.5 * (a - b)
    lim = min(snap_fill(m + 0.5 * h + 1e-9, "sell", inc=inc), snap_fill(a - 0.5 * inc, "sell", inc=inc))
    if lim < m - 1e-9:
        lim = snap_fill(m - 1e-9, "buy", inc=inc)
    return min(lim, snap_fill(a, "sell", inc=inc))


def staged_named(occ, staged_limit):
    """r209 - the ASK CAP line names the staged row's price beside the live one ("matrix X (staged row)")."""
    return any(f"matrix {float(staged_limit):.2f} (staged row)" in x for x in msgs(f"{occ} ASK CAP"))


def spy_on(ev):
    mods = {"LE": LE, "EE": EE, "RP": RP, "CR": CR, "CM": CM, "FO": FO}
    saved = []
    for mn, fn in SPIED:
        mod = mods[mn]
        real = getattr(mod, fn)

        def mk(real=real, tag=f"{mn}.{fn}"):
            def spy(*a, **k):
                ev.append(tag)
                return real(*a, **k)
            return spy
        saved.append((mod, fn, real))
        setattr(mod, fn, mk())
    real_sz = RMm.RiskManager.size_for

    def sz(self, *a, **k):
        ev.append("RiskManager.size_for")
        return real_sz(self, *a, **k)
    RMm.RiskManager.size_for = sz
    saved.append((RMm.RiskManager, "size_for", real_sz))

    def undo():
        for mod, fn, real in saved:
            setattr(mod, fn, real)
    return undo


def resend_at_post():
    """r208 (ENTRY.11) - wrap the REAL entry_engine._live_ask_cap: just before it reads, the fixture's stream resends the
    contract's newest stored quote UNCHANGED at the post instant - 0.3 s (quote_series) and marks_flush = the post
    instant. Returns undo(). Direct sqlite (not lead_entry): F2's spies see only the cap's own read."""
    real = EE._live_ask_cap

    def wrap(contract, staged, limit, symbol="", **kw):
        try:
            sym = str(getattr(contract, "streamer_symbol", "") or getattr(staged, "sym", "") or "")
            now = float(EE.time.time())
            c = A.db()
            q = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                          "ts_epoch <= ? ORDER BY ts_epoch DESC LIMIT 1", (sym, now)).fetchone()
            cm = c.execute("SELECT updated_epoch, bid, ask FROM chain_marks WHERE streamer_symbol = ?",
                           (sym,)).fetchone()
            best = max([x for x in (q, cm) if x], key=lambda x: float(x[0]), default=None)
            if best is not None:
                c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (sym, now - 0.3, best[1], best[2]))
            c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (now,))
            c.commit()
            c.close()
        except Exception:                                       # noqa: BLE001
            pass
        return real(contract, staged, limit, symbol, **kw)
    EE._live_ask_cap = wrap
    return lambda: setattr(EE, "_live_ask_cap", real)


def fresh_engine_state():
    for n in ("_RESTING", "_SPENT", "_NOQUOTE", "_THESIS", "_PINS", "_MOVE_POSTS"):
        d = getattr(EE, n, None)
        if isinstance(d, dict):
            d.clear()
    if type(EE._RESTING) is not dict:
        EE._RESTING = {}
    RP.ARMED.clear()
    del RP.ARMED_LOG[:]
    for k in RP.ARMED_STATS:
        RP.ARMED_STATS[k] = 0


def setup_clock(t):
    A.set_clock(t)
    EE.time = A.CLOCK
    EE.now_et = lambda: datetime.fromtimestamp(A.CLOCK.t, A.ET)
    M.now_et = EE.now_et
    try:
        from utils import blind_reacquire as BR
        BR.hold = lambda *a, **k: ""
    except Exception:                                           # noqa: BLE001
        pass


def armed(commit_state="COMMITTED", paper=True, contracts_budget=None):
    """build (plan + strategy) and stage (main) a long matrix at T0: the 50 at 336.00, the price ~335.95."""
    fresh_engine_state()
    ch, u = A.seed()
    setup_clock(A.T0)
    st = RunawayContinuationStrategy()
    st.generate_signal(orb=A.orb(), atr_pct=0.2, price_now=u, now_et="09:40", chain=ch,
                       df_1m=A.df_1m(A.T0, 335.9))
    m = RP.ARMED.get("RunawayContinuation")
    ctx = {"price": u, "commitment": {"long": {"state": commit_state}, "short": {"state": "NEUTRAL"}}}
    if m is not None:
        M._stage_runaway_armed(ctx, None, NS(paper_trading=paper))
    return m, ctx, u


def bar(close, start=None, final=True):
    s = (int(A.T0 // 60) * 60) if start is None else start
    return lambda sym, now: ((s, float(close)), final)


def main():
    if not HAVE:
        for n in ("F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "F13", "F14", "F15"):
            check(f"{n} (r205 ARMED fire not present)", False, "r204")
        return 1
    real_rest = LE.rest_quote
    LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    undo_resend = resend_at_post()                               # r208: the stream resends at each staged post
    real_ptr = getattr(RP, "pointer_1m", None)
    if real_ptr is not None:                                     # r209: F1-F15 are the CANDLE path = the fallback
        RP.pointer_1m = lambda *a, **k: None                     # (no fresh pointer); the pointer: check_live_pointer_fire
    try:
        RP.ARMED_ROW_LEAD = 0                                    # r205d: F1-F14 on the unled matrix they were built on
        rc = _main()
        RP.ARMED_ROW_LEAD = real_lead
        return _f15() or rc
    finally:
        undo_resend()
        if real_ptr is not None:
            RP.pointer_1m = real_ptr
        RP.ARMED_ROW_LEAD = real_lead
        LE.rest_quote = real_rest
        fresh_engine_state()


def _main():
    T0 = A.T0
    end = int(T0 // 60) * 60 + 60.0
    # ── F1 snap ────────────────────────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    staged = m is not None and m.staged
    setup_clock(end + 0.6)
    r_nf = RP.fire_armed(now=end + 0.6, reader=bar(335.97))
    nf_ok = r_nf is None and not EE._RESTING and not m.fired
    setup_clock(end + 60.6)
    m.built_at = end + 50.0                                      # a fresh build (TTL) for the next bar
    row, off = m.lookup(336.04)
    CAP.msgs.clear()
    rec = RP.fire_armed(now=end + 60.6, reader=bar(336.04, start=end))
    rs = list(EE._RESTING.values())
    check("F1 SNAP: a body close beyond the 50 posts lookup(close)'s row - contract, staged limit, size - as ONE "
          "resting paper order; a close not beyond posts nothing and the matrix stands",
          staged and nf_ok and rec is not None and not rec.get("held") and len(rs) == 1 and rs[0].occ == row.occ
          and abs(rs[0].limit - live_px(rs[0])) < 1e-9 and staged_named(row.occ, row.limit)   # r209: the live price
          and rs[0].contracts == row.contracts and row.contracts >= 1
          and not off, f"staged {staged} nf {r_nf} {nf_ok} rec {rec} rs {[(x.occ, x.limit, x.contracts) for x in rs]} "
                       f"row {row and row.line()}")

    # ── F2 zero computation ────────────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    ev = []
    EE._RESTING = Tracing(ev)
    undo = spy_on(ev)
    try:
        setup_clock(end + 0.6)
        rec = RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    finally:
        undo()
        tr = EE._RESTING
        EE._RESTING = dict(tr)
    before = ev[:ev.index("POST")] if "POST" in ev else ev
    after = ev[ev.index("POST") + 1:] if "POST" in ev else []
    check("F2 ZERO COMPUTATION: from the slice's fire_armed call until the order rests, no pricing / greeks / R / "
          "sizing / COMMIT.2 / REST call - only (r208) the live-ask cap's ONE quote read and its freshness judgement; "
          "the realised read comes after the post",
          rec is not None and "POST" in ev and before == CAP_READ and "LE.read_book" in after,
          f"before {before} after {after} rec {rec}")

    # ── F3 off grid ────────────────────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    far = m.S_list[-1] + 1.0
    CAP.msgs.clear()
    rec = RP.fire_armed(now=end + 0.6, reader=bar(far))
    rs = list(EE._RESTING.values())
    edge = m.rows[-1]
    check("F3 OFF GRID: a close beyond the grid snaps to the edge row, posts it, says OFF GRID, counts it",
          rec is not None and rec["off_grid"] and rec["S"] == edge.S and len(rs) == 1
          and abs(rs[0].limit - live_px(rs[0])) < 1e-9 and staged_named(edge.occ, edge.limit)   # r209: the live price
          and RP.ARMED_STATS["off_grid"] == 1 and msgs("OFF GRID"),
          f"rec {rec} rs {[(x.occ, x.limit) for x in rs]} stats {RP.ARMED_STATS}")

    # ── F4 once, in time ───────────────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    early = RP.fire_armed(now=end + 0.6, reader=bar(336.05, start=end - 120))     # closed before the build
    notfin = RP.fire_armed(now=end + 0.6, reader=bar(336.05, final=False))
    first = RP.fire_armed(now=end + 0.7, reader=bar(336.05))
    again = RP.fire_armed(now=end + 0.9, reader=bar(336.06))
    m2, _c, _u = armed()
    stale = RP.fire_armed(now=A.T0 + RP.ARMED_TTL_S + 0.5, reader=bar(336.05))
    # closed_1m finality on the store
    c = A.db()
    c.execute("DELETE FROM candles")
    c.execute("DELETE FROM feed_meta")
    c.execute("INSERT INTO candles VALUES (?, '1m', ?, 336, 336.1, 335.9, 336.03, 10)", (A.SYM, int((end - 60) * 1000)))
    c.execute("INSERT INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (end + 0.2,))
    c.commit()
    nf1 = RP.closed_1m(A.SYM, end + 0.3)
    c.execute("UPDATE feed_meta SET last_write_epoch = ?", (end + 0.6,))
    c.commit()
    f1 = RP.closed_1m(A.SYM, end + 0.7)
    c.execute("INSERT INTO candles VALUES (?, '1m', ?, 336, 336.1, 335.9, 336.05, 10)", (A.SYM, int(end * 1000)))
    c.execute("UPDATE feed_meta SET last_write_epoch = ?", (end + 0.1,))
    c.commit()
    f2 = RP.closed_1m(A.SYM, end + 0.3)
    c.close()
    check("F4 ONCE, IN TIME: a bar closed before the build is ignored; a bar not final waits; one fire per matrix; a "
          "matrix past ARMED_TTL_S never fires; closed_1m is final on a later row or the heartbeat >= end + 0.5 s",
          early is None and notfin is None and first is not None and again is None and stale is None
          and nf1 is not None and nf1[1] is False and f1 == ((end - 60, 336.03), True)
          and f2 == ((end - 60, 336.03), True),
          f"early {early} notfin {notfin} first {bool(first)} again {again} stale {stale} nf1 {nf1} f1 {f1} f2 {f2}")

    # ── F5 COMMIT.2 one predicate ──────────────────────────────────────────────────────────────────────────────────
    bad = []
    sig = NS(strategy_name="RunawayContinuation", direction="long", option_side="call", strike=340.0,
             entry_premium=1.0, underlying_entry=336.0, underlying_stop=0.0)
    for mode in ("trade", "log", "off"):
        for snap in ({"long": {"state": "ABANDONED"}}, {"long": {"state": "COMMITTED"}},
                     {"long": {"state": "NEUTRAL"}}, {"err": "no bars"}, None):
            cx = {"commitment": snap, "price": 336.0}
            g = CM.gate(sig, cx, mode=mode, paper=True, contracts=1)
            b = CM.blocks(sig, cx, mode=mode)[0]
            if g != b:
                bad.append((mode, snap, g, b))
    g0, b0 = CM.gate(sig, {}, mode="trade", paper=True), CM.blocks(sig, {}, mode="trade")[0]
    m, ctx, u = armed(commit_state="ABANDONED")
    setup_clock(end + 0.6)
    rec = RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    held = rec is not None and "COMMIT.2" in (rec.get("held") or "") and not EE._RESTING
    rsrc = open(os.path.join(ROOT, "strategy", "runaway_plan.py")).read()
    msrc = open(os.path.join(ROOT, "main.py")).read()
    hold_src = rsrc[rsrc.index("    def hold_reason(self, row)"):rsrc.index("def disarm(")]
    one = (hold_src.count("commit2_ok") == 1 and msrc.count("m.commit2_ok = ") == 1
           and msrc.count("m.commit2_ok, m.commit2_why = False, \"no priced row\"") == 1
           and "m.commit2_ok = not _blk" in msrc and "_cm.blocks(cen.signal, ctx, mode=COMMIT_GATE_MODE)" in msrc)
    check("F5 COMMIT.2 is ONE isolated predicate: blocks() == gate() for every state x mode; set only from blocks() in "
          "main, read once in hold_reason; an ABANDONED side -> the fire HELD, nothing posts",
          not bad and g0 == b0 is False and held and one and m.commit2_ok is False,
          f"bad {bad} held {held} rec {rec} one {one}")

    # ── F6 the slice reacts at the close ───────────────────────────────────────────────────────────────────────────
    lat = {}
    for phase in (0.1, 1.0, 1.9):
        m, ctx, u = armed()
        t_build = A.T0
        c = A.db()
        c.execute("DELETE FROM candles")
        c.execute("DELETE FROM feed_meta")
        c.execute("INSERT INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (t_build,))
        c.commit()
        c.close()
        clk = A.CLOCK
        clk.t = t_build + 0.4                                    # the tick ended; its sleep begins
        flushes = [end - 60 + phase + 2.0 * k for k in range(40)]
        state = {"next": 0, "posted": None}

        def _sleep(s):
            t_new = clk.t + s
            while state["next"] < len(flushes) and flushes[state["next"]] <= t_new:
                ft = flushes[state["next"]]
                cc = A.db()
                if ft >= end:                                    # the 09:40 bar's final row, then 09:41's first
                    cc.execute("INSERT OR REPLACE INTO candles VALUES (?, '1m', ?, 336, 336.1, 335.9, 336.05, 10)",
                               (A.SYM, int((end - 60) * 1000)))
                    cc.execute("INSERT OR REPLACE INTO candles VALUES (?, '1m', ?, 336.05, 336.06, 336.04, 336.05, 1)",
                               (A.SYM, int(end * 1000)))
                else:
                    cc.execute("INSERT OR REPLACE INTO candles VALUES (?, '1m', ?, 336, 336.1, 335.9, 335.98, 10)",
                               (A.SYM, int((end - 60) * 1000)))
                cc.execute("INSERT OR REPLACE INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (ft,))
                cc.commit()
                cc.close()
                state["next"] += 1
            clk.t = t_new

        def _slice():
            if RP.ARMED and state["posted"] is None:
                r = RP.fire_armed(now=clk.t)
                if r is not None and r.get("t_post") is not None:
                    state["posted"] = clk.t
        FO.sleep_observing(15.0 - 0.4, lambda: [], lambda: None, _sleep=_sleep, _clock=clk.time, slice_fn=_slice,
                           due_fn=lambda: RP.next_due(clk.t))
        first_final = min(f for f in flushes if f >= end)
        lat[phase] = (None if state["posted"] is None else round(state["posted"] - first_final, 3),
                      round(first_final - end, 3))
    print(f"  (F6 post - final flush, s / flush lag after the minute, s: {lat})")
    wiring = ("slice_fn=lambda: _observer_slice(state)," in msrc and "due_fn=_armed_next_due)" in msrc
              and msrc.index('_armed_disarm("a new tick")') < msrc.index("_check_blindness(state)\n")
              and msrc.index("_stage_runaway_armed(ctx, ms, state, _sigj)") > msrc.index(
                  "rc_sig = _safe_strategy(\"RunawayContinuation\"")
              and "_RP.fire_armed()" in msrc)
    check("F6 THE SLICE REACTS AT THE CLOSE: with the boundary-aligned due_fn the post lands within ARMED_POLL_S (+ a "
          "hair) of the bar's final flush, for flush phases 0.1 / 1.0 / 1.9 s; main wires _observer_slice + "
          "_armed_next_due, disarms each tick, stages after the dispatch",
          all(v[0] is not None and 0.0 <= v[0] <= RP.ARMED_POLL_S + 0.06 for v in lat.values()) and wiring,
          f"post - final flush (s), flush lag: {lat} wiring {wiring}")

    # ── F7 logging ─────────────────────────────────────────────────────────────────────────────────────────────────
    CAP.msgs.clear()
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    staged_lines = msgs("[armed] RunawayContinuation STAGED")
    size_lines = msgs("Position size")
    fire_lines = msgs("[armed] RunawayContinuation FIRE on the")
    pvr = msgs("projected vs realised")
    check("F7 LOGGING: ARMED (sigma, span, rows), ONE STAGED line and no per-row size line, the FIRE line (close, row, "
          "contract, limit, size, m*, cap, R), the projected-vs-realised line (S, m, R, limit vs ask)",
          msgs("ARMED long") and len(staged_lines) == 1 and not size_lines and fire_lines
          and all(k in fire_lines[0] for k in ("body close", "row S", "column +", "BUY x", "projected m*", "drifted S", "projected ask", "cap bound", "R "))
          and pvr and all(k in pvr[0] for k in ("S ", "m* ", "R* ", "limit ")),
          f"staged {staged_lines} size {size_lines[:2]} fire {fire_lines} pvr {pvr}")

    # ── F8 withdraw ────────────────────────────────────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    rec = RP.fire_armed(now=end + 0.6, reader=bar(336.02))
    posted = len(EE._RESTING) == 1
    setup_clock(end + 3.0)                                       # the next tick: the bar's final close is 335.99
    ch, u = A.seed(t_end=end + 3.0, chain_shift=0.10)          # r209: the mark moved above the live limit (no touch)
    from strategy.runaway_plan import RunawayPlan
    RunawayPlan().prepare(orb=A.orb(), atr_pct=0.2, price_now=335.99, now_et="09:41", chain=ch,
                          df_1m=A.df_1m(end + 3.0, 335.99))
    th = dict(EE._THESIS.get("RunawayContinuation") or {})
    eng = EE.EntryEngine(paper_trading=True)
    CAP.msgs.clear()
    EE.tend_resting(eng, fills_only=True)
    gone = msgs("ONE_SHOT_GONE_WITHDRAWN")
    check("F8 WITHDRAW: the final close not beyond the 50 -> the plan's withdraw report; the observer slice's tend "
          "cancels ONE_SHOT_GONE_WITHDRAWN; the fire is NOT spent",
          rec is not None and posted and th.get("withdraw") is True and gone and not EE._RESTING and not EE._SPENT,
          f"rec {bool(rec)} posted {posted} th {th} gone {gone} resting {len(EE._RESTING)} spent {EE._SPENT}")

    # ── F9 admission ───────────────────────────────────────────────────────────────────────────────────────────────
    res = {}
    real_adm, real_one, real_route = M._admission_allows, M._one_per_session_used, M._router.route
    try:
        M._admission_allows = lambda name: False
        m, ctx, u = armed()
        res["table"] = (m.admit_ok, m.admit_why)
        M._admission_allows = real_adm
        M._one_per_session_used = lambda name: True
        m, ctx, u = armed()
        res["cap"] = (m.admit_ok, m.admit_why)
        setup_clock(end + 0.6)
        rec = RP.fire_armed(now=end + 0.6, reader=bar(336.05))
        res["held"] = (rec or {}).get("held"), len(EE._RESTING)
        M._one_per_session_used = real_one
        M._router.route = lambda name, paper: M._router.DORMANT
        m, ctx, u = armed()
        res["dormant"] = (m.admit_ok, m.admit_why)
    finally:
        M._admission_allows, M._one_per_session_used, M._router.route = real_adm, real_one, real_route
    m, ctx, u = armed()
    rm = M.get_risk_manager()
    sz_bad = [(r.S, r.contracts) for r in m.rows if r.signal is not None and r.size_ok
              and r.contracts != rm.size_for("long_debit", premium=r.signal.entry_premium, budget_usd=None,
                                             stop_premium=M._sizing_stop_premium(r.signal), grade="UNGRADED",
                                             scaled=M._scaling_on(r.signal)).contracts]
    check("F9 ADMISSION: the admission table / the one-per-session cap / a DORMANT lane -> admit_ok False with the reason, "
          "the fire HELD; each row's size is size_for on its own m*",
          res.get("table", (1,))[0] is False and "admission" in res["table"][1]
          and res.get("cap", (1,))[0] is False and "one per session" in res["cap"][1]
          and res.get("held", ("", 1))[0] and "admission" in res["held"][0] and res["held"][1] == 0
          and res.get("dormant", (1,))[0] is False and "DORMANT" in res["dormant"][1] and not sz_bad,
          f"{res} sz {sz_bad[:3]}")

    # ── F10 the column pick ────────────────────────────────────────────────────────────────────────────────────────
    picks = {}
    for el, want_col in ((0.3, 0.0), (0.6, 1.0), (1.4, 1.0), (2.2, 2.0), (3.1, 3.0), (6.0, 3.0)):
        m, ctx, u = armed()
        row, _o = m.lookup(336.05)
        want = row.cells[want_col].limit
        setup_clock(end + el)
        CAP.msgs.clear()
        rec = RP.fire_armed(now=end + el, reader=bar(336.05))
        rs = list(EE._RESTING.values())
        picks[el] = (rec and rec.get("column"), rs[0].limit if rs else None,     # r209: the live price posts; the
                     live_px(rs[0]) if rs else want, rec and rec.get("late"),     # cell's own limit is the staged
                     staged_named(row.occ, want))                                 # price the ASK CAP line names
    check("F10 THE TIME AXIS AT THE FIRE: the elapsed time since the close picks the nearest column (0 / 1 / 2 / 3 s; "
          "later snaps to 3 s, flagged LATE) and the post is that cell's own limit",
          all(v[0] == c and v[1] is not None and abs(v[1] - v[2]) < 1e-9 and v[4] for (k, v), c in
              zip(sorted(picks.items()), (0.0, 1.0, 1.0, 2.0, 3.0, 3.0)))
          and picks[6.0][3] is True and picks[0.3][3] is False, f"{picks}")

    # ── F11 MATRIX_MISS ────────────────────────────────────────────────────────────────────────────────────────────
    import json as _json
    jdir = os.environ.get("OT_SIGNAL_JOURNAL_DIR") or ""

    def jrows(ev):
        out = []
        for root, _d, fs in os.walk(jdir):
            for f in fs:
                if f.endswith(".jsonl"):
                    for ln in open(os.path.join(root, f)):
                        try:
                            j = _json.loads(ln)
                        except Exception:                       # noqa: BLE001
                            continue
                        if j.get("event") == ev:
                            out.append(j)
        return out
    n0 = len(jrows("matrix_miss"))
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    eng = M.get_entry_engine(True)
    CAP.msgs.clear()
    real_ran = EE._ran
    EE._ran = lambda r: True
    try:
        for r_ in EE._RESTING.values():
            r_.last_ask = A.CLOCK.t
        setup_clock(end + 3.0)
        EE.tend_resting(eng)
    finally:
        EE._ran = real_ran
    miss_lines = msgs("MATRIX_MISS RAN", "strategy.runaway_plan")
    jm = jrows("matrix_miss")[n0:]
    fields = ("symbol", "contract", "row_S", "real_S", "miss_ticks", "miss_sigma", "m_star", "real_mark", "ask_cap",
              "real_ask", "matrix_age_s")
    ran_ok = (miss_lines and all(k in miss_lines[0] for k in ("row S", "projected S", "realised", "ticks", "sigma",
                                                             "mark m*", "ask cap", "built"))
              and jm and all(k in jm[-1]["miss"] for k in fields) and jm[-1]["miss"]["kind"] == "RAN"
              and jm[-1]["miss"]["row_S"] is not None and jm[-1]["miss"]["matrix_age_s"] is not None
              and not EE._SPENT and msgs("ONE_SHOT_GONE_RAN"))
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    n1 = len(jrows("matrix_miss"))
    RP.fire_armed(now=end + 0.6, reader=bar(m.S_list[-1] + 1.0))
    jo = jrows("matrix_miss")[n1:]
    off_ok = jo and jo[-1]["miss"]["kind"] == "OFF_GRID" and all(k in jo[-1]["miss"] for k in fields)
    check("F11 MATRIX_MISS: a Runaway RAN cancel logs one WARNING (symbol, contract, row, projected vs realised S, mark, "
          "ask, miss in ticks and sigma, matrix age) and writes one signal-journal 'matrix_miss' row, the fire NOT spent; "
          "an off-grid acceptance close does the same (kind OFF_GRID)",
          ran_ok and off_ok, f"lines {miss_lines[:1]} journal {jm[-1:] if jm else jm} off {jo[-1:] if jo else jo}")

    # ── F12 three posts per move, then MATRIX_FAIL ─────────────────────────────────────────────────────────────────
    m, ctx, u = armed()
    setup_clock(end + 0.6)
    RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    row, _o = m.lookup(336.05)
    n2 = len(jrows("matrix_fail"))
    posted = [len(EE._RESTING)]
    EE._ran = lambda r: True
    CAP.msgs.clear()
    try:
        for k in range(3):
            for r_ in EE._RESTING.values():
                r_.last_ask = A.CLOCK.t
            setup_clock(A.CLOCK.t + 3.0)
            EE.tend_resting(eng)                                 # RAN -> MATRIX_MISS (3rd -> MATRIX_FAIL)
            if k < 2:
                setup_clock(A.CLOCK.t + 1.0)
                eng.enter(signal=row.signal, sizing=row.sizing)  # the next post (the row's staged price)
                posted.append(len(EE._RESTING))
        spent = dict(EE._SPENT)
        _mv12 = list(EE._MOVE_POSTS.values())
        reent = dict((_mv12[0].get("reentry") or {})) if _mv12 else {}   # r219: the one re-entry, not spent
        EE._SPENT.clear()                                        # a 4th ask of the same staged row is refused
        setup_clock(A.CLOCK.t + 1.0)
        fourth = eng.enter(signal=row.signal, sizing=row.sizing)
    finally:
        EE._ran = real_ran
    fail_lines = msgs("MATRIX_FAIL", "strategy.runaway_plan")
    jf = jrows("matrix_fail")[n2:]
    check("F12 THREE POSTS PER MOVE: after a RAN miss the 2nd and 3rd posts go out; the 3rd miss logs MATRIX_FAIL (all "
          "three posts' projected vs realised, one 'matrix_fail' journal row) and (r219) leaves the fire UNSPENT with ONE "
          "re-entry at the last missed shot's price; a 4th ask of the same staged row posts nothing (not better)",
          posted == [1, 1, 1] and not spent and reent.get("used") is False
          and abs(float(reent.get("limit") or 0) - float(jf[-1]["fail"]["posts"][-1]["limit"] if jf else -1)) < 1e-9
          and fail_lines and "post 3" in fail_lines[0] and jf and len(jf[-1]["fail"]["posts"]) == 3
          and fourth is None and not EE._RESTING and msgs("RE-ENTRY not posted"),
          f"posted {posted} spent {spent} reentry {reent} fail {fail_lines[:1]} journal {len(jf)} fourth {fourth} "
          f"refused {msgs('RE-ENTRY not posted')[:1]}")

    # ── F13 any column keys the row; the freshest variable wins ────────────────────────────────────────────────────
    m, ctx, u = armed()
    cons = []
    for r in [x for x in m.rows if x.fire and x.contract is not None]:
        c0 = r.cells[0.0]
        same = (m.lookup_by("S", r.S, r.occ, 0.0) is r and m.lookup_by("mid", c0.m_star, r.occ, 0.0) is r
                and m.lookup_by("delta", c0.delta, r.occ, 0.0) is r)
        cons.append(same)
    row, _o = m.lookup(336.05)
    want = {}
    for kind, val_row in (("mid", 336.09), ("delta", 336.11), ("S", 336.07)):
        tgt = m.lookup_by("S", val_row, row.occ, 1.0)
        want[kind] = tgt.S
    keyed = {}
    for kind in ("mid", "delta", "S"):
        m, ctx, u = armed()
        row, _o = m.lookup(336.05)
        tgt = m.lookup_by("S", {"mid": 336.09, "delta": 336.11, "S": 336.07}[kind], row.occ, 1.0)
        c1 = tgt.cells[1.0]
        cc = A.db()
        cc.execute("CREATE TABLE IF NOT EXISTS greeks_series (streamer_symbol TEXT, ts_epoch REAL, delta REAL)")
        cc.execute("DELETE FROM greeks_series")
        t_new = end + 0.5
        if kind == "mid":
            cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (row.sym, t_new, c1.m_star - 0.01, c1.m_star + 0.01))
        elif kind == "delta":
            cc.execute("INSERT INTO greeks_series VALUES (?,?,?)", (row.sym, t_new, c1.delta))
        else:
            cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (A.SYM, t_new, 336.06, 336.08))
        cc.commit()
        cc.close()
        setup_clock(end + 0.6)
        CAP.msgs.clear()
        rec = RP.fire_armed(now=end + 0.6, reader=bar(336.05))
        rs = list(EE._RESTING.values())
        keyed[kind] = (rec.get("keyed"), rec.get("S"), tgt.S, rs[0].limit if rs else None,      # r209: the live
                       live_px(rs[0]) if rs else None, bool(msgs("keyed by " + kind)),             # price posts, the
                       staged_named(row.occ, c1.limit))                                            # keyed cell named
    # disagreement: a fresh mid keys a far row while the underlying (as fresh) keys the near one
    m, ctx, u = armed()
    row, _o = m.lookup(336.05)
    far = m.lookup_by("S", 336.15, row.occ, 1.0)
    cc = A.db()
    cc.execute("DELETE FROM greeks_series")
    cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (A.SYM, end + 0.45, 336.04, 336.06))
    cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (row.sym, end + 0.5, far.cells[1.0].m_star - 0.01,
                                                             far.cells[1.0].m_star + 0.01))
    cc.commit()
    cc.close()
    setup_clock(end + 0.6)
    CAP.msgs.clear()
    n3 = len(jrows("matrix_disagree"))
    rec = RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    dis_ok = (rec.get("disagree") and msgs("MATRIX_DISAGREE") and len(jrows("matrix_disagree")) == n3 + 1
              and rec.get("t_post") is not None)
    check("F13 ANY COLUMN KEYS THE ROW: on a consistent matrix the lookup by S, by mid and by delta returns the same row; "
          "the FRESHEST observation (option mid / delta / underlying) keys the posted row and is logged with its age; "
          "a second fresh observation keying a far row logs MATRIX_DISAGREE (+ a journal row) and does not block the post",
          cons and all(cons) and all(v[0] == k and v[1] == v[2] and v[3] is not None and abs(v[3] - v[4]) < 1e-9 and v[5]
                                     and v[6]
                                     for k, v in keyed.items()) and dis_ok,
          f"consistent {sum(cons)}/{len(cons)} keyed {keyed} disagree {rec.get('disagree')}")

    # ── F14 rapid pre-staged shots, QUOTE-DRIVEN (r205c) ───────────────────────────────────────────────────────────
    rests = (EE.shot_rest_s(1.00, 1.04), EE.shot_rest_s(1.00, 1.12), EE.shot_rest_s(1.00, 1.40))
    m, ctx, u = armed()
    row, _o = m.lookup(336.05)
    setup_clock(end + 0.6)
    RP.fire_armed(now=end + 0.6, reader=bar(336.05))
    eng = M.get_entry_engine(True)
    shots = list(row.cells[1.0].staged_price.shots)
    rs0 = list(EE._RESTING.values())
    rest = rs0[0].rest_s if rs0 else None
    trail = [(round(A.CLOCK.t, 2), rs0[0].limit if rs0 else None)]
    CAP.msgs.clear()
    early = backstop = due = None
    zero = []
    still3 = fail_ok = False

    def miss_quote(r_, dt=0.05, near=False):                     # a NEW quote (after the post): mark and ask above it
        b_, a_ = (r_.limit, r_.limit + 0.02) if near else (r_.limit + 0.10, r_.limit + 0.30)
        cc = A.db()
        cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (r_.sym, A.CLOCK.t - dt, b_, a_))
        cc.commit()
        cc.close()
        return 0.5 * (b_ + a_)

    rl_all = m.rows_of(row.occ)                                  # r205d: the expected keyed row, worked out here

    def expect(cur_S, col, mid):
        ok_ = [i for i, x in enumerate(rl_all) if x.cells.get(col) is not None and x.cells[col].limit is not None]
        if not ok_:
            return None
        best = min(ok_, key=lambda i: abs(rl_all[i].cells[col].m_star - mid))
        i_cur = min(range(len(rl_all)), key=lambda i: abs(rl_all[i].S - cur_S))
        if best <= i_cur:                                        # not ahead of the shot's row (a long): +1 row
            best = min(i_cur + 1, len(rl_all) - 1)
        return rl_all[best].cells[col].limit, rl_all[best].S
    want_keyed, keyed_how, live_ok = [], [], []                 # r209: every shot posts the live price
    real_ran = EE._ran
    try:
        if rs0:
            setup_clock(rs0[0].t_post + rest - 0.2)
            due = EE.next_shot_due()
            EE.tend_resting(eng, fills_only=True)                # inside the rest, no new quote: nothing moves
            early = [x.limit for x in EE._RESTING.values()]
            setup_clock(rs0[0].t_post + rest + 1.0)
            EE.tend_resting(eng, fills_only=True)                # past the rest, still no quote: the BACKSTOP - it rests
            EE.tend_resting(eng, fills_only=True)
            backstop = ([x.limit for x in EE._RESTING.values()], len(msgs("SHOT_REST_S backstop")))
            for k in range(2):                                   # a quote misses shot k+1 -> shot k+2 at once
                r_ = list(EE._RESTING.values())
                if not r_:
                    break
                setup_clock(A.CLOCK.t + 0.25)
                st_ = r_[0].signal.staged
                mid_ = miss_quote(r_[0], near=(k == 1))
                want_keyed.append(expect(st_.S, [1.0, 2.0, 3.0][k + 1], mid_))
                ev = []
                _old = dict(EE._RESTING)
                EE._RESTING = Tracing(ev)
                dict.update(EE._RESTING, _old)                   # the resting shot, without a "POST" event
                undo = spy_on(ev)
                real_fo = RP.fresh_obs                           # r205d: the mid path reads nothing more
                RP.fresh_obs = lambda *a, **kw: ev.append("RP.fresh_obs") or real_fo(*a, **kw)
                try:
                    EE.tend_resting(eng, fills_only=True)        # the slice: the tested shot -> cancel + next shot
                finally:
                    RP.fresh_obs = real_fo
                    undo()
                    tr = EE._RESTING
                    EE._RESTING = dict(tr)
                zero.append(ev[:ev.index("POST")] if "POST" in ev else ["NO POST"])
                trail.append((round(A.CLOCK.t, 2), [x.signal.staged.limit for x in EE._RESTING.values()]))  # staged
                keyed_how.append([getattr(x.signal.staged, "S", None) for x in EE._RESTING.values()])
                live_ok.append([abs(x.limit - live_px(x)) < 1e-9 for x in EE._RESTING.values()] == [True])
            r3 = list(EE._RESTING.values())                     # the move's 3rd (last) post: a miss leaves it resting
            if r3:
                setup_clock(A.CLOCK.t + 0.25)
                miss_quote(r3[0])
                EE.tend_resting(eng, fills_only=True)
                still3 = [x.limit for x in EE._RESTING.values()] == [r3[0].limit] and len(EE._MOVE_POSTS) == 1 and \
                    len(list(EE._MOVE_POSTS.values())[0]["posts"]) == 3 and EE.next_shot_due() is None
                EE._ran = lambda r: True                         # its RAN at the tick -> MATRIX_FAIL, spent
                for r_ in EE._RESTING.values():
                    r_.last_ask = A.CLOCK.t
                setup_clock(A.CLOCK.t + 3.0)
                EE.tend_resting(eng)
                _mv14 = list(EE._MOVE_POSTS.values())          # r219: the MATRIX_FAIL keeps the fire, one re-entry
                fail_ok = (not EE._RESTING and bool(msgs("MATRIX_FAIL")) and not EE._SPENT and bool(_mv14)
                           and (_mv14[0].get("reentry") or {}).get("used") is False)
    finally:
        EE._ran = real_ran
    shot_lines = [x for x in msgs("RAPID SHOT") if "tested it and missed" in x]
    miss_shot = [x for x in RP.MISS_LOG if x.get("kind") == "SHOT"]
    want_lims = [w[0] if w else None for w in want_keyed]       # r205d: the tested quote's row, not the pre-staged one
    want_S = [w[1] if w else None for w in want_keyed]
    got_lims = [t[1][0] if t[1] else None for t in trail[1:3]]
    got_S = [h[0] if h else None for h in keyed_how]
    lad = getattr(row.cells[1.0].staged_price, "ladder", None)
    one_ladder = lad is not None and all(getattr(x.cells[e].staged_price, "ladder", None) is lad for x in rl_all
                                          for e in x.cells if x.cells[e].staged_price is not None)
    fb = None                                                     # the S / delta fallback and the +1 rule, direct
    if lad is not None:
        r0 = rl_all[len(rl_all) // 2]
        c2 = r0.cells.get(2.0)
        fb = (RP.shot_from_ladder(lad, 2.0, rl_all[0].S, "S", r0.S),
              RP.shot_from_ladder(lad, 2.0, rl_all[0].S, "delta", getattr(c2, "delta", None)),
              RP.shot_from_ladder(lad, 2.0, r0.S, "mid", rl_all[0].cells[2.0].m_star))
        fb = (fb[0] is not None and fb[0][1] == r0.S and abs(fb[0][0] - c2.limit) < 1e-9,
              fb[1] is not None and fb[1][1] == r0.S,
              fb[2] is not None and fb[2][1] == rl_all[rl_all.index(r0) + 1].S)
    rl = m.rows_of(row.occ)
    i = rl.index(row)
    pre_ok = (shots[0] == row.cells[1.0].limit and shots[1] == rl[min(i + 1, len(rl) - 1)].cells[2.0].limit
              and shots[2] == rl[min(i + 2, len(rl) - 1)].cells[3.0].limit)
    due_ok = bool(rs0) and due is not None and abs(due - (rs0[0].t_post + rest - 0.2) - EE.SHOT_POLL_S) < 1e-6
    check("F14 RAPID PRE-STAGED SHOTS, QUOTE-DRIVEN (r205c), KEYED BY THE MISS QUOTE'S ROW (r205d): each cell carries [its limit, the next row in the run's "
          "direction one column later, the next two columns later]; while a shot rests the slice looks every SHOT_POLL_S; "
          "with no new quote it keeps resting past its SHOT_REST_S band (4.5 / 3.0 / 1.5 s by spread; the backstop, never "
          "cancelled untested); a NEW quote showing the miss -> cancelled (MATRIX_MISS kind SHOT, not spent) and the next "
          "shot - the row the miss quote's mid keys in the pre-built ladder (+1 row if not ahead; S / delta fallback) - posts "
          "in the same slice with NO quote read / pricing / greeks / R / sizing / COMMIT.2 call "
          "before it rests; the 3rd (last) post rests on a miss (no 4th, no more polling) and its RAN is the MATRIX_FAIL",
          rests == (4.5, 3.0, 1.5) and pre_ok and due_ok and bool(rs0) and early == [live_px(rs0[0])]
          and backstop == ([live_px(rs0[0])], 1) and live_ok == [True, True]
          and None not in want_lims and got_lims == want_lims and got_S == want_S and want_lims[0] != shots[1] and one_ladder
          and fb == (True, True, True) and zero == [CAP_READ, CAP_READ] and len(shot_lines) == 2 and len(miss_shot) >= 2
          and still3 and fail_ok,
          f"rests {rests} pre {pre_ok} due {due_ok} shots {shots} rest {rest} early {early} backstop {backstop} "
          f"trail {trail} want {want_keyed} gotS {got_S} live {live_ok} ladder {one_ladder} fallback {fb} zero {zero} "
          f"lines {len(shot_lines)} miss {len(miss_shot)} still3 {still3} fail {fail_ok}")
    return 1 if FAILED else 0



def _f15():
    """r205d F15 - THE ROW LEAD AT THE FIRE AND ON A SHOT, A LOOKUP: the matrix built with k = 2 posts, at the fire, the
    close's keyed row's cell's LED limit (min(the same contract's cell 2 rows ahead, its own ask - 1 tick), worked out at
    BUILD), with nothing spied before the order rests; a NEW quote missing it posts the keyed row's led limit from the
    ladder, again with nothing spied (the F2 set + runaway_plan.fresh_obs / tape_lead / row_lead / _apply_lead)."""
    T0 = A.T0
    end = int(T0 // 60) * 60 + 60.0
    real_lead = RP.ARMED_ROW_LEAD
    ok, det = False, ""
    try:
        RP.ARMED_ROW_LEAD = 2
        m, ctx, u = armed()
        row, _o = m.lookup(336.05)
        rl = m.rows_of(row.occ)
        ev = []
        EE._RESTING = Tracing(ev)
        undo = spy_on(ev)
        extra = []                                               # (fresh_obs keys the fire's row - r205, F13)
        saved = [(RP, n, getattr(RP, n)) for n in ("tape_lead", "row_lead", "_apply_lead")]
        for mod, n, real in saved:
            setattr(mod, n, (lambda real=real, n=n: (lambda *a, **k: extra.append(n) or real(*a, **k)))())
        try:
            setup_clock(end + 1.05)
            rec = RP.fire_armed(now=end + 1.05, reader=bar(336.05))
        finally:
            for mod, n, real in saved:
                setattr(mod, n, real)
            undo()
            tr = EE._RESTING
            EE._RESTING = dict(tr)
        before = ev[:ev.index("POST")] if "POST" in ev else ["NO POST"]
        rs = list(EE._RESTING.values())
        kr = next(x for x in rl if abs(x.S - rec["S"]) < 1e-9)
        i = rl.index(kr)
        col = rec["column"]
        j = min(i + 2, len(rl) - 1)
        while j != i and (rl[j].cells.get(col) is None or rl[j].cells[col].limit is None):
            j -= 1
        c = kr.cells[col]
        ahead = rl[j].cells[col].limit0
        want1 = max(min(ahead, c.ask1), c.limit0) if j != i else c.limit0
        fire_ok = (rs and abs(rs[0].signal.staged.limit - want1) < 1e-9 and abs(rs[0].limit - live_px(rs[0])) < 1e-9
                   and rec.get("lead_k") == 2 and rec.get("lead") and before == CAP_READ)   # r209: staged led, live posts
        # a miss quote -> the keyed row's led limit from the ladder
        r0 = rs[0]
        cc = A.db()
        cc.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (r0.sym, A.CLOCK.t + 0.2, r0.limit + 0.10,
                                                                   r0.limit + 0.30))
        cc.commit()
        cc.close()
        setup_clock(A.CLOCK.t + 0.25)
        mid = r0.limit + 0.20
        col2 = [0.0, 1.0, 2.0, 3.0][min([0.0, 1.0, 2.0, 3.0].index(col) + 1, 3)]
        okr = [q for q, x in enumerate(rl) if x.cells.get(col2) is not None and x.cells[col2].limit is not None]
        best = min(okr, key=lambda q: abs(rl[q].cells[col2].m_star - mid))
        if best <= i:
            best = min(i + 1, len(rl) - 1)
        want2 = rl[best].cells[col2].limit
        ev2, extra2 = [], []
        _old = dict(EE._RESTING)
        EE._RESTING = Tracing(ev2)
        dict.update(EE._RESTING, _old)
        undo = spy_on(ev2)
        saved = [(RP, n, getattr(RP, n)) for n in ("fresh_obs", "tape_lead", "row_lead", "_apply_lead")]
        for mod, n, real in saved:
            setattr(mod, n, (lambda real=real, n=n: (lambda *a, **k: ev2.append("RP." + n) or real(*a, **k)))())
        eng = M.get_entry_engine(True)
        try:
            EE.tend_resting(eng, fills_only=True)
        finally:
            for mod, n, real in saved:
                setattr(mod, n, real)
            undo()
            tr = EE._RESTING
            EE._RESTING = dict(tr)
        before2 = ev2[:ev2.index("POST")] if "POST" in ev2 else ["NO POST"]
        rs2 = list(EE._RESTING.values())
        shot_ok = (rs2 and abs(rs2[0].signal.staged.limit - want2) < 1e-9 and abs(rs2[0].limit - live_px(rs2[0])) < 1e-9
                   and before2 == CAP_READ and want2 >= want1 - 1e-9)   # r209: the keyed led row staged, live posts
        led_differs = any(x.cells[e].limit != x.cells[e].limit0 for x in rl for e in x.cells
                          if x.cells[e].limit is not None)
        ok = bool(fire_ok and shot_ok and led_differs and not extra)
        det = (f"fire {rs[0].signal.staged.limit if rs else None} want {want1} (k {rec.get('lead_k')}, lead {rec.get('lead')}) before "
               f"{before} | shot {rs2[0].signal.staged.limit if rs2 else None} want {want2} before {before2} | some led "
               f"{led_differs} fire-path extra {extra}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        det = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}"
    finally:
        RP.ARMED_ROW_LEAD = real_lead
        fresh_engine_state()
    check("F15 THE ROW LEAD (r205d), A LOOKUP: with k = 2 the fire posts the keyed row's LED limit (min(the same "
          "contract's cell 2 rows ahead, own ask - 1 tick), built at BUILD) and a miss quote's shot posts its keyed row's "
          "led limit from the ladder; nothing quote-reading, pricing, R, sizing, COMMIT.2 or lead-computing runs between "
          "either call and the order resting (and no fresh_obs on the shot's mid path)", ok, det)
    return 1 if FAILED else 0

if __name__ == "__main__":
    rc = main()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "ALL PASS")
    sys.exit(rc)
