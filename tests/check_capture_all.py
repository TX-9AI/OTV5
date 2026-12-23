#!/usr/bin/env python3
"""
tests/check_capture_all.py  v5.11
v5.11 2026-12-22  OTV5 r215 (CAP.13) — re-pinned, none dropped: M1 now expects SIX streams on the SPX box - the four RECENT,
      the CONTEXT 1m RTH stream (assertions on it unchanged), then r215's SPY 1m extended-hours stream (proved in full by
      tests/check_spy_ext_capture.py X1-X8); C1's allow-list adds that gate (it names raw/candles_full).
v5.10 2026-11-27  OTV5 r167 (CAP.12) — a run the takedown stops says how far it got, and the next one starts there; the
      spool race; IGV. P1 a REAL kill (SIGKILL, in a child process, inside the 1m series' second chunk) leaves the run's one
      manifest "partial" with chunks_done / planned, the finished series and the contracts still owed per (series, day)
      exactly as the state file on disk records them; P2 the next run asks only what is owed (the 1m contracts already
      written are never asked again; 5m..1d whole), ends "complete", and a third run asks nothing; P3 a cut run resumed the
      next night with a new day owed asks the old remainder and the new day together, since = the earliest day still
      owing; P4 a non-session error ends the record "partial" with the error named and is still raised; P5 a state file
      without "part" (r166's shape) plans exactly as r166 did; P6 the spool race: a spool file removed by another
      process before spool_put's own remove (and in flush_spool) is not an error, 400 puts against a concurrent flush
      with no age guard do not crash, the temp name carries the pid and another writer's temp is never touched; P7
      flush_spool leaves a file younger than FLUSH_MIN_AGE_S, takes an older one; P8 one manifest key per run, status
      started -> partial ... -> complete, "series" and "contracts_served" kept for older readers; P9 IGV in CONTEXT (the
      SPX box's metrics / events / candles-recent symbols and its 1m stream), not in FEED_1M. S1 re-pointed: flush re-puts
      a file older than FLUSH_MIN_AGE_S.
v5.9  2026-11-20  OTV5 r134 (CAP.9) — the CONTEXT symbols' 1m bars every night: M1 on the SPX box candles-recent opens the
      four RECENT streams exactly as before and then ONE 1m RTH stream, 5 days back, for CONTEXT minus FEED_1M (SPY in it;
      VIX, QQQ, SPX and the futures not); M2 it writes raw/candles_full/interval=1m/sym=SPY/pulled=<day>_recent.csv.gz and
      every object already there (the 11-10 _park pull, a same-day backfill, _hunt, a _tag backfill) survives byte-identical;
      M3 off the SPX box, or with --symbols, no 1m stream; M4 the 1m stream refused for the session limit is retried and
      written, any other error in it leaves the four lookbacks written; M5 `candles --tag backfill` writes
      pulled=<day>_backfill, a bad or reserved tag (recent / opt) is refused before any session; M6 nothing else moved
      (RECENT, the OPT_* constants and _pull_retrying's option-candles defaults are r133's).
v5.8  2026-11-10  OTV5 r106 (CAP.8) — B2 a by-type chain batch refused twice is asked again and served (batches_retried,
      errors kept); B3 a batch failing every attempt counts once in batches_failed, the rest kept.
v5.7  2026-11-09  OTV5 r105 (CAP.7) — O4 one stream per box (OPT_STREAMS = 1: the session limit is shared by 14 boxes);
      O9 a stream refused for the user-session limit (nested in an ExceptionGroup, as the streamer raises it) is retried
      and the run completes; any other error is not retried.
v5.6  2026-11-09  OTV5 r104 (CAP.7) — option-candles: O1 OCC -> streamer symbols; O2 the front chain from the bot's own
      snapshot, strikes within 15%, a day with none skipped; O3 NO-OVERWRITE: it writes pulled=<day>_opt only, never the
      backfill's pulled=<day> or candles-recent's _recent (a backfill object in the store survives byte-identical);
      O4 CHUNKING: never more than OPT_CHUNK symbols per stream and never more than OPT_STREAMS streams at once; O5 the
      series in perishability order, the quote candles asked as "1m,price=bid/ask/mark"; O6 resume per (day, series):
      a run killed mid-series keeps the finished series done and the next run asks only what is owed; O7 refuses while
      a unit is active, and writes a run manifest; O8 every stream of a run in ONE event loop.
v5.5  2026-11-08  OTV5 r102 (CAP.6) — I1: a live market's endless updates of the forming bar do not hold a pull open (the
      real _candles against a fake streamer: 3 history bars then updates of the last one forever -> ends after idle_s).
v5.4  2026-11-08  OTV5 r101 (CAP.6) — L3: each lookback is written as soon as its stream ends (a run killed during the 5m
      stream has already written 1d, 1d_eth and 1h).
v5.3  2026-11-08  OTV5 r100 (CAP.6) — L2: candles-recent and candles never share a key (r98-r99 did, and the first live
      candles-recent run overwrote 36 backfill objects); L1 now expects the _recent suffix.
v5.2  2026-11-08  OTV5 r99 (CAP.6) — measured on the fleet: candles-recent needs candle-feed stopped too (G1), it has no
      timer any more (C3/T1 back to the three REST timers, plus the r98 unit removed), and the front-futures lookup runs in
      the streams' own event loop (F1 pick_front + the async lookup; W1 fails if tasty_client.run_async is used).
v5.1  2026-11-08  OTV5 r98 (CAP.6) — candles-recent: C3/T1 re-stated for the fourth timer (it opens a stream, so it must
      refuse while optionsbot is active: G1); L1 the lookback windows and labels (1d / 1d_eth / 1h / 5m, the extended-hours
      daily asked with extended_trading_hours=True); F1 front-month futures from /instruments/futures; W1 the SPX box adds
      CONTEXT + futures; C1 allows warehouse/self_close.py, which RUNS the tool (it reads nothing it records).
v5.0  2026-11-08  OTV5 r94 (CAP.1) — new. tools/capture_all.py records everything TastyTrade serves that the feed does
      not keep, into the warehouse; deploy/install_capture_timer.sh schedules it; retention_purge v5.3 purges its spool.
      The operator, 2026-11-08: "If they offer it, we better be downloading it. Non-negotiable."

  C1  RECORDING ONLY, inbound: no module outside tools/capture_all.py (and this gate / the file map) names capture_all,
      capture_spool, or the new warehouse prefixes, so no trading code path can read what it records
  C2  RECORDING ONLY, outbound: capture_all imports nothing from strategy/, execution/, risk/, derived/, main or config
      (its only repo import is data.tasty_client)
  C3  REST only in the scheduled modes: the timer runs metrics / chain / events; DXLinkStreamer appears only in _candles
  S1  spool_put: a successful PUT deletes the spool file; a failing PUT keeps it and returns KEPT; flush re-puts it
  S2  dry run PUTs nothing and leaves nothing in the spool
  K1  keys: metrics -> raw/market_metrics/dt=<ET day>/sym=<box>/HHMMSS.json.gz; chain -> raw/chain_rest/...; the chain
      listing -> raw/chain_listing/...; events -> raw/corporate_events/kind=/sym=/pulled=
  K2  the RAW response is stored whole: a field TastyTrade adds tomorrow survives the round trip (no model, no column list)
  B1  chain batches are at most 100 symbols (the by-type combined limit) and every option of every expiry is asked
  B2  (r106) a by-type batch refused (here twice) is asked again after CHAIN_RETRY_S x attempt; meta keeps batches_retried
      and errors (text -> count). B3 a batch failing every attempt counts once in batches_failed; the others are kept.
      when --max-dte is not given; --max-dte drops only the later expiries
  T1  the installer writes three timers at the documented times (REST modes), MemoryMax and idle IO set, and removes
      r98's optbot-capture-candles-recent unit where present
  G1  candles-recent refuses (no session opened) while optionsbot or candle-feed is active; unknown counts as active
  L1  candles-recent asks 1d (21 d), 1d extended hours (21 d, label 1d_eth), 1h (5 d), 5m (3 d), one stream at a time,
      and files each under raw/candles_full/interval=<label>/
  L2  candles-recent writes pulled=<day>_recent.csv.gz and `candles` pulled=<day>.csv.gz: a lookback never replaces a
      same-day history
  L3  each interval is written when its stream ends: a run that dies in the 5m stream keeps 1d, 1d_eth and 1h
  I1  the real _candles ends idle_s after the last NEW bar even while updates of a known bar keep arriving (a live
      market), with the newest version of that bar kept
  F1  pick_front / _front_futures: the active-month contract per product, else the nearest; none -> skipped, not guessed
  W1  on the SPX box candles-recent adds CONTEXT and the front futures (looked up in the same loop); elsewhere only its own
  O1-O8  option-candles (v5.6): see the v5.6 line above
  M1-M6  candles-recent 1m for CONTEXT (v5.9): see the v5.9 line above
  P1-P9  option-candles progress, the spool race and IGV (v5.10): see the v5.10 line above
  R1  retention_purge: spool files older than 3 days are counted (dry) / removed (apply); fresh files and dirs untouched
"""
from __future__ import annotations

import gzip
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

RAN, FAILED = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(("PASS " if ok else "FAIL ") + name + ("" if ok or not detail else f"  -- {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _py_files():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in (".git", "venv", "__pycache__", "data", "logs", "node_modules")]
        for f in files:
            if f.endswith((".py", ".sh")):
                yield os.path.join(d, f)


def main() -> int:
    import tools.capture_all as ca

    # ── C1 / C2 / C3 ──
    allowed = {os.path.join(ROOT, p) for p in ("tools/capture_all.py", "tests/check_capture_all.py",
                                                "tests/gen_file_map.py", "deploy/install_capture_timer.sh",
                                                "warehouse/retention_purge.py", "setup_ec2.sh",
                                                "warehouse/self_close.py",
                                                "tests/check_bootstrap.py",
                                                "tests/check_spy_ext_capture.py")}       # r215 (CAP.13)
    pat = re.compile(r"capture_all|capture_spool|raw/market_metrics|raw/chain_rest|raw/chain_listing|"
                     r"raw/corporate_events|raw/candles_full|raw/option_candles_runs")
    hits = [os.path.relpath(p, ROOT) for p in _py_files() if p not in allowed and pat.search(open(p, errors="ignore").read())]
    check("C1 recording only: nothing else in the tree names capture_all, its spool or its prefixes", not hits, str(hits))
    src = open(os.path.join(ROOT, "tools", "capture_all.py")).read()
    imps = re.findall(r"^\s*(?:from|import)\s+([\w.]+)", src, re.M)
    bad = [i for i in imps if i.split(".")[0] in ("strategy", "execution", "risk", "derived", "main", "config",
                                                  "warehouse", "database", "notifications", "analysis")]
    repo = [i for i in imps if i.split(".")[0] in ("data",)]
    check("C2 capture_all imports no trading code (only data.tasty_client)", not bad and set(repo) <= {"data.tasty_client"},
          f"bad={bad} repo={repo}")
    inst = open(os.path.join(ROOT, "deploy", "install_capture_timer.sh")).read()
    dx_where = [m.start() for m in re.finditer(r"DXLinkStreamer", src)]
    cand_s, cand_e = src.index("async def _candles"), src.index("def do_candles")
    check("C3 timer modes are metrics/chain/events only; DXLink appears only inside _candles",
          'MODES="metrics chain events"' in inst and "candles" not in inst.split("MODES=")[1].split("\n")[0]
          and all(cand_s <= w < cand_e for w in dx_where[1:]) and dx_where,
          f"dx at {dx_where}")

    # ── S1 / S2 ──
    tmp = tempfile.mkdtemp()
    ca.SPOOL = os.path.join(tmp, "spool")
    puts = []

    class OK:
        def put_object(self, **kw):
            puts.append(kw["Key"])

    class Bad:
        def put_object(self, **kw):
            raise OSError("no s3")

    fake = types.ModuleType("boto3")
    sys.modules["boto3"] = fake
    fake.client = lambda *_a, **_k: OK()
    r1 = ca.spool_put("raw/x/a.json.gz", b"abc", False)
    left1 = os.listdir(ca.SPOOL)
    fake.client = lambda *_a, **_k: Bad()
    r2 = ca.spool_put("raw/x/b.json.gz", b"abc", False)
    left2 = os.listdir(ca.SPOOL)
    fake.client = lambda *_a, **_k: OK()
    age = getattr(ca, "FLUSH_MIN_AGE_S", 300)              # (getattr: this gate also reads r166's tree, red, not a crash)
    for f in os.listdir(ca.SPOOL):                          # v5.10: flush takes a file older than FLUSH_MIN_AGE_S
        os.utime(os.path.join(ca.SPOOL, f), (time.time() - age - 5,) * 2)
    n = ca.flush_spool(False)
    check("S1 PUT ok deletes; PUT fail keeps (KEPT); flush re-puts (older than FLUSH_MIN_AGE_S) and empties",
          r1 == "PUT" and left1 == [] and r2 == "KEPT" and len(left2) == 1 and n == 1
          and os.listdir(ca.SPOOL) == [] and puts == ["raw/x/a.json.gz", "raw/x/b.json.gz"], f"{r1} {r2} {n} {puts}")
    puts.clear()
    r3 = ca.spool_put("raw/x/c.json.gz", b"abc", True)
    check("S2 dry run PUTs nothing, leaves nothing", r3 == "DRY" and not puts and os.listdir(ca.SPOOL) == [])

    # ── K1 / K2 / B1 with a fake session ──
    calls = []
    chain = {"items": [{"expirations": [
        {"expiration-date": "2026-11-09", "strikes": [{"call": f"C{i}", "put": f"P{i}"} for i in range(120)]},
        {"expiration-date": "2027-12-17", "strikes": [{"call": f"LC{i}", "put": f"LP{i}"} for i in range(30)]}]}]}

    def fake_get(_s, path, params=None):
        calls.append((path, params))
        if path.startswith("/option-chains/"):
            return chain
        if path == "/market-data/by-type":
            syms = next(iter(params.values()))
            return {"items": [{"symbol": s, "open-interest": 7, "brand-new-field": {"x": 1}} for s in syms]}
        if path == "/market-metrics":
            return {"items": [{"symbol": "SPX", "implied-volatility-index-rank": "0.3", "future-field": 42}]}
        if "historic-corporate-events" in path:
            return {"items": [{"occurred-date": "2026-01-01"}]}
        return {"risk-free-rate": "0.04"}

    ca._get = fake_get
    ca.PAUSE_S = 0
    os.environ["OT_INSTRUMENT"] = "SPX"
    fake.client = lambda *_a, **_k: OK()
    stored = {}

    class Keep:
        def put_object(self, **kw):
            stored[kw["Key"]] = json.loads(gzip.decompress(kw["Body"]))

    fake.client = lambda *_a, **_k: Keep()
    ca.do_metrics(None, ["SPX"], False)
    ca.do_chain(None, ["SPX"], None, False)
    ca.do_events(None, ["SPX", "AMZN"], False)
    keys = sorted(stored)
    day = ca.et_now().date()
    k_ok = (any(re.fullmatch(rf"raw/market_metrics/dt={day}/sym=SPX/\d{{6}}\.json\.gz", k) for k in keys)
            and any(re.fullmatch(rf"raw/chain_rest/dt={day}/sym=SPX/\d{{6}}\.json\.gz", k) for k in keys)
            and f"raw/chain_listing/dt={day}/sym=SPX/chain.json.gz" in keys
            and f"raw/corporate_events/kind=earnings/sym=AMZN/pulled={day}.json.gz" in keys
            and f"raw/corporate_events/kind=dividends/sym=AMZN/pulled={day}.json.gz" in keys
            and not any("sym=SPX/pulled" in k and "corporate" in k and "risk_free" not in k for k in keys))
    check("K1 warehouse keys per mode (an index has no earnings/dividends)", k_ok, str(keys))
    m = next(v for k, v in stored.items() if "market_metrics" in k)
    ch = next(v for k, v in stored.items() if "chain_rest" in k)
    check("K2 raw stored whole: unknown fields survive (metrics future-field, by-type brand-new-field)",
          m["response"]["items"][0].get("future-field") == 42
          and ch["options"][0].get("brand-new-field") == {"x": 1} and m["meta"]["source"] == "tastytrade")
    bt = [p for path, p in calls if path == "/market-data/by-type" and "equity-option" in p]
    asked = [s for p in bt for s in p["equity-option"]]
    check("B1 batches <= 100 and every option of every expiry asked",
          all(len(p["equity-option"]) <= 100 for p in bt) and len(asked) == 300 and len(set(asked)) == 300
          and ch["meta"]["asked"] == 300 and len(ch["options"]) == 300, f"{len(asked)} batches={len(bt)}")
    calls.clear()
    stored.clear()
    ca.do_chain(None, ["SPX"], 45, False)
    asked45 = [s for path, p in calls if path == "/market-data/by-type" and "equity-option" in p for s in p["equity-option"]]
    check("B1b --max-dte 45 drops only the 2027 expiry", len(asked45) == 240 and not any(s.startswith("L") for s in asked45),
          str(len(asked45)))

    # ── B2 / B3 (r106, CAP.8): a failed by-type batch is asked again; one that keeps failing is counted and its error kept ──
    ca.CHAIN_RETRY_S = 0
    _base_get = ca._get
    _seen = {}

    def flaky_get(session, path, params=None):
        if path == "/market-data/by-type" and "equity-option" in (params or {}):
            first = params["equity-option"][0]
            _seen[first] = _seen.get(first, 0) + 1
            if _seen[first] <= 2:                                     # every batch refused twice, then served
                raise RuntimeError("429 Too Many Requests")
        return _base_get(session, path, params)

    ca._get = flaky_get
    stored.clear()
    ca.do_chain(None, ["SPX"], None, False)
    chf = next(v for k, v in stored.items() if "chain_rest" in k)
    check("B2 a batch refused twice is asked again and served: all 300 options kept, batches_failed 0, the retries and the "
          "error text recorded",
          len(chf["options"]) == 300 and chf["meta"]["batches_failed"] == 0 and chf["meta"]["batches_retried"] == 6
          and chf["meta"]["errors"] == {"RuntimeError: 429 Too Many Requests": 6},
          json.dumps(chf["meta"])[:300])

    def dead_get(session, path, params=None):
        if path == "/market-data/by-type" and "equity-option" in (params or {}) and params["equity-option"][0] == _first:
            raise RuntimeError("400 bad batch")
        return _base_get(session, path, params)

    _first = sorted(_seen)[0]
    ca._get = dead_get
    stored.clear()
    ca.do_chain(None, ["SPX"], None, False)
    chd = next(v for k, v in stored.items() if "chain_rest" in k)
    check("B3 a batch that fails every attempt is counted once in batches_failed after CHAIN_RETRIES retries; the rest kept",
          chd["meta"]["batches_failed"] == 1 and chd["meta"]["batches_retried"] == ca.CHAIN_RETRIES
          and chd["meta"]["errors"] == {"RuntimeError: 400 bad batch": ca.CHAIN_RETRIES + 1} and len(chd["options"]) == 200,
          json.dumps(chd["meta"])[:300])
    ca._get = _base_get

    # ── T1 ──
    cal = re.findall(r"([\w-]+)\)\s+printf '([^']*)'", inst)
    times = {k: re.findall(r"(\d\d:\d\d):00", v) for k, v in cal}
    check("T1 three timers at 09:38/15:52, 09:42/12:30/16:15, 16:25; idle IO, MemoryMax; r98's candles-recent unit "
          "is removed where present",
          times == {"metrics": ["09:38", "15:52"], "chain": ["09:42", "12:30", "16:15"], "events": ["16:25"]}
          and "IOSchedulingClass=idle" in inst and "MemoryMax=" in inst
          and 'RETIRED="candles-recent"' in inst and 'rm -f "/etc/systemd/system/optbot-capture-$m.timer"' in inst,
          str(times))

    # ── G1 / L1 / F1 / W1 ──
    import asyncio
    opened = []

    async def fake_candles(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        opened.append((tuple(symbols), interval, since.date(), eth))
        return {sym: {1793836800000: {k: (sym if k == "event_symbol" else 1793836800000 if k == "time" else 1.0)
                                      for k in ca.CANDLE_FIELDS}} for sym in symbols}

    fut = {"ES": {"items": [{"streamer-symbol": "/ESU26:XCME", "expiration-date": "2026-09-18"},
                            {"streamer-symbol": "/ESH27:XCME", "expiration-date": "2027-03-19"},
                            {"streamer-symbol": "/ESZ26:XCME", "expiration-date": "2026-12-18", "active-month": True}]},
           "NQ": {"items": [{"streamer-symbol": "/NQZ26:XCME", "expiration-date": "2026-12-18"},
                            {"streamer-symbol": "/NQH27:XCME", "expiration-date": "2027-03-19"}]},
           "XX": {"items": []}}

    class FakeSession:
        loops = []

        async def _get(self, path, params=None):
            FakeSession.loops.append(asyncio.get_running_loop())
            return fut.get(params["product-code[]"][0], {"items": []}) if path == "/instruments/futures" else {}

    real_candles, real_active = ca._candles, ca.streams_active
    ca._candles = fake_candles
    raw_store = {}

    class Keep2:
        def put_object(self, **kw):
            raw_store[kw["Key"]] = kw["Body"]

    fake.client = lambda *_a, **_k: Keep2()
    ds = types.ModuleType("data.tasty_client")
    ds.get_session = lambda: opened.append("SESSION") or FakeSession()
    ds.run_async = lambda c: (_ for _ in ()).throw(AssertionError("run_async used: a second event loop"))
    sys.modules["data.tasty_client"] = ds
    ca._load_service_env = lambda: 0
    os.environ["OT_INSTRUMENT"] = "NVDA"
    ca.streams_active = lambda: True
    rc_g = ca.main(["candles-recent"])
    g_refused = rc_g == 0 and opened == []
    real_sub = subprocess.run

    def units(active):
        return lambda cmd, **k: types.SimpleNamespace(stdout="active\n" if cmd[-1] in active else "inactive\n")
    try:
        subprocess.run = units({"candle-feed"})
        feed_only = real_active() is True
        subprocess.run = units({"optionsbot"})
        bot_only = real_active() is True
        subprocess.run = units(set())
        neither = real_active() is False
        subprocess.run = lambda *a, **k: (_ for _ in ()).throw(OSError("no systemctl"))
        unknown_active = real_active() is True
    finally:
        subprocess.run = real_sub
    check("G1 candles-recent refuses while optionsbot OR candle-feed is active (no session opened); both stopped runs; "
          "unknown counts as active",
          g_refused and feed_only and bot_only and neither and unknown_active,
          f"rc={rc_g} opened={opened} feed={feed_only} bot={bot_only} neither={neither} unknown={unknown_active}")
    ca.streams_active = lambda: False
    opened.clear()
    raw_store.clear()
    rc_l = ca.main(["candles-recent"])
    want = [(("NVDA",), "1d", 21, False), (("NVDA",), "1d", 21, True), (("NVDA",), "1h", 5, False),
            (("NVDA",), "5m", 3, False)]
    today = ca.et_now().date()
    got_l = [(o[0], o[1], (today - o[2]).days, o[3]) for o in opened if o != "SESSION"]
    labels = sorted(re.search(r"interval=([^/]+)/", k).group(1) for k in raw_store)
    check("L1 lookbacks 1d/1d_eth 21d, 1h 5d, 5m 3d (eth only for 1d_eth), filed per label; NVDA only off the SPX box (W1)",
          rc_l == 0 and got_l == want and labels == ["1d", "1d_eth", "1h", "5m"]
          and all(f"/sym=NVDA/pulled={today}_recent.csv.gz" in k for k in raw_store), f"{got_l} {labels}")
    recent_keys = set(raw_store)
    raw_store.clear()
    rc_c = ca.main(["candles", "--symbols", "NVDA", "--interval", "1d", "--since", "2023-01-01"])
    hist_keys = set(raw_store)
    check("L2 a lookback never shares a key with a same-day history (candles-recent _recent, candles plain)",
          rc_c == 0 and hist_keys == {f"raw/candles_full/interval=1d/sym=NVDA/pulled={today}.csv.gz"}
          and not (hist_keys & recent_keys) and f"raw/candles_full/interval=1d/sym=NVDA/pulled={today}_recent.csv.gz"
          in recent_keys, f"hist={hist_keys} recent={sorted(recent_keys)[:2]}")
    async def dies_at_5m(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if interval == "5m":
            raise KeyboardInterrupt("killed during the 5m stream")
        return await fake_candles(_s, symbols, interval, since, eth=eth)
    ca._candles = dies_at_5m
    raw_store.clear()
    try:
        ca.main(["candles-recent"])
        died = False
    except KeyboardInterrupt:
        died = True
    labels3 = sorted(re.search(r"interval=([^/]+)/", k).group(1) for k in raw_store)
    check("L3 a run killed in the 5m stream has already written 1d, 1d_eth and 1h",
          died and labels3 == ["1d", "1d_eth", "1h"], f"died={died} {labels3}")
    ca._candles = fake_candles
    picks = [ca.pick_front(fut[p]["items"]) for p in ("ES", "NQ", "XX")]
    FakeSession.loops.clear()
    ff = asyncio.run(ca._front_futures(FakeSession(), ("ES", "NQ", "XX")))
    check("F1 front futures: active-month wins, else the nearest expiry; a product with none is skipped",
          picks == ["/ESZ26:XCME", "/NQZ26:XCME", None] and ff == ["/ESZ26:XCME", "/NQZ26:XCME"], f"{picks} {ff}")
    os.environ["OT_INSTRUMENT"] = "SPX"
    ca.FUT_PRODUCTS = ("ES",)
    real_ff = ca._front_futures
    ca._front_futures = lambda s, products=("ES",): real_ff(s, products)
    opened.clear()
    FakeSession.loops.clear()
    rc_w = ca.main(["candles-recent"])
    syms_spx = next((o[0] for o in opened if o != "SESSION"), ())
    check("W1 the SPX box adds CONTEXT and the front futures, looked up inside the streams' own event loop",
          rc_w == 0 and syms_spx[:1] == ("SPX",) and set(ca.CONTEXT) <= set(syms_spx) and "/ESZ26:XCME" in syms_spx
          and len(FakeSession.loops) == 1, f"rc={rc_w} {syms_spx} loops={len(FakeSession.loops)}")

    # ── M1-M6 (v5.9): the CONTEXT symbols' 1m, on the SPX box only, under a key nothing else writes ──
    def _main(argv):
        try:
            return ca.main(argv)
        except BaseException as exc:                       # noqa: BLE001 - an older tool may not know the flag
            return f"{type(exc).__name__}: {exc}"
    streams_w = [o for o in opened if o != "SESSION"]
    ctx_want = tuple(c for c in ca.CONTEXT if c not in ("VIX", "QQQ"))
    first4 = [(o[1], (today - o[2]).days, o[3]) for o in streams_w[:4]]
    m1_last = streams_w[4] if len(streams_w) > 4 else None
    check("M1 SPX box: the four RECENT streams unchanged (same symbols each), then ONE 1m RTH stream 5 days back for "
          "CONTEXT minus VIX/QQQ (SPY in; SPX and futures out); r215: then SPY's 1m_eth stream (check_spy_ext_capture)",
          len(streams_w) == 6 and streams_w[5][0] == ("SPY",) and first4 == [("1d", 21, False), ("1d", 21, True), ("1h", 5, False), ("5m", 3, False)]
          and len({o[0] for o in streams_w[:4]}) == 1 and m1_last is not None and m1_last[1] == "1m"
          and (today - m1_last[2]).days == 5 and m1_last[3] is False and m1_last[0] == ctx_want and "SPY" in m1_last[0]
          and not any(x in m1_last[0] for x in ("SPX", "VIX", "QQQ", "/ESZ26:XCME")),
          f"{[(o[1], len(o[0])) for o in streams_w]} last={m1_last}")
    seeded = {"raw/candles_full/interval=1m/sym=SPY/pulled=2026-11-10_park.csv.gz": b"PARK",
              f"raw/candles_full/interval=1m/sym=SPY/pulled={today}.csv.gz": b"BACKFILL",
              f"raw/candles_full/interval=1m/sym=SPY/pulled={today}_backfill.csv.gz": b"TAGGED",
              "raw/candles_full/interval=1m/sym=SPY/pulled=2026-11-11_hunt.csv.gz": b"HUNT",
              f"raw/candles_full/interval=1m/sym=.SPY{today:%y%m%d}C600/pulled={today}_opt.csv.gz": b"OPT"}
    raw_store.clear()
    raw_store.update(seeded)
    opened.clear()
    rc_m2 = _main(["candles-recent"])
    new_1m = sorted(k for k in raw_store if k not in seeded and "/interval=1m/" in k)
    check("M2 SPY 1m lands at raw/candles_full/interval=1m/sym=SPY/pulled=<day>_recent.csv.gz; the 11-10 _park pull, a "
          "same-day backfill, a _backfill tag, _hunt and _opt objects survive byte-identical",
          rc_m2 == 0 and all(raw_store.get(k) == v for k, v in seeded.items())
          and f"raw/candles_full/interval=1m/sym=SPY/pulled={today}_recent.csv.gz" in new_1m
          and len(new_1m) == len(ctx_want) and all(k.endswith(f"pulled={today}_recent.csv.gz") for k in new_1m),
          f"rc={rc_m2} new={len(new_1m)} {new_1m[:2]}")
    opened.clear()
    rc_m3a = _main(["candles-recent", "--symbols", "SPX"])
    m3a = [o[1] for o in opened if o != "SESSION"]
    os.environ["OT_INSTRUMENT"] = "NVDA"
    opened.clear()
    rc_m3b = _main(["candles-recent"])
    m3b = [o[1] for o in opened if o != "SESSION"]
    os.environ["OT_INSTRUMENT"] = "SPX"
    check("M3 no 1m stream off the SPX box (its own symbol is the feed's) or with --symbols",
          rc_m3a == 0 and rc_m3b == 0 and m3a == ["1d", "1d", "1h", "5m"] and m3b == ["1d", "1d", "1h", "5m"],
          f"{m3a} {m3b}")
    tries = {"n": 0}

    async def refuse_1m(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if interval == "1m" and tries["n"] < 2:
            tries["n"] += 1
            raise ExceptionGroup("unhandled errors in a TaskGroup", [RuntimeError(
                "Fatal streamer error: The number of user sessions has exceeded the configured limit, user=x")])
        return await fake_candles(_s, symbols, interval, since, idle_s=idle_s, eth=eth)

    async def bad_1m(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if interval == "1m":
            tries["n"] += 1
            raise ValueError("bad symbol")
        return await fake_candles(_s, symbols, interval, since, idle_s=idle_s, eth=eth)
    real_rs = getattr(ca, "RECENT_RETRY_S", None)
    ca.RECENT_RETRY_S = 0.01
    ca._candles = refuse_1m
    raw_store.clear()
    rc_m4a = _main(["candles-recent"])
    m4a = tries["n"] == 2 and any("/interval=1m/sym=SPY/" in k for k in raw_store)
    tries["n"] = 0
    ca._candles = bad_1m
    raw_store.clear()
    rc_m4b = _main(["candles-recent"])
    labels4 = sorted({re.search(r"interval=([^/]+)/", k).group(1) for k in raw_store})
    ca.RECENT_RETRY_S = real_rs
    ca._candles = fake_candles
    check("M4 the 1m stream refused twice for the session limit is retried and written; any other 1m error is not "
          "retried and the four lookbacks are already written",
          rc_m4a == 0 and m4a and isinstance(rc_m4b, str) and "ValueError" in rc_m4b and tries["n"] == 1
          and labels4 == ["1d", "1d_eth", "1h", "5m"], f"rc={rc_m4a}/{rc_m4b} tries={tries} {labels4}")
    raw_store.clear()
    opened.clear()
    rc_m5 = _main(["candles", "--symbols", "SPY", "--interval", "1m", "--since", "2026-11-10", "--tag", "backfill"])
    k5 = set(raw_store)
    opened.clear()
    bad5 = [_main(["candles", "--symbols", "SPY", "--interval", "1m", "--tag", t]) for t in ("recent", "opt", "Bad-1")]
    check("M5 candles --tag backfill -> pulled=<day>_backfill.csv.gz; recent / opt / a non-alnum tag refused before a "
          "session",
          rc_m5 == 0 and k5 == {f"raw/candles_full/interval=1m/sym=SPY/pulled={today}_backfill.csv.gz"}
          and bad5 == [2, 2, 2] and opened == [], f"rc={rc_m5} {k5} bad={bad5} opened={opened}")
    psrc = open(os.path.join(ROOT, "tools", "capture_all.py")).read()
    check("M6 nothing else moved: RECENT, OPT_IDLE_S/RETRIES/RETRY_S/STREAMS/CHUNK and option-candles' retry defaults "
          "are r133's",
          ca.RECENT == (("1d", 21, False, "1d"), ("1d", 21, True, "1d_eth"), ("1h", 5, False, "1h"), ("5m", 3, False, "5m"))
          and (ca.OPT_IDLE_S, ca.OPT_RETRIES, ca.OPT_RETRY_S, ca.OPT_STREAMS, ca.OPT_CHUNK) == (8.0, 6, 20.0, 1, 60)
          and "_pull_retrying(session, part, interval, since)" in psrc and getattr(ca, "FEED_1M", None) == ("VIX", "QQQ"),
          "")
    ca._candles = real_candles

    # ── I1 ──
    tt = types.ModuleType("tastytrade")
    dxf = types.ModuleType("tastytrade.dxfeed")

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
            self.sym = symbols[0]

        async def get_event(self, _cls):
            await asyncio.sleep(0.02)
            self.n += 1
            c = Candle()
            for k in ca.CANDLE_FIELDS:
                setattr(c, k, None)
            c.event_symbol = self.sym + "{=5m}"
            c.time = 1_000_000 + min(self.n, 3) * 300_000          # bars 1..3, then bar 3 updated forever
            c.close = float(self.n)
            return c

    tt.DXLinkStreamer = FakeStreamer
    dxf.Candle = Candle
    sys.modules["tastytrade"], sys.modules["tastytrade.dxfeed"] = tt, dxf
    t0 = time.time()
    g = asyncio.run(real_candles(None, ["ES"], "5m", None, idle_s=0.4, max_s=8.0))
    took = time.time() - t0
    bars = g.get("ES", {})
    check("I1 a live market's updates of a known bar do not hold the pull open (ends ~idle_s after the last new bar)",
          took < 3.0 and len(bars) == 3 and bars[1_900_000]["close"] > 3, f"took={took:.1f}s bars={sorted(bars)}")

    # ── O1-O8 option-candles (v5.6) ──
    o1 = (ca.occ_to_streamer("UNH   261113C00395000") == ".UNH261113C395"
          and ca.occ_to_streamer("SPXW  261109P07402500") == ".SPXW261109P7402.5"
          and ca.occ_to_streamer("AMD   260731C00367500") == ".AMD260731C367.5")
    check("O1 OCC -> streamer symbol (whole, half and fractional strikes; SPXW root)", o1)
    cdir = os.path.join(tmp, "chain_snapshots")
    today_o = ca.et_now().date()
    import datetime as _dt
    d1, d2 = str(today_o - _dt.timedelta(days=3)), str(today_o)

    def snap(day, expiry, under, strikes):
        os.makedirs(os.path.join(cdir, day), exist_ok=True)
        rec = {"expiry": expiry, "underlying": under,
               "contracts": [{"occ": "UNH   %sC%08d" % (expiry[2:].replace("-", ""), int(k * 1000)), "strike": k}
                             for k in strikes]
                            + [{"occ": "UNH   %sP%08d" % (expiry[2:].replace("-", ""), int(k * 1000)), "strike": k}
                               for k in strikes]}
        with gzip.open(os.path.join(cdir, day, "UNH.jsonl.gz"), "wt") as fh:
            fh.write(json.dumps(rec) + "\n")

    e1 = str(today_o + _dt.timedelta(days=1))
    snap(d1, e1, 100.0, [80, 86, 100, 114, 120])            # 80 and 120 are outside 15%
    many = [100 + 0.25 * i for i in range(-56, 57)]          # 113 strikes x 2 = 226 contracts on d2 -> 4 chunks
    snap(d2, e1, 100.0, many)
    fc1 = ca.front_chain(d1, cdir)
    tag = e1[2:].replace("-", "")
    o2 = (fc1 == (e1, sorted([f".UNH{tag}{cp}{k}" for k in (86, 100, 114) for cp in "CP"]))
          and ca.front_chain(str(today_o - _dt.timedelta(days=1)), cdir) is None)
    check("O2 front chain from the bot's own first snapshot, strikes within 15%; a day with none -> None", o2, str(fc1))

    oplog, loops_seen, live = [], set(), {"now": 0, "max": 0}

    async def fake_opt_candles(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        loops_seen.add(id(asyncio.get_running_loop()))
        live["now"] += 1
        live["max"] = max(live["max"], live["now"])
        await asyncio.sleep(0.01)
        live["now"] -= 1
        oplog.append((interval, len(symbols), since.date()))
        if kill_at and interval == kill_at:
            raise RuntimeError("takedown")
        return {sym: {1793836800000: {k: (sym if k == "event_symbol" else 1793836800000 if k == "time" else 1.0)
                                      for k in ca.CANDLE_FIELDS}} for sym in symbols}

    ca._candles = fake_opt_candles
    store = {}

    class KeepO:
        def put_object(self, **kw):
            store[kw["Key"]] = kw["Body"]

    fake.client = lambda *_a, **_k: KeepO()
    any_sym = f".UNH{tag}C100"
    backfill_key = f"raw/candles_full/interval=1m/sym={any_sym}/pulled={today_o}.csv.gz"
    recent_key = f"raw/candles_full/interval=1m/sym={any_sym}/pulled={today_o}_recent.csv.gz"
    store[backfill_key], store[recent_key] = b"BACKFILL", b"RECENT"
    spath = os.path.join(tmp, "optstate.json")
    real_cd, real_sp = ca.CHAIN_DIR, ca.OPT_STATE
    ca.CHAIN_DIR, ca.OPT_STATE = cdir, spath
    kill_at = None
    ca.streams_active = lambda: False
    rc_o = ca.main(["option-candles"])
    opt_keys = [k for k in store if k not in (backfill_key, recent_key)]
    data_keys = [k for k in opt_keys if k.startswith("raw/candles_full/")]
    o3 = (rc_o == 0 and store[backfill_key] == b"BACKFILL" and store[recent_key] == b"RECENT" and data_keys
          and all(k.endswith(f"/pulled={today_o}_opt.csv.gz") for k in data_keys))
    check("O3 NO-OVERWRITE: option-candles writes only pulled=<day>_opt; a same-day backfill and _recent object survive",
          o3, str(data_keys[:2]))
    sizes = [n for _iv, n, _d in oplog]
    check("O4 CHUNKING: at most OPT_CHUNK (60) symbols per stream, ONE stream at a time per box (the account's session "
          "limit is shared by 14 boxes) (226 owed contracts -> 60+60+60+46)",
          bool(sizes) and max(sizes) <= 60 and live["max"] == 1 and ca.OPT_STREAMS == 1
          and sorted(sizes[:4]) == [46, 60, 60, 60], f"sizes={sizes[:6]} max_live={live['max']}")
    order = list(dict.fromkeys(iv for iv, _n, _d in oplog))
    check("O5 series in perishability order; quote candles asked as 1m,price=bid/ask/mark; since = the earliest owed day",
          order == ["1m,price=bid", "1m,price=ask", "1m,price=mark", "1m", "5m", "1h", "1d"]
          and all(d == _dt.date.fromisoformat(d1) for _iv, _n, d in oplog)
          and sorted({re.search(r"interval=([^/]+)/", k).group(1) for k in data_keys})
          == sorted(["1m_bid", "1m_ask", "1m_mark", "1m", "5m", "1h", "1d"]), str(order))
    st1 = json.load(open(spath))
    # O6: a fresh state, killed in the 1m stream -> bid/ask/mark done; next run asks only 1m..1d; then nothing
    os.remove(spath)
    oplog.clear()
    kill_at = "1m"
    try:
        ca.main(["option-candles"])
        killed = False
    except RuntimeError:
        killed = True
    st_k = json.load(open(spath))
    kill_at = None
    oplog.clear()
    ca.main(["option-candles"])
    second = list(dict.fromkeys(iv for iv, _n, _d in oplog))
    oplog.clear()
    store.clear()
    ca.main(["option-candles"])
    third = list(oplog)
    o6 = (killed and all(sorted(st_k["done"][d]) == ["1m_ask", "1m_bid", "1m_mark"] for d in (d1, d2))
          and second == ["1m", "5m", "1h", "1d"] and third == []
          and all(len(st1["done"][d]) == 7 for d in (d1, d2)))
    check("O6 resume per (day, series): killed in 1m keeps bid/ask/mark done; the next run asks 1m..1d only; then nothing",
          o6, f"killed={killed} st={st_k} second={second} third={len(third)}")
    man = [k for k in store if k.startswith("raw/option_candles_runs/")]
    ca.streams_active = lambda: True
    oplog.clear()
    rc_r = ca.main(["option-candles"])
    check("O7 refuses (no stream) while optionsbot or candle-feed is active; a run with nothing owed still writes its "
          "manifest raw/option_candles_runs/dt=<day>/sym=<box>/",
          rc_r == 0 and oplog == [] and len(man) == 1 and f"raw/option_candles_runs/dt={today_o}/sym={ca.box_symbol()}/" in man[0],
          f"rc={rc_r} oplog={oplog} man={man}")
    check("O8 every stream of a run in ONE event loop (no second asyncio.run)",
          len(loops_seen) <= 4 and "asyncio.run(_option_candles(" in src
          and src.count("asyncio.run(", src.index("def front_chain"), src.index("def main(")) == 1, str(len(loops_seen)))
    # O9 — the session limit is retried; anything else is not
    refusals = {"n": 0}
    naps = []

    class TTErr(Exception):
        pass

    async def refused_twice(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if refusals["n"] < 2:
            refusals["n"] += 1
            raise ExceptionGroup("unhandled errors in a TaskGroup", [TTErr(
                "Fatal streamer error: The number of user sessions has exceeded the configured limit, user=x")])
        return {sym: {1: {k: 1 for k in ca.CANDLE_FIELDS}} for sym in symbols}

    async def nap(sec):
        naps.append(sec)
    ca._candles = refused_twice
    got9 = asyncio.run(ca._pull_retrying(None, [".X1"], "1m", None, sleep=nap))

    async def other(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        raise ValueError("bad symbol")
    ca._candles = other
    try:
        asyncio.run(ca._pull_retrying(None, [".X1"], "1m", None, sleep=nap))
        other_raised = False
    except ValueError:
        other_raised = True
    check("O9 a session-limit refusal (nested in an ExceptionGroup) is retried with a growing wait and the pull completes;"
          " any other error is raised at once",
          ".X1" in got9 and naps == [ca.OPT_RETRY_S, 2 * ca.OPT_RETRY_S] and other_raised, f"naps={naps}")

    # ── P1-P9 (v5.10): progress record, resume inside a series, the spool race, IGV ──
    union = sorted({s for d in (d1, d2) for s in ca.front_chain(d, cdir)[1]})
    chain_d = {d: set(ca.front_chain(d, cdir)[1]) for d in (d1, d2)}
    first60 = set(union[:60])

    def mans(st_store):
        return sorted(k for k in st_store if k.startswith("raw/option_candles_runs/"))

    # P1 — a REAL kill: a child process SIGKILLs itself inside the 14th stream (the 1m series' 2nd chunk)
    kdir = os.path.join(tmp, "p1")
    os.makedirs(os.path.join(kdir, "s3"))
    kstate = os.path.join(kdir, "state.json")
    driver = os.path.join(kdir, "driver.py")
    with open(driver, "w") as fh:
        fh.write(f"""
import asyncio, os, signal, sys, types
sys.path.insert(0, {ROOT!r})
S3 = {os.path.join(kdir, "s3")!r}
b3 = types.ModuleType("boto3")
class C:
    def put_object(self, Bucket=None, Key=None, Body=None):
        open(os.path.join(S3, Key.replace("/", "__")), "wb").write(Body)
b3.client = lambda *a, **k: C()
sys.modules["boto3"] = b3
import tools.capture_all as ca
ca.SPOOL = {os.path.join(kdir, "spool")!r}
ca.CHAIN_DIR, ca.OPT_STATE = {cdir!r}, {kstate!r}
ca.streams_active = lambda: False
ca._load_service_env = lambda: 0
sess = types.ModuleType("data.tasty_client")
sess.get_session = lambda: None
sys.modules["data.tasty_client"] = sess
LOG = os.path.join(S3, "..", "asked.txt")
n = [0]
async def fake(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
    n[0] += 1
    open(LOG, "a").write(interval + "\\t" + ",".join(symbols) + "\\n")
    if n[0] == int(os.environ.get("KILL_AT", "0")):
        os.kill(os.getpid(), signal.SIGKILL)
    return {{sym: {{1793836800000: {{k: (sym if k == "event_symbol" else 1793836800000 if k == "time" else 1.0)
                                  for k in ca.CANDLE_FIELDS}}}} for sym in symbols}}
ca._candles = fake
sys.exit(ca.main(["option-candles"]))
""")

    def drive(kill_at):
        env = dict(os.environ, KILL_AT=str(kill_at), OT_INSTRUMENT="UNH")
        return subprocess.run([sys.executable, driver], env=env, capture_output=True, text=True, timeout=120)

    def s3_objs():
        d = os.path.join(kdir, "s3")
        return {f.replace("__", "/"): open(os.path.join(d, f), "rb").read() for f in os.listdir(d)}

    def asked():
        try:
            return [ln.rstrip("\n").split("\t") for ln in open(os.path.join(kdir, "asked.txt"))]
        except OSError:
            return []

    r1 = drive(14)
    o1 = s3_objs()
    m1 = mans(o1)
    rec1 = json.loads(gzip.decompress(o1[m1[-1]])) if m1 else {}
    st1k = json.load(open(kstate)) if os.path.exists(kstate) else {}
    want_owed = sorted([{"label": "1m", "day": d, "contracts": len(chain_d[d] - first60)} for d in (d1, d2)]
                       + [{"label": lab, "day": d, "contracts": len(chain_d[d])} for lab in ("5m", "1h", "1d")
                          for d in (d1, d2)], key=lambda x: (x["label"], x["day"]))
    got_owed = sorted(rec1.get("owed", []), key=lambda x: (x["label"], x["day"]))
    part_ok = all(set(st1k.get("part", {}).get(d, {}).get("1m", [])) == (chain_d[d] & first60) for d in (d1, d2)
                  if chain_d[d] & first60) and all(sorted(st1k.get("done", {}).get(d, [])) == ["1m_ask", "1m_bid",
                                                                                               "1m_mark"]
                                                   for d in (d1, d2))
    p1 = (r1.returncode == -9 and len(m1) == 1 and rec1.get("status") == "partial" and rec1.get("chunks_done") == 13
          and rec1.get("chunks_planned") == 28 and [x["label"] for x in rec1.get("series", [])]
          == ["1m_bid", "1m_ask", "1m_mark"] and got_owed == want_owed and part_ok
          and rec1.get("resumes", "").startswith("the next close"))
    check("P1 a REAL kill (SIGKILL inside the 1m series' 2nd chunk) leaves the run's one manifest 'partial': 13 of 28 "
          "chunks, bid/ask/mark finished, the contracts still owed per (series, day) as the state file records them",
          p1, f"rc={r1.returncode} mans={m1} rec={ {k: rec1.get(k) for k in ('status', 'chunks_done', 'chunks_planned')} } "
              f"owed={got_owed[:2]} want={want_owed[:2]} part_ok={part_ok} err={r1.stderr[-300:]}")

    # P2 — the next run asks only what is owed, ends complete; a third asks nothing
    open(os.path.join(kdir, "asked.txt"), "w").close()
    time.sleep(1.1)                                        # the resumed run's own HHMMSS key
    r2 = drive(0)
    a2 = asked()
    one_m = [s for iv, syms in a2 if iv == "1m" for s in syms.split(",")]
    o2 = s3_objs()
    m2 = mans(o2)
    rec2 = [json.loads(gzip.decompress(o2[k])) for k in m2 if k not in m1]
    st2k = json.load(open(kstate))
    open(os.path.join(kdir, "asked.txt"), "w").close()
    time.sleep(1.1)                                        # a new HHMMSS key for the third run
    r3 = drive(0)
    a3 = asked()
    p2 = (r2.returncode == 0 and sorted(one_m) == sorted(set(union) - first60) and not (set(one_m) & first60)
          and [iv for iv, _ in a2] == ["1m"] * 3 + ["5m"] * 4 + ["1h"] * 4 + ["1d"] * 4
          and len(rec2) == 1 and rec2[0].get("status") == "complete"
          and rec2[0].get("chunks_done") == rec2[0].get("chunks_planned") == 15 and rec2[0].get("owed") == [] and all(len(st2k["done"].get(d, [])) == 7 for d in (d1, d2))
          and st2k.get("part") == {} and r3.returncode == 0 and a3 == [])
    check("P2 resume: the next run asks the 166 owed 1m contracts (none of the 60 written) and 5m..1d whole, ends "
          "'complete' 15/15 with nothing owed and no part left; a third run asks nothing",
          p2, f"rc={r2.returncode} n1m={len(one_m)} overlap={len(set(one_m) & first60)} ivs={[iv for iv, _ in a2]} "
              f"rec2={[(r.get('status'), r.get('chunks_done'), r.get('chunks_planned')) for r in rec2]} m1={m1} m2={m2} third={a3[:2]} err={r2.stderr[-300:]}")

    # P3 — cut, then resumed the next night with a new day owed: old remainder + new day together
    p3_state = os.path.join(tmp, "p3.json")
    tomorrow = today_o + _dt.timedelta(days=1)
    d3 = str(tomorrow)
    e3 = str(tomorrow + _dt.timedelta(days=1))
    snap(d3, e3, 100.0, [95, 100, 105])
    kill_at, oplog = "1m", []
    calls3 = {"n": 0}

    async def cut_second(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        calls3["n"] += 1
        oplog.append((interval, list(symbols), since.date()))
        if interval == "1m" and calls3["n"] > 13:
            raise RuntimeError("takedown")
        return {sym: {1: {k: (sym if k == "event_symbol" else 1 if k == "time" else 1.0) for k in ca.CANDLE_FIELDS}}
                for sym in symbols}
    ca._candles = cut_second
    try:
        ca.do_option_candles(None, False, today=today_o, chain_dir=cdir, state_path=p3_state)
        cut3 = False
    except RuntimeError:
        cut3 = True
    oplog.clear()
    calls3["n"] = -10 ** 6
    ca.do_option_candles(None, False, today=tomorrow, chain_dir=cdir, state_path=p3_state)
    new3 = set(ca.front_chain(d3, cdir)[1])
    m3 = [(syms, since) for iv, syms, since in oplog if iv == "1m"]
    asked3 = {s for syms, _ in m3 for s in syms}
    b3 = [(syms, since) for iv, syms, since in oplog if iv == "1m,price=bid"]
    p3 = (cut3 and asked3 == (set(union) - first60) | new3 and all(since == _dt.date.fromisoformat(d1)
                                                                  for _s, since in m3)
          and {s for syms, _ in b3 for s in syms} == new3 and all(since == tomorrow for _s, since in b3))
    check("P3 a cut run resumed the next night: 1m asks the old remainder and the new day together from the earliest "
          "day still owing; bid (done for the old days) asks only the new day, from the new day",
          p3, f"cut={cut3} n1m={len(asked3)} want={len((set(union) - first60) | new3)} bid={len(b3)}")
    import shutil as _sh
    _sh.rmtree(os.path.join(cdir, d3), ignore_errors=True)

    # P4 — any other error ends the record partial with the error named, and is still raised
    store.clear()
    p4_state = os.path.join(tmp, "p4.json")

    async def boom(_s, symbols, interval, since, idle_s=20.0, max_s=600.0, eth=False):
        if interval == "1m,price=ask":
            raise ValueError("bad symbol")
        return {sym: {1: {k: 1 for k in ca.CANDLE_FIELDS}} for sym in symbols}
    ca._candles = boom
    try:
        ca.do_option_candles(None, False, today=today_o, chain_dir=cdir, state_path=p4_state)
        raised4 = False
    except ValueError:
        raised4 = True
    m4 = mans(store)
    rec4 = json.loads(gzip.decompress(store[m4[-1]])) if m4 else {}
    check("P4 a non-session error ends the record 'partial' with the error named, and is still raised",
          raised4 and len(m4) == 1 and rec4.get("status") == "partial" and rec4.get("chunks_done") == 4
          and "ValueError: bad symbol" in rec4.get("error", ""), f"raised={raised4} rec={rec4.get('status')} "
                                                                  f"{rec4.get('chunks_done')} {rec4.get('error')}")

    # P5 — r166's state shape (done only) plans exactly as r166 did
    old = {"done": {d1: ["1m_bid"], d2: ["1m_bid", "1m_ask"]}}
    json.dump(old, open(os.path.join(tmp, "p5.json"), "w"))
    st5 = ca._opt_state(os.path.join(tmp, "p5.json"))
    plan5 = ca.option_plan(today_o, st5, cdir)
    chains5 = {d: ca.front_chain(d, cdir)[1] for d in (d1, d2)}
    want5 = []
    for interval, label in ca.OPT_SERIES:
        owed = [d for d in sorted(chains5) if label not in old["done"].get(d, [])]
        if owed:
            want5.append((label, interval, owed[0], sorted({s for d in owed for s in chains5[d]}), owed))
    check("P5 a state file without 'part' (r166's shape) loads and plans exactly as r166 did",
          st5.get("part") == {} and [e[:5] for e in plan5] == want5, f"{[e[:3] for e in plan5]}")

    # P6 — the spool race
    sp6 = os.path.join(tmp, "spool6")
    ca.SPOOL = sp6

    class Stealer:                                   # another process's flush PUTs and removes the file first
        def put_object(self, Key=None, **kw):
            for f in os.listdir(sp6):
                if not f.endswith(".tmp"):
                    os.remove(os.path.join(sp6, f))
    fake.client = lambda *_a, **_k: Stealer()
    try:
        r6a = ca.spool_put("raw/x/race.json.gz", b"abc", False)
        err6a = ""
    except FileNotFoundError as e:
        r6a, err6a = "CRASH", str(e)
    os.makedirs(sp6, exist_ok=True)
    old6 = os.path.join(sp6, "raw__x__old.json.gz")
    open(old6, "wb").write(b"x")
    os.utime(old6, (time.time() - 3600,) * 2)
    try:
        n6 = ca.flush_spool(False)
        flush_ok = True
    except Exception:                                                   # noqa: BLE001
        flush_ok, n6 = False, -1
    foreign = os.path.join(sp6, "raw__x__race.json.gz.999999.tmp")
    open(foreign, "wb").write(b"theirs")
    os.utime(foreign, (time.time() - 3600,) * 2)
    fake.client = lambda *_a, **_k: OK()
    ca.spool_put("raw/x/race.json.gz", b"mine", False)
    ca.flush_spool(False)
    foreign_ok = os.path.exists(foreign) and open(foreign, "rb").read() == b"theirs"
    os.remove(foreign)
    import threading
    errs = []
    real_age = getattr(ca, "FLUSH_MIN_AGE_S", None)
    ca.FLUSH_MIN_AGE_S = 0                                       # the r166 flush: no age guard, the race wide open
    stop = threading.Event()

    def flusher():
        while not stop.is_set():
            try:
                ca.flush_spool(False)
            except Exception as e:                                       # noqa: BLE001
                errs.append(repr(e))

    th = threading.Thread(target=flusher)
    th.start()
    for i in range(400):
        try:
            ca.spool_put(f"raw/x/k{i % 7}.json.gz", b"z" * 64, False)
        except Exception as e:                                           # noqa: BLE001
            errs.append(repr(e))
    stop.set()
    th.join()
    ca.FLUSH_MIN_AGE_S = real_age
    moved = []
    real_replace = os.replace

    def rec_replace(src, dst):
        moved.append((os.path.basename(src), os.path.basename(dst)))
        return real_replace(src, dst)
    os.replace = rec_replace
    try:
        ca.spool_put("raw/x/pid.json.gz", b"p", False)
    finally:
        os.replace = real_replace
    pid_tmp = moved == [(f"raw__x__pid.json.gz.{os.getpid()}.tmp", "raw__x__pid.json.gz")]
    check("P6 the spool race: a file removed by another process first is not an error (spool_put and flush_spool); 400 "
          "puts against a concurrent flush with no age guard never crash; the temp name carries the pid and another "
          "writer's temp is never touched",
          r6a == "PUT" and flush_ok and n6 == 1 and not errs and foreign_ok and pid_tmp,
          f"r6a={r6a} {err6a} flush_ok={flush_ok} n6={n6} errs={errs[:2]} foreign_ok={foreign_ok} moved={moved}")

    # P7 — flush leaves a fresh file to its writer, takes an old one
    for f in os.listdir(sp6):
        os.remove(os.path.join(sp6, f))
    fresh7, old7 = os.path.join(sp6, "raw__x__fresh.gz"), os.path.join(sp6, "raw__x__old7.gz")
    open(fresh7, "wb").write(b"f")
    open(old7, "wb").write(b"o")
    os.utime(old7, (time.time() - age - 5,) * 2)
    puts.clear()
    n7 = ca.flush_spool(False)
    check("P7 flush_spool leaves a spool file younger than FLUSH_MIN_AGE_S (300 s) and takes an older one",
          real_age == 300 and n7 == 1 and puts == ["raw/x/old7.gz"] and os.path.exists(fresh7)
          and not os.path.exists(old7), f"n7={n7} puts={puts}")
    ca.SPOOL = os.path.join(tmp, "spool")

    # P8 — one key per run, status started -> partial ... -> complete; the older fields kept
    seen8 = []

    class Watch:
        def put_object(self, Key=None, Body=None, **kw):
            if Key.startswith("raw/option_candles_runs/"):
                seen8.append((Key, json.loads(gzip.decompress(Body))))
    fake.client = lambda *_a, **_k: Watch()
    ca._candles = fake_opt_candles
    kill_at = None
    ca.do_option_candles(None, False, today=today_o, chain_dir=cdir, state_path=os.path.join(tmp, "p8.json"))
    st8 = [b.get("status") for _k, b in seen8]
    last8 = seen8[-1][1] if seen8 else {}
    check("P8 one manifest key per run under dt=<run day>/sym=<box>/; status started, then partial after each of the 28 "
          "chunks, then complete; 'series' (7) and 'contracts_served' kept for older readers",
          len({k for k, _b in seen8}) == 1 and seen8[0][0].startswith(f"raw/option_candles_runs/dt={today_o}/sym=")
          and st8 == ["started"] + ["partial"] * 28 + ["complete"] and len(last8.get("series", [])) == 7
          and last8.get("contracts_served") == 7 * 226 and "resumes" not in last8, f"{st8[:3]}..{st8[-2:]} n={len(st8)}")

    # P9 — IGV
    ctx9 = [c for c in ca.CONTEXT if c not in ca.FEED_1M]
    check("P9 IGV in CONTEXT (the SPX box's metrics / events / candles-recent symbols and its 1m RTH stream), not in "
          "FEED_1M; every r166 CONTEXT symbol kept",
          "IGV" in ca.CONTEXT and "IGV" in ctx9 and "IGV" not in ca.FEED_1M and ca.CONTEXT.count("IGV") == 1
          and ca.CONTEXT[:-1] == ["VIX", "VIX9D", "VVIX", "VIX3M", "SPY", "QQQ", "IWM", "DIA", "TLT", "GLD", "USO",
                                  "HYG", "XLK", "XLF", "XLE", "XLV", "XLY", "XLC", "XLI", "XLP", "XLU", "XLB", "XLRE",
                                  "SMH"], str(ca.CONTEXT))
    ca.CHAIN_DIR, ca.OPT_STATE = real_cd, real_sp
    ca._candles = real_candles

    # ── R1 ──
    import warehouse.retention_purge as rp
    sp = os.path.join(tmp, "spool2")
    os.makedirs(os.path.join(sp, "adir"))
    old, new = os.path.join(sp, "old.gz"), os.path.join(sp, "new.gz")
    for p in (old, new):
        open(p, "wb").write(b"x")
    os.utime(old, (time.time() - 4 * 86400,) * 2)
    dry = rp._spool_purge(sp, rp.CAPTURE_SPOOL_DAYS, False)
    still = os.path.exists(old)
    app = rp._spool_purge(sp, rp.CAPTURE_SPOOL_DAYS, True)
    check("R1 spool purge: >3 days counted dry, removed on apply; fresh file and dir kept",
          rp.CAPTURE_SPOOL_DAYS == 3 and dry == 1 and still and app == 1 and not os.path.exists(old)
          and os.path.exists(new) and os.path.isdir(os.path.join(sp, "adir")))
    rsrc = open(os.path.join(ROOT, "warehouse", "retention_purge.py")).read()
    check("R1b retention_purge's run calls the spool purge", 'removed["spool/capture_spool"] = _spool_purge(' in rsrc)

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} of {len(RAN)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
