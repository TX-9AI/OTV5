#!/usr/bin/env python3
"""
tests/check_paper_liquid.py  v5.18
v5.18 2027-01-01  OTV5 r248 (EOD.4) — L6a RE-PINNED, NOT WEAKENED: r248 changes exit_engine.py on purpose in ONE place,
      _post_mark's hand-built-record escape (a mark-priced close of an unstamped record that names its option_symbol and
      carries a mark posts nothing this pass: _exit_quote_stale "unpriced pass: no quote stamp"; tests/check_eod_chain_pass
      G3 / G6). L6a's question is unchanged; the pin is now R248_XE ae763668ad6d230d (R245_XE kept).
v5.17 2026-12-31  OTV5 r247 (PARK.12) — L5c RE-PINNED, NOT WEAKENED: r247 changes entry_engine.py on purpose (the PARK ask
      cap in place of r218's mark cap, NEW fire_spent, and the one PARK fallback - FALLBACK_STRATEGIES / FALLBACK_ON,
      _park_fallback, its branch in _oneshot_entry and _cancel; tests/check_park_ask_cap A1-A14). L5c's question is
      unchanged: entry_engine.py still passes no post_n / kind to paper_fill; the pin is now R247_EE 64af31432a3c4a30
      (R240_EE kept).
v5.16  2026-12-30  OTV5 r245 (PARK.11 CONT) — L6a RE-PINNED, NOT WEAKENED: exit_engine's only body change is _evaluate_park (the X1
      stop, the lock and the delta floor removed; the 15:45 close and the EOD backstop kept) and _park_stop_read's docstring;
      no live close path, place_exit_order or the 15:55 cross changes. The pin is now R245_XE 05add2c29b59d81d (R239_XE kept).
v5.15  2026-12-29  OTV5 r240 (FILL.6) — L5c RE-PINNED, NOT WEAKENED: r240 changes entry_engine.py on purpose (record only: a
      rapid shot keeps the walk's timing ledger entry - _cancel ends it only when no next shot follows, _rapid_shot ends it
      when none is posted; tests/check_armed_fill_record A1-A7). L5c's question is unchanged; the pin is now R240_EE
      77267982ce4370d1 (R227_EE kept).
v5.14  2026-12-29  OTV5 r239 (PAGE.3) — L6a RE-PINNED, NOT WEAKENED: r239 changes exit_engine.py on purpose (the HARD CAP
      page waits for the cancel's outcome: _replace_close's cap_note, NEW _cap_outcome / _order_qty, the poll loop's
      outcome pages; text only, every order unchanged; tests/check_cap_page_outcome P1-P6). L6a's question is unchanged;
      the pin is now R239_XE 3ebb91ce708798a0 (R232_XE kept).
v5.13  2026-12-27  OTV5 r232 (EXIT.7 mirror) — L6a RE-PINNED, NOT WEAKENED: r232 changes exit_engine.py on purpose (_update_trail's
      first-activation seed is max(seed, the stored trail); tests/check_trail_activation_keep K1-K7). L6a's question is
      unchanged; the pin is now R232_XE 74c414f940bd94d2 (R227_XE kept).
v5.12  2026-12-26  OTV5 r227 (HALF.2) — L5c AND L6a RE-PINNED, NOT WEAKENED: r227 changes entry_engine.py (the half-day per-setup order
      gate: "entries_open() and not _half_day_open(strategy)" at enter and the re-offer, NEW _half_day_open) and exit_engine.py
      (the 12:00 half-day flatten: _half_day_flatten_now / _half_day_label / _is_half_day_flatten, _eod_label, _exit_policy,
      the paper hold's half-day exception) on purpose; tests/check_half_day_runaway H1-H6. L5c's and L6a's questions are
      unchanged; the pins are now R227_EE 0d5bac24fd639126 (R219_EE kept) and R227_XE f5546e38a37834a5 (R222_XE kept).
v5.11  2026-12-24  OTV5 r222 (LABEL.2) — L6a RE-PINNED, NOT WEAKENED: r222 changes exit_engine.py on purpose (the
      rejected-pool handoff reason's tail - "sweep owns it" -> "the move reversed at the pool: exit (the 09-08 handoff)" -
      and its header; tests/check_handoff_label K1-K4). L6a's question is unchanged; the pinned digest is now R222_XE
      5dccf0d6ff28144e (r216b's R216B_XE and earlier kept).
v5.10  2026-12-24  OTV5 r219 (ENTRY.14) — L5c RE-PINNED, NOT WEAKENED: r219 changes entry_engine.py on purpose (a MATRIX_FAIL keeps the fire for one strictly better-priced re-entry - _note_matrix_fail / _reentry_of / _reentry_better / _be_of, the re-entry branch of _oneshot_entry and _cancel's 3rd miss; tests/check_matrix_fail_reentry R1-R10).
      L5c's question is unchanged: entry_engine.py still passes no post_n / kind to paper_fill; the file is pinned to
      r219's digest R219_EE ca1811c802ee723b (R218_EE kept).
v5.9  2026-12-24  OTV5 r218 (PARK.8) — L5c RE-PINNED, NOT WEAKENED: r218 changes entry_engine.py on purpose (the PARK mark cap after the price in _oneshot_entry (lead_entry.mark_cap; tests/check_park_mark_cap K1-K7)).
      L5c's question is unchanged: entry_engine.py still passes no post_n / kind to paper_fill; the file is pinned to
      r218's digest R218_EE a0670845c6e9ec75 (R211_EE kept).
v5.8  2026-12-23  OTV5 r216b (LEAD.6) — L6a RE-PINNED, NOT WEAKENED: the index stop-class close posts one tick under the
      bid (tests/check_index_stop). The pinned digest is now R216B_XE d3c7d505d3997d1d (r216's, r214's, r201's kept).
v5.7  2026-12-23  OTV5 r216 (LEAD.5) — L6a RE-PINNED, NOT WEAKENED: r216 changes the LIVE close on purpose (a mark close
      posts lead_matrix's led price and is replaced only when its row moves; tests/check_lead_exit LX1-LX9). L6a's
      question is unchanged; the pinned digest is now R216_XE d3b12b7257dca1dd (r214's and r201's kept).
v5.6  2026-12-21  OTV5 r214 (EXIT.21) — L6a RE-PINNED, NOT WEAKENED: r214 changes the LIVE close on purpose (a mark close
      re-prices by replace_order; the hard cap against the broker-held position; _book_from_fills caps an over-fill;
      tests/check_exit_replace XR1-XR11). L6a's question is unchanged: exit_engine.py, but for its header docstring and
      _paper_close_strict, is the pinned live file - now r214's digest R214_XE 5df8fe16fb49216b (r201's kept). L6b (a
      live close never reaches paper_fill) runs on a broker that holds the position (check_mark_rapid v5.5 close_passes).
v5.5  2026-12-21  OTV5 r211 (ENTRY.13) — L5c RE-PINNED, NOT WEAKENED: r211 changes entry_engine.py on purpose (the 12-21
      shot-pace diagnosis: a paper SHOT cancel decides its race on what is stored and posts the next shot at once, the
      unstored tail decided by the next shot - NEW _paper_race / _settle_priors / r.priors; a live SHOT cancel re-reads at
      NEW SHOT_CANCEL_POLL_S; tests/check_shot_pace SP1-SP8). L5c's question is unchanged: entry_engine.py still passes
      no post_n / kind to paper_fill; the file is pinned to r211's digest R211_EE 02e51a07974ec179 (r209's R209_EE kept).
v5.4  2026-12-20  OTV5 r209 (ENTRY.12) — L5c RE-PINNED, NOT WEAKENED: r209 changes entry_engine.py on purpose (the operator
      2026-12-20: "use the next .25s read that comes in & pad it (lightly) over mark ... rapid fire if you have to
      chase": _live_ask_cap live=True prices every staged post on its live read - runaway_plan.live_limit - with one
      bounded wait LIVE_READ_WAIT_S for the next store write; NEW _marks_row lets _shot_tested see the 0.25 s
      chain_marks row; tests/check_live_pointer_fire). L5c's question is unchanged: entry_engine.py still passes no
      post_n / kind to paper_fill; the file is pinned to r209's digest R209_EE 39d2528e228d9f21 (r208's R208_EE kept).
v5.3  2026-12-18  OTV5 r208 (ENTRY.11) — L5c RE-PINNED, NOT WEAKENED: r208 changes entry_engine.py on purpose (the operator
      2026-12-18 "Yes": every staged Runaway post is capped at the live ask read at the post - NEW _live_ask_cap /
      _bad_quote_txt / _ask_cap_refused, the staged branch of _oneshot_entry, the rapid shot's own log text; tests/
      check_entry_ask_cap C1-C10). L5c's question is unchanged: entry_engine.py still passes no post_n / kind to
      paper_fill (the new code reads paper_fill.quotes_between only, on the refusal path, for the reason text); the
      file is pinned to r208's digest R208_EE d83668394aca2117 (r205's R205_EE f6b5639ea890e61d kept for the record).
v5.2  2026-12-17  OTV5 r205 (ARMED) — L5c RE-PINNED: r205 changes entry_engine.py on purpose (the operator 2026-12-16: "There
      should be no calculation when it fires": a staged signal posts the plan's price with no _lead_book / lead_limit;
      r204's fire-time REST snapshot and _rest_book removed; the withdraw cancel; tests/check_armed_fire F1-F9,
      check_runaway_entry_thesis v5.1). L5c's question - did PAPER.4 touch an entry path - is unchanged: entry_engine.py
      still passes no post_n / kind to paper_fill, and the file (without its header and LOG.8's notice) is pinned to
      r205's digest R205_EE (r204's R204_EE 3729ceeee3b4da6e kept for the record). No other check changes. r205b (the
      fix-up before land; r205 as first built never landed) re-pins R205_EE once more, 94a067575d8d7100 ->
      396c3be507603347: entry_engine adds the PAPER_SHOT_FILL lever (MARK_HOLD3 default / MARK_TOUCH for staged paper
      shots; tests/check_paper_shot_fill S1-S7) - an entry path again by design; still no post_n / kind to paper_fill.
      r205c (the final build; the operator 2026-12-17 "Concur, on all points") re-pins R205_EE once more,
      396c3be507603347 -> 2fcb3a175a834cf9: PAPER_SHOT_FILL defaults to MARK_TOUCH and a shot is replaced on the quote
      that tests it (tests/check_paper_shot_fill v5.1 S1, tests/check_armed_fire v5.2 F14); still no post_n / kind.
      r205d re-pins it once more, 2fcb3a175a834cf9 -> f6b5639ea890e61d: shots 2 / 3 are keyed to the tested quote's matrix
      row (_keyed_shot) and the shot's log text carries one suffix (tests/check_armed_fire v5.3 F14); still no post_n / kind.
v5.1  2026-12-16  OTV5 r204 (LOG.8 + ENTRY.9) — L5c RE-PINNED: r204 changes entry_engine.py on purpose - LOG.8's log-only
      notice (noquote_note and the lines tagged "r204 (LOG.8)", removed by unlog8 as before) and ENTRY.9, the operator
      order 2026-12-16 18:46 ET (the Runaway one-shot's REST snapshot, thesis-judged cancels, unspent non-thesis cancels,
      the paper mark-hold entry fill; tests/check_runaway_entry_thesis E1-E7). L5c's question - did PAPER.4 touch an entry
      path - is unchanged: entry_engine.py still passes no post_n / kind to paper_fill, and the file (without its header
      and LOG.8's notice) is pinned to r204's digest R204_EE instead of r201's 436f7645672c7b92, which r204 replaces by
      design. No other check changes.
v5.0  2026-12-16  OTV5 r203 (PAPER.4) — new. A PAPER CLOSE FILLS NO LATER THAN ITS 3rd POST, AT THAT POST'S OWN PRICE (the
      liquid-chain model); ENTRIES AND LIVE ARE UNCHANGED.

The operator, 2026-12-16: "These chains are liquid... It probably would've closed on the very first mark posting... I
guarantee we would probably get it by the second or the third. There's no way we would chase it all the way to the
bid." / "I don't want inflated results, but I don't want inherently bad ones either." Scoped the same day to EXITS
ONLY (LIVE_PAPER_GAP_20261204: live closes on wide quotes filled within ~3 posts / ~30 s; live entries did miss).
12-15 GOOGL 4430d048 (GOOGL 261216P00265000, S3 raw/paper_order/dt=2026-12-15/sym=GOOGL): the close posted 108 mark
orders from 15:16:11 ET, 2.33 / 2.37 / 2.37 / ... and the strict touch test filled it at 2.09 at 15:21:36.

Driven through the real paths with tests/check_paper_strict's harness (tests/check_mark_rapid's fake clock and
broker; every quote the tape shows is a quote_series event, as the candle feed writes it). SOFI, venue rule 0.01.
  L1  first-post touch fill: a close whose bid reaches the posted price during post 1 fills there by the touch rule
      (one paper_orders row, filled = 1, "paper strict fill"); paper_fill.rest(post_n=1, kind="exit") likewise
  L2  second-post touch fill: the bid reaches the price during post 2 -> rows filled [0, 1], "paper strict fill"
  L3  third-post forced fill: on a static 1.00 / 1.20 book posts 1 and 2 at 1.10 stay unfilled and post 3 fills AT
      1.10, 2.0 s (LIVE_FILL_POLL_SECONDS, the first read) after its post, rule liquid_chain_post3, detail "paper fill
      at post 3 ... (liquid-chain model ...)", FillResult "paper liquid-chain fill"; the count spans passes (a record
      with two earlier posts fills on the pass's first order) and is cleared when the close books; zero broker calls
  L4  never worse than posted: a forced SELL fills at its posted price, a forced BUY likewise; a quote that reaches
      post 3 on its first read fills by the touch at a BETTER price (max(posted, bid)); the 2nd post filling in its
      cancel race during post 3 books post 2, as before
  L5  entries unchanged: FORCED_KINDS == {"exit"} and forced() is False for an entry at any post; rest() without a
      kind never forces (post_n 3, 9); entry_engine.py passes no post_n / kind and, but for its header docstring,
      is byte-identical to r201 (digest); a paper one-shot entry whose ask moves above its limit still does not fill
  L6  live unchanged: exit_engine.py, but for its header docstring and _paper_close_strict, is byte-identical to r201
      (digest); a live close on the static book over one pass (four posts) stays unfilled with paper_fill raising
      (never reached); no config / env / configure.sh key names the model
  L7  12-15 GOOGL replay: the trade's first three recorded posts (2.33 on 2.25 / 2.41, 2.37 on 2.30 / 2.45, 2.37 on
      2.33 / 2.41; none touched) re-run through paper_fill.rest as one close -> post 3 fills at 2.37 (was 2.09 at post
      108); the strict rule alone (no kind) misses all three; and the real _paper_close_strict on that tape posts
      2.33 / 2.37 / 2.37 and books 2.37 at post 3
Born red on r201 e6937dc (run 2026-12-16): L1-L7 (paper_fill has no forced / post_n / RULE_*; L3 never confirmed).
Run:  python3 tests/check_paper_liquid.py   (needs the venv's tastytrade)
"""
import ast
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_paper_strict as S                              # the harness (sets the scratch env, fake clock, tape)
except SystemExit:
    print("NOT RUN - tests/check_paper_strict could not import its harness")
    sys.exit(2)
H, PF, XE, EE = S.H, S.PF, S.XE, S.EE
if PF is None:
    print("NOT RUN - execution/paper_fill does not import")
    sys.exit(2)

R204_EE = "3729ceeee3b4da6e"   # r204: sha256(unlog8(entry_engine.py) without its header docstring)[:16] - ENTRY.9 changes entries
R205_EE = "f6b5639ea890e61d"   # r205 (as landed, r205d): ARMED + MARK_TOUCH + quote-driven keyed shots (r205c 2fcb3a175a834cf9, r205b 396c3be507603347)
R208_EE = "d83668394aca2117"   # r208 (ENTRY.11): the live-ask cap at every staged post + the rapid shot's own text
R209_EE = "39d2528e228d9f21"   # r209 (ENTRY.12): the live formula at every staged post, the 0.25 s shot test
R211_EE = "02e51a07974ec179"   # r211 (ENTRY.13): a shot's cancel race decided without the 2 s flush wait
R218_EE = "a0670845c6e9ec75"   # r218 (PARK.8): the PARK mark cap in _oneshot_entry
R219_EE = "ca1811c802ee723b"   # r219 (ENTRY.14): the MATRIX_FAIL re-entry
R227_EE = "0d5bac24fd639126"   # r227 (HALF.2): the half-day per-setup order gate (_half_day_open)
R240_EE = "77267982ce4370d1"   # r240 (FILL.6): a rapid shot keeps the walk's timing ledger entry (record only)
R247_EE = "64af31432a3c4a30"   # r247 (PARK.12): the PARK ask cap, fire_spent and the one PARK fallback
R214_XE = "5df8fe16fb49216b"   # r214 (EXIT.21): exit_engine.py less its docstring and _paper_close_strict - replace + cap
R216_XE = "d3b12b7257dca1dd"   # r216 (LEAD.5): + the led close (_exit_limit, _led_close_px) and the row-move replace
R216B_XE = "d3c7d505d3997d1d"  # r216b (LEAD.6): + the index stop one tick under the bid (_stop_close_px, _snap_bid)
R222_XE = "5dccf0d6ff28144e"   # r222 (LABEL.2): the handoff reason's new tail
R227_XE = "f5546e38a37834a5"   # r227 (HALF.2): the 12:00 half-day flatten (label, policy, paper hold exception)
R232_XE = "74c414f940bd94d2"   # r232 (EXIT.7 mirror): the trail's first activation never lowers a stored trail
R239_XE = "3ebb91ce708798a0"   # r239 (PAGE.3): the HARD CAP page waits for the cancel's outcome (text only)
R245_XE = "05add2c29b59d81d"   # r245 (PARK.11 CONT): _evaluate_park is the 15:45 close alone (no live close path changes)
R248_XE = "ae763668ad6d230d"   # r248 (EOD.4): _post_mark's escape refuses an unstamped mark close of a named contract
R201 = {   # sha256(source without its header docstring [and without _paper_close_strict])[:16] at r201 e6937dc
    "execution/entry_engine.py": "436f7645672c7b92",
    "execution/exit_engine.py": "bf98a496d8662477",
}
_DROP = {"execution/entry_engine.py": (), "execution/exit_engine.py": ("_paper_close_strict",)}


def digest(src, drop=()):
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    cut = []
    d = tree.body[0]
    if isinstance(d, ast.Expr) and isinstance(getattr(d, "value", None), ast.Constant):
        cut.append((d.lineno, d.end_lineno))
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name in drop:
            cut.append((n.lineno - len(n.decorator_list), n.end_lineno))
    keep = [ln for i, ln in enumerate(lines, 1) if not any(a <= i <= b for a, b in cut)]
    return hashlib.sha256("".join(keep).encode()).hexdigest()[:16]


def unlog8(src):
    """r204 (LOG.8) — entry_engine.py without its log-only LOG.8 notice: the noquote_note function (and the blank lines
    after it) and every line tagged "r204 (LOG.8)". What is left must be r201's file (L5c)."""
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    cut = set()
    fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "noquote_note"]
    if fn:
        a, b = fn[0].lineno, fn[0].end_lineno
        while b < len(lines) and not lines[b].strip():
            b += 1
        cut = set(range(a, b + 1))
    return "".join(ln for i, ln in enumerate(lines, 1) if i not in cut and "r204 (LOG.8)" not in ln)


def _rows(m0):
    return S.rows_since(m0)


def _filled(rows):
    return [x["filled"] for x in rows]


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


# ── L1 / L2 ──────────────────────────────────────────────────────────────────
def l1():
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    res = S.paper_close(H.record(), "runaway_fizzle: x", [(0, 1.00, 1.20), (1, 1.10, 1.20)])
    rows = _rows(m0)
    check("L1a first-post touch fill: the bid reaching 1.10 during post 1 fills it there by the touch rule (one row, "
          "filled 1, 'paper strict fill')",
          res and res[-1].confirmed and res[-1].fill_price == 1.10 and _filled(rows) == [1]
          and str(res[-1].detail).startswith("paper strict fill"),
          f"{[(r.confirmed, r.fill_price, r.detail) for r in res]} rows {_filled(rows)}")
    S.setup(H.EXIT_ET)
    out = S._rest("sell", 1.10, [(0, 1.00, 1.20), (1, 1.10, 1.20)], (1.00, 1.20))
    check("L1b paper_fill.rest(post_n=1, kind='exit') touch rule unchanged (driven via the harness rest: filled 1.10, "
          "rule touch)", out.filled and out.fill_price == 1.10 and getattr(out, "rule", "") == PF.RULE_TOUCH, f"{out}")
    H.CLOCK.market = S._Tick([(0, 1.00, 1.20)])
    o1 = PF.rest("sell", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=1, kind="exit")
    check("L1c post 1 of a close on a static book is NOT force-filled (touch test only)", not o1.filled, f"{o1}")


def l2():
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    res = S.paper_close(H.record(), "runaway_fizzle: x", [(0, 1.00, 1.20), (3.0, 1.10, 1.20)])
    rows = _rows(m0)
    check("L2a second-post touch fill: the bid reaching 1.10 during post 2 fills post 2 by the touch rule (rows "
          "filled [0, 1], 'paper strict fill')",
          res and res[-1].confirmed and res[-1].fill_price == 1.10 and _filled(rows) == [0, 1]
          and str(res[-1].detail).startswith("paper strict fill"),
          f"{[(r.confirmed, r.fill_price, r.detail) for r in res]} rows {_filled(rows)}")
    H.CLOCK.market = S._Tick([(0, 1.00, 1.20)])
    o2 = PF.rest("sell", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=2, kind="exit")
    check("L2b post 2 of a close on a static book is NOT force-filled", not o2.filled, f"{o2}")


# ── L3 ───────────────────────────────────────────────────────────────────────
def l3():
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    b = H.CountingBroker()
    rec = H.record()
    res = S.paper_close(rec, "runaway_fizzle: x", [(0, 1.00, 1.20)], broker=b)
    rows = _rows(m0)
    r = res[-1] if res else None
    check("L3a third-post forced fill: on a static 1.00 / 1.20 book posts 1 and 2 at 1.10 stay unfilled and post 3 "
          "fills AT 1.10 (rows [0, 0, 1], all posted 1.10), 'paper liquid-chain fill'",
          r is not None and r.confirmed and r.fill_price == 1.10 and _filled(rows) == [0, 0, 1]
          and all(x["posted"] == 1.10 for x in rows) and str(r.detail).startswith("paper liquid-chain fill"),
          f"{[(x.confirmed, x.fill_price, x.detail) for x in res]} rows {[(x['posted'], x['filled']) for x in rows]}")
    poll = float(getattr(S.config, "LIVE_FILL_POLL_SECONDS", 2.0))
    check("L3b fill time = the 3rd post + the normal paper latency (its first read, LIVE_FILL_POLL_SECONDS); the row's "
          "detail names the rule ('paper fill at post 3 ... liquid-chain model')",
          rows and abs(float(rows[-1]["seconds_to_fill"] or -1) - poll) < 1e-6
          and "paper fill at post 3" in str(rows[-1]["detail"]) and "liquid-chain model" in str(rows[-1]["detail"]),
          f"{rows[-1] if rows else None}")
    check("L3c the count is cleared when the close books; the paper close made ZERO broker calls",
          "_paper_close_posts" not in rec and b.calls() == 0, f"keys {sorted(k for k in rec if k.startswith('_paper'))} "
                                                              f"calls {b.n}")
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    rec = H.record()
    rec["_paper_close_posts"] = 2                               # two posts in earlier passes
    res = S.paper_close(rec, "runaway_fizzle: x", [(0, 1.00, 1.20)])
    rows = _rows(m0)
    check("L3d the count spans passes: a close with two earlier posts fills on this pass's FIRST order, at its price",
          res and res[-1].confirmed and res[-1].fill_price == 1.10 and _filled(rows) == [1],
          f"{[(x.confirmed, x.fill_price) for x in res]} rows {_filled(rows)}")
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    rec = H.record()
    a = XE.ExitEngine(paper_trading=True)
    with H.bind(H.CountingBroker(), XE):
        H.CLOCK.market = S.Tape(H.CountingBroker(), [(0, 1.00, 1.20)], touch=None)
        from execution import mark_order as MO
        saved = MO.MAX_ORDERS_PER_TICK
        MO.MAX_ORDERS_PER_TICK = 1                              # one order per pass: the count must carry
        try:
            out = []
            for _ in range(3):
                x = a.place_exit_order(rec, "runaway_fizzle: x", 1.10)
                out.append((x.confirmed, x.fill_price))
                if x.confirmed:
                    break
                H.CLOCK.sleep(15.0)
        finally:
            MO.MAX_ORDERS_PER_TICK = saved
    rows = _rows(m0)
    check("L3e one order per pass (MAX_ORDERS_PER_TICK 1): passes 1 and 2 miss, pass 3's order fills at 1.10",
          out == [(False, None), (False, None), (True, 1.10)] and _filled(rows) == [0, 0, 1], f"{out} rows {_filled(rows)}")


# ── L4 ───────────────────────────────────────────────────────────────────────
def l4():
    S.setup(H.EXIT_ET)
    H.CLOCK.market = S._Tick([(0, 1.00, 1.20)])
    s3 = PF.rest("sell", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=3, kind="exit")
    S.setup(H.EXIT_ET)
    H.CLOCK.market = S._Tick([(0, 3.40, 3.50)])
    b3 = PF.rest("buy", 3.45, (3.40, 3.50), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=3, kind="exit")
    check("L4a never worse than posted: a forced SELL fills at exactly its posted 1.10, a forced BUY (a short's close) "
          "at exactly its posted 3.45",
          s3.filled and s3.fill_price == 1.10 and b3.filled and b3.fill_price == 3.45
          and s3.rule == PF.RULE_FORCED and b3.rule == PF.RULE_FORCED, f"{s3} | {b3}")
    S.setup(H.EXIT_ET)
    H.CLOCK.market = S._Tick([(0, 1.00, 1.20), (1, 1.15, 1.20)])
    t3 = PF.rest("sell", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=3, kind="exit")
    check("L4b a quote reaching post 3 on its first read fills by the touch at the BETTER bid 1.15 (rule touch)",
          t3.filled and t3.fill_price == 1.15 and t3.rule == PF.RULE_TOUCH, f"{t3}")
    S.setup(H.EXIT_ET)
    H.CLOCK.market = S._Tick([(0, 1.00, 1.20)])
    o2 = PF.rest("sell", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=2, kind="exit")
    # a touch of post 2's price that arrived before its cancel but is stored only now (the feed's flush lag)
    c = S._qs_table()
    c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES (?,?,?,?)",
              (S.STREAM, o2.window.t_cancel - 0.5, 1.12, 1.20))
    c.commit()
    c.close()
    o3 = PF.rest("sell", 1.08, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=3, kind="exit",
                 prior=o2.window)
    check("L4c post 2 filling in its cancel race (seen during post 3) books post 2 by the touch, not post 3's forced "
          "fill", (not o3.filled) and o3.prior_hit is not None and o3.prior_hit.fill_price == 1.12, f"{o3}")
    import random
    rnd = random.Random(1216)
    bad = []
    for _ in range(40):
        bid = round(rnd.uniform(0.5, 5.0), 2)
        ask = round(bid + rnd.choice([0.01, 0.05, 0.10, 0.20, 0.40]), 2)
        side = rnd.choice(["sell", "buy"])
        p = round((bid + ask) / 2, 2)
        nb = round(bid + rnd.choice([-0.05, 0.0, 0.02, 0.2]), 2)
        na = round(ask + rnd.choice([-0.2, -0.02, 0.0, 0.05]), 2)
        S.setup(H.EXIT_ET)
        H.CLOCK.market = S._Tick([(0, bid, ask), (1, nb, max(na, nb + 0.01))])
        o = PF.rest(side, p, (bid, ask), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=3, kind="exit")
        if not o.filled or (side == "sell" and o.fill_price < p - 1e-9) or (side == "buy" and o.fill_price > p + 1e-9):
            bad.append((side, p, bid, ask, nb, na, o.filled, getattr(o, "fill_price", None)))
    check("L4d over 40 random quotes / moves a 3rd post always fills, never worse than its posted price", not bad,
          f"{bad[:4]}")


# ── L5 ───────────────────────────────────────────────────────────────────────
def l5():
    check("L5a FORCED_KINDS is exits only and forced() is False for an entry at every post (1-200), True for an exit "
          "from post 3",
          PF.FORCED_KINDS == frozenset({"exit"}) and PF.FORCED_POST == 3
          and not any(PF.forced("entry", n) for n in range(1, 201)) and not any(PF.forced(None, n) for n in range(201))
          and not PF.forced("exit", 1) and not PF.forced("exit", 2) and PF.forced("exit", 3) and PF.forced("exit", 108),
          f"{PF.FORCED_KINDS} {PF.FORCED_POST}")
    outs = []
    for n in (3, 9):
        S.setup(H.EXIT_ET)
        H.CLOCK.market = S._Tick([(0, 1.00, 1.20)])
        outs.append(PF.rest("buy", 1.10, (1.00, 1.20), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, post_n=n).filled)
    check("L5b rest() without a kind (every entry) never forces, even at post_n 3 / 9", outs == [False, False], f"{outs}")
    src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    got = digest(unlog8(src), _DROP["execution/entry_engine.py"])     # r204 (LOG.8): its log-only notice removed
    check("L5c entry_engine.py passes no post_n / kind to paper_fill and, but for its header docstring and r204's "
          "log-only LOG.8 notice, is byte-identical to r227's pin (every paper and live entry path; r204 ENTRY.9 "
          "re-pinned it from r201's, r205 ARMED from r204's)",
          "post_n" not in src and "kind=\"exit\"" not in src and got == R247_EE,
          f"digest {got} pinned {R247_EE} (r247; r240 was {R240_EE}, r227 was {R227_EE}, r219 was {R219_EE}, r218 was {R218_EE}, r211 was {R211_EE}, r209 was {R209_EE}, r208 {R208_EE}, r205 {R205_EE}, r204 {R204_EE}, r201 "
          f"{R201['execution/entry_engine.py']})")
    S.setup()
    m0 = S.last_id()
    pr = S.paper_enter([(0, 3.40, 3.50), (0.5, 3.70, 3.80)])    # the led limit (~3.60) is left below the ask
    for _ in range(3):
        H.CLOCK.sleep(2.0)
        EE.tend_resting(EE.EntryEngine(paper_trading=True), fills_only=True)
    rows = _rows(m0)
    check("L5d a paper one-shot entry whose ask moves above its limit (3.40 / 3.50 -> 3.70 / 3.80) still does NOT fill "
          "(strict touch only; no forced fill after 3 or more reads)",
          pr[0] is None and not any(x["filled"] for x in rows), f"{pr} {rows}")
    EE._RESTING.clear()
    EE._SPENT.clear()


# ── L6 ───────────────────────────────────────────────────────────────────────
def l6():
    src = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    got = digest(src, _DROP["execution/exit_engine.py"])
    check("L6a exit_engine.py, but for its header docstring and _paper_close_strict, is byte-identical to r214 (every "
          "live close path, place_exit_order, the 15:55 cross)", got == R248_XE,
          f"digest {got} pinned {R248_XE} (r248; r245 was {R245_XE}, r239 was {R239_XE}, r232 was {R232_XE}, r227 was {R227_XE}, r222 was {R222_XE}, r216b was {R216B_XE}, r216 was {R216_XE}, r214 {R214_XE}, r201 {R201['execution/exit_engine.py']})")
    saved = (PF.rest, PF.record, PF.strict_fills, PF.forced)

    def boom(*a, **k):
        raise AssertionError("paper_fill reached from a LIVE path")
    PF.rest = PF.record = PF.strict_fills = PF.forced = boom
    try:
        S.setup(H.EXIT_ET)
        b = H.CountingBroker()
        res = H.close_passes(b, H.record(), "runaway_fizzle: x", 1, [(0, 1.00, 1.20)], touch="sell", via_place=True)
    finally:
        PF.rest, PF.record, PF.strict_fills, PF.forced = saved
    posts = H.posts(b)
    check("L6b a LIVE close on the static 1.00 / 1.20 book posts its mark orders and stays UNFILLED past its 3rd post "
          "(no liquid-chain fill on live), paper_fill never reached",
          res and not res[-1].confirmed and len(posts) >= 3, f"{res} posts {posts}")
    import re
    hits = [f for f in ("config.py", "configure.sh", "bootstrap.example.sh", "setup_ec2.sh")
            if os.path.exists(os.path.join(ROOT, f))
            and re.search(r"FORCED_POST|FORCED_KINDS|LIQUID_CHAIN|liquid_chain", open(os.path.join(ROOT, f)).read())]
    pf_src = open(os.path.join(ROOT, "execution", "paper_fill.py")).read()
    check("L6c no config / env / configure.sh key names the model; paper_fill reads no OT_ variable for it",
          not hits and "os.environ" not in pf_src and "getenv" not in pf_src, f"{hits}")


# ── L7 ───────────────────────────────────────────────────────────────────────
GOOGL_1215 = [  # (post_epoch, posted, bid_at_post, ask_at_post, filled) - trade 4430d048, orb_trail_stop pnl=7.4%
    (1797347771.2908905, 2.33, 2.25, 2.41, 0),
    (1797347773.2945712, 2.37, 2.30, 2.45, 0),
    (1797347775.3219678, 2.37, 2.33, 2.41, 0),
]
GOOGL_1215_STRICT_FILL = (108, 2.09)   # the recorded outcome: post 108 (n 4 of its pass) at 2.09 on 2.09 / 2.17


def l7():
    def replay(kind):
        S.setup(H.EXIT_ET)
        t0 = GOOGL_1215[0][0]
        tape = [(e - t0, b, a) for e, _, b, a, _ in GOOGL_1215]
        H.CLOCK.market = S._Tick(tape)
        prior, out = None, []
        for k, (e, p, b, a, _) in enumerate(GOOGL_1215, 1):
            o = PF.rest("sell", p, (b, a), 2.0, streamer_symbol=S.STREAM, clock=H.CLOCK, prior=prior,
                        post_n=k, kind=kind)
            out.append(o)
            if o.filled or o.prior_hit is not None:
                break
            prior = o.window
        return out
    lc = replay("exit")
    st = replay(None)
    check("L7a 12-15 GOOGL replay: the recorded posts 2.33 / 2.37 / 2.37 (none touched) as one close -> post 3 fills "
          f"at its posted 2.37 (was {GOOGL_1215_STRICT_FILL[1]:.2f} at post {GOOGL_1215_STRICT_FILL[0]})",
          len(lc) == 3 and not lc[0].filled and not lc[1].filled and lc[2].filled and lc[2].fill_price == 2.37
          and lc[2].rule == PF.RULE_FORCED and all(x[4] == 0 for x in GOOGL_1215),
          f"{[(o.filled, getattr(o, 'fill_price', None)) for o in lc]}")
    check("L7b the strict rule alone (no kind - today's entry rule) misses all three, as recorded",
          len(st) == 3 and not any(o.filled for o in st), f"{[(o.filled, o.detail) for o in st]}")
    S.setup(H.EXIT_ET)
    m0 = S.last_id()
    res = S.paper_close(H.record(), "orb_trail_stop pnl=7.4%", [(0, 2.25, 2.41), (1.9, 2.30, 2.45), (3.9, 2.33, 2.41)])
    rows = _rows(m0)
    check("L7c the real _paper_close_strict on the GOOGL tape posts 2.33 / 2.37 / 2.37 (mark_limit of each quote) and "
          "books 2.37 at post 3",
          [x["posted"] for x in rows] == [2.33, 2.37, 2.37] and _filled(rows) == [0, 0, 1]
          and res and res[-1].confirmed and res[-1].fill_price == 2.37,
          f"{[(x['posted'], x['bid_at_post'], x['ask_at_post'], x['filled']) for x in rows]} "
          f"{[(r.confirmed, r.fill_price) for r in res]}")


def main():
    print("check_paper_liquid")
    for fn in (l1, l2, l3, l4, l5, l6, l7):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — a paper close fills no later than its 3rd post, at that post's price; entries and live unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
