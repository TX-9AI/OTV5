"""
analysis/volatility_engine.py  v5.1
v5.1  2026-12-13  OTV5 r198 (RUN.14; REC-20261127-3, the operator 2026-12-08 "Agree") — NEW closed_atr_pct(): the ATR
      percent Runaway's veto reads, from CLOSED 5m bars only - a bar counts once its start + 300 s <= now - and from a
      frame read after that bar closed (fetched_at >= the latest 5m close + BAR_FINAL_GRACE_S; otherwise the caller's
      refetch() is read, never the shared cache). Same formula as analyze() (atr_series EWM-14 / price x 100). analyze()
      and every VolatilityState field are unchanged: only Runaway's gate reads the new value.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.4  2026-10-03  OTV4TEST r221 (UTIL.1) — comment only: state.vwap is a frame-wide VWAP spanning more than one session, not the session VWAP (derived.anchors.vwap_now); names kept because they are recorded keys.
v4.3  2026-08-28  r175: VolatilityState carries df_5m (the frame its ATR
      was read from) so TCS can measure the session's realized drift from the
      same series — pop_drift's mu input.
v4.2  2026-08-24  r96 THE ATR UNIT MISMATCH THAT COST EVERY ORB TRADE.
      `atr_normalized` is atr/price - a FRACTION - and its own comment called it
      "ATR as % of price". Every strategy threshold is in PERCENT
      (ORB_ATR_FLOOR_PCT 0.05, RUNAWAY_ATR_FLOOR_PCT 0.08, the ATR->delta map,
      SWEEP_CS_ATR_MAX_PCT 0.20), all traceable to measurements stated in
      percent. So the ORB floor demanded atr_normalized >= 0.05, i.e. a FIVE
      PERCENT intraday ATR, which never happens: ORB could not fire on any box
      on any day. Observed live 2026-08-24 on NFLX - a textbook break+retest
      confirmed at 09:58 ET, strike picked (C 81.0 @ 0.85, delta 0.389), then
      "ATR 0.004% is below the reachable floor (0.05%)" once per tick for 62
      minutes until the 11:00 cutoff. True ATR was 0.4%, EIGHT TIMES ABOVE the
      floor. The same mismatch failed OPEN on the sweep, whose 0.20 ceiling is a
      MAX: fed 0.004 it never tripped, so "too hot for a boundary to hold" has
      been dead since the split.
      FIX: add `atr_pct` (percent) derived from atr_normalized, and point the
      GATES at it. atr_normalized keeps its fraction semantics because five
      tables already hold fractions and rescaling the producer would change what
      that column means mid-stream with nothing marking the seam.
v4.1  2026-08-25  r65 EXORCISM: every mention of the retired classification
      system removed - identifiers, comments, docstrings, schema. The word
      does not appear in this tree. Full accounting: REMOVAL_LOG (delivery).

ATR, Bollinger bands, VWAP, price-vs-band, compression state.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

ATR expansion/contraction, Bollinger Band compression,
and VIX-based macro volatility context.
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
"""

import logging
from dataclasses import dataclass
from typing import Optional, List
import pandas as pd

from config import (
    ATR_PERIOD, BB_PERIOD, BB_STD,
    ATR_EXPANSION_MULTIPLIER, BB_WIDTH_COMPRESSION_PCT,
    VIX_LOW_THRESHOLD, VIX_ELEVATED_THRESHOLD, VIX_CRISIS_THRESHOLD
)
from utils.math_utils import (
    atr_series, bollinger_bands, bb_width,
    bb_width_percentile, adx_series
)

logger = logging.getLogger(__name__)


@dataclass
class VolatilityState:
    """Complete volatility picture across timeframes."""

    # ATR metrics
    atr_current:        float = 0.0    # Current ATR in USD
    df_5m:              object = None  # r175: the frame the ATR was read from
    # 🔴 r96 — atr_normalized IS A FRACTION, NOT A PERCENT, AND THE OLD COMMENT
    # HERE SAID OTHERWISE. That one wrong word cost the fleet every ORB trade it
    # ever confirmed: the producer writes atr/price (0.004 on NFLX), while EVERY
    # strategy threshold — ORB_ATR_FLOOR_PCT 0.05, RUNAWAY_ATR_FLOOR_PCT 0.08,
    # the ATR->delta map, SWEEP_CS_ATR_MAX_PCT 0.20 — is expressed in PERCENT and
    # traceable to measurements in percent (magnitude_estimator, chain_feasibility).
    # ⚠️ THE NAME AND THE COMMENT ARE THE WHOLE BUG. Nothing computed wrongly.
    atr_normalized:     float = 0.0    # ATR / price — a FRACTION (0.004 = 0.4%)
    # ⚠️ THIS is what every strategy gate compares against. Same measurement,
    # stated in the units the thresholds are written in, so a reader cannot pick
    # the wrong one by accident.
    atr_pct:            float = 0.0    # ATR as PERCENT of price (0.4 = 0.4%)
    atr_avg_20:         float = 0.0    # 20-period ATR average
    atr_state:          str   = "STABLE"  # EXPANDING / CONTRACTING / STABLE

    # Bollinger Band metrics
    bb_upper:           float = 0.0
    bb_middle:          float = 0.0
    bb_lower:           float = 0.0
    bb_width_current:   float = 0.0
    bb_width_pct:       float = 0.5    # Percentile in recent history
    bb_state:           str   = "NORMAL"  # SQUEEZE / EXPANDING / NORMAL

    # Price position
    price_vs_bb:        str   = "INSIDE"  # ABOVE_UPPER / BELOW_LOWER / INSIDE
    vwap:               float = 0.0
    price_vs_vwap:      str   = "NONE"   # ABOVE / BELOW / NONE (undefined: no volume)

    # Derived
    is_compressing:     bool  = False
    is_expanding:       bool  = False
    stop_atr_distance:  float = 0.0    # Recommended stop distance in USD


class VolatilityEngine:
    """
    Analyzes volatility across timeframes.
    Primary input: 5m and 1H DataFrames.
    """

    def __init__(self):
        self._last_state: Optional[VolatilityState] = None

    def analyze(self, df_5m: pd.DataFrame,
                df_1h: pd.DataFrame,
                current_price: float,
                atr_stop_multiplier: float = 1.5) -> VolatilityState:
        """
        Compute full volatility state from 5m (primary) and 1H (context).

        Args:
            df_5m:              5-minute OHLCV DataFrame
            df_1h:              1-hour OHLCV DataFrame
            current_price:      Latest price
            atr_stop_multiplier: Multiplier for recommended stop distance

        Returns:
            VolatilityState dataclass
        """
        state = VolatilityState()

        if df_5m is None or df_5m.empty:
            logger.warning("VolatilityEngine: no 5m data available")
            return state

        # ── ATR Analysis ──────────────────────────────────────────────────────
        atr_s = atr_series(df_5m, ATR_PERIOD)
        if atr_s.empty or atr_s.iloc[-1] != atr_s.iloc[-1]:  # NaN check
            logger.warning("ATR calculation returned NaN")
            return state

        state.atr_current    = float(atr_s.iloc[-1])
        # r175 — the frame rides along so pop_drift's caller can measure the
        # session's realized drift from the SAME series the ATR reads.
        state.df_5m          = df_5m
        state.atr_avg_20     = float(atr_s.iloc[-20:].mean()) if len(atr_s) >= 20 else state.atr_current
        state.atr_normalized = state.atr_current / current_price if current_price else 0
        # r96 — DERIVED, never separately computed, so the two can never disagree.
        # ⚠️ atr_normalized is DELIBERATELY LEFT AS A FRACTION. It is written to
        # indicator_series, character_ledger, fire_snapshot, strategy_note and the
        # shadow primitives, and every row banked to date holds a fraction.
        # Rescaling the producer would change what that column MEANS mid-stream
        # with nothing marking the seam — the failure the RTH backfill taught us
        # was WORSE than the hole it replaced, because a gap announces itself and
        # a character change does not.
        state.atr_pct = state.atr_normalized * 100.0

        # ATR trend: compare last 5 bars
        if len(atr_s) >= 10:
            recent_5  = float(atr_s.iloc[-5:].mean())
            prior_5   = float(atr_s.iloc[-10:-5].mean())
            if prior_5 > 0:
                atr_ratio = recent_5 / prior_5
                if atr_ratio > 1.2:
                    state.atr_state = "EXPANDING"
                elif atr_ratio < 0.85:
                    state.atr_state = "CONTRACTING"
                else:
                    state.atr_state = "STABLE"

        state.is_expanding   = (state.atr_current > state.atr_avg_20 * ATR_EXPANSION_MULTIPLIER)

        # ── Bollinger Band Analysis ────────────────────────────────────────────
        closes = df_5m["close"]
        if len(closes) >= BB_PERIOD:
            bb_upper_s, bb_mid_s, bb_lower_s = bollinger_bands(closes, BB_PERIOD, BB_STD)
            state.bb_upper   = float(bb_upper_s.iloc[-1])
            state.bb_middle  = float(bb_mid_s.iloc[-1])
            state.bb_lower   = float(bb_lower_s.iloc[-1])

            state.bb_width_current = bb_width(state.bb_upper, state.bb_lower, state.bb_middle)

            # Historical widths for percentile
            hist_widths = [
                bb_width(float(bb_upper_s.iloc[i]), float(bb_lower_s.iloc[i]),
                         float(bb_mid_s.iloc[i]))
                for i in range(len(bb_upper_s))
                if not (bb_upper_s.iloc[i] != bb_upper_s.iloc[i])  # not NaN
            ]
            state.bb_width_pct = bb_width_percentile(hist_widths, state.bb_width_current, 50)

            # BB state
            if state.bb_width_pct <= BB_WIDTH_COMPRESSION_PCT:
                state.bb_state      = "SQUEEZE"
                state.is_compressing = True
            elif state.atr_state == "EXPANDING":
                state.bb_state = "EXPANDING"
            else:
                state.bb_state = "NORMAL"

            # Price vs Bands
            if current_price > state.bb_upper:
                state.price_vs_bb = "ABOVE_UPPER"
            elif current_price < state.bb_lower:
                state.price_vs_bb = "BELOW_LOWER"
            else:
                state.price_vs_bb = "INSIDE"

        # ── VWAP Position ─────────────────────────────────────────────────────
        # Volume-weighted; UNDEFINED when the tape carries no volume — e.g. cash
        # indices like SPX, whose candles report volume=0. There the divisor is
        # 0 and 0/0 yields NaN. NaN is a numpy RuntimeWarning, NOT an exception,
        # so the old try/except never fired: state.vwap became NaN and every
        # `current_price >= NaN` is False, silently pinning price_vs_vwap to
        # BELOW each tick (a false VWAP signal into orb_strategy). Guard the
        # divisor: no volume -> VWAP unavailable, neutral "NONE" label, and the
        # vwap>0 checks downstream correctly skip it.
        # r221 — WHAT THIS NUMBER IS: the volume-weighted typical price over the WHOLE 5m
        # frame handed in, which spans more than one session. It is NOT the session VWAP
        # (that is derived.anchors.vwap_now()). The field names `vwap` / `price_vs_vwap`
        # are kept because the journal and the fire snapshot record them under those keys.
        vol_cum = float(df_5m["volume"].cumsum().iloc[-1]) if len(df_5m) else 0.0
        if vol_cum > 0:
            try:
                typical  = (df_5m["high"] + df_5m["low"] + df_5m["close"]) / 3
                vwap_val = float((typical * df_5m["volume"]).cumsum().iloc[-1] / vol_cum)
                if vwap_val == vwap_val and vwap_val not in (float("inf"), float("-inf")):
                    state.vwap          = vwap_val
                    state.price_vs_vwap = "ABOVE" if current_price >= vwap_val else "BELOW"
                else:
                    state.vwap = 0.0
                    state.price_vs_vwap = "NONE"
            except Exception as e:
                logger.debug(f"VWAP calculation error: {e}")
                state.vwap = 0.0
                state.price_vs_vwap = "NONE"
        else:
            # No volume on the tape (cash index / product without size) — VWAP
            # is not meaningful; leave it unavailable rather than fabricate one.
            state.vwap = 0.0
            state.price_vs_vwap = "NONE"

        # ── Recommended Stop Distance ─────────────────────────────────────────
        state.stop_atr_distance = state.atr_current * atr_stop_multiplier

        self._last_state = state

        logger.debug(
            f"Volatility: ATR={state.atr_current:.2f} ({state.atr_state}) "
            f"BB={state.bb_state} squeeze={state.is_compressing} "
            f"expanding={state.is_expanding} VWAP={state.price_vs_vwap}"
        )
        return state

    def stop_distance(self, multiplier: float = 1.5) -> float:
        """Return ATR-based stop distance from last analysis."""
        if self._last_state:
            return self._last_state.atr_current * multiplier
        return 0.0


# ══ r198 (RUN.14) — RUNAWAY'S ATR VETO READS CLOSED 5m BARS ONLY ══════════════
# REC-20261127-3, ruled 2026-12-08 ("Agree"): "closed 5m bars only, by time (bar start+300s<=now), frame refreshed
# after close". 📊 ATR_FORMING_BAR_20261127: the forming bar carries ~13% of the EWM-14 weight and pulls the value
# DOWN (closed-only is +6.1% at the median), so near the 0.08 floor 33% of verdicts flipped with the tick's phase in
# the bar - a coin toss that has nothing to do with the tape. RUNAWAY_RULINGS_20261208: 0 of 192 OTV5 trades change.
# ⚠️ ONLY RUNAWAY'S GATE READS THIS. analyze() still reads the frame as handed (forming bar in): atr_pct /
# atr_normalized feed indicator_series, character_ledger, fire_snapshot and the exits, and moving them would put an
# unmarked seam in five tables and touch exits this ruling does not cover.
_BAR_5M_S = 300.0


def closed_atr_pct(df_5m, price, now, fetched_at=None, refetch=None, grace_s=None):
    """r198 (RUN.14) — ATR as a PERCENT of `price` over the CLOSED 5m bars at `now`, or None (unreadable).

    A bar is closed when its start + 300 s <= now (the ruling's definition). The bar that closed last is only
    final in a frame read after it closed: when `fetched_at` (epoch s, when `df_5m` was read) is before the latest
    5m close + grace_s (utils.time_utils.BAR_FINAL_GRACE_S), `refetch()` supplies a fresh frame. If that fails, only
    the rows already final when `df_5m` was read count (start + 300 + grace_s <= fetched_at) - still closed bars,
    never a forming one. `now` is a datetime / Timestamp / epoch seconds. Never raises."""
    try:
        from utils.time_utils import BAR_FINAL_GRACE_S, _epoch_s
        g = float(BAR_FINAL_GRACE_S if grace_s is None else grace_s)
        t = _epoch_s(now)
        px = float(price) if price is not None else 0.0
        if t is None or not (px > 0) or px != px:
            return None
        last_close = (t // _BAR_5M_S) * _BAR_5M_S
        frame, cut = df_5m, t
        if fetched_at is None or float(fetched_at) < last_close + g:
            fresh = None
            if refetch is not None:
                try:
                    fresh = refetch()
                except Exception:                                   # noqa: BLE001
                    fresh = None
            if fresh is not None and len(fresh):
                frame = fresh
            elif fetched_at is not None:
                cut = min(t, float(fetched_at) - g)
            else:
                return None
        if frame is None or len(frame) == 0:
            return None
        starts = [_epoch_s(ix) for ix in frame.index]
        keep = [s is not None and s + _BAR_5M_S <= cut for s in starts]
        closed = frame[keep]
        if len(closed) == 0:
            return None
        atr = float(atr_series(closed, ATR_PERIOD).iloc[-1])
        if atr != atr or atr < 0:
            return None
        return atr / px * 100.0
    except Exception:                                               # noqa: BLE001
        return None


# Module-level singleton
_vol_engine: Optional[VolatilityEngine] = None


def get_volatility_engine() -> VolatilityEngine:
    global _vol_engine
    if _vol_engine is None:
        _vol_engine = VolatilityEngine()
    return _vol_engine
