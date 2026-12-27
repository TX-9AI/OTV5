#!/usr/bin/env python3
"""
tests/check_after_bell_close.py  v5.0
v5.0  2026-12-27  OTV5 r230 (ERC.3 + WDOG.4; REC-20261128-12 F3 + F0) — new. A LIVE POSITION STILL OPEN AT THE BELL KEEPS
      BEING CLOSED UNTIL 16:15 ON AN INDEX / ETF BOX (the bot and the watchdog), AND A HUNG LIVE BOT WITH A CASH POSITION
      PAGES IN RTH INSTEAD OF WAITING FOR 15:50.

Drives the REAL utils.time_utils.after_bell_close_open, the REAL main._after_bell_close_pass (handle_hard_close and
the position manager replaced by recorders) and the REAL tools/emergency_watchdog.run_once / emergency_close against
a recording fake world (the clock, service, heartbeat, positions, pager, stop, cancel, flatten). Nothing reaches
systemd, Telegram, the broker or a live store.

  A1  after_bell_close_open: QQQ / SPX on a full day True from 16:00:00 to 16:14:59, False at 15:59:59 and 16:15:00;
      a single stock (TSLA, NVDA) never; a holiday and a weekend never; a 13:00 half day (2026-11-27) 13:00-13:14:59
      True, 13:15 and 16:05 False; an unreadable instrument False; never raises
  A2  main._after_bell_close_pass: a LIVE QQQ box holding a position at 16:03 runs handle_hard_close and returns True,
      one WARNING per ET day however many ticks; paper, flat, TSLA, 16:15 and 09:00 return False without a close; a
      raising handle_hard_close returns False (logged), never raises
  A3  WIRING (AST): the first statement of main_loop's `if not is_rth():` branch is
      `if _after_bell_close_pass(state, pos_mgr):` whose body sleeps POLL_INTERVAL_SECONDS and continues
  A4  watchdog F0: a LIVE bot alive but stuck (service active, heartbeat 900 s) at 10:00 with a cash position: minute 1
      "watching", minute 2 ONE "LIVE BOT STUCK" page naming the position (no stop, no close), nothing more to 15:49;
      healthy again clears the episode; stuck again pages once more
  A5  watchdog F0 negatives: paper stuck, a LIVE service that is down (failed), a LIVE stuck box that is flat, a single
      unhealthy minute, and a LIVE box inside its boot grace -> no page before 15:50
  A6  watchdog F3: a LIVE QQQ bot stuck from 16:00 is closed at 16:01 and keeps flattening past 16:00 until flat
      (before 16:15), ONE page; the same on LIVE TSLA or on a paper QQQ box: no close after 16:00 (as before)
  A7  every emergency close loop ends within LOOP_MAX_S (< the unit's TimeoutStartSec 1200 s) and sends its one page:
      a LIVE QQQ position never flat from 15:50 -> the loop stops by 15:50 + 1080 s with ONE page saying STILL OPEN
  A8  ONE EPISODE: a LIVE QQQ bot stuck with a position from 09:30, minute by minute to 16:04 -> exactly 2 pages (the
      RTH stuck page, then the 15:50 emergency close page) and 1 stop
Born red on r229 (ROUTE.4): A1-A3 (no after_bell_close_open / _after_bell_close_pass), A4 (silent before 15:50), A6
(the close ends at 16:00), A8 (1 page); A5 and A7 are controls (green on both: no page / the loop ends at 16:00).
Run:  python3 tests/check_after_bell_close.py
"""
import ast
import datetime as dt
import logging
import os
import sys
import tempfile
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["OT_INSTRUMENT"] = "QQQ"
_TMP = tempfile.mkdtemp(prefix="check_after_bell_close_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))

ET = ZoneInfo("America/New_York")
FAILED = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


def et(y, mo, d, h, mi, s=0):
    return dt.datetime(y, mo, d, h, mi, s, tzinfo=ET)


print("check_after_bell_close — r230 (ERC.3 + WDOG.4)")

# ── A1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
try:
    import utils.time_utils as TU
    f = TU.after_bell_close_open
    full = dt.date(2026, 12, 28)                               # a Monday, a full session
    cases = [("QQQ", et(2026, 12, 28, 16, 0, 0), True), ("QQQ", et(2026, 12, 28, 16, 14, 59), True),
             ("SPX", et(2026, 12, 28, 16, 7), True), ("QQQ", et(2026, 12, 28, 15, 59, 59), False),
             ("QQQ", et(2026, 12, 28, 16, 15, 0), False), ("SPX", et(2026, 12, 28, 16, 30), False),
             ("TSLA", et(2026, 12, 28, 16, 5), False), ("NVDA", et(2026, 12, 28, 16, 0), False),
             ("QQQ", et(2026, 12, 25, 16, 5), False), ("QQQ", et(2026, 12, 26, 16, 5), False),
             ("QQQ", et(2026, 11, 27, 13, 0), True), ("QQQ", et(2026, 11, 27, 13, 14, 59), True),
             ("QQQ", et(2026, 11, 27, 13, 15), False), ("QQQ", et(2026, 11, 27, 16, 5), False),
             ("qqq", et(2026, 12, 28, 16, 1), True), (None, et(2026, 12, 28, 16, 1), False),
             ("$SPX", et(2026, 12, 28, 16, 1), True)]
    bad = [(i, t.strftime("%m-%d %H:%M:%S"), f(i, t), w) for i, t, w in cases if f(i, t) is not w]
    try:
        r = f("QQQ", "not a datetime")
        if r is not False:
            bad.append(("garbage now", r))
    except Exception as exc:                                   # noqa: BLE001
        bad.append(("raised", type(exc).__name__))
    check("A1 after_bell_close_open: index / ETF bell..16:15 (13:00..13:15 on a half day); single stocks, holidays, "
          "weekends never; never raises", not bad, bad)
except Exception as exc:                                       # noqa: BLE001
    check("A1 after_bell_close_open", False, "%s: %s" % (type(exc).__name__, exc))

# ── A2 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
import config                                                  # noqa: E402
config.LOG_FILE = os.environ["OT_LOG_FILE"]
import main as M                                               # noqa: E402


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, r):
        self.lines.append((r.levelname, r.getMessage()))


class _PM:
    def __init__(self, n=1):
        self.n = n

    def has_open_position(self):
        return self.n > 0

    def get_open_records(self):
        return [{"trade_id": "abcd1234"}] * self.n


try:
    calls = []
    real_hc = M.handle_hard_close
    M.handle_hard_close = lambda st: calls.append("hc")
    cap = _Cap()
    M.logger.addHandler(cap)
    live, paper = SimpleNamespace(paper_trading=False), SimpleNamespace(paper_trading=True)
    bad = []
    M._AFTER_BELL["said"] = None
    rs = [M._after_bell_close_pass(live, _PM(1), now=et(2026, 12, 28, 16, 3, k)) for k in range(0, 50, 15)]
    if rs != [True] * 4 or calls != ["hc"] * 4:
        bad.append("live QQQ 16:03: %r %r" % (rs, calls))
    warns = [m for lv, m in cap.lines if lv == "WARNING" and "AFTER THE BELL" in m]
    if len(warns) != 1:
        bad.append("warnings %d" % len(warns))
    calls.clear()
    neg = [M._after_bell_close_pass(paper, _PM(1), now=et(2026, 12, 28, 16, 3)),
           M._after_bell_close_pass(live, _PM(0), now=et(2026, 12, 28, 16, 3)),
           M._after_bell_close_pass(live, _PM(1), now=et(2026, 12, 28, 16, 15)),
           M._after_bell_close_pass(live, _PM(1), now=et(2026, 12, 28, 9, 0))]
    os.environ["OT_INSTRUMENT"] = "TSLA"
    neg.append(M._after_bell_close_pass(live, _PM(1), now=et(2026, 12, 28, 16, 3)))
    os.environ["OT_INSTRUMENT"] = "QQQ"
    if any(neg) or calls:
        bad.append("negatives %r %r" % (neg, calls))
    M.handle_hard_close = lambda st: (_ for _ in ()).throw(RuntimeError("boom"))
    try:
        r = M._after_bell_close_pass(live, _PM(1), now=et(2026, 12, 28, 16, 4))
        if r is not False:
            bad.append("raising close returned %r" % r)
    except Exception as exc:                                   # noqa: BLE001
        bad.append("raised %s" % type(exc).__name__)
    M.handle_hard_close = real_hc
    M.logger.removeHandler(cap)
    check("A2 _after_bell_close_pass: LIVE QQQ with a position at 16:03 closes every tick, one WARNING a day; paper, "
          "flat, TSLA, 16:15, 09:00 do nothing; a raising close returns False", not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("A2 _after_bell_close_pass", False, "%s: %s" % (type(exc).__name__, exc))

# ── A3 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
try:
    tree = ast.parse(open(os.path.join(ROOT, "main.py")).read())
    ml = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "main_loop")
    branch = next(n for n in ast.walk(ml) if isinstance(n, ast.If) and isinstance(n.test, ast.UnaryOp)
                  and isinstance(n.test.op, ast.Not) and isinstance(n.test.operand, ast.Call)
                  and getattr(n.test.operand.func, "id", "") == "is_rth")
    first = branch.body[0]
    ok = (isinstance(first, ast.If) and isinstance(first.test, ast.Call)
          and getattr(first.test.func, "id", "") == "_after_bell_close_pass"
          and [getattr(a, "id", "") for a in first.test.args] == ["state", "pos_mgr"]
          and any(isinstance(s, ast.Continue) for s in first.body)
          and "POLL_INTERVAL_SECONDS" in ast.dump(first.body[0]))
    check("A3 wiring: the observing branch's first statement is `if _after_bell_close_pass(state, pos_mgr):` "
          "-> sleep POLL_INTERVAL_SECONDS; continue", ok, ast.dump(first)[:200])
except Exception as exc:                                       # noqa: BLE001
    check("A3 wiring", False, "%s: %s" % (type(exc).__name__, exc))

# ── A4-A8: the watchdog ────────────────────────────────────────────────────────────────────────────────────────────
import tools.emergency_watchdog as W                           # noqa: E402


class Fake:
    def __init__(self, hm=(10, 0), svc="active", hb=900.0, age=5000.0, opened=("RunawayContinuation aaaa1111",),
                 paper=False, flat_after=1, day=dt.date(2026, 12, 28)):
        self.t = dt.datetime.combine(day, dt.time(*hm), tzinfo=ET)
        self.svc, self.hb, self.age = svc, hb, age
        self.opened, self._paper = list(opened), paper
        self.flat_after = flat_after
        self.calls, self.pages, self.st, self.passes, self.closed = [], [], {}, 0, set()

    def now(self): return self.t
    def advance(self, s): self.t += dt.timedelta(seconds=s)
    def trading_day(self, d): return d.weekday() < 5
    def load_env(self): self.calls.append("env"); return {}
    def service_state(self): return self.svc
    def process_age_s(self): return self.age
    def heartbeat_age_s(self): return self.hb
    def paper(self): return self._paper
    def open_positions(self): self.calls.append("read"); return list(self.opened)
    def outcomes(self, opened):
        return [f"{o} -120" if o.split()[-1] in self.closed else f"{o} STILL OPEN" for o in opened]
    def page(self, m): self.calls.append("page"); self.pages.append(m); return True
    def stop_bot(self):
        self.calls.append("stop"); self.svc = "inactive"; return True
    def cancel_working(self): self.calls.append("cancel"); return 0
    def flatten_pass(self):
        self.calls.append("flatten"); self.passes += 1
        if self.flat_after is not None and self.passes >= self.flat_after:
            self.closed |= {o.split()[-1] for o in self.opened}
            self.opened = []
        return [o.split()[-1] for o in self.opened]
    def sleep(self, s): self.calls.append("sleep"); self.advance(s)
    def load_state(self): return dict(self.st)
    def save_state(self, st): self.st = dict(st)


def minutes(f, n):
    out = []
    for _ in range(n):
        out.append(W.run_once(f)); f.advance(60)
    return out


# A4
try:
    f = Fake(hm=(10, 0))
    vs = minutes(f, 2)
    p1 = list(f.pages)
    vs2 = minutes(f, 60 * 5 + 45)                              # to 15:47
    bad = []
    if vs != ["watching", "stuck_paged"] or len(p1) != 1 or "LIVE BOT STUCK" not in p1[0] \
            or "aaaa1111" not in p1[0] or "QQQ" not in p1[0]:
        bad.append("first episode %r %r" % (vs, p1))
    if len(f.pages) != 1 or "stop" in f.calls or "flatten" in f.calls or set(vs2) != {"unhealthy"}:
        bad.append("to 15:47: pages=%d calls=%s %r" % (len(f.pages), sorted(set(f.calls)), set(vs2)))
    f.hb = 10.0
    ok_v = W.run_once(f)
    f.advance(60); f.hb = 900.0
    vs3 = minutes(f, 2)
    if ok_v != "ok" or "stuck_paged" in f.st and vs3[0] != "watching" or vs3 != ["watching", "stuck_paged"] \
            or len(f.pages) != 2:
        bad.append("re-arm %r %r pages=%d" % (ok_v, vs3, len(f.pages)))
    check("A4 F0: a LIVE bot stuck at 10:00 with a cash position pages ONCE at minute 2 (no stop, no close), nothing "
          "more to 15:47; healthy re-arms; stuck again pages once more", not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("A4 F0", False, "%s: %s" % (type(exc).__name__, exc))

# A5
try:
    bad = []
    for label, kw, n in (("paper stuck", dict(paper=True), 30), ("LIVE service down", dict(svc="failed"), 30),
                         ("LIVE flat", dict(opened=()), 30), ("LIVE boot grace", dict(age=100.0), 2)):
        g = Fake(hm=(10, 0), **kw)
        minutes(g, n)
        if g.pages or "stop" in g.calls:
            bad.append("%s: pages=%d" % (label, len(g.pages)))
    g = Fake(hm=(10, 0))
    W.run_once(g); g.advance(60); g.hb = 10.0; W.run_once(g)
    if g.pages:
        bad.append("one unhealthy minute paged")
    check("A5 F0 negatives: paper stuck, a LIVE service down, LIVE flat, a single unhealthy minute, a boot -> no page "
          "before 15:50", not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("A5 F0 negatives", False, "%s: %s" % (type(exc).__name__, exc))

# A6
try:
    bad = []
    f = Fake(hm=(16, 0), flat_after=4)
    a, b = W.run_once(f), None
    f.advance(60)
    b = W.run_once(f)
    if a != "watching" or b != "closed" or "stop" not in f.calls or f.passes != 4 or len(f.pages) != 1 \
            or "EMERGENCY CLOSE" not in f.pages[0] or not (dt.time(16, 1) <= f.t.time() < dt.time(16, 15)):
        bad.append("LIVE QQQ %r %r passes=%d pages=%d at %s" % (a, b, f.passes, len(f.pages), f.t.time()))
    os.environ["OT_INSTRUMENT"] = "TSLA"
    g = Fake(hm=(16, 0))
    minutes(g, 3)
    os.environ["OT_INSTRUMENT"] = "QQQ"
    h = Fake(hm=(16, 0), paper=True)
    minutes(h, 3)
    if "stop" in g.calls or g.pages or "stop" in h.calls or h.pages:
        bad.append("TSLA / paper acted after 16:00: %s %s" % (g.calls[-3:], h.calls[-3:]))
    check("A6 F3: LIVE QQQ stuck from 16:00 is closed at 16:01 and flattens past 16:00 until flat (ONE page); LIVE "
          "TSLA and paper QQQ do nothing after 16:00", not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("A6 F3", False, "%s: %s" % (type(exc).__name__, exc))

# A7
try:
    bad = []
    if not (0 < W.LOOP_MAX_S < 1200):
        bad.append("LOOP_MAX_S %r" % getattr(W, "LOOP_MAX_S", None))
    inst = open(os.path.join(ROOT, "deploy", "install_emergency_watchdog.sh")).read()
    if "TimeoutStartSec=1200" not in inst:
        bad.append("installer TimeoutStartSec changed")
    f = Fake(hm=(15, 49), flat_after=None)
    W.run_once(f); f.advance(60); t0 = f.t; v = W.run_once(f)
    el = (f.t - t0).total_seconds()
    if v != "incomplete" or el > 1080 + W.PASS_S or len(f.pages) != 1 or "STILL OPEN" not in f.pages[0]:
        bad.append("loop %r elapsed %.0f pages=%d" % (v, el, len(f.pages)))
    check("A7 every close loop ends within LOOP_MAX_S (< 1200 s) and sends its one page (LIVE QQQ never flat from "
          "15:50)", not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("A7 loop bound", False, "%s: %s" % (type(exc).__name__, exc))

# A8
try:
    f = Fake(hm=(9, 30), flat_after=2)
    while f.t.time() < dt.time(16, 5):
        W.run_once(f); f.advance(60)
    ok = (len(f.pages) == 2 and "LIVE BOT STUCK" in f.pages[0] and "EMERGENCY CLOSE" in f.pages[1]
          and f.calls.count("stop") == 1)
    check("A8 one episode: a LIVE bot stuck 09:30-16:04 with a position = 2 pages (stuck, then the 15:50 close), "
          "1 stop", ok, "pages=%d stops=%d" % (len(f.pages), f.calls.count("stop")))
except Exception as exc:                                       # noqa: BLE001
    check("A8 one episode", False, "%s: %s" % (type(exc).__name__, exc))

print()
print("FAIL: " + " ".join(FAILED) if FAILED else "PASS")
sys.exit(1 if FAILED else 0)
