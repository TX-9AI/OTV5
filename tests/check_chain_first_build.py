#!/usr/bin/env python3
"""
tests/check_chain_first_build.py  v5.0
v5.0  2026-12-29  OTV5 r244 (CHAIN.1; REC-20261229-1, operator approved 2026-12-29) — NEW. THE SESSION'S CHAIN IS FIRST BUILT
      AT 09:32:30 ET. CVX logs "Chain FAIL-LOUD: CVX ... built with ZERO live marks" at ERROR 09:30:49-09:31:49 most
      mornings (35 lines; 12-18 the same); the earliest entry is 09:35.

The real data/options_chain.OptionsChainFetcher.fetch_chain (its REST structure, the store read and the subs publish
replaced by spies; no broker, no network) on a pinned ET clock (utils.time_utils.now_et), and main._chain_miss_say.
  B1  chain_held: a trading day (Tue 2026-12-29) at 08:00 / 09:30:00 / 09:31:59 / 09:32:29 -> held; 09:32:30 / 10:00 /
      16:30 -> not; Saturday 12-26 and the 12-25 holiday never; the half day 2027-11-26 held at 09:31:59, not at 09:32:30
  B2  NO BUILD, NO ERROR AT 09:31:59: fetch_chain() returns None, the store is NOT read (no marks read, no build), the
      desired subs ARE published (the feed stays warm), no ERROR / "FAIL-LOUD" record, ONE "[chain] ... not built yet"
      INFO line for two calls
  B3  BUILT AT 09:32:30: fetch_chain() reads the store and returns the chain (marks applied), one "Chain built" line
  B4  A NAMED EXPIRY IS NEVER HELD: fetch_chain(expiry=...) at 09:31:59 reads the store and builds
  B5  THE MISS LINE: main._chain_miss_say at 09:31:59 inside RTH says ONE INFO line for the day, never the per-tick
      WARNING; at 09:40 with no chain the WARNING is unchanged
  B6  ENTRIES UNAFFECTED: CHAIN_FIRST_BUILD_ET (9, 32, 30) is before config ENTRY_OPEN_ET (09:35), and chain_held is ''
      from 09:32:30 on (09:35 included): no entry window ever meets the hold
  B7  NO LOCAL CLOCK, NO KNOB: chain_held reads utils.time_utils.now_et and the market calendar (no time.time /
      datetime.now / date.today); no config / env / configure.sh key
Red on r243 (its build commit): B1 B2 B5 B6 B7 (no chain_held; the chain is built - and FAIL-LOUD logged - from 09:30). B3 B4 hold there.
Run:  python3 tests/check_chain_first_build.py
"""
import inspect
import logging
import os
import re
import sys
import types
from datetime import date, datetime
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


import utils.time_utils as TU                                   # noqa: E402
import data.options_chain as OC                                 # noqa: E402
import config                                                   # noqa: E402
ET = TU.ET
HAVE = hasattr(OC, "chain_held")
DAY = date(2026, 12, 29)


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelno, r.getMessage()))


CAP = Cap()
for _n in ("data.options_chain", "__main__", "main"):
    logging.getLogger(_n).addHandler(CAP)
    logging.getLogger(_n).setLevel(logging.INFO)
    logging.getLogger(_n).propagate = False


class Pin:
    def __init__(self):
        self.real = TU.now_et
        self.sw = []

    def set(self, dt):
        self.unset()
        self.sw = [m for m in list(sys.modules.values()) if m is not None and getattr(m, "now_et", None) is self.real]
        for m in self.sw:
            m.now_et = lambda: dt

    def unset(self):
        for m in self.sw:
            m.now_et = self.real
        self.sw = []


PIN = Pin()


def at(h, m, s, d=DAY):
    return datetime(d.year, d.month, d.day, h, m, s, tzinfo=ET)


def fetcher():
    opts = []
    for k in (200.0, 202.5, 205.0):
        for cp, ot in (("C", OC.OptionType.CALL), ("P", OC.OptionType.PUT)):
            opts.append(types.SimpleNamespace(symbol=f"CVX   261229{cp}00{int(k * 1000):06d}", option_type=ot,
                                              strike_price=Decimal(str(k)), streamer_symbol=f".CVX261229{cp}{k:g}",
                                              settlement_type="PM"))
    f = OC.OptionsChainFetcher()
    spy = {"published": [], "read": 0}
    f._get_chain_structure = lambda session, symbol: {DAY: list(opts), date(2027, 1, 15): list(opts)}
    f._publish_desired_subs = lambda expiry, syms: spy["published"].append((expiry, len(syms)))

    def read(session, syms, expiry=""):
        spy["read"] += 1
        g = {s: types.SimpleNamespace(delta=0.5, gamma=0.01, theta=-0.1, vega=0.1, volatility=0.25) for s in syms}
        q = {s: types.SimpleNamespace(bid_price=1.00, ask_price=1.10, updated_epoch=1.0) for s in syms}
        return g, q
    f._fetch_greeks_and_quotes = read
    f._published_at = 0.0
    return f, spy


def main():
    print("check_chain_first_build")
    OC.get_session = lambda *a, **k: None
    import data.open_interest as _OI
    _OI.fetch_open_interest = lambda *a, **k: {}
    try:
        import analysis.tenor_publish as _TP
        _TP.publish_aux_tenors = lambda *a, **k: {}
    except Exception:                                           # noqa: BLE001
        pass
    held = getattr(OC, "chain_held", lambda now=None: "")
    b1 = [bool(held(at(8, 0, 0))), bool(held(at(9, 30, 0))), bool(held(at(9, 31, 59))), bool(held(at(9, 32, 29))),
          bool(held(at(9, 32, 30))), bool(held(at(10, 0, 0))), bool(held(at(16, 30, 0))),
          bool(held(at(9, 31, 0, date(2026, 12, 26)))), bool(held(at(9, 31, 0, date(2026, 12, 25)))),
          bool(held(at(9, 31, 59, date(2027, 11, 26)))), bool(held(at(9, 32, 30, date(2027, 11, 26))))]
    check("B1 chain_held: held 08:00 / 09:30:00 / 09:31:59 / 09:32:29; not 09:32:30 / 10:00 / 16:30; never on a Saturday "
          "or the 12-25 holiday; the 2027-11-26 half day the same rule",
          b1 == [True, True, True, True, False, False, False, False, False, True, False], f"{b1}")
    # B2
    f, spy = fetcher()
    CAP.recs.clear()
    PIN.set(at(9, 31, 59))
    try:
        r1 = f.fetch_chain("CVX")
        r2 = f.fetch_chain("CVX")
    finally:
        PIN.unset()
    errs = [m for lv, m in CAP.recs if lv >= logging.ERROR or "FAIL-LOUD" in m]
    infos = [m for lv, m in CAP.recs if "not built yet" in m]
    check("B2 NO BUILD, NO ERROR AT 09:31:59: None twice, the store never read, subs published, no ERROR / FAIL-LOUD, "
          "one 'not built yet' INFO line",
          r1 is None and r2 is None and spy["read"] == 0 and spy["published"] and spy["published"][0][0] == "2026-12-29"
          and not errs and len(infos) == 1, f"r {r1} {r2} read {spy['read']} pub {spy['published']} errs {errs} infos {infos}")
    # B3
    f, spy = fetcher()
    CAP.recs.clear()
    PIN.set(at(9, 32, 30))
    try:
        ch = f.fetch_chain("CVX")
    finally:
        PIN.unset()
    check("B3 BUILT AT 09:32:30: the store read once, a chain with marks returned, one 'Chain built' line",
          ch is not None and spy["read"] == 1 and all(c.mark > 0 for c in ch.calls + ch.puts)
          and len([m for _l, m in CAP.recs if m.startswith("Chain built")]) == 1, f"ch {ch} read {spy['read']}")
    # B4
    f, spy = fetcher()
    PIN.set(at(9, 31, 59))
    try:
        ch4 = f.fetch_chain("CVX", expiry="2027-01-15")
    finally:
        PIN.unset()
    check("B4 A NAMED EXPIRY IS NEVER HELD: fetch_chain(expiry=2027-01-15) at 09:31:59 builds",
          ch4 is not None and spy["read"] == 1 and ch4.expiry == "2027-01-15", f"{ch4} read {spy['read']}")
    # B5
    import main as M
    M._CHAIN_MISS_SAID.clear()
    CAP.recs.clear()
    PIN.set(at(9, 31, 59))
    try:
        a = [M._chain_miss_say(False) for _ in range(3)]
    finally:
        PIN.unset()
    PIN.set(at(9, 40, 0))
    try:
        b = M._chain_miss_say(False)
    finally:
        PIN.unset()
    check("B5 THE MISS LINE: at 09:31:59 one INFO then silence (no WARNING); at 09:40 the WARNING as before",
          a == ["info", "", ""] and b == "warning", f"{a} {b}")
    # B6
    eo = getattr(config, "ENTRY_OPEN_ET", None)
    try:
        eo_t = tuple(int(x) for x in (eo.split(":") if isinstance(eo, str) else eo))[:2]
    except Exception:                                           # noqa: BLE001
        eo_t = None
    PIN.set(at(9, 35, 0))
    try:
        ent = TU.entries_open()
    except Exception as exc:                                    # noqa: BLE001
        ent = f"err {exc}"
    finally:
        PIN.unset()
    check("B6 ENTRIES UNAFFECTED: CHAIN_FIRST_BUILD_ET (9, 32, 30) before ENTRY_OPEN_ET 09:35; chain_held '' at 09:35",
          getattr(OC, "CHAIN_FIRST_BUILD_ET", None) == (9, 32, 30) and eo_t == (9, 35)
          and (9, 32, 30) < eo_t + (0,) and held(at(9, 35, 0)) == "", f"eo {eo} {eo_t} entries_open {ent}")
    src = inspect.getsource(OC.chain_held) if HAVE else ""
    cfg = open(os.path.join(ROOT, "config.py")).read()
    conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    check("B7 NO LOCAL CLOCK, NO KNOB: chain_held reads now_et and market_calendar only; no CHAIN_FIRST / env key",
          bool(src) and "now_et" in src and "market_calendar" in src
          and not re.search(r"time\.time\(|datetime\.now\(|date\.today\(", src)
          and not re.search(r"CHAIN_FIRST|CHAIN_HOLD", cfg + conf)
          and not re.search(r"(environ|getenv)[^\n]*CHAIN_FIRST", open(OC.__file__).read()), "source")
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — the session's chain is first built at 09:32:30 ET")
    return 0


if __name__ == "__main__":
    sys.exit(main())
