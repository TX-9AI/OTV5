#!/usr/bin/env python3
"""
tests/check_dead_paths.py  v5.2
v5.2  2026-12-14  OTV5 r199 (GATE.12; REC-20261127-5) — DEAD_KEYS is empty: tcs_breach leaves exit_engine._FLOOR_REASONS,
      so D7 now holds that EVERY key is one the exit code emits. The check and its threshold are unchanged.
v5.1  2026-12-11  OTV5 r190 (STRUCTURE.1) — D7 also reads execution/runaway_structure.py, where the Runaway's structure exit
      labels are built (exit_label returns "runaway_structure_fvg5 / _orb5 / _ratchet / _swing5: ..."; exit_engine
      emits them through a variable). The check, its threshold and DEAD_KEYS are unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. EVERY DECLARED ENTRY AND EXIT PATH OF A LIVE SETUP RESOLVES AND RUNS. The OTVpro
      gauntlet (~/reviews/otvpro/GAUNTLET.md, class D1 gx_dead_path_executes, 2026-11-27) found the class's worst incidents
      without a live gate here: OTV4 r46 (EVERY intraday exit was dead code for seven revisions behind a green board: the
      engine had no evaluate), OTV4 r94 (every RTH tick died with TypeError on all 15 boxes), OTV4 r57 (the fleet traded
      nothing all session), OTV4 r135 (a strategy absent for a whole session with no failure line while every test
      passed). OTV5's dispatch is built so that such a failure is SILENT: main._safe_strategy catches every raise of a
      strategy's call, logs it and returns None, exactly as a decline - so a renamed generate_signal or a keyword the
      method no longer takes is a setup that never fires, every tick, with every other gate green. Tests only.

  D1  every main._safe_strategy dispatch site resolves: the object its lambda calls is a module attribute of main, the
      method exists and is callable, and the lambda's keyword arguments BIND to the method's signature (a TypeError
      there is swallowed by _safe_strategy as a decline); at least the five dispatch sites of r162 exist
  D2  every setup the plan roster makes ACTIVE under default switches and default box flags (strategy/plan_state.TABLE,
      HOUR plans; r160 pin: the real deploy/box_flags file is never read) has a _safe_strategy dispatch site in main AND
      its own `strategy == "<name>"` route in ExitEngine._evaluate_route (an active setup without one falls through to
      the sweep defaults, AUDIT F10's mechanism)
  D3  each of those setups, driven through the REAL ExitEngine.evaluate on a fixture record with the clock pinned
      (Tue 2026-11-24 11:30 ET), reaches its own evaluator, never the sweep fallback, and returns an ExitDecision that
      holds; at 15:50 ET the same record EXITS (the day's close is reachable through evaluate for every live setup)
  D4  every `self.<attr>` read inside ExitEngine, PositionManager, EntryEngine and TradeLogger resolves to an attribute of
      the class (a method, a class attribute, or one the class assigns or setattr's; a getattr / hasattr guard is not a
      read and defines nothing):
      the r46 / F0 shape (evaluate bound to nothing) and the counterfactual `.conn` shape (r66: an attribute TradeLogger
      never had) are red here
  D5  every main.py `state.<attr>` read (a getattr / hasattr guard is not a read) resolves to a BotState attribute set
      in BotState itself, or one main assigns on state (state.X = / setattr) somewhere
  D6  every call of `.evaluate(` on the exit engine (position_manager, strategy/management) binds to
      ExitEngine.evaluate's signature
  D7  every key of ExitEngine._FLOOR_REASONS names a reason the exit code can emit (an exit_reason literal, a returned
      reason string, or an assigned reason): a key nothing emits is a dead pricing rule, and a renamed reason silently
      walks instead of posting as a stop. DEAD_KEYS below lists the one key dead at r167 (tcs_breach: the TCS is
      retired; strategy/management.py:545 records that "breach: ..." never matched it); a DEAD_KEYS entry that becomes
      live again is red too (the list must stay true)

Run:  OT_INSTRUMENT=QQQ python3 tests/check_dead_paths.py
"""
import ast
import datetime as _dt
import inspect
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_dead_paths_")
for _k, _v in (("OT_TRADES_DB", "trades.db"), ("OT_DERIVED_DB", "derived_store.db"), ("OT_FEED_DB", "feed_store.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_WAREHOUSE_STATE", "ws"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
os.environ["OT_PAPER_TRADING"] = "1"
for _k in ("OT_GEX_BUTTERFLY", "OT_PARK", "OT_RUNAWAY", "OT_BREAKOUT", "OT_HUNT"):
    os.environ.pop(_k, None)
from utils import box_flags as _BF  # noqa: E402  r160 (BOXF.5): DEFAULT box flags, never this box's real file
_BF._EFFECTIVE["flags"] = _BF.load(os.environ.get("OT_INSTRUMENT", "QQQ"), path=os.path.join(tempfile.mkdtemp(), "NO_FLAGS"))

FAILED, RAN = [], []

# r167: dead at HEAD, recorded (GATE.11 finding) - the TCS is retired and its breach reason reads "breach: ..."
# r199 (GATE.12): tcs_breach is removed from _FLOOR_REASONS, so no key is dead; D7 holds every key live from here.
DEAD_KEYS: dict = {}


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name.split()[0])
    if not ok:
        FAILED.append(name.split()[0])


def _src(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


def _tree(rel):
    return ast.parse(_src(rel))


def _class(tree, name):
    return next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == name), None)


def _binds(fn, n_pos, kws):
    """'' if a call with n_pos positionals and these keyword names binds to fn, else the TypeError text."""
    try:
        inspect.signature(fn).bind(*([None] * n_pos), **{k: None for k in kws})
        return ""
    except TypeError as exc:
        return str(exc)


def _strings(node):
    """Every string a node can evaluate to, with an f-string's / %-format's holes as NUL."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node.value
    elif isinstance(node, ast.JoinedStr):
        yield "".join(v.value if isinstance(v, ast.Constant) else "\x00" for v in node.values)
    else:
        for c in ast.iter_child_nodes(node):
            yield from _strings(c)


def main():
    try:
        import main as M
        import execution.exit_engine as XE
        import utils.time_utils as TU
        from strategy import plan_state as PS
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — the bot's imports cannot load ({type(exc).__name__}: {exc}); run under the venv")
        return 2

    mtree = _tree("main.py")

    # ── D1 the dispatch sites resolve and bind ──────────────────────────────────────────────────────────────────
    sites, bad = {}, []
    for n in ast.walk(mtree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_safe_strategy"
                and len(n.args) >= 2 and isinstance(n.args[0], ast.Constant)):
            continue
        name, lam = n.args[0].value, n.args[1]
        body = lam.body if isinstance(lam, ast.Lambda) else None
        if not (isinstance(body, ast.Call) and isinstance(body.func, ast.Attribute)
                and isinstance(body.func.value, ast.Name)):
            bad.append(f"{name}@{n.lineno}: the lambda is not obj.method(...)")
            continue
        obj, meth = body.func.value.id, body.func.attr
        sites[name] = (obj, meth, n.lineno)
        target = getattr(M, obj, None)
        fn = getattr(target, meth, None) if target is not None else None
        if target is None:
            bad.append(f"{name}@{n.lineno}: main.{obj} does not exist")
        elif not callable(fn):
            bad.append(f"{name}@{n.lineno}: {obj}.{meth} does not exist")
        else:
            err = _binds(fn, len(body.args), [k.arg for k in body.keywords if k.arg])
            if err:
                bad.append(f"{name}@{n.lineno}: {obj}.{meth}(...) does not bind: {err}")
    check("D1 every _safe_strategy dispatch site resolves and its keywords bind (>= 5 sites)",
          not bad and len(sites) >= 5, f"{bad}; sites={sorted(sites)}")

    # ── D2 every ACTIVE setup has a dispatch site and an exit route ─────────────────────────────────────────────
    active = [nm for nm, row in PS.TABLE.items()
              if row[2] == PS.HOUR and PS.state(nm) == PS.ACTIVE]
    xtree = _tree("execution/exit_engine.py")
    route = next((f for f in ast.walk(_class(xtree, "ExitEngine"))
                  if isinstance(f, ast.FunctionDef) and f.name == "_evaluate_route"), None)
    routed = set()
    for n in ast.walk(route) if route is not None else ():
        if (isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and n.left.id == "strategy"
                and len(n.ops) == 1 and isinstance(n.ops[0], ast.Eq) and isinstance(n.comparators[0], ast.Constant)):
            routed.add(n.comparators[0].value)
    miss = [f"{a}: no dispatch site" for a in active if a not in sites] + \
           [f"{a}: no exit route" for a in active if a not in routed]
    check("D2 every default-ACTIVE setup has a dispatch site in main and its own exit route",
          len(active) >= 2 and not miss, f"active={active}; {miss}")

    # ── D3 the real evaluate reaches each live setup's evaluator; the close is reachable ─────────────────────────
    ET = TU.ET
    real_tu, real_xe = TU.datetime, XE.datetime

    def frozen(h, m):
        class _F(_dt.datetime):
            @classmethod
            def now(cls, tz=None):
                t = _dt.datetime(2026, 11, 24, h, m, tzinfo=ET)
                return t.astimezone(tz) if tz else t.replace(tzinfo=None)
        return _F

    out = {}
    try:
        for (h, m) in ((11, 30), (15, 50)):
            TU.datetime = XE.datetime = frozen(h, m)
            eng = XE.ExitEngine(paper_trading=True)
            hit = []
            for meth in [x for x in dir(XE.ExitEngine) if x.startswith("_evaluate_") and x != "_evaluate_route"]:
                real = getattr(eng, meth)
                setattr(eng, meth, (lambda r, nm: (lambda *a, **k: (hit.append(nm), r(*a, **k))[1]))(real, meth))
            for strat in active:
                rec = {"trade_id": f"d3-{strat}", "strategy": strat, "setup_type": "d3", "symbol": "QQQ",
                       "direction": "long", "option_side": "call", "entry_premium": 1.00, "contracts": 1,
                       "status": "open", "stop_premium": 0.75, "target_premium": 2.00, "trail_activation": 1.50,
                       "underlying_stop": 0.0, "underlying_entry": 600.0, "expiry": "2026-11-24",
                       "entry_time": "2026-11-24T16:00:00+00:00", "option_symbol": "QQQ   261124C00600000"}
                hit.clear()
                try:
                    d = eng.evaluate(rec, 1.05)
                    out[(strat, h)] = (list(hit), d)
                except Exception as exc:                        # noqa: BLE001
                    out[(strat, h)] = (list(hit), exc)
    finally:
        TU.datetime, XE.datetime = real_tu, real_xe
    bad = []
    for strat in active:
        hit, d = out.get((strat, 11), ([], None))
        if not isinstance(d, XE.ExitDecision):
            bad.append(f"{strat} 11:30 raised/returned {d!r}")
        elif "_evaluate_sweep" in hit or not hit:
            bad.append(f"{strat} 11:30 reached {hit} (the sweep fallback or nothing)")
        elif d.should_exit:
            bad.append(f"{strat} 11:30 exits at +5% ({d.exit_reason})")
        hit2, d2 = out.get((strat, 15), ([], None))
        if not (isinstance(d2, XE.ExitDecision) and d2.should_exit):
            bad.append(f"{strat} 15:50 does not exit ({d2!r})")
    check("D3 each live setup's record reaches its own evaluator via evaluate (11:30 holds, 15:50 exits)",
          bool(active) and not bad, "; ".join(bad) + f" | {[(k, v[0], getattr(v[1], 'exit_reason', v[1])) for k, v in out.items()]}")

    # ── D4 self.<attr> reads resolve on the core classes ────────────────────────────────────────────────────────
    import importlib
    targets = (("execution/exit_engine.py", "execution.exit_engine", "ExitEngine"),
               ("execution/position_manager.py", "execution.position_manager", "PositionManager"),
               ("execution/entry_engine.py", "execution.entry_engine", "EntryEngine"),
               ("database/trade_logger.py", "database.trade_logger", "TradeLogger"))
    bad, total = [], 0
    for rel, mod, cname in targets:
        cls_node = _class(_tree(rel), cname)
        if cls_node is None:
            bad.append(f"{cname}: class not found in {rel}")
            continue
        known, reads = set(), {}
        for n in ast.walk(cls_node):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in ("self", "cls"):
                if isinstance(n.ctx, (ast.Store, ast.Del)):
                    known.add(n.attr)
                else:
                    reads.setdefault(n.attr, n.lineno)
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id == "setattr" and len(n.args) >= 2
                    and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)):
                known.add(n.args[1].value)          # a getattr / hasattr guard is not a definition: it is not a read either
        K = getattr(importlib.import_module(mod), cname)
        total += len(reads)
        for a, ln in sorted(reads.items()):
            if a not in known and not hasattr(K, a):
                bad.append(f"{cname}.{a} ({rel}:{ln})")
    check("D4 every self.<attr> read in ExitEngine / PositionManager / EntryEngine / TradeLogger resolves",
          not bad and total > 50, f"unresolved: {bad[:10]} (reads {total})")

    # ── D5 state.<attr> reads in main resolve on BotState ───────────────────────────────────────────────────────
    bs = _class(mtree, "BotState")
    own = {n.attr for n in ast.walk(bs) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
           and n.value.id == "self" and isinstance(n.ctx, ast.Store)} | \
          {n.name for n in bs.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    elsewhere, reads = set(), {}
    for n in ast.walk(mtree):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "state":
            if isinstance(n.ctx, ast.Store):
                elsewhere.add(n.attr)
            else:
                reads.setdefault(n.attr, n.lineno)
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "setattr"
                and len(n.args) >= 2 and isinstance(n.args[0], ast.Name) and n.args[0].id == "state"
                and isinstance(n.args[1], ast.Constant)):
            elsewhere.add(n.args[1].value)
    bad = [f"state.{a} (main.py:{ln})" for a, ln in sorted(reads.items()) if a not in own | elsewhere]
    check("D5 every main.py state.<attr> read is a BotState attribute (or assigned on state)",
          not bad and reads, f"unresolved: {bad}")

    # ── D6 every exit-engine evaluate call binds ────────────────────────────────────────────────────────────────
    calls, bad = 0, []
    for rel in ("execution/position_manager.py", "strategy/management.py"):
        for n in ast.walk(_tree(rel)):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "evaluate"
                    and isinstance(n.func.value, ast.Name) and "exit" in n.func.value.id.lower()):
                calls += 1
                ev = getattr(XE.ExitEngine, "evaluate", None)
                err = (_binds(ev, 1 + len(n.args), [k.arg for k in n.keywords if k.arg]) if callable(ev)
                       else "ExitEngine has no evaluate")
                if err:
                    bad.append(f"{rel}:{n.lineno}: {err}")
    check("D6 every exit_engine.evaluate(...) call (position_manager, management) binds to its signature",
          calls >= 2 and not bad, f"calls={calls}; {bad}")

    # ── D7 every floor key names a reason the exit code emits ──────────────────────────────────────────────────
    emitted = []
    for rel in ("execution/exit_engine.py", "execution/position_manager.py", "strategy/management.py",
                "execution/runaway_structure.py"):                      # r190: the structure exit labels
        for n in ast.walk(_tree(rel)):
            if isinstance(n, ast.keyword) and n.arg == "exit_reason":
                emitted += list(_strings(n.value))
            elif isinstance(n, ast.Return) and n.value is not None:
                emitted += list(_strings(n.value))
            elif isinstance(n, ast.Assign) and any(
                    (isinstance(t, ast.Attribute) and t.attr == "exit_reason")
                    or (isinstance(t, ast.Name) and t.id in ("reason", "exit_reason", "_who")) for t in n.targets):
                emitted += list(_strings(n.value))
    keys = tuple(XE.ExitEngine._FLOOR_REASONS)

    def live(k):
        return any(k in s for s in emitted)
    dead = [k for k in keys if not live(k) and k not in DEAD_KEYS]
    revived = [k for k in DEAD_KEYS if k in keys and live(k)]
    check("D7 every _FLOOR_REASONS key is a reason the exit code emits (DEAD_KEYS still dead)",
          len(keys) >= 8 and not dead and not revived, f"dead: {dead}; DEAD_KEYS now live: {revived}")

    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
