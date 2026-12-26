#!/usr/bin/env python3
"""
tests/check_column_writers.py  v5.11
v5.11 2026-12-26  OTV5 r224 (CND.2) — lower_strike / lower_symbol move from WRITERS (condor_roll._execute_tent, off) to HISTORY:
      r224 deletes the uncalled tent builder, their only writer; the columns are kept (no column is ever dropped), old rows
      carry them, query.py decodes lower_strike and the exit / reconcile paths still read lower_symbol on any old tent row.
      W5 now also pins that condor_roll writes neither. W1 / W2 unchanged otherwise.
v5.10 2026-12-12  OTV5 r192 (REC.3) — exit_fill_ids joins WRITERS: TradeLogger.set_exit_fill_ids (called from PositionManager._execute_exit with FillResult.fill_ids).
v5.9  2026-11-30  OTV5 r168 (FILL.5) — the thirteen entry-timing / broker-id columns join WRITERS: entry_fire_ts .. entry_order_events by EntryEngine._timing_columns (the values _book_fill puts in the entry record), exit_order_id by TradeLogger.set_exit_order_id (called from PositionManager._execute_exit).
v5.8  2026-11-26  OTV5 r166 (PARK.6) — park_stop_level joins WRITERS: EntryEngine._book_fill writes it (PARK's X1 underlying stop level from the signal, index only; no key otherwise).
v5.7  2026-11-22  OTV5 r151 (CAP.11) — after_cap joins WRITERS: EntryEngine._book_fill writes it (1 on a paper entry opened while the record-only cap stands tripped; no key otherwise).
v5.6  2026-11-20  OTV5 r135 (GUARD.1) — the entry record is built in EntryEngine._book_fill (enter() books through it, and so
      does order_guard's resolution of a suspect entry order); the entry columns' named writer moves with it, and W5 reads
      enter and _book_fill together. No column changes.
v5.5  2026-11-14  OTV5 r111 (AM.1) — the executable-price basis joins WRITERS: entry_exec_premium and would_fill_live (TradeLogger._write_exec_entry, called by set_entry_contract), exit_exec_premium and pnl_exec_usd (TradeLogger._write_exec_exit, called by set_exit_contract).
v5.4  2026-11-11  OTV5 r107 (RETIRE.5 follow-up) — the generic fly entry is removed: lower_strike / lower_symbol are written by the
      tent (condor_roll._execute_tent, off), is_butterfly by _execute_condor_leg (0, off), and six fly-only columns become
      HISTORY (kept, written by nothing, decoded by query.py). W1 counts them; new W5 pins it.
v5.3  2026-11-08  OTV5 r88 (RETIRE.3) — W3 / W4 (the shadow store) go with the TCS shadow: execution/shadow_book.py is deleted. W1 / W2 unchanged.
v5.2  2026-10-30  OTV5 r57 (TCS.LOG1) — W3 / W4: THE SHADOW STORE (shadow_trades.db, execution/shadow_book.py) has every trades
      column (the same TradeLogger code builds it, so WRITERS covers them - a shadow row is written by the same writers
      through ShadowTradeLogger) plus shadow / shadow_box_paper / shadow_plan_state, each written by
      ShadowBook.open_entry. W3: a fresh shadow store's columns are exactly WRITERS + SHADOW_WRITERS; W4: each shadow
      writer exists and names its column.
v5.1  2026-10-26  OTV5 r34 (SCHEMA.2) — is_liquidity_hunt joins WRITERS (EntryEngine.enter): it is now a column.
v5.0  2026-10-25  OTV5 r15 (SCHEMA.1) — new. EVERY trades COLUMN HAS A NAMED, DEDICATED WRITER. The operator, 2026-10-25,
      approving r15 (no column is ever dropped at boot): "make sure every column has a dedicated writer". A read-only
      audit of r14 found a production write site for all 102 columns (tape_band's value is produced by
      analysis/tape_at_level.measure and reached log_entry, where it was dropped for want of the column). WRITERS below
      names, for each column, the function that puts its value into the row. 17 columns are written only on the
      credit / condor paths, which are OFF by default (OT_ORCS, OT_SWEEP_CS, OT_TCS_ACTIVE); they are marked "off".
      BORN RED on r14 at W1 (tape_band is not a column there).

  W1  the store's columns (a fresh TradeLogger: the CREATE + every migration add) and WRITERS name EXACTLY the same set:
      a new column with no writer, or a writer for a column that does not exist, is red.
  W2  every named writer exists (file, then function or Class.method, by AST) and its own source names the column.
  W3  the shadow store's columns = WRITERS + SHADOW_WRITERS (r57)
  W4  every shadow writer exists and names its column (r57)
"""
import ast
import os
import re
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_tmp = tempfile.mkdtemp(prefix="check_column_writers_")
os.environ["OT_TRADES_DB"] = os.path.join(_tmp, "unused.db")

FAILED, RAN = [], []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


EE, TL, MAIN = "execution/entry_engine.py", "database/trade_logger.py", "main.py"
XE, CR = "execution/exit_engine.py", "strategy/condor_roll.py"
_ENTER = (EE, "EntryEngine._book_fill")                   # r135: enter() books through it
_RKW = (EE, "EntryEngine._record_kwargs")
_ETIM = (EE, "EntryEngine._timing_columns")             # r168 FILL.5: the record _book_fill builds takes them
_TAPE = ("analysis/tape_at_level.py", "measure")
_EXIT = (TL, "TradeLogger.log_exit")
_PREM = (TL, "TradeLogger.update_current_premium")
_ECON = (TL, "TradeLogger.set_entry_contract")
_XCON = (TL, "TradeLogger.set_exit_contract")
_XLAT = (TL, "TradeLogger.set_exit_latency")
_LOG = (TL, "TradeLogger.log_entry")
_XEN = (TL, "TradeLogger._write_exec_entry")         # r111 (AM.1), from set_entry_contract
_XEX = (TL, "TradeLogger._write_exec_exit")          # r111 (AM.1), from set_exit_contract
_LEG = (MAIN, "_execute_condor_leg")                # off: no live credit entry (r88: the TCS removed)
_ROLL = (CR, "_execute_roll")                       # off: needs condor legs
_SUPP = (XE, "ExitEngine._sync_stop_suppression")   # off: needs condor legs

WRITERS = {
    "trade_id": _ENTER, "symbol": _RKW, "option_symbol": _RKW, "strategy": _RKW, "setup_type": _RKW,
    "direction": _RKW, "underlying_entry": _RKW, "underlying_stop": _RKW, "underlying_target": _RKW,
    "vix_at_entry": _RKW, "is_fed_day": _RKW,
    "setup_grade": _ENTER, "setup_score": _ENTER, "option_side": _ENTER, "is_butterfly": _LEG, "is_liquidity_hunt": _ENTER, "strike": _ENTER,
    "expiry": _ENTER, "contracts": _ENTER, "entry_premium": _ENTER, "total_cost": _ENTER, "max_loss": _ENTER,
    "stop_premium": _ENTER, "trail_activation": _ENTER, "target_premium": _ENTER, "adx_at_entry": _ENTER,
    "flat_angle_deg": _ENTER, "swept_level_name": _ENTER, "level_strength": _ENTER, "order_id": _ENTER,
    "paper_trade": _ENTER, "relaxed_entry": _ENTER, "notes": _ENTER, "orb_range_high": _ENTER,
    "orb_range_low": _ENTER, "stop_width_pct": _ENTER, "planned_r": _ENTER,
    "tape_vol_at_level": _TAPE, "tape_prints_at_level": _TAPE, "tape_band": _TAPE, "tape_buy_frac_at_level": _TAPE,
    "entry_time": _LOG, "status": _LOG, "lineage": _LOG,
    "exit_premium": _EXIT, "pnl_usd": _EXIT, "pnl_pct": _EXIT, "exit_reason": _EXIT, "exit_time": _EXIT,
    "mfe_premium": _EXIT, "mfe_bars": _EXIT, "mae_premium": _EXIT, "mae_bars": _EXIT,
    "current_premium": _PREM, "max_premium_seen": _PREM, "min_premium_seen": _PREM,
    "max_premium_seen_at": _PREM, "min_premium_seen_at": _PREM,
    "trail_stop": (TL, "TradeLogger.update_trail_stop"),
    "entry_snapshot": (TL, "TradeLogger.set_entry_snapshot"),
    "entry_delta": _ECON, "entry_gamma": _ECON, "entry_theta": _ECON, "entry_iv": _ECON, "entry_bid": _ECON,
    "entry_ask": _ECON, "chain_iv_rank": _ECON,
    "exit_bid": _XCON, "exit_ask": _XCON, "exit_iv": _XCON,
    "entry_exec_premium": _XEN, "would_fill_live": _XEN, "exit_exec_premium": _XEX, "pnl_exec_usd": _XEX,   # r111
    "after_cap": _ENTER,                                                                                # r151 (CAP.11)
    "park_stop_level": _ENTER,                                                                          # r166 (PARK.6)
    # r168 FILL.5: the entry's timing and broker ids (record only), and the confirmed live close's order id
    "entry_fire_ts": _ETIM, "entry_submit_ts": _ETIM, "entry_fill_ts": _ETIM, "entry_latency_ms": _ETIM,
    "entry_submit_latency_ms": _ETIM, "entry_ladder_steps": _ETIM, "entry_mark_at_fire": _ETIM,
    "entry_bid_at_fire": _ETIM, "entry_ask_at_fire": _ETIM, "entry_slippage": _ETIM, "entry_fill_ids": _ETIM,
    "entry_order_events": _ETIM, "exit_order_id": (TL, "TradeLogger.set_exit_order_id"),
    "exit_fill_ids": (TL, "TradeLogger.set_exit_fill_ids"),                                              # r192 (REC.3)
    "exit_submit_ts": _XLAT, "exit_fill_ts": _XLAT, "exit_latency_ms": _XLAT, "exit_ladder_steps": _XLAT,
    "exit_escalated": _XLAT, "exit_mark_at_trigger": _XLAT,
    "live_exit_state": (XE, "ExitEngine._exit_state_save"),
    "is_short_position": ("execution/broker_reconcile.py", "_adopt_record"),
    # ── off by default: the credit / condor paths ──
    "pool_price": _LEG, "short_strike": _LEG, "long_strike": _LEG, "spread_width": _LEG, "credit_received": _LEG,
    "is_condor_leg": _LEG, "condor_leg_num": _LEG, "condor_trigger_source": _LEG, "is_broken_wing": _LEG,
    "short_symbol": _LEG, "long_symbol": _LEG, "gap_pct": _LEG,
    "final_form_basis": _ROLL, "final_form_group": _ROLL, "cumulative_credit": _ROLL,
    "stop_suppressed_ts": _SUPP, "stop_suppressed_by": _SUPP,
}

# r107 (RETIRE.5 follow-up) — HISTORY COLUMNS. The generic butterfly entry (EntryEngine.enter's fly block) is removed, so
# these columns have no writer any more. They are KEPT (no column is ever dropped): old fly rows carry them and query.py
# decodes them. W1 counts them as columns; W5 pins that nothing writes them and that the decoder still reads them.
HISTORY = ("center_strike", "upper_strike", "center_symbol", "upper_symbol", "net_debit", "max_profit",
           "lower_strike", "lower_symbol")       # r224 (CND.2): the tent builder, their last writer, is deleted

from database import trade_logger as tl                         # noqa: E402

db = os.path.join(_tmp, "fresh.db")
tl.TradeLogger(db)
c = sqlite3.connect(db)
cols = {r[1] for r in c.execute("PRAGMA table_info(trades)")}
c.close()
check("W1 every column has a named writer, and every named writer's column exists",
      cols == set(WRITERS) | set(HISTORY) and not set(WRITERS) & set(HISTORY),
      "no writer: %s; no column: %s" % (sorted(cols - set(WRITERS) - set(HISTORY)),
                                        sorted((set(WRITERS) | set(HISTORY)) - cols)))

_src_cache = {}


def _func_src(path, qual):
    if path not in _src_cache:
        txt = open(os.path.join(ROOT, path), encoding="utf-8").read()
        _src_cache[path] = (txt, ast.parse(txt))
    txt, tree = _src_cache[path]
    parts = qual.split(".")
    nodes = tree.body
    node = None
    for p in parts:
        node = next((n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     and n.name == p), None)
        if node is None:
            return None
        nodes = node.body
    return ast.get_source_segment(txt, node)


bad = []
for col, (path, qual) in sorted(WRITERS.items()):
    src = _func_src(path, qual)
    if src is None:
        bad.append("%s: %s:%s not found" % (col, path, qual))
    elif not re.search(r"\b%s\b" % re.escape(col), src):
        bad.append("%s: not named in %s:%s" % (col, path, qual))
check("W2 every named writer exists and its own source names its column", not bad, "; ".join(bad[:8]))

# r88 (RETIRE.3): W3 / W4 (the shadow store, execution/shadow_book.py) go with the TCS shadow.

_ee_enter = (_func_src(EE, "EntryEngine.enter") or "") + (_func_src(EE, "EntryEngine._book_fill") or "")
_q = open(os.path.join(ROOT, "query.py"), encoding="utf-8").read()
_cr_src = open(os.path.join(ROOT, "strategy", "condor_roll.py"), encoding="utf-8").read()     # r224
_w5 = [c for c in HISTORY if re.search(r"\b%s\b" % c, _ee_enter) or re.search(r"\b%s\s*=" % c, _cr_src)]
check("W5 the history columns (the removed fly's) are written by nothing and still decoded by query.py (r107)",
      not _w5 and all(c in _q for c in ("center_strike", "upper_strike", "lower_strike")), "still written: %s" % _w5)

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
