#!/usr/bin/env python3
"""
tests/check_key_vocabulary.py  v5.4
v5.4  2026-12-30  OTV5 r246 (FADE.3) — RE-POINTED (WA section 38.4): box_flags SCHEMA gains the setup FADE, whose name is
      strategy/fade.Fade.name; V7's names include it. FADE has no exit evaluator by design (it is booked whole at its
      settlement and is never an open record), so the routing and decay-exempt clauses stay on the two setups that open
      positions (PARK, RunawayContinuation). Every other check unchanged.
v5.3  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): _evaluate_park writes only park_close_ (the lock and
      the delta floor are retired), so V1's CORE set drops park_lock and park_delta_floor; the stem table keeps them (old
      rows still carry those reasons). Every other check unchanged.
v5.2  2026-12-14  OTV5 r199 (GATE.12; REC-20261127-5, the operator 2026-12-09 "yes") — THE FINDINGS HANDED BACK AT r170 ARE
      FIXED AND NOW GATED: NEW V8 (query.abbr_reason names every engine stem apart, <= 8 characters; only the hard_close
      family shares one), V9 (trade_report.norm_reason keeps each stem whole and distinct: park_close_15:45_ET was cut to
      park_close_15), V10 (tests/r_ledger.py BY EXIT REASON and tests/excursions.py key_of(by="exit") group on
      norm_reason: six hard_stop rows with six pnl= values are ONE row, n=6). V1-V7 unchanged.
v5.1  2026-12-11  OTV5 r190 (STRUCTURE.1) — POLICY classifies the Runaway's new -35% floor label "runaway_floor_" as a stop
      ('floor'); the label's number is the box's constant exit_engine.RW_FLOOR_LABEL (35), rendered the same both times.
      Every check is unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. THE KEYS AND THE VOCABULARY A WRITER USES ARE THE ONES ITS READERS GROUP,
      PRICE AND ROUTE ON (the gauntlet class D2 `gx_keys_and_vocabulary`, ~/reviews/otvpro/GAUNTLET.md Appendix A: OTV4 r16
      "ORB's entire 107-trade record was invisible ... reasons carry per-trade %s and must group to one reason row", OTV4
      r397 "exit_replay's private parser truncated hard_close_15:45_ET", OTV4 r116 "~250 strikes would have overwritten one
      another each second", and OTV5's own F10 "the flagship fell into the else" routing on a strategy string). Tests only:
      nothing a box trades changes.

  THE EXIT-REASON TEMPLATES ARE READ FROM THE ENGINE ITSELF, NOT RETYPED HERE. V1-V4 walk execution/exit_engine.py's AST
  over every function on the live setups' exit path (Runaway: _evaluate_orb, _runaway_thesis_exits, _rejected_handoff;
  PARK: _evaluate_park, _park_stop_read from r166; both: _eod_label; the decay stop _decay_read; the Hunt helper the ORB
  evaluator still calls) and collect every string a decision's exit_reason is built from. Each template is RENDERED
  TWICE with different per-trade values (prices, P&L, times, event text); a value that names only UPPER_CASE config
  constants (PARK_CLOSE_ET, EOD_LADDER_AT_ET, PARK_LOCK_ARM, ...) is the box's constant and is the same in both renders;
  floor_pct (hard_stop_N%) is the record's stop floor, a per-strategy constant by design (the label carries it on
  purpose), and is held too. A reason added to the engine without a row in POLICY below is red (V2) until it is
  classified, which is the point.

  V1  every reason template collected (>= the Runaway / PARK core set), and every one has a stem
  V2  every collected stem is classified in POLICY (a new reason must be named here: stop or not)
  V3  ExitEngine._exit_policy reads each rendered reason as its POLICY says: every stop (hard_stop, the structure stop,
      thesis_dead, runaway_backstop, the handoff, park_stop) is priced 'floor', every lock / trail / fizzle / delta floor
      / PARK close / theta bleed / decay 'walk', the EOD labels 'debit_hard_close' on a debit single leg - the label the
      writer writes is the vocabulary the pricing reads (r144 EXIT.19: a thesis-dead label the floor list did not name
      walked to the ask)
  V4  tests/trade_report.py norm_reason (the operator's reports 47/48, devtools trade_breakdown) groups the two renders
      of every template to ONE key, and two different stems never share a key (the hard_close family excepted: one key
      by design)
  V5  query.abbr_reason (the trades panel's reason column) is the same for the two renders of every template
  V6  per-contract writers key by the contract: two strikes ticking in the SAME second through the REAL
      CandleFeed._on_quote / _on_greeks and _flush land as two rows in chain_marks, quote_series and greeks_series, and
      the second tick of one strike overwrites its own chain_marks row only
  V7  the live setups' names are one vocabulary: each box_flags SCHEMA setup is the `name` of a strategy class
      (strategy/park.Park, strategy/runaway_continuation.RunawayContinuationStrategy), the signal the Runaway builds carries it,
      and ExitEngine._evaluate_route sends a record with that strategy string to its OWN evaluator (PARK ->
      _evaluate_park, RunawayContinuation -> _evaluate_orb), never the unrouted sweep default; both names sit in
      config.DECAY_STOP_EXEMPT's default

  V8  query.abbr_reason: every engine stem gets its own abbreviation (the hard_close family excepted), each <= 8 chars
  V9  trade_report.norm_reason: every engine stem keeps its own key (the hard_close family excepted), the stem whole
  V10 tests/r_ledger.py render() BY EXIT REASON and tests/excursions.py key_of(by="exit") group on norm_reason

  Found while building it at r170 (handed back then; FIXED at r199 and gated by V8-V10): tests/r_ledger.py render() groups BY EXIT REASON on the raw exit_reason (one row per
  pnl=NN% value, the OTV4 r397 shape) and tests/excursions.py key_of(by="exit") keys on the raw reason's first 38
  characters; query.abbr_reason prints "runaway_" for all three Runaway exits (thesis_dead, backstop, fizzle).

Run:  python3 tests/check_key_vocabulary.py   (exit 0 green, 1 red)
"""
import ast
import os
import re
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(1, os.path.join(ROOT, "tests"))
_tmp = tempfile.mkdtemp(prefix="check_key_vocabulary_")
os.environ.setdefault("OT_PAPER_TRADING", "1")
for _k, _f in (("OT_TRADES_DB", "trades.db"), ("OT_DERIVED_DB", "derived_store.db"), ("OT_FEED_DB", "feed_store.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "counterfactual"),
               ("OT_SIGNAL_JOURNAL_DIR", "signal_journal"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"),
               ("OT_PLAN_STATES_FILE", "plan_states.json")):
    os.environ.setdefault(_k, os.path.join(_tmp, _f))

FAILED, RAN = [], []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


XE = os.path.join(ROOT, "execution", "exit_engine.py")
# the functions on the live setups' exit path whose strings become exit_reason
_ASSIGN_EXIT_REASON = {"_evaluate_orb", "_evaluate_park", "_evaluate_route", "evaluate"}
_WHY_IN = {"_evaluate_park": "why", "_decay_read": "reason"}
_RETURNS = {"_runaway_thesis_exits", "_rejected_handoff", "_park_stop_read", "_eod_label", "_hunt_at_target"}
_HELD = {"floor_pct"}                       # the record's stop floor: per-strategy constant, carried by design

# stem -> what ExitEngine._exit_policy must say for it on a debit single leg
POLICY = {
    "hard_stop_": "floor", "orb_structure_stop": "floor", "runaway_thesis_dead": "floor",
    "runaway_floor_": "floor",                                  # r190 (STRUCTURE.1): the Runaway's -35% floor
    "hunt_thesis_dead": "floor", "runaway_backstop": "floor", "handoff": "floor", "park_stop": "floor",
    "theta_bleed": "walk", "orb_trail_stop": "walk", "orb_fvg_trail_stop": "walk", "runaway_fizzle": "walk",
    "park_lock": "walk", "park_delta_floor": "walk", "park_close_": "walk", "hunt_target_wicked": "walk",
    "decay": "walk",
    "hard_close_ladder_": "debit_hard_close", "hard_close_resting_": "debit_hard_close",
}
CORE = {"hard_stop_", "orb_structure_stop", "runaway_thesis_dead", "runaway_backstop", "runaway_fizzle",
        "orb_trail_stop", "theta_bleed", "park_close_", "hard_close_ladder_"}   # r245: park_lock / park_delta_floor retired


def _is_const(node) -> bool:
    names = [n.id for n in ast.walk(node) if isinstance(n, ast.Name)]
    attrs = [n for n in ast.walk(node) if isinstance(n, ast.Attribute)]
    return bool(names) and not attrs and all(n.isupper() or n in ("tuple",) or n in _HELD for n in names) \
        and any(n.isupper() or n in _HELD for n in names)


def _choices(func):
    """{name: [str, ...]} for a local bound to a conditional of string constants (`_who = ("a" if .. else "b")`)."""
    out = {}
    for n in ast.walk(func):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                and isinstance(n.value, ast.IfExp):
            b, o = n.value.body, n.value.orelse
            if all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in (b, o)):
                out[n.targets[0].id] = [b.value, o.value]
    return out


def _collect():
    tree = ast.parse(open(XE, encoding="utf-8").read())
    found = []                                    # (func, lineno, node, choices)
    for f in ast.walk(tree):
        if not isinstance(f, ast.FunctionDef):
            continue
        ch = _choices(f)
        for n in ast.walk(f):
            vals = []
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Attribute) and t.attr == "exit_reason" and f.name in _ASSIGN_EXIT_REASON:
                        vals.append(n.value)
                    if isinstance(t, ast.Name) and _WHY_IN.get(f.name) == t.id:
                        vals.append(n.value)
            if isinstance(n, ast.keyword) and n.arg == "exit_reason" and f.name in _ASSIGN_EXIT_REASON:
                vals.append(n.value)
            if isinstance(n, ast.Return) and f.name in _RETURNS and n.value is not None:
                vals.append(n.value)
            for v in vals:
                if isinstance(v, ast.JoinedStr) or (isinstance(v, ast.Constant) and isinstance(v.value, str)
                                                    and v.value) \
                        or (isinstance(v, ast.BinOp) and isinstance(v.op, ast.Mod)
                            and isinstance(v.left, ast.Constant)):
                    found.append((f.name, n.lineno, v, ch))
    return found


import config as _cfg                                       # noqa: E402
import execution.exit_engine as XEM                         # noqa: E402

_NS = dict(vars(_cfg))
_NS.update(vars(XEM))
_NS["floor_pct"] = 0.25


def _val(node, which, ch):
    """The value a FormattedValue / % argument renders: the box's constant, a held choice, or a per-trade value."""
    if isinstance(node, ast.Name) and node.id in ch:
        return ch[node.id][0]
    if _is_const(node):
        try:
            return eval(compile(ast.Expression(node), "<v>", "eval"), _NS)   # noqa: S307 - our own source
        except Exception:                                                     # noqa: BLE001
            return "K"
    return None


def _render(node, which, ch, pick=0):
    per_f = (1.234, 98.765)[which]
    per_s = ("alpha 1.5 at 10:41", "beta 22.5 at 13:07")[which]
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = []
        for p in node.values:
            if isinstance(p, ast.Constant):
                out.append(p.value)
                continue
            spec = "".join(x.value for x in (p.format_spec.values if p.format_spec else [])
                           if isinstance(x, ast.Constant))
            if isinstance(p.value, ast.Name) and p.value.id in ch:
                out.append(ch[p.value.id][pick])
                continue
            v = _val(p.value, which, ch)
            if v is None:
                v = per_f if spec else per_s
            try:
                out.append(format(v, spec))
            except (TypeError, ValueError):
                out.append(format(str(v)))
        return "".join(out)
    if isinstance(node, ast.BinOp):
        fmt = node.left.value
        args = node.right.elts if isinstance(node.right, ast.Tuple) else [node.right]
        if len(args) == 1 and not isinstance(node.right, ast.Tuple):
            v = _val(args[0], which, ch)
            if isinstance(v, (tuple, list)):
                return fmt % tuple(v)
        specs = re.findall(r"%[-0-9.]*[sdf]", fmt)
        vals = []
        for a, sp in zip(args, specs):
            v = _val(a, which, ch)
            if v is None:
                v = ((10 + 3 * which) if sp.endswith("d") else per_f if sp.endswith("f")
                     else ("10:41", "13:07")[which])
            vals.append(v)
        return fmt % tuple(vals)
    return None


def _stem(s: str) -> str:
    m = re.match(r"[a-z][a-z_]*", s or "")
    return m.group(0) if m else ""


templates = []                     # (func, line, render_a, render_b)
for func, line, node, ch in _collect():
    n_pick = 1
    if isinstance(node, ast.JoinedStr):
        for p in node.values:
            if isinstance(p, ast.FormattedValue) and isinstance(p.value, ast.Name) and p.value.id in ch:
                n_pick = len(ch[p.value.id])
    for pick in range(n_pick):
        a, b = _render(node, 0, ch, pick), _render(node, 1, ch, pick)
        if a:
            templates.append((func, line, a, b))

stems = {_stem(a) for _f, _l, a, _b in templates}
check("V1 the engine's reason templates are collected (the Runaway / PARK core set) and every one has a stem",
      CORE <= stems and all(_stem(a) for _f, _l, a, _b in templates),
      "missing core: %s; %d templates" % (sorted(CORE - stems), len(templates)))
unk = sorted("%s (%s:%d)" % (_stem(a), f, l) for f, l, a, _b in templates if _stem(a) not in POLICY)
check("V2 every reason stem the engine writes is classified (stop or not) in this gate's POLICY", not unk,
      "unclassified: %s" % unk)

_rec = {"trade_id": "vocab0001", "strategy": "RunawayContinuation", "option_symbol": "QQQ   261127C00600000",
        "option_side": "call", "direction": "long", "contracts": 1, "entry_premium": 1.0, "is_short_position": 0}
bad = []
for f, l, a, b in templates:
    want = POLICY.get(_stem(a))
    if want is None:
        continue
    for r in (a, b):
        got = XEM.ExitEngine._exit_policy(dict(_rec), r)
        if got != want:
            bad.append("%r -> %s (want %s)" % (r[:48], got, want))
check("V3 _exit_policy prices every rendered reason as its stem's class (stops 'floor', the rest 'walk', EOD "
      "'debit_hard_close')", not bad and templates, "; ".join(bad[:6]))

from trade_report import norm_reason                       # noqa: E402

bad, owner = [], {}
for f, l, a, b in templates:
    ka, kb = norm_reason(a), norm_reason(b)
    if ka != kb or not ka or ka == "unknown":
        bad.append("%s:%d %r / %r -> %r / %r" % (f, l, a[:30], b[:30], ka, kb))
    fam = "hard_close" if _stem(a).startswith("hard_close") else _stem(a)
    if owner.setdefault(ka, fam) != fam:
        bad.append("key %r shared by %s and %s" % (ka, owner[ka], fam))
check("V4 trade_report.norm_reason groups both renders of every reason to ONE key, one key per stem", not bad,
      "; ".join(bad[:6]))

from query import abbr_reason                              # noqa: E402

bad = ["%r / %r -> %r / %r" % (a[:30], b[:30], abbr_reason(a), abbr_reason(b))
       for _f, _l, a, b in templates if abbr_reason(a) != abbr_reason(b) or not abbr_reason(a)]
check("V5 query.abbr_reason is the same for both renders of every reason", not bad, "; ".join(bad[:6]))

# ── V6 the per-contract writers ──────────────────────────────────────────────────────────────────────────────────
try:
    from types import SimpleNamespace as NS
    import data.candle_feed as CF
    store = CF.FeedStore(os.path.join(_tmp, "v6", "feed_store.db"))
    feed = CF.CandleFeed.__new__(CF.CandleFeed)
    feed.store = store
    feed.buffer = {}
    for _b in ("_quotes_buf", "_greeks_buf"):
        setattr(feed, _b, {})
    for _b in ("_greeks_series_buf", "_quote_series_buf", "_prints_buf", "_trade_buf", "_summary_buf",
               "_underlying_buf", "_theo_buf"):
        setattr(feed, _b, [])
    _real_time = CF._time.time
    CF._time.time = lambda: 1795000000.0                # the same second for every event
    try:
        s1, s2 = ".QQQ261127C600", ".QQQ261127C601"
        for s, bid in ((s1, 1.10), (s2, 0.80)):
            feed._on_quote(NS(event_symbol=s, bid_price=bid, ask_price=bid + 0.02, event_time=None, sequence=1,
                              time_nano_part=0, bid_time=None, bid_exchange_code="Q", ask_time=None,
                              ask_exchange_code="Q", bid_size=10, ask_size=12))
            feed._on_greeks(NS(event_symbol=s, delta=0.5 - bid / 10, gamma=0.1, theta=-0.2, vega=0.05,
                               volatility=0.2, event_time=None, event_flags=0, index=None, time=None, sequence=1,
                               price=bid, rho=0.01))
        feed._flush()
        feed._on_quote(NS(event_symbol=s1, bid_price=1.30, ask_price=1.32, sequence=2))
        feed._flush()
    finally:
        CF._time.time = _real_time
    c = sqlite3.connect(store.path)
    marks = dict(c.execute("SELECT streamer_symbol, bid FROM chain_marks").fetchall())
    nq = c.execute("SELECT COUNT(DISTINCT streamer_symbol) FROM quote_series WHERE ts_epoch=1795000000.0").fetchone()[0]
    ng = c.execute("SELECT COUNT(DISTINCT streamer_symbol) FROM greeks_series WHERE ts_epoch=1795000000.0").fetchone()[0]
    c.close()
    ok6 = marks == {s1: 1.30, s2: 0.80} and nq == 2 and ng == 2
    d6 = "chain_marks %s, quote_series %d, greeks_series %d" % (marks, nq, ng)
except Exception as exc:                                        # noqa: BLE001
    ok6, d6 = False, "%s: %s" % (type(exc).__name__, exc)
check("V6 two strikes in the same second are two rows in chain_marks / quote_series / greeks_series; a strike's next "
      "quote overwrites only its own mark", ok6, d6)

# ── V7 the live setups' names ────────────────────────────────────────────────────────────────────────────────────
try:
    import utils.box_flags as BF
    from strategy.park import Park
    from strategy.runaway_continuation import RunawayContinuationStrategy as RunawayContinuation
    from strategy.fade import Fade                              # r246: booked whole at settlement, never open
    opens = {Park.name, RunawayContinuation.name}
    names = opens | {Fade.name}
    schema_setups = {row.setup for row in BF.SCHEMA.values()}
    eng = XEM.ExitEngine.__new__(XEM.ExitEngine)
    calls = []
    for meth in ("_evaluate_park", "_evaluate_orb", "_evaluate_sweep", "_evaluate_ogap", "_evaluate_adopted",
                 "_evaluate_condor_leg", "_evaluate_tent"):
        setattr(eng, meth, (lambda m: (lambda *a, **k: calls.append(m) or XEM.ExitDecision()))(meth))
    eng._seed_trail_from_record = lambda rec: None
    routed = {}
    for nm in sorted(opens):
        calls.clear()
        rec = dict(_rec, strategy=nm, trade_id="route_" + nm)
        eng._evaluate_route(rec, 1.0)
        routed[nm] = list(calls)
    _src = open(os.path.join(ROOT, "strategy", "runaway_continuation.py"), encoding="utf-8").read()
    exempt = tuple(getattr(_cfg, "_DECAY_EXEMPT_DEFAULT", ()) or ())
    ok7 = (schema_setups <= names and "strategy_name=self.name" in _src
           and routed.get("PARK") == ["_evaluate_park"] and routed.get("RunawayContinuation") == ["_evaluate_orb"]
           and opens <= set(exempt) and Fade.name == "FADE")
    d7 = "schema %s, names %s, routed %s, decay-exempt default %s" % (sorted(schema_setups), sorted(names), routed,
                                                                     exempt)
except Exception as exc:                                        # noqa: BLE001
    ok7, d7 = False, "%s: %s" % (type(exc).__name__, exc)
check("V7 the live setups' names are one vocabulary: box_flags SCHEMA setups = the strategy classes' names, each "
      "routes to its own exit evaluator, both decay-exempt by default", ok7, d7)

# ── V8 / V9 / V10 r199 (GATE.12): the reports name and group every engine exit apart ─────────────────────────────
_fam = lambda st: "hard_close" if st.startswith("hard_close") else st          # noqa: E731  the one shared family
_by_stem = {}
for _f, _l, a, b in templates:
    _by_stem.setdefault(_fam(_stem(a)), set()).update({a, b})
_ab = {st: {abbr_reason(x) for x in xs} for st, xs in _by_stem.items()}
_clash = {}
for st, ab in _ab.items():
    for x in ab:
        _clash.setdefault(x, set()).add(st)
bad8 = (["%s -> %s" % (st, sorted(ab)) for st, ab in _ab.items() if len(ab) != 1 or any(len(x) > 8 for x in ab)]
        + ["%r shared by %s" % (x, sorted(sts)) for x, sts in _clash.items() if len(sts) > 1])
check("V8 query.abbr_reason names every engine exit stem apart (<= 8 characters; only hard_close_* share)",
      len(_ab) >= 15 and not bad8, "; ".join(bad8[:6]))
_nk = {st: {norm_reason(x) for x in xs} for st, xs in _by_stem.items()}
_nclash = {}
for st, ks in _nk.items():
    for k in ks:
        _nclash.setdefault(k, set()).add(st)
_whole = [(a, norm_reason(a)) for _f, _l, a, _b in templates if not a.startswith("hard_close")
          and norm_reason(a) != a.split(" pnl=")[0].partition(": ")[0].rstrip(":")]
bad9 = (["%s -> %s" % (st, sorted(ks)) for st, ks in _nk.items() if len(ks) != 1]
        + ["%r -> %r (cut)" % (a[:40], k) for a, k in _whole]
        + ["%r shared by %s" % (k, sorted(sts)) for k, sts in _nclash.items() if len(sts) > 1])
check("V9 trade_report.norm_reason keeps every engine stem whole and distinct (park_close_15:45_ET is not park_close_15)",
      len(_nk) >= 15 and not bad9, "; ".join(bad9[:6]))
try:
    import io
    import contextlib
    import r_ledger as RL
    import excursions as EX
    _rows6 = [dict(strategy="RunawayContinuation", option_side="call", pnl_usd=-100.0 - 7 * i, symbol="QQQ",
                   exit_reason="hard_stop_25%% pnl=-%.1f%%" % (25.0 + 1.3 * i)) for i in range(6)]
    _buf = io.StringIO()
    with contextlib.redirect_stdout(_buf):
        RL.render(_rows6)
    _out = _buf.getvalue().split("BY EXIT REASON", 1)[-1]
    _lines = [ln for ln in _out.splitlines() if ln.strip().startswith("hard_stop")]
    _ek = {EX.key_of(r, "exit") for r in _rows6}
    _xk = [(a[:30], EX.key_of({"exit_reason": a}, "exit"), norm_reason(a)[:38]) for _f, _l, a, _b in templates]
    ok10 = (len(_lines) == 1 and _lines[0].split()[1] == "6" and _ek == {"hard_stop_25%"}
            and all(k == n for _a, k, n in _xk))
    d10 = "exit lines %s; excursions keys %s; mismatches %s" % (_lines, sorted(_ek), [x for x in _xk if x[1] != x[2]][:3])
except Exception as exc:                                        # noqa: BLE001
    ok10, d10 = False, "%s: %s" % (type(exc).__name__, exc)
check("V10 r_ledger BY EXIT REASON and excursions key_of(by='exit') group on norm_reason (six hard_stop rows = one row, n=6)",
      ok10, d10)

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
