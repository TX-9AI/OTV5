#!/usr/bin/env python3
"""
tests/check_order_guard_critical.py  v5.0
v5.0  2026-12-27  OTV5 r229 (ROUTE.4; REC-20261129-8, the OTV5 half) — new. THE THREE ORDER-GUARD RED PAGES ARE CRITICAL
      ON THE BOX: "FILLED after an error", "leftover working order(s) ... FILLED before the cancel" and "restart could not
      clear its working orders" go direct AND are written for control (alert_route.is_critical), like every other
      cash-critical page. Before r229 each was routed as routine (held for control's paced queue).

Drives the REAL execution/order_guard code that writes each page (order_guard._page captured; the broker replaced by a
fake account) and asks the REAL notifications/alert_route.is_critical of the exact words it wrote.

  G1  the suspect path: an order whose placement raised, read back FILLED and not booked -> the page "ORDER GUARD — ...
      order O1 FILLED after an error and is NOT in the DB ..." is critical
  G2  the boot sweep: a leftover working order cancelled and read back FILLED -> the page "ORDER GUARD [QQQ] —
      leftover working order(s) O7 FILLED before the cancel ..." is critical (reconcile on and off)
  G3  the boot sweep blocked (working orders unreadable) -> the page "ORDER GUARD [QQQ] — restart could not clear its
      working orders (...)" is critical
  G4  the informational order-guard pages stay routine: "restart found N leftover working order(s) and cancelled them
      ... part-filled ..." and "working-order sweep now clean" are NOT critical, nor is the booked-fill line
  G5  the three alternatives are in CRITICAL_RE word for word, once each (dtp r629's, anchored on the page head):
      ORDER GUARD .. FILLED after an error | ORDER GUARD .. leftover working order(s) .. FILLED before the cancel |
      ORDER GUARD .. restart could not clear its working orders
Born red on r228 at G1-G3 and G5 (routine); G4 is the control (green on both).
Run:  python3 tests/check_order_guard_critical.py
"""
import os
import re
import sys
import tempfile
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["OT_INSTRUMENT"] = "QQQ"
_TMP = tempfile.mkdtemp(prefix="check_order_guard_critical_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_ALERT_SPOOL", "spool.jsonl"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ.setdefault(_k, os.path.join(_TMP, _v))

FAILED = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


import execution.order_guard as OG                             # noqa: E402
from notifications import alert_route as AR                    # noqa: E402

PAGES = []
OG._page = lambda text: PAGES.append(text)
OG.CANCEL_CONFIRM_S = 0.0
OG._POLL_S = 0.0


class _St:
    def __init__(self, v):
        self.value = v
        self.name = v.upper().replace(" ", "_")


class _Order:
    def __init__(self, oid, status, sym="QQQ   261228C00500000"):
        self.id = oid
        self.status = _St(status)
        self.underlying_symbol = "QQQ"
        self.legs = [SimpleNamespace(symbol=sym)]


class _Acct:
    def __init__(self, live=(), reads=None, raise_live=False):
        self.live, self.reads, self.raise_live, self.deleted = list(live), dict(reads or {}), raise_live, []

    def get_live_orders(self, session):
        if self.raise_live:
            raise RuntimeError("broker 503")
        return self.live

    def delete_order(self, session, oid):
        self.deleted.append(oid)
        return None

    def get_order(self, session, oid):
        return self.reads[oid]


print("check_order_guard_critical — r229 (ROUTE.4)")
print("  print every page the guard wrote and whether alert_route.is_critical calls it critical")


def _last(pred):
    hits = [p for p in PAGES if pred(p)]
    return hits[-1] if hits else ""


# G1
try:
    PAGES.clear()
    s = {"what": "entry QQQ RunawayContinuation", "order_id": "O1", "paged_fill": False, "day": None}
    OG._SUSPECT["k1"] = s
    r = OG._resolve_one("k1", s, None, _Acct(reads={"O1": _Order("O1", "Filled")}))
    OG._SUSPECT.pop("k1", None)
    t = _last(lambda p: "FILLED after an error" in p)
    print("    G1 page: %r -> critical %s" % (t, AR.is_critical("MSG", t)))
    check("G1 \"FILLED after an error\" (the suspect read back FILLED, not booked) is critical",
          bool(t) and AR.is_critical("MSG", t), "%r %r" % (r, PAGES))
except Exception as exc:                                       # noqa: BLE001
    check("G1 FILLED after an error", False, "%s: %s" % (type(exc).__name__, exc))

# G2
try:
    import config
    bad = []
    for rec in (True, False):
        PAGES.clear()
        config.BROKER_RECONCILE_ENABLED = rec
        OG._kept_order_ids = lambda: set()
        acct = _Acct(live=[_Order("O7", "Live")], reads={"O7": _Order("O7", "Filled")})
        OG.sweep_working(None, acct, "QQQ")
        t = _last(lambda p: "leftover working order(s)" in p and "FILLED" in p)
        print("    G2 page (reconcile %s): %r -> critical %s" % (rec, t, AR.is_critical("MSG", t)))
        if not t or not AR.is_critical("MSG", t) or acct.deleted != ["O7"]:
            bad.append("reconcile %s: %r deleted=%r" % (rec, t, acct.deleted))
    check("G2 \"leftover working order(s) .. FILLED before the cancel\" (boot sweep) is critical, reconcile on and off",
          not bad, "; ".join(bad))
except Exception as exc:                                       # noqa: BLE001
    check("G2 leftover FILLED", False, "%s: %s" % (type(exc).__name__, exc))

# G3
try:
    PAGES.clear()
    OG._BOOT["paged"] = False
    OG.sweep_working(None, _Acct(raise_live=True), "QQQ")
    t = _last(lambda p: "could not clear its working orders" in p)
    print("    G3 page: %r -> critical %s" % (t, AR.is_critical("MSG", t)))
    check("G3 \"restart could not clear its working orders\" (boot sweep blocked) is critical",
          bool(t) and AR.is_critical("MSG", t), repr(PAGES))
except Exception as exc:                                       # noqa: BLE001
    check("G3 could not clear", False, "%s: %s" % (type(exc).__name__, exc))

# G4
try:
    PAGES.clear()
    OG._BOOT["state"], OG._BOOT["paged"] = "clean", False
    OG._boot_result(True, 2, "cancelled 2, kept 0 tracked")
    OG._BOOT["state"] = "blocked"
    OG._boot_result(True, 0, "cancelled 0, kept 0 tracked")
    info = list(PAGES) + ["✅ ORDER GUARD — entry QQQ: order O9 filled 1 @ 2.41; booked under RunawayContinuation "
                          "with its plan. Entries resume once nothing else is in doubt."]
    crit = [p for p in info if AR.is_critical("MSG", p)]
    for p in info:
        print("    G4 page: %r -> critical %s" % (p, AR.is_critical("MSG", p)))
    check("G4 the informational guard pages stay routine (restart found .. cancelled .. part-filled; sweep now clean; "
          "booked)", len(info) == 3 and not crit and any("part-filled" in p for p in info), repr(crit or info))
except Exception as exc:                                       # noqa: BLE001
    check("G4 informational pages", False, "%s: %s" % (type(exc).__name__, exc))

# G5
try:
    want = [r"ORDER GUARD\b[^\n]*\bFILLED after an error",
            r"ORDER GUARD\b[^\n]*\bleftover working order\(s\)[^\n]*\bFILLED before the cancel",
            r"ORDER GUARD\b[^\n]*\brestart could not clear its working orders"]
    alts = AR.CRITICAL_RE.pattern.split("|")
    miss = [w for w in want if alts.count(w) != 1]
    check("G5 the three alternatives are in CRITICAL_RE word for word, once each", not miss, miss)
except Exception as exc:                                       # noqa: BLE001
    check("G5 alternatives", False, "%s: %s" % (type(exc).__name__, exc))

print()
print("FAIL: " + " ".join(FAILED) if FAILED else "PASS")
sys.exit(1 if FAILED else 0)
