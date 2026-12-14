"""
data/data_cache.py  v5.2
v5.2  2026-12-13  OTV5 r198 (RUN.14) — NEW fetched_at(timeframe): the epoch second the cached frame was read (None
      before the first read), so Runaway's closed-bar ATR (analysis/volatility_engine.closed_atr_pct) can tell whether
      the 5m frame was read after the latest 5m close. Read only: every refresh and every frame served are unchanged.
v5.1  2026-12-12  OTV5 r191 (PRE.7; record only) — get_price keeps where the price it returns came from: a fresh
      fetch_quote copies market_data.LAST_QUOTE; a reuse inside the 5 s window reads src "cache" with the rx of the
      read it reused (contract v1.1b s2.5); price_src() hands it to main.run_analysis for the prepared-plan record.
      The price returned, the 5 s rule and every refresh are unchanged.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
Short-lived cache in front of the store.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

data/data_cache.py — Caches underlying OHLCV candles to reduce API calls.
Respects staleness limits per timeframe. Provides get_all() for analysis modules.
Yahoo-Finance purge & data stream mapping optimization.
        Candles now flow from the single shared TastyTrade feed store via the
        unchanged market_data seam. ONE surgical change (staleness guard, §5
        of the purge spec): if a refresh fails AND the cached frame is older
        than HARD_STALE_MULT x its staleness limit, get() returns None instead
        of silently serving an ever-aging frame — a dead feed must surface as
        "no data", never as stale numbers driving decisions. Engines already
        handle None (same path as a never-populated timeframe).
"""

import logging
import time
from typing import Dict, Optional
import pandas as pd

from config import INSTRUMENT, TIMEFRAMES, CACHE_STALENESS_SECONDS
from data.market_data import fetch_candles, fetch_quote

logger = logging.getLogger(__name__)

# Fail-loud ceiling: a cached frame may outlive its refresh interval (transient
# hiccup) but never HARD_STALE_MULT x it — past that, serve None, not stale data.
HARD_STALE_MULT = 3


class DataCache:
    """
    Caches candle data per timeframe with staleness tracking.
    Short timeframes (1m, 5m) refresh more frequently.
    """

    def __init__(self, symbol: str = INSTRUMENT):
        self.symbol  = symbol
        self._cache: Dict[str, pd.DataFrame] = {}
        self._fetched_at: Dict[str, float]   = {}
        self._last_price: Optional[float]    = None
        self._price_fetched_at: float        = 0
        self._price_src: dict                = {}     # r191 (PRE.7): record only
        self._price_src_now: dict            = {}     # r191 (PRE.7): this get_price call's answer

    def get(self, timeframe: str) -> Optional[pd.DataFrame]:
        """Return cached candles for timeframe, refreshing if stale. Returns
        None (fail loud) if refresh keeps failing past the hard-stale ceiling —
        a dead feed must never be masked by an aging cached frame."""
        staleness = CACHE_STALENESS_SECONDS.get(timeframe, 60)
        age = time.time() - self._fetched_at.get(timeframe, 0)
        if age > staleness or timeframe not in self._cache:
            self._refresh(timeframe)
        age = time.time() - self._fetched_at.get(timeframe, 0)
        if timeframe in self._cache and age > staleness * HARD_STALE_MULT:
            logger.warning(
                f"{self.symbol} {timeframe}: cached frame {age:.0f}s old "
                f"(> {staleness * HARD_STALE_MULT}s hard ceiling) and refresh "
                f"failing — serving None, not stale data")
            return None
        return self._cache.get(timeframe)

    def get_all(self) -> Dict[str, Optional[pd.DataFrame]]:
        """Return all timeframes, refreshing stale ones."""
        result = {}
        for tf in TIMEFRAMES.keys():
            result[tf] = self.get(tf)
        return result

    def get_price(self) -> Optional[float]:
        """Return current underlying price, refreshing if stale."""
        age = time.time() - self._price_fetched_at
        _fresh = False                                          # r191 (PRE.7): record only
        if age > 5 or self._last_price is None:
            price = fetch_quote(self.symbol)
            if price:
                self._last_price     = price
                self._price_fetched_at = time.time()
                _fresh = True
        try:                                                    # r191 (PRE.7): record only, never raises
            if _fresh:
                from data import market_data as _md
                self._price_src = dict(getattr(_md, "LAST_QUOTE", {}) or {})
                self._price_src_now = dict(self._price_src)
            else:
                self._price_src_now = {"src": "cache", "rx": self._price_src.get("rx"), "price": self._last_price}
        except Exception:                                       # noqa: BLE001
            self._price_src_now = {}
        return self._last_price

    def fetched_at(self, timeframe: str):
        """r198 (RUN.14; read only) — epoch seconds when `timeframe`'s cached frame was read, None if never."""
        v = self._fetched_at.get(timeframe)
        return float(v) if v else None

    def price_src(self) -> dict:
        """r191 (PRE.7; record only) — {"src", "rx", "price"} of the last get_price answer."""
        try:
            return dict(self._price_src_now or {})
        except Exception:                                       # noqa: BLE001
            return {}

    def _refresh(self, timeframe: str):
        """Fetch fresh candles for a single timeframe."""
        count = TIMEFRAMES.get(timeframe, {}).get("candles", 50)
        df    = fetch_candles(self.symbol, timeframe, count)
        if df is not None and not df.empty:
            self._cache[timeframe]     = df
            self._fetched_at[timeframe] = time.time()
            logger.debug(f"Cache refresh {self.symbol} {timeframe}: {len(df)} candles")
        else:
            logger.warning(f"Cache refresh failed for {self.symbol} {timeframe}")

    def invalidate(self, timeframe: Optional[str] = None):
        """Force refresh on next access."""
        if timeframe:
            self._fetched_at.pop(timeframe, None)
        else:
            self._fetched_at.clear()


_cache: Optional[DataCache] = None


def get_cache(symbol: str = INSTRUMENT) -> DataCache:
    global _cache
    if _cache is None or _cache.symbol != symbol:
        _cache = DataCache(symbol)
    return _cache
