#!/usr/bin/env python3
"""
tests/check_fade_paper.py  v5.0
v5.0  2026-12-30  OTV5 r246 (FADE.3) — new. THE 15:45 TREND FADE IS A PAPER-TRADED SETUP ON THE SPX BOX (strategy/fade.py +
      strategy/fade_plan.py, utils/fade_gate.py, execution/paper_fill v5.4 spread_debit_fill / record_spread,
      database/trade_logger v5.16 log_closed_paper, utils/box_flags v5.7 `fade`, execution/order_router v5.1 NEVER_LIVE,
      strategy/plan_state v5.16, main v5.73 _fade_pass).

  P1  THE RECORD'S TRADE: four real study sessions (12-22 call, 10-15 put, 09-17 put, 11-25 call past the short strike),
      run through utils/fade_record and strategy/fade on the same passes: the FADE trade's side, strikes and debit are
      the record's entry row variant A exactly, its payoff / pnl the record's settle row's A (the 15:59 close, no
      official close in the store); and the record's rows are identical with and without FADE running
  P2  PLAN ROWS: a TAKE row (strategy FADE) with debit_limit / long_strike / short_strike / spread_bid / spread_ask and the
      fade_rule note; "equal" -> DECLINE at direction and no order; a missing prior bar -> NO PLAN and no order; a stale
      leg -> DECLINE at quotes; the DECISION line for each
  P3  PAPER WALL (NEVER LIVE): route("FADE") is never LIVE for any flag on either box; NEVER_LIVE holds FADE; the `fade`
      key allows only off / paper_only (default off) and `fade = on` is REFUSED (reads off); deploy/box_flags/SPX is the
      only file setting it (paper_only); strategy/fade, fade_plan and fade_gate import no broker / session / order /
      entry / exit / position module; a full day on a LIVE box (paper_box False) with every broker module poisoned
      books one paper_trade = 1 row and no trades row is ever open (the live and the paper logger's open reads are
      empty at every pass)
  P4  SPX ONLY: an INSTRUMENT other than SPX writes nothing (no plan row, order or trade); every other box file reads
      fade off; FADE is DORMANT when its flag is off
  P5  HALF DAY / HOLIDAY: the 11-27 13:00 day and a holiday write nothing
  P6  ONE A DAY: repeated passes and a restart (fade.reset) leave one paper_orders row and one trades row; a second
      log_closed_paper of the same trade_id is refused
  P7  THE SPREAD FILL: spread_debit_fill = long ask - short bid, fills at it when 0 < debit <= limit, never better;
      a limit below it, a debit <= 0 and unusable quotes do not fill; record_spread's row names both legs
  P8  SETTLEMENT: the official close (vendor Summary) when published -> booked at 16:00:05 at its intrinsic
      ("fade_settled_official"); not published -> nothing at 16:01, booked at 16:03:05 on the 15:59 close
      ("fade_settled_spx1559"); payoff clamped to [0, 15]; entry_time 15:45:00 / exit_time 16:00:00 ET; a box down at
      the bell settles at the next morning's pass
  P9  WIRING: main_loop calls _fade_pass(state) exactly twice, each right after _fade_record_pass()
  P10 THE L-143f FORWARD PREREG RECORD (record only; FORWARD_PREREG.md "Daily FADE record fields", its names): the
      outcome block in the notes ("| settle_rec {json}") and the PAPER SETTLED line; every field of utils/fade_gate.FIELDS (numeric) is a plan_check on the TAKE row,
      the DECISION line carries gate={json} with every field and the trade's notes end with "| gate {json}"; computed
      values on a fixture (gap, OR, move, twap distance, VIX EM, debit % width, distance from the long strike); CAUSAL:
      wild bars and quotes after 15:44 change no field
Born red on r245 (no strategy/fade.py).
Run:  python3 tests/check_fade_paper.py
"""
import ast
import json
import math
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_fade_paper_")
FEED = os.path.join(_TD, "f.db")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_FEED_DB"] = FEED
os.environ["OT_COUNTERFACTUAL_DIR"] = os.path.join(_TD, "cf")
os.environ["OT_INSTRUMENT"] = "SPX"
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    from strategy import fade as FD
    from strategy import fade_plan as FP
    from utils import fade_gate as FG
    from utils import fade_record as FR
    from execution import paper_fill as PF
    from execution import order_router as R
    from utils import box_flags as BF
    from utils.time_utils import ET
    import config
except ImportError as exc:
    print(f"RED - FADE missing: {exc}")
    sys.exit(1)

import logging
_LOG = []


class _H(logging.Handler):
    def emit(self, rec):
        _LOG.append(rec.getMessage())


logging.getLogger("strategy.fade").addHandler(_H())
logging.getLogger("strategy.fade").setLevel(logging.INFO)


def T(d, h, m, s=0):
    return ET.localize(datetime(d.year, d.month, d.day, h, m, s))


def ep(d, h, m, s=0):
    return T(d, h, m, s).timestamp()


def store():
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, open REAL,"
              " high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    c.execute("CREATE TABLE quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, event_time REAL, "
              "sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, ask_time REAL, "
              "ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    c.execute("CREATE TABLE session_summary (symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, event_time REAL, day_id INTEGER,"
              " prev_day_id INTEGER, open_interest REAL, day_open_price REAL, day_high_price REAL, day_low_price REAL, "
              "day_close_price REAL, prev_day_close_price REAL, prev_day_volume REAL, PRIMARY KEY (symbol, ts_epoch))")
    return c


def bar(c, sym, t, cl, o=None, h=None, lo=None, v=0.0):
    c.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)",
              (sym, "1m", int(round(t * 1000)), o if o is not None else cl, h if h is not None else cl,
               lo if lo is not None else cl, cl, v))


def quote(c, sym, t, bid, ask, bs=10.0, asz=12.0):
    c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price, bid_size, ask_size)"
              " VALUES (?,?,?,?,?,?)", (sym, t, bid, ask, bs, asz))


def official(c, d, close):
    did = (d - date(1970, 1, 1)).days
    c.execute("INSERT OR REPLACE INTO session_summary (symbol, ts_epoch, day_id, prev_day_id, day_close_price) VALUES "
              "(?,?,?,?,?)", ("SPX", ep(d, 16, 0, 30), did, did - 1, close))


GOLD = [
    {"day": "2026-12-22", "prev": "2026-12-21", "prior": 7348.54, "x": 7312.12, "st": 7315.88, "side": "C",
     "q45": {7310: [1797972298.7956753, 4.8, 4.9], 7325: [1797972299.0478613, 0.3, 0.35]},
     "A": [7310, 7325, 4.6, 5.88, 1.28]},
    {"day": "2026-10-15", "prev": "2026-10-14", "prior": 7721.49, "x": 7748.29, "st": 7743.88, "side": "P",
     "q45": {7750: [1792093498.5787225, 4.8, 5.0], 7735: [1792093498.5789163, 0.45, 0.5]},
     "A": [7750, 7735, 4.55, 6.12, 1.57]},
    {"day": "2026-09-17", "prev": "2026-09-16", "prior": 7553.33, "x": 7642.42, "st": 7637.05, "side": "P",
     "q45": {7640: [1789674299.2795806, 1.35, 1.4], 7625: [1789674298.2788124, 0.05, 0.1]},
     "A": [7640, 7625, 1.35, 2.95, 1.6]},
    {"day": "2026-11-25", "prev": "2026-11-24", "prior": 7202.45, "x": 7165.45, "st": 7182.73, "side": "C",
     "q45": {7165: [1795639499.0432642, 8.0, 8.2], 7180: [1795639499.0424488, 2.55, 2.65]},
     "A": [7165, 7180, 5.65, 15.0, 9.35]},
]


def gold_store(g, extra=None):
    d, p = date.fromisoformat(g["day"]), date.fromisoformat(g["prev"])
    c = store()
    bar(c, "SPX", ep(p, 15, 59), g["prior"])
    bar(c, "SPX", ep(d, 15, 44), g["x"])
    bar(c, "SPX", ep(d, 15, 59), g["st"])
    bar(c, "VIX", ep(d, 15, 44), 17.5)
    for k, (t, b, a) in g["q45"].items():
        quote(c, FR.leg_symbol(d, g["side"], k), t, b, a)
    quote(c, ".SPX", ep(d, 15, 45, 1), 1, 1)
    quote(c, ".SPX", ep(d, 15, 55, 1), 1, 1)
    if extra:
        extra(c, d)
    c.commit()
    c.close()
    return d


def tdb():
    return sqlite3.connect(os.environ["OT_TRADES_DB"])


def wipe_books():
    from database import trade_logger as TL
    for f in (os.environ["OT_TRADES_DB"], FR.path()):
        if os.path.exists(f):
            os.remove(f)
    TL._trade_logger = None
    FD.reset()
    FR.reset()
    _LOG.clear()


def trades(day=None):
    c = tdb()
    c.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in c.execute("SELECT * FROM trades WHERE strategy='FADE'")]
    except sqlite3.OperationalError:
        rows = []
    c.close()
    return [r for r in rows if day is None or r["trade_id"] == FD.trade_id(day)]


def orders():
    c = tdb()
    c.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in c.execute("SELECT * FROM paper_orders WHERE strategy='FADE'")]
    except sqlite3.OperationalError:
        rows = []
    c.close()
    return rows


def plan_rows(verdict=None):
    p = os.environ["OT_DERIVED_DB"]
    if not os.path.exists(p):
        return []
    c = sqlite3.connect(p)
    try:
        r = c.execute("SELECT ts_epoch, verdict, reason FROM plan_tick WHERE strategy='FADE' ORDER BY ts_epoch").fetchall()
    except sqlite3.OperationalError:
        r = []
    c.close()
    return [x for x in r if verdict is None or x[1] == verdict]


def plan_checks(ts):
    c = sqlite3.connect(os.environ["OT_DERIVED_DB"])
    r = {n: (v, vd, note) for n, v, vd, note in c.execute(
        "SELECT check_name, value, verdict, note FROM plan_check WHERE strategy='FADE' AND ts_epoch=?", (ts,))}
    c.close()
    return r


ON_TIME = ((15, 45, 6), (15, 55, 6), (16, 0, 6), (16, 3, 6))


def run_both(d, times=ON_TIME, paper_box=True, fade=True, record=True):
    for hms in times:
        if record:
            FR.pass_(T(d, *hms))
        if fade:
            FD.run(paper_box, T(d, *hms))


def rec_rows(day):
    out = []
    try:
        for ln in open(FR.path()):
            r = json.loads(ln)
            if r.get("day") == day:
                r = {k: v for k, v in r.items() if k not in ("ts_epoch", "taken_at", "late")}
                out.append(r)
    except FileNotFoundError:
        pass
    return out


# ── P1 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def p1():
    errs = []
    for g in GOLD:
        wipe_books()
        d = gold_store(g)
        run_both(d)
        tr = trades(d)
        rr = rec_rows(g["day"])
        ent = next((r for r in rr if r["phase"] == "entry"), {})
        stl = next((r for r in rr if r["phase"] == "settle"), {})
        a = (ent.get("v") or {}).get("A") or {}
        sa = (stl.get("v") or {}).get("A") or {}
        if len(tr) != 1:
            errs.append((g["day"], "trades", len(tr)))
            continue
        t = tr[0]
        side = "put" if ent.get("side") == "P" else "call"
        k, ks, cost, pay, pnl = g["A"]
        got = (t["long_strike"], t["short_strike"], t["entry_premium"], t["exit_premium"], t["option_side"])
        if got != (a.get("K"), a.get("Ks"), a.get("cost"), sa.get("payoff"), side) or got[:4] != (k, ks, cost, pay):
            errs.append((g["day"], got, (a.get("K"), a.get("Ks"), a.get("cost"), sa.get("payoff"), side)))
        if abs(t["pnl_usd"] - sa.get("usd", 1e9)) > 1e-6 or abs(t["pnl_usd"] - pnl * 100) > 1e-6:
            errs.append((g["day"], "pnl", t["pnl_usd"], sa.get("usd")))
        with_fade = rr
        wipe_books()
        gold_store(g)
        run_both(d, fade=False)
        if rec_rows(g["day"]) != with_fade:
            errs.append((g["day"], "record rows differ with FADE running"))
    check("P1  the record's trade: 4 study sessions - FADE's side / strikes / debit = the record's entry A, payoff / pnl "
          "= its settle A; the record's rows identical with and without FADE", not errs, errs[:4])


# ── P2 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def p2():
    errs = []
    g = GOLD[0]
    wipe_books()
    if os.path.exists(os.environ["OT_DERIVED_DB"]):
        os.remove(os.environ["OT_DERIVED_DB"])
    _reset_derived()
    d = gold_store(g)
    run_both(d)
    tk = plan_rows("TAKE")
    if len(tk) != 1:
        errs.append(("take rows", plan_rows()))
    else:
        ch = plan_checks(tk[0][0])
        for k, want in (("debit_limit", 4.6), ("long_strike", 7310), ("short_strike", 7325), ("spread_ask", 4.6),
                        ("spread_bid", 4.8 - 0.35)):
            if ch.get(k) is None or ch[k][0] is None or abs(ch[k][0] - want) > 1e-9:
                errs.append((k, ch.get(k)))
        if "fade_rule=fade_1545_v1 variant=A" not in (ch.get("fade_rule") or (0, 0, ""))[2] or \
                "fade_rule=fade_1545_v1" not in tk[0][2]:
            errs.append(("tag", ch.get("fade_rule"), tk[0][2]))
    if not any(m.startswith("DECISION 2026-12-22 TAKE CALL 7310/7325 debit 4.60 spx1544 7312.12 prior 7348.54") for m in
               ["".join(x.split("[fade] ", 1)[1:]) for x in _LOG]):
        errs.append(("take line", [m[:120] for m in _LOG]))
    # equal
    wipe_books()
    g2 = dict(GOLD[0], x=GOLD[0]["prior"])
    d = gold_store(g2)
    n0 = len(plan_rows("DECLINE"))
    run_both(d)
    if len(plan_rows("DECLINE")) != n0 + 1 or orders() or trades():
        errs.append(("equal", plan_rows()[-1:], orders()))
    if not any("DECISION 2026-12-22 DECLINE equal" in m for m in _LOG):
        errs.append(("equal line", _LOG[-3:]))
    # no prior bar
    wipe_books()

    def no_prior(c, dd):
        c.execute("DELETE FROM candles WHERE ts_epoch_ms=?", (int(ep(date(2026, 12, 21), 15, 59) * 1000),))
    d = gold_store(GOLD[0], extra=no_prior)
    n0 = len(plan_rows("NO PLAN"))
    run_both(d)
    if len(plan_rows("NO PLAN")) != n0 + 1 or orders() or trades():
        errs.append(("no prior", plan_rows()[-1:]))
    if not any("DECISION 2026-12-22 NO PLAN no prior-session close bar" in m for m in _LOG):
        errs.append(("noplan line", _LOG[-3:]))
    # stale leg (the long leg's quote 400 s old)
    wipe_books()

    def stale(c, dd):
        c.execute("DELETE FROM quote_series WHERE streamer_symbol=?", (FR.leg_symbol(dd, "C", 7310),))
        quote(c, FR.leg_symbol(dd, "C", 7310), ep(dd, 15, 38, 20), 4.8, 4.9)
    d = gold_store(GOLD[0], extra=stale)
    n0 = len(plan_rows("DECLINE"))
    run_both(d)
    last = plan_rows("DECLINE")[-1:] if plan_rows("DECLINE") else []
    if len(plan_rows("DECLINE")) != n0 + 1 or not last or "quotes" not in last[0][2] or orders() or trades():
        errs.append(("stale", last, orders()))
    from strategy import plan as PL
    if "FADE" in PL.REGISTRY:
        errs.append("FADE left in the per-tick REGISTRY (close_tick would write a dispatch-gap row)")
    check("P2  plan rows: TAKE with debit_limit / strikes / spread bid-ask / fade_rule; equal -> DECLINE, missing prior "
          "bar -> NO PLAN, stale leg -> DECLINE at quotes, none ordered; the DECISION line each", not errs, errs[:5])


def _reset_derived():
    try:
        from data import derived_store as DS
        DS._store = None
    except Exception:                                           # noqa: BLE001
        pass
    from strategy import plan as PL
    PL._BOUND_STORE["store"] = None
    for p in PL.REGISTRY.values():
        p._store = None


# ── P3 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
BROKER_WORDS = ("tasty", "broker", "session", "order_guard", "entry_engine", "exit_engine", "position_manager",
                "paper_wall", "limit_ladder", "mark_order", "dxlink", "streamer", "requests", "urllib", "account")


def _imports(path):
    tree = ast.parse(open(os.path.join(ROOT, path)).read())
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "") + ":" + ",".join(a.name for a in n.names))
    return mods


def p3():
    errs = []
    for f in (None, "on", "off", "paper_only", "bad", ""):
        for pb in (True, False, None):
            if R.route("FADE", pb, flag=f) == R.LIVE:
                errs.append(("route LIVE", f, pb))
    if "FADE" not in R.NEVER_LIVE:
        errs.append("NEVER_LIVE")
    k = BF.SCHEMA.get("fade")
    if k is None or k.setup != "FADE" or tuple(k.allowed) != ("off", "paper_only") or k.default != "off":
        errs.append(("schema", k))
    p = os.path.join(_TD, "SPXON")
    open(p, "w").write("fade = on\n")
    fl = BF.load("SPX", path=p)
    if fl.values.get("fade") != "off" or not any("fade" in x for x in fl.problems):
        errs.append(("on refused", fl.values, fl.problems))
    setters = {}
    for sym in BF.files():
        v = BF.load(sym).values.get("fade")
        if v != "off":
            setters[sym] = v
    if setters != {"SPX": "paper_only"}:
        errs.append(("files", setters))
    for path in ("strategy/fade.py", "strategy/fade_plan.py", "utils/fade_gate.py"):
        bad = [m for m in _imports(path) if any(w in m.lower() for w in BROKER_WORDS)]
        if bad:
            errs.append((path, bad))
    # runtime on a LIVE box with the broker poisoned
    import types

    class _Poison(types.ModuleType):
        def __getattr__(self, name):
            raise AssertionError("broker touched: %s.%s" % (self.__name__, name))
    saved = {}
    for m in ("tastytrade", "execution.entry_engine", "execution.exit_engine", "execution.position_manager",
              "execution.paper_wall", "execution.order_guard", "broker"):
        saved[m] = sys.modules.get(m)
        sys.modules[m] = _Poison(m)
    try:
        wipe_books()
        g = GOLD[1]
        d = gold_store(g)
        from database.trade_logger import TradeLogger
        live = TradeLogger(db_path=os.environ["OT_TRADES_DB"], paper_trading=False)
        paper = TradeLogger(db_path=os.environ["OT_TRADES_DB"], paper_trading=True)
        opened = []
        for hms in ON_TIME:
            FR.pass_(T(d, *hms))
            FD.run(False, T(d, *hms))
            opened += live.get_open_trades() + paper.get_open_trades()
            c = tdb()
            opened += c.execute("SELECT trade_id FROM trades WHERE status!='closed'").fetchall()
            c.close()
        tr = trades(d)
        if len(tr) != 1 or tr[0]["paper_trade"] != 1 or tr[0]["status"] != "closed" or opened:
            errs.append(("live box", tr, opened))
        if any("pass failed" in m for m in _LOG):
            errs.append(("failed", _LOG))
    finally:
        for m, v in saved.items():
            if v is None:
                sys.modules.pop(m, None)
            else:
                sys.modules[m] = v
    check("P3  never live: route never LIVE for FADE; NEVER_LIVE; key off|paper_only default off, `fade = on` refused; "
          "only SPX sets it (paper_only); no broker import; a LIVE-box day with the broker poisoned books one closed "
          "paper_trade=1 row and nothing is ever open", not errs, errs[:5])


# ── P4 / P5 / P6 ──────────────────────────────────────────────────────────────────────────────────────────────────
def p4():
    errs = []
    wipe_books()
    d = gold_store(GOLD[0])
    old = config.INSTRUMENT
    try:
        config.INSTRUMENT = "QQQ"
        n0 = len(plan_rows())
        for hms in ON_TIME:
            FD.run(True, T(d, *hms))
        if orders() or trades() or len(plan_rows()) != n0:
            errs.append(("qqq wrote", orders(), len(plan_rows()) - n0))
    finally:
        config.INSTRUMENT = old
    from strategy import plan_state as PS
    v0 = BF.value
    try:
        BF.value = lambda key: "off" if key == "fade" else v0(key)
        if not PS.is_dormant("FADE") or FD.lane_ok(True):
            errs.append("flag off still asked")
    finally:
        BF.value = v0
    if PS.is_dormant("FADE") or not FD.lane_ok(False) or not FD.lane_ok(True):
        errs.append("SPX paper_only not active")
    check("P4  SPX only: a QQQ INSTRUMENT writes nothing; flag off -> DORMANT and no lane; SPX paper_only -> asked on a "
          "paper and a live box", not errs, errs)


def p5():
    errs = []
    for dd in (date(2026, 11, 27), date(2026, 12, 25)):
        wipe_books()
        g = dict(GOLD[0], day=dd.isoformat(), prev="2026-11-25" if dd.day == 27 else "2026-12-24")
        g["q45"] = {k: [ep(dd, 15, 44, 50), b, a] for k, (t, b, a) in GOLD[0]["q45"].items()}
        gold_store(g)
        n0 = len(plan_rows())
        for hms in ON_TIME:
            FD.run(True, T(dd, *hms))
        if orders() or trades() or len(plan_rows()) != n0:
            errs.append((dd, orders(), len(plan_rows()) - n0))
    check("P5  a 13:00 half day (11-27) and a holiday (12-25) write nothing", not errs, errs)


def p6():
    errs = []
    wipe_books()
    d = gold_store(GOLD[2])
    times = [(15, 45, 6), (15, 45, 20), (15, 46, 0), (15, 50, 6), (16, 0, 6), (16, 3, 6), (16, 5, 0)]
    for i, hms in enumerate(times):
        FD.run(True, T(d, *hms))
        if i in (2, 4):
            FD.reset()                                          # a restart
    if len(orders()) != 1 or len(trades()) != 1:
        errs.append((len(orders()), len(trades())))
    from database.trade_logger import get_trade_logger
    if get_trade_logger().log_closed_paper({"trade_id": FD.trade_id(d), "strategy": "FADE", "pnl_usd": 1e6}):
        errs.append("second booking accepted")
    if trades()[0]["pnl_usd"] == 1e6:
        errs.append("replaced")
    check("P6  one a day: repeated passes and two restarts -> one paper order, one trade; a second booking refused",
          not errs, errs)


# ── P7 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def p7():
    errs = []
    o = PF.spread_debit_fill((4.8, 4.9), (0.3, 0.35))
    if not (o.filled and o.fill_price == 4.6 and o.spread_ask == 4.6 and o.spread_bid == 4.45 and o.posted == 4.6):
        errs.append(("natural", vars(o)))
    o = PF.spread_debit_fill((4.8, 4.9), (0.3, 0.35), limit=4.75)
    if not (o.filled and o.fill_price == 4.6):
        errs.append(("never better/worse", vars(o)))
    for args in (((4.8, 4.9), (0.3, 0.35), 4.55), ((0.2, 0.3), (0.4, 0.5), None), ((None, 4.9), (0.3, 0.35), None),
                 ((5.0, 4.9), (0.3, 0.35), None), ((4.8, 0), (0.3, 0.35), None), ((4.8, 4.9), (-0.1, 0.35), None),
                 ((float("nan"), 4.9), (0.3, 0.35), None)):
        o = PF.spread_debit_fill(*args)
        if o.filled:
            errs.append(("filled", args, vars(o)))
    wipe_books()
    o = PF.spread_debit_fill((4.8, 4.9), (0.3, 0.35))
    PF.record_spread("entry", "FADE", "SPX", ".SPXW261222C7310", ".SPXW261222C7325", o, trade_id="X", detail="d")
    r = orders()
    if len(r) != 1 or r[0]["option_symbol"] != "+.SPXW261222C7310 -.SPXW261222C7325" or r[0]["posted"] != 4.6 or \
            r[0]["filled"] != 1 or r[0]["bid_at_post"] != 4.45 or r[0]["pricing"] != "spread_natural":
        errs.append(("row", r))
    check("P7  spread fill: long ask - short bid, at it when 0 < debit <= limit, never better; limit below / debit <= 0 / "
          "bad quotes no fill; the paper_orders row names both legs", not errs, errs[:4])


# ── P8 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def p8():
    errs = []
    g = GOLD[1]                                                 # P 7750/7735 debit 4.55
    wipe_books()
    d = gold_store(g, extra=lambda c, dd: official(c, dd, 7720.0))
    FD.run(True, T(d, 15, 45, 6))
    FD.run(True, T(d, 16, 0, 6))
    t = trades(d)
    if len(t) != 1 or t[0]["exit_reason"] != "fade_settled_official" or t[0]["exit_premium"] != 15.0 or \
            abs(t[0]["pnl_usd"] - (15.0 - 4.55) * 100) > 1e-6:
        errs.append(("official clamp", t))
    else:
        et = datetime.fromisoformat(t[0]["entry_time"]).astimezone(ET)
        xt = datetime.fromisoformat(t[0]["exit_time"]).astimezone(ET)
        if (et.hour, et.minute, et.second, xt.hour, xt.minute) != (15, 45, 0, 16, 0):
            errs.append(("times", et, xt))
        if t[0]["expiry"] != g["day"] or t[0]["contracts"] != 1 or t[0]["spread_width"] != 15.0 or \
                not str(t[0]["long_symbol"]).startswith(".SPXW") or "paper_only" not in t[0]["notes"]:
            errs.append(("fields", t[0]))
    wipe_books()
    d = gold_store(g)
    FD.run(True, T(d, 15, 45, 6))
    FD.run(True, T(d, 16, 1, 0))
    n1 = len(trades(d))
    FD.run(True, T(d, 16, 3, 6))
    t = trades(d)
    if n1 != 0 or len(t) != 1 or t[0]["exit_reason"] != "fade_settled_spx1559" or \
            abs(t[0]["exit_premium"] - FR.intrinsic("P", 7750, g["st"])) > 1e-9:
        errs.append(("fallback", n1, t))
    # a box down at the bell: settles at the next session's 09:20 pass
    wipe_books()
    d = gold_store(g)
    FD.run(True, T(d, 15, 45, 6))
    nxt = date(2026, 10, 16)
    FD.run(True, T(nxt, 9, 20, 0))
    t = trades(d)
    if len(t) != 1 or t[0]["exit_reason"] != "fade_settled_spx1559":
        errs.append(("catch-up", t))
    check("P8  settlement: official close at 16:00:05 (clamped 15); none -> nothing at 16:01, the 15:59 close at "
          "16:03:05; entry 15:45:00 / exit 16:00:00 ET; a box down at the bell settles next morning", not errs, errs[:4])


# ── P9 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def p9():
    m = open(os.path.join(ROOT, "main.py")).read()
    mt = ast.parse(m)
    ml = next(n for n in ast.walk(mt) if isinstance(n, ast.FunctionDef) and n.name == "main_loop")
    calls = [n for n in ast.walk(ml) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_fade_pass"]
    pairs = re.findall(r"\n( +)_fade_record_pass\(\)[^\n]*\n\1_fade_pass\(state\)", m)
    check("P9  wiring: main_loop calls _fade_pass(state) twice, each right after _fade_record_pass()",
          len(calls) == 2 and len(pairs) == 2, f"calls={len(calls)} pairs={len(pairs)}")


# ── P10 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
CALL_MIDS = {7285: 26.0, 7290: 21.5, 7295: 17.2, 7300: 13.1, 7305: 9.0, 7315: 2.6, 7320: 1.0, 7330: 0.15,
             7335: 0.05}                                     # + 7310 (4.85) and 7325 (0.325) from GOLD[0]'s own quotes
PRIOR5 = ("2026-12-21", "2026-12-18", "2026-12-17", "2026-12-16", "2026-12-15")


def _px(i):
    return 7330.0 - 0.05 * i


def gate_fixture(c, d):
    """A full SPX tape 09:30..15:44 (falling), QQQ 1m volume today and on five prior full sessions, VIX 09:34, 16 prior SPX
    1d bars, the 09:35 ATM straddle, the 15:45 fade-side call mids and the ATM put, the 15:55 leg quotes."""
    for i in range(375):
        t = ep(d, 9, 30) + 60 * i
        bar(c, "SPX", t, _px(i), o=_px(i) + 0.02, h=_px(i) + 0.5, lo=_px(i) - 0.5)
        bar(c, "QQQ", t, 600.0, v=100.0 + 10.0 * (i % 3))
    bar(c, "SPX", ep(d, 15, 44), 7312.12, o=7312.3, h=7312.6, lo=7311.9)
    for ds in PRIOR5:
        p = date.fromisoformat(ds)
        for i in range(390):
            bar(c, "QQQ", ep(p, 9, 30) + 60 * i, 600.0, v=80.0)
    bar(c, "VIX", ep(d, 9, 34), 16.0)
    for k in range(16):
        dd = d - timedelta(days=k + 1)
        t = datetime(dd.year, dd.month, dd.day, 5, 0, tzinfo=__import__("datetime").timezone.utc).timestamp()
        c.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)",
                  ("SPX", "1d", int(t * 1000), 7350.0 + k, 7400.0 + 2 * k, 7300.0 + k, 7350.0 + 0.5 * k, 0))
    quote(c, FR.leg_symbol(d, "C", 7330), ep(d, 9, 34, 50), 7.9, 8.1)
    quote(c, FR.leg_symbol(d, "P", 7330), ep(d, 9, 34, 50), 7.4, 7.6)
    for k, m in CALL_MIDS.items():
        quote(c, FR.leg_symbol(d, "C", k), ep(d, 15, 44, 50), round(m - 0.05, 4), round(m + 0.05, 4))
    quote(c, FR.leg_symbol(d, "P", 7310), ep(d, 15, 44, 55), 2.4, 2.6)
    quote(c, FR.leg_symbol(d, "C", 7310), ep(d, 15, 54, 50), 4.1, 4.3)
    quote(c, FR.leg_symbol(d, "C", 7325), ep(d, 15, 54, 50), 0.05, 0.1)


def _dig(mids, side, at):
    """Test-side re-statement of the prereg's digital (calls: (C(k) - C(k+5)) / 5 at k + 2.5; linear; clipped)."""
    pts = sorted((k + 2.5, (mids[k] - mids[k + 5]) / 5.0) for k in mids if k + 5 in mids) if side == "C" else \
        sorted((k - 2.5, (mids[k] - mids[k - 5]) / 5.0) for k in mids if k - 5 in mids)
    lo = [q for q in pts if q[0] <= at and at - q[0] <= 25]
    hi = [q for q in pts if q[0] >= at and q[0] - at <= 25]
    (m0, d0), (m1, d1) = lo[-1], hi[0]
    return min(1.0, max(0.0, d0 + (d1 - d0) * (at - m0) / (m1 - m0)))


def p10():
    errs = []
    wipe_books()
    if os.path.exists(os.environ["OT_DERIVED_DB"]):
        os.remove(os.environ["OT_DERIVED_DB"])
    _reset_derived()
    g = GOLD[0]
    d = gold_store(g, extra=gate_fixture)
    run_both(d)
    tk = plan_rows("TAKE")
    if len(tk) != 1:
        check("P10 the L-143f record", False, ("take", plan_rows()))
        return
    ch = plan_checks(tk[0][0])
    miss = [k for k in FG.NUMERIC if k not in ch]
    if miss:
        errs.append(("plan checks missing", miss))
    line = next((m for m in _LOG if "DECISION 2026-12-22 TAKE" in m), "")
    try:
        gj = json.loads(line.split(" gate=", 1)[1])
    except (IndexError, ValueError):
        gj = {}
    if not gj or any(k not in gj for k in FG.FIELDS if k != "put_mids_1545"):
        errs.append(("line keys", sorted(set(FG.FIELDS) - set(gj))))
    t = trades(d)
    if not t or json.loads(t[0]["notes"].split(" | gate ", 1)[1].split(" | settle_rec ", 1)[0]) != gj:
        errs.append(("notes gate", t and t[0]["notes"][-200:]))
    x, pc, K, debit = 7312.12, 7348.54, 7310, 4.6
    mids = dict(CALL_MIDS); mids.update({7310: 4.85, 7325: 0.325})
    strad = 4.85 + 2.5
    sig15 = strad / 0.8
    be = K + debit
    em = 8.0 + 7.5
    o930 = _px(0) + 0.02
    gap = o930 - pc
    hi_day = max(_px(i) + 0.5 for i in range(374))
    tps = [((_px(i) + 0.5) + (_px(i) - 0.5) + _px(i)) / 3 for i in range(374)] + [(7312.6 + 7311.9 + 7312.12) / 3]
    wts = [100.0 + 10.0 * (i % 3) for i in range(375)]
    vw = sum(q * w for q, w in zip(tps, wts)) / sum(wts)
    vsd = math.sqrt(sum(w * (q - vw) ** 2 for q, w in zip(tps, wts)) / sum(wts))
    cl = [_px(i) for i in range(374)] + [7312.12]
    c5 = [cl[i] for i in range(4, 375, 5)]
    w20 = c5[-20:]
    mu = sum(w20) / 20
    sdv = math.sqrt(sum((z - mu) ** 2 for z in w20) / 20)
    pb_o = 1 - (c5[-1] - (mu - 2 * sdv)) / (4 * sdv)                   # a DOWN day: 1 - %B
    keys = sorted((d - timedelta(days=k + 1)).isoformat() for k in range(16))
    dly = {kk: (7350.0 + k, 7400.0 + 2 * k, 7300.0 + k, 7350.0 + 0.5 * k)
           for k, kk in enumerate(sorted(keys, reverse=True))}
    ks = sorted(dly)
    atr = sum(max(dly[b][1] - dly[b][2], abs(dly[b][1] - dly[a][3]), abs(dly[b][2] - dly[a][3]))
              for a, b in zip(ks[-15:-1], ks[-14:])) / 14
    exp = {"d": -1, "K_long": 7310, "K_short": 7325, "debit": 4.6, "debit_pct": 4.6 / 15, "long_dist": -(K - x),
           "p_impl_debit": 4.6 / 15, "BE": be, "atm_strike_1545": 7310, "strad1545": strad, "sigma_15": sig15,
           "z_need": -1 * (x - be) / sig15, "p_impl_digital": _dig(mids, "C", be), "p_impl_long": _dig(mids, "C", K),
           "spx0934": _px(4), "atm_strike_0935": 7330, "strad0935": em, "em": em, "vix0934": 16.0,
           "open_0930": o930, "gap_pts": abs(gap), "gap_em": abs(gap) / em, "gap_go": 1,
           "gap_fill": (hi_day - o930) / abs(gap), "GAP_ATR": -1 * gap / atr, "atr14": atr,
           "prior_day_high": dly[ks[-1]][1], "prior_day_low": dly[ks[-1]][2],
           "gap_prange": abs(gap) / (dly[ks[-1]][1] - dly[ks[-1]][2]),
           "snap_pts": abs(x - pc), "snap_sig": abs(x - pc) / (em / 0.8), "snap_sig15": abs(x - pc) / sig15,
           "gapo_sig": abs(gap) / (em / 0.8), "EM_RATIO": -1 * (x - _px(4)) / em, "absmove_em": abs(x - pc) / em,
           "iv_em": em / _px(4) / 0.8 * math.sqrt(252), "vwap": vw, "vwap_sd": vsd, "VWAP_SIG": -1 * (x - vw) / vsd,
           "qqq_vol_0930_1544": 41250.0, "qqq_vol_1500_1544": 4950.0, "VOLDAY": 41250 / 30000, "VOLLATE": 4950 / 3600,
           "vol_ndays": 5, "PB_O": pb_o, "bbw": 4 * sdv / mu}
    for k, v in exp.items():
        if gj.get(k) is None or abs(float(gj[k]) - v) > 1e-4:
            errs.append((k, gj.get(k), round(v, 6)))
    if gj.get("em_src") != "straddle" or gj.get("call_mids_1545", {}).get("7315") != 2.6 or gj.get("rv") is None or \
            gj.get("rv_iv") is None or gj.get("PB_O") is None or gj.get("spy_VOLDAY") is not None or \
            "spy_vol" not in (gj.get("na") or {}) or gj.get("schema_version") != "l143f_v1":
        errs.append(("srcs / na", {k: gj.get(k) for k in ("em_src", "rv", "rv_iv", "PB_O", "spy_VOLDAY",
                                                          "schema_version")}, (gj.get("na") or {}).get("spy_vol")))
    try:
        sj = json.loads(t[0]["notes"].split(" | settle_rec ", 1)[1])
    except (IndexError, ValueError, TypeError):
        sj = {}
    want = {"settle": 7315.88, "payoff": 5.88, "pnl": 1.28, "ev_usd": 124.44, "mid1555": 4.125,
            "z_real": -(-1) * (7315.88 - x) / sig15, "trade_settle_px": 7315.88}
    for k, v in want.items():
        if sj.get(k) is None or abs(float(sj[k]) - v) > 1e-4:
            errs.append(("outcome " + k, sj.get(k), v))
    if sj.get("win") is not True or sj.get("trade_settle_src") != "spx1559" or not any("settle={" in m for m in _LOG):
        errs.append(("outcome flags", sj))

    def wild(cc, dd):
        gate_fixture(cc, dd)
        for i in range(15):
            bar(cc, "SPX", ep(dd, 15, 45) + 60 * i, 9000.0, o=100.0, h=9999.0, lo=1.0, v=1e9)
            bar(cc, "QQQ", ep(dd, 15, 45) + 60 * i, 600.0, v=1e9)
        bar(cc, "VIX", ep(dd, 9, 36), 99.0)
        for k in range(7280, 7345, 5):
            quote(cc, FR.leg_symbol(dd, "C", k), ep(dd, 15, 45, 1), 50, 51)
            quote(cc, FR.leg_symbol(dd, "P", k), ep(dd, 15, 45, 1), 50, 51)
        quote(cc, FR.leg_symbol(dd, "C", 7330), ep(dd, 9, 35, 2), 50, 51)
        t = datetime(dd.year, dd.month, dd.day, 5, 0, tzinfo=__import__("datetime").timezone.utc).timestamp()
        cc.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", ("SPX", "1d", int(t * 1000), 1, 99999, 1, 1, 0))
    entry = None
    c2 = sqlite3.connect(FEED)
    entry = FR._entry(c2, d, ep(d, 15, 45, 6), force=False)
    g2 = FG.record(c2, d, entry)
    c2.close()
    gold_store(g, extra=wild)
    c3 = sqlite3.connect(FEED)
    g3 = FG.record(c3, d, entry)
    c3.close()
    for gg in (g2, g3):
        gg.pop("computed_at_utc", None)
    if g2 != g3:
        errs.append(("causal", {k: (g2.get(k), g3.get(k)) for k in g2 if g2.get(k) != g3.get(k)}))
    check("P10 the L-143f forward prereg record (record only): every numeric field a plan_check; the DECISION line's "
          "gate={json} and the trade notes carry every field by its prereg name; trade / implied (digital, BE, sigma_15, "
          "z_need) / morning EM / gap / snap / move / VWAP / volume values computed independently; spy_* null and named; "
          "the outcome block (settle 15:59, payoff, pnl, ev_usd, win, z_real, mid1555); CAUSAL: bars after 15:44, quotes "
          "after 15:45:00 / 09:35:00 and today's 1d bar change nothing", not errs, errs[:8])


if __name__ == "__main__":
    print("check_fade_paper")
    for fn in (p1, p2, p3, p4, p5, p6, p7, p8, p9, p10):
        try:
            fn()
        except Exception as exc:                                # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(fn.__name__.upper() + " raised", False, f"{type(exc).__name__}: {exc}")
    print(f"{len(RAN) - len(FAILED)}/{len(RAN)} passed")
    sys.exit(1 if FAILED else 0)
