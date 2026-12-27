#!/usr/bin/env python3
"""
tests/check_sight_needs_read.py  v5.0
v5.0  2026-12-27  OTV5 r233 (BLIND.4; REC-20261203-12, INCIDENT BLIND_20261203; alert only) — new. "SIGHT RESTORED" IS SENT
      ONLY WHEN A FRESH 1m BAR IS ACTUALLY READ. 2026-12-03 NFLX (LIVE) and SPX were blind 09:37-15:45 ET and were told
      "Sight restored" at 15:45: from the 15:45 hard-close window the loop read no bars (a flat box's r197 observation
      pass clears what it records), so _check_blindness handed the latch "nothing recorded" and the latch called it
      seeing.

Driven through the REAL data/market_data.fetch_candles over a scratch feed store (candle_feed's schema), the REAL
main._check_blindness (_blind_reraise included), the REAL BlindnessLatch (3 ticks, 45 s) and the REAL AlertManager
senders (only _send captured), one tick per 15 s in main_loop's order (_check_blindness first, then the tick's reads),
the clock pinned (market_data._time, main.time, the latch's _time, is_rth).

  N1  the 12-03 day replayed: 1m bars stop at 09:36, the feed's heartbeat stays fresh; every tick to 15:44:45 reads
      1m (BARS_STALE) and from 15:45:00 the hard-close window reads NOTHING to 16:00: BOT IS BLIND pages once
      (09:38:xx) and NO "Sight restored" (SEE) is sent; the episode stays open (the latch alerted) and its 15-min
      re-raise still fires inside the window (r228: SEE at 15:45:00 - the incident)
  N2  the same day with bars resuming at 15:50 (a fresh 1m bar read at 15:50:15): ONE SEE, at the first tick after
      that read, and the episode is over (no re-raise after it)
  N3  take_sight: True once after fetch_candles returns a fresh 1m frame in RTH, then False; False after a stale 1m
      read (BARS_STALE), a 5m read, a read outside RTH, a missing store or a dead heartbeat
  N4  before any alert nothing changes: blind, blind, a quiet tick with no read, blind, blind (15 s apart) never
      alerts (the quiet tick resets the latch's count, as before); one INFO line "no 1m bar read this tick" per
      no-read stretch of an alerted episode
  N5  WIRING (AST): _check_blindness calls take_sight() and updates the latch only when there is a record, a fresh
      read, or no alerted episode; main imports take_sight from data.market_data
Born red on r232 at N1 (SEE at 15:45:00), N3 and N5 (no take_sight); N2 and N4 are controls.
Run:  python3 tests/check_sight_needs_read.py   (needs the venv's pandas)
"""
import ast
import logging
import os
import sqlite3
import sys
import tempfile
import time as _real_time
import types
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["OT_INSTRUMENT"] = "NFLX"
_TD = tempfile.mkdtemp(prefix="check_sight_needs_read_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "feed_store.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)
FEED = os.environ["OT_FEED_DB"]
ET = ZoneInfo("America/New_York")
SYM = "NFLX"
DAY = (2026, 12, 3)
FAILED = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


def et(h, m, s=0):
    return datetime(*DAY, h, m, s, tzinfo=ET).timestamp()


def hm(t):
    return datetime.fromtimestamp(t, ET).strftime("%H:%M:%S")


class _Clock:
    def __init__(self, t):
        self.t = t

    def time(self):
        return self.t

    def __getattr__(self, name):
        return getattr(_real_time, name)


def store_reset(last_minute=(9, 36)):
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, "
              "open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    c.execute("CREATE TABLE feed_meta (symbol TEXT NOT NULL, interval TEXT NOT NULL, last_write_epoch REAL NOT NULL, "
              "PRIMARY KEY (symbol, interval))")
    end = et(*last_minute)
    t, rows = et(9, 30), []
    while t <= end:
        rows.append((SYM, "1m", int(t * 1000), 100.0, 100.2, 99.9, 100.1, 1000))
        t += 60
    c.executemany("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.execute("INSERT INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (et(9, 29),))
    c.commit()
    c.close()


def write_bar(t):
    c = sqlite3.connect(FEED)
    c.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)", (SYM, "1m", int(t * 1000), 101.0, 101.2,
                                                                          100.9, 101.1, 900))
    c.commit()
    c.close()


def heartbeat(t):
    c = sqlite3.connect(FEED)
    c.execute("INSERT OR REPLACE INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (t,))
    c.commit()
    c.close()


print("check_sight_needs_read — r233 (BLIND.4)")
import main as M                                               # noqa: E402
import data.market_data as MD                                  # noqa: E402
import notifications.alert_manager as AM                       # noqa: E402
import utils.blindness_latch as BL                             # noqa: E402
import utils.time_utils as TU                                  # noqa: E402

for _n in ("notifications.alert_manager", "notifications.pager", "notifications.alert_route", "data.market_data"):
    logging.getLogger(_n).setLevel(logging.CRITICAL)


class _Alert(AM.AlertManager):
    def __init__(self):
        self.sent = []

    def _send(self, msg, code="MSG", ref="", meta=None):
        self.sent.append((msg, code, dict(meta or {}), M.time.time()))
        return True


class _TL:
    def get_open_trades_live(self):
        return []


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.msgs = []

    def emit(self, r):
        self.msgs.append(r.getMessage())


clk = _Clock(et(9, 0))
saved_m = {k: getattr(M, k) for k in ("time", "is_rth", "get_alert_manager", "get_trade_logger")}
saved_md = {k: getattr(MD, k) for k in ("_time", "is_rth")}
saved_bl = BL._time
ALERT = {"a": None}


def rth_at(t):
    return TU.is_rth(datetime.fromtimestamp(t, ET))


def install():
    M.time, MD._time, BL._time = clk, clk, clk
    M.is_rth = lambda now=None: rth_at(clk.t) if now is None else TU.is_rth(now)
    MD.is_rth = lambda now=None: rth_at(clk.t) if now is None else TU.is_rth(now)
    M.get_alert_manager = lambda: ALERT["a"]
    M.get_trade_logger = lambda: _TL()


def restore():
    for k, v in saved_m.items():
        setattr(M, k, v)
    for k, v in saved_md.items():
        setattr(MD, k, v)
    BL._time = saved_bl


def new_state():
    return types.SimpleNamespace(blind_latch=BL.BlindnessLatch(ticks_before_alert=3, seconds_before_alert=45),
                                 blind_since=None, blind_paged=False, blind_managing=0, paper_trading=False,
                                 blind_reraise=None)


def day(start, end, read_until, resume_at=None):
    """one tick per 15 s; _check_blindness, then the tick's 1m read while t < read_until (the hard-close window reads
    nothing) or once bars resume (resume_at: a fresh bar is written each minute and read from then on)."""
    store_reset()
    MD.clear_blindness()
    MD.take_sight() if hasattr(MD, "take_sight") else None
    ALERT["a"] = _Alert()
    st = new_state()
    t = start
    while t <= end:
        clk.t = t
        heartbeat(t)
        if resume_at is not None and t >= resume_at:
            write_bar(t - (t % 60) - 60)                        # the just-closed minute
        M._check_blindness(st)
        if t < read_until or (resume_at is not None and t >= resume_at):
            MD.fetch_candles(SYM, "1m", 30)
        t += 15.0
    return st, ALERT["a"].sent


install()
try:
    # N1
    try:
        st, sent = day(et(9, 37, 0), et(16, 0, 0) - 15, read_until=et(15, 45, 0))
        blds = [p for p in sent if p[1] == "BLD"]
        sees = [p for p in sent if p[1] == "SEE"]
        rer_in_window = [p for p in blds if p[3] >= et(15, 45) and p[2].get("reraise")]
        ok = (len(sees) == 0 and blds and blds[0][2].get("reraise") is None and st.blind_latch.is_alerted
              and len(rer_in_window) >= 1)
        check("N1 12-03 replayed: blind from 09:37, no reads from 15:45: one BOT IS BLIND, NO Sight restored, the "
              "episode stays open and re-raises inside the window", ok,
              "BLD=%d first=%s SEE=%s alerted=%s window re-raises=%d" % (
                  len(blds), hm(blds[0][3]) if blds else None, [hm(p[3]) for p in sees],
                  st.blind_latch.is_alerted, len(rer_in_window)))
    except Exception as exc:                                   # noqa: BLE001
        check("N1 12-03 replay", False, "%s: %s" % (type(exc).__name__, exc))

    # N2
    try:
        st, sent = day(et(9, 37, 0), et(16, 0, 0) - 15, read_until=et(15, 45, 0), resume_at=et(15, 50, 15))
        sees = [p for p in sent if p[1] == "SEE"]
        after = [p for p in sent if p[1] == "BLD" and sees and p[3] > sees[0][3]]
        check("N2 bars resume and are read at 15:50:15: ONE Sight restored at the next tick, the episode over",
              len(sees) == 1 and hm(sees[0][3]) == "15:50:30" and not after and not st.blind_latch.is_alerted,
              "SEE=%s later BLD=%d" % ([hm(p[3]) for p in sees], len(after)))
    except Exception as exc:                                   # noqa: BLE001
        check("N2 resume", False, "%s: %s" % (type(exc).__name__, exc))

    # N3
    try:
        ts = MD.take_sight
        bad = []
        store_reset(last_minute=(10, 0))
        clk.t = et(10, 1, 5)
        heartbeat(clk.t)
        ts()
        MD.fetch_candles(SYM, "1m", 30)
        a, b = ts(), ts()
        if (a, b) != (True, False):
            bad.append("fresh read %r %r" % (a, b))
        clk.t = et(10, 9)
        heartbeat(clk.t)
        MD.fetch_candles(SYM, "1m", 30)                         # stale: 8 min old
        if ts():
            bad.append("stale read")
        clk.t = et(10, 1, 5)
        c5 = sqlite3.connect(FEED)                              # a fresh 5m bar: only a 1m read may count
        c5.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)",
                   (SYM, "5m", int(et(10, 0) * 1000), 100.0, 100.2, 99.9, 100.1, 5000))
        c5.commit()
        c5.close()
        f5 = MD.fetch_candles(SYM, "5m", 10)
        if f5 is None or ts():
            bad.append("5m read (frame %s)" % (None if f5 is None else len(f5)))
        clk.t = et(17, 0)
        heartbeat(clk.t)
        MD.fetch_candles(SYM, "1m", 30)
        if ts():
            bad.append("outside RTH")
        clk.t = et(10, 1, 5)
        heartbeat(et(9, 0))                                     # dead feed heartbeat
        MD.fetch_candles(SYM, "1m", 30)
        if ts():
            bad.append("dead heartbeat")
        os.remove(FEED)
        MD.fetch_candles(SYM, "1m", 30)
        if ts():
            bad.append("missing store")
        MD.clear_blindness()
        check("N3 take_sight: True once after a fresh RTH 1m read; False after stale / 5m / outside RTH / dead "
              "heartbeat / missing store", not bad, bad)
    except Exception as exc:                                   # noqa: BLE001
        check("N3 take_sight", False, "%s: %s" % (type(exc).__name__, exc))

    # N4
    try:
        ALERT["a"] = _Alert()
        st = new_state()
        rec = {"cause": "BARS_STALE", "timeframe": "1m", "fields": {}}
        saved_lb, saved_ts = M.last_blindness, getattr(M, "take_sight", None)
        seq = [rec, rec, None, rec, rec]
        M.take_sight = lambda: False
        for i, r in enumerate(seq):
            clk.t = et(11, 0) + 15 * i
            M.last_blindness = lambda r=r: r
            M._check_blindness(st)
        none_alerted = not [p for p in ALERT["a"].sent if p[1] == "BLD"]
        cap = _Cap()
        M.logger.addHandler(cap)
        st2 = new_state()
        for i, r in enumerate([rec, rec, rec, rec, None, None, None, rec, None, None]):
            clk.t = et(12, 0) + 15 * i
            M.last_blindness = lambda r=r: r
            M._check_blindness(st2)
        M.logger.removeHandler(cap)
        M.last_blindness = saved_lb
        if saved_ts is not None:
            M.take_sight = saved_ts
        lines = [m for m in cap.msgs if "no 1m bar read this tick" in m]
        check("N4 before an alert a quiet tick resets as before (no alert); one INFO line per no-read stretch of an "
              "alerted episode", none_alerted and len(lines) == 2 and st2.blind_latch.is_alerted,
              "alerted=%s lines=%d" % (not none_alerted, len(lines)))
    except Exception as exc:                                   # noqa: BLE001
        check("N4 pre-alert", False, "%s: %s" % (type(exc).__name__, exc))
finally:
    restore()

# N5
try:
    src = open(os.path.join(ROOT, "main.py")).read()
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_check_blindness")
    body = ast.unparse(fn)
    calls_ts = "take_sight()" in body
    guarded = ("if _rec is None and (not _saw) and getattr(state.blind_latch, 'is_alerted', False)" in body
               and "verdict = state.blind_latch.update(_rec)" in body
               and body.count("blind_latch.update(") == 1)
    imp = any(isinstance(n, ast.ImportFrom) and n.module == "data.market_data"
              and "take_sight" in [a.name for a in n.names] for n in tree.body)
    check("N5 wiring: _check_blindness takes the sight once and updates the latch only on a record, a fresh read or "
          "no alerted episode; main imports take_sight", calls_ts and guarded and imp,
          "take_sight()=%s guarded=%s import=%s" % (calls_ts, guarded, imp))
except Exception as exc:                                       # noqa: BLE001
    check("N5 wiring", False, "%s: %s" % (type(exc).__name__, exc))

print()
print("FAIL: " + " ".join(FAILED) if FAILED else "PASS")
sys.exit(1 if FAILED else 0)
