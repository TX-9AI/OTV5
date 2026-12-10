#!/usr/bin/env python3
"""
tests/check_column_readers.py  v5.2
v5.2  2026-12-10  OTV5 r184 (LEAD.1) — C6 follows the post-fill block into main._post_entry_fill (shared with a resting
      one-shot fill): enter() is followed by _post_entry_fill, which calls _capture_fire_snapshot.
v5.1  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. WHAT A WRITER PUTS IN A STORE IS READ BACK, AND WHAT A READER NEEDS IS WRITTEN.
      tests/check_column_writers.py (r15) pins the writer side of `trades`: every column has a named writer. Nothing
      pinned the other half, the OTVpro gauntlet's class R4 gx_every_column_written (~/reviews/otvpro/GAUNTLET.md,
      2026-11-27): OTV4 r144 (863 plans across 15 boxes had ZERO trade_ids - the join was built and never connected, so
      "did TAKE plans make money" was unanswerable), OTV4 r38 (MFE/MAE were not recorded; max_profit was nearly read as
      MFE), OTV4 r499 (tape_band never stored), OTV4 r340 (exit_replay could not replay single-leg rows: the row lacked
      what the reader needed), TEST r210 (fill_price 0 on 16 of 16 filled rows). Every case below drives the REAL
      writers into SCRATCH stores (OT_TRADES_DB / OT_DERIVED_DB under a temp dir) and reads back through the REAL readers.
      Tests only.

  C1  every table this tree CREATEs outside tests/ has a production WRITER and a production READER (tests/gen_write_map's
      own scan; tests/ and the retention purge's DELETE are not readers; s3_push is, it exports to the warehouse): a
      table nothing writes is an orphan, one nothing reads is a store nobody can use
  C2  a RunawayContinuation paper trade through the REAL PositionManager._manage_one and the REAL TradeLogger (marks
      1.50, 0.95, 2.45 against a 2.00 target): the closed row carries status closed, exit_premium 2.45, exit_reason,
      exit_time, pnl_usd +1,450 and pnl_pct, AND its excursion - mfe_premium >= 2.45, mae_premium 0.95,
      max_premium_seen / min_premium_seen and their _at stamps - and mfe_premium is not max_profit (OTV4 r38)
  C3  the restart reader: TradeLogger.get_open_trades returns an open row with EVERY trades column (SELECT *, the
      live manager's and paper_wall.recover's restore) and every value log_entry wrote round-trips
  C4  the warehouse reader: warehouse/s3_push.push_trades exports a closed row with EVERY trades column in the
      envelope's record (the push is the only way a box's column reaches control's readers)
  C5  the plan <-> trade join (OTV4 r144): a TRIGGERED Runaway plan_ledger row, then main._capture_fire_snapshot (the
      hook every fill passes, _execute_entry_signal) puts the trade_id in plan_ledger.trade_ids, and the REAL
      TradeLogger.log_exit closes that plan (closed_ts, terminal_reason = the exit reason)
  C6  main._execute_entry_signal calls _capture_fire_snapshot after entry_eng.enter (the join's writer is wired)

Run:  OT_INSTRUMENT=QQQ python3 tests/check_column_readers.py
"""
import ast
import json
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
_TD = tempfile.mkdtemp(prefix="check_column_readers_")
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


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name.split()[0])
    if not ok:
        FAILED.append(name.split()[0])


class _C:
    def __init__(self, strike, sym):
        self.strike, self.streamer_symbol = strike, sym


class _Chain:
    def __init__(self, spot=748.0):
        self.spot_price = spot
        self.calls = [_C(750.0, ".QQQ261113C750")]
        self.puts = []


def _rec(tid):
    return {"trade_id": tid, "strategy": "RunawayContinuation", "setup_type": "runaway", "symbol": "QQQ",
            "direction": "long", "option_side": "call", "entry_premium": 1.00, "stop_premium": 0.80,
            "target_premium": 2.00, "trail_stop": 0.0, "underlying_entry": 0.0, "underlying_stop": 0.0,
            "contracts": 10, "is_butterfly": 0, "option_symbol": "QQQ   261113C00750000", "expiry": "2026-11-13",
            "strike": 750.0, "max_profit": 9.99, "paper_trade": 1}


def main():
    try:
        import gen_write_map as G
        import database.trade_logger as TLM
        import execution.position_manager as PM
        import execution.exit_engine as XE
        import warehouse.s3_push as S3P
        import main as M
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — the bot's imports cannot load ({type(exc).__name__}: {exc}); run under the venv")
        return 2

    # ── C1 every production table has a production writer and reader ───────────────────────────────────────────
    creates, writes, reads, _dbs = G.scan()
    PURGE = "warehouse/retention_purge.py"

    def prod(files):
        return {f for f in files if not f.startswith("tests/")}
    tables = sorted(t for t, fs in creates.items() if prod(fs))
    bad = []
    for t in tables:
        if not (prod(writes.get(t, {}).keys()) - {PURGE}):
            bad.append(f"{t}: no writer")
        if not (prod(reads.get(t, ())) - {PURGE}):
            bad.append(f"{t}: no reader")
    check("C1 every table created outside tests/ has a production writer and a production reader",
          len(tables) >= 25 and not bad, f"{bad} (tables {len(tables)})")

    # ── C2 the closed row through the real manager and the real logger ──────────────────────────────────────────
    XE.is_hard_close_time = lambda *a, **k: False

    class _Alert:
        def __getattr__(self, n):
            return lambda *a, **k: None
    PM.get_alert_manager = lambda: _Alert()
    tl = TLM.get_trade_logger()
    db = tl.db_path if hasattr(tl, "db_path") else os.environ["OT_TRADES_DB"]
    rec = _rec("c2-runaway")
    tl.log_entry(rec)
    pm = PM.PositionManager(paper_trading=True)
    pm._trade_logger = tl
    marks = [1.50, 0.95, 2.45]

    def _fetch(record, chain=None):
        record["_px_seq"] = int(record.get("_px_seq") or 0) + 1
        return marks.pop(0)
    pm._fetch_current_premium = _fetch
    kept = []
    try:
        for _ in range(3):
            kept.append(pm._manage_one(rec, None, _Chain()))
    except Exception as exc:                                    # noqa: BLE001
        kept.append(f"{type(exc).__name__}: {exc}")
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    row = dict(c.execute("SELECT * FROM trades WHERE trade_id='c2-runaway'").fetchone() or {})
    c.close()

    def f(k):
        try:
            return float(row.get(k))
        except (TypeError, ValueError):
            return None
    probs = []
    if kept != [True, True, False]:
        probs.append(f"kept={kept}")
    if row.get("status") != "closed" or not row.get("exit_reason") or not row.get("exit_time"):
        probs.append(f"status={row.get('status')} reason={row.get('exit_reason')} exit_time={row.get('exit_time')}")
    if f("exit_premium") is None or abs(f("exit_premium") - 2.45) > 1e-9:
        probs.append(f"exit_premium={row.get('exit_premium')}")
    if f("pnl_usd") is None or abs(f("pnl_usd") - 1450.0) > 1e-6 or f("pnl_pct") is None:
        probs.append(f"pnl_usd={row.get('pnl_usd')} pnl_pct={row.get('pnl_pct')}")
    if f("mfe_premium") is None or f("mfe_premium") < 2.45 - 1e-9:
        probs.append(f"mfe_premium={row.get('mfe_premium')}")
    if f("mae_premium") is None or abs(f("mae_premium") - 0.95) > 1e-9:
        probs.append(f"mae_premium={row.get('mae_premium')}")
    if row.get("mfe_bars") is None or row.get("mae_bars") is None:
        probs.append(f"mfe_bars={row.get('mfe_bars')} mae_bars={row.get('mae_bars')}")
    if f("max_premium_seen") is None or f("min_premium_seen") is None or f("min_premium_seen") > 0.95 + 1e-9 \
            or not row.get("max_premium_seen_at") or not row.get("min_premium_seen_at"):
        probs.append("seen: %s/%s at %s/%s" % (row.get("max_premium_seen"), row.get("min_premium_seen"),
                                               row.get("max_premium_seen_at"), row.get("min_premium_seen_at")))
    if f("mfe_premium") is not None and f("max_profit") is not None and abs(f("mfe_premium") - f("max_profit")) < 1e-9:
        probs.append("mfe_premium == max_profit")
    check("C2 the real manager + real logger close a paper Runaway with its exit AND its excursion on the row",
          not probs, "; ".join(probs))

    # ── C3 the restart reader returns every column ──────────────────────────────────────────────────────────────
    c = sqlite3.connect(db)
    cols = [r[1] for r in c.execute("PRAGMA table_info(trades)")]
    c.close()
    r3 = _rec("c3-open")
    written = dict(r3)
    tl.log_entry(r3)
    opens = {o.get("trade_id"): dict(o) for o in tl.get_open_trades()}
    o3 = opens.get("c3-open") or {}
    missing = [k for k in cols if k not in o3]
    lost = [k for k, v in written.items() if k in cols and o3.get(k) != v]
    check("C3 get_open_trades restores an open row with every trades column and every value log_entry wrote",
          bool(o3) and not missing and not lost and len(cols) > 80, f"missing {missing[:8]}; lost {lost}")

    # ── C4 the warehouse push exports every column ──────────────────────────────────────────────────────────────
    sent = []
    real_put = S3P.put_and_verify
    S3P.put_and_verify = lambda s3, bucket, key, body, counters=None: (sent.append((key, body)), True)[1]
    try:
        pushed, failed = S3P.push_trades(None, "scratch-bucket", db, {})
    finally:
        S3P.put_and_verify = real_put
    recs = {}
    for _key, body in sent:
        env = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        recs[(env.get("record") or {}).get("trade_id")] = env.get("record") or {}
    r4 = recs.get("c2-runaway") or {}
    gone = [k for k in cols if k not in r4]
    check("C4 s3_push.push_trades exports a closed row with every trades column in the record",
          bool(r4) and not gone and failed == 0, f"pushed={pushed} failed={failed} keys missing {gone[:8]}")

    # ── C5 the plan <-> trade join through the real hook and the real close ─────────────────────────────────────
    from derived.registry import plan_ledger
    led = plan_ledger("QQQ")
    probs = []
    if led is None:
        probs.append("no plan ledger on the scratch derived store")
    else:
        pid = led.open_plan("RunawayContinuation", "TRIGGERED", {"price": 748.0}, trigger_price=748.0)
        r5 = _rec("c5-join")
        tl.log_entry(r5)
        M._capture_fire_snapshot({}, r5)
        st = led._store.conn
        row = st.execute("SELECT trade_ids, closed_ts FROM plan_ledger WHERE plan_id=?", (pid,)).fetchone()
        if not row or "c5-join" not in str(row[0] or ""):
            probs.append(f"after the fill hook trade_ids={row and row[0]}")
        tl.log_exit(trade_id="c5-join", exit_price=1.2, pnl_usd=200.0, exit_reason="c5_reason")
        row = st.execute("SELECT closed_ts, terminal_reason FROM plan_ledger WHERE plan_id=?", (pid,)).fetchone()
        if not row or row[0] is None or "c5_reason" not in str(row[1] or ""):
            probs.append(f"after log_exit closed_ts/terminal_reason={tuple(row) if row else None}")
    check("C5 the fill hook links the trade to its TRIGGERED plan and log_exit closes that plan",
          not probs, "; ".join(probs))

    # ── C6 the join's writer is wired into the entry path ───────────────────────────────────────────────────────
    # r184 (LEAD.1): the post-fill block moved into _post_entry_fill (shared with a resting one-shot fill), called
    # by _execute_entry_signal after entry_eng.enter; _capture_fire_snapshot is inside it.
    tree = ast.parse(open(os.path.join(ROOT, "main.py"), encoding="utf-8").read())
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_execute_entry_signal"), None)
    pf = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_post_entry_fill"), None)
    enter_ln = hook_ln = None
    for n in ast.walk(fn) if fn is not None else ():
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Attribute) and n.func.attr == "enter":
                enter_ln = enter_ln or n.lineno
            if isinstance(n.func, ast.Name) and n.func.id in ("_capture_fire_snapshot", "_post_entry_fill") \
                    and enter_ln is not None and n.lineno > enter_ln:
                hook_ln = hook_ln or n.lineno
    in_pf = pf is not None and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                                   and n.func.id == "_capture_fire_snapshot" for n in ast.walk(pf))
    check("C6 _execute_entry_signal calls _capture_fire_snapshot (r184: through _post_entry_fill) after entry_eng.enter",
          enter_ln is not None and hook_ln is not None and hook_ln > enter_ln and in_pf,
          f"enter@{enter_ln} hook@{hook_ln} in _post_entry_fill={in_pf}")

    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
