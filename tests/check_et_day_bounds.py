#!/usr/bin/env python3
"""
tests/check_et_day_bounds.py  v5.2
v5.2  2026-12-26  OTV5 r227 (HALF.2; study L-123) — E5's half-day leg RE-POINTED, NOT WEAKENED (WA 38.4): from r227 the flatten
      window opens at 12:00:00 ET on a half day (the blanket 12:00 flatten), so "not open one minute before the shifted
      12:45" no longer holds by design. E5 now asserts: closed at 11:59, open at 12:00 and at the shifted 12:45, and with
      time_utils.half_day_flatten_due forced False the old shifted pair exactly (closed 12:44, open 12:45); entries_open()
      with no setup still False at 10:00 and no_entries_today(10:00) True (no setup named), and RunawayContinuation's
      entries_open True at 10:00. Every other leg of E5 and E1-E4 / E6 / E7 unchanged.
v5.1  2026-12-14  OTV5 r199 (GATE.12; REC-20261127-5) — NEW E7: data/open_interest._today() (the OI cache's day) is the ET
      date on a UTC host at 21:00 ET (it read the host date: the r170 finding "open_interest.py:120 takes today from the
      host date"). Read in E4's own child runs (no extra process). E1-E6 unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. THE ET DAY IS 23 h, 25 h OR 24 h, EVERY DAY KEY IS THE ET DATE OF ITS ROW,
      AND A UTC HOST AT 21:00 ET STILL KNOWS WHAT DAY IT IS (the gauntlet class C2 gx_et_day_bounds,
      ~/reviews/otvpro/GAUNTLET.md Appendix A: OTV4 r125 "expected move understated ~3.5x all day on every box" and
      "after 20:00 ET rows filed under TOMORROW" and "the first SQL day-bounds fix was silently wrong in November",
      OTV4 r459 "eod_summary ET date wrong after DST ended", OTV4 r297 "default date rolled at 20:00 ET on UTC boxes",
      TEST r36 "daily-candle levels one session early"). The existing gates (check_et_offset, check_push_row_day,
      check_candle_dt, check_no_legacy_zone, check_decisions_today, check_half_day) pin single instants and the half
      day; none measured a day's LENGTH across the two DST switches, drove the one-per-session count's cut through
      them, or ran the defaults on a UTC host. Tests only. The clock is driven through the code's own seams (now
      parameters, module now_et / now_utc, the `datetime` attribute a function-local import reads); a bare-clock AST
      walk is the clock-seam build's, not this gate's.

  E1  DAY LENGTH: sweeping every 15 minutes across three UTC days, the instants each day key files under day D add up
      to 23 h on Sun 2026-03-08, 25 h on Sun 2026-11-01 and 24 h on 2026-07-14 / 2026-11-24, for
      database/trade_logger.TradeLogger._et_date (the P&L day), warehouse/s3_push._et_day (the push partition),
      warehouse/s3_push.candle_dt intraday (5m) and analysis/commitment._et_date (epoch seconds); a row stamped
      21:00 ET (02:00 / 01:00 UTC the next day) files under its ET date on both sides of each switch; a 1d stamp at
      00:00 UTC of the session after each switch is that session (TEST r36)
  E2  ONE PER SESSION ACROSS DST: TradeLogger.count_today (the gate behind main._one_per_session_used) on Mon
      2026-03-09, Mon 2026-11-02 and Tue 2026-11-24, asked at 10:00 ET and at 21:00 ET: the day's 09:31 ET entry
      counts, the previous session's 15:59 ET entry does not
  E3  P&L DAY ACROSS DST: TradeLogger.realized_pnl_today / today_summary at 21:00 ET on the same three days count the
      day's 15:30 ET close and never the previous session's
  E4  A UTC HOST (a child process, TZ=UTC, the clock pinned): at 21:00 ET (2026-11-24 = 02:00 UTC 11-25; 2026-07-14 =
      01:00 UTC 07-15) every default day reads the ET date - time_utils.today_et, query.today_et_prefix,
      query.session_start_epoch, risk_manager.RiskManager._et_date, order_guard._et_day, shadow_rules._day_today,
      plan_state's day via time_utils.now_et - and is_rth / entries_open are False; at 14:12 ET is_rth is True and
      the bare session_fraction_remaining() is 108/390 (OTV4 r125: the UTC clock read 18:12 and returned ~0)
  E5  THE SESSION CLOCK EITHER SIDE OF EACH SWITCH, from UTC instants: 13:31 UTC is 09:31 ET (open) on Mon 03-09 and
      08:31 ET (closed) on Mon 11-02; 14:31 UTC is 09:31 ET (open) on Fri 03-06 and Mon 11-02; is_rth, entries_open
      (09:36 ET), is_hard_close_time (the flatten window FLATTEN_WINDOW_OPEN, 15:45, vs a minute before) and close_anchored agree on all four days; the half days
      2026-11-27 and 2026-12-24 open nothing (no_entries_today, entries_open False at 10:00) and close at 13:00
      (is_rth 12:59 True / 13:00 False, the flatten window three hours earlier)
  E6  EXPECTED MOVE: session_fraction_remaining at 14:12 ET is 108/390 and at 11:45 ET 255/390 on 03-09, 07-14 and
      11-24 (the clock built from a UTC instant), and expected_move_iv scales with its square root
  E7  r199 (GATE.12): on the same UTC host at 21:00 ET, data/open_interest._today() is the ET date

Run:  python3 tests/check_et_day_bounds.py
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_et_day_bounds_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "feed.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws")):
    os.environ[_k] = os.path.join(_TD, _f)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
ET = ZoneInfo("America/New_York")
UTC = timezone.utc
FAILED, RAN = [], []
CHILD = "--utc-child" in sys.argv[1:]


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name.split()[0])
    if not ok:
        FAILED.append(name.split()[0])


def et(y, mo, d, h, mi, s=0):
    return datetime(y, mo, d, h, mi, s, tzinfo=ET)


# ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def child():
    """TZ=UTC host, clock pinned to argv's ISO instant BEFORE any bot module is imported, so every module-level
    `from datetime import datetime` binds the pinned class. Prints one JSON line."""
    import time as _time
    _time.tzset()
    import datetime as _dtmod
    import numpy, pandas, pytz, sqlite3  # noqa: F401,E401  - C extensions load on the real class (a later patch segfaults them)
    real = _dtmod.datetime
    at = real.fromisoformat(sys.argv[sys.argv.index("--utc-child") + 1])

    class FakeDT(real):
        @classmethod
        def now(cls, tz=None):
            return at.astimezone(tz) if tz is not None else at.astimezone(UTC).replace(tzinfo=None)

        @classmethod
        def today(cls):
            return cls.now()

        @classmethod
        def utcnow(cls):
            return at.astimezone(UTC).replace(tzinfo=None)
    _dtmod.datetime = FakeDT
    out = {"host_local_date": _time.strftime("%Y-%m-%d", _time.localtime(at.timestamp()))}
    import utils.time_utils as TU
    from utils import box_flags as BF
    BF.reset()
    BF._EFFECTIVE["flags"] = BF.load("QQQ", path=os.path.join(_TD, "no_flags_file"))
    import query as Q
    from risk.risk_manager import RiskManager
    from execution import order_guard as OG
    from strategy import shadow_rules as SR
    from analysis.volatility_measures import session_fraction_remaining
    out["today_et"] = TU.today_et().date().isoformat()
    out["now_et_date"] = TU.now_et().date().isoformat()
    out["query_prefix"] = Q.today_et_prefix()
    out["session_start_date"] = real.fromtimestamp(Q.session_start_epoch(), ET).date().isoformat()
    out["risk_et_date"] = RiskManager._et_date()
    out["order_guard_day"] = OG._et_day()
    out["shadow_day"] = SR._day_today().isoformat()
    out["is_rth"] = TU.is_rth()
    out["entries_open"] = TU.entries_open()
    out["frac"] = session_fraction_remaining()
    try:                                                     # r199 (GATE.12): the OI cache's day
        from data import open_interest as OI
        out["oi_today"] = OI._today()
    except Exception as _e:                                  # noqa: BLE001
        out["oi_today"] = "ERR %s" % _e
    print("RESULT " + json.dumps(out))
    return 0


def run_child(instant):
    env = dict(os.environ, TZ="UTC")
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--utc-child", instant.isoformat()],
                       cwd=ROOT, env=env, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    line = [l for l in r.stdout.splitlines() if l.startswith("RESULT ")]
    if not line:
        return None, (r.stdout[-300:] + r.stderr[-600:])
    return json.loads(line[-1][7:]), ""


# ════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def main():
    print("check_et_day_bounds")
    try:
        import utils.time_utils as TU
        import database.trade_logger as TL
        from warehouse import s3_push as SP
        from analysis import commitment as CM
        from analysis import volatility_measures as VM
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2

    # ── E1 day length per day key ──────────────────────────────────────────────────────────────────────────────────
    days = {date(2026, 3, 8): 23.0, date(2026, 11, 1): 25.0, date(2026, 7, 14): 24.0, date(2026, 11, 24): 24.0}
    keys = {
        "trade_logger._et_date": lambda t: TL.TradeLogger._et_date(t.isoformat()),
        "s3_push._et_day": lambda t: SP._et_day(t.isoformat()),
        "s3_push.candle_dt(5m)": lambda t: SP.candle_dt(int(t.timestamp() * 1000), "5m"),
        "commitment._et_date": lambda t: CM._et_date(t.timestamp()).isoformat(),
    }
    bad = []
    for d, want in days.items():
        t0 = datetime(d.year, d.month, d.day, tzinfo=UTC) - timedelta(days=1)
        grid = [t0 + timedelta(minutes=15 * i) for i in range(4 * 24 * 3)]
        for name, fn in keys.items():
            hours = sum(1 for t in grid if fn(t) == d.isoformat()) / 4.0
            if hours != want:
                bad.append(f"{name} {d}: {hours} h (want {want})")
    check("E1a the ET day is 23 h on 2026-03-08, 25 h on 2026-11-01 and 24 h otherwise, for every day key", not bad,
          "; ".join(bad[:4]))
    bad = []
    for d in (date(2026, 3, 6), date(2026, 3, 9), date(2026, 10, 30), date(2026, 11, 2)):
        t = et(d.year, d.month, d.day, 21, 0).astimezone(UTC)
        for name, fn in keys.items():
            if fn(t) != d.isoformat():
                bad.append(f"{name} {t.isoformat()} -> {fn(t)} (want {d})")
    check("E1b a row stamped 21:00 ET (the next UTC day) files under its ET date on both sides of each switch", not bad,
          "; ".join(bad[:4]))
    bad = [f"{d}: {SP.candle_dt(int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() * 1000), '1d')}"
           for d in (date(2026, 3, 9), date(2026, 11, 2), date(2026, 11, 24))
           if SP.candle_dt(int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp() * 1000), "1d") != d.isoformat()]
    check("E1c a daily candle stamped 00:00 UTC is that session's bar after each switch (TEST r36)", not bad,
          "; ".join(bad))

    # ── E2 / E3 the one-per-session count and the P&L day ─────────────────────────────────────────────────────────
    import datetime as _dtmod
    real_dt = _dtmod.datetime
    real_tl = (TL.now_et, TL.now_utc)

    def pinned(dt):
        class FakeDT(real_dt):
            @classmethod
            def now(cls, tz=None):
                return dt.astimezone(tz) if tz is not None else dt.astimezone(UTC).replace(tzinfo=None)
        return FakeDT

    def stamp(t):
        return t.astimezone(UTC).isoformat()          # the format log_entry writes (ts_for_db)

    sessions = [(date(2026, 3, 9), date(2026, 3, 6)), (date(2026, 11, 2), date(2026, 10, 30)),
                (date(2026, 11, 24), date(2026, 11, 23))]
    bad2, bad3 = [], []
    for i, (d, prev) in enumerate(sessions):
        db = os.path.join(_TD, f"tl{i}.db")
        tl = TL.TradeLogger(db_path=db, paper_trading=True)
        c = sqlite3.connect(db)
        rows = [("today", "RunawayContinuation", stamp(et(d.year, d.month, d.day, 9, 31)), "open", None),
                ("prev", "RunawayContinuation", stamp(et(prev.year, prev.month, prev.day, 15, 59)), "open", None),
                ("today_c", "PARK", stamp(et(d.year, d.month, d.day, 15, 30)), "closed", -125.0),
                ("prev_c", "PARK", stamp(et(prev.year, prev.month, prev.day, 15, 30)), "closed", 999.0)]
        for tid, strat, ts, status, pnl in rows:
            c.execute("INSERT INTO trades (trade_id, strategy, entry_time, status, pnl_usd, paper_trade) "
                      "VALUES (?,?,?,?,?,1)", (tid, strat, ts, status, pnl))
        c.commit()
        c.close()
        for h in (10, 21):
            now = et(d.year, d.month, d.day, h, 0)
            _dtmod.datetime = pinned(now)
            try:
                n = tl.count_today("RunawayContinuation")
            finally:
                _dtmod.datetime = real_dt
            if n != 1:
                bad2.append(f"{d} {h}:00 ET count_today={n} (want 1)")
        now = et(d.year, d.month, d.day, 21, 0)
        TL.now_et, TL.now_utc = (lambda: now), (lambda: now.astimezone(UTC))
        try:
            pnl, summ = tl.realized_pnl_today(), tl.today_summary()
        finally:
            TL.now_et, TL.now_utc = real_tl
        if pnl != -125.0 or summ.get("total") != 1:
            bad3.append(f"{d} 21:00 ET pnl={pnl} total={summ.get('total')} (want -125.0 / 1)")
    check("E2 count_today counts the day's 09:31 entry and not the previous session's, at 10:00 and 21:00 ET, across DST",
          not bad2, "; ".join(bad2[:4]))
    check("E3 realized_pnl_today / today_summary at 21:00 ET hold the day's close only, across DST", not bad3,
          "; ".join(bad3[:4]))

    # ── E4 a UTC host ──────────────────────────────────────────────────────────────────────────────────────────────
    bad = []
    bad7 = []
    for d in (date(2026, 11, 24), date(2026, 7, 14)):
        r, err = run_child(et(d.year, d.month, d.day, 21, 0))
        if r is None:
            bad.append(f"{d} 21:00 child failed: {err}")
            bad7.append(f"{d} 21:00 child failed")
            continue
        if r.get("oi_today") != d.isoformat():
            bad7.append(f"{d} 21:00 ET open_interest._today()={r.get('oi_today')}")
        for k in ("today_et", "now_et_date", "query_prefix", "session_start_date", "risk_et_date", "order_guard_day",
                  "shadow_day"):
            if r.get(k) != d.isoformat():
                bad.append(f"{d} 21:00 ET {k}={r.get(k)}")
        if r.get("is_rth") or r.get("entries_open") or r.get("frac") != 0.0:
            bad.append(f"{d} 21:00 ET is_rth={r.get('is_rth')} entries_open={r.get('entries_open')} frac={r.get('frac')}")
        if r.get("host_local_date") == d.isoformat():
            bad.append(f"{d}: the child's host clock is not UTC (local date {r.get('host_local_date')}) - the case "
                       "proves nothing")
        r, err = run_child(et(d.year, d.month, d.day, 14, 12))
        if r is None:
            bad.append(f"{d} 14:12 child failed: {err}")
            continue
        if not r.get("is_rth") or abs((r.get("frac") or 0) - 108 / 390) > 1e-9:
            bad.append(f"{d} 14:12 ET is_rth={r.get('is_rth')} frac={r.get('frac')} (want True, {108 / 390:.4f})")
    check("E4 on a UTC host every default day is the ET date at 21:00 ET, and 14:12 ET is RTH with 108/390 left",
          not bad, "; ".join(bad[:4]))
    check("E7 on a UTC host at 21:00 ET data/open_interest._today() is the ET date (r199 GATE.12)",
          not bad7, "; ".join(bad7[:4]))

    # ── E5 the session clock either side of each switch ───────────────────────────────────────────────────────────
    def from_utc(y, mo, d, h, mi):
        return datetime(y, mo, d, h, mi, tzinfo=UTC).astimezone(TU.ET)

    FW = (TU.FLATTEN_WINDOW_OPEN.hour, TU.FLATTEN_WINDOW_OPEN.minute)
    _m = FW[0] * 60 + FW[1] - 1
    FW_1 = (_m // 60, _m % 60)
    bad = []
    exp = [((2026, 3, 9, 13, 31), True), ((2026, 3, 9, 13, 29), False), ((2026, 11, 2, 13, 31), False),
           ((2026, 11, 2, 14, 31), True), ((2026, 3, 6, 14, 31), True), ((2026, 3, 6, 13, 31), False),
           ((2026, 10, 30, 13, 31), True), ((2026, 10, 30, 20, 1), False), ((2026, 11, 2, 20, 59), True),
           ((2026, 11, 2, 21, 0), False)]
    for args, want in exp:
        got = TU.is_rth(from_utc(*args))
        if got != want:
            bad.append(f"is_rth({args} UTC = {from_utc(*args).strftime('%H:%M %Z')})={got}")
    for d in (date(2026, 3, 6), date(2026, 3, 9), date(2026, 10, 30), date(2026, 11, 2)):
        if not TU.entries_open(et(d.year, d.month, d.day, 9, 36)) or TU.entries_open(et(d.year, d.month, d.day, 9, 34)):
            bad.append(f"entries_open {d} 09:34/09:36")
        if not TU.is_hard_close_time(et(d.year, d.month, d.day, *FW)) or \
                TU.is_hard_close_time(et(d.year, d.month, d.day, *FW_1)):
            bad.append(f"is_hard_close_time {d} {FW_1}/{FW}")
        if TU.close_anchored((16, 0), et(d.year, d.month, d.day, 10, 0)).hour != 16 or \
                TU.no_entries_today(et(d.year, d.month, d.day, 10, 0)):
            bad.append(f"full day {d}: close_anchored / no_entries_today")
    for d in (date(2026, 11, 27), date(2026, 12, 24)):
        y, mo, dd = d.year, d.month, d.day
        _hfd = TU.half_day_flatten_due
        try:
            TU.half_day_flatten_due = lambda *a, **k: False      # r227: the shifted DEP.12 pair, the 12:00 flatten aside
            shifted = (TU.is_hard_close_time(et(y, mo, dd, FW[0] - 3, FW[1]))
                       and not TU.is_hard_close_time(et(y, mo, dd, FW_1[0] - 3, FW_1[1])))
        finally:
            TU.half_day_flatten_due = _hfd
        if not (TU.no_entries_today(et(y, mo, dd, 10, 0)) and not TU.entries_open(et(y, mo, dd, 10, 0))
                and TU.entries_open(et(y, mo, dd, 10, 0), "RunawayContinuation")                 # r227
                and TU.is_rth(et(y, mo, dd, 12, 59)) and not TU.is_rth(et(y, mo, dd, 13, 0))
                and shifted and TU.is_hard_close_time(et(y, mo, dd, FW[0] - 3, FW[1]))
                and TU.is_hard_close_time(et(y, mo, dd, 12, 0)) and not TU.is_hard_close_time(et(y, mo, dd, 11, 59))
                and TU.is_rth(from_utc(y, mo, dd, 17, 59)) and not TU.is_rth(from_utc(y, mo, dd, 18, 0))):
            bad.append(f"half day {d}")
    check("E5 is_rth / entries_open / the flatten window / half days are right either side of both DST switches",
          not bad, "; ".join(bad[:5]))

    # ── E6 the expected-move term ──────────────────────────────────────────────────────────────────────────────────
    bad = []
    for d in (date(2026, 3, 9), date(2026, 7, 14), date(2026, 11, 24)):
        for h, mi, want in ((14, 12, 108 / 390), (11, 45, 255 / 390)):
            t = et(d.year, d.month, d.day, h, mi).astimezone(UTC).astimezone(TU.ET)
            f = VM.session_fraction_remaining(t)
            if f is None or abs(f - want) > 1e-9:
                bad.append(f"{d} {h}:{mi:02d} ET frac={f} (want {want:.4f})")
        f1, f2 = (VM.session_fraction_remaining(et(d.year, d.month, d.day, 14, 12)),
                  VM.session_fraction_remaining(et(d.year, d.month, d.day, 11, 45)))
        m1, m2 = VM.expected_move_iv(600.0, 0.2, f1), VM.expected_move_iv(600.0, 0.2, f2)
        if not (m1 and m2 and abs(m1 / m2 - (f1 / f2) ** 0.5) < 1e-9):
            bad.append(f"{d} expected_move_iv {m1} / {m2}")
    check("E6 session_fraction_remaining is 108/390 at 14:12 ET and 255/390 at 11:45 ET, and the expected move follows it",
          not bad, "; ".join(bad[:4]))

    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(child() if CHILD else main())
