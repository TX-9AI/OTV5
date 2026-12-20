#!/usr/bin/env python3
"""
tests/check_paper_shot_fill.py  v5.2
v5.2  2026-12-20  OTV5 r209 (ENTRY.12) — RE-POINTED, NONE DROPPED: a staged post now posts the LIVE formula on its read
      (runaway_plan.live_limit; on the harness's 3.40 / 3.70 book min(mid 3.55 + 0.5 x half 0.15, ask - 1 tick) = 3.62),
      not the staged 3.55; S2 / S3 / S6 assert the fills at that posted limit (LIVE, worked out here) - every quote path
      still sits on the same side of it (the touch 3.54, the lift 3.65). S7's live harness order rests at 3.62; nothing
      else changed.
v5.1  2026-12-17  OTV5 r205 (r205c, the final build) — THE OPERATOR RULED: PAPER_SHOT_FILL = "MARK_TOUCH" (2026-12-17,
      "Concur, on all points"); MARK_HOLD3 stays the other value. S1 asserts the new default (the lever, its two values,
      no config / env / configure.sh key - unchanged); the harness puts the default back after each case (it set
      "MARK_HOLD3" back before). S2-S6 unchanged: every case still names its setting explicitly. S7 adds the quote-driven
      shot's live cadence: an untested live shot keeps resting and the 0.25 s slice does not raise the broker read rate.
v5.0  2026-12-17  OTV5 r205 (ARMED, the r205b fix-up) — new. THE PAPER SHOT FILL IS ONE NAMED LEVER WITH TWO SETTINGS
      (execution/entry_engine PAPER_SHOT_FILL, PAPER_SHOT_FILLS; the operator chooses, the build does not): "MARK_HOLD3"
      = r204's rule (the 3rd consecutive quote after the post with mark <= limit fills it at its limit), "MARK_TOUCH" = a
      paper SHOT (a staged Runaway post) fills at its limit on the FIRST quote during its rest whose mark <= limit. The
      operator 2026-12-16: "It probably would've closed on the very first mark posting... we would probably get it by
      the second or the third." / "I don't want inflated results, but I don't want inherently bad ones either."

Driven through the REAL EntryEngine._place_single_leg -> _oneshot_entry / tend_resting / _cancel on check_mark_rapid's
harness (fake clock, scratch feed store, counting broker), via tests/check_paper_strict's Tape:
  S1  the lever: PAPER_SHOT_FILLS == ("MARK_HOLD3", "MARK_TOUCH"), the default PAPER_SHOT_FILL == "MARK_TOUCH" (r205c); no
      config / env / configure.sh key names it (a fill model, not a dial)
  S2  MARK_HOLD3 (the other value since r205c): a STAGED paper shot whose mark comes to the limit on ONE quote and then lifts is not
      filled; three consecutive marks <= limit fill it AT the limit on the 3rd ("paper mark-hold fill")
  S3  MARK_TOUCH: the same staged shot fills AT its limit on the FIRST quote whose mark <= limit, stamped at that
      quote ("paper mark-touch fill"; the harness stores it at the first 1.5 s read), never at another price
  S4  MARK_TOUCH scope: an UNSTAGED paper one-shot (no signal.staged - every plan's ordinary post) keeps MARK_HOLD3
      exactly (one mark touch -> no fill; three -> the mark-hold fill)
  S5  an ask that touches first fills by the strict touch rule under BOTH settings (at most the limit)
  S6  the cancel: a staged shot whose mark touched the limit during its rest but was cancelled before a tend read it
      -> MARK_TOUCH fills it in the cancel race at the limit ("paper mark-touch fill"); MARK_HOLD3 -> no fill (r204)
  S7  live is untouched: the lever is read only in the PAPER branches of _tend and _cancel (AST), and a LIVE staged
      resting order is never filled by marks under MARK_TOUCH; (v5.1) a LIVE resting shot no new quote tests, tended
      every SHOT_POLL_S for 4 s, keeps resting and reads the broker at most every LIVE_SHOT_READ_S (no extra polling)
Born red on r205 as first built (no PAPER_SHOT_FILL): S1-S7.
Run:  python3 tests/check_paper_shot_fill.py   (needs the venv's tastytrade)
"""
import ast
import logging
import os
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
EE = H.EE
HAVE = hasattr(EE, "PAPER_SHOT_FILL") and hasattr(EE, "PAPER_SHOT_FILLS")
EE.logger.setLevel(logging.INFO)
LIMIT = 3.55
LIVE = 3.62     # r209: the live formula on the harness's 3.40 / 3.70 book (min(3.55 + 0.075 -> 3.62, 3.69)) - what posts
DEFAULT = getattr(EE, "PAPER_SHOT_FILL", None)   # r205c: the shipped default, put back after every case


def reset(start=H.ENTRY_ET):
    S.setup(start)
    for n in ("_THESIS", "_NOQUOTE", "_MOVE_POSTS"):
        getattr(EE, n, {}).clear()
    EE._RESTING.clear()


def staged_signal(bid, ask, limit=LIMIT, staged=True):
    sg = H.signal(H.contract(bid, ask))
    if staged:
        sg.staged = NS(limit=limit, book=NS(sym=H.STREAM, bid=bid, ask=ask, q_rx=H.CLOCK.time(), known=H.CLOCK.time(),
                                            delta=0.0, gamma=0.0, u=None, u_at_q=None, v=0.0, atr_s=None),
                       why="ARMED row S 13.00 (test)", lwhy="staged")
    return sg


def paper(path, setting, staged=True, n_reads=6, live=False):
    """post one paper (or live) one-shot on path[0]'s quote, then tend every 1.5 s through the Tape; (limit, fill
    (price, t) or None, paper_orders rows, eng)."""
    reset()
    EE.PAPER_SHOT_FILL = setting
    m0 = S.last_id()
    b = H.CountingBroker()
    got, booked = None, []
    with H.bind(b, EE):
        H.CLOCK.market = S.Tape(b, path, touch=None)
        eng = EE.EntryEngine(paper_trading=not live)
        eng._book_fill = lambda sig, px, *a, **k: booked.append(float(px))
        sg = staged_signal(path[0][1], path[0][2], staged=staged)
        r = eng._place_single_leg(sg, 1)
        lim = list(EE._RESTING.values())[0].limit if EE._RESTING else None
        for _ in range(n_reads):
            if r is not None and r[0] is not None:
                got = (float(r[0]), H.CLOCK.t)
                break
            H.CLOCK.sleep(1.5)
            EE.tend_resting(eng, fills_only=True)
            if booked:
                got = (booked[0], H.CLOCK.t)
                break
    resting = len(EE._RESTING)
    EE._RESTING.clear()
    EE.PAPER_SHOT_FILL = DEFAULT
    return lim, got, S.rows_since(m0), resting


def detail(rows, s):
    return any(s in str(x.get("detail", "")) for x in rows)


def main():
    if not HAVE:
        for n in ("S1", "S2", "S3", "S4", "S5", "S6", "S7"):
            check(f"{n} (r205b PAPER_SHOT_FILL not present)", False, "r205 as first built")
        return 1
    default = EE.PAPER_SHOT_FILL
    # ── S1 ─────────────────────────────────────────────────────────────────────
    keyed = []
    for f in ("config.py", "configure.sh", "docs/ENV.md"):
        p = os.path.join(ROOT, f)
        if os.path.exists(p) and "PAPER_SHOT_FILL" in open(p, errors="replace").read():
            keyed.append(f)
    check("S1 the lever: PAPER_SHOT_FILLS == (MARK_HOLD3, MARK_TOUCH), the default MARK_TOUCH (r205c); no config / env "
          "/ configure.sh key", tuple(EE.PAPER_SHOT_FILLS) == ("MARK_HOLD3", "MARK_TOUCH") and default == "MARK_TOUCH"
          and not keyed, f"{EE.PAPER_SHOT_FILLS} {default} keyed={keyed}")

    # one mark touch (3.40 / 3.68 mid 3.54 <= 3.55), then the mark lifts above the limit with the ask above too
    one_touch = [(0, 3.40, 3.70), (0.5, 3.40, 3.68), (2.0, 3.50, 3.80), (3.5, 3.50, 3.80), (5.0, 3.50, 3.80),
                 (6.5, 3.50, 3.80)]
    three = [(0, 3.40, 3.70), (0.5, 3.40, 3.68), (2.0, 3.41, 3.68), (3.5, 3.40, 3.69), (5.0, 3.42, 3.68)]
    # ── S2 ─────────────────────────────────────────────────────────────────────
    l1, g1, r1, _ = paper(one_touch, "MARK_HOLD3")
    l2, g2, r2, _ = paper(three, "MARK_HOLD3")
    check("S2 MARK_HOLD3: one mark <= limit then lifted -> no fill; three in a row -> filled AT the limit "
          "(paper mark-hold fill)",
          l1 == LIVE and g1 is None and l2 == LIVE and g2 is not None and abs(g2[0] - LIVE) < 1e-9
          and detail(r2, "paper mark-hold fill"), f"{l1} {g1} | {l2} {g2} {[x.get('detail') for x in r2]}")
    # ── S3 ─────────────────────────────────────────────────────────────────────
    l3, g3, r3, _ = paper(one_touch, "MARK_TOUCH")
    st3 = [x for x in r3 if x.get("filled")]
    check("S3 MARK_TOUCH: the staged shot fills AT its limit on the first quote with mark <= limit (paper mark-touch "
          "fill, stamped at that quote: the first stored quote after the post, read 1.5 s in)",
          l3 == LIVE and g3 is not None and abs(g3[0] - LIVE) < 1e-9 and detail(r3, "paper mark-touch fill")
          and st3 and float(st3[0].get("seconds_to_fill") or 99.0) <= 1.5 + 1e-6,
          f"{l3} {g3} {[(x.get('detail'), x.get('seconds_to_fill')) for x in r3]}")
    # ── S4 ─────────────────────────────────────────────────────────────────────
    l4, g4, r4, _ = paper(one_touch, "MARK_TOUCH", staged=False)
    l5, g5, r5, _ = paper(three, "MARK_TOUCH", staged=False)
    check("S4 MARK_TOUCH scope: an unstaged paper one-shot keeps MARK_HOLD3 (one touch -> no fill; three -> mark-hold)",
          l4 is not None and g4 is None and g5 is not None and abs(g5[0] - l5) < 1e-9 and detail(r5, "paper mark-hold fill")
          and not detail(r4 + r5, "mark-touch"), f"{l4} {g4} | {l5} {g5}")
    # ── S5 ─────────────────────────────────────────────────────────────────────
    ask_first = [(0, 3.40, 3.70), (0.5, 3.10, 3.40)]
    ok5, d5 = True, []
    for setting in ("MARK_HOLD3", "MARK_TOUCH"):
        l_, g_, r_, _ = paper(ask_first, setting)
        d5.append((setting, l_, g_))
        ok5 = ok5 and g_ is not None and g_[0] <= l_ + 1e-9 and detail(r_, "strict fill")
    check("S5 an ask touching first fills by the strict touch rule (<= the limit) under both settings", ok5, f"{d5}")
    # ── S6 the cancel race ─────────────────────────────────────────────────────
    res6 = {}
    for setting in ("MARK_HOLD3", "MARK_TOUCH"):
        reset()
        EE.PAPER_SHOT_FILL = setting
        m0 = S.last_id()
        b = H.CountingBroker()
        with H.bind(b, EE):
            H.CLOCK.market = S.Tape(b, one_touch, touch=None)
            eng = EE.EntryEngine(paper_trading=True)
            eng._place_single_leg(staged_signal(3.40, 3.70), 1)
            r = list(EE._RESTING.values())[0] if EE._RESTING else None
            H.CLOCK.sleep(1.0)                                  # the touch (t+0.5) lands; no tend reads it
            out = EE._cancel(eng, r, "SHOT") if r is not None else None
        res6[setting] = (out, S.rows_since(m0), r is not None and r.rk in EE._SPENT)
        EE._RESTING.clear()
    EE.PAPER_SHOT_FILL = DEFAULT
    o_t, rows_t, sp_t = res6["MARK_TOUCH"]
    o_h, rows_h, _sp_h = res6["MARK_HOLD3"]
    check("S6 the cancel: a mark touch during the rest that no tend read -> MARK_TOUCH fills it in the cancel race at the "
          "limit (not spent); MARK_HOLD3 -> no fill",
          o_t is not None and o_t[0] is not None and abs(float(o_t[0]) - LIVE) < 1e-9
          and detail(rows_t, "paper mark-touch fill") and not sp_t and (o_h is None or o_h[0] is None),
          f"touch {o_t} {[x.get('detail') for x in rows_t]} spent={sp_t} | hold {o_h}")
    # ── S7 live untouched ──────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    tree = ast.parse(src)
    bad = []
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in ("_tend", "_cancel")]:
        for node in ast.walk(fn):
            if isinstance(node, ast.If) and isinstance(node.test, ast.Attribute) and node.test.attr == "live":
                for sub in node.body:                           # the LIVE branch: no lever, no mark fill
                    for x in ast.walk(sub):
                        if isinstance(x, ast.Name) and x.id in ("PAPER_SHOT_FILL", "_paper_mark_fill", "_mark_touch",
                                                                 "_mark_hold"):
                            bad.append((fn.name, x.id, x.lineno))
    uses = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "PAPER_SHOT_FILL"]
    lim7, got7, _r7, resting7 = paper(one_touch, "MARK_TOUCH", live=True, n_reads=3)
    # r205c: a LIVE resting shot (pre-staged follow-ups) that no new quote tests, tended by the slice every SHOT_POLL_S
    # for 4 s, reads the broker at most every LIVE_SHOT_READ_S and keeps resting (no replacement, no cancel)
    reset()
    EE.PAPER_SHOT_FILL = "MARK_TOUCH"
    b7 = H.CountingBroker()
    reads7, kept7 = None, False
    with H.bind(b7, EE):
        H.CLOCK.market = S.Tape(b7, [(0, 3.40, 3.70)], touch=None)
        eng7 = EE.EntryEngine(paper_trading=False)
        eng7._book_fill = lambda *a, **k: None
        sg7 = staged_signal(3.40, 3.70)
        sg7.staged.shots = [LIMIT, 3.60, 3.65]
        eng7._place_single_leg(sg7, 1)
        r7 = list(EE._RESTING.values())[0] if EE._RESTING else None
        n7 = b7.calls() - b7.n["place"]
        for _ in range(16):
            H.CLOCK.sleep(EE.SHOT_POLL_S)
            EE.tend_resting(eng7, fills_only=True)
        reads7 = b7.calls() - b7.n["place"] - n7
        kept7 = (r7 is not None and bool(getattr(r7, "shots", None)) and list(EE._RESTING.values()) == [r7]
                 and b7.n["place"] == 1 and b7.n["delete"] == 0)
    EE._RESTING.clear()
    EE.PAPER_SHOT_FILL = DEFAULT
    check("S7 live untouched: the lever is read only in the paper branches of _tend / _cancel; a LIVE staged resting "
          "order is never filled by marks under MARK_TOUCH",
          not bad and uses and got7 is None and resting7 == 1 and kept7 and reads7 is not None
          and reads7 <= int(4.0 / EE.LIVE_SHOT_READ_S) + 1,
          f"bad={bad} uses={uses} live got={got7} resting={resting7} | r205c live shot kept={kept7} broker reads in 4 s "
          f"of 0.25 s slices={reads7}")
    EE._RESTING.clear()
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "ALL PASS")
    sys.exit(rc)
