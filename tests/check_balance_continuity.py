#!/usr/bin/env python3
"""
tests/check_balance_continuity.py  v5.0
v5.0  2026-12-27  OTV5 r228 (BAL.1; REC-20261226-1) — new. A LIVE BOX PROVES THE ACCOUNT'S CASH MOVED ONLY BY TRADING
      (the operator's concern: funds used to buy crypto and moved off the exchange). DRIVEN through
      utils/balance_continuity with a fake account (get_balances / get_history, one of them a coroutine as on the SDK
      13.x) and the real AlertManager.send_balance_mismatch_alert with its _send captured; notifications.alert_route's
      is_critical judges the page. No broker is reached; the state file lives in this check's scratch (OT_DERIVED_DB).
  BC1  START GREEN: prior close $10,000.00 (12-23 16:01 ET), 12-24 09:15 cash $10,000.37, one overnight credit interest
       +$0.37 and an older trade before the close (not counted) -> verdict=GREEN reasons=-, no page; the history is
       asked from the prior close's ET date, every page (page_offset None); today's start is stored
  BC2  money movement: a Withdrawal (and, each on its own, an ACH / Transfer / Journal / Wire / Deposit) -> RED
       money_movement even when the cash reconciles; ONE CRITICAL page (code RCU, "BALANCE RECONCILE MISMATCH", "MONEY
       MOVED", "GO TO TASTYTRADE NOW") that alert_route.is_critical calls critical; a second RED the same day for the
       same phase sends no second page; any other Money Movement (a Balance Adjustment) is money movement, interest
       is not
  BC3  crypto: a Trade on a Cryptocurrency instrument (or a "/USD" symbol) -> RED crypto, never "a trade"
  BC4  START cash: an unexplained -$10.00 -> RED cash_gap; exactly $0.01 off -> GREEN, $0.02 -> RED (tol $0.01); a
       late-dated interest credit (dated the close's day, stamped before its time) explains a gap once, said
  BC5  EOD GREEN: day change = this box's trades net + another underlying's trade (the shared account) + interest;
       booked P&L +$150.00 = this box's broker trades' gross value; the line names booked P&L, the broker's fees and the
       tolerance; the close is stored (the earlier close kept as prev_close)
  BC6  EOD P&L: booked +$175.00 vs $150.00 gross -> RED pnl_gap; +$150.90 is inside $1 + $0.01 x 2 contracts -> GREEN
  BC7  EOD cash: $50.00 missing -> RED cash_gap; a box still holding a position says "P&L test skipped" (no pnl_gap)
  BC8  a broker read failure -> verdict=UNREAD, nothing paged, no close stored, the exception's CLASS logged and never
       its text (a broker error can carry the account number)
  BC9  no secret leaves: across every line and page above, never the fixture account number or a transaction's
       description (bank name, masked digits); dollar amounts, counts, reasons and a verdict only
  BC10 when: pass_ on a paper box calls nothing; LIVE: nothing at 15:59 or 16:00:30, the read at 16:01:00 once, nothing
       more that day; a 13:00 half day (12-24) reads at 13:01; nothing on a Saturday or after 20:00; an UNREAD close is
       asked at most CLOSE_TRIES (3) times a day
  BC11 NOPRIOR: no stored close -> verdict=NOPRIOR (the money scan still runs over LOOKBACK_DAYS); a withdrawal in it ->
       RED money_movement
  BC12 wiring + pins: main() calls _balance_start right after the startup reconcile, the observing branch calls
       _balance_close_pass, a paper state never reaches start_check; tolerances START $0.01, EOD $1.00 + $0.01 per
       contract; RCU is a CRITICAL code; no env / config / configure.sh key; no call in the RTH tick
Red on r227: every check (no utils/balance_continuity, no send_balance_mismatch_alert).
Run:  python3 tests/check_balance_continuity.py
"""
import asyncio
import datetime as _dt
import json
import logging
import os
import re
import sys
import tempfile
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["OT_INSTRUMENT"] = "QQQ"
_TMP = tempfile.mkdtemp(prefix="check_balance_continuity_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))
import config                                                         # noqa: E402
config.LOG_FILE = os.environ["OT_LOG_FILE"]
from notifications import alert_manager as AM                         # noqa: E402
from notifications import alert_route as AR                           # noqa: E402
try:
    from utils import balance_continuity as BC                       # noqa: E402
except Exception:                                                     # noqa: BLE001
    BC = None

ET = ZoneInfo("America/New_York")
UTC = _dt.timezone.utc
ACCT = "5WT00001"
DESC = "Withdrawal to Bank of Example ****1234"
FAILED = []
LINES, PAGES = [], []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


class _Mgr(AM.AlertManager):
    def __init__(self):
        self.sent = []

    def _send(self, msg, code="MSG", ref="", meta=None):
        self.sent.append((code, str(msg), dict(meta or {})))
        PAGES.append(str(msg) + json.dumps(meta or {}))
        return True


class _Cap(logging.Handler):
    def emit(self, r):
        LINES.append((r.levelno, r.getMessage()))


MGR = _Mgr()
if BC is not None:
    BC.logger.addHandler(_Cap())
    BC.logger.setLevel(logging.INFO)


def et(y, mo, d, h, mi, s=0):
    return _dt.datetime(y, mo, d, h, mi, s, tzinfo=ET)


def tx(typ, sub, net, at, value=None, ins="Equity Option", und="QQQ", sym=None, qty=1, tdate=None):
    return SimpleNamespace(id=id(at), account_number=ACCT, transaction_type=typ, transaction_sub_type=sub,
                           description=DESC if typ == "Money Movement" else "Sold 1 %s" % und,
                           executed_at=at.astimezone(UTC), transaction_date=(tdate or at.astimezone(ET).date()),
                           value=Decimal(str(value if value is not None else net)), net_value=Decimal(str(net)),
                           is_estimated_fee=False, symbol=sym or ("%-6s261224C00500000" % und), instrument_type=ins,
                           underlying_symbol=und, quantity=Decimal(qty))


class _Acct:
    def __init__(self, cash, txns, nlv=None, fail=False, coro=True):
        self.cash, self.txns, self.nlv, self.fail, self.coro = cash, txns, nlv, fail, coro
        self.calls = []

    def get_balances(self, session, currency="USD"):
        self.calls.append(("balances",))
        if self.fail:
            raise RuntimeError("HTTP 401 for https://api.tastyworks.com/accounts/%s/balances" % ACCT)
        return SimpleNamespace(account_number=ACCT, cash_balance=Decimal(str(self.cash)),
                               net_liquidating_value=Decimal(str(self.nlv if self.nlv is not None else self.cash)))

    def get_history(self, session, **kw):
        self.calls.append(("history", kw))

        async def _h():
            return list(self.txns)
        return _h() if self.coro else list(self.txns)


def state(d=None):
    p = BC.path()
    if d is None:
        if os.path.exists(p):
            os.remove(p)
        return
    with open(p, "w") as fh:
        json.dump(d, fh)


PRIOR = {"day": "2026-12-23", "ts": et(2026, 12, 23, 16, 1).astimezone(UTC).isoformat(), "cash": 10000.0,
         "nlv": 10000.0}


def run_start(cash, txns, now=None, prior=PRIOR, **kw):
    BC.reset()
    state({"close": dict(prior), "eod_day": prior["day"]} if prior else None)
    MGR.sent.clear()
    a = _Acct(cash, txns, **kw)
    r = BC.start_check("QQQ", now=now or et(2026, 12, 24, 9, 15, 20), account=a, session=object(),
                       pager=MGR.send_balance_mismatch_alert)
    return r, a


def bc1():
    old = tx("Trade", "Sell to Close", 120.0, et(2026, 12, 23, 15, 50))
    intr = tx("Money Movement", "Credit Interest", 0.37, et(2026, 12, 24, 2, 0), ins=None, und=None, sym="")
    r, a = run_start(10000.37, [old, intr])
    hist = [c for c in a.calls if c[0] == "history"]
    st = BC.load()
    check("BC1 START GREEN: $10,000.00 close + $0.37 interest = $10,000.37; the pre-close trade not counted; no page; "
          "history from the close's ET date, all pages; today's start stored",
          r["verdict"] == "GREEN" and "verdict=GREEN reasons=-" in r["line"] and MGR.sent == []
          and len(hist) == 1 and hist[0][1].get("start_date") == _dt.date(2026, 12, 23)
          and hist[0][1].get("page_offset", 0) is None and st.get("start", {}).get("day") == "2026-12-24"
          and st["start"].get("cash") == 10000.37, f"{r} {a.calls} {st}")


def bc2():
    w = tx("Money Movement", "Withdrawal", -500.0, et(2026, 12, 24, 1, 0), ins=None, und=None, sym="")
    r, _a = run_start(9500.0, [w])
    p = MGR.sent[0] if MGR.sent else ("", "", {})
    one = len(MGR.sent) == 1
    # the same phase RED again the same day (a restart): no second page
    BC.start_check("QQQ", now=et(2026, 12, 24, 10, 0), account=_Acct(9500.0, [w]), session=object(),
                   pager=MGR.send_balance_mismatch_alert)
    kinds = {}
    for sub in ("ACH Withdrawal", "Transfer", "Journal Entry", "Wire Funds Out", "ACH Deposit", "Deposit"):
        kinds[sub] = BC.classify(tx("Money Movement", sub, -1.0, et(2026, 12, 24, 1, 0), ins=None), {"QQQ"})
    kinds["RD Transfer"] = BC.classify(tx("Receive Deliver", "Transfer", 0.0, et(2026, 12, 24, 1, 0)), {"QQQ"})
    kinds["Balance Adjustment"] = BC.classify(tx("Money Movement", "Balance Adjustment", -1.0, et(2026, 12, 24, 1, 0),
                                                 ins=None), {"QQQ"})
    benign = BC.classify(tx("Money Movement", "Credit Interest", 0.1, et(2026, 12, 24, 1, 0), ins=None), {"QQQ"})
    check("BC2 money movement: a Withdrawal is RED money_movement though the cash reconciles; ONE CRITICAL page (RCU, "
          "BALANCE RECONCILE MISMATCH, MONEY MOVED, GO TO TASTYTRADE NOW); no second page that day; ACH / Transfer / "
          "Journal / Wire / Deposit, and a Money Movement that is not interest / a dividend / a fee (Balance "
          "Adjustment), are each money movement; Credit Interest is not",
          r["verdict"] == "RED" and r["reasons"] == ["money_movement"] and one and p[0] == "RCU"
          and "BALANCE RECONCILE MISMATCH" in p[1] and "MONEY MOVED" in p[1] and "GO TO TASTYTRADE NOW" in p[1]
          and AR.is_critical(p[0], p[1], p[2]) and len(MGR.sent) == 1 and set(kinds.values()) == {"money"}
          and benign == "benign", f"{r} {MGR.sent} {kinds} {benign}")


def bc3():
    c = tx("Trade", "Buy", -250.0, et(2026, 12, 24, 3, 0), ins="Cryptocurrency", und="BTC", sym="BTC/USD")
    r, _a = run_start(9750.0, [c])
    k2 = BC.classify(tx("Trade", "Buy", -1.0, et(2026, 12, 24, 3, 0), ins="Equity", und="", sym="ETH/USD"), {"QQQ"})
    check("BC3 crypto: a Trade on a Cryptocurrency instrument is RED crypto (and paged), never a trade; a /USD symbol is "
          "crypto too", r["verdict"] == "RED" and r["reasons"] == ["crypto"] and len(MGR.sent) == 1
          and "1 crypto" in MGR.sent[0][1] and k2 == "crypto", f"{r} {MGR.sent} {k2}")


def bc4():
    r1, _ = run_start(9990.0, [])
    r2, _ = run_start(10000.01, [])
    r3, _ = run_start(10000.02, [])
    late = tx("Money Movement", "Credit Interest", 1.25, et(2026, 12, 23, 0, 0), ins=None, und=None, sym="",
              tdate=_dt.date(2026, 12, 23))
    r4, _ = run_start(10001.25, [late])
    check("BC4 START cash: -$10.00 unexplained RED cash_gap; $0.01 off GREEN, $0.02 off RED (tol $0.01); a late-dated "
          "interest credit explains the gap once, said",
          r1["verdict"] == "RED" and r1["reasons"] == ["cash_gap"] and r2["verdict"] == "GREEN"
          and r3["verdict"] == "RED" and r3["reasons"] == ["cash_gap"] and r4["verdict"] == "GREEN"
          and "late-dated" in r4["line"], f"{r1['line']} | {r2['line']} | {r3['line']} | {r4['line']}")


START = {"day": "2026-12-24", "ts": et(2026, 12, 24, 9, 15, 20).astimezone(UTC).isoformat(), "cash": 10000.0,
         "nlv": 10000.0}
OWN = [tx("Trade", "Buy to Open", -251.10, et(2026, 12, 24, 9, 40), value=-250.0),
       tx("Trade", "Sell to Close", 398.88, et(2026, 12, 24, 10, 5), value=400.0)]
OTHER = [tx("Trade", "Sell to Close", 100.0, et(2026, 12, 24, 11, 0), value=101.0, und="SPXW")]


def run_eod(cash, txns, booked, n_open=0, now=None, st=None, **kw):
    BC.reset()
    state(st if st is not None else {"close": dict(PRIOR), "start": dict(START)})
    MGR.sent.clear()
    a = _Acct(cash, txns, **kw)
    r = BC.eod_check("QQQ", now=now or et(2026, 12, 24, 16, 1, 5), account=a, session=object(),
                     pager=MGR.send_balance_mismatch_alert, booked_fn=lambda: (booked, n_open))
    return r, a


def bc5():
    intr = tx("Money Movement", "Credit Interest", 0.05, et(2026, 12, 24, 12, 0), ins=None, und=None, sym="")
    cash = round(10000 - 251.10 + 398.88 + 100.0 + 0.05, 2)
    r, _a = run_eod(cash, OWN + OTHER + [intr], 150.0)
    st = BC.load()
    check("BC5 EOD GREEN: day change = this box's trades + another underlying's trade + interest; booked +$150.00 = the "
          "broker's gross; the line names booked P&L, fees $2.22 and the tolerance; close stored, the old close kept",
          r["verdict"] == "GREEN" and "booked P&L +$150.00 - fees $2.22" in r["line"] and "tol $1.03" in r["line"]
          and MGR.sent == [] and st.get("close", {}).get("day") == "2026-12-24" and st["close"]["cash"] == cash
          and st.get("prev_close", {}).get("day") == "2026-12-23" and st.get("eod_day") == "2026-12-24",
          f"{r} {st}")


def bc6():
    cash = round(10000 - 251.10 + 398.88, 2)
    r1, _ = run_eod(cash, OWN, 175.0)
    r2, _ = run_eod(cash, OWN, 150.90)
    check("BC6 EOD P&L: booked +$175.00 vs the broker's +$150.00 is RED pnl_gap (paged); +$150.90 is inside $1.02",
          r1["verdict"] == "RED" and r1["reasons"] == ["pnl_gap"] and r2["verdict"] == "GREEN",
          f"{r1['line']} | {r2['line']}")


def bc7():
    cash = round(10000 - 251.10 + 398.88 - 50.0, 2)
    r1, _ = run_eod(cash, OWN, 150.0)
    r2, _ = run_eod(round(10000 - 251.10, 2), OWN[:1], 0.0, n_open=1)
    check("BC7 EOD cash: $50.00 missing is RED cash_gap; a box still holding a position says 'P&L test skipped', no "
          "pnl_gap", r1["verdict"] == "RED" and r1["reasons"] == ["cash_gap"] and r2["verdict"] == "GREEN"
          and "P&L test skipped: 1 open position" in r2["line"], f"{r1['line']} | {r2['line']}")


def bc8():
    BC.reset()
    state({"close": dict(PRIOR), "start": dict(START)})
    MGR.sent.clear()
    n0 = len(LINES)
    r = BC.eod_check("QQQ", now=et(2026, 12, 24, 16, 1, 5), account=_Acct(1.0, [], fail=True), session=object(),
                     pager=MGR.send_balance_mismatch_alert, booked_fn=lambda: (0.0, 0))
    r2, _ = run_start(1.0, [], fail=True)
    new = " ".join(m for _lv, m in LINES[n0:])
    st = BC.load()
    check("BC8 a broker read failure: verdict=UNREAD at EOD and START, nothing paged, no close stored, the class "
          "(RuntimeError) logged, never the error's text",
          r["verdict"] == "UNREAD" and r2["verdict"] == "UNREAD" and MGR.sent == [] and "RuntimeError" in new
          and "HTTP 401" not in new and "api.tastyworks" not in new and st.get("close", {}).get("day") == "2026-12-23",
          f"{r} {r2} {new[:300]} {st}")


def bc9():
    blob = " ".join(m for _lv, m in LINES) + " ".join(PAGES)
    check("BC9 no secret leaves: no line or page names the account number or a transaction's description",
          ACCT not in blob and "Bank of Example" not in blob and "****1234" not in blob and len(PAGES) >= 3,
          f"pages {len(PAGES)} acct {ACCT in blob} desc {'Bank of Example' in blob}")


def bc10():
    seen = []
    kw = dict(session=object(), pager=MGR.send_balance_mismatch_alert, booked_fn=lambda: (0.0, 0))

    def go(now, paper=False, acct=None):
        a = acct or _Acct(10000.0, [])
        r = BC.pass_("QQQ", paper, now=now, account=a, **kw)
        seen.append((now.strftime("%m-%d %H:%M:%S"), paper, r["verdict"] if r else None, len(a.calls)))
        return r, a
    BC.reset()
    state({"close": dict(PRIOR), "start": dict(START)})
    _r, ap = go(et(2026, 12, 24 + 4, 16, 2), paper=True)        # a paper box: nothing
    BC.reset()
    state({"close": dict(PRIOR), "start": dict(START, day="2026-12-28",
                                               ts=et(2026, 12, 28, 9, 15).astimezone(UTC).isoformat())})
    r59, a59 = go(et(2026, 12, 28, 15, 59))
    r00, a00 = go(et(2026, 12, 28, 16, 0, 30))
    r01, a01 = go(et(2026, 12, 28, 16, 1, 0))
    r02, a02 = go(et(2026, 12, 28, 16, 2, 0))
    BC.reset()
    state({"close": dict(PRIOR)})
    rh, ah = go(et(2026, 12, 24, 13, 1, 0))                     # the 12-24 half day
    BC.reset()
    state({"close": dict(PRIOR)})
    rs, as_ = go(et(2026, 12, 26, 16, 5))                       # Saturday
    rl, al = go(et(2026, 12, 28, 20, 1))                        # after 20:00
    BC.reset()
    state({"close": dict(PRIOR)})
    tries = [go(et(2026, 12, 28, 16, 1 + k), acct=_Acct(1.0, [], fail=True))[1] for k in range(5)]
    n_tries = sum(1 for a in tries if a.calls)
    check("BC10 when: paper nothing; LIVE nothing at 15:59 / 16:00:30, the read at 16:01:00 once, nothing more; the "
          "half day reads at 13:01; nothing on a Saturday or after 20:00; an UNREAD close is asked at most 3 times",
          ap.calls == [] and a59.calls == [] and a00.calls == [] and a01.calls and r01 and r01["verdict"] == "GREEN"
          and a02.calls == [] and r02 is None and ah.calls and rh and as_.calls == [] and al.calls == []
          and n_tries == BC.CLOSE_TRIES == 3, f"{seen} tries {n_tries}")


def bc11():
    w = tx("Money Movement", "Withdrawal", -500.0, et(2026, 12, 22, 12, 0), ins=None, und=None, sym="")
    r1, a1 = run_start(10000.0, [], prior=None)
    r2, _a2 = run_start(9500.0, [w], prior=None)
    h = [c for c in a1.calls if c[0] == "history"]
    check("BC11 NOPRIOR: no stored close -> verdict=NOPRIOR, the money scan from LOOKBACK_DAYS (4) back; a withdrawal "
          "in it is RED money_movement",
          r1["verdict"] == "NOPRIOR" and h and h[0][1].get("start_date") == _dt.date(2026, 12, 20)
          and r2["verdict"] == "RED" and r2["reasons"] == ["money_movement"], f"{r1} {r2} {h}")


def bc12():
    src = open(os.path.join(ROOT, "main.py")).read()
    mod = open(os.path.join(ROOT, "utils", "balance_continuity.py")).read()
    cfg = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    mn = src.split("\ndef main():", 1)[-1].split("\ndef _interactive_startup", 1)[0]
    order = re.search(r"_recover_open_position\(state, restart_type\)\n(?:.*\n){0,3}?\s+_balance_start\(state\)", mn)
    obs = re.search(r"if not is_rth\(\):(?:.*\n)+?\s+_balance_close_pass\(state\)(?:.*\n)+?\s+secs = "
                    r"seconds_until_rth_open\(\)", src)
    loop = src.split("\ndef main_loop(", 1)[-1].split("\ndef ", 1)[0]
    rth_part = loop.split("if not is_rth():", 1)[-1].split("time.sleep(60 if secs > 120", 1)[-1]
    import main as M
    called = []
    BC_start = BC.start_check
    BC.start_check = lambda *a, **k: called.append(a)
    try:
        M._balance_start(SimpleNamespace(paper_trading=True))
        paper_calls = len(called)
        M._balance_start(SimpleNamespace(paper_trading=False))
    finally:
        BC.start_check = BC_start
    knob = re.search(r"environ|getenv", mod) or re.search(r"BALANCE|BAL_", cfg) or \
        any(k.startswith("BALANCE") for k in dir(config))
    check("BC12 wiring + pins: _balance_start right after the startup reconcile, _balance_close_pass in the observing "
          "branch and not in the RTH tick, paper never reaches start_check; tolerances $0.01 / $1.00 + $0.01; RCU "
          "critical; no env / config / configure.sh key",
          bool(order) and bool(obs) and "_balance_close_pass" not in rth_part and "_balance_start" not in loop
          and paper_calls == 0 and len(called) == 1 and BC.START_TOL_USD == 0.01 and BC.EOD_TOL_BASE_USD == 1.00
          and BC.EOD_TOL_PER_CONTRACT_USD == 0.01 and "RCU" in AR.CRITICAL_CODES and not knob,
          f"order {bool(order)} obs {bool(obs)} paper {paper_calls} live {len(called)} knob {knob}")


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised {type(exc).__name__}: {exc}", False)


def main():
    print("check_balance_continuity")
    if BC is None or not hasattr(AM.AlertManager, "send_balance_mismatch_alert"):
        for n in range(1, 13):
            check(f"BC{n} (r228 balance continuity not present)", False, "r227")
        print("RED — no utils/balance_continuity / send_balance_mismatch_alert")
        return 1
    for fn in (bc1, bc2, bc3, bc4, bc5, bc6, bc7, bc8, bc9, bc10, bc11, bc12):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — a LIVE box's cash moves only by trading, or it pages: START against the prior close, EOD against the "
          "day's booked P&L and fees (12 checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
