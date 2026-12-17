#!/usr/bin/env python3
"""
tests/check_blind_open_reset.py  v5.0
v5.0  2026-12-16  OTV5 r204 (BLIND.3) — new. ALERT ONLY: NO BOT IS BLIND PAGE AT THE OPEN FROM A PRE-OPEN RECORD OR FROM
      THE PRIOR SESSION'S BARS BEFORE A SYMBOL'S FIRST TRADE; A REAL STALL AND A DEAD FEED STILL PAGE (main.py v5.57,
      data/market_data v5.2; REC-20261216-6). 2026-12-16 (and 12-14) CVX: the 09:15:30 pre-open read found no
      candle-feed heartbeat (HEARTBEAT_STALE, recorded, never cleared outside RTH); from 09:30:05 to 09:30:33 every 1m
      frame still ended on 12-15 15:59 (BARS_STALE); the latch paged "BOT IS BLIND | CVX | HEARTBEAT_STALE on 1m |
      blind 45s"; CVX's first trade printed 09:30:43, its first 1m bar 09:30:46.

Driven through the REAL data/market_data.fetch_candles over a scratch feed store (candles + feed_meta, the
candle_feed schema), the REAL main.handle_session_reset (its ORB / risk calls stubbed), the REAL main._check_blindness,
the REAL BlindnessLatch (3 ticks, 45 s) and the REAL AlertManager.send_blind_alert (only _send captured), one tick per
5 s in main_loop's RTH order (handle_session_reset, _check_blindness, then the tick's 1m / 5m / 15m / 1h reads), the
clock pinned (market_data._time, main.time, the latch's _time, is_rth).

  K1  the 12-16 CVX open replayed (pre-open read 09:15:30 with no heartbeat; heartbeat from 09:16; first 1m / 5m /
      15m / 1h bars of the day written 09:30:46): NO BOT IS BLIND page 09:30:00-09:33:00, no BARS_STALE record, the
      "[blind] RTH open - cleared the pre-open blindness record (HEARTBEAT_STALE on 1m, ..)" INFO line once
      (r203: pages at 09:30:45, "HEARTBEAT_STALE on 1m", blind 45 s - the incident)
  K2  the pre-open record is cleared AT THE RESET: a HEARTBEAT_STALE record at 09:15:30 -> handle_session_reset's first
      RTH call leaves last_blindness() None and returns the cause from _blind_reset_at_open; a later call (the reset
      done) clears nothing; a reset with no record logs nothing; _blind_reset_at_open never raises
  K3  no BARS_STALE before the first trade: 09:30:05-09:30:40 reads of 1m / 5m / 15m / 1h record nothing and return
      the same frames as before (the prior session's bars); OT_BLIND_REFUSE still serves them (nothing was recorded)
  K4  a REAL stall after the first trade still pages exactly as before: bars 09:30 and 09:31 then nothing, heartbeat
      fresh -> BARS_STALE on 1m recorded from 09:34:05 and BOT IS BLIND "BARS_STALE on 1m" at 09:34:55 (blind 45 s),
      r203's own time for that stall; OT_BLIND_REFUSE refuses the stale frame as before; a symbol with NO trade by
      the end of the grace (FIRST_TRADE_GRACE_S 300 s) pages BARS_STALE at 09:35:55
  K5  HEARTBEAT staleness of the feed process still pages: a feed dead from before the open pages "HEARTBEAT_STALE on
      1m" at 09:30:50 (its own first RTH read, one tick after r203's stale-record start); a heartbeat that stops at
      10:00:00 pages "HEARTBEAT_STALE" at 10:02:55 (r203's time)
  K6  _awaiting_first_trade fails toward recording: False before the open, past the grace, once a 1m bar of today is
      in, with no store / an unreadable store; True only inside the grace with no bar of today (poison rows - zero
      prices, 2038 stamps - do not count as a trade); FIRST_TRADE_GRACE_S is a module constant 300.0, no env key
  K7  WIRING (AST): handle_session_reset calls _blind_reset_at_open inside its once-a-day block, before
      session_reset_done = True; main_loop's RTH branch calls handle_session_reset before _check_blindness;
      fetch_candles records BARS_STALE only on the branch where _awaiting_first_trade is False
Born red on r203 (run 2026-12-16) at K1-K7: r203 pages the incident at 09:30:45 ("HEARTBEAT_STALE on 1m", blind 45 s) on
K1, K4 and K5's tapes; its pages after the first trade are the same as here (the 09:34:55 stall, the 10:02:55 heartbeat
stop); a feed dead from the open pages at 09:30:45 there (the stale pre-open record) and at 09:30:50 here.
Run:  python3 tests/check_blind_open_reset.py   (needs the venv's pandas / tastytrade)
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
os.environ["OT_INSTRUMENT"] = "CVX"
_TD = tempfile.mkdtemp(prefix="check_blind_open_reset_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "feed_store.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)
FEED = os.environ["OT_FEED_DB"]
ET = ZoneInfo("America/New_York")
FAILED = []
SYM = "CVX"


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name.split()[0])


def et(h, m, s=0, day=(2026, 12, 16)):
    return datetime(*day, h, m, s, tzinfo=ET).timestamp()


def hm(t):
    return datetime.fromtimestamp(t, ET).strftime("%H:%M:%S")


class _Clock:
    def __init__(self, t):
        self.t = t

    def time(self):
        return self.t

    def __getattr__(self, name):
        return getattr(_real_time, name)


# ── the scratch feed store (candle_feed's schema) ───────────────────────────────
def store_reset():
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, "
              "open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    c.execute("CREATE TABLE feed_meta (symbol TEXT NOT NULL, interval TEXT NOT NULL, last_write_epoch REAL NOT NULL, "
              "PRIMARY KEY (symbol, interval))")
    rows = []
    for i in range(60):                                         # 12-15 15:00-15:59 1m
        rows.append((SYM, "1m", int(et(15, i, day=(2026, 12, 15)) * 1000), 150.0, 150.2, 149.9, 150.1, 1000))
    for i in range(0, 60, 5):
        rows.append((SYM, "5m", int(et(15, i, day=(2026, 12, 15)) * 1000), 150.0, 150.2, 149.9, 150.1, 5000))
    for i in range(0, 60, 15):
        rows.append((SYM, "15m", int(et(15, i, day=(2026, 12, 15)) * 1000), 150.0, 150.2, 149.9, 150.1, 15000))
    for h in range(9, 16):
        rows.append((SYM, "1h", int(et(h, 30, day=(2026, 12, 15)) * 1000), 150.0, 150.2, 149.9, 150.1, 60000))
    c.executemany("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    c.execute("INSERT INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (et(16, 5, day=(2026, 12, 15)),))
    c.commit()
    c.close()


def heartbeat(t):
    c = sqlite3.connect(FEED)
    c.execute("INSERT OR REPLACE INTO feed_meta VALUES ('__feed__', 'heartbeat', ?)", (t,))
    c.commit()
    c.close()


def bars_of_today(*minutes, tfs=("1m", "5m", "15m", "1h")):
    """write today's bars: minute m (09:30 + m) as a 1m bar, and the 5m / 15m / 1h bar (stamped from 09:30) holding
    it - the forming bar the feed writes with the minute's first trade."""
    c = sqlite3.connect(FEED)
    o = et(9, 30)
    width = {"1m": 1, "5m": 5, "15m": 15, "1h": 60}
    for m in minutes:
        for tf in tfs:
            ts = o + 60 * (m - m % width[tf])
            c.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?)",
                      (SYM, tf, int(ts * 1000), 151.0, 151.2, 150.9, 151.1, 900))
    c.commit()
    c.close()


def main():
    print("check_blind_open_reset")
    try:
        import pandas  # noqa: F401
        import main as M
        import data.market_data as MD
        import notifications.alert_manager as AM
        import utils.blindness_latch as BL
        import utils.time_utils as TU
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    have = hasattr(M, "_blind_reset_at_open") and hasattr(MD, "_awaiting_first_trade")
    if not have:
        print("RED - main._blind_reset_at_open / market_data._awaiting_first_trade missing (r203)")
    for name in ("notifications.alert_manager", "notifications.pager", "notifications.alert_route",
                 "data.market_data"):
        logging.getLogger(name).setLevel(logging.CRITICAL)

    class _Alert(AM.AlertManager):                              # the REAL send_blind_alert; only _send is captured
        def __init__(self):
            self.sent = []

        def _send(self, msg, code="MSG", ref="", meta=None):
            self.sent.append((msg, code, dict(meta or {}), M.time.time()))
            return True

    class _TL:
        def get_open_trades_live(self):
            return []

    class Cap(logging.Handler):
        def __init__(self):
            super().__init__()
            self.recs = []

        def emit(self, r):
            self.recs.append((r.levelno, r.getMessage()))

    clk = _Clock(et(9, 0))
    patch_names = ("time", "is_rth", "get_alert_manager", "get_trade_logger", "get_risk_manager", "get_orb_engine",
                   "_fetch_orb_range", "_or_backstop", "_verify_official_print")
    saved_m = {k: getattr(M, k) for k in patch_names}
    saved_md = {k: getattr(MD, k) for k in ("_time", "is_rth", "BLIND_REFUSE")}
    saved_bl = BL._time

    def rth_at(t):
        return TU.is_rth(datetime.fromtimestamp(t, ET))

    alert = {"a": None}

    def install():
        M.time, MD._time, BL._time = clk, clk, clk
        M.is_rth = lambda now=None: rth_at(clk.t) if now is None else TU.is_rth(now)
        MD.is_rth = lambda now=None: rth_at(clk.t) if now is None else TU.is_rth(now)
        M.get_alert_manager = lambda: alert["a"]
        M.get_trade_logger = lambda: _TL()
        M.get_risk_manager = lambda: types.SimpleNamespace(reset_session=lambda: None)
        M.get_orb_engine = lambda: types.SimpleNamespace(reset_for_session=lambda: None)
        M._fetch_orb_range = lambda *a, **k: True
        M._or_backstop = lambda *a, **k: False
        M._verify_official_print = lambda *a, **k: ""

    def restore():
        for k, v in saved_m.items():
            setattr(M, k, v)
        for k, v in saved_md.items():
            setattr(MD, k, v)
        BL._time = saved_bl

    def new_state():
        return types.SimpleNamespace(session_reset_done=False, orb_reset_done=False, orb_range_established_today=False,
                                     blind_latch=BL.BlindnessLatch(ticks_before_alert=3, seconds_before_alert=45),
                                     blind_since=None, blind_paged=False, blind_managing=0, paper_trading=True,
                                     blind_reraise=None)

    def reads():                                                # 1m last: the record the incident paged on
        for tf, n in (("1h", 80), ("15m", 60), ("5m", 100), ("1m", 30)):
            MD.fetch_candles(SYM, tf, n)

    def drive(start, end, events=None, preopen=True, hb_until=None, hb_from=et(9, 16)):
        """events: {epoch: callable} run when the clock first reaches it (before that tick)."""
        store_reset()
        MD.clear_blindness()
        alert["a"] = _Alert()
        st = new_state()
        recs = []
        cap = Cap()
        M.logger.addHandler(cap)
        try:
            if preopen:                                         # the 09:15:30 observation pass, before any heartbeat
                clk.t = et(9, 15, 30)
                reads()
            pending = sorted((events or {}).items())
            t = start
            while t <= end:
                clk.t = t
                if (hb_until is None or t <= hb_until) and t >= hb_from:
                    heartbeat(t)
                while pending and pending[0][0] <= t:
                    pending.pop(0)[1]()
                M.handle_session_reset(st)
                M._check_blindness(st)
                reads()
                rec = MD.last_blindness()
                if rec:
                    recs.append((hm(t), rec["cause"], rec["timeframe"]))
                t += 5.0
        finally:
            M.logger.removeHandler(cap)
        pages = [p for p in alert["a"].sent if p[1] == "BLD"]
        return types.SimpleNamespace(pages=pages, recs=recs, log=cap.recs, state=st)

    def page_row(p):
        return (hm(p[3]), p[2].get("blind_for_s"), ("HEARTBEAT_STALE on 1m" in p[0], "BARS_STALE on 1m" in p[0]))

    install()
    try:
        # ── K1 ──────────────────────────────────────────────────────────────────
        k1 = drive(et(9, 30), et(9, 33), events={et(9, 30, 46): lambda: bars_of_today(0),
                                                    et(9, 31, 46): lambda: bars_of_today(1),
                                                    et(9, 32, 46): lambda: bars_of_today(2)})
        cleared = [m for lv, m in k1.log if lv == logging.INFO and "cleared the pre-open blindness record" in m]
        stale = [r for r in k1.recs if r[1] == "BARS_STALE"]
        check("K1 the 12-16 CVX open replayed: no BOT IS BLIND page 09:30-09:33, no BARS_STALE before CVX's first bar "
              "(09:30:46), the pre-open HEARTBEAT_STALE record cleared at the reset (one INFO line)",
              not k1.pages and not stale and not k1.recs and len(cleared) == 1
              and "HEARTBEAT_STALE on 1m" in cleared[0],
              f"pages={[page_row(p) for p in k1.pages]} recs={k1.recs[:6]} cleared={cleared}")
        if k1.pages:
            print("        (this tree pages the incident: %s)" % [page_row(p) for p in k1.pages])

        # ── K2 ──────────────────────────────────────────────────────────────────
        ok2, d2 = False, "no _blind_reset_at_open"
        if have:
            MD.clear_blindness()
            clk.t = et(9, 15, 30)
            MD.record_blindness("HEARTBEAT_STALE", SYM, "1m", threshold_s="120", saw="no heartbeat row")
            st = new_state()
            cap = Cap()
            M.logger.addHandler(cap)
            try:
                clk.t = et(9, 30, 0)
                M.handle_session_reset(st)
                after_first = MD.last_blindness()
                MD.record_blindness("BARS_STALE", SYM, "1m", age_s="200")      # a record of this session
                M.handle_session_reset(st)                                     # reset done: nothing cleared
                after_second = MD.last_blindness()
                MD.clear_blindness()
                n_before = len(cap.recs)
                none_cause = M._blind_reset_at_open()                          # no record: nothing logged
                n_after = len(cap.recs)
                saved_lb = M.last_blindness
                M.last_blindness = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
                try:
                    boom = M._blind_reset_at_open()
                    raised = None
                except Exception as e:                                         # noqa: BLE001
                    boom, raised = "raised", e
                finally:
                    M.last_blindness = saved_lb
                MD.record_blindness("NO_BARS", SYM, "5m", rows=0)
                cause = M._blind_reset_at_open()
            finally:
                M.logger.removeHandler(cap)
            ok2 = (after_first is None and st.session_reset_done is True and after_second is not None
                   and after_second["cause"] == "BARS_STALE" and none_cause is None and n_after == n_before
                   and boom is None and raised is None and cause == "NO_BARS" and MD.last_blindness() is None)
            d2 = (f"first={after_first} second={after_second} none={none_cause} logged={n_after - n_before} "
                  f"boom={boom} raised={raised} cause={cause}")
            MD.clear_blindness()
        check("K2 the pre-open record is cleared AT the RTH reset (once a day; a later record of the session stays); no "
              "record -> no line; never raises", ok2, d2)

        # ── K3 ──────────────────────────────────────────────────────────────────
        store_reset()
        heartbeat(et(9, 30, 5))
        MD.clear_blindness()
        frames, recs3 = {}, []
        for s_ in (5, 20, 40):
            clk.t = et(9, 30, s_)
            heartbeat(clk.t)
            for tf, n in (("1m", 30), ("5m", 100), ("15m", 60), ("1h", 80)):
                df = MD.fetch_candles(SYM, tf, n)
                frames[(s_, tf)] = None if df is None else (len(df), str(df.index[-1]))
                if MD.last_blindness():
                    recs3.append((s_, tf, MD.last_blindness()["cause"]))
                    MD.clear_blindness()
        MD.BLIND_REFUSE = True
        clk.t = et(9, 30, 30)
        heartbeat(clk.t)
        refused = MD.fetch_candles(SYM, "1m", 30)
        MD.BLIND_REFUSE = saved_md["BLIND_REFUSE"]
        want = {"1m": (30, "2026-12-15 15:59:00-05:00"), "5m": (12, "2026-12-15 15:55:00-05:00"),
                "15m": (4, "2026-12-15 15:45:00-05:00"), "1h": (7, "2026-12-15 15:30:00-05:00")}
        ok3 = (not recs3 and all(frames[(s_, tf)] == want[tf] for s_ in (5, 20, 40) for tf in want)
               and refused is not None and len(refused) == 30 and MD.last_blindness() is None)
        check("K3 no BARS_STALE before the first trade (09:30:05-09:30:40, 1m / 5m / 15m / 1h); the frames returned are "
              "the prior session's, as before; OT_BLIND_REFUSE still serves them (nothing was recorded)", ok3,
              f"recs={recs3} frames={ {k: v for k, v in frames.items() if v != want[k[1]]} } refused={refused is None}")
        MD.clear_blindness()

        # ── K4 ──────────────────────────────────────────────────────────────────
        k4 = drive(et(9, 30), et(9, 36), events={et(9, 30, 46): lambda: bars_of_today(0),
                                                    et(9, 31, 46): lambda: bars_of_today(1)})
        first_bs = [r for r in k4.recs if r[1] == "BARS_STALE"]
        p4 = [page_row(p) for p in k4.pages]
        MD.BLIND_REFUSE = True
        clk.t = et(9, 35)
        heartbeat(clk.t)
        MD.clear_blindness()
        refused = MD.fetch_candles(SYM, "1m", 30)
        refused_rec = MD.last_blindness()
        MD.BLIND_REFUSE = saved_md["BLIND_REFUSE"]
        MD.clear_blindness()
        k4b = drive(et(9, 30), et(9, 37))                                       # no trade at all today
        p4b = [page_row(p) for p in k4b.pages]
        first_b = [r for r in k4b.recs if r[1] == "BARS_STALE"]
        ok4 = (p4 == [("09:34:55", 45.0, (False, True))] and first_bs and first_bs[0][:3] == ("09:34:05", "BARS_STALE", "1m")
               and refused is None and refused_rec and refused_rec["cause"] == "BARS_STALE"
               and p4b == [("09:35:55", 45.0, (False, True))] and first_b and first_b[0][0] == "09:35:05")
        check("K4 a real stall after the first trade pages as before (BARS_STALE on 1m from 09:34:05, BOT IS BLIND at "
              "09:34:55, blind 45 s); OT_BLIND_REFUSE refuses it; no trade by the end of the 300 s grace pages "
              "BARS_STALE at 09:35:55", ok4,
              f"stall pages={p4} first={first_bs[:1]} refused={refused is None} rec={refused_rec and refused_rec['cause']} "
              f"| no trade pages={p4b} first={first_b[:1]}")

        # ── K5 ──────────────────────────────────────────────────────────────────
        k5a = drive(et(9, 30), et(9, 32), hb_from=et(23, 0))                    # the feed never writes a heartbeat
        k5b = drive(et(9, 58), et(10, 4), events={et(9, 30, 46): lambda: bars_of_today(*range(0, 35))},
                    hb_until=et(10, 0), hb_from=et(9, 0))
        p5a = [page_row(p) for p in k5a.pages]
        p5b = [page_row(p) for p in k5b.pages]
        ok5 = (p5a == [("09:30:50", 45.0, (True, False))] and len(p5b) == 1 and p5b[0][0] == "10:02:55"
               and "HEARTBEAT_STALE" in k5b.pages[0][0])
        check("K5 a feed dead from before the open pages HEARTBEAT_STALE on 1m at 09:30:50 (its own first RTH read); a "
              "heartbeat that stops at 10:00:00 pages HEARTBEAT_STALE at 10:02:55", ok5, f"dead={p5a} stop={p5b}")

        # ── K6 ──────────────────────────────────────────────────────────────────
        ok6, d6 = False, "no _awaiting_first_trade"
        if have:
            store_reset()
            A = MD._awaiting_first_trade
            r = {"pre": A(SYM, et(9, 29, 59)), "open": A(SYM, et(9, 30, 0)), "in": A(SYM, et(9, 34, 59)),
                 "edge": A(SYM, et(9, 35, 0)), "past": A(SYM, et(9, 35, 1)), "other sym": A("ZZZ", et(9, 31))}
            c = sqlite3.connect(FEED)
            c.execute("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", (SYM, "1m", int(et(9, 31) * 1000), 0, 0, 0, 0, 0))
            c.execute("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", (SYM, "1m", 2147483648123, 0, 0, 0, 0, 0))
            c.execute("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", (SYM, "5m", int(et(9, 30) * 1000), 1, 1, 1, 1, 1))
            c.commit()
            c.close()
            r["poison / 5m only"] = A(SYM, et(9, 31, 30))
            bars_of_today(1, tfs=("1m",))
            r["traded"] = A(SYM, et(9, 31, 30))
            os.remove(FEED)
            r["no store"] = A(SYM, et(9, 31))
            open(FEED, "w").write("not a database")
            r["unreadable"] = A(SYM, et(9, 31))
            os.remove(FEED)
            r["garbage"] = A(SYM, "x")
            want6 = {"pre": False, "open": True, "in": True, "edge": True, "past": False, "other sym": True,
                     "poison / 5m only": True, "traded": False, "no store": False, "unreadable": False,
                     "garbage": False}
            src_md = open(os.path.join(ROOT, "data", "market_data.py")).read()
            ok6 = (r == want6 and MD.FIRST_TRADE_GRACE_S == 300.0
                   and "FIRST_TRADE_GRACE_S = 300.0" in src_md and "OT_FIRST_TRADE" not in src_md
                   and "FIRST_TRADE_GRACE" not in open(os.path.join(ROOT, "config.py")).read())
            d6 = f"{ {k: v for k, v in r.items() if want6.get(k) != v} } grace={MD.FIRST_TRADE_GRACE_S}"
        check("K6 _awaiting_first_trade: True only inside the 300 s grace with no valid 1m bar of today; False before "
              "the open, past the grace, once traded, with no / an unreadable store, on garbage; a module constant, no "
              "env or config key", ok6, d6)

        # ── K7 ──────────────────────────────────────────────────────────────────
        src = open(os.path.join(ROOT, "main.py")).read()
        tree = ast.parse(src)
        fns = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        ok7a = False
        hsr = fns.get("handle_session_reset")
        if hsr is not None:
            first_if = [n for n in hsr.body if isinstance(n, ast.If)][0]
            body_calls = [(n.lineno, n.func.id) for b in first_if.body for n in ast.walk(b)
                          if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
            sets = [b.lineno for b in first_if.body if isinstance(b, ast.Assign)
                    and any(getattr(t, "attr", "") == "session_reset_done" for t in b.targets)]
            cl = [ln for ln, nm in body_calls if nm == "_blind_reset_at_open"]
            ok7a = ("session_reset_done" in ast.unparse(first_if.test) and len(cl) == 1 and sets and cl[0] < sets[0])
        ml = fns.get("main_loop")
        order = []
        if ml is not None:
            order = sorted((n.lineno, n.func.id) for n in ast.walk(ml) if isinstance(n, ast.Call)
                           and isinstance(n.func, ast.Name) and n.func.id in ("handle_session_reset", "_check_blindness"))
        ok7b = [nm for _, nm in order] == ["handle_session_reset", "_check_blindness"]
        src_md = open(os.path.join(ROOT, "data", "market_data.py")).read()
        md_tree = ast.parse(src_md)
        fc = [n for n in md_tree.body if isinstance(n, ast.FunctionDef) and n.name == "fetch_candles"][0]
        ok7c = False
        for n in ast.walk(fc):
            if isinstance(n, ast.If) and "_awaiting_first_trade" in ast.unparse(n.test):
                orelse = "".join(ast.unparse(x) for x in n.orelse)
                ok7c = ("'BARS_STALE'" in orelse and "record_blindness" not in "".join(ast.unparse(x) for x in n.body)
                        and ast.unparse(fc).count("'BARS_STALE'") == 1)
        check("K7 wiring: _blind_reset_at_open in handle_session_reset's once-a-day block before session_reset_done = "
              "True; main_loop calls handle_session_reset before _check_blindness; BARS_STALE recorded only when "
              "_awaiting_first_trade is False", ok7a and ok7b and ok7c, f"reset={ok7a} order={order} fetch={ok7c}")
    finally:
        restore()

    print(f"\n{'GREEN' if not FAILED else 'RED'} — 7 checks, {len(FAILED)} failed")
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
