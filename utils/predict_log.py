"""
utils/predict_log.py  v5.1
v5.1  2026-12-14  OTV5 r199 (LOG.6; REC-20261209-6, the operator 2026-12-11 "Yes to all") — THE BOT'S TWO SERIES GET THEIR
      OWN STORE, AND A WRITTEN / FAILED COUNT. PREDICT_LOCK_COUNT_20261209 (12-08 / 12-09, 9 boxes): no row lost, but on
      6 boxes another writer held derived_store.db's write lock for minutes at a time, the BUSY_S 0.25 s timeout never
      won, and tick_series / marks_read_series sat in memory all session (UNH 12-09: 1,450 + 1,450 rows kept at the last
      line) until the atexit flush, so a SIGKILL or OOM at the close would have lost the day. tick_series and
      marks_read_series are now written to predict_log.db (utils.paths.predict_db_path: beside derived_store.db, so it
      follows OT_DERIVED_DB to scratch; nothing else writes that file). Each tick_series row also carries `written`
      (rows this process committed before the batch) and `failed` (this process's failed batch writes so far), beside
      `dropped`; a store missing the columns gets them (ALTER TABLE ADD COLUMN). The final atexit flush logs one INFO
      "LOG.4 predict_log: session totals - N row(s) written in W batch(es), F failed write(s), D dropped, K unwritten".
      Shipping: warehouse/s3_push "predict_series" (the same raw/<table>/ keys and the same dseries| high-water, so the
      series continues); purge: warehouse/retention_purge PREDICT_ARTIFACT_DAYS. Record only, as before; the feed's two
      series (feed_store.db, inside its flush) are unchanged.
v5.0  2026-12-04  OTV5 r179 (LOG.4; record only) — new. THE FLUSH LATTICE, THE FORMING 1m ROW, EVERY TICK START AND EVERY
      chain_marks READ, RECORDED PER BOX-DAY (REC-20261204-1; the operator, 2026-12-04: "Yes. We absolutely have to
      leverage our predictive compute edge"). RECORD ONLY: nothing here is read by any decision, order, timing or sizing
      path; no broker call, no config key, no env read.

      WHY. OTVpro's replay (FEEDSIM) matched live's per-tick read on only part of the ticks: the residual came from the
      phase of the feed's flush lattice (harness 0.991 s vs live ~1.08-1.10 s, inferred from read epochs) and from the
      forming 1m row, and before this land tick_start_epoch was written only on ticks that wrote a plan_tick row (303 of
      ~1585 on QQQ 2026-11-25). With these four streams a replay knows when each flush fired and committed, what forming
      1m bar it carried, when every tick started, and every chain_marks read the tick made — so CONTROL can also measure
      predictive execution (the qualifying 1m close and our contract's mark, seconds ahead).

      FOUR SERIES TABLES (append-only; ts_epoch is the INSERT time, strictly increasing per writer, so s3_push's
      high-water push can never skip a row written one cycle late; the event times are their own columns):
        feed_store.db (written by the candle-feed process inside its own flush transaction, the same SQLite write it
        already makes; FEED_WINDOW_ET only, weekdays):
          flush_series       one row per flush: fire_epoch / fire_mono (the wall and monotonic instant the wake loop's
                             `now - last_flush >= FLUSH_INTERVAL_S` fired; NULL for the exception-path flush), gap_s
                             (since the previous fire on this process), start_epoch (top of _flush), commit_epoch (after
                             the store's commit: when a reader can first see the rows), n_candles / n_quotes / n_greeks,
                             seq (the process's flush number), conn (the process's connection number: the lattice
                             restarts at each connect), pid, dropped (rows this process has dropped so far)
          forming_bar_series  every 1m row of the box's own INSTRUMENT (RTH route) that the flush upserted, exactly as
                             handed to upsert_candles (bar_ts_ms, open, high, low, close, volume; forming=1 on the newest
                             bar of the flush), with the flush's seq / start_epoch / commit_epoch. A refused upsert
                             (FEED.9) is still recorded: this is what the vendor sent, not what the store kept.
        predict_log.db (r199; derived_store.db before) (written by the bot process, batched, on its own connection):
          tick_series        one row per main-loop tick: tick_start_epoch, the tick's own chain read (marks_read_epoch,
                             marks_store_epoch: utils/tick_reads), n_reads (chain_marks reads made during the tick),
                             next_tick_start_epoch (the following tick's start; NULL on the last tick of a process)
          marks_read_series  one row per chain_marks read (data/options_chain._read_marks, any caller while a main loop ticks): read_epoch,
                             store_epoch (the newest updated_epoch the read returned), n_rows (rows the SELECT returned),
                             n_symbols (symbols asked), tick_start_epoch (the tick in progress), thread
      Each row carries the box's own symbol (the s3_push allow-list). Names are NOT derived_*: in the warehouse
      raw/derived_<table> is push_derived's CDC namespace, and these are push_series tables (raw/<table>).

      NEVER BLOCKS, NEVER RAISES. Every entry point is wrapped; a failure is counted and logged at most once per
      LOG_EVERY_S. Buffers are bounded (MAX_ROWS each): a full buffer drops the new row and counts it. The feed's rows
      ride the flush transaction (no extra commit, no extra lock); the bot's rows are written every WRITE_EVERY_S from
      the top of a tick with a BUSY_S busy timeout (a locked store keeps the rows for the next try, up to MAX_ROWS).
      ENABLED = False turns every entry point into a no-op (the gate's off-mode; not a knob - no env, no config).
"""
from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

ENABLED = True
ET = ZoneInfo("America/New_York")
FEED_WINDOW_ET = ((9, 15), (16, 5))     # the feed records flushes from 09:15 to 16:05 ET, weekdays (the bot's wake to the close)
MAX_ROWS = 10_000                       # per buffer; ~1.2 h of flushes, ~40 h of ticks
WRITE_EVERY_S = 60.0                    # the bot's batch write cadence
WRITE_MAX_ROWS = 2_000                  # one batch at most
BUSY_S = 0.25                           # the bot's write never waits longer for the store's write lock
LOG_EVERY_S = 900.0

FEED_TABLES = ("flush_series", "forming_bar_series")
DERIVED_TABLES = ("tick_series", "marks_read_series")

FEED_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS flush_series (
        symbol TEXT NOT NULL, ts_epoch REAL NOT NULL,
        pid INTEGER, seq INTEGER, conn INTEGER,
        fire_epoch REAL, fire_mono REAL, gap_s REAL,
        start_epoch REAL, commit_epoch REAL,
        n_candles INTEGER, n_quotes INTEGER, n_greeks INTEGER, dropped INTEGER,
        PRIMARY KEY (symbol, ts_epoch))""",
    """CREATE TABLE IF NOT EXISTS forming_bar_series (
        symbol TEXT NOT NULL, ts_epoch REAL NOT NULL,
        pid INTEGER, seq INTEGER, start_epoch REAL, commit_epoch REAL,
        bar_ts_ms INTEGER, open REAL, high REAL, low REAL, close REAL, volume REAL, forming INTEGER,
        PRIMARY KEY (symbol, ts_epoch))""",
)
DERIVED_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS tick_series (
        symbol TEXT NOT NULL, ts_epoch REAL NOT NULL,
        pid INTEGER, tick_start_epoch REAL, marks_read_epoch REAL, marks_store_epoch REAL,
        n_reads INTEGER, next_tick_start_epoch REAL, dropped INTEGER,
        written INTEGER, failed INTEGER,
        PRIMARY KEY (symbol, ts_epoch))""",
    """CREATE TABLE IF NOT EXISTS marks_read_series (
        symbol TEXT NOT NULL, ts_epoch REAL NOT NULL,
        pid INTEGER, read_epoch REAL, store_epoch REAL, n_rows INTEGER, n_symbols INTEGER,
        tick_start_epoch REAL, thread TEXT,
        PRIMARY KEY (symbol, ts_epoch))""",
)
_FLUSH_SQL = ("INSERT OR IGNORE INTO flush_series (symbol, ts_epoch, pid, seq, conn, fire_epoch, fire_mono, gap_s,"
              " start_epoch, commit_epoch, n_candles, n_quotes, n_greeks, dropped) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)")
_FORM_SQL = ("INSERT OR IGNORE INTO forming_bar_series (symbol, ts_epoch, pid, seq, start_epoch, commit_epoch,"
             " bar_ts_ms, open, high, low, close, volume, forming) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)")
_TICK_SQL = ("INSERT OR IGNORE INTO tick_series (symbol, ts_epoch, pid, tick_start_epoch, marks_read_epoch,"
             " marks_store_epoch, n_reads, next_tick_start_epoch, dropped, written, failed)"
             " VALUES (?,?,?,?,?,?,?,?,?,?,?)")
_TICK_ADDED = (("written", "INTEGER"), ("failed", "INTEGER"))   # r199 (LOG.6): ALTERed onto an older store
_READ_SQL = ("INSERT OR IGNORE INTO marks_read_series (symbol, ts_epoch, pid, read_epoch, store_epoch, n_rows,"
             " n_symbols, tick_start_epoch, thread) VALUES (?,?,?,?,?,?,?,?,?)")

_clock = time.time                      # seams (the gate pins them)
_mono = time.monotonic


class _Buf:
    """A bounded, thread-safe row buffer: put() drops and counts when full; take(n) hands back the oldest n."""
    __slots__ = ("rows", "cap", "dropped", "_lk")

    def __init__(self, cap=None):
        self.rows, self.cap, self.dropped, self._lk = [], cap or MAX_ROWS, 0, threading.Lock()

    def put(self, row) -> bool:
        with self._lk:
            if len(self.rows) >= self.cap:
                self.dropped += 1
                return False
            self.rows.append(row)
            return True

    def take(self, n=None):
        with self._lk:
            if n is None or n >= len(self.rows):
                out, self.rows = self.rows, []
            else:
                out, self.rows = self.rows[:n], self.rows[n:]
            return out

    def unput(self, rows) -> None:
        """Put rows a failed write took back at the front, as far as the cap allows (the rest dropped and counted)."""
        with self._lk:
            room = max(0, self.cap - len(self.rows))
            keep = rows[:room]
            self.dropped += len(rows) - len(keep)
            self.rows = keep + self.rows


class _Throttle:
    def __init__(self):
        self.last, self.n = 0.0, 0

    def warn(self, msg, *args):
        self.n += 1
        try:
            now = time.monotonic()
            if now - self.last >= LOG_EVERY_S:
                self.last = now
                logger.warning("LOG.4 predict_log: " + msg + " (%d event(s) since the last line)", *args, self.n)
                self.n = 0
        except Exception:                                       # noqa: BLE001
            pass


def _stamps(n, last):
    """n strictly increasing insert stamps from now, above `last`."""
    t = max(_clock(), last + 1e-6)
    return [t + i * 1e-6 for i in range(n)]


def _in_window(epoch) -> bool:
    try:
        d = datetime.fromtimestamp(epoch, ET)
        if d.weekday() >= 5:
            return False
        hm = (d.hour, d.minute)
        return FEED_WINDOW_ET[0] <= hm < FEED_WINDOW_ET[1]
    except Exception:                                           # noqa: BLE001
        return False


# ── the feed side (data/candle_feed.py) ─────────────────────────────────────────────────────────────────────────────
class FlushLog:
    """Owned by one CandleFeed. fire() at the wake loop's flush instant, begin() at the top of _flush (before the buffer
    is consumed), write() inside _flush before the store's commit (it writes the rows of EARLIER flushes - their commit
    time is known only after their commit), done() after the commit."""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.pid = os.getpid()
        self.seq = 0
        self.conn = 0
        self.flushes = _Buf()
        self.forming = _Buf()
        self._fire = None            # (wall, mono) of the pending fire
        self._prev_fire_mono = None
        self._cur = None             # the flush in progress
        self._last_ts = 0.0
        self._schema = False
        self.errors = 0
        self._thr = _Throttle()

    @property
    def dropped(self) -> int:
        return self.flushes.dropped + self.forming.dropped

    def connected(self) -> None:
        try:
            self.conn += 1
            self._prev_fire_mono = None
        except Exception:                                       # noqa: BLE001
            pass

    def fire(self, mono_now) -> None:
        if not ENABLED:
            return
        try:
            self._fire = (_clock(), float(mono_now))
        except Exception:                                       # noqa: BLE001
            self._fire = None

    def begin(self, buffer) -> None:
        """buffer: CandleFeed.buffer ({(store_sym, interval): {ts_ms: row}}), read before _flush consumes it."""
        if not ENABLED:
            self._fire = None
            return
        try:
            fire, self._fire = self._fire, None
            start = _clock()
            self.seq += 1
            if not _in_window(fire[0] if fire else start):
                self._cur = None
                if fire:
                    self._prev_fire_mono = fire[1]
                return
            gap = None
            if fire and self._prev_fire_mono is not None:
                gap = fire[1] - self._prev_fire_mono
            if fire:
                self._prev_fire_mono = fire[1]
            bars = buffer.get((self.symbol, "1m")) or {}
            rows = [bars[k] for k in sorted(bars)] if bars else []
            self._cur = [fire, gap, start, rows]
        except Exception as exc:                                # noqa: BLE001
            self._cur = None
            self.errors += 1
            self._thr.warn("begin failed: %s", exc)

    def done(self, n_candles=0, n_quotes=0, n_greeks=0) -> None:
        if not ENABLED:
            return
        try:
            cur, self._cur = self._cur, None
            if cur is None:
                return
            fire, gap, start, rows = cur
            commit = _clock()
            seq = self.seq
            if not self.flushes.put((seq, self.conn, fire[0] if fire else None, fire[1] if fire else None, gap,
                                     start, commit, int(n_candles), int(n_quotes), int(n_greeks))):
                self._thr.warn("flush buffer full - row dropped (%d dropped so far)", self.dropped)
            last = len(rows) - 1
            for i, r in enumerate(rows):
                if not self.forming.put((seq, start, commit, int(r[2]), r[3], r[4], r[5], r[6], r[7],
                                         1 if i == last else 0)):
                    self._thr.warn("forming buffer full - row dropped (%d dropped so far)", self.dropped)
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self._thr.warn("done failed: %s", exc)

    def write(self, conn) -> int:
        """Inside the flush transaction (the caller holds the store's lock). -> rows written. Never raises."""
        if not ENABLED:
            return 0
        fl = fo = []
        try:
            fl, fo = self.flushes.take(), self.forming.take()
            if not fl and not fo:
                return 0
            if not self._schema:
                for s in FEED_SCHEMA:
                    conn.execute(s)
                self._schema = True
            ts = _stamps(len(fl) + len(fo), self._last_ts)
            self._last_ts = ts[-1]
            sym, pid, dr = self.symbol, self.pid, self.dropped
            conn.executemany(_FLUSH_SQL, [(sym, ts[i], pid) + r[:7] + r[7:10] + (dr,) for i, r in enumerate(fl)])
            k = len(fl)
            conn.executemany(_FORM_SQL, [(sym, ts[k + i], pid) + r for i, r in enumerate(fo)])
            return len(fl) + len(fo)
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self.flushes.unput(fl)
            self.forming.unput(fo)
            self._thr.warn("feed write failed (%d + %d rows kept for the next flush): %s", len(fl), len(fo), exc)
            return 0


# ── the bot side (utils/tick_reads, data/options_chain) ─────────────────────────────────────────────────────────────
class _BotLog:
    def __init__(self):
        self.ticks = _Buf()
        self.reads = _Buf()
        self.pid = os.getpid()
        self._open = None            # [tick_start, marks_read, marks_store, n_reads] of the tick in progress
        self._n_reads = 0
        self._last_write = 0.0
        self._last_ts = 0.0
        self._db = None
        self._path = None
        self._symbol = None
        self.errors = 0
        self.writes = 0
        self.rows_written = 0        # r199 (LOG.6): rows this process committed
        self.write_failed = 0        # r199 (LOG.6): batch writes that raised (their rows kept for the next try)
        self._thr = _Throttle()
        self._wlk = threading.Lock()

    @property
    def dropped(self) -> int:
        return self.ticks.dropped + self.reads.dropped

    def symbol(self) -> str:
        if self._symbol is None:
            try:
                from config import INSTRUMENT
                self._symbol = str(INSTRUMENT or "")
            except Exception:                                   # noqa: BLE001
                self._symbol = ""
        return self._symbol

    def on_tick(self, prev: dict, tick_start) -> None:
        """utils/tick_reads.begin, before it replaces the record: prev = the tick just ended (its reads)."""
        try:
            if prev and prev.get("tick_start_epoch"):
                self.ticks.put((prev.get("tick_start_epoch"), prev.get("marks_read_epoch"),
                                prev.get("marks_store_epoch"), self._n_reads, _pos(tick_start)))
            self._n_reads = 0
            self.maybe_write()
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self._thr.warn("tick record failed: %s", exc)

    def on_read(self, read_epoch, store_epoch, n_rows, n_symbols, tick_start) -> None:
        try:
            self._n_reads += 1
            self.reads.put((_pos(read_epoch), _pos(store_epoch), int(n_rows), int(n_symbols), _pos(tick_start),
                            threading.current_thread().name[:40]))
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self._thr.warn("read record failed: %s", exc)

    def _conn(self):
        from utils.paths import predict_db_path       # r199 (LOG.6): its own store, no other writer
        p = predict_db_path()
        if self._db is None or self._path != p:
            c = sqlite3.connect(p, timeout=BUSY_S, check_same_thread=False)
            c.execute("PRAGMA journal_mode=WAL;")
            c.execute("PRAGMA synchronous=NORMAL;")
            c.execute("PRAGMA journal_size_limit=134217728;")
            for s in DERIVED_SCHEMA:
                c.execute(s)
            have = {r[1] for r in c.execute("PRAGMA table_info(tick_series)")}
            for col, typ in _TICK_ADDED:
                if col not in have:
                    c.execute("ALTER TABLE tick_series ADD COLUMN %s %s" % (col, typ))
            c.commit()
            self._db, self._path = c, p
        return self._db

    def maybe_write(self, force: bool = False) -> int:
        now = time.monotonic()
        if not force and now - self._last_write < WRITE_EVERY_S \
                and len(self.ticks.rows) + len(self.reads.rows) < WRITE_MAX_ROWS:
            return 0
        if not self._wlk.acquire(blocking=False):
            return 0
        tk = rd = []
        try:
            self._last_write = now
            tk, rd = self.ticks.take(WRITE_MAX_ROWS), self.reads.take(WRITE_MAX_ROWS)
            if not tk and not rd:
                return 0
            c = self._conn()
            ts = _stamps(len(tk) + len(rd), self._last_ts)
            sym, pid, dr = self.symbol(), self.pid, self.dropped
            wr, fl = self.rows_written, self.write_failed
            with c:
                c.executemany(_TICK_SQL, [(sym, ts[i], pid) + r + (dr, wr, fl) for i, r in enumerate(tk)])
                k = len(tk)
                c.executemany(_READ_SQL, [(sym, ts[k + i], pid) + r for i, r in enumerate(rd)])
            self._last_ts = ts[-1]
            self.writes += 1
            self.rows_written += len(tk) + len(rd)
            return len(tk) + len(rd)
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self.write_failed += 1
            self.ticks.unput(tk)
            self.reads.unput(rd)
            try:
                if self._db is not None:
                    self._db.close()
            except Exception:                                   # noqa: BLE001
                pass
            self._db = None
            self._thr.warn("derived write failed (%d + %d rows kept): %s", len(tk), len(rd), exc)
            return 0
        finally:
            self._wlk.release()


def _pos(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


BOT = _BotLog()


def tick_begin(prev: dict, tick_start) -> None:
    """Called by utils/tick_reads.begin. Never raises."""
    if not ENABLED:
        return
    try:
        BOT.on_tick(prev, tick_start)
    except Exception:                                           # noqa: BLE001
        pass


def marks_read(read_epoch, store_epoch, n_rows, n_symbols) -> None:
    """Called by data/options_chain._read_marks after a successful SELECT. Never raises."""
    if not ENABLED:
        return
    try:
        from utils import tick_reads as _tr
        ts = _tr.latest().get("tick_start_epoch")
        if ts:                                                  # a main loop is ticking (a probe tool records nothing)
            BOT.on_read(read_epoch, store_epoch, n_rows, n_symbols, ts)
    except Exception:                                           # noqa: BLE001
        pass


def flush_bot(final: bool = False) -> int:
    """Write what the bot has buffered now (atexit; the gate). final: the open tick is recorded first."""
    if not ENABLED:
        return 0
    try:
        if final:
            from utils import tick_reads as _tr
            prev = _tr.latest()
            if prev.get("tick_start_epoch"):
                BOT.ticks.put((prev.get("tick_start_epoch"), prev.get("marks_read_epoch"),
                               prev.get("marks_store_epoch"), BOT._n_reads, None))
                BOT._n_reads = 0
        n = BOT.maybe_write(force=True)
        if final:
            # r199 (LOG.6): the session's written-vs-failed count, once, at the process's end
            logger.info("LOG.4 predict_log: session totals - %d row(s) written in %d batch(es), %d failed write(s), "
                        "%d dropped, %d unwritten", BOT.rows_written, BOT.writes, BOT.write_failed, BOT.dropped,
                        len(BOT.ticks.rows) + len(BOT.reads.rows))
        return n
    except Exception:                                           # noqa: BLE001
        return 0


def reset_bot() -> None:
    global BOT
    try:
        if BOT._db is not None:
            BOT._db.close()
    except Exception:                                           # noqa: BLE001
        pass
    BOT = _BotLog()


try:
    import atexit as _atexit
    _atexit.register(lambda: flush_bot(final=True))
except Exception:                                               # noqa: BLE001
    pass
