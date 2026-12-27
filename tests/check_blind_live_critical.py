#!/usr/bin/env python3
"""
tests/check_blind_live_critical.py  v5.1
v5.1  2026-12-27  OTV5 r233 (BLIND.4) — B3 RE-PINNED, NOT WEAKENED: since r233 a blind episode ends only on a tick that READ a
      fresh 1m bar (data/market_data.take_sight). The fixture's recovery window is a window of fresh reads, so drive()
      now also stubs main.take_sight (True exactly when the fixture's record is None, i.e. the bars were read and
      fresh). Every expected page, time and count is unchanged. The no-read case: tests/check_sight_needs_read.py.
v5.0  2026-12-04  OTV5 r176 (FEED.16; alert only) — new. A LIVE BOX BLIND FOR MORE THAN 120 s IN RTH IS AN EMERGENCY EVEN
      WITH NO POSITION, AND AN OPEN BLIND EPISODE IS RAISED AGAIN EVERY 15 MIN (INCIDENT BLIND_20261203; REC-20261203-9,
      the box half). 2026-12-03 NFLX (LIVE) and SPX were blind 09:37-15:45 ET; each sent ONE BOT IS BLIND page (blind
      45s, no open positions), routed to control as info; nothing escalated and control's triage never saw a second
      event.

  B1  notifications/alert_route.is_critical: BLD from a LIVE box (meta paper false) blind 121 s in RTH -> critical; 120 s,
      a paper box, a drill, outside RTH, no blind_for_s, an unreadable blind_for_s -> not (blind_live_critical); a
      BLIND with live open positions stays critical by its words; any other code is unchanged
  B2  12-03 REPLAYED through the REAL main._check_blindness, the REAL BlindnessLatch (3 ticks, 45 s) and the REAL
      send_blind_alert (only _send stubbed), one tick per 15 s, the clock pinned: NFLX (LIVE) blind from 09:39:18 ET
      to 15:44 ET pages at 09:40:03 (blind 45 s, NOT critical - unchanged), ONE critical page once blind > 120 s, then
      a critical "STILL BLIND" page every 15 min (26 pages, 25 critical); SPX (paper) pages at 09:40:03 and every
      15 min after (25 pages, none critical, each routed to control)
  B3  the edges: RECOVERED ends the re-raises (a new episode starts over: one page, then the 120 s page again); outside
      RTH (16:00 on) nothing is re-raised; the 15-min edge (899 s: none, 900 s: one)
  B4  NEVER RAISES: the alert manager raising, the trades read raising -> _check_blindness returns, every blind_* state
      field the same as without the re-raise (a failed trades read still pages, "position read FAILED")
  B5  ZERO TRADING CHANGE: through B2's 6-hour NFLX drive every order / broker / position-manager / entry name main.py
      holds is a recorder that raises - none is called; the state digest (every field but blind_reraise) is identical
      with the re-raise real and a no-op; AST: _blind_reraise calls nothing outside the read-and-alert set
  B6  the threshold is one named constant, 120 s (alert_route.BLIND_LIVE_CRIT_S), the re-raise 900 s
      (main.BLIND_RERAISE_EVERY_S); control's dtp alert_triage.BLIND_LIVE_CRIT_S is the same when dtp carries it
  B7  WIRING: _check_blindness calls _blind_reraise(state) last; send_blind_alert(reraise=None) is byte for byte the old
      page, reraise=k adds "STILL BLIND N min (re-raise k)" and meta reraise k
Born red on r173 (967d4ed) at B1 B2 B3 B5 B6 B7 (B4 is an invariance check that needs _blind_reraise). NOT RUN (exit 2)
when the imports cannot load (a bare python3 without pandas / tastytrade).
Run:  python3 tests/check_blind_live_critical.py
"""
import ast
import hashlib
import json
import os
import sys
import tempfile
import time as _real_time
import types
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "NFLX")
_TD = tempfile.mkdtemp(prefix="check_blind_live_critical_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)
ET = ZoneInfo("America/New_York")
FAILED = []
DTP = "/home/ubuntu/day_trader_pro"


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name.split()[0])


def et_epoch(h, m, s=0, day=(2026, 12, 3)):
    return datetime(*day, h, m, s, tzinfo=ET).timestamp()


class _Clock:
    """main.time / the latch's _time with a pinned .time(); everything else is the real module."""

    def __init__(self, t):
        self.t = t

    def time(self):
        return self.t

    def __getattr__(self, name):
        return getattr(_real_time, name)


def main():
    print("check_blind_live_critical")
    try:
        import pandas  # noqa: F401
        import main as M
        import notifications.alert_route as AR
        import notifications.alert_manager as AM
        import utils.blindness_latch as BL
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN: imports failed ({type(exc).__name__}: {exc})")
        return 2
    have = hasattr(M, "_blind_reraise") and hasattr(AR, "blind_live_critical")
    import logging
    for name in ("main", "notifications.alert_manager", "notifications.pager", "notifications.alert_route"):
        logging.getLogger(name).setLevel(logging.CRITICAL)

    # ── B1 ──────────────────────────────────────────────────────────────────
    rth, pre = et_epoch(9, 41, 33), et_epoch(8, 0)
    live = {"paper": False, "drill": False, "open": 0, "blind_for_s": 121.0}
    rows = []
    if have:
        f = AR.blind_live_critical
        rows = [
            ("live 121s rth", f("BLD", live, rth), True),
            ("live 120s rth", f("BLD", dict(live, blind_for_s=120.0), rth), False),
            ("paper 999s", f("BLD", dict(live, paper=True, blind_for_s=999.0), rth), False),
            ("mode PAPER", f("BLD", dict(live, mode="PAPER"), rth), False),
            ("drill", f("BLD", dict(live, drill=True), rth), False),
            ("pre-open", f("BLD", live, pre), False),
            ("16:00", f("BLD", live, et_epoch(16, 0)), False),
            ("15:59:59", f("BLD", live, et_epoch(15, 59, 59)), True),
            ("saturday", f("BLD", live, et_epoch(10, 0, day=(2026, 12, 5))), False),
            ("no blind_for_s", f("BLD", {"paper": False}, rth), False),
            ("garbage blind_for_s", f("BLD", dict(live, blind_for_s="x"), rth), False),
            ("SEE code", f("SEE", live, rth), False),
            ("meta None", f("BLD", None, rth), False),
        ]
        saved = AR._rth
        try:
            AR._rth = lambda now: True
            ic_live = AR.is_critical("BLD", "BOT IS BLIND | NFLX", live)
            ic_45 = AR.is_critical("BLD", "BOT IS BLIND | NFLX", dict(live, blind_for_s=45.0))
            ic_pos = AR.is_critical("BLD", "BOT IS BLIND | X | GO TO TASTYTRADE NOW AND MANAGE THEM",
                                    dict(live, blind_for_s=45.0, open=1))
            ic_msg = AR.is_critical("MSG", "hello", live)
            AR._rth = lambda now: False
            ic_off = AR.is_critical("BLD", "BOT IS BLIND | NFLX", live)
        finally:
            AR._rth = saved
        rows += [("is_critical live 121", ic_live, True), ("is_critical live 45", ic_45, False),
                 ("is_critical open positions", ic_pos, True), ("is_critical MSG", ic_msg, False),
                 ("is_critical outside RTH", ic_off, False)]
    bad = [r for r in rows if r[1] != r[2]]
    check("B1 is_critical: a LIVE box blind > 120 s in RTH is critical with no position; 120 s, paper, a drill, outside "
          "RTH or no duration are not; open live positions stay critical; other codes unchanged",
          have and not bad, "missing blind_live_critical" if not have else "wrong: %s" % bad)

    # ── the drive (B2-B5) ───────────────────────────────────────────────────
    class _Alert(AM.AlertManager):                              # the REAL send_blind_alert; only _send is stubbed
        def __init__(self, boom=False):
            self.sent, self.boom = [], boom

        def _send(self, msg, code="MSG", ref="", meta=None):
            if self.boom and (meta or {}).get("reraise"):          # only the re-raise's own send fails
                raise RuntimeError("telegram down")
            self.sent.append((msg, code, dict(meta or {}), M.time.time()))
            return True

    class _TL:
        def __init__(self, boom=False):
            self.boom = boom

        def get_open_trades_live(self):
            if self.boom:
                raise RuntimeError("db locked")
            return []

    trading_calls = []

    def _recorder(name):
        def _f(*a, **k):
            trading_calls.append(name)
            raise AssertionError("trading call %s from the blind path" % name)
        return _f

    import re as _re
    trade_names = [n for n in dir(M) if callable(getattr(M, n, None)) and _re.search(
        r"position_manager|broker|entry_engine|EntryEngine|place_|submit|flatten|order_guard|_attempt_|"
        r"get_client|exit_engine|reconcile|adopt", n, _re.I) and not n.startswith("__")]

    def drive(paper, start, end, recover_at=None, alert=None, tl=None, reraise=None):
        clk = _Clock(start)
        saved = {k: getattr(M, k) for k in ("time", "get_alert_manager", "get_trade_logger", "last_blindness",
                                            "clear_blindness", "_blind_reraise", "take_sight") + tuple(trade_names)}
        saved_bl = BL._time
        alert = alert or _Alert()
        try:
            M.time, BL._time = clk, clk
            M.get_alert_manager = lambda: alert
            M.get_trade_logger = lambda: (tl or _TL())
            blind = {"rec": {"cause": "BARS_STALE", "timeframe": "1m",
                             "fields": {"newest_bar": "2026-12-03 09:36:00-05:00", "age_s": 183, "limit_s": 180}}}
            M.last_blindness = lambda: blind["rec"]
            M.clear_blindness = lambda: None
            M.take_sight = lambda: blind["rec"] is None             # v5.1 (r233): a clean tick read fresh bars
            for n in trade_names:
                setattr(M, n, _recorder(n))
            if reraise == "noop":
                M._blind_reraise = lambda state, now=None: None
            latch = BL.BlindnessLatch(ticks_before_alert=3, seconds_before_alert=45)
            state = types.SimpleNamespace(blind_since=None, blind_paged=False, blind_last_line=0.0,
                                          blind_managing=0, errors_this_hour=0, paper_trading=paper,
                                          blind_latch=latch)
            t, raised = start, None
            while t <= end:
                clk.t = t
                if recover_at is not None and t >= recover_at[0] and (len(recover_at) < 2 or t < recover_at[1]):
                    blind["rec"] = None
                else:
                    blind["rec"] = blind["rec"] or {"cause": "BARS_STALE", "timeframe": "1m", "fields": {}}
                try:
                    M._check_blindness(state)
                except Exception as e:                          # noqa: BLE001
                    raised = e
                    break
                t += 15.0
        finally:
            for k, v in saved.items():
                setattr(M, k, v)
            BL._time = saved_bl
        return types.SimpleNamespace(pages=[p for p in alert.sent if p[1] == "BLD"], state=state, raised=raised,
                                     all=alert.sent)

    def is_crit_at(p):
        """route()'s decision for one captured page at the moment it was sent (the box's clock = the pinned clock)."""
        saved = AR.time
        try:
            AR.time = _Clock(p[3])
            return AR.is_critical(p[1], p[0], p[2])
        finally:
            AR.time = saved

    t_start, t_end = et_epoch(9, 39, 18), et_epoch(15, 44, 3)
    nf = drive(False, t_start, t_end) if have else None
    sp = drive(True, t_start, t_end) if have else None
    if have:
        nf_c = [is_crit_at(p) for p in nf.pages]
        sp_c = [is_crit_at(p) for p in sp.pages]
        nf_times = [datetime.fromtimestamp(p[3], ET).strftime("%H:%M:%S") for p in nf.pages]
        sp_times = [datetime.fromtimestamp(p[3], ET).strftime("%H:%M:%S") for p in sp.pages]
        first_ok = (nf_times[:2] == ["09:40:03", "09:41:33"] and nf.pages[0][2].get("blind_for_s") == 45.0
                    and nf.pages[0][2].get("reraise") is None and "STILL BLIND" not in nf.pages[0][0]
                    and nf_c[:2] == [False, True] and nf.pages[1][2].get("reraise") == 1)
        gaps = [round(b[3] - a[3]) for a, b in zip(nf.pages[1:], nf.pages[2:])]
        sgaps = [round(b[3] - a[3]) for a, b in zip(sp.pages, sp.pages[1:])]
        ok2 = (first_ok and len(nf.pages) == 26 and all(nf_c[1:]) and set(gaps) == {900}
               and all("STILL BLIND" in p[0] for p in nf.pages[1:])
               and len(sp.pages) == 25 and not any(sp_c) and set(sgaps) == {900} and sp_times[0] == "09:40:03"
               and [p[2].get("reraise") for p in sp.pages] == [None] + list(range(1, 25)))
        d2 = ("NFLX %d pages %s.. crit=%s gaps=%s | SPX %d pages %s.. crit=%s gaps=%s"
              % (len(nf.pages), nf_times[:3], nf_c[:3], sorted(set(gaps)), len(sp.pages), sp_times[:3],
                 any(sp_c), sorted(set(sgaps))))
    else:
        ok2, d2 = False, "missing _blind_reraise"
    check("B2 12-03 replayed: NFLX (LIVE) pages 09:40:03 (45 s, routed as before), ONE critical page once blind "
          "> 120 s (09:41:33), then a critical STILL BLIND page every 15 min to 15:44 (26 pages); SPX (paper) every "
          "15 min, none critical (25 pages)", ok2, d2)
    if have:
        print("        12-03 NFLX: %d pages (%d critical): %s .. %s" % (len(nf.pages), sum(nf_c), nf_times[:3],
                                                                         nf_times[-1]))

    # ── B3 ──────────────────────────────────────────────────────────────────
    if have:
        a = drive(False, et_epoch(10, 0), et_epoch(10, 30), recover_at=(et_epoch(10, 10), et_epoch(10, 12)))
        at = [datetime.fromtimestamp(p[3], ET).strftime("%H:%M:%S") for p in a.pages]
        sees = [p for p in a.all if p[1] == "SEE"]
        c = drive(False, et_epoch(15, 30), et_epoch(16, 30))
        ct = [datetime.fromtimestamp(p[3], ET).strftime("%H:%M:%S") for p in c.pages]
        # the 15-min edge: SPX first page 09:40:03 (tick at +45 s from 09:39:18); ticks 15 s apart land on +900 exactly
        e = drive(True, t_start, et_epoch(9, 55, 2))
        e2 = drive(True, t_start, et_epoch(9, 55, 3))
        ok3 = (at == ["10:00:45", "10:02:15", "10:12:45", "10:14:15", "10:29:15"] and len(sees) == 1
               and ct[:3] == ["15:30:45", "15:32:15", "15:47:15"] and len(c.pages) == 3
               and len(e.pages) == 1 and len(e2.pages) == 2)
        d3 = "recover=%s sees=%d | close=%s | edge 899=%d 900=%d" % (at, len(sees), ct, len(e.pages), len(e2.pages))
    else:
        ok3, d3 = False, "missing _blind_reraise"
    check("B3 edges: RECOVERED ends the re-raises and a new episode starts over (page, 120 s page, 15 min); nothing "
          "re-raised from 16:00; 899 s none, 900 s one", ok3, d3)

    # ── B4 ──────────────────────────────────────────────────────────────────
    def fields(st):
        return {k: v for k, v in vars(st).items() if k not in ("blind_latch", "blind_reraise")}
    if have:
        base = drive(False, t_start, et_epoch(10, 30), reraise="noop")
        b_alert = drive(False, t_start, et_epoch(10, 30), alert=_Alert(boom=True))
        b_tl = drive(False, t_start, et_epoch(10, 30), tl=_TL(boom=True))
        n_by_1030 = sum(1 for p in nf.pages if p[3] <= et_epoch(10, 30))
        ok4 = (all(x.raised is None for x in (b_alert, b_tl)) and fields(b_alert.state) == fields(base.state)
               and len(b_alert.pages) == 1
               and fields(b_tl.state) == fields(base.state) and len(b_tl.pages) == n_by_1030
               and "FAILED" in b_tl.pages[-1][0])
        d4 = "alert=%s tl=%s(pages %d of %d)" % (b_alert.raised, b_tl.raised, len(b_tl.pages), n_by_1030)
    else:
        ok4, d4 = False, "missing _blind_reraise"
    check("B4 never raises: the alert manager, the trades read raising -> _check_blindness returns, the blind state "
          "unchanged", ok4, d4)

    # ── B5 ──────────────────────────────────────────────────────────────────
    def digest(st):
        return hashlib.sha256(json.dumps(fields(st), sort_keys=True, default=str).encode()).hexdigest()[:16]
    if have:
        r_noop = drive(False, t_start, t_end, reraise="noop")
        src = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
        fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_blind_reraise")
        allowed = {"getattr", "isinstance", "float", "round", "abs", "bool", "str", "int", "time.time",
                   "latch.blind_for_s", "_dt.fromtimestamp", "is_rth", "get_trade_logger().get_open_trades_live",
                   "get_trade_logger", "get_alert_manager().send_blind_alert", "get_alert_manager",
                   "os.environ.get", "logger.warning", "logger.error", "descs.append", "rr.get"}
        calls = {ast.unparse(c.func) for c in ast.walk(fn) if isinstance(c, ast.Call)}
        extra = sorted(c for c in calls if c not in allowed)
        ok5 = (not trading_calls and len(trade_names) >= 5 and digest(nf.state) == digest(r_noop.state)
               and not extra and len(r_noop.pages) == 1)
        d5 = ("trading calls=%s names=%d digests real=%s noop=%s extra calls=%s"
              % (trading_calls, len(trade_names), digest(nf.state), digest(r_noop.state), extra))
    else:
        ok5, d5 = False, "missing _blind_reraise"
    check("B5 zero trading change: no order / broker / position / entry name is called in the 6-hour drive; the blind "
          "state digest is the same with the re-raise real and a no-op; _blind_reraise calls only reads and the alert",
          ok5, d5)

    # ── B6 ──────────────────────────────────────────────────────────────────
    dtp_v, dtp_note = None, "dtp absent"
    p = os.path.join(DTP, "alert_triage.py")
    if os.path.exists(p):
        try:
            t = ast.parse(open(p, encoding="utf-8").read())
            for n in t.body:
                if isinstance(n, ast.Assign) and any(getattr(x, "id", "") == "BLIND_LIVE_CRIT_S" for x in n.targets):
                    dtp_v = ast.literal_eval(n.value)
            dtp_note = "dtp=%s" % dtp_v if dtp_v is not None else "dtp without BLIND_LIVE_CRIT_S (not landed yet)"
        except Exception as e:                                  # noqa: BLE001
            dtp_note = "dtp unreadable (%s)" % type(e).__name__
    ok6 = (getattr(AR, "BLIND_LIVE_CRIT_S", None) == 120.0 and getattr(M, "BLIND_RERAISE_EVERY_S", None) == 900
           and (dtp_v is None or float(dtp_v) == 120.0))
    check("B6 the threshold is alert_route.BLIND_LIVE_CRIT_S = 120 s, the re-raise main.BLIND_RERAISE_EVERY_S = 900 s; "
          "control's alert_triage carries the same 120 s when present", ok6,
          "AR=%s M=%s %s" % (getattr(AR, "BLIND_LIVE_CRIT_S", None), getattr(M, "BLIND_RERAISE_EVERY_S", None),
                             dtp_note))
    print("        parity: %s" % dtp_note)

    # ── B7 ──────────────────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "main.py"), encoding="utf-8").read()
    cb = next((n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_check_blindness"),
              None)
    last = ast.unparse(cb.body[-1]) if cb else ""
    al = _Alert()
    rec = {"cause": "BARS_STALE", "timeframe": "1m", "fields": {"age_s": 183}}
    try:
        al.send_blind_alert("NFLX", rec, open_positions=[], paper=False, blind_for_s=45.0)
        al.send_blind_alert("NFLX", rec, open_positions=[], paper=False, blind_for_s=45.0, reraise=None)
        al.send_blind_alert("NFLX", rec, open_positions=[], paper=False, blind_for_s=960.0, reraise=2)
        t0, t1, t2 = (x[0] for x in al.sent)
        m0, m2 = al.sent[0][2], al.sent[2][2]
        strip = lambda s: s.rsplit(" | ", 1)[0]                                    # noqa: E731 (the ET stamp)
        ok7 = (last == "_blind_reraise(state)" and strip(t0) == strip(t1) and "STILL BLIND" not in t0
               and "STILL BLIND 16 min (re-raise 2) | " in t2 and "reraise" not in {k for k, v in m0.items()
                                                                                     if v is not None}
               and m2.get("reraise") == 2)
        d7 = "last=%r t2=%r" % (last, t2[:160])
    except TypeError as e:
        ok7, d7 = False, "send_blind_alert has no reraise (%s)" % e
    check("B7 wiring: _check_blindness ends with _blind_reraise(state); reraise=None is the old page; reraise=k says "
          "STILL BLIND N min (re-raise k), meta reraise k", ok7, d7)

    print(f"\n{'ALL PASS' if not FAILED else 'FAILED: ' + ', '.join(FAILED)}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
