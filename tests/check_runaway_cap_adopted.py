#!/usr/bin/env python3
"""
tests/check_runaway_cap_adopted.py  v5.2
v5.2  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.1  2026-11-29  OTV5 r165 (PARK-LIVE.1; live only) — C5: PARK JOINS THE ADOPTED COUNT (QQQ's PARK goes live; the operator,
      2026-11-29: "Yes"). C5 drives the REAL main._attempt_park at 11:01 ET on a LIVE box (the signal call intercepted,
      the gate's plan skip recorded): an ADOPTED row entered this session on this box refuses PARK at the one-per-session
      gate ("one per session" at tries_per_session, the signal is never asked); with no row, or yesterday's ADOPTED row,
      PARK is asked; on a PAPER box today's ADOPTED row leaves PARK asked (paper never reads ADOPTED). Born red on r164
      (X1 alone: _X1_ADOPTED_COUNTS is Runaway only). Revert mutant M7 (PARK dropped from _X1_ADOPTED_COUNTS) -> C5.
v5.0  2026-11-28  OTV5 r164 (RUN.12; CTL-0014 X1, live only) — new. ON A LIVE BOX RUNAWAY'S ONE-PER-SESSION CAP COUNTS AN
      ADOPTED FILL AND A FILL WHOSE BOOKING RAISED; A PAPER BOX IS UNCHANGED. CTL-0014 (PRO-0018 F1 + F2): count_today
      counts rows by strategy name, so a Runaway fill that reached trades.db as "ADOPTED" (order_guard give-up, a restart
      between the fill and log_entry) left RUN.1's cap open; and a log_entry that raised after a confirmed live fill left
      no row, so the next tick fired Runaway again (one live fill per tick while the write fault held).

  C1  (a) LIVE, DRIVEN through main.attempt_new_entry on a pinned 10:00 ET tick: an ADOPTED row entered this session on
      this box refuses Runaway (it is not asked; its plan row reads "one per session" at gate tries_per_session); with no
      row, or with an ADOPTED row from yesterday (before ET midnight), Runaway is asked
  C2  (b) LIVE: a real EntryEngine(paper_trading=False) armed by main._x1_arm, the place stubbed to a confirmed fill
      (1 contract, counted) and log_entry raising sqlite3.OperationalError: enter() still raises (the error reaches the
      loop as before); the next tick's attempt_new_entry asks NOTHING (Runaway included: zero further place calls), one
      page "BOOKING FAILED AFTER A LIVE FILL" (a second failure does not page again); _one_per_session_used
      ("RunawayContinuation") is True from the latch alone (no row exists); _execute_entry_signal arms the engine it
      selected, right after selecting it (source)
  C2b the order guard's booking closure (_suspect_booking's fn) goes through the same wrapper: it latches the strategy
      even when log_entry writes nothing
  C3  (c) PAPER IS UNCHANGED: attempt_new_entry (strategies intercepted) every minute 09:30-15:44 and a real paper
      enter() every 30 minutes on a pinned day, with an ADOPTED row today in trades.db AND the latch pre-loaded for every
      setup, produce PAPER_DIGEST, the digest r163 1006468 produces (no latch, the same row); a paper engine and the
      paper wall's engine are never wrapped by _x1_arm
  C5  (v5.1, r165 PARK-LIVE.1) LIVE, the real _attempt_park at 11:01 ET: an ADOPTED row today refuses PARK at the
      one-per-session gate (not asked); no row, or yesterday's ADOPTED row, leaves it asked; a PAPER box with today's
      ADOPTED row asks PARK (unchanged)
  C4  (d) THE FIRST LIVE RUNAWAY IS UNCHANGED: live, empty book, no latch: Runaway is asked; a live enter() places once
      and books one RunawayContinuation row (paper_trade 0) exactly as r163 does
Born red on r163 (1006468) at C1 C2 C2b (C3 C4 are invariance checks, green on both trees by design; mutants M4 and M5
bite them). Revert mutants (tools in the build, never shipped): M1 no ADOPTED count -> C1; M2 latch after the booking ->
C2; M3 no halt -> C2; M4 the live test dropped (paper counts ADOPTED) -> C3; M5 the latch read for any strategy whatever
the key -> C4; M6 no _x1_arm call in _execute_entry_signal -> C2.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas / tastytrade).
Run:  python3 tests/check_runaway_cap_adopted.py
"""
import hashlib
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_runaway_cap_adopted_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)                     # always scratch: this checker writes trades rows
os.environ.pop("OT_DAILY_LOSS_LIMIT", None)
ET = ZoneInfo("America/New_York")
FAILED = []
PAPER_DIGEST = "14c962e6b04990c8"     # C3: r163 1006468 == r164 (the same drive, the same rows)
DAY = (2026, 11, 5)                 # a Thursday RTH session (the pinned clock); trades rows sit at the REAL clock


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def at(h, m, s=0):
    return datetime(*DAY, h, m, s, tzinfo=ET)


class _Pin:
    """Pin now_et / now_utc in every loaded module that holds the real function (check_blind_reacquire's sweep)."""
    def __init__(self, TU):
        self.real = {"now_et": TU.now_et, "now_utc": TU.now_utc}
        self.sw = []

    def set(self, dt):
        self.unset()
        fake = {"now_et": lambda: dt, "now_utc": lambda: dt.astimezone(timezone.utc)}
        self.sw = [(m, n) for m in list(sys.modules.values()) for n in self.real
                   if m is not None and getattr(m, n, None) is self.real[n]]
        for m, n in self.sw:
            setattr(m, n, fake[n])

    def unset(self):
        for m, n in self.sw:
            setattr(m, n, self.real[n])
        self.sw = []


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, r):
        try:
            self.lines.append(r.getMessage())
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
    """A time inside the REAL ET session window count_today reads ([ET midnight, ...]), and one before it."""
    now = datetime.now(timezone.utc)
    mid = now.astimezone(ET).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return max(mid + timedelta(seconds=1), now - timedelta(seconds=1)), mid - timedelta(hours=1)


def _reset_x1(MN):
    if hasattr(MN, "_LIVE_FILLED"):
        MN._LIVE_FILLED.clear()
    if hasattr(MN, "_X1"):
        MN._X1["halt"].clear()
        MN._X1["live"] = False


def main():
    print("check_runaway_cap_adopted")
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
    pin = _Pin(TU)
    for _h in logging.getLogger().handlers:
        if isinstance(_h, logging.StreamHandler) and not isinstance(_h, logging.FileHandler):
            _h.setLevel(logging.CRITICAL + 1)
    cap = _Cap()
    logging.getLogger().addHandler(cap)
    MN.time.sleep = lambda s: None
    pages = []
    OG._page = lambda text: pages.append(text)
    today_utc, yday_utc = _real_today_utc()

    class _MS:
        adx, trend_direction, structure_sequence = 20.0, "NEUTRAL", ""

    class _Ch:
        calls, puts, spot = [], [], 600.0

    def drive(dt, live):
        """attempt_new_entry at dt with every strategy intercepted; returns (asked, skips, err)."""
        asked, skips = [], []
        saved = {n: getattr(MN, n) for n in ("_attempt_park", "_attempt_ogap", "_attempt_hunt", "_safe_strategy",
                                             "_plan_skip_all", "_plan_skip", "get_chain_fetcher")}
        MN._attempt_park = lambda ctx, ms, state, chain=None: asked.append("PARK")
        MN._attempt_ogap = lambda ctx, ms, state, chain=None: asked.append("OGAP")
        MN._attempt_hunt = lambda ctx, ms, state, **k: asked.append("LiquidityHunt")
        MN._safe_strategy = lambda name, fn, ctx=None: (asked.append(name), None)[1]
        MN._plan_skip_all = lambda reason, gate="": skips.append(("*", gate, reason))
        MN._plan_skip = lambda name, reason, gate="": skips.append((name, gate, reason))

        def _no_fetch():
            raise AssertionError("a chain fetch (broker data call)")
        MN.get_chain_fetcher = _no_fetch
        st = MN.BotState()
        st.paper_trading = not live
        err = ""
        pin.set(dt)
        try:
            MN.attempt_new_entry({"price": 600.0, "chain": _Ch(), "macro": {}, "symbol": "QQQ"}, _MS(), st)
        except Exception as e:                                  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
        finally:
            pin.unset()
            for n, v in saved.items():
                setattr(MN, n, v)
        return asked, skips, err

    def rc_refused(skips):
        return any(n == "RunawayContinuation" and g == "tries_per_session" and "one per session" in r
                   for (n, g, r) in skips)

    sig = OptionsSignal(strategy_name="RunawayContinuation", setup_type="orb_long", option_side="call", strike=601.0,
                        entry_premium=0.85, underlying_entry=600.0,
                        contract=OptionContract(symbol="QQQ   261105C00601000", strike=601.0, mark=0.85))

    class _Sizing:
        allowed, contracts, total_cost = True, 1, 85.0

    def live_engine(log_raises):
        eng = EE.EntryEngine(paper_trading=False)
        places = []

        def _place(signal, contracts):
            places.append(contracts)
            return 0.85, "OID%d" % len(places), contracts
        eng._place_single_leg = _place
        if log_raises:
            class _TL:
                def __getattr__(self, k):
                    if k == "log_entry":
                        def _boom(rec):
                            raise sqlite3.OperationalError("disk I/O error")
                        return _boom
                    return getattr(get_trade_logger(), k)
            eng._trade_logger = _TL()
        return eng, places

    # ── C1 (a) an ADOPTED row today refuses Runaway on a live box ───────────
    ok1, d1 = False, ""
    try:
        _reset_x1(MN)
        _clear_rows()
        a0, s0, e0 = drive(at(10, 0), live=True)
        _ins("ADOPTED", yday_utc, "adopt-yday")
        ay, sy, ey = drive(at(10, 0, 15), live=True)
        _ins("ADOPTED", today_utc, "adopt-today")
        a1, s1, e1 = drive(at(10, 0, 30), live=True)
        ok1 = (not (e0 or ey or e1) and "RunawayContinuation" in a0 and "RunawayContinuation" in ay
               and "RunawayContinuation" not in a1 and rc_refused(s1) and not rc_refused(s0) and not rc_refused(sy))
        d1 = f"empty asked={a0} err={e0}; yesterday asked={ay} err={ey}; today asked={a1} refused={rc_refused(s1)} err={e1}"
    except Exception as exc:                                    # noqa: BLE001
        d1 = f"{type(exc).__name__}: {exc}"
    check("C1 (a) LIVE: an ADOPTED row entered this session refuses Runaway at the one-per-session gate; no row, or "
          "yesterday's ADOPTED row, leaves it asked", ok1, d1)

    # ── C2 (b) log_entry raising after a live fill blocks the next tick ─────
    ok2, d2 = False, ""
    try:
        _reset_x1(MN)
        _clear_rows()
        pages.clear()
        eng, places = live_engine(log_raises=True)
        arm = getattr(MN, "_x1_arm", None)
        if arm is not None:
            arm(eng)
        pin.set(at(10, 1))
        raised = ""
        try:
            eng.enter(sig, _Sizing())
        except Exception as e:                                  # noqa: BLE001
            raised = type(e).__name__
        finally:
            pin.unset()
        rows = get_trade_logger().count_today("RunawayContinuation")
        a2, s2, e2 = drive(at(10, 1, 15), live=True)
        pin.set(at(10, 1, 20))
        try:
            used = MN._one_per_session_used("RunawayContinuation")
        finally:
            pin.unset()
        n_pages = len([p for p in pages if "BOOKING FAILED AFTER A LIVE FILL" in p])
        pin.set(at(10, 2))
        try:                                                    # a second failing booking: no second page
            eng._book_fill(sig, 0.85, "OIDX", 1, 1)
        except Exception:                                       # noqa: BLE001
            pass
        finally:
            pin.unset()
        n_pages2 = len([p for p in pages if "BOOKING FAILED AFTER A LIVE FILL" in p])
        src = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
        i_sel = src.find("entry_eng = _paper_wall.entry_engine() if _walled else get_entry_engine(state.paper_trading)")
        i_arm = src.find("_x1_arm(entry_eng)", i_sel)
        i_valid = src.find("if not signal.is_valid:", i_sel)
        armed_src = i_sel != -1 and i_arm != -1 and i_arm < i_valid
        ok2 = (raised == "OperationalError" and rows == 0 and places == [1] and not e2 and a2 == [] and used is True
               and n_pages == 1 and n_pages2 == 1 and armed_src)
        d2 = (f"raised={raised!r} rows={rows} places={places} next-tick asked={a2} err={e2} used={used} "
              f"pages={n_pages}/{n_pages2} armed_src={armed_src}")
    except Exception as exc:                                    # noqa: BLE001
        d2 = f"{type(exc).__name__}: {exc}"
    check("C2 (b) LIVE: log_entry raising after a confirmed fill still raises, and the next tick asks nothing (zero "
          "further places), pages once, and the cap reads used from the latch alone; _execute_entry_signal arms its "
          "engine", ok2, d2)

    # ── C2b the guard's booking closure latches too ─────────────────────────
    ok2b, d2b = False, ""
    try:
        _reset_x1(MN)
        _clear_rows()
        eng, _p = live_engine(log_raises=False)
        eng._trade_logger = type("_NoWrite", (), {"__getattr__": lambda self, k: (lambda *a, **kw: None)})()
        arm = getattr(MN, "_x1_arm", None)
        if arm is not None:
            arm(eng)
        bk = eng._suspect_booking(sig, 1, "QQQ   261105C00601000", "k", ("p",))
        pin.set(at(10, 3))
        try:
            bk["fn"](0.85, 1, "OIDG")
            if hasattr(MN, "_X1"):
                MN._X1["live"] = True
            used = MN._one_per_session_used("RunawayContinuation")
        finally:
            pin.unset()
        rows = get_trade_logger().count_today("RunawayContinuation")
        ok2b = rows == 0 and used is True
        d2b = f"rows={rows} used={used}"
    except Exception as exc:                                    # noqa: BLE001
        d2b = f"{type(exc).__name__}: {exc}"
    check("C2b LIVE: a fill booked by the order guard's closure latches the setup before its row (none written here)",
          ok2b, d2b)

    # ── C3 (c) paper unchanged: the digest ──────────────────────────────────
    ok3, d3 = False, ""
    try:
        _reset_x1(MN)
        _clear_rows()
        _ins("ADOPTED", today_utc, "adopt-today")
        if hasattr(MN, "_LIVE_FILLED"):
            for n in ("RunawayContinuation", "PARK", "OGAP", "LiquidityHunt"):
                MN._LIVE_FILLED.add((n, "%04d-%02d-%02d" % DAY))
        h = hashlib.sha256()
        n_asked = 0
        for mins in range(9 * 60 + 30, 15 * 60 + 45):
            a, s, e = drive(datetime(*DAY, mins // 60, mins % 60, 5, tzinfo=ET), live=False)
            n_asked += a.count("RunawayContinuation")
            h.update(repr((mins, a, sorted({(n, g) for (n, g, _r) in s}), e)).encode())
        peng = EE.EntryEngine(paper_trading=True)
        wall = None
        try:
            from execution import paper_wall as _pw
            wall = _pw.entry_engine()
        except Exception:                                       # noqa: BLE001
            pass
        arm = getattr(MN, "_x1_arm", None)
        if arm is not None:
            arm(peng)
            if wall is not None:
                arm(wall)
        unwrapped = ("_book_fill" not in vars(peng)) and (wall is None or "_book_fill" not in vars(wall))
        booked = []
        for mins in range(10 * 60, 15 * 60 + 31, 30):
            pin.set(datetime(*DAY, mins // 60, mins % 60, 30, tzinfo=ET))
            try:
                r = peng.enter(sig, _Sizing())
                booked.append((mins, None if r is None else (r.get("strategy"), r.get("contracts"),
                                                            r.get("entry_premium"), r.get("paper_trade"))))
            except Exception as e:                              # noqa: BLE001
                booked.append((mins, type(e).__name__))
            finally:
                pin.unset()
        with sqlite3.connect(_db()) as c:
            rows = c.execute("SELECT strategy, option_side, strike, contracts, entry_premium, paper_trade, status "
                             "FROM trades WHERE strategy != 'ADOPTED' ORDER BY entry_time, rowid").fetchall()
        h.update(repr(booked).encode())
        h.update(repr(rows).encode())
        dg = h.hexdigest()[:16]
        ok3 = dg == PAPER_DIGEST and n_asked > 0 and unwrapped
        d3 = f"digest={dg} want={PAPER_DIGEST} runaway_asked={n_asked} rows={len(rows)} unwrapped={unwrapped}"
        print(f"       ({d3})")
    except Exception as exc:                                    # noqa: BLE001
        d3 = f"{type(exc).__name__}: {exc}"
    check("C3 (c) PAPER UNCHANGED: with an ADOPTED row today and the latch pre-loaded, the minute-by-minute "
          "attempt_new_entry + paper enter() digest is r163's; paper engines are never wrapped", ok3, d3)

    # ── C4 (d) the first live Runaway is unchanged ──────────────────────────
    ok4, d4 = False, ""
    try:
        _reset_x1(MN)
        _clear_rows()
        a4, s4, e4 = drive(at(11, 0), live=True)
        eng, places = live_engine(log_raises=False)
        arm = getattr(MN, "_x1_arm", None)
        if arm is not None:
            arm(eng)
        pin.set(at(11, 0, 5))
        try:
            pin_used_before = MN._one_per_session_used("RunawayContinuation")
            rec = eng.enter(sig, _Sizing())
        finally:
            pin.unset()
        with sqlite3.connect(_db()) as c:
            rows = c.execute("SELECT strategy, contracts, entry_premium, paper_trade FROM trades").fetchall()
        ok4 = (not e4 and "RunawayContinuation" in a4 and not rc_refused(s4) and pin_used_before is False
               and rec is not None and places == [1] and rows == [("RunawayContinuation", 1, 0.85, 0)])
        d4 = (f"asked={a4} err={e4} used_before={pin_used_before} rec={'yes' if rec else None} places={places} "
              f"rows={rows}")
    except Exception as exc:                                    # noqa: BLE001
        d4 = f"{type(exc).__name__}: {exc}"
    check("C4 (d) LIVE, FIRST RUNAWAY: asked on an empty book, places once, books one RunawayContinuation row "
          "(paper_trade 0), exactly as r163", ok4, d4)

    # ── C5 (v5.1, r165 PARK-LIVE.1) an ADOPTED row today refuses PARK on a live box ──
    ok5, d5 = False, ""
    try:
        def park_drive(dt, live):
            """the REAL _attempt_park at dt, its signal call intercepted; returns (asked, skips, err)."""
            asked, skips = [], []
            saved = {n: getattr(MN, n) for n in ("_safe_strategy", "_plan_skip", "_execute_entry_signal",
                                                 "get_chain_fetcher")}
            MN._safe_strategy = lambda name, fn, ctx=None: (asked.append(name), None)[1]
            MN._plan_skip = lambda name, reason, gate="": skips.append((name, gate, reason))
            MN._execute_entry_signal = lambda *a, **k: asked.append("EXECUTED")

            def _no_fetch():
                raise AssertionError("a chain fetch (broker data call)")
            MN.get_chain_fetcher = _no_fetch
            st = MN.BotState()
            st.paper_trading = not live
            MN._X1["live"] = live
            err = ""
            pin.set(dt)
            try:
                MN._attempt_park({"price": 600.0, "chain": _Ch(), "macro": {}, "symbol": "QQQ"}, _MS(), st,
                                 chain=_Ch())
            except Exception as e:                              # noqa: BLE001
                err = f"{type(e).__name__}: {e}"
            finally:
                pin.unset()
                MN._X1["live"] = False
                for n, v in saved.items():
                    setattr(MN, n, v)
            return asked, skips, err

        def park_refused(skips):
            return any(n == "PARK" and g == "tries_per_session" and "one per session" in r for (n, g, r) in skips)

        _reset_x1(MN)
        _clear_rows()
        p0, q0, f0 = park_drive(at(11, 1), live=True)
        _ins("ADOPTED", yday_utc, "adopt-yday")
        py, qy, fy = park_drive(at(11, 1, 15), live=True)
        _ins("ADOPTED", today_utc, "adopt-today")
        p1, q1, f1 = park_drive(at(11, 1, 30), live=True)
        pp, qp, fp = park_drive(at(11, 1, 45), live=False)
        ok5 = (not (f0 or fy or f1 or fp) and p0 == ["PARK"] and py == ["PARK"] and p1 == [] and park_refused(q1)
               and not park_refused(q0) and not park_refused(qy) and pp == ["PARK"] and not park_refused(qp))
        d5 = (f"empty asked={p0} err={f0}; yesterday asked={py} err={fy}; today asked={p1} refused={park_refused(q1)} "
              f"err={f1}; paper today asked={pp} err={fp}")
    except Exception as exc:                                    # noqa: BLE001
        d5 = f"{type(exc).__name__}: {exc}"
    check("C5 (r165 PARK-LIVE.1) LIVE: an ADOPTED row entered this session refuses PARK at the one-per-session gate; no "
          "row, or yesterday's ADOPTED row, leaves it asked; a PAPER box still asks it", ok5, d5)

    logging.getLogger().removeHandler(cap)
    _reset_x1(MN)
    print(f"\n{'ALL PASS' if not FAILED else 'FAILED: ' + ', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
