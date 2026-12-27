#!/usr/bin/env python3
"""
tests/check_alert_direct.py  v5.3
v5.3  2026-12-27  OTV5 r229 (ROUTE.4; REC-20261129-8) — A11 RE-PINNED, NOT WEAKENED: alert_route v5.4 adds execution/
      order_guard's three red pages to CRITICAL_RE (dtp r629's alternatives, each anchored on "ORDER GUARD": "..
      FILLED after an error", ".. leftover working order(s) .. FILLED before the cancel", ".. restart could not clear
      its working orders"); the frozen dtp lists carry them (the dtp half of the
      same recommendation) and GUARD_PHRASES joins BOX_PHRASES as phrases dtp must hold in BOTH alert_triage and
      alert_router. Exact parity both ways is unchanged: A11 stays red against a live dtp source that lacks them.
v5.2  2026-12-21  OTV5 r214 (EXIT.21) — A4 / A5 RE-PINNED, NOT WEAKENED: r214's hard cap reads the book and the positions
      before every fresh close, so A4's "no positions read" (the 90 s watch reads no broker) becomes "exactly one positions
      read per close posted" (the cap's; the watch still adds none - A7 is unchanged). A5's fill-on-the-3rd-pass scenario
      ran a 4th pass on the BOOKED record (t=95), which r211 answered with a second sale (a short the fixture allowed);
      r214's cap posts nothing there, so A5's filled scenario ends with its fill (t = 0 / 30 / 60). Its assertions are
      unchanged (it never pages, its watch keys are cleared; the 100 s gap restarts the clock).
v5.1  2026-12-04  OTV5 r178 (MARK.2) — the LADDER is pinned for this check (execution/mark_order.PLAN_MODULE = {}): its Runaway / PARK records now post rapid mark orders by their plan files (PRICING = "mark"); the mechanics pinned here are the ladder plans' and every assertion is unchanged. The mark path: tests/check_mark_rapid.py.
v5.0  2026-12-01  OTV5 r171 (ROUTE.3) — new. EMERGENCIES REACH THE OPERATOR FROM THE BOX AND FROM CONTROL; THE BOX
      SAYS WHEN CONTROL STOPS ACKING. The operator, 2026-12-01: "The routine ones should come from you & the emergency
      ones should come to us both at the same so if anything happens to you (AWS problem, etc) I won't be left in the
      dark". Born red on r170 at A1, A3, A4, A8-A12 (the phrases, the ADP mode, the 90 s net and the heartbeat do not
      exist there); A2, A4b, A5-A7 are the "nothing else changes" halves and pass there by design.

Driven, not grepped (but A12): the real AlertManager with a fake Telegram sender, a temp capture.choice through
OT_CAPTURE_CHOICE_FILE (control's ack file sits beside it, aged by mtime as control's stream leaves it), the [alert]
records the pager logger emits, the real ExitEngine (live and paper) on the shared offline broker
(tests/broker_harness.py: no network, no credentials) with the clock pinned through the module's seam.

  A1  each cash-critical page as its producer writes it - order_guard._give_up_check's ORDER GUARD .. still
      unresolved after, main._x1_booking_failed's BOOKING FAILED AFTER A LIVE FILL, _intraday_adopt's UNRECORDED
      POSITION at the broker, exit_engine's lost-gone "no longer holds .. NO new close .. Check the broker" - goes
      DIRECT and is written via=direct crit=true with control HEALTHY (control dedups its copy)
  A2  the first "LIVE close NOT FILLED by deadline .. re-pricing and retrying" page is NOT critical: via=control
      (control holds it 40 s and folds it), the box does not send it
  A3  ADP: send_adopted_alert(paper=False) -> direct, crit, meta mode LIVE; paper=True -> routed, mode PAPER;
      paper=None -> the mode of config.PAPER_TRADING
  A4  the live engine: a close that never fills, retried at t=0/30/60 -> no 90 s page; at t=95 -> ONE "LIVE close
      STILL NOT FILLED after 90 s" page naming the ref, the close order ids, 1 of 1 contract(s), the mark and the
      first attempt, sent DIRECT and written via=direct crit=true; t=130 -> no second page; the first NOT FILLED page
      was routed via control
  A5  a close that fills on its 3rd pass (t=60) never pages and its watch keys are cleared; a close whose passes are
      CLOSE_WATCH_GAP_S apart restarts its clock (t=0, then t=100: no page)
  A6  paper: a paper engine whose close declines for 300 s never pages STILL NOT FILLED and never stamps the watch
  A7  ZERO BROKER-CALL CHANGE: the A4 scenario run with the watch real, with both hooks no-ops, and with both hooks
      raising -> the identical broker call sequence (method, order id, price, quantity) and identical FillResults
  A8  the heartbeat: control stale in RTH -> no page before 180 s, ONE direct "control not acking for N s - alerts
      now direct" at 180 s (written via=direct crit=true), nothing more during the outage; fresh again -> nothing
      for 60 s, then ONE "control acking again" (routed through control), then nothing
  A9  heartbeat edges: a flap (fresh 30 s, stale again) is the same outage (no second down, no up); outside RTH no
      page however stale; a stale file at the open counts from the first RTH tick (180 s after it, not at once); no
      ack file at all pages too; standalone never pages and start_control_watch() returns False
  A10 the heartbeat never raises: a raising send / rth / ack path returns None
  A11 PHRASE PARITY with control: every alternative of dtp alert_triage CRIT_RE and alert_router CRIT_RE (v1.2 /
      v0.5.0, frozen here; and read from control's source when present: OT_DTP_DIR, else ~/day_trader_pro and the
      ROUTE.3 build) is in the box's CRITICAL_RE word for word AND every box alternative is in dtp's (exact parity:
      dtp r592 v1.2 / v0.5.0 hold alert_route v5.2's three box phrases, each in BOTH alert_triage and
      alert_router; red if dtp lacks any); CRITICAL_CODES equal; the ADP paper rule answers as dtp paper_box() on
      every record shape
  A12 main.py starts the heartbeat right after the startup alert, and passes paper= at both adoption sites
"""
import ast
import json
import logging
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# r178 (MARK.2): this check pins the LADDER-plan mechanics; Runaway / PARK now post rapid mark orders by their plan files
# (tests/check_mark_rapid.py). An empty PLAN_MODULE prices every strategy by the ladder, as before r178.
import execution.mark_order as _MO178
_MO178.PLAN_MODULE = {}
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TMP = tempfile.mkdtemp(prefix="check_alert_direct-")
CHOICE = os.path.join(_TMP, "capture.choice")
ACK = os.path.join(_TMP, "control_ack")
os.environ["OT_CAPTURE_CHOICE_FILE"] = CHOICE
os.environ["OT_LOG_FILE"] = os.path.join(_TMP, "bot.log")
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
import config                                                         # noqa: E402
config.LOG_FILE = os.path.join(_TMP, "bot.log")
config.LIVE_FILL_POLL_SECONDS = 0.0
config.LIVE_FILL_DEADLINE_SECONDS = 0.0

FAILED, RAN = [], []
SYM = "QQQ   261201C00500000"

# dtp alert_triage v1.2 and alert_router v0.5.0 CRIT_RE + CRIT_CODES, frozen 2026-12-02 from dtp r592 c1855cb (landed
# 2026-12-01): r589's phrases plus the box's own three (BOX_PHRASES), so parity is exact in both directions
DTP_TRIAGE_CRIT = (r"EMERGENCY|CATASTROPHIC|HALT|KILL[ _-]?SWITCH|RECONCILE MISMATCH|could not be cancelled|"
                   r"LONE SHORT|GO TO TASTYTRADE NOW|"
                   r"BOOKING FAILED AFTER A LIVE FILL|ORDER GUARD\b[^\n]*\bstill unresolved after|"
                   r"UNRECORDED POSITION at the broker|"
                   r"no longer holds\b[^\n]*\bNO new close|STILL NOT FILLED after|control not acking|"
                   r"ORDER GUARD\b[^\n]*\bFILLED after an error|"
                   r"ORDER GUARD\b[^\n]*\bleftover working order\(s\)[^\n]*\bFILLED before the cancel|"
                   r"ORDER GUARD\b[^\n]*\brestart could not clear its working orders")
DTP_ROUTER_CRIT = (r"EMERGENCY|CATASTROPHIC|HALT|KILL[ _-]?SWITCH|DISK|RECONCILE MISMATCH|could not be cancelled|"
                   r"LONE SHORT|GO TO TASTYTRADE NOW|"
                   r"BOOKING FAILED AFTER A LIVE FILL|ORDER GUARD\b[^\n]*\bstill unresolved after|"
                   r"UNRECORDED POSITION at the broker|"
                   r"no longer holds\b[^\n]*\bNO new close|STILL NOT FILLED after|control not acking|"
                   r"ORDER GUARD\b[^\n]*\bFILLED after an error|"
                   r"ORDER GUARD\b[^\n]*\bleftover working order\(s\)[^\n]*\bFILLED before the cancel|"
                   r"ORDER GUARD\b[^\n]*\brestart could not clear its working orders")
DTP_CODES = {"HCF", "EXR", "SLC", "RCU"}
# alert_route v5.2's own three (ROUTE.3): dtp r592 must hold each in BOTH alert_triage and alert_router
BOX_PHRASES = {r"no longer holds\b[^\n]*\bNO new close", r"STILL NOT FILLED after", r"control not acking"}
# v5.3 (r229, ROUTE.4): order_guard's three red pages - dtp must hold each in BOTH alert_triage and alert_router too
GUARD_PHRASES = {r"ORDER GUARD\b[^\n]*\bFILLED after an error",
                 r"ORDER GUARD\b[^\n]*\bleftover working order\(s\)[^\n]*\bFILLED before the cancel",
                 r"ORDER GUARD\b[^\n]*\brestart could not clear its working orders"}
BOX_PHRASES = BOX_PHRASES | GUARD_PHRASES


def check(name, ok, detail=""):
    RAN.append(name)
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + detail) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.recs = []

    def emit(self, record):
        try:
            self.recs.append((record.name, record.getMessage()))
        except Exception:                                   # noqa: BLE001
            pass

    def alerts(self):
        return [json.loads(m[len("[alert] "):]) for n, m in self.recs
                if n == "notifications.pager" and m.startswith("[alert] ")]


class _TG:
    def __init__(self):
        self.sent = []

    def send(self, msg):
        self.sent.append(msg)
        return True


CAP = _Cap()
logging.getLogger().addHandler(CAP)
logging.getLogger().setLevel(logging.INFO)


def _choose(text):
    with open(CHOICE, "w") as fh:
        fh.write(text + "\n")
    import notifications.pager as pg
    pg._state["managed"] = None


def _ack(at=None):
    """Control's ack file, its mtime = `at` (epoch; default now)."""
    with open(ACK + ".tmp", "w") as fh:
        fh.write("HB %.3f\n" % time.time())
    os.replace(ACK + ".tmp", ACK)
    t = time.time() if at is None else at
    os.utime(ACK, (t, t))


def _no_ack():
    if os.path.exists(ACK):
        os.unlink(ACK)


def _mgr():
    import notifications.alert_manager as am
    m = am.AlertManager.__new__(am.AlertManager)
    m._tg, m._enabled = _TG(), True
    am._alert_manager = m                                   # get_alert_manager() returns this one
    return m


def _src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _alts(pattern):
    return [a for a in pattern.split("|") if a]


def _crit_of(path, name="CRIT_RE"):
    """The pattern string of `name = re.compile(<str>, ...)` in a python source, by ast (never imported)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value.args[0])
    return None


def _set_of(path, name):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return set(ast.literal_eval(node.value))
    return None


def _fn_of(path, fname):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == fname:
            ns = {}
            exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), ns)   # noqa: S102
            return ns[fname]
    return None


# ── A1-A3 ────────────────────────────────────────────────────────────────────────────────────────────────────────
def criticals():
    import notifications.alert_route as ar
    ar._ensure_watch = lambda: None
    _choose("managed")
    _ack()
    bad = []

    def one(label, fn):
        CAP.recs.clear()
        m = _mgr()
        try:
            fn(m)
        except Exception as e:                              # noqa: BLE001
            bad.append("%s raised %s: %s" % (label, type(e).__name__, e))
            return
        al = CAP.alerts()
        if not (len(m._tg.sent) == 1 and len(al) == 1 and al[0]["via"] == "direct" and al[0]["crit"] is True):
            bad.append("%s: sent=%d alerts=%r" % (label, len(m._tg.sent), al))

    def guard(m):
        import execution.order_guard as og
        og._give_up_check("k", {"what": "PARK entry", "order_id": "O77", "symbols": [SYM], "ts": 0.0}, "unread")

    def x1(m):
        import main as MN
        MN._X1["halt"].clear()
        MN._x1_booking_failed("PARK", RuntimeError("db locked"))

    one("ORDER GUARD give-up", guard)
    one("BOOKING FAILED (x1)", x1)
    ms = _src("main.py")
    um = re.search(r'_send\(f"⚠️ \{instrument\} (UNRECORDED POSITION at the broker: )"', ms)
    one("UNRECORDED POSITION", lambda m: m._send("⚠️ QQQ " + (um.group(1) if um else "?") + SYM +
                                                 ". Working order(s) O9 touch it - NOT adopted. 11:02 ET"))
    es = _src("execution/exit_engine.py")
    lg = re.search(r'f"no longer holds \{remaining\} of \{\', \'\.join\(short\)\} — NO new close \(it could "\s*'
                   r'f"open a short\); the reconcile settles the row\. Check the broker\."', es)
    one("lost-gone close", lambda m: m._send("\U0001F6A8 LIVE close abcd1234: reply lost, no close order in the book, "
                                             "and the broker no longer holds 1 of %s — NO new close (it could open a "
                                             "short); the reconcile settles the row. Check the broker." % SYM))
    check("A1 the cash-critical pages (ORDER GUARD give-up, BOOKING FAILED AFTER A LIVE FILL, UNRECORDED POSITION, the "
          "lost-gone close) go DIRECT and are written via=direct crit=true with control healthy",
          not bad and um is not None and lg is not None,
          "; ".join(bad) + " unrecorded_src=%r lostgone_src=%r" % (um is not None, lg is not None))

    CAP.recs.clear()
    m = _mgr()
    m._send("\U0001F6A8 LIVE close NOT FILLED by deadline abcd1234 (order O1 ended Cancelled, zero fills) — position "
            "stays OPEN; re-pricing and retrying")
    al = CAP.alerts()
    check("A2 the first NOT FILLED .. retrying page is routed via control (the box does not send it)",
          m._tg.sent == [] and len(al) == 1 and al[0]["via"] == "control" and al[0]["crit"] is False,
          "sent=%r alerts=%r" % (m._tg.sent, al))
    ar._pending.clear()

    res = {}
    for label, paper in (("live", False), ("paper", True), ("config", None)):
        CAP.recs.clear()
        m = _mgr()
        m.send_adopted_alert("QQQ", "CALL 500", 1, 1.10, paper=paper)
        al = CAP.alerts()
        res[label] = (len(m._tg.sent), al[0].get("via") if al else None, al[0].get("crit") if al else None,
                      al[0].get("mode") if al else None)
    want_cfg = "PAPER" if config.PAPER_TRADING else "LIVE"
    check("A3 ADP: a LIVE adoption is direct + crit (mode LIVE); a PAPER one is routed (mode PAPER); paper=None reads "
          "config.PAPER_TRADING",
          res["live"] == (1, "direct", True, "LIVE") and res["paper"] == (0, "control", False, "PAPER")
          and res["config"][3] == want_cfg and (res["config"][1] == "direct") == (want_cfg == "LIVE"), repr(res))
    ar._pending.clear()


# ── A4-A7: the 90 s net ──────────────────────────────────────────────────────────────────────────────────────────
import database.trade_logger as TL                                    # noqa: E402
import execution.exit_engine as EE                                    # noqa: E402
from broker_harness import MisbehavingBroker, bind                    # noqa: E402

TLOG = TL.TradeLogger(os.path.join(_TMP, "t.db"), paper_trading=False)
TL._trade_logger = TLOG
_N = [0]
T0 = datetime(2026, 12, 1, 16, 0, 0, tzinfo=timezone.utc)             # 11:00 ET, no end-of-day path
_T = [T0.timestamp()]


def _pin():
    from utils.time_utils import ET
    EE.now_utc = lambda: datetime.fromtimestamp(_T[0], timezone.utc)
    EE.now_et = lambda: datetime.fromtimestamp(_T[0], ET)


def _row():
    _N[0] += 1
    tid = "ad%06d-0000-0000" % _N[0]
    TLOG.log_entry(TL.make_record(trade_id=tid, symbol="QQQ", strategy="RunawayContinuation", setup_type="RUNAWAY",
                                  option_side="call", contracts=1, entry_premium=1.00, total_cost=100.0,
                                  max_loss=100.0, stop_premium=0.0, option_symbol=SYM, expiry="2099-01-01"))
    with TLOG._db() as conn:
        row = conn.execute("SELECT * FROM trades WHERE trade_id=?", (tid,)).fetchone()
    return TL.make_record(**dict(row))


class _LogBroker(MisbehavingBroker):
    """Every broker call, in order: (method, order id / -, price, quantity)."""

    def __init__(self):
        super().__init__()
        self.calls = []

    async def place_order(self, session, order, dry_run=False):
        legs = getattr(order, "legs", None) or []
        self.calls.append(("place", str(getattr(order, "price", None)),
                           tuple(str(getattr(lg, "quantity", "")) for lg in legs)))
        return await super().place_order(session, order, dry_run)

    async def get_order(self, session, oid):
        self.calls.append(("get_order", str(oid)))
        return await super().get_order(session, oid)

    async def get_live_orders(self, session):
        self.calls.append(("get_live_orders",))
        return await super().get_live_orders(session)

    async def delete_order(self, session, oid):
        self.calls.append(("delete_order", str(oid)))
        return await super().delete_order(session, oid)

    async def get_positions(self, session, **kw):
        self.calls.append(("get_positions",))
        return await super().get_positions(session, **kw)


def _fr(r):
    return (bool(r.confirmed), r.fill_price, r.order_id, bool(getattr(r, "partial", False)), r.detail)


def _scenario(times, mode="real", fill_at=None):
    """One live close, passes at t (s after T0). -> (results, broker calls, record, pages(kind, text))."""
    b = _LogBroker()
    b.hold(SYM, +1, 1.00)
    rec = _row()
    e = EE.ExitEngine(paper_trading=False)
    pages = []
    real_once = e._alert_live_exit_once

    def _once(tid, kind, msg):
        pages.append((kind, msg))
        return real_once(tid, kind, msg)
    e._alert_live_exit_once = _once
    if mode == "noop":
        e._close_watch_begin = lambda record: None
        e._close_watch_end = lambda record, result, reason, mark: None
    elif mode == "raise":
        def _boom(*a, **k):
            raise RuntimeError("hook boom")
        e._close_watch_begin = _boom
        e._close_watch_end = _boom
    out = []
    with bind(b, EE):
        for i, t in enumerate(times):
            _T[0] = T0.timestamp() + t
            if fill_at is not None and i == fill_at:
                b.fill_on_accept = 1.20
            try:
                out.append(_fr(e.place_exit_order(rec, "target_hit pnl=+20%", 1.20)))
            except Exception as ex:                         # noqa: BLE001
                out.append(("raised", type(ex).__name__))
    return out, b.calls, rec, pages


def net():
    import notifications.alert_route as ar
    _pin()
    _choose("managed")
    _ack()
    CAP.recs.clear()
    m = _mgr()
    res, calls, rec, pages = _scenario([0, 30, 60, 95, 130])
    still = [p for p in pages if p[0] == "still-unfilled"]
    al = CAP.alerts()
    al_still = [a for a in al if "STILL NOT FILLED after" in a["text"]]
    al_first = [a for a in al if "NOT FILLED by deadline" in a["text"]]
    sent_still = [s for s in m._tg.sent if "STILL NOT FILLED after" in s]
    txt = still[0][1] if still else ""
    tid8 = rec["trade_id"][:8]
    oids = re.findall(r"\bO\d+\b", txt)
    when_ok = "first attempt 11:00:00 ET" in txt
    pages_before_95 = [p for p in pages[:] if p[0] == "still-unfilled"]
    ok4 = (len(still) == 1 and len(al_still) == 1 and al_still[0]["via"] == "direct" and al_still[0]["crit"] is True
           and len(sent_still) == 1 and tid8 in txt and "1 of 1 contract(s) still OPEN" in txt and len(oids) >= 3
           and "mark 1.20" in txt and when_ok and txt.startswith("LIVE close STILL NOT FILLED after 90 s")
           and len(al_first) == 1 and al_first[0]["via"] == "control"
           and all(not r[0] for r in res)
           and calls.count(("get_positions",)) == len([c for c in calls if c[0] == "place"]))
    check("A4 live close never filling: no page at t=0/30/60, ONE STILL NOT FILLED at t=95 (ref, order ids, 1 of 1, mark, "
          "first attempt) sent DIRECT + via=direct crit; none at t=130; the first NOT FILLED page routed via control",
          ok4, "still=%r al_still=%r first=%r sent=%d res=%r" % (still, al_still, al_first, len(sent_still), res))
    # the page came at the 4th pass exactly
    _r2, _c2, _rec2, p2 = _scenario([0, 30, 60, 89])
    check("A4b no page at t=89 (under 90 s)", not [p for p in p2 if p[0] == "still-unfilled"], repr(p2))
    ar._pending.clear()

    resf, _cf, recf, pf = _scenario([0, 30, 60], fill_at=2)
    filled_ok = (resf[2][0] is True and not [p for p in pf if p[0] == "still-unfilled"]
                 and "_close_watch_first" not in recf and "_close_watch_last" not in recf)
    _rg, _cg, _recg, pg_ = _scenario([0, 100])
    gap_ok = not [p for p in pg_ if p[0] == "still-unfilled"]
    check("A5 a close filling on its 3rd pass never pages and its watch keys are cleared; passes 100 s apart (> "
          "CLOSE_WATCH_GAP_S) restart the clock", filled_ok and gap_ok,
          "resf=%r pf=%r keys=%r gap_pages=%r" % (resf, pf, [k for k in recf if "close_watch" in k], pg_))
    ar._pending.clear()

    rec_p = _row()
    ep = EE.ExitEngine(paper_trading=True)
    pp = []
    ep._alert_live_exit_once = lambda tid, kind, msg: pp.append(kind)
    for t in (0, 60, 120, 200, 300):
        _T[0] = T0.timestamp() + t
        ep.place_exit_order(rec_p, "target_hit pnl=+20%", None)      # no mark: paper declines every pass
    check("A6 paper: a close declining for 300 s never pages STILL NOT FILLED and never stamps the watch",
          "still-unfilled" not in pp and not [k for k in rec_p if "close_watch" in k], "pages=%r" % pp)

    times = [0, 30, 60, 95, 130]
    r_real, c_real, _, _ = _scenario(times, "real")
    r_noop, c_noop, _, _ = _scenario(times, "noop")
    r_rais, c_rais, _, _ = _scenario(times, "raise")
    # order ids differ by broker instance only through its own counter, which restarts per instance: identical
    check("A7 zero broker-call change: watch real / no-op hooks / raising hooks -> the same broker calls and FillResults",
          c_real == c_noop and r_real == r_noop and c_rais == c_real and len(c_real) > 0
          and any(c[0] == "place" for c in c_real),
          "real=%r\nnoop=%r\nraise=%r\nres=%r/%r/%r" % (c_real, c_noop, c_rais, r_real, r_noop, r_rais))
    ar._pending.clear()


# ── A8-A10: the heartbeat ────────────────────────────────────────────────────────────────────────────────────────
def _reset_ctl(ar):
    ar._ctl.update({"rth_since": None, "paged": False, "up_since": None})


def heartbeat():
    import notifications.alert_route as ar
    _choose("managed")
    now0 = time.time() - 590          # route() judges control by the real clock: the t=561 ack is then ~29 s old
    _reset_ctl(ar)
    # control went quiet 5 s before t=0 (its last ack); real _send through route
    CAP.recs.clear()
    m = _mgr()
    _ack(at=now0 - 5)
    yes = lambda now: True                                   # noqa: E731
    seq = {}
    for t in (0, 60, 170, 174):
        seq[t] = ar.control_watch_tick(now=now0 + t, rth=yes)
    seq[176] = ar.control_watch_tick(now=now0 + 176, rth=yes)          # ack age 181 s, rth for 176 s -> 176 < 180
    seq[181] = ar.control_watch_tick(now=now0 + 181, rth=yes)
    seq[400] = ar.control_watch_tick(now=now0 + 400, rth=yes)
    down_sent = [s for s in m._tg.sent if "control not acking for" in s]
    al_down = [a for a in CAP.alerts() if "control not acking for" in a["text"]]
    # back: fresh file
    _ack(at=now0 + 500)
    seq[500] = ar.control_watch_tick(now=now0 + 500, rth=yes)
    _ack(at=now0 + 550)
    seq[550] = ar.control_watch_tick(now=now0 + 550, rth=yes)
    _ack(at=now0 + 561)
    seq[561] = ar.control_watch_tick(now=now0 + 561, rth=yes)
    _ack(at=now0 + 600)
    seq[600] = ar.control_watch_tick(now=now0 + 600, rth=yes)
    up_al = [a for a in CAP.alerts() if "control acking again" in a["text"]]
    want = {0: None, 60: None, 170: None, 174: None, 176: None, 181: "down", 400: None, 500: None, 550: None,
            561: "up", 600: None}
    check("A8 heartbeat: nothing before 180 s of RTH, ONE direct 'control not acking for N s - alerts now direct' "
          "(via=direct crit), nothing more; back: nothing for 60 s, then ONE 'control acking again' routed via control",
          seq == want and len(down_sent) == 1 and len(al_down) == 1 and al_down[0]["via"] == "direct"
          and al_down[0]["crit"] is True and "for 186 s" in down_sent[0] and len(up_al) == 1
          and up_al[0]["via"] == "control" and not [s for s in m._tg.sent if "acking again" in s],
          "seq=%r down=%r al_down=%r up=%r" % (seq, down_sent, al_down, up_al))
    ar._pending.clear()

    bad = []
    sent = []
    snd = lambda text: sent.append(text)                     # noqa: E731
    # a flap: paged, fresh 30 s, stale again -> same outage
    _reset_ctl(ar)
    _ack(at=now0 - 300)
    a = ar.control_watch_tick(now=now0, rth=yes)
    b_ = ar.control_watch_tick(now=now0 + 181, rth=yes)
    _ack(at=now0 + 200)
    c = ar.control_watch_tick(now=now0 + 200, rth=yes)
    _ack(at=now0 + 230)
    d = ar.control_watch_tick(now=now0 + 230, rth=yes)
    e = ar.control_watch_tick(now=now0 + 330, rth=yes)                 # ack 100 s old: stale again
    f = ar.control_watch_tick(now=now0 + 900, rth=yes)
    if not ((a, b_, c, d, e, f) == (None, "down", None, None, None, None)):
        bad.append("flap %r" % ((a, b_, c, d, e, f),))
    # outside RTH: never
    _reset_ctl(ar)
    _ack(at=now0 - 5000)
    outs = [ar.control_watch_tick(now=now0 + t, send=snd, rth=lambda n: False) for t in (0, 200, 4000)]
    if any(outs):
        bad.append("outside rth %r" % outs)
    # stale since before the open: counts from the first RTH tick
    _reset_ctl(ar)
    _ack(at=now0 - 3600)
    opened = lambda n: n >= now0 + 100                       # noqa: E731
    o = [ar.control_watch_tick(now=now0 + t, send=snd, rth=opened) for t in (0, 100, 200, 279, 281)]
    if o != [None, None, None, None, "down"]:
        bad.append("pre-open %r" % o)
    # no ack file at all
    _reset_ctl(ar)
    _no_ack()
    n = [ar.control_watch_tick(now=now0 + t, send=snd, rth=yes) for t in (0, 179, 181)]
    if n != [None, None, "down"] or "no ack file" not in sent[-1]:
        bad.append("no file %r %r" % (n, sent[-1:]))
    # standalone
    _choose("standalone")
    _reset_ctl(ar)
    st = [ar.control_watch_tick(now=now0 + t, send=snd, rth=yes) for t in (0, 500)]
    started = ar.start_control_watch()
    if any(st) or started is not False:
        bad.append("standalone %r started=%r" % (st, started))
    _choose("managed")
    check("A9 heartbeat edges: a flap is one outage; outside RTH never; a pre-open stale file counts from the first RTH "
          "tick; no ack file pages; standalone never pages and the thread does not start", not bad, "; ".join(bad))

    bad = []
    _reset_ctl(ar)
    _ack(at=now0 - 500)
    try:
        r1 = ar.control_watch_tick(now=now0 + 200, send=lambda t: (_ for _ in ()).throw(RuntimeError("tg")), rth=yes)
        r1 = ar.control_watch_tick(now=now0 + 400, send=lambda t: (_ for _ in ()).throw(RuntimeError("tg")), rth=yes)
        _reset_ctl(ar)
        r2 = ar.control_watch_tick(now=now0, send=snd, rth=lambda n: (_ for _ in ()).throw(ValueError("cal")))
        real_path = ar.ack_path
        ar.ack_path = lambda: (_ for _ in ()).throw(PermissionError("no"))
        r3 = ar.control_watch_tick(now=now0, send=snd, rth=yes)
        ar.ack_path = real_path
        if r1 is not None or r2 is not None or r3 is not None:
            bad.append("returns %r %r %r" % (r1, r2, r3))
    except Exception as ex:                                 # noqa: BLE001
        bad.append("raised %s" % type(ex).__name__)
    _reset_ctl(ar)
    check("A10 the heartbeat never raises (raising send / rth / ack path -> None)", not bad, "; ".join(bad))


# ── A11-A12 ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _dtp_files():
    cands = []
    d = os.environ.get("OT_DTP_DIR")
    for base in ([d] if d else []) + [os.path.expanduser("~/day_trader_pro"),
                                      os.path.expanduser("~/otv5_builds/dtp_alert_triage2/w")]:
        t, r = os.path.join(base, "alert_triage.py"), os.path.join(base, "alert_router.py")
        if os.path.isfile(t) and os.path.isfile(r):
            cands.append((base, t, r))
    return cands


def parity():
    import notifications.alert_route as ar
    box = _alts(ar.CRITICAL_RE.pattern)
    bad = []
    sources = [("frozen", DTP_TRIAGE_CRIT, DTP_ROUTER_CRIT, DTP_CODES, None)]
    for base, t, r in _dtp_files():
        try:
            sources.append((base, _crit_of(t), _crit_of(r), _set_of(t, "CRIT_CODES"), _fn_of(t, "paper_box")))
        except Exception as e:                              # noqa: BLE001
            bad.append("%s unreadable: %s" % (base, type(e).__name__))
    for label, tri, rou, codes, pbox in sources:
        dtp = set(_alts(tri or "")) | set(_alts(rou or ""))
        missing = sorted(dtp - set(box))
        extra = sorted(set(box) - dtp)
        if not tri or not rou or missing:
            bad.append("%s: box lacks %r" % (label, missing))
        if extra:                                           # exact parity: every box phrase is critical on control too
            bad.append("%s: dtp lacks box phrase(s) %r" % (label, extra))
        for nm, lst in (("alert_triage", tri), ("alert_router", rou)):
            gone = sorted(BOX_PHRASES - set(_alts(lst or "")))
            if gone:
                bad.append("%s: %s lacks box phrase(s) %r" % (label, nm, gone))
        if not BOX_PHRASES <= set(box):
            bad.append("%s: box lacks its own phrase(s) %r" % (label, sorted(BOX_PHRASES - set(box))))
        if codes != set(ar.CRITICAL_CODES):
            bad.append("%s: codes %r != %r" % (label, codes, set(ar.CRITICAL_CODES)))
        if pbox is not None:
            for meta in ({}, {"mode": "PAPER"}, {"mode": "paper "}, {"mode": "LIVE"}, {"mode": ""}, {"paper": True},
                         {"paper": False}, {"mode": "LIVE", "paper": True}, {"mode": None, "paper": True},
                         {"paper": "yes"}, {"mode": 1}):
                if bool(pbox(dict(meta))) != bool(ar._paper_meta(meta)):
                    bad.append("%s: paper rule differs on %r" % (label, meta))
    # every phrase matches the producer's words (the box's pattern, as a whole)
    for text in ("BOOKING FAILED AFTER A LIVE FILL (PARK)", "ORDER GUARD [QQQ] — x: order O1 on Y still unresolved "
                 "after 120 s (z)", "UNRECORDED POSITION at the broker: Q", "the broker no longer holds 1 of Q — NO new "
                 "close (it could", "LIVE close STILL NOT FILLED after 90 s ab", "QQQ: control not acking for 190 s"):
        if not ar.is_critical("MSG", text):
            bad.append("not critical: %r" % text)
    check("A11 phrase parity with control: every dtp alert_triage / alert_router critical alternative is in the box's "
          "CRITICAL_RE word for word and every box phrase is in dtp's (exact parity; the three ROUTE.3 phrases "
          "in both dtp lists; frozen + %d live source(s)); codes equal; the "
          "ADP paper rule = dtp paper_box()" % (len(sources) - 1), not bad, "; ".join(bad))


def wiring():
    ms = _src("main.py")
    i = ms.find("get_alert_manager().send_startup_alert(")
    j = ms.find("start_control_watch()", i)
    k = ms.find("def _handle_shutdown", i)
    adopt = len(re.findall(r'paper\s*=\s*bool\(getattr\(state, "paper_trading", True\)\)', ms))
    check("A12 main.py starts the heartbeat right after the startup alert; both adoption sites pass paper=",
          i > 0 and i < j < k and adopt == 2, "i=%d j=%d k=%d adopt=%d" % (i, j, k, adopt))


def main():
    for fn in (criticals, net, heartbeat, parity, wiring):
        try:
            fn()
        except Exception as e:                              # noqa: BLE001
            import traceback
            traceback.print_exc()
            check("%s ran" % fn.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("\n%d/%d GREEN" % (len(RAN) - len(FAILED), len(RAN)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
