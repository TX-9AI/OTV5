#!/usr/bin/env python3
"""
tests/check_predict_log.py  v5.2
v5.2  2026-12-14  OTV5 r199 (LOG.6; REC-20261209-6) — RE-POINTED, NO CHECK DROPPED: the bot's tick_series and
      marks_read_series are written to predict_log.db (utils.paths.predict_db_path, beside the scratch derived store)
      since r199, so P3 / P4 / P7 / P8 read them there (_pdb), P4's lock is held on that store, and P5 ships them from it
      through s3_push.PREDICT_SERIES_TABLES (ns dseries) and finds them in retention_purge.PREDICT_ARTIFACT_DAYS. The
      derived store's own isolation from these writes is tests/check_predict_db.py.
v5.1  2026-12-12  OTV5 r191 (PRE.7) — P7's chain_marks digest names the nine r147 columns (streamer_symbol .. updated_epoch)
      instead of SELECT *: r191 appends eleven record-only columns to chain_marks (candle_feed v5.14), and the nine are
      what P7 has always compared (the same rows, the same repr, REPLAY_DIGEST unchanged). No other change.
v5.0  2026-12-04  OTV5 r179 (LOG.4; record only) — new. THE FLUSH LATTICE, THE FORMING 1m ROW, EVERY TICK START AND EVERY
      chain_marks READ ARE RECORDED, BOUNDED, NEVER RAISING, SHIPPED, AND CHANGE NO DECISION (REC-20261204-1; the
      operator, 2026-12-04: "Yes. We absolutely have to leverage our predictive compute edge").

  P1  A SIMULATED SESSION THROUGH THE REAL FEED: a real CandleFeed on a scratch FeedStore takes vendor-shaped 1m / 5m
      Candle events (_on_candle) and quotes, and the wake loop's flush (fire() then _flush()) runs every 2.05 s on a
      pinned 2026-12-03 clock from 09:29:50 to 09:33:10 ET: flush_series holds one row per flush (all but the newest,
      which rides the next flush) with fire_epoch = the pinned fire instant, start <= commit, seq consecutive, conn 1,
      gap_s 2.05, n_candles = the rows handed to upsert_candles; forming_bar_series holds exactly the QQQ 1m rows each
      flush upserted (o/h/l/c/v byte for byte), forming=1 on each flush's newest bar, two rows on the flush that crosses
      a minute (the closing bar's final + the new bar); no 5m and no VIX row
  P1b outside 09:15-16:05 ET (08:00, 16:10) and on a Saturday nothing is recorded; a flush with no fire (the exception
      path) records fire_epoch NULL
  P2  WIRING (AST): in run(), fire(now) is the first statement of the `now - last_flush >= FLUSH_INTERVAL_S` block and
      connected() follows `last_flush = 0.0`; in _flush, begin() precedes the buffer's consumption, append_flush_log
      precedes store.commit(), done() follows it
  P3  THE BOT: 40 main-loop ticks (utils/tick_reads.begin, pinned 15 s apart) each make the real
      OptionsChainFetcher._read_marks on a scratch feed store (2 reads on every 5th tick): tick_series holds 40 rows with
      the exact tick_start / next_tick_start / the tick's own chain read and n_reads; marks_read_series one row per read
      with read_epoch, store_epoch = the newest updated_epoch, n_rows, n_symbols and the tick it belonged to; nothing is
      written before WRITE_EVERY_S unless forced; a read with no tick in progress (a tool) records nothing
  P4  OVERFLOW AND FAILURE NEVER RAISE: buffers capped at 5 drop and count (dropped column); a feed store whose write
      raises keeps the rows for the next flush and the flush still commits its candles; every FlushLog method raising ->
      _flush returns normally with the candles stored; a derived store held under an exclusive lock -> the tick record
      returns within BUSY_S + 0.2 s, keeps its rows, and writes them once the lock is gone; an unwritable path never raises
  P5  S3: s3_push.SERIES_TABLES has flush_series + forming_bar_series, DERIVED_SERIES_TABLES has tick_series +
      marks_read_series; push_series (both namespaces, fake S3) ships every row under raw/<table>/dt=2026-12-03/sym=QQQ/
      and a second run ships nothing; series_targets (the --verify drain's debt) lists all four; retention_purge holds all
      four (ARTIFACT_DAYS / DERIVED_ARTIFACT_DAYS) and none in NEVER_PURGE
  P6  OVERHEAD: per flush (1 1m + 4 coarser candles, 300 quotes, 300 greeks; interleaved on/off, 300 each) the median
      added cost is < 1.0 ms; per tick (begin + 2 reads + the batch write amortised every 4th tick) the mean cost is
      < 0.5 ms (both printed)
  P7  NO DECISION CHANGES: a replayed fixture day (2026-12-03 09:30-10:30 ET, a tick every 15 s, the feed flushing
      every 2.05 s between ticks with drifting quotes and 1m bars) drives the real feed _flush, the real _read_marks,
      utils/tick_reads and the real plan board (begin_tick, a plan narrating the marks it read, close_tick) into
      plan_tick / plan_check; with predict_log on, ENABLED False, and every predict_log entry point raising, the
      plan_tick + plan_check rows (every column) and the feed store's candles + chain_marks are byte-identical, and
      equal REPLAY_DIGEST, the same fixture on r177 (no predict log)
  P8  DISK: a full session (09:15-16:05 ET, a flush every 2.05 s with its forming row, a tick every 15 s with 2 reads)
      written through the real writers costs < 6 MB per box-day (printed per table)
Born red on r177 (the r176 sandbox + r177, 13e6d83) at P1 P1b P2 P3 P4 P5 P6 P8; P7 is green there with the same digest.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas / tastytrade).
Run:  python3 tests/check_predict_log.py
"""
import ast
import hashlib
import os
import sqlite3
import statistics
import sys
import tempfile
import threading
import time
import types
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_predict_log_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ[_k] = os.path.join(_TD, _f)
ET = ZoneInfo("America/New_York")
DAY = (2026, 12, 3)
FAILED = []
REPLAY_DIGEST = "236f4f46fbb0310e"   # P7: the fixture's plan_tick + plan_check + candles + chain_marks on r177 (no predict log)


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def ep(h, m, s=0.0, day=DAY):
    return datetime(*day, h, m, 0, tzinfo=ET).timestamp() + s


class Clock:
    def __init__(self, t):
        self.t = float(t)

    def __call__(self):
        return self.t


def _rows(path, sql):
    c = sqlite3.connect(path)
    try:
        return c.execute(sql).fetchall()
    except sqlite3.Error:
        return []
    finally:
        c.close()


def _set_dbs(sub):
    d = os.path.join(_TD, sub)
    os.makedirs(d, exist_ok=True)
    os.environ["OT_FEED_DB"] = os.path.join(d, "f.db")
    os.environ["OT_DERIVED_DB"] = os.path.join(d, "d.db")
    return os.environ["OT_FEED_DB"], os.environ["OT_DERIVED_DB"]


def _pdb(ddb):
    """r199 (LOG.6): the predict log's own store beside a derived store."""
    return os.path.join(os.path.dirname(ddb), "predict_log.db")


def main():
    try:
        from data import candle_feed as CF
        from data import options_chain as OC
        from utils import tick_reads as TR
        from warehouse import s3_push as SP
        from warehouse import retention_purge as RP
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    try:
        from utils import predict_log as PL
    except ImportError as exc:                                  # the tree before r179: every check but P7 is red
        print(f"  (utils/predict_log not importable: {exc})")
        PL = None
    import logging
    logging.getLogger().setLevel(logging.ERROR)
    SYM = CF.INSTRUMENT
    if PL is None:
        class _NoFL:
            def __init__(self, *a, **k):
                pass
        PL = types.SimpleNamespace(_clock=time.time, ENABLED=True, FlushLog=_NoFL, reset_bot=lambda: None,
                                   flush_bot=lambda **k: 0, FEED_TABLES=("flush_series", "forming_bar_series"),
                                   DERIVED_TABLES=("tick_series", "marks_read_series"), ABSENT=True)
        for n in ("fire", "begin", "done", "write", "connected"):
            setattr(_NoFL, n, lambda self, *a, **k: None)
        for name in ("P1", "P1b", "P2", "P3", "P4", "P5", "P6"):
            check(f"{name} (utils/predict_log absent)", False, "no predict log on this tree")
    REAL_CLOCK = PL._clock

    def candle(sym, iv, ts_ms, o, h, l, c, v):
        tag = {"1m": "m", "5m": "5m"}[iv]
        return types.SimpleNamespace(event_symbol=f"{sym}{{={tag},tho=true}}", time=ts_ms, open=o, high=h, low=l, close=c,
                                     volume=v)

    def new_feed(path):
        st = CF.FeedStore(path)
        return CF.CandleFeed(st), st

    ABSENT = getattr(PL, "ABSENT", False)
    SYMS = [f".QQQ261203C{s}" for s in range(595, 606)]
    if not ABSENT:
        # ── P1 a simulated session through the real feed ────────────────────────────────────────────────────────────────
        fdb, ddb = _set_dbs("p1")
        ok1, d1 = False, ""
        try:
            feed, st = new_feed(fdb)
            feed._plog.connected()
            clk = Clock(0)
            PL._clock = clk
            sent = {}                    # seq -> the QQQ 1m rows handed to upsert at that flush
            ncand = {}
            t0 = ep(9, 29, 50.0)
            t = t0
            price = 600.0
            k = 0
            while t < ep(9, 33, 10.0):
                k += 1
                t, mono = t0 + 2.05 * (k - 1), 1000.0 + 2.05 * (k - 1)
                bar = int((t // 60) * 60 * 1000)
                price += 0.01 * ((k % 7) - 3)
                evs = [candle(SYM, "1m", bar, 600.0, max(600.0, price) + 0.05, min(600.0, price) - 0.05, price, 1000.0 + k)]
                if k % 3 == 0:
                    evs.append(candle(SYM, "5m", int((t // 300) * 300 * 1000), 600.0, 601.0, 599.0, price, 5000.0 + k))
                if int(t) // 60 != int(t - 2.05) // 60 and k > 1:   # the flush that crosses a minute also carries the closing bar's final
                    pb = bar - 60_000
                    evs.append(candle(SYM, "1m", pb, 600.0, 600.5, 599.5, 600.25, 999.0 + k))
                for e in evs:
                    feed._on_candle(e)
                feed._quotes_buf[".QQQ261203C600"] = (".QQQ261203C600", 1.0 + k / 100, 1.02 + k / 100, t - 0.5)
                want = sorted(feed.buffer.get((SYM, "1m"), {}).values(), key=lambda r: r[2])
                clk.t = t
                feed._plog.fire(mono)
                clk.t = t + 0.003
                seq_next = feed._plog.seq + 1
                sent[seq_next] = want
                ncand[seq_next] = sum(len(b) for b in feed.buffer.values())
                feed._flush()
                t = t0 + 2.05 * k
            fl = _rows(fdb, "SELECT seq, conn, fire_epoch, gap_s, start_epoch, commit_epoch, n_candles FROM flush_series"
                            " ORDER BY seq")
            fo = _rows(fdb, "SELECT seq, bar_ts_ms, open, high, low, close, volume, forming, symbol FROM forming_bar_series"
                            " ORDER BY seq, bar_ts_ms")
            n_fl = feed._plog.seq
            seqs = [r[0] for r in fl]
            fire_ok = all(abs(r[2] - (ep(9, 29, 50.0) + (r[0] - 1) * 2.05)) < 1e-6 for r in fl)
            gaps_ok = all((r[3] is None and r[0] == 1) or (r[3] is not None and abs(r[3] - 2.05) < 1e-9) for r in fl)
            sc_ok = all(r[4] <= r[5] for r in fl) and all(r[1] == 1 for r in fl)
            nc_ok = all(r[6] == ncand[r[0]] for r in fl)
            want_fo = []
            for s_ in sorted(sent):
                if s_ in seqs:
                    rr = sent[s_]
                    for i, r in enumerate(rr):
                        want_fo.append((s_, r[2], r[3], r[4], r[5], r[6], r[7], 1 if i == len(rr) - 1 else 0, SYM))
            two = [s_ for s_ in sent if len(sent[s_]) == 2]
            ok1 = (seqs == list(range(1, n_fl)) and fire_ok and gaps_ok and sc_ok and nc_ok and fo == want_fo
                   and len(two) >= 3 and all(r[8] == SYM for r in fo))
            d1 = (f"flushes={n_fl} rows={len(fl)} fire={fire_ok} gaps={gaps_ok} start<=commit/conn={sc_ok} n_candles={nc_ok}"
                  f" forming {len(fo)} vs {len(want_fo)} equal={fo == want_fo} minute-crossing flushes={len(two)}")
        except Exception as exc:                                    # noqa: BLE001
            d1 = f"{type(exc).__name__}: {exc}"
        finally:
            PL._clock = REAL_CLOCK
        check("P1 a simulated session through the real feed: one flush_series row per flush (fire instant, gap, commit, "
              "seq, n_candles) and forming_bar_series = the QQQ 1m rows each flush upserted, forming on the newest", ok1, d1)

        # ── P1b window and the no-fire flush ────────────────────────────────────────────────────────────────────────────
        ok1b, d1b = False, ""
        try:
            fdb, _ = _set_dbs("p1b")
            feed, st = new_feed(fdb)
            clk = Clock(0)
            PL._clock = clk
            for when in (ep(8, 0), ep(16, 10), ep(10, 0, day=(2026, 12, 5))):     # pre-window, post-window, Saturday
                clk.t = when
                feed._on_candle(candle(SYM, "1m", int((ep(10, 0) // 60) * 60000), 600, 601, 599, 600.5, 10))
                feed._plog.fire(5.0)
                feed._flush()
            clk.t = ep(10, 0, 1.0)
            feed._flush()                                    # in window, no fire (the exception path)
            clk.t = ep(10, 0, 3.0)
            feed._flush()                                    # writes the previous one
            r = _rows(fdb, "SELECT fire_epoch, fire_mono, start_epoch FROM flush_series")
            ok1b = len(r) == 1 and r[0][0] is None and r[0][1] is None and abs(r[0][2] - ep(10, 0, 1.0)) < 1e-6
            d1b = f"rows={r}"
        except Exception as exc:                                    # noqa: BLE001
            d1b = f"{type(exc).__name__}: {exc}"
        finally:
            PL._clock = REAL_CLOCK
        check("P1b nothing recorded at 08:00, 16:10 or on a Saturday; a flush with no fire records fire_epoch NULL", ok1b, d1b)

        # ── P2 wiring ───────────────────────────────────────────────────────────────────────────────────────────────────
        ok2, d2 = False, ""
        try:
            tree = ast.parse(open(os.path.join(ROOT, "data", "candle_feed.py")).read())
            cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CandleFeed")
            fns = {f.name: f for f in cls.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
            run_src = ast.unparse(fns["run"])
            fire_first = False
            for node in ast.walk(fns["run"]):
                if isinstance(node, ast.If) and "now - last_flush >= FLUSH_INTERVAL_S" in ast.unparse(node.test):
                    fire_first = "_plog.fire(now)" in ast.unparse(node.body[0])
            i0 = run_src.find("last_flush = 0.0")
            conn_ok = i0 >= 0 and "_plog.connected()" in run_src[i0:i0 + 400]
            fsrc = ast.unparse(fns["_flush"])
            order = [fsrc.find(x) for x in ("_pl.begin(self.buffer)", "self.buffer = {}", "append_flush_log(_pl)",
                                            "self.store.commit()", "_pl.done(")]
            ok2 = fire_first and conn_ok and all(o >= 0 for o in order) and order == sorted(order)
            d2 = f"fire_first={fire_first} connected={conn_ok} _flush order={order}"
        except Exception as exc:                                    # noqa: BLE001
            d2 = f"{type(exc).__name__}: {exc}"
        check("P2 WIRING: fire() opens the flush block, connected() follows last_flush = 0.0, _flush begin < consume < "
              "append < commit < done", ok2, d2)

        # ── shared: a scratch feed store with chain marks for the bot side ──────────────────────────────────────────────

        def seed_marks(st, t, k):
            st.upsert_chain_quotes([(s, 1.0 + i * 0.1 + k * 0.01, 1.05 + i * 0.1 + k * 0.01, t - 0.3 - i * 0.01)
                                    for i, s in enumerate(SYMS)])
            st.commit()

        # ── P3 the bot ──────────────────────────────────────────────────────────────────────────────────────────────────
        ok3, d3 = False, ""
        saved_time = OC.time
        try:
            fdb, ddb = _set_dbs("p3")
            st = CF.FeedStore(fdb)
            PL.reset_bot()
            TR.reset()
            clk = Clock(ep(10, 0))
            OC.time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep)
            PL._clock = clk                                   # insert stamps on the session's clock (as on a box)
            fx = OC.OptionsChainFetcher()
            want_ticks, want_reads = [], []
            early = None
            for k in range(40):
                ts = ep(10, 0, 15.0 * k)
                clk.t = ts
                seed_marks(st, ts, k)
                TR.begin(ts)
                if k == 1:
                    early = len(_rows(_pdb(ddb), "SELECT 1 FROM tick_series"))
                n = 2 if k % 5 == 0 else 1
                for j in range(n):
                    clk.t = ts + 0.2 + j * 0.5
                    fx._read_marks(SYMS[:6])
                    want_reads.append((clk.t, round(ts - 0.3, 6), len(SYMS), 6, ts))
                    if j == 0:
                        TR.chain_read(types.SimpleNamespace(marks_read_epoch=fx._marks_read[0],
                                                            marks_store_epoch=fx._marks_read[1]))
                want_ticks.append((ts, ts + 0.2, round(ts - 0.3, 6), n, ts + 15.0 if k < 39 else None))
            clk.t = ep(10, 0, 15.0 * 39 + 5.0)
            fx._read_marks(SYMS[:2])                          # still inside the last tick (another caller): recorded
            want_reads.append((clk.t, round(ep(10, 0, 15.0 * 39) - 0.3, 6), len(SYMS), 2, ep(10, 0, 15.0 * 39)))
            want_ticks[-1] = want_ticks[-1][:3] + (want_ticks[-1][3] + 1, None)
            PL.flush_bot(final=True)
            TR.reset()
            fx._read_marks(SYMS[:2])                          # no tick in progress: nothing
            PL.flush_bot()
            got_t = [(a, b, round(c, 6) if c else c, d, e) for (a, b, c, d, e) in _rows(
                _pdb(ddb), "SELECT tick_start_epoch, marks_read_epoch, marks_store_epoch, n_reads, next_tick_start_epoch"
                     " FROM tick_series ORDER BY ts_epoch")]
            got_r = [(a, round(b, 6), c, d, e) for (a, b, c, d, e) in _rows(
                _pdb(ddb), "SELECT read_epoch, store_epoch, n_rows, n_symbols, tick_start_epoch FROM marks_read_series"
                     " ORDER BY ts_epoch")]
            ok3 = got_t == want_ticks and got_r == want_reads and early == 0
            d3 = (f"ticks {len(got_t)}/{len(want_ticks)} equal={got_t == want_ticks}; reads {len(got_r)}/{len(want_reads)} "
                  f"equal={got_r == want_reads}; written before the cadence={early}"
                  + ("" if got_t == want_ticks else f"; first diff {next((a, b) for a, b in zip(got_t, want_ticks) if a != b)}"))
        except Exception as exc:                                    # noqa: BLE001
            d3 = f"{type(exc).__name__}: {exc}"
        finally:
            OC.time = saved_time
            PL._clock = REAL_CLOCK
            TR.reset()
        check("P3 THE BOT: one tick_series row per tick (start, next start, its chain read, n_reads) and one marks_read_series "
              "row per chain_marks read with the tick it belonged to; batched; no tick, no row", ok3, d3)

        # ── P4 overflow and failure ─────────────────────────────────────────────────────────────────────────────────────
        ok4, d4 = False, ""
        try:
            parts = []
            fdb, ddb = _set_dbs("p4")
            feed, st = new_feed(fdb)
            clk = Clock(ep(10, 0))
            PL._clock = clk
            feed._plog.flushes.cap = feed._plog.forming.cap = 5
            st_write = st.append_flush_log
            st.append_flush_log = lambda plog: 0              # the write never happens: the buffers fill
            for i in range(12):
                clk.t = ep(10, 0, 2.0 * i)
                feed._on_candle(candle(SYM, "1m", int((clk.t // 60) * 60000), 600, 601, 599, 600 + i / 100, 10 + i))
                feed._plog.fire(float(i))
                feed._flush()
            dropped = feed._plog.dropped
            st.append_flush_log = st_write
            clk.t = ep(10, 1, 0)
            feed._flush()
            r = _rows(fdb, "SELECT COUNT(*), MAX(dropped) FROM flush_series")[0]
            parts.append(f"dropped={dropped} rows={r}")
            p_a = dropped == 14 and r[0] == 5 and r[1] == 14
            # a raising store write: rows kept, candles committed
            fdb2, _ = _set_dbs("p4b")
            feed2, st2 = new_feed(fdb2)

            class _Boom:
                def __getattr__(self, n):
                    raise sqlite3.OperationalError("disk I/O error (planted)")
            for i in range(3):
                clk.t = ep(10, 0, 2.0 * i)
                feed2._on_candle(candle(SYM, "1m", int((clk.t // 60) * 60000), 600, 601, 599, 600 + i / 100, 10 + i))
                feed2._plog.fire(float(i))
                real_write = feed2._plog.write
                feed2._plog.write = lambda conn, _w=real_write: _w(_Boom())
                feed2._flush()
                feed2._plog.write = real_write
            kept = len(feed2._plog.flushes.rows)
            cand = _rows(fdb2, "SELECT COUNT(*) FROM candles WHERE interval='1m'")[0][0]
            clk.t = ep(10, 0, 10.0)
            feed2._flush()
            wrote = _rows(fdb2, "SELECT COUNT(*) FROM flush_series")[0][0]
            parts.append(f"raising write: kept={kept} candles={cand} later wrote={wrote}")
            p_b = kept == 3 and cand >= 1 and wrote == 3
            # every FlushLog method raising: _flush is unchanged
            fdb3, _ = _set_dbs("p4c")
            feed3, st3 = new_feed(fdb3)

            def _raise(*a, **k):
                raise RuntimeError("planted")
            for n in ("begin", "done", "write", "fire"):
                setattr(feed3._plog, n, _raise)
            feed3._on_candle(candle(SYM, "1m", int((ep(10, 0) // 60) * 60000), 600, 601, 599, 600.5, 10))
            try:
                n3 = feed3._flush()
                p_c = n3 == 1 and _rows(fdb3, "SELECT COUNT(*) FROM candles")[0][0] == 1
                parts.append(f"raising plog: _flush -> {n3}")
            except Exception as e:                                  # noqa: BLE001
                p_c = False
                parts.append(f"raising plog RAISED {e}")
            PL._clock = REAL_CLOCK
            # a locked derived store: bounded wait, rows kept, written later
            PL.reset_bot()
            TR.reset()
            TR.begin(ep(10, 0))
            os.environ["OT_DERIVED_DB"] = ddb
            lk = sqlite3.connect(_pdb(ddb), timeout=1)              # r199: the predict log's own store
            lk.execute("PRAGMA journal_mode=WAL")
            lk.execute("CREATE TABLE IF NOT EXISTS _x (a)")
            lk.commit()
            lk.execute("BEGIN EXCLUSIVE")
            PL.BOT._last_write = -1e9
            t0 = time.perf_counter()
            TR.begin(ep(10, 0, 15))
            waited = time.perf_counter() - t0
            held = len(PL.BOT.ticks.rows)
            lk.rollback()
            lk.close()
            PL.BOT._last_write = -1e9
            TR.begin(ep(10, 0, 30))
            n_after = len(_rows(_pdb(ddb), "SELECT 1 FROM tick_series"))
            parts.append(f"locked: waited {waited:.3f}s held={held} later rows={n_after}")
            p_d = waited < PL.BUSY_S + 0.2 and held == 1 and n_after == 2
            # an unwritable path never raises
            os.environ["OT_DERIVED_DB"] = "/proc/nonexistent/d.db"
            PL.reset_bot()
            try:
                TR.begin(ep(10, 1))
                TR.begin(ep(10, 1, 15))
                PL.flush_bot(final=True)
                p_e = PL.BOT.errors >= 1 and len(PL.BOT.ticks.rows) >= 1
                parts.append(f"unwritable: errors={PL.BOT.errors}")
            except Exception as e:                                  # noqa: BLE001
                p_e = False
                parts.append(f"unwritable RAISED {e}")
            PL.reset_bot()
            TR.reset()
            ok4 = p_a and p_b and p_c and p_d and p_e
            d4 = "; ".join(parts)
        except Exception as exc:                                    # noqa: BLE001
            d4 = f"{type(exc).__name__}: {exc}"
        finally:
            PL._clock = REAL_CLOCK
        check("P4 OVERFLOW AND FAILURE NEVER RAISE: full buffers drop and count; a failing write keeps its rows and the "
              "candles commit; a raising FlushLog leaves _flush unchanged; a locked derived store waits <= BUSY_S", ok4, d4)

        # ── P5 S3 ───────────────────────────────────────────────────────────────────────────────────────────────────────
        ok5, d5 = False, ""
        try:
            class FakeS3:
                def __init__(self):
                    self.store = {}

                def put_object(self, Bucket=None, Key=None, Body=None):
                    self.store[Key] = Body

                def get_object(self, Bucket=None, Key=None):
                    b = self.store[Key]
                    return {"Body": types.SimpleNamespace(read=lambda: b)}
            fdb, ddb = _set_dbs("p1")                         # P1's feed store (flush + forming rows)
            dsrc = os.path.join(_TD, "p3", "predict_log.db")  # P3's predict store (tick + read rows; r199)
            lists = ({"flush_series", "forming_bar_series"} <= set(SP.SERIES_TABLES)
                     and {"tick_series", "marks_read_series"} <= set(SP.PREDICT_SERIES_TABLES))
            s3 = FakeS3()
            led = {}
            SP.push_series(s3, "b", fdb, led, SYM, None)
            SP.push_series(s3, "b", dsrc, led, SYM, None, tables=SP.PREDICT_SERIES_TABLES, ns="dseries")
            n1 = len(s3.store)
            SP.push_series(s3, "b", fdb, led, SYM, None)
            SP.push_series(s3, "b", dsrc, led, SYM, None, tables=SP.PREDICT_SERIES_TABLES, ns="dseries")
            n2 = len(s3.store)
            import json
            shipped = {}
            for k, v in s3.store.items():
                tbl = k.split("/")[1]
                body = json.loads(v)
                rows = body.get("rows") if isinstance(body, dict) else None
                shipped[tbl] = shipped.get(tbl, 0) + (len(rows) if rows is not None else body.get("n_rows", 0))
            have = {t: _rows(fdb if t in SP.SERIES_TABLES else dsrc, f"SELECT COUNT(*) FROM {t}")[0][0]
                    for t in ("flush_series", "forming_bar_series", "tick_series", "marks_read_series")}
            keys_ok = all(any(k.startswith(f"{SP.PREFIX}/{t}/dt=2026-12-03/sym={SYM}/") for k in s3.store) for t in have)
            owed = set(SP.series_targets(fdb, SP.SERIES_TABLES)) | set(SP.series_targets(dsrc, SP.PREDICT_SERIES_TABLES))
            purge_ok = ({"flush_series", "forming_bar_series"} <= set(RP.ARTIFACT_DAYS)
                        and {"tick_series", "marks_read_series"} <= set(RP.PREDICT_ARTIFACT_DAYS)
                        and not (set(have) & set(RP.NEVER_PURGE)))
            ok5 = (lists and keys_ok and n1 == n2 and all(shipped.get(t) == have[t] and have[t] > 0 for t in have)
                   and set(have) <= owed and purge_ok)
            d5 = f"lists={lists} keys={keys_ok} objects {n1}->{n2} shipped={shipped} have={have} owed={sorted(owed & set(have))} purge={purge_ok}"
        except Exception as exc:                                    # noqa: BLE001
            d5 = f"{type(exc).__name__}: {exc}"
        check("P5 S3: the four tables are in the push lists, ship every row under raw/<table>/dt=/sym=, re-ship nothing, are "
              "owed by the --verify drain and have a purge (none NEVER_PURGE)", ok5, d5)

        # ── P6 overhead ─────────────────────────────────────────────────────────────────────────────────────────────────
        ok6, d6 = False, ""
        try:
            fdb, ddb = _set_dbs("p6")
            feed, st = new_feed(fdb)
            clk = Clock(ep(11, 0))
            PL._clock = clk
            on_t, off_t = [], []
            quotes = [f".QQQ261203C{500 + i}" for i in range(300)]
            for i in range(600):
                t = ep(11, 0, 2.05 * i)
                clk.t = t
                enabled = (i % 2 == 0)
                PL.ENABLED = enabled
                b = int((t // 60) * 60000)
                feed._on_candle(candle(SYM, "1m", b, 600, 601, 599, 600 + (i % 9) / 100, 100 + i))
                for iv in ("5m",):
                    feed._on_candle(candle(SYM, iv, int((t // 300) * 300000), 600, 601, 599, 600.1, 500 + i))
                for extra in ((SYM, "15m"), (SYM, "1h"), ("VIX", "1m")):
                    feed.buffer.setdefault(extra, {})[b] = (extra[0], extra[1], b, 20.0, 21.0, 19.0, 20.5, 0.0)
                for j, q in enumerate(quotes):
                    feed._quotes_buf[q] = (q, 1.0 + j / 1000, 1.05 + j / 1000, t)
                    feed._greeks_buf[q] = (q, 0.5, 0.01, -0.1, 0.05, 0.2, t)
                feed._plog.fire(float(i))
                t0 = time.perf_counter()
                feed._flush()
                (on_t if enabled else off_t).append(time.perf_counter() - t0)
            PL.ENABLED = True
            PL._clock = REAL_CLOCK
            med_on, med_off = statistics.median(on_t[5:]), statistics.median(off_t[5:])
            flush_add = (med_on - med_off) * 1000
            # per tick: begin + 2 reads + the batch write every 4th tick (60 s at 15 s ticks)
            PL.reset_bot()
            TR.reset()
            per = []
            for k in range(2000):
                if k % 4 == 0:
                    PL.BOT._last_write = -1e9
                t0 = time.perf_counter()
                TR.begin(ep(10, 0, 15.0 * k))
                PL.marks_read(ep(10, 0, 15.0 * k) + 0.1, ep(10, 0, 15.0 * k) - 0.5, 300, 40)
                PL.marks_read(ep(10, 0, 15.0 * k) + 0.6, ep(10, 0, 15.0 * k) - 0.2, 300, 2)
                per.append(time.perf_counter() - t0)
            PL.ENABLED = False
            base = []
            for k in range(2000):
                t0 = time.perf_counter()
                TR.begin(ep(10, 0, 15.0 * k))
                PL.marks_read(1, 1, 1, 1)
                PL.marks_read(1, 1, 1, 1)
                base.append(time.perf_counter() - t0)
            PL.ENABLED = True
            tick_add = (statistics.mean(per) - statistics.mean(base)) * 1000
            write_max = max(per) * 1000
            PL.reset_bot()
            TR.reset()
            ok6 = flush_add < 1.0 and tick_add < 0.5
            d6 = (f"per flush: median {med_off * 1000:.3f} ms off -> {med_on * 1000:.3f} ms on (+{flush_add:.3f} ms); "
                  f"per tick: +{tick_add * 1000:.1f} us mean (max tick incl. a batch write {write_max:.2f} ms)")
            print(f"       ({d6})")
        except Exception as exc:                                    # noqa: BLE001
            d6 = f"{type(exc).__name__}: {exc}"
        finally:
            PL.ENABLED = True
            PL._clock = REAL_CLOCK
        check("P6 OVERHEAD: median added cost per flush < 1.0 ms, mean added cost per tick < 0.5 ms", ok6, d6)

    # ── P7 no decision changes ──────────────────────────────────────────────────────────────────────────────────────
    ok7, d7 = False, ""
    try:
        from strategy import plan as PLAN
        from data.derived_store import DerivedStore

        def replay(mode):
            fdb, ddb = _set_dbs("p7_" + mode)
            PL.reset_bot()
            TR.reset()
            PL.ENABLED = mode != "off"
            saved = {}
            if mode == "raising":
                def _raise(*a, **k):
                    raise RuntimeError("planted")
                for n in ("tick_begin", "marks_read", "flush_bot"):
                    saved[n] = getattr(PL, n)
                    setattr(PL, n, _raise)
                for n in ("fire", "begin", "done", "write", "connected"):
                    saved["FL." + n] = getattr(PL.FlushLog, n)
                    setattr(PL.FlushLog, n, _raise)
            feed, st = new_feed(fdb)
            dstore = DerivedStore(ddb)
            PLAN.REGISTRY.clear()
            PLAN.bind_store(dstore)
            PLAN._TICK["n"], PLAN._TICK["ts"] = 0, 0.0
            plan = PLAN.Plan("PARK", checks=("mark", "spread", "age"))
            clk = Clock(0)
            oc_time = OC.time
            OC.time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep)
            cf_time = CF._time
            CF._time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep,
                                             perf_counter=time.perf_counter)
            PL._clock = clk
            try:
                fx = OC.OptionsChainFetcher()
                t = ep(9, 30, 0.0)
                tf = t
                k = 0
                end = ep(10, 30)
                while t < end:
                    k += 1
                    while tf < t:                         # the feed flushes between ticks
                        clk.t = tf
                        b = int((tf // 60) * 60000)
                        px = 600 + ((int(tf) * 7919) % 101 - 50) / 100
                        feed._on_candle(candle(SYM, "1m", b, 600, max(600, px) + 0.1, min(600, px) - 0.1, px,
                                               1000 + int(tf) % 997))
                        for i, s in enumerate(SYMS):
                            q = 1.0 + i * 0.1 + ((int(tf * 10) * (i + 3)) % 17) / 100
                            feed._quotes_buf[s] = (s, q, q + 0.05, tf - 0.4)
                        try:                              # as run() wires it
                            feed._plog.fire(tf)
                        except Exception:                 # noqa: BLE001
                            pass
                        feed._flush()
                        tf += 2.05
                    clk.t = t
                    PLAN.close_tick(dstore, SYM)
                    TR.begin(t)
                    PLAN.begin_tick(t)
                    clk.t = t + 0.15
                    _g, quotes = fx._read_marks(SYMS)
                    TR.chain_read(types.SimpleNamespace(marks_read_epoch=fx._marks_read[0],
                                                        marks_store_epoch=fx._marks_read[1]))
                    TR.adopt()
                    q = quotes.get(SYMS[5])
                    pt = plan.tick(spot=600.0, direction="CALL")
                    if q is None:
                        pt.check("mark", None, None)
                        pt.hold("no quote")
                    else:
                        mark = (q.bid_price + q.ask_price) / 2
                        pt.check("mark", round(mark, 4), mark < 1.6)
                        pt.check("spread", round(q.ask_price - q.bid_price, 4), True)
                        pt.check("age", round(t + 0.15 - q.updated_epoch, 3), None)
                        pt.quote_epoch = q.updated_epoch
                        if mark < 1.6:
                            pt.hold("mark under the line")
                        else:
                            pt.refuse("mark", "above the line")
                    t += 15.0
                clk.t = t
                PLAN.close_tick(dstore, SYM)
                try:                                      # the atexit hook (wrapped by atexit itself)
                    PL.flush_bot(final=True)
                except Exception:                         # noqa: BLE001
                    pass
            finally:
                OC.time = oc_time
                CF._time = cf_time
                PL._clock = REAL_CLOCK
                for n, v in saved.items():
                    if n.startswith("FL."):
                        setattr(PL.FlushLog, n[3:], v)
                    else:
                        setattr(PL, n, v)
                PL.ENABLED = True
                TR.reset()
            h = hashlib.sha256()
            counts = {}
            for db, sql, tag in ((ddb, "SELECT * FROM plan_tick ORDER BY rowid", "plan_tick"),
                                 (ddb, "SELECT * FROM plan_check ORDER BY rowid", "plan_check"),
                                 (fdb, "SELECT * FROM candles ORDER BY symbol, interval, ts_epoch_ms", "candles"),
                                 (fdb, "SELECT streamer_symbol, bid, ask, delta, gamma, theta, vega, iv, updated_epoch"
                                       " FROM chain_marks ORDER BY streamer_symbol", "chain_marks")):
                rr = _rows(db, sql)
                counts[tag] = len(rr)
                h.update(repr((tag, rr)).encode())
            extra = {t: len(_rows(fdb if t in PL.FEED_TABLES else _pdb(ddb), f"SELECT 1 FROM {t}"))
                     for t in PL.FEED_TABLES + PL.DERIVED_TABLES}
            return h.hexdigest()[:16], counts, extra

        if ABSENT:                                        # the tree before r179: the fixture's digest only
            on = off = rs = replay("off")
        else:
            on = replay("on")
            off = replay("off")
            rs = replay("raising")
        ok7 = (on[0] == off[0] == rs[0] == REPLAY_DIGEST and on[1]["plan_tick"] >= 200 and on[1]["plan_check"] >= 600
               and (ABSENT or all(v > 0 for v in on[2].values())) and not any(off[2].values())
               and not any(rs[2].values()))
        d7 = f"on={on} off={off} raising={rs} want={REPLAY_DIGEST}"
        print(f"       (digest on={on[0]} off={off[0]} raising={rs[0]}; rows {on[1]}; logged {on[2]})")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d7 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}"
    check("P7 NO DECISION CHANGES: the replayed 2026-12-03 09:30-10:30 fixture writes byte-identical plan_tick, "
          "plan_check, candles and chain_marks with predict_log on, off and raising", ok7, d7)

    if ABSENT:
        check("P8 (utils/predict_log absent)", False, "no predict log on this tree")
    else:
        # ── P8 disk per box-day ─────────────────────────────────────────────────────────────────────────────────────────
        ok8, d8 = False, ""
        try:
            fdb, ddb = _set_dbs("p8")
            clk = Clock(0)
            PL._clock = clk
            fl = PL.FlushLog(SYM)
            c = sqlite3.connect(fdb)
            c.execute("PRAGMA journal_mode=WAL")
            t, mono, n_fl = ep(9, 15), 0.0, 0
            end = ep(16, 5)
            while t < end:
                clk.t = t
                fl.fire(mono)
                b = int((t // 60) * 60000)
                buf = {(SYM, "1m"): {b: (SYM, "1m", b, 600.12, 600.55, 599.87, 600.31, 123456.0)}}
                if int(t) // 60 != int(t - 2.05) // 60:
                    buf[(SYM, "1m")][b - 60000] = (SYM, "1m", b - 60000, 600.1, 600.5, 599.8, 600.3, 223456.0)
                fl.begin(buf)
                fl.write(c)
                clk.t = t + 0.004
                fl.done(5, 300, 300)
                n_fl += 1
                t += 2.05
                mono += 2.05
                if n_fl % 500 == 0:
                    c.commit()
            fl.write(c)
            c.commit()
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            c.close()
            PL._clock = REAL_CLOCK
            PL.reset_bot()
            TR.reset()
            n_tk = 0
            t = ep(9, 15)
            while t < end:
                TR.begin(t)
                TR._LATEST["marks_read_epoch"], TR._LATEST["marks_store_epoch"] = t + 0.2, t - 0.4
                PL.BOT.on_read(t + 0.2, t - 0.4, 412, 46, t)
                PL.BOT.on_read(t + 3.1, t + 2.6, 412, 1, t)
                n_tk += 1
                t += 15.0
            PL.flush_bot(final=True)
            PL.reset_bot()
            TR.reset()

            def tbl_bytes(db, tbl):
                cc = sqlite3.connect(db)
                try:
                    return cc.execute("SELECT SUM(pgsize) FROM dbstat WHERE name LIKE ?", (f"%{tbl}%",)).fetchone()[0] or 0
                except sqlite3.Error:
                    return os.path.getsize(db)
                finally:
                    cc.close()
            sizes = {t_: tbl_bytes(fdb if t_ in PL.FEED_TABLES else _pdb(ddb), t_) for t_ in PL.FEED_TABLES + PL.DERIVED_TABLES}
            counts = {t_: _rows(fdb if t_ in PL.FEED_TABLES else _pdb(ddb), f"SELECT COUNT(*) FROM {t_}")[0][0] for t_ in sizes}
            total = sum(sizes.values())
            ok8 = total < 6 * 1024 * 1024 and counts["flush_series"] >= n_fl - 1 and counts["tick_series"] == n_tk
            d8 = ("per box-day " + ", ".join(f"{t_} {counts[t_]} rows {sizes[t_] / 1024:.0f} KB" for t_ in sizes)
                  + f"; total {total / 1024 / 1024:.2f} MB")
            print(f"       ({d8})")
        except Exception as exc:                                    # noqa: BLE001
            d8 = f"{type(exc).__name__}: {exc}"
        finally:
            PL._clock = REAL_CLOCK
        check("P8 DISK: a full 09:15-16:05 session of all four tables costs < 6 MB per box-day", ok8, d8)

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} check(s) failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
