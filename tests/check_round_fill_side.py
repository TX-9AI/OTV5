#!/usr/bin/env python3
"""
tests/check_round_fill_side.py  v5.4
v5.4  2026-12-30  OTV5 r246 (FADE.3) — R6's ROUND_ALLOW names strategy/fade's _dollars (the settled paper trade's record
      dollars to the cent: P&L, cost, max loss / profit; FADE posts no order but its paper spread). Nothing dropped.
v5.3  2026-12-29  OTV5 r242 (TICK.4) — R1 RE-POINTED, NOT WEAKENED: its "penny >= $3 (nickel)" list cases named QQQ, which
      r242 makes an all-penny class (config.PENNY_ALL: 0.01 at any premium on the fallback). Those four cases now name
      CVX (a penny class, the nickel at $3 and up - the same rule, unchanged), and QQQ's own cases are added at the
      penny (3.125 buy 3.13 / sell 3.12). Every other assertion unchanged; tests/check_tick_penny_all K1-K7.
v5.2  2026-12-23  OTV5 r216 (LEAD.5) — R6's ROUND_ALLOW names execution/lead_matrix's ROW index
      round((s_rest - float(u)) / step) - a count of underlying steps, not an order price; every lead_matrix price goes
      through snap_fill (tests/check_lead_exit LX1). Every other assertion unchanged.
v5.1  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.0  2026-12-04  OTV5 r177 (ROUND.1) — new. EVERY ORDER PRICE SNAPPED TO THE TICK ROUNDS TOWARD THE FILL SIDE, THROUGH
      ONE HELPER (execution/tick_size.snap_fill). REVERSES the 2026-08-24 operator rule "always round in our favour"
      (buy DOWN / sell UP). LIVE 2026-12-04 SOFI: a SELL close with mark 0.075 (0.07 / 0.08) posted 0.08 - above the
      mark - and missed twice, then LIVE.6 sold at the bid 0.06; the entry BUY on 0.06 / 0.07 (mark 0.065) posted 0.06,
      missed, and the plan re-fired higher. The operator, 2026-12-04: "Yes, investigate it. Fix it."
  R1  snap_fill unit grid: buy / sell x on-grid / off-grid x both tick regimes - penny (0.01 under $3, 0.05 at or
      over) and index / non-penny (SPX: 0.05 under $3, 0.10 at or over), the tick from tick_size.resolve both through
      the PENNY_CLASSES list and through a cached venue rule (the SDK's TickSize list) - and the opposite-quote clamp
      (a buy never above the ask, a sell never below the bid); never $0.00
  R2  THE SOFI 2026-12-04 REGRESSION, on the real paths: sell mark 0.075, bid 0.07 / ask 0.08 -> 0.07 (limit_at_mark,
      ExitEngine._exit_limit floor 'mark, no walk' + _round_to_tick as _close_single_leg posts it, the walk's mark
      rung, ladder_registry's stop escalation); buy mark 0.065, bid 0.06 / ask 0.07 -> the mark rung 0.07
      (entry_ladder.rungs [0.06, 0.07] - r98's opener at the bid, kept - LadderState.next_price after the opener's
      refusal, EntryEngine._walk_price's no-quote fallback); the old table was [0.06]: the mark rung floored onto it
  R3  the side is explicit: snap_fill and limit_at_mark raise on a missing / unknown side; _round_to_tick too
  R4  on the grid nothing moves: every on-grid price on the penny, nickel and dime grids, buy and sell, is returned
      unchanged; and over a quote sweep the ladder's terminal rung is the mark rounded toward the fill side and no
      rung or clamp is ever past the opposite quote
  R5  PAPER books what live posts: EntryEngine._paper_fill_single on SOFI 0.06 / 0.07 (premium 0.065) books 0.07;
      ExitEngine._paper_close_price of a long single at 0.075 (0.07 / 0.08) books 0.07, a short's buy-back at 0.075
      books 0.08; a vertical keeps its mark; PARK's premium on CVX 10-30's 0.97 / 1.56 is 1.27
  R6  NO ORDER-PRICING SITE BYPASSES THE HELPER (static): across execution/, strategy/ and main.py there is no
      math.floor / math.ceil outside snap_fill (ogap_plan.contracts_for sizes contracts, not a price), no price-named
      round(x, <=3) or round(a / b) grid snap (four record / time sites allow-listed by name), no int(x * 100) cent
      floor; the removed in-our-favour helpers (_snap_mark_in_our_favour, _snap_in_our_favour, _snap_toward_mark,
      round_to_increment, entry_ladder_prices, price_increment) are gone; every limit_at_mark / _round_to_tick / snap
      call passes a side, every snap_fill call a side argument
  R7  NO ORDER-PRICING SITE BYPASSES THE HELPER (dynamic): with snap_fill replaced by a recording spy, every pricing
      path - rungs, next_price, price_for (walk + stop escalation), limit_at_mark, paper_fill_price, _round_to_tick,
      _exit_limit (floor + walk), _paper_close_price, _walk_price, _paper_fill_single - reaches the spy with the right
      side, and its price is the spy's
Red on r176 (in-our-favour) at R0 R1 R2 R3 R4b R5 R6 R7 (R4a passes there: on-grid prices never moved). No broker is reached; no wall clock is read.
Run:  python3 tests/check_round_fill_side.py
"""
import ast
import glob
import os
import re
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
import logging                                                           # noqa: E402
logging.disable(logging.CRITICAL)

PROBLEMS = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        PROBLEMS.append(name)


def eq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


from execution import tick_size as TS                                   # noqa: E402
if hasattr(TS, "snap_fill"):
    from execution.tick_size import snap_fill                            # noqa: E402
else:                                  # a pre-r177 tree: run every section on its grid snap, so each shows its colour
    check("R0 execution.tick_size.snap_fill exists", False, "absent (pre-r177 tree)")

    def snap_fill(price, side, inc=None, symbol="", bid=0.0, ask=0.0):
        if inc is not None:
            import math
            n = float(price) / float(inc)
            return round(max(float(inc), (math.floor(n + 1e-9) if side == "buy" else math.ceil(n - 1e-9)) * float(inc)), 4)
        return TS.snap(price, symbol, side, bid, ask)[0]
    TS.snap_fill = snap_fill
from execution import entry_ladder as EL                                 # noqa: E402
from execution import ladder_registry as LR                              # noqa: E402
from execution import limit_ladder as LL                                 # noqa: E402


def _clear_rules():
    TS._VENUE_RULES.clear()
    TS._FETCH_FAILED.clear()


# ── R1 ───────────────────────────────────────────────────────────────────────
def r1():
    _clear_rules()
    bad = []
    # (symbol, price, side, bid, ask, want): the tick from resolve (list path: SOFI penny, SPX not penny)
    cases = [
        ("SOFI", 0.065, "buy", 0, 0, 0.07), ("SOFI", 0.065, "sell", 0, 0, 0.06),     # penny < $3, off grid
        ("SOFI", 0.07, "buy", 0, 0, 0.07), ("SOFI", 0.07, "sell", 0, 0, 0.07),       # penny < $3, on grid
        ("CVX", 3.125, "buy", 0, 0, 3.15), ("CVX", 3.125, "sell", 0, 0, 3.10),       # penny >= $3 (nickel), off
        ("CVX", 3.15, "buy", 0, 0, 3.15), ("CVX", 3.15, "sell", 0, 0, 3.15),         # penny >= $3, on
        ("QQQ", 3.125, "buy", 0, 0, 3.13), ("QQQ", 3.125, "sell", 0, 0, 3.12),       # r242: all-penny at any premium
        ("SPX", 2.325, "buy", 0, 0, 2.35), ("SPX", 2.325, "sell", 0, 0, 2.30),       # index < $3 (nickel), off
        ("SPX", 2.35, "buy", 0, 0, 2.35), ("SPX", 2.35, "sell", 0, 0, 2.35),         # index < $3, on
        ("SPX", 4.35, "buy", 0, 0, 4.40), ("SPX", 4.35, "sell", 0, 0, 4.30),         # index >= $3 (dime), off
        ("SPX", 4.40, "buy", 0, 0, 4.40), ("SPX", 4.40, "sell", 0, 0, 4.40),         # index >= $3, on
    ]
    for sym, px, sd, b, a, want in cases:
        got = snap_fill(px, sd, symbol=sym, bid=b, ask=a)
        if not eq(got, want):
            bad.append((sym, px, sd, got, want))
    # the venue rule path: SPX's SDK rule (<3: 0.05, else 0.10) cached -> the same answers
    TS.cache_venue_rule("SPX", [SimpleNamespace(value=0.05, threshold=3.0), SimpleNamespace(value=0.10, threshold=None)])
    for px, sd, want in ((2.325, "buy", 2.35), (2.325, "sell", 2.30), (4.35, "buy", 4.40), (4.35, "sell", 4.30),
                         (12.35, "sell", 12.30), (12.35, "buy", 12.40), (12.30, "sell", 12.30)):
        got = snap_fill(px, sd, symbol="SPX")
        if not eq(got, want):
            bad.append(("SPX venue", px, sd, got, want))
    _clear_rules()
    # the clamp: never past the opposite quote
    clamp = [
        (0.10, "buy", 0.01, 0.06, 0.07, 0.07),     # a buy never above the ask
        (0.03, "sell", 0.01, 0.06, 0.07, 0.06),    # a sell never below the bid
        (4.36, "buy", 0.10, 4.20, 4.30, 4.30),     # dime grid: up to 4.40 would cross the ask 4.30
        (4.24, "sell", 0.10, 4.30, 4.40, 4.30),    # down to 4.20 would cross the bid 4.30
        (0.004, "sell", 0.01, 0.0, 0.01, 0.01),    # never $0.00: one increment (r164)
        (0.0, "buy", 0.05, 0.0, 0.05, 0.05),
    ]
    for px, sd, inc, b, a, want in clamp:
        got = snap_fill(px, sd, inc=inc, bid=b, ask=a)
        if not eq(got, want):
            bad.append(("clamp", px, sd, inc, b, a, got, want))
    check("R1 snap_fill: buy UP / sell DOWN, on-grid kept, penny + index ticks (list and venue rule), "
          "opposite-quote clamp, never $0.00", not bad, str(bad))


# ── R2 ───────────────────────────────────────────────────────────────────────
def _exit_engine():
    from execution.exit_engine import ExitEngine
    eng = ExitEngine.__new__(ExitEngine)                                 # _exit_limit needs no state
    return ExitEngine, eng


def r2():
    _clear_rules()
    LR.reset_all()
    got = {}
    got["limit_at_mark sell"] = LL.limit_at_mark(0.075, floor=0.01, symbol="SOFI", side="sell", bid=0.07, ask=0.08)
    EE, eng = _exit_engine()
    rec = {"trade_id": "sofi1204", "symbol": "SOFI", "_exit_bid": 0.07, "_exit_ask": 0.08}
    eng._exit_policy = lambda r, why: "floor"
    px, why = eng._exit_limit(rec, "hard_stop", 0.075, "sell", "single")
    got["exit floor 'mark, no walk'"] = px
    got["exit as posted (_round_to_tick)"] = EE._round_to_tick(px, rec, single_leg=True, side="sell", bid=0.07, ask=0.08)
    got["stop escalation"] = LR.price_for("k|close|single", "sell", 0.07, 0.08, "SOFI", stop_escalation=True)[0]
    st = EL.LadderState("sell", "SOFI")
    st.refuse(st.next_price(0.07, 0.08)[0])                               # r98's opener 0.08, refused
    got["exit walk mark rung"] = st.next_price(0.07, 0.08)[0]
    sells_ok = all(eq(v, 0.07) for v in got.values())
    check("R2a SOFI 12-04 SELL close: mark 0.075, bid 0.07 / ask 0.08 -> 0.07 on every path (was 0.08)",
          sells_ok, str(got))
    buys = {}
    buys["rungs"] = EL.rungs(0.06, 0.07, "buy", "SOFI")
    st = EL.LadderState("buy", "SOFI")
    buys["opener"] = st.next_price(0.06, 0.07)[0]
    st.refuse(buys["opener"])
    buys["mark rung"] = st.next_price(0.06, 0.07)[0]
    from execution.entry_engine import EntryEngine
    ee = EntryEngine.__new__(EntryEngine)
    _orig = LR.price_for
    LR.price_for = lambda *a, **k: None                                   # no usable quote -> the mark fallback
    try:
        buys["_walk_price fallback"] = ee._walk_price("k", "buy", 0.06, 0.07, "SOFI", 0.065)[0]
    finally:
        LR.price_for = _orig
    ok = (buys["rungs"] == [0.06, 0.07] and eq(buys["opener"], 0.06) and eq(buys["mark rung"], 0.07)
          and eq(buys["_walk_price fallback"], 0.07))
    check("R2b SOFI 12-04 entry BUY: mark 0.065, bid 0.06 / ask 0.07 -> the mark rung 0.07 (rungs [0.06, 0.07]: r98's "
          "opener, then the mark toward the fill side; the no-quote fallback 0.07; was [0.06] - the mark rung floored "
          "onto the opener)", ok, str(buys))
    LR.reset_all()


# ── R3 ───────────────────────────────────────────────────────────────────────
def r3():
    EE, _eng = _exit_engine()
    out = {}
    for name, fn in (("snap_fill ''", lambda: snap_fill(0.065, "", inc=0.01)),
                     ("snap_fill 'mark'", lambda: snap_fill(0.065, "mark", inc=0.01)),
                     ("limit_at_mark no side", lambda: LL.limit_at_mark(0.065, floor=0.01)),
                     ("_round_to_tick no side", lambda: EE._round_to_tick(0.065, {"symbol": "SOFI"}))):
        try:
            fn()
            out[name] = "no raise"
        except ValueError:
            out[name] = "ValueError"
        except Exception as exc:                                         # noqa: BLE001
            out[name] = type(exc).__name__
    check("R3 the side is explicit: a missing / unknown side raises ValueError (snap_fill, limit_at_mark, "
          "_round_to_tick)", all(v == "ValueError" for v in out.values()), str(out))


# ── R4 ───────────────────────────────────────────────────────────────────────
def r4():
    bad = []
    for inc, lo, hi in ((0.01, 1, 299), (0.05, 1, 200), (0.10, 1, 200)):
        for k in range(lo, hi + 1):
            px = round(k * inc, 4)
            for sd in ("buy", "sell"):
                got = snap_fill(px, sd, inc=inc)
                if not eq(got, px):
                    bad.append((inc, px, sd, got))
    check("R4a on the grid nothing moves: penny / nickel / dime grids, buy and sell", not bad, str(bad[:6]))
    import math
    _clear_rules()
    bad = []
    for sym in ("SOFI", "SPX", "QQQ"):
        for b_c in range(0, 600, 7):
            for w_c in (1, 2, 3, 5, 10, 15, 25, 40):
                inc0 = 0.01 if sym != "SPX" else 0.05
                b = round(b_c * inc0, 2)
                a = round(b + w_c * inc0, 2)
                mark = (a + b) / 2.0
                for sd in ("buy", "sell"):
                    t = EL.rungs(b, a, sd, sym)
                    if not t:
                        continue
                    inc = EL._increment(sym, mark, b, a)
                    want = (math.ceil(mark / inc - 1e-6) if sd == "buy" else math.floor(mark / inc + 1e-6)) * inc
                    want = min(want, math.floor(a / inc + 1e-6) * inc) if sd == "buy" else max(want, math.ceil(b / inc - 1e-6) * inc)
                    if want <= 1e-9:
                        want = inc
                    if not eq(t[-1], round(want, 4)):
                        bad.append(("terminal", sym, b, a, sd, t))
                    if sd == "buy" and any(r > a + 1e-9 for r in t):
                        bad.append(("buy past ask", sym, b, a, t))
                    if sd == "sell" and b > 0 and any(r < b - 1e-9 for r in t):
                        bad.append(("sell past bid", sym, b, a, t))
                    st = EL.LadderState(sd, sym)
                    for _ in range(len(t) + 2):
                        got = st.next_price(b, a)
                        if got is None:
                            break
                        p = got[0]
                        if (sd == "buy" and p > a + 1e-9) or (sd == "sell" and b > 0 and p < b - 1e-9):
                            bad.append(("walk past the quote", sym, b, a, sd, p))
                            break
                        st.refuse(p)
    check("R4b over a quote sweep the terminal rung is the mark toward the fill side and no rung / walk price is past "
          "the opposite quote", not bad, str(bad[:6]))


# ── R5 ───────────────────────────────────────────────────────────────────────
def r5():
    _clear_rules()
    import execution.entry_engine as EEN
    _inst = EEN.INSTRUMENT
    EEN.INSTRUMENT = "SOFI"
    try:
        ee = EEN.EntryEngine.__new__(EEN.EntryEngine)
        sig = SimpleNamespace(entry_premium=0.065, contract=SimpleNamespace(symbol="SOFI  261204C00007000",
                                                                            bid=0.06, ask=0.07))
        paper_in = ee._paper_fill_single(sig, 3)[0]
    finally:
        EEN.INSTRUMENT = _inst
    EE, _eng = _exit_engine()
    long_out = EE._paper_close_price({"trade_id": "p1", "symbol": "SOFI", "_exit_bid": 0.07, "_exit_ask": 0.08}, 0.075)
    short_out = EE._paper_close_price({"trade_id": "p2", "symbol": "SOFI", "is_short_position": True,
                                       "_exit_bid": 0.07, "_exit_ask": 0.08}, 0.075)
    vert = EE._paper_close_price({"trade_id": "p3", "symbol": "SOFI", "short_symbol": "A", "long_symbol": "B"}, 0.375)
    from execution.tick_size import snap_fill as _sf
    park = _sf((0.97 + 1.56) / 2.0, "buy", symbol="CVX", bid=0.97, ask=1.56)
    src = open(os.path.join(ROOT, "strategy", "park_plan.py"), encoding="utf-8").read()
    park_wired = 'prep.premium = snap_fill((bid + ask) / 2.0, "buy", symbol=sym, bid=bid, ask=ask)' in src
    ok = (eq(paper_in, 0.07) and eq(long_out, 0.07) and eq(short_out, 0.08) and eq(vert, 0.375)
          and eq(park, 1.27) and park_wired)
    check("R5 PAPER books what live posts: entry 0.065 -> 0.07, long close 0.075 -> 0.07, short buy-back 0.075 -> "
          "0.08, a vertical keeps 0.375, PARK CVX 0.97 / 1.56 -> 1.27 (snap_fill wired in prepare)", ok,
          f"in={paper_in} long={long_out} short={short_out} vert={vert} park={park} wired={park_wired}")


# ── R6 ───────────────────────────────────────────────────────────────────────
PRICE_RE = re.compile(r"(limit|price|px|mark|rung|credit|debit|ask|bid|prem|cost|tick|\binc\b|fill)", re.I)
# record / time sites, not order prices: (file, enclosing function or <module>, source of the round's argument)
ROUND_ALLOW = {
    ("execution/exit_engine.py", "n * _POLL_S / 60.0"),                  # minutes, a log count
    ("execution/tick_size.py", "v / 0.05"),                              # _proves_penny: a test, not a price
    ("main.py", "sizing.total_cost"),                                    # the record's total cost (dollars)
    ("strategy/iron_condor_strategy.py", "plan.max_price_seen"),         # the plan's record of the underlying
    ("strategy/iron_condor_strategy.py", "plan.min_price_seen"),
    ("strategy/shadow_rules.py", "(int(ts) - t0) / 60000"),              # minutes
    ("execution/lead_matrix.py", "(s_rest - float(u)) / step"),          # r216: a matrix ROW index (underlying steps)
    ("strategy/fade.py", "float(usd)"),                                  # r246: FADE's record dollars (P&L, cost), cents
}
FLOOR_ALLOW = {("execution/tick_size.py", "snap_fill"), ("strategy/ogap_plan.py", "contracts_for")}
GONE = ("_snap_mark_in_our_favour", "_snap_in_our_favour", "_snap_toward_mark", "round_to_increment",
        "entry_ladder_prices", "price_increment")


def _funcs(tree):
    """node -> enclosing function name."""
    owner = {}

    def walk(n, fn):
        for c in ast.iter_child_nodes(n):
            f = c.name if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            owner[c] = f
            walk(c, f)
    walk(tree, "<module>")
    return owner


def r6(root=ROOT):
    files = sorted(glob.glob(os.path.join(root, "execution", "*.py")) + glob.glob(os.path.join(root, "strategy", "*.py"))
                   + [os.path.join(root, "main.py")])
    bad = []
    for path in files:
        rel = os.path.relpath(path, root)
        src = open(path, encoding="utf-8").read()
        tree = ast.parse(src)
        owner = _funcs(tree)
        math_alias = {"floor", "ceil"} if re.search(r"from math import[^\n]*\b(floor|ceil)\b", src) else set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in GONE:
                bad.append((rel, n.lineno, "removed helper defined: " + n.name))
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            fname = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            seg = lambda x: ast.get_source_segment(src, x) or ""                     # noqa: E731
            if ((isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "math"
                 and f.attr in ("floor", "ceil")) or (isinstance(f, ast.Name) and f.id in math_alias)):
                if (rel, owner.get(n)) not in FLOOR_ALLOW:
                    bad.append((rel, n.lineno, "math floor/ceil outside snap_fill: " + seg(n)[:60]))
            if isinstance(f, ast.Name) and f.id == "round" and n.args:
                a0 = n.args[0]
                nd = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else None
                grid = len(n.args) == 1 and isinstance(a0, ast.BinOp) and isinstance(a0.op, ast.Div)
                cents = nd is not None and isinstance(nd, int) and nd <= 3 and PRICE_RE.search(seg(a0))
                if (grid or cents) and (rel, seg(a0)) not in ROUND_ALLOW:
                    bad.append((rel, n.lineno, "grid / cent round outside snap_fill: " + seg(n)[:60]))
            if isinstance(f, ast.Name) and f.id == "int" and n.args and isinstance(n.args[0], ast.BinOp):
                s0 = seg(n.args[0])
                if re.search(r"\*\s*100(\.0)?\b", s0) and PRICE_RE.search(s0):
                    bad.append((rel, n.lineno, "int(x * 100) cent floor: " + seg(n)[:60]))
            kw = {k.arg for k in n.keywords}
            if fname in ("limit_at_mark", "_round_to_tick", "snap") and rel != "execution/tick_size.py" \
                    and "side" not in kw and not any(k.arg is None for k in n.keywords):
                if not (fname == "snap" and len(n.args) >= 3):
                    bad.append((rel, n.lineno, f"{fname} call without side: " + seg(n)[:60]))
            if fname in ("snap_fill", "_snap_fill") and len(n.args) < 2 and "side" not in kw:
                bad.append((rel, n.lineno, "snap_fill call without side: " + seg(n)[:60]))
    return bad


def r6_check():
    bad = r6()
    check("R6 no order-pricing site bypasses snap_fill (static: floor/ceil, cent / grid rounds, int(x*100), the "
          "removed helpers, every snap call carries a side)", not bad, str(bad[:8]))


# ── R7 ───────────────────────────────────────────────────────────────────────
def r7():
    _clear_rules()
    LR.reset_all()
    calls = []
    real = TS.snap_fill

    def spy(price, side, inc=None, symbol="", bid=0.0, ask=0.0):
        calls.append(side)
        return real(price, side, inc=inc, symbol=symbol, bid=bid, ask=ask)

    TS.snap_fill = spy
    out = {}
    EE, eng = _exit_engine()
    import execution.entry_engine as EEN
    try:
        def run(name, want_side, fn):
            del calls[:]
            try:
                fn()
            except Exception as exc:                                     # noqa: BLE001
                out[name] = f"raised {type(exc).__name__}: {exc}"
                return
            # the LAST snap is the price at the mark (rungs / next_price snap r98's opener first, with the opposite side)
            out[name] = "ok" if (calls and calls[-1] == want_side) else f"spy calls {calls}"

        run("rungs buy", "buy", lambda: EL.rungs(0.06, 0.07, "buy", "SOFI"))
        run("rungs sell", "sell", lambda: EL.rungs(0.07, 0.08, "sell", "SOFI"))
        run("next_price sell", "sell", lambda: EL.LadderState("sell", "SOFI").next_price(0.07, 0.08))
        run("price_for walk", "buy", lambda: LR.price_for("r7|open|single", "buy", 0.06, 0.07, "SOFI"))
        run("price_for stop escalation", "sell",
            lambda: LR.price_for("r7|close|single", "sell", 0.07, 0.08, "SOFI", stop_escalation=True))
        run("limit_at_mark", "sell", lambda: LL.limit_at_mark(0.075, side="sell", symbol="SOFI", bid=0.07, ask=0.08))
        run("paper_fill_price", "buy", lambda: LL.paper_fill_price(0.065, floor=0.01, symbol="SOFI", bid=0.06, ask=0.07))
        run("_round_to_tick", "buy", lambda: EE._round_to_tick(1.234, {"symbol": "SOFI"}, side="buy"))
        eng._exit_policy = lambda r, why: "floor"
        run("_exit_limit floor", "sell", lambda: eng._exit_limit(
            {"trade_id": "r7a", "symbol": "SOFI", "_exit_bid": 0.07, "_exit_ask": 0.08}, "hard_stop", 0.075, "sell", "single"))
        eng._exit_policy = lambda r, why: "walk"
        run("_exit_limit walk", "sell", lambda: eng._exit_limit(
            {"trade_id": "r7b", "symbol": "SOFI", "_exit_bid": 0.07, "_exit_ask": 0.08}, "trail", 0.075, "sell", "single"))
        run("_exit_limit vertical", "buy", lambda: eng._exit_limit(
            {"trade_id": "r7c", "symbol": "SOFI"}, "hard_stop", 0.375, "buy", "vertical"))
        run("_paper_close_price", "sell", lambda: EE._paper_close_price(
            {"trade_id": "r7d", "symbol": "SOFI", "_exit_bid": 0.07, "_exit_ask": 0.08}, 0.075))
        ee = EEN.EntryEngine.__new__(EEN.EntryEngine)
        _orig = LR.price_for
        LR.price_for = lambda *a, **k: None
        try:
            run("_walk_price fallback", "buy", lambda: ee._walk_price("k", "buy", 0.06, 0.07, "SOFI", 0.065))
        finally:
            LR.price_for = _orig
        run("_paper_fill_single", "buy", lambda: ee._paper_fill_single(
            SimpleNamespace(entry_premium=0.065, contract=SimpleNamespace(bid=0.06, ask=0.07)), 1))
    finally:
        TS.snap_fill = real
        LR.reset_all()
    bad = {k: v for k, v in out.items() if v != "ok"}
    check("R7 every pricing path reaches snap_fill with the right side (dynamic spy: %d paths)" % len(out),
          not bad, str(bad))


def main():
    for f in (r1, r2, r3, r4, r5, r6_check, r7):
        try:
            f()
        except Exception as exc:                                         # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(f"{f.__name__.upper()[:2]} raised", False, f"{type(exc).__name__}: {exc}")
    print("=" * 60)
    if PROBLEMS:
        print(f"RED — {len(PROBLEMS)} failed: {PROBLEMS}")
        return 1
    print("GREEN — every order price snapped to the tick rounds toward the fill side, through snap_fill")
    return 0


if __name__ == "__main__":
    sys.exit(main())
