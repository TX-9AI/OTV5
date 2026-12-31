#!/usr/bin/env python3
"""
tests/check_fade_1545_record.py  v5.1
v5.1  2026-12-30  OTV5 r246 (FADE.3) — F1 re-pointed, not dropped: the record's importers are main plus the paper-traded
      FADE that reuses its decision code read-only (strategy/fade.py, strategy/fade_plan.py, utils/fade_gate.py); every
      other F1 clause and F2-F7 unchanged.
v5.0  2026-12-23  OTV5 r217 (FADE.1) — new. RECORD ONLY: THE "15:45 TREND FADE" SPX 0DTE DEBIT SPREAD IS WRITTEN DOWN EVERY
      FULL SESSION ON THE SPX BOX, BY THE STUDY'S RULE AND PRICING, AND NEVER TRADED (utils/fade_record v5.0, main v5.63;
      lead L-120, study FADE_1545_L120_20261223).

  F1  STATIC: utils/fade_record imports no broker / order / stream / execution / strategy / risk module, opens the feed
      store once and only ?mode=ro, writes no SQL, reads no env but OT_COUNTERFACTUAL_DIR and no config but INSTRUMENT;
      nothing but main (and r246's FADE: strategy/fade, fade_plan, utils/fade_gate) imports it; main_loop calls _fade_record_pass exactly twice: right after _runaway_depth_pass(_hc_ctx)
      in the hard-close branch and right after _iv_rank_pass() in the observing branch
  F2  THE STUDY'S NUMBERS: four real sessions from the study (12-22 call, 10-15 put, 09-17 put with B != A, 11-25 call
      settling past the short strike) replayed from their stored quotes give the study's strikes, cost (long ask - short
      bid), payoff (clamp(intrinsic, 0, 15)), pnl, R and R1555 for A, B and C, exactly; strikes() on-strike and tie cases
  F3  PHASES, ONCE: nothing before 15:45:05; entry at the first pass from 15:45:05 once the store has flushed past 15:45;
      mark1555 from 15:55:05, settle from 16:00:05 (the official close not yet out), official on a later pass when the
      Summary carries it; repeated passes and a restart (reset) write nothing more; ts / sizes / age_s recorded
  F4  QUOTE RULES: the last VALID event at/before the instant (bid > ask, ask 0, NULL and NaN ignored; an event after the
      instant ignored; bid 0 kept); a leg older than 300 s -> "stale leg" for that variant only; cost <= 0 -> err;
      the store not flushed past 15:45 -> no row until DEFER_S, then a row with covered false and every variant err
  F5  SKIPS: the 13:00 half day, a holiday and a weekend write nothing; a QQQ box writes nothing; SPX equal to the prior
      close -> one skip row "equal" and no later phase; no prior-session bar -> skip; after a 13:00 day the prior close is
      its 12:59 bar
  F6  CATCH-UP: the next session's 09:20 pass writes the phases of a missed session with late true and the same numbers
      as the on-time run; with the official close already out at settle, pnl stays on the 15:59 close and pnl_official
      is the separate second payoff
  F7  NEVER RAISES: a missing feed store and an unwritable directory raise nothing (and write nothing)
Born red on r216 (no utils/fade_record.py).
Run:  python3 tests/check_fade_1545_record.py
"""
import ast
import json
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_fade_1545_")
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
    from utils import fade_record as FR
    from utils.time_utils import ET
except ImportError as exc:
    print(f"RED - utils/fade_record missing: {exc}")
    sys.exit(1)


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


def bar(c, sym, t, cl, o=None, h=None, lo=None):
    c.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,0)",
              (sym, "1m", int(round(t * 1000)), o if o is not None else cl, h if h is not None else cl,
               lo if lo is not None else cl, cl))


def quote(c, sym, t, bid, ask, bs=10.0, asz=12.0):
    c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price, bid_size, ask_size)"
              " VALUES (?,?,?,?,?,?)", (sym, t, bid, ask, bs, asz))


def rows(day=None):
    """The file's rows (of one session when day is given: a pass before 15:45:05 targets the PREVIOUS session, so a
    fixture without that session's data gets its catch-up skip row, which is the module working)."""
    try:
        out = [json.loads(x) for x in open(FR.path())]
    except FileNotFoundError:
        return []
    return [r for r in out if day is None or r.get("day") == day]


def wipe():
    try:
        os.remove(FR.path())
    except FileNotFoundError:
        pass
    FR.reset()


def run_day(d, times):
    for hms in times:
        FR.pass_(T(d, *hms))


ON_TIME = ((15, 45, 6), (15, 55, 6), (16, 0, 6))

# ── four real sessions from the study (cache/<day>.json: the legs' last 15:45 / 15:55 quotes; rows.json: the result) ──
GOLD = [
    {"day": "2026-12-22", "prev": "2026-12-21", "prior": 7348.54, "x": 7312.12, "st": 7315.88, "side": "C",
     "q45": {7310: [1797972298.7956753, 4.8, 4.9], 7315: [1797972299.0479553, 2.15, 2.25],
             7325: [1797972299.0478613, 0.3, 0.35], 7330: [1797972299.048121, 0.1, 0.15]},
     "q55": {7310: [1797972898.8074377, 4.1, 4.3], 7315: [1797972899.059765, 1.4, 1.45],
             7325: [1797972898.8078115, 0.05, 0.1], 7330: [1797972899.0597312, 0.0, 0.05]},
     "exp": {"A": [7310, 4.6, 5.88, 1.28, 0.278261, -0.103261], "B": [7310, 4.6, 5.88, 1.28, 0.278261, -0.103261],
             "C": [7315, 2.15, 0.88, -1.27, -0.590698, -0.348837]}},
    {"day": "2026-10-15", "prev": "2026-10-14", "prior": 7721.49, "x": 7748.29, "st": 7743.88, "side": "P",
     "q45": {7730: [1792093499.229768, 0.2, 0.25], 7735: [1792093498.5789163, 0.45, 0.5],
             7745: [1792093498.2288208, 2.45, 2.55], 7750: [1792093498.5787225, 4.8, 5.0]},
     "q55": {7730: [1792094099.229094, 0.05, 0.1], 7735: [1792094098.545676, 0.15, 0.25],
             7745: [1792094098.229829, 2.05, 2.15], 7750: [1792094098.545665, 4.8, 5.1]},
     "exp": {"A": [7750, 4.55, 6.12, 1.57, 0.345055, 0.043956], "B": [7750, 4.55, 6.12, 1.57, 0.345055, 0.043956],
             "C": [7745, 2.35, 1.12, -1.23, -0.523404, -0.138298]}},
    {"day": "2026-09-17", "prev": "2026-09-16", "prior": 7553.33, "x": 7642.42, "st": 7637.05, "side": "P",
     "q45": {7625: [1789674298.2788124, 0.05, 0.1], 7630: [1789674299.2795095, 0.1, 0.15],
             7640: [1789674299.2795806, 1.35, 1.4], 7645: [1789674298.2787492, 3.7, 3.8]},
     "q55": {7625: [1789674898.2802312, 0.0, 0.05], 7630: [1789674899.2790618, 0.0, 0.05],
             7640: [1789674899.279132, 0.6, 0.65], 7645: [1789674898.279801, 2.6, 2.65]},
     "exp": {"A": [7640, 1.35, 2.95, 1.6, 1.185185, -0.555556], "B": [7645, 3.7, 7.95, 4.25, 1.148649, -0.297297],
             "C": [7640, 1.35, 2.95, 1.6, 1.185185, -0.555556]}},
    {"day": "2026-11-25", "prev": "2026-11-24", "prior": 7202.45, "x": 7165.45, "st": 7182.73, "side": "C",
     "q45": {7165: [1795639499.0432642, 8.0, 8.2], 7170: [1795639499.0424516, 5.5, 5.6],
             7180: [1795639499.0424488, 2.55, 2.65], 7185: [1795639499.0428684, 1.8, 1.9]},
     "q55": {7165: [1795640099.045213, 19.7, 20.2], 7170: [1795640098.5585003, 15.1, 15.5],
             7180: [1795640098.5585272, 6.9, 7.3], 7185: [1795640099.0444129, 4.8, 5.0]},
     "exp": {"A": [7165, 5.65, 15.0, 9.35, 1.654867, 1.274336], "B": [7165, 5.65, 15.0, 9.35, 1.654867, 1.274336],
             "C": [7170, 3.8, 12.73, 8.93, 2.35, 1.736842]}},
]


def gold_store(g, flush=True, extra=None):
    d, p = date.fromisoformat(g["day"]), date.fromisoformat(g["prev"])
    c = store()
    bar(c, "SPX", ep(p, 15, 59), g["prior"])
    bar(c, "SPX", ep(d, 15, 44), g["x"])
    bar(c, "SPX", ep(d, 15, 59), g["st"])
    bar(c, "VIX", ep(d, 15, 44), 17.5)
    for key in ("q45", "q55"):
        for k, (t, b, a) in g[key].items():
            quote(c, FR.leg_symbol(d, g["side"], k), t, b, a)
    if flush:
        quote(c, ".SPX", ep(d, 15, 45, 1), 1, 1)
        quote(c, ".SPX", ep(d, 15, 55, 1), 1, 1)
    if extra:
        extra(c, d)
    c.commit()
    c.close()
    return d


def by_phase(day):
    out = {}
    for r in rows():
        if r.get("day") == day:
            out.setdefault(r["phase"], []).append(r)
    return out


def f1():
    src = open(os.path.join(ROOT, "utils", "fade_record.py")).read()
    tree = ast.parse(src)
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add(n.module or "")
    bad = [m for m in mods if any(x in m for x in ("tasty", "execution", "order", "dxlink", "streamer", "broker",
                                                     "strategy", "risk", "notifications", "requests", "urllib"))]
    sql_w = re.findall(r"\b(INSERT|UPDATE|DELETE|CREATE|DROP|REPLACE INTO)\b", src)
    envs = set(re.findall(r"os\.environ\.get\(\s*\"([A-Z_]+)\"", src)) | set(re.findall(r"os\.environ\[\s*\"([A-Z_]+)\"", src))
    cfg = set(re.findall(r"getattr\(\s*config\s*,\s*\"([A-Z_]+)\"", src)) | set(re.findall(r"\bconfig\.([A-Z_]+)", src))
    importers = []
    for dp, dn, fn in os.walk(ROOT):
        if "/.git" in dp or dp.startswith(os.path.join(ROOT, "tests")):
            continue
        for f in fn:
            if f.endswith(".py") and os.path.join(dp, f) != os.path.join(ROOT, "utils", "fade_record.py"):
                if "fade_record" in open(os.path.join(dp, f), errors="replace").read():
                    importers.append(os.path.relpath(os.path.join(dp, f), ROOT))
    m = open(os.path.join(ROOT, "main.py")).read()
    mt = ast.parse(m)
    ml = next(n for n in ast.walk(mt) if isinstance(n, ast.FunctionDef) and n.name == "main_loop")
    calls = [n for n in ast.walk(ml) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_fade_record_pass"]
    hc = ("_runaway_depth_pass(_hc_ctx)                    # r197 (RUN.13): record only, after the close work\n"
          "                _fade_record_pass()" in m)
    ob = ("_iv_rank_pass()                                 # r200 (IVR.1): record only, a background refresh\n"
          "                _fade_record_pass()" in m)
    check("F1  static: no broker / order / stream import, ?mode=ro once, no SQL write, env OT_COUNTERFACTUAL_DIR only, "
          "config INSTRUMENT only, main (+ r246 FADE) the only importers, wired twice (hard-close after the close work; observing "
          "after _iv_rank_pass)",
          not bad and "?mode=ro" in src and src.count("sqlite3.connect(") == 1 and not sql_w
          and envs == {"OT_COUNTERFACTUAL_DIR"} and cfg == {"INSTRUMENT"}
          and sorted(importers) == ["main.py", "strategy/fade.py", "strategy/fade_plan.py", "utils/fade_gate.py"]
          and len(calls) == 2 and hc and ob,
          f"bad={bad} sql={sql_w} env={envs} cfg={cfg} importers={importers} calls={len(calls)} hc={hc} ob={ob}")


def f2():
    errs = []
    for g in GOLD:
        wipe()
        d = gold_store(g)
        run_day(d, ON_TIME)
        ph = by_phase(g["day"])
        e, s = (ph.get("entry") or [{}])[0], (ph.get("settle") or [{}])[0]
        if e.get("side") != g["side"] or e.get("spx1544") != g["x"] or e.get("prior_close") != g["prior"]:
            errs.append((g["day"], "signal", e.get("side"), e.get("spx1544"), e.get("prior_close")))
            continue
        for v, (k, cost, pay, pnl, r, r55) in g["exp"].items():
            a = (s.get("v") or {}).get(v) or {}
            got = (a.get("K"), a.get("cost"), a.get("payoff"), a.get("pnl"),
                   None if a.get("R") is None else round(a["R"], 6), None if a.get("R1555") is None else round(a["R1555"], 6))
            if got[0] != k or any(x is None for x in got[1:]) or abs(got[1] - cost) > 1e-9 or abs(got[2] - pay) > 1e-9 \
                    or abs(got[3] - pnl) > 1e-9 or abs(got[4] - r) > 1e-6 or abs(got[5] - r55) > 1e-6:
                errs.append((g["day"], v, got, (k, cost, pay, pnl, r, r55)))
            ev = e["v"][v]
            if ev["long"].get("bid_size") != 10.0 or ev["short"].get("ask_size") != 12.0 or "age_s" not in ev["long"]:
                errs.append((g["day"], v, "sizes/age", ev))
    st = [FR.strikes(7310.0, "P"), FR.strikes(7310.0, "C"), FR.strikes(7312.5, "P"), FR.strikes(7312.5, "C"),
          FR.strikes(7312.49, "P")]
    want = [({"A": 7310, "B": 7310, "C": 7305}, True), ({"A": 7310, "B": 7310, "C": 7315}, True),
            ({"A": 7315, "B": 7315, "C": 7310}, False), ({"A": 7315, "B": 7310, "C": 7315}, False),
            ({"A": 7310, "B": 7315, "C": 7310}, False)]
    intr = [FR.intrinsic("P", 7310, 7290), FR.intrinsic("P", 7310, 7320), FR.intrinsic("P", 7310, 7300.5),
            FR.intrinsic("C", 7310, 7400), FR.intrinsic("C", 7310, 7316.25), FR.short_strike("P", 7310),
            FR.short_strike("C", 7310)]
    check("F2  the study's numbers: four real sessions give its strikes, cost, payoff, pnl, R and R1555 for A / B / C; "
          "on-strike and half-up tie strikes; intrinsic clamped to [0, 15]; 15 wide",
          not errs and st == want and intr == [15.0, 0.0, 9.5, 15.0, 6.25, 7295, 7325],
          f"errs={errs[:4]} st={st} intr={intr}")


def summary(c, t, day_id, prev_id, close, prev_close):
    c.execute("INSERT INTO session_summary (symbol, ts_epoch, day_id, prev_day_id, day_close_price, prev_day_close_price)"
              " VALUES ('SPX',?,?,?,?,?)", (t, day_id, prev_id, close, prev_close))


def f3():
    g = GOLD[0]
    wipe()
    d = gold_store(g)
    FR.pass_(T(d, 15, 44, 50))
    FR.pass_(T(d, 15, 45, 4))
    early = rows(g["day"]) == []
    FR.pass_(T(d, 15, 45, 6))
    FR.pass_(T(d, 15, 45, 21))
    FR.pass_(T(d, 15, 54, 0))
    after_entry = [r["phase"] for r in rows(g["day"])]
    FR.pass_(T(d, 15, 55, 6))
    FR.pass_(T(d, 16, 0, 6))
    FR.reset()
    FR.pass_(T(d, 16, 1, 0))                                 # a restart: nothing repeats
    before_off = [r["phase"] for r in rows(g["day"])]
    did = (d - date(1970, 1, 1)).days
    c = sqlite3.connect(FEED)
    summary(c, ep(d, 16, 2), did, did - 1, None, 7348.54)     # not yet published
    c.commit()
    FR.pass_(T(d, 16, 2, 30))
    nothing_yet = [r["phase"] for r in rows(g["day"])] == before_off
    summary(c, ep(d, 16, 3), did, did - 1, 7316.10, 7348.54)
    c.commit()
    c.close()
    FR.pass_(T(d, 16, 3, 30))
    FR.pass_(T(d, 16, 4, 30))
    FR.reset()
    FR.pass_(T(d, 16, 5, 30))
    ph = [r["phase"] for r in rows(g["day"])]
    off = by_phase(g["day"]).get("official", [{}])[0]
    s = by_phase(g["day"]).get("settle", [{}])[0]
    e = by_phase(g["day"]).get("entry", [{}])[0]
    exp_off = round(FR.intrinsic("C", 7310, 7316.10) - 4.6, 4)
    ok = (early and after_entry == ["entry"] and before_off == ["entry", "mark1555", "settle"] and nothing_yet
          and ph == ["entry", "mark1555", "settle", "official"] and s.get("official") is None
          and off.get("official", {}).get("close") == 7316.10 and off["official"]["src"] == "summary.day_close_price"
          and off["v"]["A"]["pnl_official"] == exp_off and "pnl" not in off["v"]["A"]
          and e.get("late") is False and e.get("event") == "fade_1545" and e.get("rule") == FR.RULE
          and e["v"]["A"]["long"]["ts"] == g["q45"][7310][0] and abs(e["v"]["A"]["long"]["age_s"] -
                                                                       round(ep(d, 15, 45) - g["q45"][7310][0], 3)) < 1e-9)
    # the next session's prev_day_close_price is the official close too
    wipe()
    d = gold_store(g)
    run_day(d, ON_TIME)
    c = sqlite3.connect(FEED)
    summary(c, ep(date(2026, 12, 23), 9, 0), did + 1, did, None, 7316.10)
    c.commit()
    c.close()
    FR.pass_(T(date(2026, 12, 23), 9, 20))
    off2 = by_phase(g["day"]).get("official", [{}])[0]
    ok2 = off2.get("official", {}).get("src") == "summary.prev_day_close_price" and off2.get("late") is True
    check("F3  phases once: nothing before 15:45:05; entry; mark1555 from 15:55:05; settle from 16:00:05; official when "
          "the Summary carries it (today's close or the next session's prev close); no repeat on passes or a restart",
          ok and ok2, f"early={early} after_entry={after_entry} before_off={before_off} ph={ph} off={off} off2={off2}")


def f4():
    g = GOLD[0]
    d = date.fromisoformat(g["day"])
    t45 = ep(d, 15, 45)
    L, S = FR.leg_symbol(d, "C", 7310), FR.leg_symbol(d, "C", 7325)

    def noise(c, dd):
        quote(c, L, t45 - 0.5, 5.0, 4.9)                  # bid > ask: ignored
        quote(c, L, t45 - 0.4, 0.0, 0.0)                  # ask 0: ignored
        quote(c, L, t45 - 0.3, None, 4.9)                 # bid NULL: ignored
        quote(c, L, t45 - 0.2, float("nan"), 4.9)         # NaN (stored NULL): ignored
        quote(c, L, t45 + 0.5, 0.1, 0.2)                  # after the instant: ignored
        quote(c, S, t45 - 0.1, 0.0, 0.35)                 # bid 0 kept: the short credits 0
        c.execute("DELETE FROM quote_series WHERE streamer_symbol=?", (FR.leg_symbol(dd, "C", 7330),))
        quote(c, FR.leg_symbol(dd, "C", 7330), t45 - 301, 0.1, 0.15)   # 301 s old: stale for C only
    wipe()
    gold_store(g, extra=noise)
    FR.pass_(T(d, 15, 45, 6))
    e = by_phase(g["day"]).get("entry", [{}])[0]
    a, c_ = e.get("v", {}).get("A", {}), e.get("v", {}).get("C", {})
    ok1 = (a.get("long", {}).get("ask") == 4.9 and a["long"]["bid"] == 4.8 and a.get("short", {}).get("bid") == 0.0
           and a.get("cost") == 4.9 and "err" not in a and c_.get("err") == "stale leg"
           and c_["short"]["age_s"] == 301.0)

    def neg(c, dd):
        quote(c, FR.leg_symbol(dd, "C", 7325), t45 - 0.05, 5.0, 5.1)   # short bid 5.0 > long ask 4.9 -> cost <= 0
    wipe()
    gold_store(g, extra=neg)
    FR.pass_(T(d, 15, 45, 6))
    e2 = by_phase(g["day"]).get("entry", [{}])[0]
    ok2 = str(e2.get("v", {}).get("A", {}).get("err", "")).startswith("cost<=0") and "err" not in e2["v"]["C"]
    wipe()
    gold_store(dict(g, q55={}), flush=False)                # the store as it stands at 15:45:06 when nothing has flushed
    FR.pass_(T(d, 15, 45, 6))
    FR.pass_(T(d, 15, 49, 0))
    none_yet = rows(g["day"]) == []
    FR.pass_(T(d, 15, 50, 6))
    e3 = by_phase(g["day"]).get("entry", [{}])[0]
    ok3 = (none_yet and e3.get("covered") is False and e3.get("late") is True
           and all(e3["v"][v].get("err") == "no 15:45 quote coverage" for v in "ABC"))
    check("F4  quote rules: the last valid event at/before the instant; bid 0 kept; > 300 s stale for that variant only; "
          "cost <= 0 err; an unflushed store waits DEFER_S then records covered false",
          ok1 and ok2 and ok3, f"ok1={ok1} a={a} c={c_} ok2={ok2} {e2.get('v')} ok3={ok3} {e3}")


def f5():
    g = GOLD[0]
    wipe()
    errs = []
    for dd, sym in ((date(2026, 11, 27), "SPX"), (date(2026, 12, 25), "SPX"), (date(2026, 12, 26), "SPX")):
        c = store()
        bar(c, "SPX", ep(dd, 15, 44), 7000.0)
        bar(c, "SPX", ep(dd, 15, 59), 7001.0)
        bar(c, "SPX", ep(dd - __import__("datetime").timedelta(days=1), 15, 59), 6990.0)
        quote(c, ".SPX", ep(dd, 15, 45, 1), 1, 1)
        c.commit()
        c.close()
        FR.reset()
        run_day(dd, ON_TIME)
        if rows(dd.isoformat()):
            errs.append((dd, rows(dd.isoformat())))
    os.environ["OT_INSTRUMENT"] = "QQQ"
    import config
    config.INSTRUMENT = "QQQ"
    wipe()
    d = gold_store(g)
    run_day(d, ON_TIME)
    qqq = rows()                                            # nothing at all, catch-up included
    os.environ["OT_INSTRUMENT"] = "SPX"
    config.INSTRUMENT = "SPX"
    eq = dict(g, x=g["prior"])
    wipe()
    gold_store(eq)
    run_day(d, ON_TIME)
    ph = [(r["phase"], r.get("skip")) for r in rows(g["day"])]
    wipe()
    d2 = gold_store(g)
    c = sqlite3.connect(FEED)
    c.execute("DELETE FROM candles WHERE ts_epoch_ms=?", (int(round(ep(date(2026, 12, 21), 15, 59) * 1000)),))
    c.commit()
    c.close()
    run_day(d2, ON_TIME)
    nop = [(r["phase"], r.get("skip")) for r in rows(g["day"])]
    # 2026-11-30 follows the 13:00 day 11-27: its prior close is 11-27's 12:59 bar
    hd = dict(g, day="2026-11-30", prev="2026-11-27", q45={}, q55={})
    wipe()
    c = store()
    bar(c, "SPX", ep(date(2026, 11, 27), 12, 59), 7304.1)
    bar(c, "SPX", ep(date(2026, 11, 27), 15, 59), 1.0)        # never read
    bar(c, "SPX", ep(date(2026, 11, 30), 15, 44), 7290.0)
    quote(c, ".SPX", ep(date(2026, 11, 30), 15, 45, 1), 1, 1)
    c.commit()
    c.close()
    FR.pass_(T(date(2026, 11, 30), 15, 45, 6))
    e = (by_phase("2026-11-30").get("entry") or [{}])[0]
    ok_hd = e.get("prior_close") == 7304.1 and e.get("prior_bar") == "2026-11-27 12:59" and e.get("side") == "C"
    check("F5  skips: half day / holiday / weekend nothing; QQQ nothing; equal -> one skip row and no later phase; no "
          "prior bar -> skip; after a 13:00 day the prior close is its 12:59 bar",
          not errs and qqq == [] and ph == [("entry", "equal")] and nop == [("entry", "no prior-session close bar")]
          and ok_hd, f"errs={errs} qqq={qqq} ph={ph} nop={nop} hd={e} {hd['day']}")


def strip(r):
    return {k: v for k, v in r.items() if k not in ("ts_epoch", "taken_at", "late")}


def f6():
    g = GOLD[1]
    wipe()
    d = gold_store(g, extra=lambda c, dd: summary(c, ep(dd, 16, 1), (dd - date(1970, 1, 1)).days,
                                                   (dd - date(1970, 1, 1)).days - 1, 7744.0, 7721.49))
    run_day(d, ON_TIME + ((16, 1, 30),))
    on_time = [strip(r) for r in rows()]
    wipe()
    FR.pass_(T(date(2026, 10, 16), 9, 20))
    late = rows()
    sv = (on_time[2].get("v") or {}).get("A", {}) if len(on_time) > 2 else {}
    sep = (sv.get("pnl") == GOLD[1]["exp"]["A"][3] and sv.get("payoff_official") == 6.0
           and sv.get("pnl_official") == round(6.0 - 4.55, 4))         # the 15:59 payoff and the official one, apart
    ok = sep and ([r["phase"] for r in late] == ["entry", "mark1555", "settle"] and all(r["late"] for r in late)
          and [strip(r) for r in late] == on_time[:3] and late[2].get("official", {}).get("close") == 7744.0
          and [r["phase"] for r in rows()] == ["entry", "mark1555", "settle"])
    FR.pass_(T(date(2026, 10, 16), 9, 21))
    ok = ok and len(rows()) == 3
    check("F6  catch-up: the next session's 09:20 pass writes the missed session's phases late=true with the same numbers",
          ok and len(on_time) == 3, f"on_time={[r['phase'] for r in on_time]} late={[(r['phase'], r['late']) for r in late]}")


def f7():
    g = GOLD[0]
    wipe()
    d = date.fromisoformat(g["day"])
    os.remove(FEED) if os.path.exists(FEED) else None
    raised = None
    try:
        run_day(d, ON_TIME)
    except Exception as exc:                                    # noqa: BLE001
        raised = exc
    none = rows() == []
    gold_store(g)
    os.environ["OT_COUNTERFACTUAL_DIR"] = "/proc/fade_not_writable"
    FR.reset()
    try:
        run_day(d, ON_TIME)
    except Exception as exc:                                    # noqa: BLE001
        raised = raised or exc
    os.environ["OT_COUNTERFACTUAL_DIR"] = os.path.join(_TD, "cf")
    check("F7  never raises: a missing feed store and an unwritable directory", raised is None and none, f"{raised}")


for fn in (f1, f2, f3, f4, f5, f6, f7):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()}  raised", False, f"{type(exc).__name__}: {exc}")

import shutil
shutil.rmtree(_TD, ignore_errors=True)
print(f"\n{len(RAN) - len(FAILED)}/{len(RAN)} passed")
if FAILED:
    print("RED - " + ", ".join(FAILED))
    sys.exit(1)
print("GREEN")
