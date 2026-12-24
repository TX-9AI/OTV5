#!/usr/bin/env python3
"""
tests/check_fade_l121_features.py  v5.0
v5.0  2026-12-24  OTV5 r221 (FADE.2; record only; lead L-121, study FADE_SKIP_L121_20261223) — new. THE 15:45 FADE ENTRY
      ROW CARRIES THE L-121 FEATURE READINGS AT 15:44 (utils/fade_record v5.1: l121_features, l121_skips,
      gex_from_records, _gex_local, _l121). The fixture tests/fade_l121_fixture.json holds two study sessions' own inputs
      (2026-12-23 up day: the study's day_1223 file; 2026-08-24 down day: its cache), relative bar times, the prior close,
      VIX 15:44, the study's gex, and the study's expected features (calls_1223.json / features.json).
  L1  THE STUDY'S NUMBERS: l121_features on each fixture session equals the study's dict exactly (x, prior, d, last_bar,
      n1m, F1_CLV, F2_LATE, F5_SIZE, F3_RSI, F7_ER5, F8_COIL + F8_parts, F9_MACD + F9_h, F4_GEX, F4_age_s, F6_UP); no bars
      or no prior -> None
  L2  l121_skips with the frozen B1 thresholds equals calls_1223.json's skip calls; L121_THRESHOLDS are the study's
      thresholds.json values; a missing feature -> None for that call
  L3  DRIVEN: the entry phase on a scratch feed store holding 12-23's SPX 1m bars 09:30..15:44, the prior 15:59 bar and
      VIX 15:44 writes an entry row whose "l121" block has the study's features and skip calls (rule fade_skip_l121_v1,
      vix1544, n1m 375); every r217 key of the row (side, strikes, variants) is unchanged
  L4  GEX from the box's own chain snapshot file: the newest 0DTE record at/before 15:45:00 (a 15:46 record and another
      expiry ignored) -> ratio / net / gross / pin / ts_et / age_s by the study's arithmetic (strikes within +-2%, OI > 0,
      gamma != 0); no file -> null; the row's features carry F4_GEX / F4_age_s from it
  L5  record only: no prior close -> a skip row without "l121"; the module still imports no order / broker module; no env
      / config / configure.sh key
Born red on r220 (no l121_features).
Run:  python3 tests/check_fade_l121_features.py
"""
import gzip
import json
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_fade_l121_")
FEED = os.path.join(_TD, "f.db")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_FEED_DB"] = FEED
os.environ["OT_COUNTERFACTUAL_DIR"] = os.path.join(_TD, "cf")
os.environ["OT_INSTRUMENT"] = "SPX"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


from utils import fade_record as FR                             # noqa: E402
from utils.time_utils import ET                                 # noqa: E402
from analysis import chain_snapshot as CS                       # noqa: E402

HAVE = hasattr(FR, "l121_features") and hasattr(FR, "_l121")
FIX = json.load(open(os.path.join(ROOT, "tests", "fade_l121_fixture.json")))
THRESH = {"F1_CLV": {"q33": 0.6121181598967452, "q67": 0.8008520903332788},
          "F2_LATE": {"q33": -0.01656404887404942, "q67": 0.04080393745612924},
          "F3_RSI": {"q33": 49.44775411796507, "q67": 56.90277708402375},
          "F5_SIZE": {"q33": 0.33020020083365165, "q67": 0.7057402160388078},
          "F7_ER5": {"q33": 0.07268150682109693, "q67": 0.16676776225224052}}


def m1_of(day):
    f = FIX[day]
    return [[f["t0"] + b[0]] + b[1:] for b in f["m1"]]


def same(a, b):
    return json.loads(json.dumps(a)) == json.loads(json.dumps(b))


def l1():
    ok = {}
    for day in ("2026-12-23", "2026-08-24"):
        f = FIX[day]
        got = FR.l121_features(m1_of(day), f["prior"], f["vix"], f["gex"])
        ok[day] = same(got, f["want"])
        if not ok[day]:
            print("    diff", day, {k: (got.get(k), f["want"].get(k)) for k in f["want"] if not same(got.get(k), f["want"][k])})
    none = FR.l121_features([], 1.0, 15.0) is None and FR.l121_features(m1_of("2026-12-23"), None, 15.0) is None
    check("L1 l121_features = the study's features exactly on 12-23 (up) and 08-24 (down); no bars / no prior -> None",
          all(ok.values()) and none, f"{ok} none {none}")


def l2():
    f = FIX["2026-12-23"]
    got = FR.l121_skips(FR.l121_features(m1_of("2026-12-23"), f["prior"], f["vix"], f["gex"]))
    g2 = FR.l121_skips(dict(FR.l121_features(m1_of("2026-12-23"), f["prior"], None, None)))
    check("L2 l121_skips with the frozen B1 thresholds = calls_1223.json; thresholds pinned; missing VIX / GEX -> None calls",
          got == f["want_skip"] and FR.L121_THRESHOLDS == THRESH and g2["F2_LATE"] is None and g2["F5_SIZE"] is None
          and g2["F4_GEX_NEG"] is None, f"{got} vs {f['want_skip']} | {g2}")


def store_1223(with_prior=True):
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
    f = FIX["2026-12-23"]
    for t, o, h, lo, cl in m1_of("2026-12-23"):
        c.execute("INSERT INTO candles VALUES ('SPX','1m',?,?,?,?,?,0)", (int(t * 1000), o, h, lo, cl))
    t1544 = ET.localize(datetime(2026, 12, 23, 15, 44)).timestamp()
    c.execute("INSERT INTO candles VALUES ('VIX','1m',?,?,?,?,?,0)", (int(t1544 * 1000), f["vix"], f["vix"], f["vix"],
                                                                       f["vix"]))
    if with_prior:
        tp = ET.localize(datetime(2026, 12, 22, 15, 59)).timestamp()
        c.execute("INSERT INTO candles VALUES ('SPX','1m',?,?,?,?,?,0)", (int(tp * 1000), f["prior"], f["prior"],
                                                                           f["prior"], f["prior"]))
    t45 = ET.localize(datetime(2026, 12, 23, 15, 45)).timestamp()
    c.execute("INSERT INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES ('.SPXW261223P7360',?,"
              "5.0,5.2)", (t45 - 10,))
    c.execute("INSERT INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES ('.X',?,1,1.1)",
              (t45 + 30,))                                   # the store flushed past 15:45
    c.commit()
    return c


def chain_file(recs):
    root = os.path.join(_TD, "chain")
    CS._OUT_ROOT = root
    d = os.path.join(root, "2026-12-23")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "SPX.jsonl.gz")
    if os.path.exists(p):
        os.remove(p)
    for r in recs:
        with gzip.open(p, "ab") as fh:
            fh.write((json.dumps(r) + "\n").encode())
    return p


def rec(ts, expiry="2026-12-23", S=7364.77, contracts=None):
    return {"ts_et": ts, "symbol": "SPX", "event": "chain_snapshot", "expiry": expiry, "underlying": S,
            "contracts": contracts if contracts is not None else [
                {"type": "C", "strike": 7365.0, "gamma": 0.01, "oi": 1000}, {"type": "P", "strike": 7360.0,
                                                                              "gamma": 0.008, "oi": 500},
                {"type": "P", "strike": 7000.0, "gamma": 0.5, "oi": 99999},            # outside +-2%: ignored
                {"type": "C", "strike": 7370.0, "gamma": 0.02, "oi": 0},               # OI 0: ignored
                {"type": "C", "strike": 7375.0, "gamma": 0.0, "oi": 300}]}             # gamma 0: ignored


def entry_row():
    c = store_1223()
    c.close()
    d = date(2026, 12, 23)
    cr = FR._conn()
    try:
        return FR._entry(cr, d, ET.localize(datetime(2026, 12, 23, 15, 45, 6)).timestamp(), force=False)
    finally:
        cr.close()


def l3():
    chain_file([])                                              # CS._OUT_ROOT -> scratch, no file written
    row = entry_row()
    f = FIX["2026-12-23"]
    l1 = (row or {}).get("l121") or {}
    want = dict(f["want"], F4_GEX=None, F4_age_s=None)
    check("L3 DRIVEN: the entry row's l121 block = the study's features (no chain file: F4 null) and skip calls; rule, "
          "vix1544, n1m 375; the r217 keys (side P, strikes, variants) unchanged",
          l1.get("rule") == "fade_skip_l121_v1" and same(l1.get("features"), want) and l1.get("n1m") == 375
          and l1.get("vix1544") == f["vix"] and l1.get("gex") is None
          and same({k: v for k, v in (l1.get("skip") or {}).items() if k != "F4_GEX_NEG"},
                   {k: v for k, v in f["want_skip"].items() if k != "F4_GEX_NEG"})
          and row.get("side") == "P" and set(row.get("v", {})) == {"A", "B", "C"} and row["spx1544"] == f["want"]["x"],
          f"{l1} | {sorted(row or {})}")


def l4():
    chain_file([rec("2026-12-23T15:35:10-05:00", S=7360.0), rec("2026-12-23T15:40:15-05:00"),
                rec("2026-12-23T15:40:30-05:00", expiry="2026-12-24"), rec("2026-12-23T15:46:00-05:00", S=7000.0)])
    t45 = ET.localize(datetime(2026, 12, 23, 15, 45)).timestamp()
    g = FR._gex_local(date(2026, 12, 23), t45)
    S = 7364.77
    c1, p1 = 0.01 * 1000 * 100 * S, -0.008 * 500 * 100 * S
    want = dict(ts_et="2026-12-23T15:40:15-05:00", age_s=285, underlying=S, n_strikes=2, net=c1 + p1,
                gross=abs(c1) + abs(p1), ratio=(c1 + p1) / (abs(c1) + abs(p1)), pin=7365.0)
    row = entry_row()
    l1 = (row or {}).get("l121") or {}
    none = FR._gex_local(date(2026, 12, 22), t45) is None
    check("L4 GEX from the box's chain snapshot file: the newest 0DTE record <= 15:45:00 (15:40:15; another expiry and "
          "15:46 ignored), the study's arithmetic, age 285 s; the row's F4_GEX / F4_age_s / gex carry it; no file -> None",
          same(g, want) and same(l1.get("gex"), want) and abs(l1["features"]["F4_GEX"] - want["ratio"]) < 1e-12
          and l1["features"]["F4_age_s"] == 285 and none, f"{g} | {want} | {l1.get('gex')} none {none}")


def l5():
    c = store_1223(with_prior=False)
    c.close()
    cr = FR._conn()
    try:
        row = FR._entry(cr, date(2026, 12, 23), ET.localize(datetime(2026, 12, 23, 15, 45, 6)).timestamp(), force=False)
    finally:
        cr.close()
    src = open(os.path.join(ROOT, "utils", "fade_record.py")).read()
    bad_imp = re.findall(r"^\s*(?:from|import)\s+(execution|data\.tasty|tastytrade|strategy|risk)\b", src, re.M)
    cfg = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    knob = re.findall(r"os\.environ[^\n]*|getenv[^\n]*", src)
    check("L5 no prior close -> a skip row with no l121; no order / broker import; no new env / configure.sh key",
          row.get("skip") == "no prior-session close bar" and "l121" not in row and not bad_imp
          and all("OT_COUNTERFACTUAL_DIR" in k for k in knob) and "L121" not in cfg, f"{row} {bad_imp} {knob}")


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised {type(exc).__name__}: {exc}", False)


def main():
    print("check_fade_l121_features")
    if not HAVE:
        for n in ("L1", "L2", "L3", "L4", "L5"):
            check(f"{n} (r221 L-121 features not present)", False, "r220")
        print("RED — no fade_record.l121_features")
        return 1
    for fn in (l1, l2, l3, l4, l5):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — the 15:45 fade entry row records the L-121 features at 15:44, exactly as the study computes them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
