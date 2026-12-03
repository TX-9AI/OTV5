#!/usr/bin/env python3
"""
tests/check_latch_warn_throttle.py  v5.0
v5.0  2026-12-03  OTV5 r173 (LOG.3; log only) — new. THE ONE-PER-SESSION LATCH WARNING LOGS ONCE PER STATE CHANGE, THEN
      AT MOST EVERY main.LATCH_WARN_REPEAT_S WHILE THE STATE HOLDS (REC-20261202-2; the operator, 2026-12-02: "Yes to the
      alert fix"). On 12-02 QQQ wrote "one-per-session: PARK already FILLED live this session (latched before booking)"
      1,140 times 11:01:37-16:05:13 ET (and the RunawayContinuation twin 1,466 times).

  L1  the interval is one named constant: main.LATCH_WARN_REPEAT_S, a plain module assignment, 1800 s (30 min)
  L2  12-02 REPLAYED: a LIVE box, PARK latched, _one_per_session_used("PARK") read every 15 s from 11:01:37 to 16:05:13
      ET (the throttle's clock pinned to the same instant) returns True every read and logs 11 lines, not 1,215 (one
      per read): the first at 11:01:37 with r171's text byte for byte, then one per 30 min, each "(unchanged since
      11:01:37 ET; N identical checks not logged)" with the exact N
  L3  THE INTERVAL: a repeat at +1799 s logs nothing, at +1800 s logs one line
  L4  ONE LINE PER STATE CHANGE: PARK and RunawayContinuation latched log one line each (keys are per strategy); the
      latch cleared (False, no line) then set again logs at once; the next ET day's latch logs at once; latched ->
      ADOPTED-slot (its own line, r171's text) logs at once; the ADOPTED-slot line is throttled the same way
  L5  the "check failed CLOSED" warning is NOT throttled (one line per failing read, as r171)
  L6  NEVER RAISES: the throttle's clock and now_et raising -> _one_per_session_used returns the same value and logs
      the line as r171 did (every read)
  L7  BYTE-IDENTICAL TRADING with the throttle on, off (LATCH_WARN_REPEAT_S = 0: every read logs, r171's count) and
      raising: a live day - a real EntryEngine(paper_trading=False) armed by _x1_arm places Runaway once at 10:00 (the
      place stubbed, counted), then attempt_new_entry (strategies intercepted) and the REAL _attempt_park (signal and
      execution intercepted) every minute 10:01-15:59, then an ADOPTED row with the latch cleared, every minute again -
      yields one digest of every decision, plan skip, error, every non-latch log line, the place calls and the chain-
      fetch (broker data) calls; only the latch-line count differs (throttle << off == reads)
  L8  WIRING (AST): _one_per_session_used has no direct logger.warning of the latch or ADOPTED-slot text (both go
      through _latch_warn); its failed-CLOSED logger.warning is still direct
Born red on r171 (e3b7e1c) at L1 L2 L3 L4 L6 L7 L8 (L5 is an invariance check; L7 needs _latch_warn). MEASURED at build:
the L7 drive on r171 (no throttle) digests 503f6045ef3e3926 with 2,842 latch lines, the same digest as r173 with the
throttle on (48 lines), off and raising. NOT RUN (exit 2), never FAIL, when the
imports cannot load (e.g. a bare python3, no pandas / tastytrade).
Run:  python3 tests/check_latch_warn_throttle.py
"""
import ast
import hashlib
import logging
import os
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_latch_warn_throttle_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)                     # always scratch: this checker writes trades rows
os.environ.pop("OT_DAILY_LOSS_LIMIT", None)
ET = ZoneInfo("America/New_York")
FAILED = []
DAY = (2026, 12, 2)                 # the 12-02 QQQ session (the pinned clock); trades rows sit at the REAL clock
LATCH_TXT = "one-per-session: %s already FILLED live this session (latched before booking)"
ADOPT_TXT = "one-per-session: an ADOPTED position was taken on this box today - it is %s's slot"
FAIL_TXT = "one-per-session check failed CLOSED for"


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def at(h, m, s=0, day=DAY):
    return datetime(*day, h, m, s, tzinfo=ET)


class _Pin:
    """Pin now_et / now_utc in every loaded module that holds the real function, and main._latch_clock (if present)
    to the same instant."""
    def __init__(self, TU, MN):
        self.real = {"now_et": TU.now_et, "now_utc": TU.now_utc}
        self.MN = MN
        self.clock0 = getattr(MN, "_latch_clock", None)
        self.sw = []

    def set(self, dt):
        self.unset()
        fake = {"now_et": lambda: dt, "now_utc": lambda: dt.astimezone(timezone.utc)}
        self.sw = [(m, n) for m in list(sys.modules.values()) for n in self.real
                   if m is not None and getattr(m, n, None) is self.real[n]]
        for m, n in self.sw:
            setattr(m, n, fake[n])
        if self.clock0 is not None:
            self.MN._latch_clock = lambda: dt.timestamp()

    def unset(self):
        for m, n in self.sw:
            setattr(m, n, self.real[n])
        self.sw = []
        if self.clock0 is not None:
            self.MN._latch_clock = self.clock0


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, r):
        try:
            self.lines.append((r.levelname, r.getMessage()))
        except Exception:                                       # noqa: BLE001
            pass


def _db():
    return os.environ["OT_TRADES_DB"]


def _clear_rows():
    with sqlite3.connect(_db()) as c:
        c.execute("DELETE FROM trades")


def _ins(strategy, when_utc, tid):
    with sqlite3.connect(_db()) as c:
        c.execute("INSERT INTO trades (trade_id, strategy, entry_time, status) VALUES (?,?,?,?)",
                  (tid, strategy, when_utc.strftime("%Y-%m-%d %H:%M:%S"), "open"))


def _real_today_utc():
    now = datetime.now(timezone.utc)
    mid = now.astimezone(ET).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return max(mid + timedelta(seconds=1), now - timedelta(seconds=1))


def _is_latch(msg):
    return "latched before booking" in msg or "an ADOPTED position was taken on this box today" in msg


def main():
    print("check_latch_warn_throttle")
    try:
        import pandas  # noqa: F401
        import main as MN
        import utils.time_utils as TU
        import execution.entry_engine as EE
        import execution.order_guard as OG
        from database.trade_logger import get_trade_logger
        from strategy.base_strategy import OptionsSignal
        from data.options_chain import OptionContract
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    try:
        from utils import blind_reacquire as BR
        BR.reset()
    except Exception:                                           # noqa: BLE001
        pass
    get_trade_logger()                                          # the scratch trades.db and its schema
    pin = _Pin(TU, MN)
    for _h in logging.getLogger().handlers:
        if isinstance(_h, logging.StreamHandler) and not isinstance(_h, logging.FileHandler):
            _h.setLevel(logging.CRITICAL + 1)
    cap = _Cap()
    logging.getLogger().addHandler(cap)
    MN.time.sleep = lambda s: None
    pages = []
    OG._page = lambda text: pages.append(text)
    today_utc = _real_today_utc()
    has = hasattr(MN, "_latch_warn")

    def reset():
        MN._LIVE_FILLED.clear()
        MN._X1["halt"].clear()
        MN._X1["live"] = False
        if hasattr(MN, "_LATCH_WARN"):
            MN._LATCH_WARN.clear()

    def latch_lines(start=0):
        return [m for (lv, m) in cap.lines[start:] if lv == "WARNING" and _is_latch(m)]

    def used(strategy, dt):
        pin.set(dt)
        try:
            return MN._one_per_session_used(strategy)
        finally:
            pin.unset()

    # ── L1 the constant ─────────────────────────────────────────────────────
    ok1, d1 = False, ""
    try:
        tree = ast.parse(open(os.path.join(ROOT, "main.py"), encoding="utf-8").read())
        assigns = [n for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "LATCH_WARN_REPEAT_S" for t in n.targets)]
        val = getattr(MN, "LATCH_WARN_REPEAT_S", None)
        ok1 = len(assigns) == 1 and val == 1800
        d1 = f"assigns={len(assigns)} value={val}"
    except Exception as exc:                                    # noqa: BLE001
        d1 = f"{type(exc).__name__}: {exc}"
    check("L1 the repeat interval is one named constant, main.LATCH_WARN_REPEAT_S = 1800 s (30 min)", ok1, d1)

    _clear_rows()

    # ── L2 12-02 replayed ───────────────────────────────────────────────────
    ok2, d2 = False, ""
    try:
        reset()
        MN._X1["live"] = True
        MN._LIVE_FILLED.add(("PARK", "%04d-%02d-%02d" % DAY))
        t0, t1 = at(11, 1, 37), at(16, 5, 13)
        n0 = len(cap.lines)
        reads, rets, t = 0, set(), t0
        while t <= t1:
            rets.add(used("PARK", t))
            reads += 1
            t += timedelta(seconds=15)
        got = latch_lines(n0)
        first = LATCH_TXT % "PARK"
        exp = [first]
        for k in range(1, 11):                                  # +30 min .. +300 min, 119 reads suppressed each
            exp.append(first + " (unchanged since 11:01:37 ET; %d identical checks not logged)" % 119)
        ok2 = rets == {True} and got == exp and reads == 1215
        d2 = f"reads={reads} returns={rets} lines={len(got)} first={got[:1]} second={got[1:2]} last={got[-1:]}"
        print(f"       (12-02 replay: {reads} reads -> {len(got)} lines)")
    except Exception as exc:                                    # noqa: BLE001
        d2 = f"{type(exc).__name__}: {exc}"
    finally:
        MN._X1["live"] = False
    check("L2 12-02 REPLAYED: PARK latched, a read every 15 s 11:01:37-16:05:13 ET -> True every read, 11 lines (the "
          "first r171's text, then one per 30 min with the exact suppressed count), not 1,215", ok2, d2)

    # ── L3 the interval edge ────────────────────────────────────────────────
    ok3, d3 = False, ""
    try:
        reset()
        MN._X1["live"] = True
        MN._LIVE_FILLED.add(("PARK", "%04d-%02d-%02d" % DAY))
        n0 = len(cap.lines)
        used("PARK", at(11, 0, 0))
        a = len(latch_lines(n0))
        used("PARK", at(11, 0, 0) + timedelta(seconds=1799))
        b = len(latch_lines(n0))
        used("PARK", at(11, 0, 0) + timedelta(seconds=1800))
        c = latch_lines(n0)
        ok3 = a == 1 and b == 1 and len(c) == 2 and c[1].endswith("(unchanged since 11:00:00 ET; 1 identical checks "
                                                                    "not logged)")
        d3 = f"after first={a} after +1799={b} after +1800={len(c)} last={c[-1:]}"
    except Exception as exc:                                    # noqa: BLE001
        d3 = f"{type(exc).__name__}: {exc}"
    finally:
        MN._X1["live"] = False
    check("L3 THE INTERVAL: +1799 s logs nothing, +1800 s logs one repeat line", ok3, d3)

    # ── L4 one line per state change ────────────────────────────────────────
    ok4, d4 = False, ""
    try:
        reset()
        MN._X1["live"] = True
        dk = "%04d-%02d-%02d" % DAY
        MN._LIVE_FILLED.update({("PARK", dk), ("RunawayContinuation", dk)})
        n0 = len(cap.lines)
        for s in range(0, 600, 15):                             # ten minutes, both latched
            used("PARK", at(11, 2) + timedelta(seconds=s))
            used("RunawayContinuation", at(11, 2) + timedelta(seconds=s))
        two = latch_lines(n0)
        a_ok = two == [LATCH_TXT % "PARK", LATCH_TXT % "RunawayContinuation"]
        MN._LIVE_FILLED.discard(("PARK", dk))                   # cleared: False, no line
        n1 = len(cap.lines)
        r_clear = used("PARK", at(11, 12))
        cl = latch_lines(n1)
        MN._LIVE_FILLED.add(("PARK", dk))                       # set again: logs at once
        r_again = used("PARK", at(11, 12, 15))
        again = latch_lines(n1)
        nxt = (2026, 12, 3)                                     # the next ET day's latch logs at once
        MN._LIVE_FILLED.add(("PARK", "%04d-%02d-%02d" % nxt))
        n2 = len(cap.lines)
        used("PARK", at(9, 45, 0, nxt))
        used("PARK", at(9, 45, 15, nxt))
        nd = latch_lines(n2)
        MN._LIVE_FILLED.clear()                                 # latched -> ADOPTED slot: its own line at once
        _ins("ADOPTED", today_utc, "adopt-today")
        n3 = len(cap.lines)
        r_ad = []
        for s in range(0, 1815, 15):
            r_ad.append(used("PARK", at(9, 46, 0, nxt) + timedelta(seconds=s)))
        ad = latch_lines(n3)
        _clear_rows()
        ok4 = (a_ok and r_clear is False and cl == [] and r_again is True and again == [LATCH_TXT % "PARK"]
               and nd == [LATCH_TXT % "PARK"] and set(r_ad) == {True} and len(ad) == 2
               and ad[0] == ADOPT_TXT % "PARK" and ad[1].startswith(ADOPT_TXT % "PARK" + " (unchanged since 09:46:00 ET; "))
        d4 = (f"both={two} cleared ret={r_clear} lines={cl} again={again} next day={nd} adopted rets={set(r_ad)} "
              f"lines={ad}")
    except Exception as exc:                                    # noqa: BLE001
        d4 = f"{type(exc).__name__}: {exc}"
    finally:
        MN._X1["live"] = False
        _clear_rows()
    check("L4 ONE LINE PER STATE CHANGE: per strategy; cleared then set logs at once; the next day logs at once; the "
          "ADOPTED-slot line is its own state and throttled the same way", ok4, d4)

    # ── L5 failed-CLOSED not throttled ──────────────────────────────────────
    ok5, d5 = False, ""
    try:
        reset()
        import database.trade_logger as TLM
        real = TLM.get_trade_logger

        class _Boom:
            def count_today(self, s):
                raise sqlite3.OperationalError("database is locked")
        TLM.get_trade_logger = lambda: _Boom()
        try:
            n0 = len(cap.lines)
            rr = [used("PARK", at(12, 0, s)) for s in range(0, 60, 15)]
        finally:
            TLM.get_trade_logger = real
        fl = [m for (lv, m) in cap.lines[n0:] if lv == "WARNING" and m.startswith(FAIL_TXT)]
        ok5 = rr == [True] * 4 and len(fl) == 4
        d5 = f"returns={rr} failed-closed lines={len(fl)}"
    except Exception as exc:                                    # noqa: BLE001
        d5 = f"{type(exc).__name__}: {exc}"
    check("L5 the \"check failed CLOSED\" warning is not throttled (one line per failing read)", ok5, d5)

    # ── L6 never raises ─────────────────────────────────────────────────────
    ok6, d6 = False, ""
    try:
        reset()
        MN._X1["live"] = True
        dk = "%04d-%02d-%02d" % DAY
        MN._LIVE_FILLED.add(("PARK", dk))
        n0 = len(cap.lines)
        rr = []
        for s in range(0, 60, 15):
            pin.set(at(12, 0, s))

            def _boom():
                raise RuntimeError("clock")
            MN._latch_clock = _boom
            try:
                rr.append(MN._one_per_session_used("PARK"))
            finally:
                pin.unset()
        got = latch_lines(n0)
        ok6 = has and rr == [True] * 4 and got == [LATCH_TXT % "PARK"] * 4
        d6 = f"has _latch_warn={has} returns={rr} lines={got}"
    except Exception as exc:                                    # noqa: BLE001
        d6 = f"{type(exc).__name__}: {exc}"
    finally:
        MN._X1["live"] = False
    check("L6 NEVER RAISES: the throttle's clock raising -> same return, the line logged as r171 (every read)", ok6, d6)

    # ── L7 byte-identical trading, throttle on / off / raising ──────────────
    ok7, d7 = False, ""
    try:
        class _MS:
            adx, trend_direction, structure_sequence = 20.0, "NEUTRAL", ""

        class _Ch:
            calls, puts, spot = [], [], 600.0

        sig = OptionsSignal(strategy_name="RunawayContinuation", setup_type="orb_long", option_side="call",
                            strike=601.0, entry_premium=0.85, underlying_entry=600.0,
                            contract=OptionContract(symbol="QQQ   261202C00601000", strike=601.0, mark=0.85))

        class _Sizing:
            allowed, contracts, total_cost = True, 1, 85.0

        def run(mode):
            reset()
            _clear_rows()
            saved_rep = getattr(MN, "LATCH_WARN_REPEAT_S", None)
            saved_clock = pin.clock0
            if mode == "off":
                MN.LATCH_WARN_REPEAT_S = 0
            if mode == "raising":
                def _boom():
                    raise RuntimeError("clock")
                pin.clock0 = None                               # leave the raising clock in place
                MN._latch_clock = _boom
            fetches, places, h = [], [], hashlib.sha256()
            n0 = len(cap.lines)
            names = ("_attempt_park", "_attempt_ogap", "_attempt_hunt", "_safe_strategy", "_plan_skip_all",
                     "_plan_skip", "get_chain_fetcher", "_execute_entry_signal")
            saved = {n: getattr(MN, n) for n in names}
            try:
                eng = EE.EntryEngine(paper_trading=False)

                def _place(signal, contracts):
                    places.append(contracts)
                    return 0.85, "OID%d" % len(places), contracts
                eng._place_single_leg = _place
                MN._x1_arm(eng)
                pin.set(at(10, 0, 5))
                try:
                    rec = eng.enter(sig, _Sizing())
                finally:
                    pin.unset()
                h.update(repr(None if rec is None else (rec.get("strategy"), rec.get("contracts"),
                                                        rec.get("paper_trade"))).encode())
                MN._LIVE_FILLED.add(("PARK", "%04d-%02d-%02d" % DAY))   # PARK filled live at 11:01 (the 12-02 day)

                def tick(dt):
                    asked, skips = [], []
                    MN._safe_strategy = lambda name, fn, ctx=None: (asked.append(name), None)[1]
                    MN._plan_skip_all = lambda reason, gate="": skips.append(("*", gate, reason))
                    MN._plan_skip = lambda name, reason, gate="": skips.append((name, gate, reason))
                    MN._execute_entry_signal = lambda *a, **k: asked.append("EXECUTED")

                    def _fetch():
                        fetches.append(dt)
                        raise AssertionError("a chain fetch (broker data call)")
                    MN.get_chain_fetcher = _fetch
                    st = MN.BotState()
                    st.paper_trading = False
                    err = ""
                    pin.set(dt)
                    try:
                        MN._attempt_park = saved["_attempt_park"]
                        MN._X1["live"] = True
                        try:
                            MN._attempt_park({"price": 600.0, "chain": _Ch(), "macro": {}, "symbol": "QQQ"}, _MS(),
                                             st, chain=_Ch())
                        except Exception as e:                  # noqa: BLE001
                            err += f"park {type(e).__name__}: {e};"
                        MN._attempt_park = lambda ctx, ms, state, chain=None: asked.append("PARK")
                        MN._attempt_ogap = lambda ctx, ms, state, chain=None: asked.append("OGAP")
                        MN._attempt_hunt = lambda ctx, ms, state, **k: asked.append("LiquidityHunt")
                        try:
                            MN.attempt_new_entry({"price": 600.0, "chain": _Ch(), "macro": {}, "symbol": "QQQ"},
                                                 _MS(), st)
                        except Exception as e:                  # noqa: BLE001
                            err += f"entry {type(e).__name__}: {e};"
                        u = (MN._one_per_session_used("PARK"), MN._one_per_session_used("RunawayContinuation"))
                    finally:
                        pin.unset()
                    h.update(repr((dt.isoformat(), asked, skips, err, u)).encode())

                for mins in range(10 * 60 + 1, 16 * 60):
                    tick(at(mins // 60, mins % 60, 5))
                MN._LIVE_FILLED.clear()                         # a restart: the latch gone, the fill adopted
                _clear_rows()
                _ins("ADOPTED", today_utc, "adopt-today")
                for mins in range(10 * 60 + 1, 16 * 60):
                    tick(at(mins // 60, mins % 60, 35))
            finally:
                for n, v in saved.items():
                    setattr(MN, n, v)
                MN._X1["live"] = False
                pin.clock0 = saved_clock
                if saved_clock is not None:
                    MN._latch_clock = saved_clock
                if saved_rep is not None:
                    MN.LATCH_WARN_REPEAT_S = saved_rep
                _clear_rows()
            lines = cap.lines[n0:]
            other = [(lv, re.sub(r"\b[0-9a-f]{8}\b", "<trade id>", m)) for (lv, m) in lines   # ids are random
                     if not (lv == "WARNING" and _is_latch(m))]
            h.update(repr(other).encode())
            h.update(repr((places, len(fetches))).encode())
            nl = sum(1 for (lv, m) in lines if lv == "WARNING" and _is_latch(m))
            return h.hexdigest()[:16], nl, places, len(fetches)

        on = run("on")
        off = run("off")
        rz = run("raising")
        ok7 = (has and on[0] == off[0] == rz[0] and on[2] == [1] and on[3] == 0
               and 0 < on[1] < off[1] // 20 and off[1] == rz[1] and off[1] >= 4 * 359)
        d7 = f"on={on} off={off} raising={rz}"
        print(f"       (digest {on[0]}: latch lines on={on[1]} off={off[1]} raising={rz[1]}; places={on[2]} "
              f"chain fetches={on[3]})")
    except Exception as exc:                                    # noqa: BLE001
        d7 = f"{type(exc).__name__}: {exc}"
    check("L7 BYTE-IDENTICAL TRADING: a live day's decisions, plan skips, errors, non-latch log lines, place calls and "
          "chain fetches digest the same with the throttle on, off and raising; only the latch-line count differs", ok7,
          d7)

    # ── L8 wiring ───────────────────────────────────────────────────────────
    ok8, d8 = False, ""
    try:
        tree = ast.parse(open(os.path.join(ROOT, "main.py"), encoding="utf-8").read())
        fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_one_per_session_used"][0]
        direct, via = [], []
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) \
                    and isinstance(n.args[0].value, str):
                f = ast.unparse(n.func)
                txt = n.args[0].value
                if f == "logger.warning":
                    direct.append(txt)
            if isinstance(n, ast.Call) and ast.unparse(n.func) == "_latch_warn":
                via.append(" ".join(a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)))
        ok8 = (not any("latched before booking" in t or "ADOPTED position" in t for t in direct)
               and any(t.startswith(FAIL_TXT) for t in direct)
               and any(LATCH_TXT in t for t in via) and any(ADOPT_TXT in t for t in via))
        d8 = f"direct={direct} via _latch_warn={via}"
    except Exception as exc:                                    # noqa: BLE001
        d8 = f"{type(exc).__name__}: {exc}"
    check("L8 WIRING: the latch and ADOPTED-slot warnings go through _latch_warn; failed-CLOSED stays direct", ok8, d8)

    print(f"{'FAILED: ' + ' '.join(FAILED) if FAILED else 'ALL PASS'}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
