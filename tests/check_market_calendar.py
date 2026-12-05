#!/usr/bin/env python3
"""
tests/check_market_calendar.py  v5.1
v5.1  2026-11-28  OTV5 r175 (CAL.1) — THE RULE IS NYSE'S FOR NEW YEAR'S TOO: _observed() gives NO observance for a Saturday January 1 (Rule 7.2's year-end exception; NYSE 2028: "no New Year's Day holiday is observed"), every other Saturday holiday still moves to the Friday. C4 inverted: 2027-12-31, 2032-12-31, 2038-12-31, 2049-12-31 are NOT listed and is_trading_day is True on each. NEW C4b, an OUTSIDE source: NYSE's published 2026-2028 closures and early closes (nyse.com/markets/hours-calendars, read 2026-11-28; CTL-0006) must equal the list's 2026-2028 slice; C4c: where pandas_market_calendars is importable, XNYS agrees with the list on every weekday 2026-2050 (else NOT RUN, said). Born red on r167 at C1, C4 and C4b.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v1.1  2026-10-11  OTV4TEST r268 (mirror of otv4 r478) / DEP.12 — EARLY CLOSES ARE VERIFIED THE SAME WAY. C6/C7
regenerate the 13:00 sessions from the NYSE rules (day after Thanksgiving; July 3
when July 4 is Tue-Fri; Dec 24 Mon-Thu) and diff them both ways; C8 diffs them
against day_trader_pro's EARLY_CLOSES (the brief's banner list), read as TEXT so
nothing of dtp is imported. dtp absent = C8 NOT RUN, reported, not failed.
v1.0  2026-09-07  r307 / DEP.13 — THE HARDCODED LIST IS VERIFIED ARITHMETIC,
NOT TRUSTED TRANSCRIPTION.

`utils/market_calendar.US_MARKET_HOLIDAYS` is a hand-pasted set, by operator
ruling: *"If we know the standard days, then hard code them. I can manually
account for 1-offs."* Hardcoding keeps the rules off the live path — a box does
a set lookup and evaluates nothing.

🔑 BUT A HARDCODED LIST IS A TRANSCRIPTION, AND TRANSCRIPTIONS HAVE TYPOS. This
regenerates every standard closure from the NYSE rules and fails if ONE date
disagrees. The rules live HERE, in a control-only checker (WA §34), so they are
verified on every land and never imported by anything that trades.

⚠️ A WRONG DATE IN THAT LIST IS THE DANGEROUS DIRECTION. The calendar fails
toward trading for dates it does not know — but a date wrongly PRESENT is an
explicit close, and the fleet sits out a real session. Silent, and it looks
exactly like a quiet tape. That asymmetry is why this check exists at all.

⚠️ AD_HOC_CLOSURES IS EXCLUDED FROM THE COMPARISON BY CONSTRUCTION. Presidential
funerals, 9/11, Sandy — no algorithm produces them, so requiring the generator
to reproduce them would make this check permanently red and then ignored. It is
subtracted, and its contents are REPORTED so a hand-added date is visible rather
than silently trusted.

Run:  python3 tests/check_market_calendar.py
"""
from __future__ import annotations

import datetime as d
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils import market_calendar as mc                          # noqa: E402

F: list = []


def check(n, ok, det=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {n}" + (f"  — {det}" if det else ""))
    if not ok:
        F.append(n)


# ── the NYSE rules, as arithmetic ───────────────────────────────────────────
def _nth(y, m, wd, n):
    x = d.date(y, m, 1)
    x += d.timedelta((wd - x.weekday()) % 7)
    return x + d.timedelta(7 * (n - 1))


def _last(y, m, wd):
    x = d.date(y, m + 1, 1) - d.timedelta(1)
    return x - d.timedelta((x.weekday() - wd) % 7)


def _easter(y):
    """Anonymous Gregorian computus — exact, no dependency."""
    a = y % 19
    b, c = divmod(y, 100)
    e, f = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - e - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * f + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    mo = (h + l - 7 * m + 90) // 25
    da = (h + l - 7 * m + 33 * mo + 19) % 32
    return d.date(y, mo, da)


def _observed(x, nyd=False):
    # ⚠️ NYSE's rule, not the federal one. Columbus Day and Veterans Day are
    # federal holidays and the exchange TRADES — a generic `holidays` package
    # would close on both.
    if x.weekday() == 5:
        # r170 (CAL.1): Rule 7.2 — a Saturday NEW YEAR'S DAY is not observed (the Friday before is a year-end)
        return None if nyd else x - d.timedelta(1)
    if x.weekday() == 6:
        return x + d.timedelta(1)
    return x


def rules_for(y: int) -> set:
    return {x.isoformat() for x in {
        _observed(d.date(y, 1, 1), nyd=True), _nth(y, 1, 0, 3), _nth(y, 2, 0, 3),
        _easter(y) - d.timedelta(2), _last(y, 5, 0),
        _observed(d.date(y, 6, 19)), _observed(d.date(y, 7, 4)),
        _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _observed(d.date(y, 12, 25)),
    } if x is not None}


# r170 (CAL.1) — THE OUTSIDE SOURCE. NYSE's published calendar, nyse.com/markets/hours-calendars, read 2026-11-28
# (CTL-0006): full closures and 13:00 early closes, 2026-2028. Typed, never generated: the rules above cannot check it.
NYSE_PUBLISHED_CLOSED = {
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07",
    "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06",
    "2027-11-25", "2027-12-24",
    "2028-01-17", "2028-02-21", "2028-04-14", "2028-05-29", "2028-06-19", "2028-07-04", "2028-09-04", "2028-11-23",
    "2028-12-25",                                   # 2028: no New Year's Day holiday is observed
}
NYSE_PUBLISHED_EARLY = {"2026-11-27", "2026-12-24", "2027-11-26", "2028-07-03", "2028-11-24"}


def early_rules_for(y: int) -> set:
    out = {(_nth(y, 11, 3, 4) + d.timedelta(1)).isoformat()}
    if d.date(y, 7, 4).weekday() in (1, 2, 3, 4):
        out.add(d.date(y, 7, 3).isoformat())
    if d.date(y, 12, 24).weekday() in (0, 1, 2, 3):
        out.add(d.date(y, 12, 24).isoformat())
    return out


def _dtp_early_closes():
    """dtp's EARLY_CLOSES as ISO strings, parsed from its source; None if absent."""
    import re
    p = os.path.expanduser("~/day_trader_pro/market_calendar.py")
    if not os.path.exists(p):
        return None
    src = open(p).read()
    blk = src[src.index("EARLY_CLOSES = {"):]
    blk = blk[:blk.index("\n}")]
    return {d.date(int(a), int(b), int(c)).isoformat()
            for a, b, c in re.findall(r"date\((\d+), (\d+), (\d+)\)", blk)}


def main() -> int:
    print("\ncheck_market_calendar\n")
    listed = set(mc.US_MARKET_HOLIDAYS) - set(mc.AD_HOC_CLOSURES)
    lo, hi = mc.coverage()

    generated = set()
    for y in range(lo, hi + 1):
        generated |= rules_for(y)
    # An observed close can land in the prior year (NYD on a Saturday), so the
    # boundary year's spill-in is generated too and then trimmed to range.
    generated |= rules_for(hi + 1)
    generated = {x for x in generated if lo <= int(x[:4]) <= hi}
    listed_in = {x for x in listed if lo <= int(x[:4]) <= hi}

    check("C1  every hardcoded date is produced by the rules",
          not (listed_in - generated), f"unexplained: {sorted(listed_in - generated)}")
    check("C2  every rule-produced date is in the list",
          not (generated - listed_in), f"missing: {sorted(generated - listed_in)}")
    check("C3  coverage runs at least 5 years ahead of today",
          hi >= d.date.today().year + 5, f"covers {lo}-{hi}")
    _four = ("2027-12-31", "2032-12-31", "2038-12-31", "2049-12-31")
    check("C4  a Saturday New Year's Day is not observed: 2027-12-31, 2032-12-31, 2038-12-31, 2049-12-31 are NOT "
          "listed and are trading days (NYSE Rule 7.2; r175 CAL.1)",
          not (set(_four) & listed) and all(mc.is_trading_day(d.date.fromisoformat(x)) for x in _four),
          f"listed: {sorted(set(_four) & listed)}")
    _cl = {x for x in listed if "2026" <= x[:4] <= "2028"}
    _ea = {x for x in (getattr(mc, "EARLY_CLOSES", {}) or {}) if "2026" <= x[:4] <= "2028"}
    check("C4b the list's 2026-2028 closures and early closes equal NYSE's PUBLISHED calendar (an outside source)",
          _cl == NYSE_PUBLISHED_CLOSED and _ea == NYSE_PUBLISHED_EARLY,
          f"list-only {sorted(_cl - NYSE_PUBLISHED_CLOSED)} nyse-only {sorted(NYSE_PUBLISHED_CLOSED - _cl)} "
          f"early list-only {sorted(_ea - NYSE_PUBLISHED_EARLY)} nyse-only {sorted(NYSE_PUBLISHED_EARLY - _ea)}")
    try:
        import pandas_market_calendars as _pmc
        _days = {x.date().isoformat() for x in _pmc.get_calendar("XNYS").schedule(
            start_date="%d-01-01" % lo, end_date="%d-12-31" % hi).index}
    except Exception:                                  # noqa: BLE001 — optional cross-check
        _days = None
    if _days is None:
        print("  NOTE  C4c NOT RUN — pandas_market_calendars not importable (a skip, not a pass)")
    else:
        _wk = [d.date(lo, 1, 1) + d.timedelta(i) for i in range((d.date(hi, 12, 31) - d.date(lo, 1, 1)).days + 1)]
        _bad = [x.isoformat() for x in _wk if x.weekday() < 5 and mc.is_trading_day(x) != (x.isoformat() in _days)]
        check("C4c pandas_market_calendars XNYS agrees with the list on every weekday %d-%d" % (lo, hi),
              not _bad, f"disagree: {_bad[:6]}")
    # ⚠️ REPORTED, NOT ASSERTED. A hand-added closure is the operator's call;
    # this makes it visible so it cannot accumulate unnoticed.
    print(f"  NOTE  AD_HOC_CLOSURES: {sorted(mc.AD_HOC_CLOSURES) or 'none'}")
    check("C5  ad-hoc entries are real dates",
          all(len(x) == 10 and x[4] == "-" for x in mc.AD_HOC_CLOSURES))


    # ── r478 / DEP.12 — early closes ─────────────────────────────────────────
    early = set(getattr(mc, "EARLY_CLOSES", {}) or {})
    egen = set()
    for y in range(lo, hi + 1):
        egen |= early_rules_for(y)
    check("C6  every listed early close is produced by the rules",
          early and not (early - egen), f"unexplained: {sorted(early - egen)}")
    check("C7  every rule-produced early close is listed",
          not (egen - early), f"missing: {sorted(egen - early)[:6]}")
    check("C7b every listed early close is 13:00 on a trading day",
          all(mc.EARLY_CLOSES[x] == "13:00" and mc.is_trading_day(d.date.fromisoformat(x))
              for x in early))
    dtp = _dtp_early_closes()
    if dtp is None:
        print("  NOTE  C8  NOT RUN — ~/day_trader_pro/market_calendar.py absent")
    else:
        check("C8  identical to day_trader_pro's EARLY_CLOSES",
              dtp == early, f"only otv4: {sorted(early - dtp)[:4]} only dtp: {sorted(dtp - early)[:4]}")

    print()
    if F:
        print(f"check_market_calendar: FAIL ({len(F)}): {', '.join(F)}")
        return 1
    print(f"check_market_calendar: ALL PASS — {len(listed_in)} closures "
          f"{lo}-{hi}, all reproduced from the rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
