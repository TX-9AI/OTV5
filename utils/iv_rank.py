"""
utils/iv_rank.py  v5.0
v5.0  2026-12-15  OTV5 r200 (IVR.1; record only; REC-20261127-4, the operator 2026-12-14 "Do whichever version of each of
      those you recommend that best maximize our P&L.") — new. THE TRADE ROW'S chain_iv_rank IS THE REAL IV RANK OR NULL.
      Since r119 deleted the uncalled get_iv_rank, nothing set OptionsChain.iv_rank, so main._capture_entry_contract wrote
      its 0.0 default on every trade (GATE.11, 11-27: a default wearing the costume of a measurement). get_iv_rank was
      not a rank either (the ATM call's IV x 100). The real one is TastyTrade's own: /market-metrics
      "implied-volatility-index-rank" (a 0-1 fraction; the platform's headline rank, its source in
      "implied-volatility-index-rank-source"; the warehouse metrics capture already stores the same object raw).
      HOW: main calls pass_() after a tick's orders (and on every pre-open pass); when the cached value is older than
      REFRESH_S it starts ONE daemon thread that GETs /market-metrics?symbols=<box symbol> through the bot's own session
      (data.tasty_client.get_session / run_async, FETCH_TIMEOUT_S bound) and caches rank x 100 (0-100) with its ET day.
      The tick never waits on it: pass_() only reads a clock and maybe starts the thread. current() returns the cached
      rank when it was fetched today (ET) within MAX_AGE_S, else None.
      NULL, NEVER A FAKE VALUE: a missing, unparseable, non-finite or out-of-[0, 1] rank, a failed GET, another day's
      value or a stale one is None, which set_entry_contract stores as NULL. One "[iv-rank] <SYM> <rank> ..." INFO line
      when the value changes; a failure logs once per ET day at INFO and is swallowed. Never raises. No order, entry or
      exit reads it; no config, env, configure.sh, unit or schema change (chain_iv_rank REAL exists since N.9).
"""
from __future__ import annotations

import asyncio
import logging
import math
import threading
import time
from datetime import datetime
from typing import Dict, Optional

logger = logging.getLogger(__name__)

REFRESH_S = 1200.0          # a new GET at most every 20 min (once a minute after a failure)
RETRY_S = 60.0
MAX_AGE_S = 3600.0          # an older cached rank is not this trade's rank: None
FETCH_TIMEOUT_S = 10.0
FIELD = "implied-volatility-index-rank"

_LOCK = threading.Lock()
_STATE: Dict[str, object] = {"value": None, "at": 0.0, "day": None, "src": "", "tried": 0.0,
                             "running": False, "said": set(), "last_logged": None}


def reset() -> None:
    """Tests: forget this process's cache (a restart)."""
    with _LOCK:
        _STATE.update(value=None, at=0.0, day=None, src="", tried=0.0, running=False, said=set(), last_logged=None)


def _et_day(ts: float) -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(ts, ZoneInfo("America/New_York")).date().isoformat()
    except Exception:                                           # noqa: BLE001
        return ""


def _symbol() -> str:
    try:
        import config
        s = str(getattr(config, "INSTRUMENT", "") or "").strip().upper()
    except Exception:                                           # noqa: BLE001
        return ""
    return "SPX" if s in ("SPX", "SPXW") else s


def parse(response, symbol: str) -> Optional[float]:
    """The rank (0-100) for `symbol` from a /market-metrics response, else None. Never raises."""
    try:
        items = (response or {}).get("items") if isinstance(response, dict) else None
        if items is None and isinstance(response, dict) and "data" in response:
            items = (response.get("data") or {}).get("items")
        for it in items or []:
            if str(it.get("symbol", "")).upper() != symbol.upper():
                continue
            raw = it.get(FIELD)
            if raw is None or isinstance(raw, bool) or str(raw).strip() == "":
                return None
            x = float(raw)
            if not math.isfinite(x) or x < 0.0 or x > 1.0:
                return None
            return round(x * 100.0, 4)
    except Exception:                                           # noqa: BLE001
        return None
    return None


def _source(response, symbol: str) -> str:
    try:
        for it in (response or {}).get("items") or []:
            if str(it.get("symbol", "")).upper() == symbol.upper():
                return str(it.get(FIELD + "-source") or "")
    except Exception:                                           # noqa: BLE001
        pass
    return ""


def _get(symbol: str):
    """The raw /market-metrics response for `symbol` (the bot's session; bounded). Raises on failure."""
    from data.tasty_client import get_session, run_async
    session = get_session()
    return run_async(asyncio.wait_for(session._get("/market-metrics", params={"symbols": symbol}),
                                      timeout=FETCH_TIMEOUT_S))


def _say_once(kind: str, msg: str) -> None:
    key = (_et_day(time.time()), kind)
    with _LOCK:
        if key in _STATE["said"]:
            return
        _STATE["said"].add(key)
    try:
        logger.info("[iv-rank] " + msg)
    except Exception:                                           # noqa: BLE001
        pass


def fetch_once(symbol: Optional[str] = None, getter=None) -> Optional[float]:
    """One GET + parse; caches a real rank (never a None over a good value of the same day). Never raises."""
    sym = symbol or _symbol()
    try:
        if not sym:
            _say_once("nosym", "no box symbol - chain_iv_rank stays NULL")
            return None
        resp = (getter or _get)(sym)
        val = parse(resp, sym)
        now = time.time()
        if val is None:
            _say_once("noval", f"{sym}: /market-metrics carried no usable {FIELD} - chain_iv_rank stays NULL")
            return None
        src = _source(resp, sym)
        with _LOCK:
            _STATE.update(value=val, at=now, day=_et_day(now), src=src)
            changed = _STATE["last_logged"] != val
            _STATE["last_logged"] = val
        if changed:
            logger.info("[iv-rank] %s %.1f (TastyTrade %s, source %s) - recorded as chain_iv_rank on entries",
                        sym, val, FIELD, src or "?")
        return val
    except Exception as exc:                                    # noqa: BLE001
        _say_once("fail", f"{sym}: /market-metrics read failed ({type(exc).__name__}) - chain_iv_rank NULL until a "
                          f"read succeeds")
        return None


def _run(sym: str) -> None:
    try:
        fetch_once(sym)
    finally:
        with _LOCK:
            _STATE["running"] = False


def pass_(now: Optional[float] = None, spawn: bool = True) -> bool:
    """Start one background refresh when due. Returns True when one was started. Never blocks; never raises."""
    try:
        t = time.time() if now is None else float(now)
        with _LOCK:
            if _STATE["running"]:
                return False
            fresh = (_STATE["value"] is not None and _STATE["day"] == _et_day(t)
                     and t - float(_STATE["at"]) < REFRESH_S)
            if fresh or t - float(_STATE["tried"]) < RETRY_S:
                return False
            _STATE["tried"] = t
            _STATE["running"] = True
        sym = _symbol()
        if not spawn:
            _run(sym)
            return True
        threading.Thread(target=_run, args=(sym,), name="iv-rank", daemon=True).start()
        return True
    except Exception:                                           # noqa: BLE001
        with _LOCK:
            _STATE["running"] = False
        return False


def current(now: Optional[float] = None) -> Optional[float]:
    """The rank (0-100) fetched today (ET) within MAX_AGE_S, else None. Reads memory only; never raises."""
    try:
        t = time.time() if now is None else float(now)
        with _LOCK:
            v, at, day = _STATE["value"], float(_STATE["at"]), _STATE["day"]
        if v is None or day != _et_day(t) or t - at > MAX_AGE_S or t < at - 5.0:
            return None
        x = float(v)
        return x if math.isfinite(x) and 0.0 <= x <= 100.0 else None
    except Exception:                                           # noqa: BLE001
        return None
