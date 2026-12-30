#!/usr/bin/env python3
"""
tests/check_park_official_close.py  v5.1
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): GATE-G is retired; the CONT gap filter (gap = 09:30
      open - prior close, |gap| >= 0.25 W refuses the side against it) reads the SAME prior close, the official close
      first (r236). O1: prior_close 654.41 and gap -7.61 as before; the note is the CONT plan's "prior close from the
      session summary (official close)" (it no longer quotes the 1m close; the plan's notes also carry park_rules=CONT).
      O2: the CRM 11-20 shape with its 09:30-09:44 bars (W 0.20): against the official 183.31 the gap is 0.00 and
      gap_filter PASSES; against the 1m close 183.42 (no summary) the gap is -0.11 >= 0.25 W and a call is refused at
      gap_filter. O3-O8 unchanged (the read is first_hour_bars', unchanged).
v5.0  2026-12-27  OTV5 r236 (PARK.9; REC-20261207-5) — PARK'S GATE-G READS THE OFFICIAL PRIOR CLOSE.
      The gap (09:30 open - prior close) read the prior session's last RTH 1m close, not the 16:00 official close: on
      the 403 PARK sessions 10-26..12-24 they differed on 380 (QQQ 12-04: 654.5561 used, 654.41 official). strategy/
      park_plan v5.14 takes the vendor's session summary (prev_day_close_price on the row whose day_id is the session,
      recorded before the 11:00 bar closes) first, then the 1m close, then the caller's.
  O1  the real QQQ 12-07 morning: 1m close 654.5561, summary 654.41 -> prior_close 654.41, gap -7.61 (was -7.756),
      the note names the session summary and the 1m close
  (r245: O1 / O2 re-pointed to the CONT gap filter, see v5.1.)
  O2  the real CRM 11-20 shape (on an index fixture, so GATE-G is the only gate asked): a long, open 183.31, 1m close
      183.42, official 183.31 -> gap 0.00 and gate_g PASSES (it was refused at -0.11)
  O3  no summary row for the day, or no session_summary table: the 1m close, "prior close from the store", no other note
  O4  only the session's own row counts: a newer row for another day_id, or one whose prev_day_id is not earlier than
      the session, is ignored; of two rows before the window the newer is used; a row recorded after 11:01 (a later
      correction) is ignored, so a restart decides the same
  O5  a summary more than 2% from the 1m close is not used: the 1m close, one note saying so
  O6  no prior 1m session in the store but a summary: the summary is used, not the caller's
  O7  first_hour_bars' "prior_close" is still the 1m close (strategy/ogap_plan's read is unchanged)
  O8  an unreadable session_summary (no prev_day_close_price column): the 1m close, one note "unreadable"
Born red on r235 (3e93d95) at O1, O2, O4, O5, O6, O7, O8 (O3 green on both: the 1m path is unchanged).
"""
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_park_official_")
for k, v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"),
             ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf")):
    os.environ[k] = os.path.join(_TD, v)
FEED = os.path.join(_TD, "f.db")
os.environ["OT_FEED_DB"] = FEED
os.environ["OT_DECAY_STOP"] = "0"
ET = ZoneInfo("America/New_York")
SYM = "QQQ"                       # an index: no commitment gate, so GATE-G is the gate under test
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _ms(d, h, m, s=0):
    return int(datetime(d.year, d.month, d.day, h, m, s, tzinfo=ET).timestamp() * 1000)


def _did(d):
    return (d - date(1970, 1, 1)).days


def _feed(day, prev, o930, c1030, c1100, prev_1m, summary=(), table=True, bad_table=False, w_bars=False):
    """summary = [(day_id, prev_day_id, prev_day_close_price, recorded (h, m))]"""
    if os.path.exists(FEED):
        os.remove(FEED)
    c = sqlite3.connect(FEED)
    c.execute("CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, "
              "open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms))")
    rows = [(SYM, "1m", _ms(day, 9, 30), o930, o930 + .1, o930 - .1, o930 + .05, 1),
            (SYM, "1m", _ms(day, 10, 30), c1030, c1030 + .1, c1030 - .1, c1030, 1),
            (SYM, "1m", _ms(day, 11, 0), c1100, c1100 + .1, c1100 - .1, c1100, 1)]
    if w_bars:                    # r245: the gap filter's W bars 09:31-09:44 (inside the 09:30 bar's 0.20 range)
        rows += [(SYM, "1m", _ms(day, 9, 30 + i), o930, o930 + .05, o930 - .05, o930, 1) for i in range(1, 15)]
    if prev_1m is not None:
        rows += [(SYM, "1m", _ms(prev, 15, 59), 1, 1, 1, prev_1m, 1),
                 (SYM, "1m", _ms(prev, 16, 5), 1, 1, 1, prev_1m + 5, 1)]       # after-hours: never the close
    c.executemany("INSERT INTO candles VALUES (?,?,?,?,?,?,?,?)", rows)
    if bad_table:
        c.execute("CREATE TABLE session_summary (symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, day_id INTEGER)")
    elif table:
        c.execute("CREATE TABLE session_summary (symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, event_time REAL, "
                  "day_id INTEGER, prev_day_id INTEGER, open_interest REAL, day_open_price REAL, day_high_price REAL, "
                  "day_low_price REAL, day_close_price REAL, prev_day_close_price REAL, prev_day_volume REAL, "
                  "PRIMARY KEY (symbol, ts_epoch))")
        for did, pid, px, (h, m) in summary:
            c.execute("INSERT INTO session_summary (symbol, ts_epoch, day_id, prev_day_id, prev_day_close_price) "
                      "VALUES (?,?,?,?,?)", (SYM, _ms(day, h, m) / 1000.0, did, pid, px))
    c.commit()
    c.close()


class _K:
    def __init__(self, strike, side):
        self.strike, self.bid, self.ask, self.delta = strike, 1.58, 1.62, 0.5 if side == "C" else -0.5
        self.mark, self.expiry, self.streamer_symbol, self.option_type = 1.60, "2026-12-07", f".X{side}{strike:g}", side


class _Chain:
    def __init__(self, center):
        c = round(center)
        self.calls = [_K(c + i, "C") for i in (-1, 0, 1)]
        self.puts = [_K(c + i, "P") for i in (-1, 0, 1)]
        self.expiry = "2026-12-07"


def main():
    print("check_park_official_close")
    try:
        import pandas  # noqa: F401
        import config  # noqa: F401
        from strategy.park import Park
        from strategy import park_plan as PP
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
        return 2
    P = Park()

    def prep(day, spot):
        p = P.prepare(price_now=spot, now_et="11:01", chain=_Chain(spot), prior_close=None, day=day, symbol=SYM)
        ck = dict(p.tick.checks)
        return p, ck, list(p.tick.notes)

    def val(ck, k):
        v = ck.get(k)
        return None if v is None else v[0]

    # O1 — QQQ 12-07 (prior session 12-04): the REC's numbers
    D, PV = date(2026, 12, 7), date(2026, 12, 4)
    o = round(654.5561 - 7.756, 4)
    _feed(D, PV, o, 650.0, 650.2, 654.5561, summary=[(_did(D), _did(PV), 654.41, (9, 15))])
    p1, ck1, n1 = prep(D, 650.2)
    pc1, g1 = val(ck1, "prior_close"), val(ck1, "gap")
    check("O1 QQQ 12-07: prior_close is the official 654.41 (not the 1m 654.5561), gap -7.61, the note names the session "
          "summary and the 1m close",
          pc1 is not None and abs(pc1 - 654.41) < 1e-9 and g1 is not None and abs(g1 - (o - 654.41)) < 1e-9
          and any("prior close from the session summary (official close)" in n for n in n1)
          and "park_rules=CONT" in n1,
          f"prior_close={pc1} gap={g1} notes={n1}")

    # O2 — CRM 11-20's numbers: a long, open 183.31, 1m 183.42, official 183.31
    D2, PV2 = date(2026, 11, 20), date(2026, 11, 19)
    _feed(D2, PV2, 183.31, 188.24, 185.935, 183.42, summary=[(_did(D2), _did(PV2), 183.31, (9, 15))], w_bars=True)
    p2, ck2, _ = prep(D2, 185.935)
    gg = ck2.get("gap_filter")
    _feed(D2, PV2, 183.31, 188.24, 185.935, 183.42, summary=[], w_bars=True)
    p2b, ck2b, _ = prep(D2, 185.935)
    check("O2 (r245) CRM 11-20's shape: gap 0.00 against the official close and gap_filter PASSES; on the 1m close the "
          "gap is -0.11 >= 0.25 W (0.20) and the call is refused at gap_filter",
          gg is not None and gg[1] is True and abs(val(ck2, "gap")) < 1e-9 and "gap_filter" not in p2.unmet
          and p2.direction == "long" and p2b.unmet == ["gap_filter"] and abs(val(ck2b, "gap") + 0.11) < 1e-9,
          f"gap_filter={gg} gap={val(ck2, 'gap')} unmet={p2.unmet} | 1m: unmet={p2b.unmet} gap={val(ck2b, 'gap')}")

    # O3 — no row for the day; no table
    _feed(D, PV, o, 650.0, 650.2, 654.5561, summary=[])
    _, ck3a, n3a = prep(D, 650.2)
    _feed(D, PV, o, 650.0, 650.2, 654.5561, table=False)
    _, ck3b, n3b = prep(D, 650.2)
    check("O3 no summary row / no session_summary table: the 1m close 654.5561, 'prior close from the store', no other note",
          val(ck3a, "prior_close") == 654.5561 and val(ck3b, "prior_close") == 654.5561
          and "prior close from the store" in n3a and "prior close from the store" in n3b
          and not any("official" in n for n in n3a + n3b),
          f"{val(ck3a, 'prior_close')} {val(ck3b, 'prior_close')} {n3a} {n3b}")

    # O4 — only the session's own row; the newer of two before the window; never one after 11:01
    _feed(D, PV, o, 650.0, 650.2, 654.5561,
          summary=[(_did(PV), _did(PV) - 3, 654.20, (10, 30)),          # yesterday's row: another day_id, newer
                   (_did(D), _did(D), 654.25, (10, 45)),                # a row naming the session itself as prior
                   (_did(D), _did(PV), 654.30, (9, 15)),
                   (_did(D), _did(PV), 654.41, (10, 0)),
                   (_did(D), _did(PV), 654.99, (11, 2))])               # a later correction: after the window opens
    _, ck4, _ = prep(D, 650.2)
    check("O4 the session's own row only, the newest recorded before 11:01 (654.41): not another day's, not a later one",
          val(ck4, "prior_close") == 654.41, f"prior_close={val(ck4, 'prior_close')}")

    # O5 — more than 2% away: not trusted
    _feed(D, PV, o, 650.0, 650.2, 654.5561, summary=[(_did(D), _did(PV), 654.5561 * 1.03, (9, 15))])
    _, ck5, n5 = prep(D, 650.2)
    check("O5 a summary 3% from the 1m close is not used: the 1m close, one note saying so",
          val(ck5, "prior_close") == 654.5561 and sum("official close not used" in n for n in n5) == 1,
          f"prior_close={val(ck5, 'prior_close')} notes={n5}")

    # O6 — no 1m prior session, a summary: the summary (the caller is the last resort)
    _feed(D, PV, o, 650.0, 650.2, None, summary=[(_did(D), _did(PV), 654.41, (9, 15))])
    p6 = P.prepare(price_now=650.2, now_et="11:01", chain=_Chain(650.2), prior_close=111.0, day=D, symbol=SYM)
    check("O6 no prior 1m session but a summary: prior_close 654.41 from the summary, not the caller's 111.0",
          (p6.tick.checks.get("prior_close") or (None,))[0] == 654.41, f"{p6.tick.checks.get('prior_close')}")

    # O7 — the "prior_close" key is the 1m close (OGAP's read)
    _feed(D, PV, o, 650.0, 650.2, 654.5561, summary=[(_did(D), _did(PV), 654.41, (9, 15))])
    fb = PP.first_hour_bars(SYM, D)
    check("O7 first_hour_bars: prior_close stays the 1m close 654.5561; prior_close_official 654.41",
          isinstance(fb, dict) and fb.get("prior_close") == 654.5561 and fb.get("prior_close_official") == 654.41, f"{fb}")

    # O8 — an unreadable table
    _feed(D, PV, o, 650.0, 650.2, 654.5561, bad_table=True)
    _, ck8, n8 = prep(D, 650.2)
    check("O8 an unreadable session_summary: the 1m close and one 'unreadable' note",
          val(ck8, "prior_close") == 654.5561 and sum("unreadable" in n for n in n8) == 1, f"{val(ck8, 'prior_close')} {n8}")

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} of {len(RAN)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} checks: PARK's gap filter (r245 CONT; was GATE-G) reads the official prior close (O1-O8)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
