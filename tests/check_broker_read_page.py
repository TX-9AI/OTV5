#!/usr/bin/env python3
"""
tests/check_broker_read_page.py  v5.0
v5.0  2026-12-24  OTV5 r220 (ALRT.3; REC-20261223-7) — new. A LIVE BOX PAGES WHEN ITS INTRADAY BROKER READ FAILS IN RTH.
      12-23: the boxes logged "Intraday reconcile: broker read failed (... invalid_grant)" every 10-minute slot from 11:10
      to 12:53 ET and nothing paged. DRIVEN through main._intraday_reconcile (data.tasty_client.get_open_option_positions
      stubbed to raise / return; the real AlertManager's send_* with its _send captured; notifications.alert_route's
      is_critical judges the result).
  B1  12-23 replay: a LIVE box, reads failing "invalid_grant" at 11:10, 11:20 .. 12:50 (10 slots) - the 11:10 failure
      alone does not page; the 11:20 one sends exactly ONE page (code RCU, "BROKER READ FAILING", the count, since 11:10
      ET, the error) that alert_route.is_critical calls CRITICAL; 11:30-12:50 send nothing more (one page per episode);
      every failure still logs the ERROR "broker read failed ... no action"
  B2  the first clean read after the page (13:00) sends ONE recovery line ("Broker read restored", code MSG, NOT
      critical, the failed count and minutes) and ends the episode; a second clean read sends nothing
  B3  a new episode after recovery pages again (once) at its 2nd failure
  B4  a lone failure followed by a clean read: no page, no recovery line
  B5  a PAPER box: failures log only - never a page, never a recovery line
  B6  outside RTH (16:30, a Saturday): failures do not page
  B7  the read's fail-safe is unchanged: a failed read returns before any DB / adopt work (no action); a clean read
      goes on to the open-row / adopt path as before
  B8  pins: BROKER_READ_FAIL_PAGE_AFTER == 2; RCU in alert_route.CRITICAL_CODES; the main-loop call stays behind
      `not state.paper_trading`; no env / config / configure.sh key
Red on r219: B1-B8 (no _broker_read_note: the failure only logs). No broker is reached.
Run:  python3 tests/check_broker_read_page.py
"""
import datetime as _dt
import os
import re
import sys
import tempfile
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["OT_INSTRUMENT"] = "QQQ"
_TMP = tempfile.mkdtemp(prefix="check_broker_read_page_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))
import logging                                                        # noqa: E402
import config                                                         # noqa: E402
config.LOG_FILE = os.environ["OT_LOG_FILE"]
import main as M                                                      # noqa: E402
import data.tasty_client as TC                                        # noqa: E402
from notifications import alert_manager as AM                         # noqa: E402
from notifications import alert_route as AR                           # noqa: E402

ET = ZoneInfo("America/New_York")
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


HAVE = hasattr(M, "_broker_read_note") and hasattr(AM.AlertManager, "send_broker_read_failed_alert")


class _Mgr(AM.AlertManager):
    """The real send_* methods; _send captured (no Telegram, no route)."""
    def __init__(self):
        self.sent = []

    def _send(self, msg, code="MSG", ref="", meta=None):
        self.sent.append((code, str(msg), dict(meta or {})))
        return True


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, r):
        self.lines.append((r.levelno, r.getMessage()))


CAP = _Cap()
M.logger.addHandler(CAP)
M.logger.setLevel(logging.INFO)
MGR = _Mgr()
M.get_alert_manager = lambda: MGR
CLOCK = {"now": _dt.datetime(2026, 12, 23, 11, 10, 2, tzinfo=ET)}
M.now_et = lambda: CLOCK["now"]
_TOUCHED = []


class _TL:
    def get_open_trades_live(self):
        _TOUCHED.append("open_rows")
        return []


M.get_trade_logger = lambda: _TL()
M._intraday_adopt = lambda *a, **k: _TOUCHED.append("adopt")
LIVE = SimpleNamespace(paper_trading=False, last_reconcile_slot=None)
PAPER = SimpleNamespace(paper_trading=True, last_reconcile_slot=None)


def _read(ok, state=LIVE, at=None, broker=None):
    if at is not None:
        CLOCK["now"] = at
    if ok:
        TC.get_open_option_positions = lambda *a, **k: list(broker or [])
    else:
        def _boom(*a, **k):
            raise RuntimeError("('invalid_grant', 'Grant invalid or expired')")
        TC.get_open_option_positions = _boom
    M._intraday_reconcile(state, "QQQ")


def _reset():
    M._BROKER_READ.update(fails=0, first_at=None, paged=False, last_err="")
    MGR.sent.clear()
    CAP.lines.clear()
    del _TOUCHED[:]


def at(h, m, day=23):
    return _dt.datetime(2026, 12, day, h, m, 2, tzinfo=ET)


def b1_b2():
    _reset()
    sent_by = []
    for k in range(10):                                         # 11:10 .. 12:50
        _read(False, at=at(11 + (10 + 10 * k) // 60, (10 + 10 * k) % 60))
        sent_by.append(len(MGR.sent))
    pages = list(MGR.sent)
    errs = [m for lv, m in CAP.lines if "Intraday reconcile: broker read failed" in m and lv == logging.ERROR]
    p = pages[0] if pages else ("", "", {})
    check("B1 12-23 replay: 11:10 alone no page; 11:20 ONE CRITICAL page (RCU, BROKER READ FAILING, 2 times, since 11:10 "
          "ET, invalid_grant); nothing more to 12:50; every failure keeps its ERROR line",
          sent_by[0] == 0 and sent_by[1:] == [1] * 9 and len(pages) == 1 and p[0] == "RCU"
          and "BROKER READ FAILING" in p[1] and "failed 2 times in a row since 11:10 ET" in p[1]
          and "invalid_grant" in p[1] and AR.is_critical(p[0], p[1], p[2]) and len(errs) == 10,
          f"sent_by {sent_by} pages {pages} errs {len(errs)}")
    _read(True, at=at(13, 0))
    rec = MGR.sent[1:] if len(MGR.sent) > 1 else []
    _read(True, at=at(13, 10))
    r = rec[0] if rec else ("", "", {})
    check("B2 the first clean read after the page sends ONE recovery line (MSG, 'Broker read restored', 10 failed reads, "
          "110 min), not critical; the next clean read sends nothing",
          len(rec) == 1 and r[0] == "MSG" and "Broker read restored" in r[1] and "10 failed reads" in r[1]
          and "(110 min)" in r[1] and not AR.is_critical(r[0], r[1], r[2]) and len(MGR.sent) == 2
          and M._BROKER_READ["fails"] == 0 and not M._BROKER_READ["paged"],
          f"rec {rec} sent {MGR.sent[2:]} state {M._BROKER_READ}")


def b3():
    n0 = len(MGR.sent)
    _read(False, at=at(14, 0))
    _read(False, at=at(14, 10))
    _read(False, at=at(14, 20))
    new = MGR.sent[n0:]
    check("B3 a new episode after recovery pages again, once, at its 2nd failure (since 14:00 ET)",
          len(new) == 1 and new[0][0] == "RCU" and "since 14:00 ET" in new[0][1], f"{new}")


def b4():
    _reset()
    _read(False, at=at(10, 0))
    _read(True, at=at(10, 10))
    check("B4 a lone failure then a clean read: no page, no recovery line", MGR.sent == [] and
          M._BROKER_READ["fails"] == 0, f"{MGR.sent} {M._BROKER_READ}")


def b5():
    _reset()
    for k in range(4):
        _read(False, state=PAPER, at=at(11, 10 + 10 * k))
    _read(True, state=PAPER, at=at(12, 0))
    check("B5 a PAPER box logs only: 4 failures and a clean read send nothing; the log says 'log only'",
          MGR.sent == [] and any("log only" in m for _lv, m in CAP.lines), f"{MGR.sent}")


def b6():
    _reset()
    _read(False, at=at(16, 30))
    _read(False, at=at(16, 40))
    sat = _dt.datetime(2026, 12, 26, 11, 10, 2, tzinfo=ET)
    _reset()
    _read(False, at=sat)
    _read(False, at=sat + _dt.timedelta(minutes=10))
    check("B6 outside RTH (16:30, a Saturday) failures do not page", MGR.sent == [], f"{MGR.sent}")


def b7():
    _reset()
    _read(False, at=at(11, 10))
    t_fail = list(_TOUCHED)
    _read(True, at=at(11, 20))
    check("B7 a failed read returns before any DB / adopt work; a clean read goes on to the open-row path as before",
          t_fail == [] and _TOUCHED == ["open_rows"], f"fail {t_fail} clean {_TOUCHED}")


def b8():
    src = open(os.path.join(ROOT, "main.py")).read()
    loop = re.search(r"if not state\.paper_trading and BROKER_RECONCILE_ENABLED:\n\s+slot = _intraday_reconcile_slot",
                     src)
    cfg = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    knob = re.search(r"(environ|getenv)[^\n]*BROKER_READ", src) or "BROKER_READ" in cfg or \
        hasattr(config, "BROKER_READ_FAIL_PAGE_AFTER")
    check("B8 pins: BROKER_READ_FAIL_PAGE_AFTER 2; RCU is a CRITICAL code; the loop call stays behind "
          "`not state.paper_trading`; no env / config / configure.sh key",
          M.BROKER_READ_FAIL_PAGE_AFTER == 2 and "RCU" in AR.CRITICAL_CODES and loop and not knob,
          f"{M.BROKER_READ_FAIL_PAGE_AFTER} {loop} {knob}")


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised {type(exc).__name__}: {exc}", False)


def main():
    print("check_broker_read_page")
    if not HAVE:
        for n in ("B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"):
            check(f"{n} (r220 broker read page not present)", False, "r219")
        print("RED — no main._broker_read_note / send_broker_read_failed_alert")
        return 1
    for fn in (b1_b2, b3, b4, b5, b6, b7, b8):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — a LIVE box pages once per broker-read failure episode in RTH, and says when it reads clean again")
    return 0


if __name__ == "__main__":
    sys.exit(main())
