#!/usr/bin/env python3
"""tests/check_feed_vendor_correction.py  v5.0
v5.0  2026-12-27  OTV5 r238 (FEED.11; REC-20261209-3) — A CLOSED BAR TAKES THE VENDOR'S VOLUME CORRECTION.
      SOFI 2026-12-07 10:00 1m (S3 raw/candles, the live-pushed rows): stored O 12.71 H 12.72 L 12.6698 C 12.695 at
      V 109,341.94585 - the minute's tape counted twice after a reconnect; the vendor re-sent 62,725.95 (rounded in the
      12-14 measurement) at 10:01:26 and FEED.9b refused it. The 5m 10:00 bar the box pushed, V 244,429.94585, is exactly
      62,725.94585 plus the next four
      1m volumes (65,877 + 38,725 + 41,399 + 35,703), so the re-sent value is the right one. candle_feed v5.16
      _take_correction_locked takes a closed bar's version with the same O/H/L/C and a smaller positive volume.
Drives the REAL FeedStore.upsert_candles on a SCRATCH store; the module clock (data.candle_feed._time) is pinned.
  V1  SOFI 12-07 10:00: the inflated forming 1m is stored at 10:00:50; the vendor's 62,725.95 (same OHLC) at
      10:01:26 replaces it, and one "FEED.11: took the vendor's volume correction" line names stored and taken
  V2  downstream: with the corrected minute, the 5m 10:00 the box pushed (244,429.94585) is the 1m sum exactly, and
      the referee takes it over a stored inflated 5m (the doubled minute's sum, close 0.005 off)
  V3  a 10-08-style slice of a closed bar (another open / a narrower range, less volume) is still REFUSED (FEED.9)
  V4  a forming bar (its minute not over) with the same OHLC and less volume is still refused
  V5  a closed bar's version with the same OHLC and MORE volume is taken as before (the FEED.9b rule)
  V6  a 0-volume index bar is unchanged: the same OHLC at volume 0 is no correction
  V7  a new volume of 0 or NULL with the same OHLC is not a correction: the stored volume stays
  V8  one tick of difference (high 12.7201) with less volume: refused - only the exact OHLC is the double-count
  V9  1d stays last-write-wins (a smaller daily is taken, by the FEED.9b rule, not by FEED.11: no FEED.11 line)
Born red on r237 at V1 and V2 (V3-V9 green on both: nothing else changes).
"""
import logging
import os
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def ms(h, m, s=0, d=(2026, 12, 7)):
    return int(datetime(*d, h, m, s, tzinfo=ET).timestamp() * 1000)


def main():
    print("check_feed_vendor_correction")
    try:
        import data.candle_feed as cf
        from data.candle_feed import FeedStore
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
        return 2
    clock = [0.0]

    class _T:
        @staticmethod
        def time():
            return clock[0]

        @staticmethod
        def monotonic():
            return clock[0]
    real_time = cf._time
    cf._time = _T
    seen = []

    class _H(logging.Handler):
        def emit(self, rec):
            seen.append(rec.getMessage())
    lg = logging.getLogger("data.candle_feed")
    h = _H()
    lg.addHandler(h)
    lg.setLevel(logging.INFO)
    d = tempfile.mkdtemp()
    try:
        st = FeedStore(os.path.join(d, "feed_store.db"))

        def put(*rows, now):
            clock[0] = now / 1000.0
            st.upsert_candles(list(rows))
            st.commit()

        def get(sym, iv, ts):
            return st.conn.execute("SELECT open, high, low, close, volume FROM candles WHERE symbol=? AND interval=? "
                                   "AND ts_epoch_ms=?", (sym, iv, ts)).fetchone()

        T = ms(10, 0)
        OHLC = (12.71, 12.72, 12.6698, 12.695)
        INFL, GOOD = 109341.94585, 62725.94585            # the 5m (244,429.94585) less the next four minutes
        # V1 — the real SOFI minute
        put(("SOFI", "1m", T) + OHLC + (INFL,), now=ms(10, 0, 50))          # the forming bar, double-counted
        seen.clear()
        put(("SOFI", "1m", T) + OHLC + (GOOD,), now=ms(10, 1, 26))          # the vendor's re-send, 26 s after close
        g1 = get("SOFI", "1m", T)
        f11 = [m for m in seen if m.startswith("FEED.11")]
        check("V1 SOFI 12-07 10:00: the vendor's 62,725.95 (same OHLC) replaces the stored 109,341.95, one FEED.11 line "
              "with stored and taken OHLCV",
              g1 is not None and abs(g1[4] - GOOD) < 1e-6 and tuple(g1[:4]) == OHLC and len(f11) == 1
              and "109341.94585" in f11[0] and "62725.94585" in f11[0] and not any(m.startswith("FEED.9:") for m in seen),
              f"stored={g1} lines={seen}")

        # V2 — the 5m the box pushed is the corrected 1m sum; the referee now takes it over an inflated stored 5m
        nxt = [(ms(10, 1), 12.695, 12.745, 12.695, 12.7312, 65877.0), (ms(10, 2), 12.73, 12.75, 12.705, 12.73, 38725.0),
               (ms(10, 3), 12.725, 12.757, 12.72, 12.75, 41399.0), (ms(10, 4), 12.755, 12.755, 12.705, 12.705, 35703.0)]
        st.conn.executemany("INSERT OR REPLACE INTO candles VALUES ('SOFI','1m',?,?,?,?,?,?)", nxt)
        BAR5 = (12.71, 12.757, 12.6698, 12.705, 244429.94585)
        infl5 = BAR5[4] - GOOD + INFL
        st.conn.execute("INSERT INTO candles VALUES ('SOFI','5m',?,?,?,?,?,?)", (T, 12.71, 12.757, 12.6698, 12.71, infl5))
        st.commit()
        s1 = sum(v for *_, v in [(0, 0, 0, 0, 0, get("SOFI", "1m", T)[4])] + [(0, 0, 0, 0, 0, n[5]) for n in nxt])
        put(("SOFI", "5m", T) + BAR5, now=ms(10, 30))
        g2 = get("SOFI", "5m", T)
        check("V2 the 5m 10:00 the box pushed (244,429.95) equals the corrected 1m sum, and the referee takes it over a "
              "stored inflated 5m",
              abs(s1 - BAR5[4]) < 1e-6 and g2 is not None and abs(g2[4] - BAR5[4]) < 1e-6, f"1m sum={s1} 5m={g2}")

        # V3 — a slice of a closed bar: another open, narrower range, less volume
        T3 = ms(11, 50)
        put(("QQQ", "5m", T3, 752.833, 752.95, 752.39, 752.91, 107877.0), now=ms(11, 54))
        seen.clear()
        put(("QQQ", "5m", T3, 752.635, 752.9191, 752.57, 752.91, 33808.0), now=ms(13, 0))
        g3 = get("QQQ", "5m", T3)
        check("V3 a 10-08-style slice of a closed bar is still refused (FEED.9 kept the stored bar)",
              g3 == (752.833, 752.95, 752.39, 752.91, 107877.0) and any(m.startswith("FEED.9:") for m in seen)
              and not any(m.startswith("FEED.11") for m in seen), f"{g3} {seen}")

        # V4 — forming: same OHLC, less volume, the minute not over
        T4 = ms(10, 10)
        put(("SOFI", "1m", T4) + OHLC + (50000.0,), now=ms(10, 10, 20))
        put(("SOFI", "1m", T4) + OHLC + (30000.0,), now=ms(10, 10, 40))
        check("V4 a forming bar with the same OHLC and less volume is still refused",
              abs(get("SOFI", "1m", T4)[4] - 50000.0) < 1e-6, f"{get('SOFI', '1m', T4)}")

        # V5 — closed, same OHLC, more volume: taken (9b)
        T5 = ms(10, 20)
        put(("SOFI", "1m", T5) + OHLC + (40000.0,), now=ms(10, 20, 50))
        put(("SOFI", "1m", T5) + OHLC + (45000.0,), now=ms(10, 22))
        check("V5 a closed bar's version with the same OHLC and more volume is taken as before",
              abs(get("SOFI", "1m", T5)[4] - 45000.0) < 1e-6, f"{get('SOFI', '1m', T5)}")

        # V6 — a 0-volume index
        T6 = ms(10, 30)
        put(("SPX", "1m", T6, 7300.0, 7301.0, 7299.0, 7300.5, 0.0), now=ms(10, 30, 50))
        seen.clear()
        put(("SPX", "1m", T6, 7300.0, 7301.0, 7299.0, 7300.5, 0.0), now=ms(10, 32))
        check("V6 a 0-volume index bar: the same OHLC at volume 0 is no correction (no FEED.11 line, bar unchanged)",
              get("SPX", "1m", T6) == (7300.0, 7301.0, 7299.0, 7300.5, 0.0) and not any(m.startswith("FEED.11") for m in seen),
              f"{get('SPX', '1m', T6)} {seen}")

        # V7 — a new volume of 0 / NULL
        T7 = ms(10, 40)
        put(("SOFI", "1m", T7) + OHLC + (40000.0,), now=ms(10, 40, 50))
        put(("SOFI", "1m", T7) + OHLC + (0.0,), now=ms(10, 42))
        v7a = get("SOFI", "1m", T7)[4]
        T7b = ms(10, 41)
        put(("SOFI", "1m", T7b) + OHLC + (40000.0,), now=ms(10, 41, 50))
        st.upsert_candles([("SOFI", "1m", T7b) + OHLC + (None,)])
        st.commit()
        v7b = get("SOFI", "1m", T7b)[4]
        check("V7 a new volume of 0 or NULL with the same OHLC keeps the stored volume (40,000) - FEED.11 does not take it",
              abs(v7a - 40000.0) < 1e-6 and (v7b is None or abs(v7b - 40000.0) < 1e-6) and v7b is not None and v7b > 0,
              f"0 -> {v7a}; NULL -> {v7b}")

        # V8 — one tick off
        T8 = ms(10, 50)
        put(("SOFI", "1m", T8) + OHLC + (INFL,), now=ms(10, 50, 50))
        put(("SOFI", "1m", T8, 12.71, 12.7201, 12.6698, 12.695, GOOD), now=ms(10, 52))
        check("V8 a version one tick off (high 12.7201) with less volume is refused: only the exact OHLC is a correction",
              abs(get("SOFI", "1m", T8)[4] - INFL) < 1e-6, f"{get('SOFI', '1m', T8)}")

        # V9 — 1d
        TD = ms(0, 0)
        put(("SOFI", "1d", TD, 12.8, 12.9, 12.5, 12.6, 9000000.0), now=ms(16, 30))
        seen.clear()
        put(("SOFI", "1d", TD, 12.8, 12.9, 12.5, 12.6, 8000000.0), now=ms(16, 40))
        check("V9 1d stays last-write-wins by the 9b rule (taken, and no FEED.11 line)",
              abs(get("SOFI", "1d", TD)[4] - 8000000.0) < 1e-6 and not any(m.startswith("FEED.11") for m in seen),
              f"{get('SOFI', '1d', TD)} {seen}")
    finally:
        cf._time = real_time
        lg.removeHandler(h)
    print()
    if FAILED:
        print(f"RED — {len(FAILED)} of {len(RAN)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} checks: a closed bar takes the vendor's volume correction, nothing else changes (V1-V9)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
