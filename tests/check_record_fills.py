#!/usr/bin/env python3
"""
tests/check_record_fills.py  v5.0
v5.0  2026-12-12  OTV5 r192 (REC.3; record only; REC-20261130-8 + REC-20261202-5 + REC-20261204-2) — new. THE CLOSE'S
      BROKER FILL IDS, A GUARD BOOKING'S FILL IDS AND THE FILLING ORDER'S QUOTE ARE ON THE TRADE ROW.
  F1  SCHEMA: a fresh trades store has exit_fill_ids TEXT with NO default; TradeLogger.set_exit_fill_ids writes a JSON
      list and refuses None / [] / an empty trade id
  F2  THE CLOSE: ExitEngine._net_fill_price notes every leg fill id of the order it reads (read order, de-duplicated
      across two reads of the same order and across a partial + a later order); _book_from_fills returns them on
      FillResult.fill_ids and clears them with the exit state; no ids read -> None; FillResult.fill_ids defaults None
  F3  RESTART: _exit_state_save keeps the ids beside the stashed partial fills and _exit_state_load restores them
  F4  THE ROW WRITE (AST): PositionManager._execute_exit hands getattr(fill, "fill_ids") to set_exit_fill_ids
  F5  THE FILLING ORDER'S QUOTE: _timing_columns books entry_mark_at_fire = the mid of the bid / ask the FILLED order
      was posted on (SOFI 12-04 shape: fire mark 0.055, the filled order posted on 0.09 / 0.11 -> mark 0.10, slippage
      0.0 for a 0.10 fill), entry_bid_at_fire / entry_ask_at_fire = that order's quote; a guard late booking finds
      its order's event by order id; no filling event -> the fire's values, as before
  F6  THE GUARD'S FILL IDS: order_guard._book_order puts the order's fill ids on the booking and _suspect_booking's
      closure hands them to _book_fill (fill_ids=...); an untimed guard booking still writes entry_fill_ids; paper
      writes none
Red on r191 (no exit_fill_ids, no FillResult.fill_ids, no fill_ev / order-id match, the guard passes no ids): F1-F6.
Run:  OT_INSTRUMENT=QQQ python3 tests/check_record_fills.py
"""
import ast
import json
import os
import sqlite3
import sys
import tempfile
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TD = tempfile.mkdtemp(prefix="check_record_fills.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
FAILED = []

try:
    import config                                               # noqa: E402,F401
    from execution import entry_engine as EE                    # noqa: E402
    from execution import exit_engine as XE                     # noqa: E402
    from execution import order_guard as OG                     # noqa: E402
    from database import trade_logger as TLM                    # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
    sys.exit(2)


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}")


def _f(fid, q=1, p=1.0):
    return NS(fill_id=fid, quantity=q, fill_price=p)


def f1():
    db = os.path.join(_TD, "f1.db")
    tl = TLM.TradeLogger(db)
    c = sqlite3.connect(db)
    info = {r[1]: (r[2], r[4]) for r in c.execute("PRAGMA table_info(trades)")}
    c.close()
    ok_col = info.get("exit_fill_ids") == ("TEXT", None)
    tl.log_entry({"trade_id": "f1a", "strategy": "PARK", "setup_type": "park", "symbol": "QQQ", "direction": "long",
                  "option_side": "call", "entry_premium": 2.0, "stop_premium": 1.0, "target_premium": 3.0,
                  "trail_stop": 0.0, "contracts": 1, "option_symbol": "X", "expiry": "2026-12-14", "strike": 600.0,
                  "paper_trade": 0})
    w = tl.set_exit_fill_ids("f1a", ["F-1", "F-2"])
    refuse = not tl.set_exit_fill_ids("f1a", None) and not tl.set_exit_fill_ids("f1a", []) \
        and not tl.set_exit_fill_ids("", ["F-9"])
    c = sqlite3.connect(db)
    v = c.execute("SELECT exit_fill_ids FROM trades WHERE trade_id='f1a'").fetchone()[0]
    c.close()
    check("F1 trades.exit_fill_ids TEXT, no default; set_exit_fill_ids writes a JSON list, refuses None / [] / ''",
          ok_col and w and refuse and json.loads(v) == ["F-1", "F-2"], f"col={info.get('exit_fill_ids')} w={w} "
          f"refuse={refuse} v={v}")


class _Stub:
    """Just enough of an ExitEngine for the record-only methods (no broker, no DB)."""
    _note_exit_fill_ids = staticmethod(XE.ExitEngine._note_exit_fill_ids)

    def __init__(self):
        self.saved = []
        self._trade_logger = NS(update_fields=lambda tid, **kw: self.saved.append(kw))

    def _exit_walk_done(self, record):
        pass

    def _alert_live_exit_once(self, *a, **k):
        pass

    def _latch_from_row(self, record):
        return None


def f2():
    st = _Stub()
    rec = {"trade_id": "f2", "contracts": 3, "option_symbol": "SYM"}
    o1 = NS(legs=[NS(symbol="SYM", fills=[_f("A1", 1, 1.10)])])
    o1b = NS(legs=[NS(symbol="SYM", fills=[_f("A1", 1, 1.10), _f("A2", 1, 1.12)])])
    o2 = NS(legs=[NS(symbol="SYM", fills=[_f("B1", 1, 1.05)])])
    n1 = XE.ExitEngine._net_fill_price(st, rec, o1)
    XE.ExitEngine._net_fill_price(st, rec, o1b)
    XE.ExitEngine._net_fill_price(st, rec, o2)
    ids = list(rec.get("_live_exit_fill_ids") or [])
    res = XE.ExitEngine._book_from_fills(st, rec, [(2.0, 1.11), (1.0, 1.05)], 3, "O2")
    cleared = "_live_exit_fill_ids" not in rec
    rec2 = {"trade_id": "f2b", "contracts": 1}
    res2 = XE.ExitEngine._book_from_fills(st, rec2, [(1.0, 1.0)], 1, "O3")
    check("F2 _net_fill_price notes the close's fill ids (read order, once); _book_from_fills returns them and clears "
          "them; none read -> None; the default is None",
          n1 is not None and ids == ["A1", "A2", "B1"] and res.confirmed and res.fill_ids == ["A1", "A2", "B1"]
          and cleared and res2.fill_ids is None and XE.FillResult(confirmed=False).fill_ids is None
          and res.fill_price == round((2.0 * 1.11 + 1.05) / 3.0, 4),
          f"n1={n1} ids={ids} res={res} cleared={cleared} res2={res2}")


def f3():
    st = _Stub()
    rec = {"trade_id": "f3", "contracts": 2, "_live_exit_fills": [(1.0, 1.10)], "_live_exit_order_id": "O7",
           "_live_exit_fill_ids": ["Z1"]}
    XE.ExitEngine._exit_state_save(st, rec)
    raw = rec.get("live_exit_state")
    back = {"trade_id": "f3", "contracts": 2, "live_exit_state": raw}
    XE.ExitEngine._exit_state_load(st, back)
    check("F3 the ids ride live_exit_state across a restart (saved beside the partial fills, restored)",
          raw is not None and json.loads(raw).get("fill_ids") == ["Z1"] and back.get("_live_exit_fill_ids") == ["Z1"]
          and back.get("_live_exit_fills") == [(1.0, 1.10)], f"raw={raw} back={back}")


def f4():
    src = open(os.path.join(ROOT, "execution", "position_manager.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    fn = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_execute_exit"]
    seg = ast.get_source_segment(src, fn[0]) if fn else ""
    ok = bool(fn) and "set_exit_fill_ids(trade_id, _xf)" in seg and 'getattr(fill, "fill_ids", None)' in seg
    check("F4 PositionManager._execute_exit writes FillResult.fill_ids through set_exit_fill_ids", ok,
          f"found={bool(fn)}")


def _sig(sym="SOFI  261204C00011000", mark=0.055):
    return NS(contract=NS(symbol=sym, streamer_symbol=".SOFI261204C11", bid=0.05, ask=0.06, mark=mark),
              entry_premium=mark, strategy_name="RunawayContinuation", option_side="call", direction="long")


def f5():
    eng = EE.EntryEngine(paper_trading=False)
    probs = []
    # the SOFI 12-04 shape: the fire at 0.055 (0.05 / 0.06), the filled order posted on 0.09 / 0.11
    sig = _sig()
    key = eng._timing_key(sig)
    EE._TIMING.clear()
    EE._FILLED.clear()
    eng._quote_of = lambda c: (0.05, 0.06)
    eng._timing_fire(sig)
    eng._timing_rung(sig, "O1", 0.06, 0.05, 0.06)
    eng._timing_outcome(sig, NS(filled=False, net_price=None, detail="not filled"))
    eng._timing_rung(sig, "O2", 0.10, 0.09, 0.11)
    eng._timing_outcome(sig, NS(filled=True, net_price=0.10, detail="filled", fill_ids=["F-O2"]))
    cols = eng._timing_columns(sig, 0.10)
    if not (cols.get("entry_mark_at_fire") == 0.10 and cols.get("entry_bid_at_fire") == 0.09
            and cols.get("entry_ask_at_fire") == 0.11 and cols.get("entry_slippage") == 0.0
            and cols.get("entry_fill_ids") == json.dumps(["F-O2"])):
        probs.append(f"filled order: {cols}")
    # a guard late booking (no fill seen by the walk): the event carrying its order id
    eng._timing_fire(sig)
    eng._timing_rung(sig, "O5", 0.07, 0.06, 0.08)
    eng._timing_rung(sig, "O6", 0.09, 0.08, 0.10)
    cols = eng._timing_columns(sig, 0.07, order_id="O5", fill_ids=["F-O5"])
    if not (cols.get("entry_mark_at_fire") == 0.07 and cols.get("entry_bid_at_fire") == 0.06
            and cols.get("entry_fill_ids") == json.dumps(["F-O5"])):
        probs.append(f"guard by id: {cols}")
    # no filling event known: the fire's values (as r168)
    eng._timing_fire(sig)
    cols = eng._timing_columns(sig, 0.06)
    if not (cols.get("entry_mark_at_fire") == 0.055 and cols.get("entry_bid_at_fire") == 0.05
            and cols.get("entry_ask_at_fire") == 0.06):
        probs.append(f"fallback: {cols}")
    # an untimed guard booking keeps its fill ids; paper never writes broker ids
    EE._TIMING.pop(key, None)
    cols = eng._timing_columns(sig, 0.07, order_id="O9", fill_ids=["F-O9"])
    if cols != {"entry_fill_ids": json.dumps(["F-O9"])}:
        probs.append(f"untimed guard: {cols}")
    if EE.EntryEngine(paper_trading=True)._timing_columns(sig, 0.07, order_id="O9", fill_ids=["F-O9"]) != {}:
        probs.append("paper untimed wrote ids")
    check("F5 the row books the FILLING order's quote (mid / bid / ask; SOFI 12-04: 0.10 on 0.09 / 0.11, slippage 0); "
          "a guard booking matches its order id; no event -> the fire's values", not probs, "; ".join(probs))


def f6():
    eng = EE.EntryEngine(paper_trading=False)
    got = {}

    def _bf(signal, price, oid, qty, planned, how="", fill_ids=None):
        got.update(price=price, oid=oid, qty=qty, fill_ids=fill_ids)
        return {"trade_id": "T-F6"}
    eng._book_fill = _bf
    eng._walk_done = lambda key: None
    occ = "SOFI  261204C00011000"
    booking = eng._suspect_booking(_sig(occ), 1, occ, "k", ("RunawayContinuation", "call", "long"))
    order = NS(id="G1", legs=[NS(symbol=occ, fills=[_f("F-G1", 1, 0.10)], quantity=1)])
    real = (OG._order_id_recorded, OG._adopted_on, OG._page)
    OG._order_id_recorded = lambda oid: False
    OG._adopted_on = lambda syms: False
    OG._page = lambda text: None
    try:
        ok_b = OG._book_order("k", {"what": "single-leg entry", "symbols": [occ], "booking": booking}, "G1", order)
    finally:
        OG._order_id_recorded, OG._adopted_on, OG._page = real
    check("F6 the order guard's late booking hands the order's broker fill ids through the booking to _book_fill",
          ok_b and got.get("fill_ids") == ["F-G1"] and got.get("oid") == "G1" and booking.get("fill_ids") == ["F-G1"],
          f"ok={ok_b} got={got}")


def main():
    for fn in (f1, f2, f3, f4, f5, f6):
        run(fn)
    print("=" * 60)
    if FAILED:
        print("RED — %d failed: %s" % (len(FAILED), FAILED))
        return 1
    print("GREEN — the close's fill ids, the guard's fill ids and the filling order's quote reach the row")
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    finally:
        import shutil
        shutil.rmtree(_TD, ignore_errors=True)
    sys.exit(rc)
