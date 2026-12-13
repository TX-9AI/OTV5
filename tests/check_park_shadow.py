#!/usr/bin/env python3
"""
tests/check_park_shadow.py  v5.0
v5.0  2026-12-13  OTV5 r196 (PARK.SHADOW) — new. RECORD ONLY: A PARK FIRE A FILTER REFUSED, AND A FIRE THAT PASSED, IS
      TRACKED AT THE MARK UNDER TODAY'S PARK EXITS (strategy/park_shadow v5.0; strategy/park_plan v5.13; main v5.51). The
      operator, 2026-12-13: "Yes to the shadow question."

  S1  STATIC: strategy/park_shadow imports no broker client and no order path (data/tasty_client, execution/*
      engines, order_router, paper_wall, order_guard), reads no env key but OT_COUNTERFACTUAL_DIR, config.py names no
      PARK_SHADOW key; main runs _park_shadow_pass right after _paper_wall_pass (the tick's orders done) and right after
      _paper_wall_close_pass (the 15:40 branch); note_refused / note_fire do NO I/O (open and sqlite3.connect patched
      to raise: nothing raised, nothing written, the facts stashed)
  S2  WIRED, C8 (QQQ, an index): an extended long is refused (no signal) and one refused fire is stashed with filters
      [c8_first_hour_extended]; the next pass writes ONE shadow_entry: the strike nearest the 11:00 close on the call
      side, entry_mark = snap_fill(mid), contracts = floor(1050 / (mark x 100)), the X1 stop level (QQQ is in scope)
  S3  WIRED, THE EQUITY GATE (CVX): commitment refused -> filters [pair_agrees]; STARVED -> filters [commit_starved]
  S4  WIRED, PASSED (QQQ, not extended): the signal is built and the shadow opens with filters [], entry_mark = the
      plan's own premium, the plan's own contract
  S5  TODAY'S EXITS, PARITY: on the same tick path (time, mark, |delta|, the X1 1m close) park_shadow.decide and
      execution/exit_engine._evaluate_park exit on the SAME tick with the same reason class - lock, delta floor, the
      15:45 close, X1 (index), and hold-to-close when nothing fires
  S6  SCORED AT THE MARK: a lock path (entry 2.00, mark 3.30 arms, 2.40 exits) books exit_mark 2.40, ret +0.20,
      pnl_usd = 0.40 x n x 100, mfe_mark 3.30, giveback_usd = 0.90 x n x 100, kind lock, one shadow_armed row; a 15:45
      tick with no fresh mark exits at the last fresh mark with mark_stale true
  S7  TRADED: a passed shadow with today's PARK row in trades.db writes one shadow_traded (trade_id) and exits traded 1;
      with none it exits traded 0; a refused shadow is traded 0
  S8  ONE PER SESSION: the same refusal on two ticks opens ONE shadow; a later READY tick closes it "superseded"
      (unscored) and opens the passed one
  S9  RESTART: a fresh process (reset) resumes today's open shadow from the file with armed kept and exits it on the
      lock; an earlier day's open shadow is closed "unscored" with no $
  S10 NEVER RAISES: no feed store (unread counted, holds), an unwritable counterfactual dir, garbage stashed facts and a
      garbage prep - pass_ / note_* return quietly
  S11 INFEASIBLE: a refused fire with no chain writes one shadow_infeasible row and no entry
Born red on r195 (no strategy/park_shadow.py): every check fails.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas).
Run:  python3 tests/check_park_shadow.py
"""
import ast
import json
import logging
import math
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_park_shadow_")
FEED = os.path.join(_TD, "f.db")
CF = os.path.join(_TD, "cf")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_WAREHOUSE_STATE", "ws"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_COUNTERFACTUAL_DIR"] = CF
os.environ["OT_FEED_DB"] = FEED
os.environ.update(OT_RISK_USD="1050", OT_INSTRUMENT="QQQ")
for _k in ("OT_PARK", "OT_DECAY_STOP"):
    os.environ.pop(_k, None)
ET = ZoneInfo("America/New_York")
DAY, PREV = date(2026, 10, 28), date(2026, 10, 27)
EXP = DAY.isoformat()
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def T(h, m, s=0, d=DAY):
    return datetime(d.year, d.month, d.day, h, m, s, tzinfo=ET)


def hm(i):
    h, m = divmod(9 * 60 + 30 + i, 60)
    return "%02d:%02d" % (h, m)


def ms(d, h, m):
    return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ET).timestamp() * 1000)


def write_feed(sym, today, prev_close, extra=None):
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, "
              "open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    c.execute("CREATE TABLE chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, gamma REAL, "
              "theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
    rows = [(sym, "1m", ms(DAY, int(k[:2]), int(k[3:])), *v) for k, v in today.items()]
    rows.append((sym, "1m", ms(PREV, 15, 59), prev_close, prev_close, prev_close, prev_close, 1.0))
    c.executemany("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.commit()
    c.close()


def set_mark(ss, bid, ask, delta, when):
    c = sqlite3.connect(FEED)
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, delta, updated_epoch) VALUES (?,?,?,?,?)",
              (ss, bid, ask, delta, when.timestamp()))
    c.commit()
    c.close()


class K:
    def __init__(self, sym, strike, bid, ask, side):
        self.strike, self.bid, self.ask, self.delta, self.iv = float(strike), bid, ask, 0.5 if side == "C" else -0.5, .2
        self.mark, self.expiry, self.option_type = (bid + ask) / 2, EXP, side
        self.symbol = f"{sym:<6}{DAY:%y%m%d}{side}{int(strike * 1000):08d}"
        self.streamer_symbol = f".{sym}{side}{strike:g}"


class Chain:
    def __init__(self, sym, spot, step=1.0):
        self.expiry, self.spot_price, self.calls, self.puts = EXP, spot, [], []
        for i in range(-12, 13):
            s = round(int(spot) + i * step, 2)
            for call, lst in ((True, self.calls), (False, self.puts)):
                intr = max(spot - s, 0.0) if call else max(s - spot, 0.0)
                mid = intr + max(0.05, 1.20 - 0.25 * abs(s - spot))
                lst.append(K(sym, s, round(mid - .03, 2), round(mid + .03, 2), "C" if call else "P"))


def session(o, c1030, c1059, c1100, ib_hi=None, ib_lo=None):
    d = {}
    for i in range(61):
        p = o + (c1030 - o) * i / 60.0
        d[hm(i)] = (p, p + .05, p - .05, p, 1.0)
    if ib_hi is not None:
        d["09:50"] = (o, ib_hi, o - .05, o, 1.0)
    if ib_lo is not None:
        d["10:10"] = (o, o + .05, ib_lo, o, 1.0)
    for i in range(61, 89):
        d[hm(i)] = (c1030, c1030 + .05, c1030 - .05, c1030, 1.0)
    if c1059 is not None:
        d["10:59"] = (c1030, max(c1030, c1059) + .05, min(c1030, c1059) - .05, c1059, 1.0)
    d["11:00"] = (c1100, c1100 + .05, c1100 - .05, c1100, 1.0)
    return d


def rows(event=None):
    p = os.path.join(CF, "park_shadow.jsonl")
    if not os.path.exists(p):
        return []
    out = [json.loads(x) for x in open(p) if x.strip()]
    return [r for r in out if event is None or r.get("event") == event]


def clear():
    p = os.path.join(CF, "park_shadow.jsonl")
    if os.path.exists(p):
        os.remove(p)


def main():
    try:
        import config  # noqa: F401
        from strategy.park import Park
        from strategy import park_plan as PP
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    print("check_park_shadow")
    try:
        from strategy import park_shadow as PS
    except Exception as exc:                                    # noqa: BLE001
        for n in ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11"):
            check(f"{n} strategy/park_shadow importable", False, f"{type(exc).__name__}: {exc}")
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    import config
    from execution.tick_size import snap_fill

    # ── S1 static ──────────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "strategy", "park_shadow.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
    bad_mods = sorted(m for m in mods if m and (m.startswith("data.tasty_client") or m in (
        "execution.order_router", "execution.paper_wall", "execution.order_guard", "execution.entry_engine",
        "execution.exit_engine", "execution.position_manager", "execution.mark_order", "execution.lead_entry",
        "execution.limit_ladder") or "tastytrade" in m))
    envs = set(re.findall(r"environ(?:\.get)?\(\s*[\"']([A-Z_]+)", src)) | set(re.findall(r"environ\[[\"']([A-Z_]+)", src))
    cfg = open(os.path.join(ROOT, "config.py"), encoding="utf-8").read()
    msrc = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
    wired = ("_paper_wall_pass(ctx, state)" in msrc and
             re.search(r"_paper_wall_pass\(ctx, state\)[^\n]*\n\s*_park_shadow_pass\(\)", msrc) is not None and
             re.search(r"_paper_wall_close_pass\(state, _hc_ctx\)[^\n]*\n\s*_park_shadow_pass\(\)", msrc) is not None)
    PS.reset()
    import builtins
    s_open, s_conn = builtins.open, sqlite3.connect
    io_err = []

    def _no(*a, **k):
        io_err.append(a[:1])
        raise OSError("no I/O on the plan's tick")
    builtins.open, sqlite3.connect = _no, _no
    try:
        class _P:
            direction, side, move_pct, gap, spot = "long", "call", 0.3, 1.0, 700.0
            contract = premium = bid = ask = stop = None
        PS.note_refused(_P(), symbol="QQQ", day=DAY, filters=["c8_first_hour_extended"], chain=None)
        PS.note_fire(_P(), symbol="QQQ", day=DAY)
        raised = ""
    except Exception as exc:                                    # noqa: BLE001
        raised = repr(exc)
    finally:
        builtins.open, sqlite3.connect = s_open, s_conn
    check("S1 static: no broker / order import, env OT_COUNTERFACTUAL_DIR only, no config key, main wires the pass after "
          "the tick's orders and in the 15:40 branch, the plan hooks do no I/O",
          not bad_mods and envs == {"OT_COUNTERFACTUAL_DIR"} and "PARK_SHADOW" not in cfg and wired
          and not raised and not io_err and len(PS._STATE["pending"]) == 2,
          f"bad_mods={bad_mods} envs={envs} wired={wired} raised={raised} io={io_err} pend={len(PS._STATE['pending'])}")

    # ── S2 wired C8 refusal, QQQ ───────────────────────────────────────────
    PS.reset()
    clear()
    write_feed("QQQ", session(700.0, 702.1, 703.0, 703.0, ib_hi=702.5), 699.0)
    ch = Chain("QQQ", 703.0)
    sig = Park().generate_signal(price_now=703.0, now_et="11:01", chain=ch, prior_close=None, day=DAY, symbol="QQQ")
    pend = list(PS._STATE["pending"])
    k703 = [k for k in ch.calls if k.strike == 703.0][0]
    set_mark(k703.streamer_symbol, k703.bid, k703.ask, 0.5, T(11, 1, 10))
    PS.pass_(T(11, 1, 10))
    ent = rows("shadow_entry")
    m0 = snap_fill((k703.bid + k703.ask) / 2.0, "buy", symbol="QQQ", bid=k703.bid, ask=k703.ask)
    e0 = ent[0] if ent else {}
    check("S2 QQQ C8 refusal: no signal, one stash [c8_first_hour_extended], ONE shadow_entry on the 703 call at the "
          "snapped mid, floor(1050 / (mark x 100)) contracts, an X1 level",
          sig is None and len(pend) == 1 and pend[0]["filters"] == ["c8_first_hour_extended"] and len(ent) == 1
          and e0.get("filters") == ["c8_first_hour_extended"] and e0.get("strike") == 703.0
          and e0.get("side") == "call" and abs(e0.get("entry_mark", 0) - m0) < 1e-9
          and e0.get("contracts") == int(math.floor(1050 / (m0 * 100))) and e0.get("stop_level") is not None
          and e0.get("is_index") is True,
          f"sig={sig is not None} pend={[p['filters'] for p in pend]} ent={ent}")
    sid2 = e0.get("shadow_id")

    # ── S3 the equity gate, CVX ────────────────────────────────────────────
    _cr = PP.commitment_read
    got3 = {}
    for label, stub in (("refused", lambda t, cond, **k: (cond("pair_agrees", -0.1, False), cond("commitment", 0, True),
                                                          True)[-1]),
                        ("starved", lambda t, cond, **k: False)):
        PS.reset()
        clear()
        PP.commitment_read = stub
        try:
            write_feed("CVX", session(230.0, 231.0, 231.2, 231.2, ib_hi=231.5), 229.0)
            Park().generate_signal(price_now=231.2, now_et="11:01", chain=Chain("CVX", 231.2), prior_close=None,
                                   day=DAY, symbol="CVX")
        finally:
            PP.commitment_read = _cr
        got3[label] = [p["filters"] for p in PS._STATE["pending"]]
    check("S3 CVX: the commitment gate refused -> [pair_agrees]; STARVED -> [commit_starved]",
          got3.get("refused") == [["pair_agrees"]] and got3.get("starved") == [["commit_starved"]], f"{got3}")

    # ── S4 wired pass, QQQ ─────────────────────────────────────────────────
    PS.reset()
    clear()
    write_feed("QQQ", session(700.0, 702.1, 702.3, 702.4, ib_hi=702.5), 699.0)
    ch4 = Chain("QQQ", 702.4)
    P4 = Park()
    sig4 = P4.generate_signal(price_now=702.4, now_et="11:01", chain=ch4, prior_close=None, day=DAY, symbol="QQQ")
    pend4 = list(PS._STATE["pending"])
    k702 = [k for k in ch4.calls if k.strike == 702.0][0]
    set_mark(k702.streamer_symbol, k702.bid, k702.ask, 0.5, T(11, 1, 10))
    PS.pass_(T(11, 1, 10))
    e4 = (rows("shadow_entry") or [{}])[0]
    check("S4 QQQ not extended: the signal is built; the shadow opens with filters [], the plan's premium and contract",
          sig4 is not None and len(pend4) == 1 and pend4[0]["passed"] and e4.get("filters") == []
          and abs(e4.get("entry_mark", 0) - float(sig4.entry_premium)) < 1e-9 and e4.get("strike") == 702.0,
          f"sig={sig4 is not None} pend={pend4[:1]} e4={e4}")

    # ── S5 parity with exit_engine._evaluate_park ──────────────────────────
    import execution.exit_engine as EE
    eng = EE.ExitEngine()
    s_now, s_scr = EE.now_et, PP.stop_close_read

    def run_both(path_, side="call", sym="QQQ", lvl=None, e=2.0):
        """path_: [(datetime, mark, |delta|, stop_close or None)] -> (shadow (i, reason), engine (i, reason))."""
        rec = {"shadow_id": "x", "symbol": sym, "side": side, "entry_mark": e, "stop_level": lvl, "armed": False,
               "mfe": e}
        tr = {"trade_id": "parity-%s-%d" % (sym, len(path_)), "symbol": sym, "strategy": "PARK", "option_side": side,
              "entry_premium": e, "contracts": 5, "park_stop_level": lvl, "max_premium_seen": 0.0}
        a = b = None
        s_w = PS._write
        PS._write = lambda *x, **y: None
        try:
            for i, (t, mk, d, sc) in enumerate(path_):
                PP.stop_close_read = (lambda s, n, _sc=sc: _sc if _sc is not None else "no completed 1m bar today")
                if a is None:
                    w = PS.decide(rec, mk, d, t)
                    if w:
                        a = (i, w.split(":")[0].split("_")[0] + "_" + w.split(":")[0].split("_")[1])
                if b is None:
                    EE.now_et = (lambda _t=t: _t)
                    tr["current_delta"] = d
                    dec = eng._evaluate_park(tr, mk)
                    if dec.should_exit:
                        r = dec.exit_reason
                        b = (i, r.split(":")[0].split("_")[0] + "_" + r.split(":")[0].split("_")[1])
        finally:
            PS._write = s_w
            EE.now_et, PP.stop_close_read = s_now, s_scr
        return a, b

    paths = {
        "lock": [(T(11, 5), 2.5, 0.5, None), (T(11, 20), 3.3, 0.6, None), (T(11, 40), 2.6, 0.5, None),
                 (T(12, 0), 2.39, 0.5, None), (T(12, 5), 2.2, 0.5, None)],
        "delta": [(T(11, 5), 2.1, 0.5, None), (T(11, 29), 1.0, 0.2, None), (T(11, 30), 1.0, 0.25, None)],
        "close": [(T(11, 5), 2.1, 0.5, None), (T(15, 44), 2.2, 0.5, None), (T(15, 45), 2.25, 0.5, None)],
        "x1": [(T(11, 5), 2.1, 0.5, ("11:04", 702.0)), (T(11, 10), 1.9, 0.5, ("11:09", 700.9)),
               (T(11, 15), 1.5, 0.5, ("11:14", 700.0))],
        "hold": [(T(11, 5), 2.1, 0.5, None), (T(13, 0), 2.4, 0.5, None), (T(15, 44), 2.3, 0.45, None)],
    }
    res = {k: run_both(v, lvl=(700.5 if k == "x1" else None)) for k, v in paths.items()}
    check("S5 parity with _evaluate_park on the same ticks: lock, delta floor, 15:45 close, X1 and hold exit on the same "
          "tick with the same reason class",
          res["lock"][0] == res["lock"][1] == (3, "park_lock") and res["delta"][0] == res["delta"][1] == (2, "park_delta")
          and res["close"][0] == res["close"][1] == (2, "park_close") and res["x1"][0] == res["x1"][1] == (2, "park_stop")
          and res["hold"][0] is None and res["hold"][1] is None, f"{res}")

    # ── S6 scored at the mark ──────────────────────────────────────────────
    PS.reset()
    clear()
    rec = {"shadow_id": "S6-%s" % EXP, "day": EXP, "symbol": "QQQ", "is_index": True, "direction": "long",
           "side": "call", "filters": ["c8_first_hour_extended"], "streamer_symbol": ".S6C700", "entry_mark": 2.0,
           "contracts": 5, "stop_level": None, "ts_entry": T(11, 1).timestamp(), "armed": False, "mfe": 2.0,
           "last_mark": 2.0, "unread": 0, "traded": None, "trade_id": None}
    PS._STATE.update(day=EXP, restored=True)
    PS._STATE["open"][rec["shadow_id"]] = rec
    for t, b_, a_ in ((T(11, 20), 3.28, 3.32), (T(11, 50), 2.38, 2.42)):
        set_mark(".S6C700", b_, a_, 0.6, t)
        PS.pass_(t)
    x6 = (rows("shadow_exit") or [{}])[-1]
    arm6 = rows("shadow_armed")
    rec7 = dict(rec, shadow_id="S6b-%s" % EXP, streamer_symbol=".S6C701", armed=False, mfe=2.0, last_mark=None)
    PS._STATE["open"][rec7["shadow_id"]] = rec7
    set_mark(".S6C701", 2.08, 2.12, 0.5, T(15, 30))
    PS.pass_(T(15, 30))
    PS.pass_(T(15, 45, 5))                                      # the 15:30 row is now > 120 s old: unread
    x6b = [r for r in rows("shadow_exit") if r.get("shadow_id") == rec7["shadow_id"]]
    x6b = x6b[0] if x6b else {}
    check("S6 at the mark: lock exit 2.40, ret +0.20, pnl 0.40 x 5 x 100, mfe 3.30, giveback 0.90 x 5 x 100, one "
          "armed row; a 15:45 tick with no fresh mark exits at the last fresh mark, mark_stale",
          x6.get("kind") == "lock" and abs(x6.get("exit_mark", 0) - 2.40) < 1e-9 and abs(x6.get("ret", 0) - 0.2) < 1e-6
          and abs(x6.get("pnl_usd", 0) - 200.0) < 1e-6 and abs(x6.get("mfe_mark", 0) - 3.30) < 1e-9
          and abs(x6.get("giveback_usd", 0) - 450.0) < 1e-6 and len(arm6) == 1 and x6.get("traded") == 0
          and x6b.get("kind") == "close" and x6b.get("mark_stale") is True and abs(x6b.get("exit_mark", 0) - 2.10) < 1e-9
          and x6b.get("ticks_unread") == 1, f"x6={x6} arm={len(arm6)} x6b={x6b}")

    # ── S7 traded ──────────────────────────────────────────────────────────
    from database.trade_logger import get_trade_logger
    dbp = get_trade_logger().db_path
    res7 = {}
    for with_row in (True, False):
        PS.reset()
        clear()
        c = sqlite3.connect(dbp)
        c.execute("DELETE FROM trades WHERE strategy='PARK'")
        if with_row:
            et = T(11, 1, 20).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            c.execute("INSERT INTO trades (trade_id, strategy, entry_time, paper_trade, entry_premium, contracts) "
                      "VALUES (?,?,?,?,?,?)", ("T7-PARK", "PARK", et, 1, 2.0, 5))
        c.commit()
        c.close()
        r = dict(rec, shadow_id="S7-%s" % EXP, filters=[], streamer_symbol=".S7C700", armed=False, mfe=2.0)
        PS._STATE.update(day=EXP, restored=True)
        PS._STATE["open"][r["shadow_id"]] = r
        set_mark(".S7C700", 2.0, 2.04, 0.5, T(11, 2))
        PS.pass_(T(11, 2))
        set_mark(".S7C700", 2.0, 2.04, 0.5, T(15, 45))
        PS.pass_(T(15, 45))
        res7[with_row] = (len(rows("shadow_traded")), (rows("shadow_exit") or [{}])[-1])
    check("S7 traded: today's PARK row -> one shadow_traded, exit traded 1 with its trade_id; no row -> traded 0",
          res7[True][0] == 1 and res7[True][1].get("traded") == 1 and res7[True][1].get("trade_id") == "T7-PARK"
          and res7[False][0] == 0 and res7[False][1].get("traded") == 0, f"{res7}")

    # ── S8 one per session, superseded ─────────────────────────────────────
    PS.reset()
    clear()
    write_feed("QQQ", session(700.0, 702.1, 703.0, 703.0, ib_hi=702.5), 699.0)
    for t in ((11, 1, 5), (11, 1, 20)):
        Park().generate_signal(price_now=703.0, now_et="11:01", chain=Chain("QQQ", 703.0), prior_close=None, day=DAY,
                               symbol="QQQ")
        PS.pass_(T(*t))
    n_ent_a = len(rows("shadow_entry"))

    class _Ready:
        direction, side, move_pct, gap, spot = "long", "call", 0.3, 1.0, 703.0
        contract, premium, bid, ask, stop = k703, 1.22, 1.19, 1.25, {"level": 701.0}
    PS.note_fire(_Ready(), symbol="QQQ", day=DAY)
    PS.pass_(T(11, 2, 0))
    ex8 = rows("shadow_exit")
    en8 = rows("shadow_entry")
    check("S8 the same refusal on two ticks opens ONE shadow; a later READY closes it superseded (no $) and opens the "
          "passed one", n_ent_a == 1 and len(ex8) == 1 and ex8[0].get("kind") == "superseded"
          and ex8[0].get("pnl_usd") is None and len(en8) == 2 and en8[-1].get("filters") == [],
          f"entries={n_ent_a}/{len(en8)} exits={ex8}")

    # ── S9 restart ─────────────────────────────────────────────────────────
    PS.reset()
    clear()
    prev = dict(rec, shadow_id="OLD-2026-10-27", day="2026-10-27")
    PS._write("shadow_entry", {k: v for k, v in prev.items() if k not in ("armed", "mfe", "last_mark", "unread",
                                                                          "traded", "trade_id")})
    r9 = dict(rec, shadow_id="S9-%s" % EXP, streamer_symbol=".S9C700")
    PS._write("shadow_entry", {k: v for k, v in r9.items() if k not in ("armed", "mfe", "last_mark", "unread",
                                                                        "traded", "trade_id")})
    PS._write("shadow_armed", {"shadow_id": r9["shadow_id"], "mark": 3.3})
    PS.reset()                                                  # a fresh process
    set_mark(".S9C700", 2.36, 2.40, 0.5, T(12, 0))
    PS.pass_(T(12, 0))
    x9 = {r["shadow_id"]: r for r in rows("shadow_exit")}
    check("S9 restart: today's open shadow resumes armed and exits on the lock; an earlier day's is closed unscored",
          x9.get(r9["shadow_id"], {}).get("kind") == "lock" and x9.get("OLD-2026-10-27", {}).get("kind") == "unscored"
          and x9.get("OLD-2026-10-27", {}).get("pnl_usd") is None, f"{x9}")

    # ── S10 never raises ───────────────────────────────────────────────────
    errs = []
    try:
        PS.reset()
        clear()
        r10 = dict(rec, shadow_id="S10-%s" % EXP, streamer_symbol=".S10C700")
        PS._STATE.update(day=EXP, restored=True)
        PS._STATE["open"][r10["shadow_id"]] = r10
        os.rename(FEED, FEED + ".gone")
        PS.pass_(T(12, 0))
        unread = r10.get("unread")
        os.rename(FEED + ".gone", FEED)
        os.environ["OT_COUNTERFACTUAL_DIR"] = os.path.join(_TD, "t.db")     # a file, not a dir: unwritable
        PS.note_refused(object(), symbol=None, day=None, filters=None, chain=None)
        PS._STATE["pending"].append({"garbage": True})
        PS.pass_(T(12, 1))
        PS.pass_(None)
    except Exception as exc:                                    # noqa: BLE001
        errs.append(repr(exc))
        unread = None
    finally:
        os.environ["OT_COUNTERFACTUAL_DIR"] = CF
        if os.path.exists(FEED + ".gone"):
            os.rename(FEED + ".gone", FEED)
    check("S10 never raises: no feed store (unread counted), an unwritable dir, garbage facts and prep",
          not errs and unread == 1, f"errs={errs} unread={unread}")

    # ── S11 infeasible ─────────────────────────────────────────────────────
    PS.reset()
    clear()

    class _P11:
        direction, side, move_pct, gap, spot = "short", "put", -0.3, -1.0, 700.0
        contract = premium = bid = ask = stop = None
    PS.note_refused(_P11(), symbol="QQQ", day=DAY, filters=["c8_first_hour_extended"], chain=None)
    PS.pass_(T(11, 1, 30))
    check("S11 no chain: one shadow_infeasible, no entry",
          len(rows("shadow_infeasible")) == 1 and not rows("shadow_entry"), f"{rows()}")

    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print(f"GREEN — PARK fires refused by a filter and fires that passed are shadowed at the mark under today's exits, "
          f"record only (S1-S11)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
