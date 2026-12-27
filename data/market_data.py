"""
data/market_data.py  v5.3
v5.3  2026-12-27  OTV5 r233 (BLIND.4; REC-20261203-12, INCIDENT BLIND_20261203; alert only) — "SIGHT RESTORED" NEEDS A FRESH
      1m BAR. NEW _last_sight / take_sight(): fetch_candles notes the moment it returns a 1m frame in RTH whose newest bar
      is inside its stale limit with nothing recorded (the one proof the bot can see); main._check_blindness takes it
      once per tick. Nothing else read here changes: every frame, record and refusal is as before.
v5.2  2026-12-16  OTV5 r204 (BLIND.3; alert only; REC-20261216-6) — A QUIET FIRST MINUTE IS NOT BLINDNESS. BARS_STALE is
      not recorded on a symbol in RTH until the session's first valid trade has reached the store (a 1m bar of this
      symbol stamped at or after today's SESSION_OPEN_HM, poison-filtered like every read), for at most
      FIRST_TRADE_GRACE_S (300 s) after the open. 2026-12-16 (and 12-14) CVX: from 09:30:05 to 09:30:33 every 1m frame
      still ended on the prior session's 15:59 bar (CVX's first trade printed 09:30:43, its first 1m bar 09:30:46), so
      BARS_STALE was recorded every tick and the latch paged BOT IS BLIND. NEW FIRST_TRADE_GRACE_S and
      NEW _awaiting_first_trade(symbol, now) (one read-only MAX(ts_epoch_ms) of the symbol's 1m rows, made only when
      a frame is already past its stale limit in RTH; an unreadable store answers False, i.e. records as before). Once
      the first trade is in, or past the grace, BARS_STALE is recorded and paged exactly as before, on every
      timeframe; HEARTBEAT_STALE, STORE_MISSING, NO_BARS, ALL_NAN and EMPTY_SESSION are untouched. The frame returned
      is the same in every case (OT_BLIND_REFUSE refuses only a recorded BARS_STALE, as before).
v5.1  2026-12-12  OTV5 r191 (PRE.7; record only) — fetch_quote leaves WHERE its price came from in LAST_QUOTE (src
      candle_1m_close / rest_mark / rest_mid / rest_last, rx, price; contract v1.1b s2.5 u_used_src / u_used_rx): for the
      store's 1m close, rx is feed_meta.last_write_epoch for (symbol, '1m') read on the same connection right after the
      candle SELECT (one PK read, wrapped: the write the price came from, not a later one); for REST, the call time.
      Every returned value, fallback and log line is unchanged; nothing decides on LAST_QUOTE.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.1  2026-09-25  OTV4TEST r143 — HEARTBEAT_STALE SAYS WHAT IT SAW. `_feed_alive` returned
      False both for an old heartbeat AND for a read that RAISED, and the BLIND line
      named only the threshold - so on 2026-09-25 "unable to open database file"
      (the process out of file handles) was logged for a day as a stale feed while
      the heartbeat was 0.4s old. It now records the reason - the age, "no heartbeat
      row", or the exception text - and the BLIND detail carries it. Log-only.
Frame accessors over the candle store, with staleness refusal.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

options_trader_v3/data/market_data.py — Underlying price data (candles + live
quote). v3.3
Candle history:    shared TastyTrade/DXFeed store (written by candle_feed.py —
                   the ONLY DXFeed subscription on the box)
Live quote:        shared store primary (latest 1m close), TastyTrade SDK
                   market-data endpoint secondary
YAHOO-FINANCE PURGE / data stream mapping optimization.
        The legacy Yahoo-Finance client removed entirely (it was a DIFFERENT series than the DXLink/DXFeed tape
        the bot trades and logs on — provably divergent on the 5-minute
        opening range). This module now READS the on-box shared SQLite store
        maintained by data/candle_feed.py (one producer, many readers). No
        network, no DXFeed, no Yahoo anywhere in this module. Public contract of
        fetch_candles / fetch_quote / fetch_all_candles preserved EXACTLY so
        data_cache.py, all four engines, main.py, get_orb_range.py, query.py,
        and the off-repo shadow observer (via get_cache()) need zero changes.
        The legacy Yahoo period map was deleted.
        Failure semantics — fail loud, never silently short:
          * Store missing/empty, or feed heartbeat older than OT_FEED_STALE_S
            (default 120s) => return None + WARNING. A crashed candle-feed
            surfaces as "no data", never as stale numbers driving decisions.
          * A young session with only 6 one-minute bars is REAL data, not
            failure — return the bars we have. A 25-bar window legitimately
            cannot fill until ~25 minutes in; that is arithmetic, not a bug.
          * Intraday windows (1m/5m/15m) are NOT padded across the overnight
            gap with the prior session's bars: they are scoped to the most
            recent session present in the store. (Escape hatch:
            OT_FEED_INTRADAY_SCOPE=continuous restores multi-session windows.)
            1h/1d naturally span sessions.
REGRESSION FIX: session-scoping now applies to 1m ONLY.
        Scoping 5m/15m as well broke the prior-session carry in
        get_orb_range.py (no priors visible ⇒ "no valid opening range found in
        lookback window" every tick, orb_range.json never refreshed — GLD and
        GOOGL, 2026-07-13) and silently forced trend_engine's 5m vote to NEUTRAL
        until ~14:05 ET (EMA_SLOW+5 = 55 bars unreachable in a session-scoped
        window). The no-overnight-padding rule belongs to the 25-bar 1-minute
        RANGING slope window and nothing else. 5m/15m/1h/1d are continuous.
POISON-CANDLE GUARD (consumer side). DXFeed intermittently
        emits a junk candle at the signed-32-bit rollover (ts=2147483648xxx ms =>
        2038) with all prices 0.0 (observed live: GOOGL 1m then 15m, 2026-07-13).
        It sorted to the top of the ts DESC window, computed a NEGATIVE age (thus
        passing the freshness check) and returned close=0.0 — which run_analysis
        reads as falsy => "Could not fetch current price" => the tick loop died
        EVERY TICK while systemd still reported the unit ACTIVE. Silent and total.
        fetch_quote() and fetch_candles() now exclude non-positive prices and
        future-dated bars at the SQL layer, and fetch_quote re-asserts a
        non-negative age before returning. Feed-side fix: data/candle_feed.py v3.2.
BAR-RECENCY GUARD + BLINDNESS RECORD. The heartbeat proves
        the PRODUCER is alive; it does NOT prove the BARS are current. A feed
        writing 15-minute-stale bars has a perfectly fresh `__feed__/heartbeat`
        row, so `_feed_alive()` passes and every engine reading 5m/15m/1h frames
        consumes delayed data with NO signal anywhere. Only fetch_quote was
        protected (QUOTE_MAX_AGE_S re-asserts bar age on the price path);
        fetch_candles had no recency check at all. Not a sandbox-only concern —
        any fault that keeps the writer running while data lags (a DXLink
        subscription silently ceasing on one interval, a partial fault after a
        reconnect) produces the same silent staleness.
        Now: every fetch_candles return computes the newest bar's age against
        that timeframe's own bar width and flags it past STALE_BAR_MULTIPLE
        (default 3.0 widths) during RTH.
        WARN-ONLY BY DEFAULT — a stale frame is still returned, because refusing
        one would halt trading on a false positive. Set OT_BLIND_REFUSE=True to
        return None instead; that is a trading-behaviour change and ships OFF.
        Every blind condition (store missing, heartbeat stale, no bars, all-NaN,
        empty session scope, stale bars) now also records a FORENSIC SNAPSHOT via
        record_blindness() — cause code plus the measured fields — retrievable
        with last_blindness(). The tick loop latches on it and alerts; the
        snapshot is captured at the moment of failure, not at alert time, because
        by the time a latch trips the conditions have often already changed.
"""

import logging
import os
import sqlite3
import time as _time
from datetime import datetime, time as dtime
from typing import Optional, Dict
from zoneinfo import ZoneInfo

import pandas as pd

from data.tasty_client import get_session
from data.candle_feed import feed_db_path, SESSION_OPEN_HM
from utils.time_utils import is_rth        # v3.3: recency is judged in-session only
from config import INSTRUMENT, TIMEFRAMES

logger = logging.getLogger(__name__)
ET = ZoneInfo("America/New_York")

FEED_STALE_S     = float(os.environ.get("OT_FEED_STALE_S", "120"))
INTRADAY_SCOPE   = os.environ.get("OT_FEED_INTRADAY_SCOPE", "session").lower()
# v3.1: ONLY 1m is session-scoped. The no-overnight-padding rule exists for the
# RANGING slope/angle read, which is computed on a 25-bar 1-MINUTE window — a
# window that must never bleed across the overnight gap. It was never meant for
# 5m/15m, and applying it there broke two things:
#   • get_orb_range.py could see NO prior sessions, so its last-valid-prior carry
#     was always empty; if today's 09:30 bar hadn't landed in the store yet it
#     raised "no valid opening range found in lookback window" every tick and
#     never refreshed orb_range.json (GLD/GOOGL, 2026-07-13).
#   • trend_engine needs EMA_SLOW+5 = 55 bars; session-scoped 5m doesn't reach 55
#     until ~14:05 ET, silently forcing the 5m trend vote to NEUTRAL all morning.
# 5m/15m/1h therefore return continuous multi-session history, as in v2.
INTRADAY_TFS     = ("1m",)
QUOTE_MAX_AGE_S  = 180.0     # latest 1m bar older than this => not a live quote

# ── v3.3 BAR RECENCY ─────────────────────────────────────────────────────────
# Seconds per bar, so staleness is judged against the timeframe's OWN cadence:
# a 5m frame whose newest bar is 12 minutes old is late; a 1h frame is not.
TF_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}
# How many bar-widths past the newest bar before the frame is called stale. 3.0
# tolerates one missed bar plus jitter without crying wolf; a genuine 15-minute
# delay on a 5m frame is 3x over even at this setting.
STALE_BAR_MULTIPLE = float(os.environ.get("OT_STALE_BAR_MULTIPLE", "3.0"))
# r204 (BLIND.3; REC-20261216-6) — A QUIET FIRST MINUTE IS NOT BLINDNESS. Until a symbol's first trade of the session
# reaches the store, its newest bar is the prior session's last one (CVX 2026-12-16: 15:59, ~48,667 s old at 09:30:05,
# first trade 09:30:43) and every frame is "stale" by arithmetic, not by fault. BARS_STALE is therefore not recorded
# until a 1m bar of this symbol stamped at or after today's open exists - for at most this many seconds after the
# open. Past it, a symbol with no bar of today is recorded BARS_STALE as before (a subscription dead from the open
# still pages; r201's 09:40 NO OPENING RANGE page is the second net). A module constant: no env key, no config.
FIRST_TRADE_GRACE_S = 300.0
# Ships OFF. True makes a stale frame return None (refuse to serve) instead of
# serving it with a WARNING. This CHANGES TRADING BEHAVIOUR — a false positive
# halts the tick loop — so it is opt-in and wants evidence before it is enabled.
BLIND_REFUSE = os.environ.get("OT_BLIND_REFUSE", "False") == "True"

# Forensic record of the most recent blind condition. The alert path reads this
# instead of re-deriving the cause, so what gets reported is what was actually
# measured at the moment of failure — see record_blindness().
_last_blind: Optional[Dict] = None


def record_blindness(cause: str, symbol: str, timeframe: str, **fields):
    """Record WHY the bot could not see, with the measured values.

    The operator's requirement (2026-08-01) is that any blinding condition —
    feed down, stale data, dead heartbeat, or anything else — pages immediately
    AND logs the exact conditions, so the outage can be troubleshot afterwards
    rather than guessed at. Enumerating causes would only ever cover the
    failures already thought of, so every return-None path in this module funnels
    here and the tick loop latches on the symptom.
    """
    global _last_blind
    _last_blind = {"cause": cause, "symbol": symbol, "timeframe": timeframe,
                   "at": _time.time(), "fields": dict(fields)}
    # The record is ALWAYS kept — callers that run outside the session
    # (get_orb_range, status.py, the EOD chain) still get an accurate answer
    # from last_blindness(). Only the LOG LEVEL is gated: before the open and
    # after the close a missing or thin frame is expected, and warning about it
    # every cycle trains the operator to ignore the one channel that matters
    # during RTH.
    detail = " ".join(f"{k}={v}" for k, v in fields.items())
    if is_rth():
        logger.warning("BLIND %s | %s %s | %s", cause, symbol, timeframe, detail)
    else:
        logger.debug("blind %s outside RTH | %s %s | %s",
                     cause, symbol, timeframe, detail)


def last_blindness() -> Optional[Dict]:
    """The most recent blindness record, or None if nothing has failed."""
    return _last_blind


_last_sight: Optional[float] = None    # r233 (BLIND.4): the last fresh RTH 1m read, epoch s (None = none since taken)


def take_sight() -> bool:
    """r233 (BLIND.4) — True once if a fresh 1m bar was read in RTH since the last call (fetch_candles' clean 1m
    return), then forgotten. The blindness latch may only call a blind episode over on such a read."""
    global _last_sight
    saw, _last_sight = _last_sight is not None, None
    return saw


def clear_blindness():
    """Called once the bot is seeing again, so a recovery notice can be sent."""
    global _last_blind
    _last_blind = None


def _bar_age_s(df) -> float:
    """Seconds since the newest bar in the frame closed."""
    return _time.time() - (df.index[-1].timestamp())


def _awaiting_first_trade(symbol: str, now: Optional[float] = None) -> bool:
    """r204 (BLIND.3) — True while `symbol`'s session has not had its first valid trade yet: no 1m bar of the symbol
    stamped at or after today's SESSION_OPEN_HM (ET) is in the store (the poison filter of fetch_candles applies), and
    `now` is within FIRST_TRADE_GRACE_S of that open. False otherwise - before the open, past the grace, once the
    first trade is in, or when the store cannot be read (fail toward recording: the page goes out as before).
    One read-only query, made only when a frame is already past its stale limit in RTH. Never raises."""
    try:
        now = _time.time() if now is None else float(now)
        open_dt = datetime.combine(datetime.fromtimestamp(now, ET).date(), dtime(*SESSION_OPEN_HM), tzinfo=ET)
        open_s = open_dt.timestamp()
        if not (open_s <= now <= open_s + FIRST_TRADE_GRACE_S):
            return False
        conn = _connect_ro()
        if conn is None:
            return False
        try:
            row = conn.execute(
                "SELECT MAX(ts_epoch_ms) FROM candles WHERE symbol=? AND interval='1m' "
                "AND close > 0 AND open > 0 AND ts_epoch_ms <= ?",
                (symbol, int((now + 172_800) * 1000))).fetchone()
        finally:
            conn.close()
        newest_ms = row[0] if row else None
        return newest_ms is None or float(newest_ms) < open_s * 1000.0
    except Exception:                                           # noqa: BLE001
        return False


def _connect_ro() -> Optional[sqlite3.Connection]:
    path = feed_db_path()
    if not os.path.exists(path):
        return None
    try:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5.0)
    except Exception as e:
        logger.warning(f"feed store open failed ({path}): {e}")
        return None


_ALIVE_WHY = {"why": ""}     # r143: the reason the last _feed_alive() said False


def _feed_alive(conn: sqlite3.Connection) -> bool:
    """True iff candle_feed's heartbeat is fresh. This is the dead-feed guard:
    a crashed producer must surface as None, not stale numbers.
    🔴 r143 — a False now leaves its REASON in `_ALIVE_WHY` (the heartbeat's age,
    no row, or the exception), because "stale" and "could not read" are
    different faults and the second one hid a file-handle leak for a day."""
    try:
        cur = conn.execute(
            "SELECT last_write_epoch FROM feed_meta "
            "WHERE symbol='__feed__' AND interval='heartbeat'")
        row = cur.fetchone()
    except Exception as exc:                                    # noqa: BLE001
        _ALIVE_WHY["why"] = f"heartbeat READ FAILED ({type(exc).__name__}: {exc})"
        return False
    if not row:
        _ALIVE_WHY["why"] = "no heartbeat row"
        return False
    age = _time.time() - float(row[0])
    _ALIVE_WHY["why"] = "" if age <= FEED_STALE_S else f"heartbeat {age:.0f}s old"
    return age <= FEED_STALE_S


def fetch_candles(symbol: str, timeframe: str, count: int) -> Optional[pd.DataFrame]:
    """
    Fetch OHLCV candles from the shared TastyTrade feed store.

    Args:
        symbol:     e.g. "QQQ", "SPY", "SPX", "VIX"
        timeframe:  "1m", "5m", "15m", "1h", "1d"
        count:      Number of most-recent candles to return

    Returns:
        DataFrame with columns [open, high, low, close, volume] (lowercase),
        tz-aware DatetimeIndex in America/New_York, ascending, NaNs dropped,
        at most the last `count` rows. None (never a silent short frame caused
        by feed death) when the store is missing, empty for the symbol, or the
        feed heartbeat is stale.
    """
    conn = _connect_ro()
    if conn is None:
        record_blindness("STORE_MISSING", symbol, timeframe,
                         path=feed_db_path())
        return None
    try:
        if not _feed_alive(conn):
            record_blindness("HEARTBEAT_STALE", symbol, timeframe,
                             threshold_s=f"{FEED_STALE_S:.0f}",
                             saw=_ALIVE_WHY["why"] or "unknown")
            return None

        fetch_n = max(count * 3, count + 10)   # margin for NaN drops / scoping
        # Poison filter (v3.1): exclude non-positive prices and future-dated bars
        # (DXFeed 2**31 rollover junk). A 2038-stamped bar would otherwise sort to
        # the top of the DESC window and land at the END of the ascending frame —
        # i.e. it would masquerade as the newest bar to every engine.
        cur = conn.execute(
            "SELECT ts_epoch_ms, open, high, low, close, volume FROM candles "
            "WHERE symbol=? AND interval=? AND close > 0 AND open > 0 "
            "AND ts_epoch_ms <= ? "
            "ORDER BY ts_epoch_ms DESC LIMIT ?",
            (symbol, timeframe, int((_time.time() + 172_800) * 1000), fetch_n))
        rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        record_blindness("NO_BARS", symbol, timeframe, rows=0)
        return None

    rows.reverse()                              # ascending
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"])
    idx = pd.to_datetime(df.pop("ts"), unit="ms", utc=True).dt.tz_convert(ET)
    df.index = pd.DatetimeIndex(idx)
    df = df.dropna(subset=["open", "high", "low", "close"])
    if df.empty:
        record_blindness("ALL_NAN", symbol, timeframe, rows=len(rows))
        return None

    # Intraday scope: never pad the window across the overnight gap with the
    # prior session's bars. Scope 1m/5m/15m to the most recent session in the
    # frame. Fewer-than-count early in the session is real data, not failure.
    if timeframe in INTRADAY_TFS and INTRADAY_SCOPE != "continuous":
        last_ts = df.index[-1]
        session_open = datetime.combine(
            last_ts.date(), dtime(*SESSION_OPEN_HM), tzinfo=ET)
        df = df[df.index >= session_open]
        if df.empty:
            record_blindness("EMPTY_SESSION", symbol, timeframe,
                             session_open=str(session_open))
            return None

    if len(df) > count:
        df = df.iloc[-count:]

    # v3.3 RECENCY. The heartbeat says the writer is alive; this says the DATA is
    # current. Judged against the timeframe's own bar width, and only during RTH —
    # outside the session every frame is legitimately old and flagging it would
    # make the alarm meaningless exactly when nobody is trading.
    width = TF_SECONDS.get(timeframe)
    if width and is_rth():
        age = _bar_age_s(df)
        limit = width * STALE_BAR_MULTIPLE
        if age > limit and _awaiting_first_trade(symbol):
            # r204 (BLIND.3): no trade of this session yet - the prior session's bars, not blindness
            logger.debug("%s %s: newest bar %s (%.0fs) - the session's first trade is not in yet; not BARS_STALE",
                         symbol, timeframe, df.index[-1], age)
        elif age > limit:
            record_blindness("BARS_STALE", symbol, timeframe,
                             newest_bar=str(df.index[-1]),
                             age_s=f"{age:.0f}", limit_s=f"{limit:.0f}",
                             bars=len(df), refused=BLIND_REFUSE)
            if BLIND_REFUSE:
                return None
        elif timeframe == "1m":
            global _last_sight
            _last_sight = _time.time()      # r233 (BLIND.4): a fresh 1m bar was READ - the proof "sight restored" needs

    logger.debug(f"{symbol} {timeframe}: {len(df)} candles via feed store")
    return df


LAST_QUOTE: dict = {}       # r191 (PRE.7; record only): {"src", "rx", "price"} of fetch_quote's last returned value


def _note_quote(src, rx, price) -> None:
    try:
        LAST_QUOTE.clear()
        LAST_QUOTE.update(src=src, rx=rx, price=price)
    except Exception:                                           # noqa: BLE001
        pass


def fetch_quote(symbol: str) -> Optional[float]:
    """
    Fetch current price.
    Primary:   shared feed store — latest 1m bar close (fresh, same tape the
               bot trades on)
    Secondary: TastyTrade SDK market-data endpoint (REST, same broker)

    Returns:
        Current price as float, or None on failure.
    """
    # Primary: feed store latest 1m close
    conn = _connect_ro()
    if conn is not None:
        try:
            if _feed_alive(conn):
                cur = conn.execute(
                    "SELECT ts_epoch_ms, close FROM candles "
                    "WHERE symbol=? AND interval='1m' AND close > 0 "
                    "AND ts_epoch_ms <= ? "
                    "ORDER BY ts_epoch_ms DESC LIMIT 1",
                    (symbol, int((_time.time() + 172_800) * 1000)))
                row = cur.fetchone()
                if row and row[1] is not None:
                    age = _time.time() - (float(row[0]) / 1000.0)
                    price = float(row[1])
                    # A quote must be POSITIVE and NOT from the future. A poison
                    # bar (DXFeed 2**31 rollover ts, close=0.0 — GOOGL 2026-07-13)
                    # would otherwise win the ORDER BY, compute a NEGATIVE age
                    # (passing the freshness check) and return 0.0, which
                    # run_analysis reads as falsy => "Could not fetch current
                    # price" => dead tick loop while the unit reports ACTIVE.
                    # The SQL filters it, and 0 <= age re-asserts it here.
                    if price > 0 and 0 <= age <= QUOTE_MAX_AGE_S:
                        try:                                    # r191 (PRE.7): record only, after the price is chosen
                            _m = conn.execute("SELECT last_write_epoch FROM feed_meta WHERE symbol=? AND "
                                              "interval='1m'", (symbol,)).fetchone()
                            _note_quote("candle_1m_close", float(_m[0]) if _m and _m[0] is not None else None, price)
                        except Exception:                       # noqa: BLE001
                            _note_quote("candle_1m_close", None, price)
                        return price
                    logger.debug(f"store 1m bar for {symbol} unusable "
                                 f"(price={price} age={age:.0f}s) — "
                                 f"falling back to TastyTrade REST quote")
        except Exception as e:
            logger.debug(f"store quote failed for {symbol}: {e}")
        finally:
            conn.close()

    # Secondary: TastyTrade SDK
    try:
        from tastytrade.market_data import get_market_data
        from tastytrade.order import InstrumentType
        from data.tasty_client import run_async

        session   = get_session()
        inst_type = (InstrumentType.INDEX if symbol in ("SPX", "VIX")
                     else InstrumentType.EQUITY)
        _rest_at  = _time.time()                                # r191 (PRE.7): record only - the REST call time
        md        = run_async(get_market_data(session, symbol, inst_type))

        if md and md.mark is not None:
            _note_quote("rest_mark", _rest_at, float(md.mark))
            return float(md.mark)
        if md and md.bid is not None and md.ask is not None:
            _note_quote("rest_mid", _rest_at, float((md.bid + md.ask) / 2))
            return float((md.bid + md.ask) / 2)
        if md and md.last is not None:
            _note_quote("rest_last", _rest_at, float(md.last))
            return float(md.last)

    except Exception as e:
        logger.debug(f"TastyTrade quote unavailable for {symbol}: {e}")

    return None


def fetch_all_candles(symbol: str = INSTRUMENT) -> Dict[str, Optional[pd.DataFrame]]:
    """Fetch all configured timeframes for the underlying."""
    result = {}
    for tf, cfg in TIMEFRAMES.items():
        df = fetch_candles(symbol, tf, cfg["candles"])
        result[tf] = df
        if df is not None:
            logger.debug(f"{symbol} {tf}: {len(df)} candles")
    return result
