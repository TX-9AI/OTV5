#!/usr/bin/env python3
"""
tests/check_spy_ext_capture.py  v5.0
v5.0  2026-12-22  OTV5 r215 (CAP.13) — new. SPY's extended-hours 1m bars, captured every night on the SPX box by
      tools/capture_all.py candles-recent (v5.11), RECORDING ONLY, for lead L-112 (SPY's pre-market as the gap proxy for
      SPX's COMMIT.2 W). The operator, 2026-12-22: "Yes, collect & monitor, but don't propose a change until we have a
      verdict". This gate proves three things: SPY is captured on the SPX box only; nothing in the trading path reads it;
      the stored rows have the expected schema.

  X1  SPX box: candles-recent's LAST stream is ONE stream of ("SPY",) at 1m, 3 calendar days back, extended hours on,
      after the CONTEXT 1m RTH stream; it is the only stream with SPY at 1m extended (the earlier six are unchanged)
  X2  it lands at raw/candles_full/interval=1m_eth/sym=SPY/pulled=<day>_recent.csv.gz, the only 1m_eth object; SPY's
      1m RTH object (interval=1m) is still written beside it, and a 1m_eth object already in the store under another
      pulled= key survives byte-identical
  X3  SPX ONLY: a QQQ box, an NVDA box and the SPX box run with --symbols open no 1m_eth stream and write no 1m_eth
      object; OT_INSTRUMENT=SPXW counts as the SPX box
  X4  the real _candles asks DXLink for SPY 1m WITH extended_trading_hours=True from the 3-day start (a fake streamer
      records the subscribe call)
  X5  SCHEMA: the stored object is gzip CSV, header = every Candle field + source + pulled_at, one row per bar sorted by
      time, pre-market (04:00 and 08:00 ET), RTH (09:30) and after-hours (16:30 and 19:59 ET) bars all kept, OHLCV
      round-trips, source dxfeed_tastytrade
  X6  the 1m_eth stream refused twice for the session limit is retried and written; a run killed inside it has already
      written every earlier label (1d, 1d_eth, 1h, 5m, 1m)
  X7  THE LIVE FEED IS UNTOUCHED: data/candle_feed.py names no SPY route (no "SPY" / "SPY_EXT" / ETH_PROXY), so the SPX
      box's live DXLink subscription count is unchanged; s3_push uploads no SPY / SPY_EXT feed row from the SPX box
  X8  NOTHING IN THE TRADING PATH READS IT: no .py / .sh outside tools/capture_all.py and the two capture gates names
      1m_eth, ETH_PROXY, RECENT_ETH_PROXY or SPY_EXT; no module outside tools/ and tests/ imports tools.capture_all
      (import / import_module / run_module; warehouse/self_close.py only RUNS it as a process and retention_purge only
      purges its spool); ETH_PROXY is a code constant, not an env knob
"""
from __future__ import annotations

import asyncio
import csv
import gzip
import io
import os
import re
import sys
import tempfile
import types
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ET = ZoneInfo("America/New_York")

RAN, FAILED = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else f"  -- {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _files(exts=(".py", ".sh")):
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "venv", "__pycache__", "data", "logs", "node_modules")]
        for f in files:
            if f.endswith(exts):
                yield os.path.join(d, f)


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="spyext_")
    store = {}

    class S3:
        def put_object(self, **kw):
            store[kw["Key"]] = kw["Body"]

    b3 = types.ModuleType("boto3")
    b3.client = lambda *_a, **_k: S3()
    sys.modules["boto3"] = b3

    class FakeSession:
        async def _get(self, path, params=None):
            return {"items": [{"streamer-symbol": "/ESH27:XCME", "expiration-date": "2027-03-19", "active-month": True}]}

    opened = []
    ds = types.ModuleType("data.tasty_client")
    ds.get_session = lambda: FakeSession()
    sys.modules["data.tasty_client"] = ds

    import tools.capture_all as ca
    ca.SPOOL = os.path.join(tmp, "spool")
    ca._load_service_env = lambda: 0
    ca.streams_active = lambda: False
    ca.FUT_PRODUCTS = ("ES",)
    real_candles = ca._candles
    today = ca.et_now().date()

    def et_ms(h, m, day=today):
        return int(datetime(day.year, day.month, day.day, h, m, tzinfo=ET).timestamp() * 1000)

    eth_times = [et_ms(19, 59), et_ms(4, 0), et_ms(9, 30), et_ms(8, 0), et_ms(16, 30)]   # unsorted on purpose

    def bar(sym, t, px):
        d = {k: None for k in ca.CANDLE_FIELDS}
        d.update(event_symbol=f"{sym}{{=1m}}", time=t, open=px, high=px + 0.5, low=px - 0.5, close=px + 0.25,
                 volume=1000.0 + px, vwap=px + 0.1, count=7, sequence=0, event_flags=0, index=t << 22)
        return d

    async def fake_candles(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        opened.append((tuple(symbols), interval, since.date(), eth))
        if eth and interval == "1m":
            return {s: {t: bar(s, t, 600.0 + i) for i, t in enumerate(eth_times)} for s in symbols}
        return {s: {et_ms(10, 0): bar(s, et_ms(10, 0), 100.0)} for s in symbols}

    def run(argv, inst):
        os.environ["OT_INSTRUMENT"] = inst
        opened.clear()
        try:
            return ca.main(argv)
        except BaseException as exc:                              # noqa: BLE001
            return f"{type(exc).__name__}: {exc}"

    ca._candles = fake_candles

    # ── X1 / X2 ──
    seeded = {"raw/candles_full/interval=1m_eth/sym=SPY/pulled=2026-12-01_backfill.csv.gz": b"KEEP"}
    store.update(seeded)
    rc1 = run(["candles-recent"], "SPX")
    streams = list(opened)
    last = streams[-1] if streams else None
    eth1m = [o for o in streams if o[1] == "1m" and o[3] is True]
    check("X1 SPX box: the LAST stream is ONE stream of SPY at 1m, 3 days back, extended hours, after the CONTEXT 1m RTH "
          "stream; the earlier six unchanged",
          rc1 == 0 and len(streams) == 6 and last == (("SPY",), "1m", today - timedelta(days=3), True)
          and eth1m == [last] and streams[4][1] == "1m" and streams[4][3] is False and "SPY" in streams[4][0]
          and [(o[1], o[3]) for o in streams[:4]] == [("1d", False), ("1d", True), ("1h", False), ("5m", False)],
          f"rc={rc1} {[(len(o[0]), o[1], o[3]) for o in streams]} last={last}")
    k_eth = f"raw/candles_full/interval=1m_eth/sym=SPY/pulled={today}_recent.csv.gz"
    eth_keys = sorted(k for k in store if "/interval=1m_eth/" in k and k not in seeded)
    check("X2 SPY lands at raw/candles_full/interval=1m_eth/sym=SPY/pulled=<day>_recent.csv.gz (the only new 1m_eth "
          "object); SPY's 1m RTH object still written; an older 1m_eth object survives",
          eth_keys == [k_eth] and f"raw/candles_full/interval=1m/sym=SPY/pulled={today}_recent.csv.gz" in store
          and all(store.get(k) == v for k, v in seeded.items()), f"{eth_keys}")

    # ── X3 ──
    res3 = {}
    for inst, argv in (("QQQ", ["candles-recent"]), ("NVDA", ["candles-recent"]),
                       ("SPX", ["candles-recent", "--symbols", "SPX"])):
        store.clear()
        rc = run(argv, inst)
        res3[(inst, len(argv))] = (rc, [o for o in opened if o[3] is True and o[1] == "1m"],
                                   [k for k in store if "1m_eth" in k])
    store.clear()
    rc_w = run(["candles-recent"], "SPXW")
    spxw = opened[-1] if opened else None
    check("X3 SPX only: QQQ, NVDA and SPX --symbols open no 1m_eth stream and write no 1m_eth object; SPXW is the SPX box",
          all(v[0] == 0 and not v[1] and not v[2] for v in res3.values())
          and rc_w == 0 and spxw is not None and spxw[0] == ("SPY",) and spxw[3] is True and k_eth in store,
          f"{res3} spxw={spxw}")

    # ── X4: the real _candles asks for extended hours ──
    tt = types.ModuleType("tastytrade")
    dxf = types.ModuleType("tastytrade.dxfeed")
    subs = []

    class Candle:
        pass

    class FakeStreamer:
        def __init__(self, _session):
            self.n = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def subscribe_candle(self, symbols, interval, start_time=None, extended_trading_hours=False):
            subs.append((list(symbols), interval, start_time, extended_trading_hours))
            self.sym = symbols[0]

        async def get_event(self, _cls):
            await asyncio.sleep(0.01)
            self.n += 1
            c = Candle()
            for k in ca.CANDLE_FIELDS:
                setattr(c, k, None)
            c.event_symbol = self.sym + "{=1m}"
            c.time = eth_times[min(self.n, len(eth_times)) - 1]
            c.close = 600.0
            return c

    tt.DXLinkStreamer = FakeStreamer
    dxf.Candle = Candle
    sys.modules["tastytrade"], sys.modules["tastytrade.dxfeed"] = tt, dxf

    async def short_real(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        return await real_candles(_s, symbols, interval, since, idle_s=0.2, max_s=3.0, eth=eth)
    ca._candles = short_real
    store.clear()
    rc4 = run(["candles-recent"], "SPX")
    s4 = subs[-1] if subs else None
    check("X4 the real _candles subscribes SPY 1m with extended_trading_hours=True from the 3-day start",
          rc4 == 0 and s4 is not None and s4[0] == ["SPY"] and s4[1] == "1m" and s4[3] is True
          and s4[2].date() == today - timedelta(days=3) and k_eth in store
          and sum(1 for s in subs if s[3] is True and s[1] == "1m") == 1, f"rc={rc4} {s4}")
    ca._candles = fake_candles

    # ── X5: schema ──
    store.clear()
    run(["candles-recent"], "SPX")
    ok5, det5 = False, ""
    try:
        rows = list(csv.reader(io.StringIO(gzip.decompress(store[k_eth]).decode())))
        head, body = rows[0], rows[1:]
        times = [int(r[head.index("time")]) for r in body]
        tod = [datetime.fromtimestamp(t / 1000, ET).strftime("%H:%M") for t in times]
        first = body[tod.index("08:00")]
        ok5 = (head == ca.CANDLE_FIELDS + ["source", "pulled_at"] and len(body) == len(eth_times)
               and times == sorted(eth_times) and tod == ["04:00", "08:00", "09:30", "16:30", "19:59"]
               and all(r[head.index("event_symbol")] == "SPY{=1m}" for r in body)
               and all(r[head.index("source")] == "dxfeed_tastytrade" for r in body)
               and float(first[head.index("open")]) == 603.0 and float(first[head.index("high")]) == 603.5
               and float(first[head.index("low")]) == 602.5 and float(first[head.index("close")]) == 603.25
               and float(first[head.index("volume")]) == 1603.0
               and all(len(r) == len(head) for r in body))
        det5 = f"head={head} tod={tod}"
    except Exception as exc:                                      # noqa: BLE001
        det5 = f"{type(exc).__name__}: {exc}"
    check("X5 schema: gzip CSV, every Candle field + source + pulled_at, one row per bar sorted by time, pre-market / RTH "
          "/ after-hours all kept, OHLCV round-trips", ok5, det5)

    # ── X6 ──
    tries = {"n": 0}

    async def refuse_eth(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if eth and interval == "1m" and tries["n"] < 2:
            tries["n"] += 1
            raise ExceptionGroup("unhandled errors in a TaskGroup", [RuntimeError(
                "Fatal streamer error: The number of user sessions has exceeded the configured limit, user=x")])
        return await fake_candles(_s, symbols, interval, since, idle_s=idle_s, eth=eth)

    async def dies_eth(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if eth and interval == "1m":
            raise KeyboardInterrupt("killed in the 1m_eth stream")
        return await fake_candles(_s, symbols, interval, since, idle_s=idle_s, eth=eth)
    real_rs = ca.RECENT_RETRY_S
    ca.RECENT_RETRY_S = 0.01
    ca._candles = refuse_eth
    store.clear()
    rc6a = run(["candles-recent"], "SPX")
    a6 = rc6a == 0 and tries["n"] == 2 and k_eth in store
    ca._candles = dies_eth
    store.clear()
    rc6b = run(["candles-recent"], "SPX")
    labels6 = sorted({re.search(r"interval=([^/]+)/", k).group(1) for k in store})
    ca._candles = fake_candles
    ca.RECENT_RETRY_S = real_rs
    check("X6 the 1m_eth stream refused twice for the session limit is retried and written; a run killed in it has "
          "already written 1d, 1d_eth, 1h, 5m and 1m",
          a6 and isinstance(rc6b, str) and "KeyboardInterrupt" in rc6b
          and labels6 == ["1d", "1d_eth", "1h", "1m", "5m"], f"a={a6} tries={tries} rc={rc6b} {labels6}")

    # ── X7: the live feed is untouched ──
    cf = open(os.path.join(ROOT, "data", "candle_feed.py")).read()
    code_cf = "\n".join(l.split("#", 1)[0] for l in cf.splitlines())
    import warehouse.s3_push as sp
    check("X7 the live feed is untouched: candle_feed names no SPY route (live subscription count unchanged); s3_push "
          "uploads no SPY / SPY_EXT feed row from the SPX box",
          not re.search(r"""["']SPY(_EXT)?["']|ETH_PROXY|1m_eth""", code_cf)
          and not sp.allowed_symbol("SPY_EXT", "SPX") and not sp.allowed_symbol("SPY", "SPX")
          and sp.allowed_symbol("SPX_EXT", "SPX"), "")

    # ── X8: nothing in the trading path reads it ──
    mine = {os.path.join(ROOT, p) for p in ("tools/capture_all.py", "tests/check_spy_ext_capture.py",
                                             "tests/check_capture_all.py")}
    pat = re.compile(r"1m_eth|ETH_PROXY|SPY_EXT")
    named = [os.path.relpath(p, ROOT) for p in _files() if p not in mine and pat.search(open(p, errors="ignore").read())]
    imp = re.compile(r"^\s*(?:from\s+tools(?:\.capture_all|\s+import\s+[^\n]*\bcapture_all\b)|import\s+tools\.capture_all)",
                     re.M)
    importers = [os.path.relpath(p, ROOT) for p in _files((".py",))
                 if not os.path.relpath(p, ROOT).startswith(("tests" + os.sep, "tools" + os.sep))
                 and (imp.search(open(p, errors="ignore").read())
                      or re.search(r"""import_module\(\s*["']tools\.capture_all|run_module\(\s*["']tools\.capture_all""",
                                   open(p, errors="ignore").read()))]
    src = open(os.path.join(ROOT, "tools", "capture_all.py")).read()
    knob = re.search(r"ETH_PROXY\s*=.*environ|RECENT_ETH_PROXY\s*=.*environ", src)
    sc = open(os.path.join(ROOT, "warehouse", "self_close.py")).read()
    check("X8 nothing in the trading path reads it: 1m_eth / ETH_PROXY / SPY_EXT named only by capture_all and its gates; "
          "capture_all imported by no module outside tools/ and tests/ (self_close only runs it); not an env knob",
          not named and not importers and not knob and not imp.search(sc)
          and ca.ETH_PROXY == ("SPY",) and ca.RECENT_ETH_PROXY == (("1m", 3, True, "1m_eth"),),
          f"named={named} importers={importers} knob={bool(knob)}")

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} of {len(RAN)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
