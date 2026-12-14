#!/usr/bin/env python3
"""
tests/check_overnight_record.py  v5.0
v5.0  2026-12-13  OTV5 r197 (OVN.1) — new. RECORD ONLY: THE DAY'S OVERNIGHT SESSION AND PREMARKET VWAP, ONCE, BEFORE THE
      OPEN (utils/overnight_record v5.0; main v5.52; REC-20261206-1).

  N1  STATIC: no broker / order / stream import; the feed store opened only ?mode=ro; main calls
      _overnight_record_pass in the pre-open branch (after run_analysis, before the rehearsal) and on the RTH tick
      right after _runaway_depth_pass (after the orders)
  N2  THE ROW: <SYM>_EXT 1m bars in [prior day 21:00, 09:15) -> high / low / open / close / volume / bars / coverage;
      premarket [04:00, 09:15) vwap = sum(typical x vol) / sum(vol); a bar at 20:59, 09:15 or a plain-QQQ bar is out
  N3  ONCE: nothing before 09:20; one row on the first pass at/after 09:20; later passes and a restart write nothing
      more; a first pass after 09:30 is late=true; nothing after 11:00 or on a weekend
  N4  NO BARS (SPX): bars 0, coverage 0, vwap None - still one row, ok true
  N5  NEVER RAISES: an unreadable feed store -> one row ok=false with why; an unwritable dir -> no raise
Born red on r196 (no utils/overnight_record.py).
Run:  python3 tests/check_overnight_record.py
"""
import ast
import json
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_overnight_record_")
FEED = os.path.join(_TD, "f.db")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_FEED_DB"] = FEED
os.environ["OT_COUNTERFACTUAL_DIR"] = os.path.join(_TD, "cf")
os.environ["OT_INSTRUMENT"] = "QQQ"
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    from utils import overnight_record as OV
except ImportError as exc:
    print(f"RED - utils/overnight_record missing: {exc}")
    sys.exit(1)


def D(d, h, m):
    return datetime(2026, 12, d, h, m, tzinfo=ET)


def feed(bars):
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, open REAL,"
              " high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    for sym, iv, t, o, h, l, cl, v in bars:
        c.execute("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", (sym, iv, int(t.timestamp() * 1000), o, h, l, cl, v))
    c.commit()
    c.close()


def rows():
    try:
        return [json.loads(x) for x in open(OV.path())]
    except FileNotFoundError:
        return []


def wipe():
    try:
        os.remove(OV.path())
    except FileNotFoundError:
        pass
    OV.reset()


# Monday 2026-12-14; prior day Sunday 12-13
BARS = [("QQQ_EXT", "1m", D(13, 20, 59), 1, 999, 0.1, 1, 5000),            # before 21:00: out
        ("QQQ_EXT", "1m", D(13, 21, 0), 500.0, 501.0, 499.5, 500.5, 100),
        ("QQQ_EXT", "1m", D(14, 2, 0), 500.5, 503.0, 500.0, 502.0, 200),
        ("QQQ_EXT", "1m", D(14, 4, 0), 502.0, 502.5, 501.5, 502.0, 300),     # premarket starts
        ("QQQ_EXT", "1m", D(14, 9, 14), 502.0, 504.0, 501.0, 503.0, 600),
        ("QQQ_EXT", "1m", D(14, 9, 15), 503.0, 600.0, 400.0, 503.0, 9999),   # 09:15: out
        ("QQQ_EXT", "5m", D(14, 3, 0), 1, 700, 1, 1, 1),                     # 5m: out
        ("QQQ", "1m", D(14, 5, 0), 1, 800, 1, 1, 1)]                          # plain symbol: out


def n1():
    src = open(os.path.join(ROOT, "utils", "overnight_record.py")).read()
    mods = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
    bad = [m for m in mods if any(x in m for x in ("tasty", "execution", "order", "dxlink", "streamer", "broker"))]
    m = open(os.path.join(ROOT, "main.py")).read()
    pre = m.find("_overnight_record_pass()                        # r197 (OVN.1): record only, pre-open")
    ra = m.rfind("_ctx = run_analysis(state)   # derives; trades nothing", 0, pre)
    reh = m.find("if _rehearsal_disabled():", pre)
    rth = ("_runaway_depth_pass(ctx)                            # r197 (RUN.13): record only, after the tick's orders\n"
           "            _overnight_record_pass()" in m)
    check("N1 static: no broker / stream import, ?mode=ro only, wired pre-open (after run_analysis, before the "
          "rehearsal) and after the RTH orders", not bad and "?mode=ro" in src and src.count("sqlite3.connect(") == 1
          and 0 < ra < pre < reh and pre - ra < 4000 and rth, f"bad={bad} ra={ra} pre={pre} reh={reh} rth={rth}")


def n2_n3():
    wipe()
    feed(BARS)
    OV.pass_(D(14, 9, 15))
    OV.pass_(D(14, 9, 19))
    none_early = rows() == []
    OV.pass_(D(14, 9, 20))
    OV.pass_(D(14, 9, 21))
    OV.reset()
    OV.pass_(D(14, 9, 25))                                  # a restart
    r = rows()
    ok_once = none_early and len(r) == 1
    x = r[0] if r else {}
    o, p = x.get("overnight", {}), x.get("premarket", {})
    tp = lambda h, l, c: (h + l + c) / 3.0
    vw = (tp(502.5, 501.5, 502.0) * 300 + tp(504.0, 501.0, 503.0) * 600) / 900
    ok_row = (x.get("ok") is True and x.get("late") is False and x.get("store_symbol") == "QQQ_EXT"
              and o.get("bars") == 4 and o.get("high") == 504.0 and o.get("low") == 499.5 and o.get("open") == 500.0
              and o.get("close") == 503.0 and o.get("volume") == 1200.0 and o.get("expected_minutes") == 735
              and abs(o.get("coverage") - round(4 / 735, 4)) < 1e-12
              and p.get("bars") == 2 and p.get("volume") == 900.0 and abs(p.get("vwap") - round(vw, 4)) < 1e-9
              and x.get("overnight_window") == [D(13, 21, 0).isoformat(), D(14, 9, 15).isoformat()])
    check("N2 the row: 4 overnight bars (20:59, 09:15, 5m and plain-symbol bars out), high 504 low 499.5 open 500 "
          "close 503 volume 1200 of 735 min; premarket vwap = typical x vol over 2 bars", ok_row, json.dumps(x)[:600])
    wipe()
    OV.pass_(D(14, 9, 45))
    late = rows()
    wipe()
    OV.pass_(D(14, 11, 0))
    OV.pass_(D(12, 9, 25))                                  # Saturday
    check("N3 once: none before 09:20, one at 09:20, none on later passes or after a restart; a first pass at 09:45 "
          "is late=true; nothing from 11:00 or on a weekend",
          ok_once and len(late) == 1 and late[0]["late"] is True and rows() == [], f"once={ok_once} late={late}")


def n4():
    wipe()
    feed([])
    OV.pass_(D(14, 9, 20))
    r = rows()
    check("N4 no bars (SPX): one row, ok true, bars 0, coverage 0, vwap None",
          len(r) == 1 and r[0]["ok"] and r[0]["overnight"]["bars"] == 0 and r[0]["overnight"]["coverage"] == 0.0
          and r[0]["premarket"]["vwap"] is None, json.dumps(r)[:300])


def n5():
    wipe()
    os.remove(FEED)
    open(FEED, "w").write("not a database")
    errs = []
    try:
        OV.pass_(D(14, 9, 20))
    except Exception as exc:                                    # noqa: BLE001
        errs.append(repr(exc))
    r = rows()
    old = os.environ["OT_COUNTERFACTUAL_DIR"]
    os.environ["OT_COUNTERFACTUAL_DIR"] = "/proc/nope/cf"
    OV.reset()
    try:
        OV.pass_(D(14, 9, 20))
        OV.pass_("garbage")
    except Exception as exc:                                    # noqa: BLE001
        errs.append(repr(exc))
    os.environ["OT_COUNTERFACTUAL_DIR"] = old
    check("N5 never raises: an unreadable store -> one row ok=false with why; an unwritable dir / a garbage clock -> "
          "no raise", not errs and len(r) == 1 and r[0]["ok"] is False and r[0].get("why"), f"errs={errs} r={r}")


logging.disable(logging.CRITICAL)
for fn in (n1, n2_n3, n4, n5):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__} raised", False, repr(exc))
print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
