#!/usr/bin/env python3
"""
tests/check_orb_1m_canonical.py  v5.0
v5.0  2026-12-15  OTV5 r201 (ORP.4; REC-20261215-3) — THE OPENING RANGE IS THE FIVE 1m BARS; THE 09:30 5m BAR IS ONLY THEIR
      BACKUP; NOTHING COMPARES THE TWO; NO RANGE BY 09:40 ET PAGES ONE CRITICAL.

2026-12-15 QQQ: the 09:30 5m bar read H 639.23 L 636.17 and its five 1m bars H 639.23 L 636.15 (the 09:33 bar's low,
~150 shares the 5m bar and dxFeed's day low never carried). analysis/opening_tape.problem() called that "a partial
capture", get_orb_range returned INCOMPLETE on every tick, and Runaway and PARK read "opening range not established
yet" from 09:35:05 to 16:06:51 ET. The operator, 2026-12-15: "the 1-minute candle is canonical ... Nothing compares
the 5m bar against the 1m bars or blocks on a mismatch, ever"; amended: "the 5m candle is a BACKUP, used only when
the 1m candles can't be had". The fixture is QQQ's real 12-15 bars from the S3 warehouse (raw/candles, pushed
14:35:29 UTC), served through a fake fetch_candles with the clock pinned.

  O1  12-15 QQQ replay: at 09:35:05 ET get_orb_range is ESTABLISHED from the five 1m bars, H 639.23 L 636.15,
      "source": "1m", with a record-only note naming the 5m bar's 636.17; the ORB engine loads it and admission
      (position_manager.decide) no longer refuses RunawayContinuation or PARK at "orb_range"; the feed rescue
      re-pulls nothing on that store
  O2  1m present -> 1m used: a clean day (5m agreeing) is ESTABLISHED from the 1m bars at 09:35:05, no note
  O3  1m missing -> 5m used: the 09:32 1m bar missing -> IN_PROGRESS at 09:35:20, ESTABLISHED from the closed 09:30 5m
      row at 09:35:30 ("source": "5m", the reason names 09:32); a 5m row with no later 5m row is not used (INCOMPLETE)
  O4  both missing -> alert: no 1m bars and no 09:30 5m row -> not ESTABLISHED (EXPIRED); main._or_backstop sends nothing at 09:39,
      ONE page at 09:40 that notifications/alert_route.is_critical calls critical, none on later ticks, none outside
      RTH; handle_session_reset keeps calling get_orb_range every tick until it is ESTABLISHED
  O5  1m later: a 5m-sourced range is corrected to the five 1m bars by _verify_official_print when no entry has
      been booked today, and KEPT (engine unchanged, "differs-frozen") when one has
  O6  main._fetch_orb_range: the printed "source 5m" line is recorded (_or_source_today) and a "source 1m" line too

Born red on r200 6a3ecda at O1-O6 (run 2026-12-16): O1 INCOMPLETE "disagrees"; O2 IN_PROGRESS at 09:35:05 (SETTLE_S
10 s); O3 never ESTABLISHED from the 5m backup; O4-O6 main has no _OR_BACKSTOP / _OR_SOURCE.
Run:  python3 tests/check_orb_1m_canonical.py
"""
import asyncio
import json
import os
import sqlite3
import sys
import tempfile
import types
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ET = ZoneInfo("America/New_York")
FAILED = []
DAY = "2026-12-15"

# QQQ 2026-12-15, S3 raw/candles/dt=2026-12-15/sym=QQQ (interval=1m object 1797345240000, interval=5m 1797345000000
# and 1797345300000): (hh:mm, open, high, low, close)
Q_1M = [("09:30", 637.32, 638.66, 637.32, 638.23), ("09:31", 638.38, 639.23, 637.84, 638.17),
        ("09:32", 638.16, 638.539, 636.5, 636.938), ("09:33", 637.1125, 637.6085, 636.15, 636.15),
        ("09:34", 636.18, 637.43, 636.18, 637.282)]
Q_1M_0935_FORMING = ("09:35", 637.29, 637.40, 637.10, 637.20)        # the 09:35 row a few seconds in
Q_5M_0930 = ("09:30", 637.32, 639.23, 636.17, 637.282)
Q_5M_0935_FORMING = ("09:35", 637.29, 637.40, 637.10, 637.20)
PRIOR_5M = ("2026-12-14", "09:30", 644.0, 645.769, 641.01, 645.0)    # 12-14's range as the carried prior


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILED.append(name.split()[0])


def _ts(day, hm):
    return datetime.strptime(f"{day} {hm}", "%Y-%m-%d %H:%M").replace(tzinfo=ET)


def _frame(rows, day=DAY):
    import pandas as pd
    if not rows:
        return None
    idx, data = [], []
    for r in rows:
        d, (hm, o, h, l, c) = (r[0], r[1:]) if len(r) == 6 else (day, r)
        idx.append(_ts(d, hm))
        data.append({"open": o, "high": h, "low": l, "close": c, "volume": 1.0})
    return pd.DataFrame(data, index=pd.DatetimeIndex(idx))


def _resolve(m1, m5, hh, mm, ss):
    import analysis.get_orb_range as G
    frames = {"1m": _frame(m1), "5m": _frame(m5)}
    G.fetch_candles = lambda sym, iv, n: frames[iv]
    return G.resolve_orb_range("QQQ", now=datetime(2026, 12, 15, hh, mm, ss, tzinfo=ET))


def o1():
    r = _resolve(Q_1M + [Q_1M_0935_FORMING], [PRIOR_5M, Q_5M_0930, Q_5M_0935_FORMING], 9, 35, 5)
    est = (r["status"] == "ESTABLISHED" and r.get("source") == "1m" and r["high"] == 639.23 and r["low"] == 636.15
           and r["date"] == DAY and "636.17" in (r.get("note") or "") and "record only" in (r.get("note") or ""))
    # the engine loads it and admission stops refusing at orb_range
    from analysis import orb_engine as OE
    from execution import position_manager as PM
    tmp = tempfile.mkdtemp(prefix="orb1m_")
    path = os.path.join(tmp, "orb_range.json")
    with open(path, "w") as f:
        json.dump(r, f)
    real_file, real_now = OE.ORB_RANGE_FILE, OE.now_et
    OE.ORB_RANGE_FILE = path
    OE.now_et = lambda: datetime(2026, 12, 15, 9, 35, 5, tzinfo=ET)
    try:
        eng = OE.ORBEngine()
        eng._load_range_from_file()
        d = eng.data
        loaded = (d.orb_high == 639.23 and d.orb_low == 636.15 and d.state == OE.ORBState.WAITING_FOR_BREAK)
    finally:
        OE.ORB_RANGE_FILE, OE.now_et = real_file, real_now
    gates = {}
    for strat in ("RunawayContinuation", "PARK"):
        f = PM.Facts(strategy=strat, now_et=(9, 36), trading_day=True,
                     orb_established=bool(d.orb_high and d.orb_low), cap_intact=True)
        gates[strat] = PM.decide(f).gate
    admitted = all(g != "orb_range" for g in gates.values())
    # the feed rescue pulls nothing on this store
    from data import candle_feed as cf
    feed = cf.CandleFeed.__new__(cf.CandleFeed)
    feed._orb_rescue = []
    feed.dx_symbol = "QQQ"
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE candles (symbol TEXT, interval TEXT, ts_epoch_ms INTEGER, high REAL, low REAL)")
    for iv, rows in (("1m", Q_1M), ("5m", [Q_5M_0930])):
        for hm, o, h, l, c in rows:
            con.execute("INSERT INTO candles VALUES (?,?,?,?,?)",
                        (cf.INSTRUMENT, iv, int(_ts(DAY, hm).timestamp() * 1000), h, l))
    feed.store = types.SimpleNamespace(conn=con)
    calls = []

    class S:
        async def unsubscribe_candle(self, sym, tf): calls.append(("unsub", tf))
        async def subscribe_candle(self, syms, tf, start_time=None, extended_trading_hours=None): calls.append(tf)

    pulled = asyncio.run(feed._maybe_rescue_opening_range(S(), now=datetime(2026, 12, 15, 9, 36, 5, tzinfo=ET)))
    check("O1 12-15 QQQ replay: ESTABLISHED at 09:35:05 from the five 1m bars 636.15-639.23 (source 1m, the 5m "
          "636.17 a record-only note); the engine loads it; Runaway and PARK pass the orb_range gate; no re-pull",
          est and loaded and admitted and pulled is False and calls == [],
          f"{r['status']} {r.get('source')} {r['low']}/{r['high']} note={r.get('note')!r} reason={r.get('reason')!r} "
          f"| engine {d.orb_low}/{d.orb_high} {d.state} | gates={gates} | pulled={pulled} {calls}")


def o2():
    m5 = ("09:30", 637.32, 639.23, 636.15, 637.282)        # the 5m row agreeing with the 1m bars
    r = _resolve(Q_1M + [Q_1M_0935_FORMING], [PRIOR_5M, m5, Q_5M_0935_FORMING], 9, 35, 5)
    check("O2 1m present -> 1m used: ESTABLISHED at 09:35:05, source 1m, 636.15-639.23, no note",
          r["status"] == "ESTABLISHED" and r.get("source") == "1m" and r["low"] == 636.15 and r["high"] == 639.23
          and not r.get("note"), f"{r['status']} {r.get('source')} {r['low']}/{r['high']} note={r.get('note')!r}")


def o3():
    short = [b for b in Q_1M if b[0] != "09:32"] + [Q_1M_0935_FORMING]
    a = _resolve(short, [PRIOR_5M, Q_5M_0930, Q_5M_0935_FORMING], 9, 35, 20)
    b = _resolve(short, [PRIOR_5M, Q_5M_0930, Q_5M_0935_FORMING], 9, 35, 30)
    c = _resolve(short, [PRIOR_5M, Q_5M_0930], 9, 36, 0)
    check("O3 1m missing -> 5m used: 09:32 missing -> IN_PROGRESS at 09:35:20, ESTABLISHED from the closed 09:30 5m row "
          "at 09:35:30 (source 5m, 636.17-639.23, reason names 09:32); no later 5m row -> INCOMPLETE",
          a["status"] == "IN_PROGRESS" and b["status"] == "ESTABLISHED" and b.get("source") == "5m"
          and b["low"] == 636.17 and b["high"] == 639.23 and "09:32" in (b.get("reason") or "")
          and c["status"] == "INCOMPLETE",
          f"a={a['status']} b={b['status']} {b.get('source')} {b['low']}/{b['high']} {b.get('reason')!r} "
          f"c={c['status']}")


def o4():
    import main as M
    from notifications import alert_route as AR
    r = _resolve(None, [PRIOR_5M], 9, 40, 0)
    sent = []
    M.get_alert_manager = lambda: types.SimpleNamespace(_send=lambda m, *a, **k: sent.append(m) or True)
    clock = [datetime(2026, 12, 15, 9, 39, 30, tzinfo=ET)]
    M.now_et = lambda: clock[0]
    real_rth = M.is_rth
    saved = {k: getattr(M, k) for k in ("_fetch_orb_range", "_verify_official_print", "get_orb_engine",
                                        "get_risk_manager", "get_alert_manager", "now_et")}
    rth = [True]
    M.is_rth = lambda *a, **k: rth[0]
    try:
        M._OR_BACKSTOP["paged"] = ""
        M._OR_INCOMPLETE.update(day="", reason="", paged="", since=0.0)
        a = M._or_backstop(False)
        clock[0] = datetime(2026, 12, 15, 9, 40, 5, tzinfo=ET)
        b = M._or_backstop(False)
        c = M._or_backstop(False)
        clock[0] = datetime(2026, 12, 15, 10, 30, 0, tzinfo=ET)
        d = M._or_backstop(False)
        n_paged = len(sent)
        first_text = sent[0] if sent else ""
        crit = bool(sent) and AR.is_critical("MSG", sent[0])
        M._OR_BACKSTOP["paged"] = ""
        rth[0] = False
        e = M._or_backstop(False)                          # outside RTH: nothing
        rth[0] = True
        f = M._or_backstop(True)                           # established: nothing
        # handle_session_reset retries get_orb_range every tick while not established
        fetches = []
        M._fetch_orb_range = lambda *a, **k: fetches.append(1) or False
        M._verify_official_print = lambda *a, **k: ""
        M.get_orb_engine = lambda: types.SimpleNamespace(reset_for_session=lambda: None)
        M.get_risk_manager = lambda: types.SimpleNamespace(reset_session=lambda: None)
        st = types.SimpleNamespace(session_reset_done=True, orb_reset_done=True, orb_range_established_today=False)
        M._OR_BACKSTOP["paged"] = ""
        sent.clear()
        clock[0] = datetime(2026, 12, 15, 9, 41, 0, tzinfo=ET)
        import main as _m
        real_dt = _m.datetime

        class _Clock(real_dt):
            @classmethod
            def now(cls, tz=None):
                return clock[0]
        _m.datetime = _Clock
        try:
            for _ in range(3):
                M.handle_session_reset(st)
        finally:
            _m.datetime = real_dt
    finally:
        M.is_rth = real_rth
        for k, v in saved.items():
            setattr(M, k, v)
    check("O4 both missing -> not ESTABLISHED (EXPIRED: no tape of today at all); _or_backstop: nothing at 09:39, ONE page at 09:40 (critical by "
          "alert_route.is_critical), none on later ticks, none outside RTH or once established; handle_session_reset "
          "retries get_orb_range every tick and pages once",
          r["status"] in ("INCOMPLETE", "EXPIRED") and a is False and b is True and c is False and d is False and n_paged == 1
          and crit and first_text.startswith("\U0001F6A8") and "NO OPENING RANGE" in first_text and e is False and f is False
          and len(fetches) == 3 and len(sent) == 1,
          f"status={r['status']} a..f={a, b, c, d, e, f} paged={n_paged} crit={crit} fetches={len(fetches)} "
          f"sent_after_reset={len(sent)}")


def o5():
    import main as M
    from analysis import orb_engine as OE
    clock = [datetime(2026, 12, 15, 9, 36, 5, tzinfo=ET)]
    M.now_et = lambda: clock[0]
    df1 = _frame(Q_1M + [("09:35", 637.29, 637.67, 636.21, 636.445)])
    out = {}
    for label, entered in (("free", 0), ("used", 1)):
        eng = OE.ORBEngine()
        eng._data.orb_high, eng._data.orb_low = 639.23, 636.17
        eng._data.orb_width = round(639.23 - 636.17, 4)
        eng._data.state = OE.ORBState.WAITING_FOR_BREAK
        M.get_orb_engine = lambda e=eng: e
        M._OR_SOURCE.update(day=DAY, src="5m", why="test")
        import database.trade_logger as TL
        real_gtl = TL.get_trade_logger
        TL.get_trade_logger = lambda n=entered: types.SimpleNamespace(count_today=lambda s: n if s == "PARK" else 0)
        tmp = tempfile.mkdtemp(prefix="orb1m_")
        real_file = OE.ORB_RANGE_FILE
        OE.ORB_RANGE_FILE = os.path.join(tmp, "orb_range.json")
        try:
            st = types.SimpleNamespace(orb_range_established_today=True, _orb_print_day="")
            v = M._verify_official_print(st, df_1m=df1)
            written = os.path.exists(OE.ORB_RANGE_FILE) and json.load(open(OE.ORB_RANGE_FILE)).get("source")
        finally:
            TL.get_trade_logger = real_gtl
            OE.ORB_RANGE_FILE = real_file
        out[label] = (v, eng.data.orb_low, eng.data.orb_high, written, M._OR_SOURCE["src"])
    ok = (out["free"][:3] == ("corrected", 636.15, 639.23) and out["free"][3] == "1m" and out["free"][4] == "1m"
          and out["used"][:3] == ("differs-frozen", 636.17, 639.23) and out["used"][3] is False)
    check("O5 1m later: a 5m-sourced 636.17 range is corrected to the 1m 636.15 when no entry is booked today "
          "(orb_range.json source 1m); KEPT at 636.17 (differs-frozen, file untouched) when one is",
          ok, f"{out}")


def o6():
    import main as M
    clock = [datetime(2026, 12, 15, 9, 35, 31, tzinfo=ET)]
    M.now_et = lambda: clock[0]
    M._OR_SOURCE.update(day="", src="", why="")
    M._or_note_source("ORB range [ESTABLISHED]: QQQ 2026-12-15 H=639.23 L=636.17 W=3.06 | source 5m | the five 1m "
                      "bars cannot be had: 1m bar(s) missing at 09:32")
    a = (M._or_source_today(), M._OR_SOURCE["why"])
    M._or_note_source("ORB range [ESTABLISHED]: QQQ 2026-12-15 H=639.23 L=636.15 W=3.08 | source 1m | record only: "
                      "the 09:30 5m bar (H 639.23 L 636.17) differs from the five 1m bars (H 639.23 L 636.15); the 1m "
                      "bars set the range")
    b = M._or_source_today()
    check("O6 main records the printed source: 5m (with its reason), then 1m",
          a[0] == "5m" and "09:32" in a[1] and b == "1m", f"a={a} b={b}")


def main():
    print("check_orb_1m_canonical")
    try:
        import pandas  # noqa: F401
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: {exc}")
        return 2
    for fn in (o1, o2, o3, o4, o5, o6):
        try:
            fn()
        except Exception as exc:                                # noqa: BLE001
            check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")
    print(f"\n{'ALL PASS' if not FAILED else 'FAILED: ' + ', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
