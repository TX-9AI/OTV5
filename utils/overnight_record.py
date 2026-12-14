"""
utils/overnight_record.py  v5.0
v5.0  2026-12-13  OTV5 r197 (OVN.1; record only; REC-20261206-1, the operator 2026-12-12 "Concur ... approve the rest")
      — new. ONCE PER SESSION, BEFORE THE OPEN, EACH BOX RECORDS ITS SYMBOL'S OVERNIGHT SESSION AND PREMARKET VWAP, as a
      pre-open input for studies of how 23/5 trading changes the open (market-regime-change-23x5, 12-06).
      SOURCE: the vendor's extended-hours 1m candles the feed already stores under <SYM>_EXT (candle_feed v3.17 routes
      every non-RTH bar there, on every tenor; the feed's start backfill brings the night's history at the 09:15 wake).
      Read-only (?mode=ro) from the feed store; no stream, no broker, no REST call.
        overnight  = 1m bars starting in [the prior calendar day 21:00 ET, 09:15 ET): high, low, open, close (the last
                     bar's), volume (sum), bars, first / last bar;
        premarket  = 1m bars starting in [04:00 ET, 09:15 ET): vwap = sum(typical x volume) / sum(volume), typical =
                     (high + low + close) / 3 (the stored candle carries no vwap field), volume, bars;
        expected_minutes / coverage = bars / the minutes of each window, so a short backfill is visible, not silent.
      WHEN: main calls pass_() every pre-open pass and every RTH tick; the record is taken on the first pass at or after
      09:20 ET (five minutes for the start backfill) and at most once per ET day (today's file is read once per process,
      so a restart never writes it twice); a box that first passes after 09:30 records with late=true; nothing after
      11:00 ET or on a day with no window yet. SPX (no overnight session) records bars 0 - that is its fact, not a fault.
      ROWS: data/counterfactual/overnight_record.jsonl (OT_COUNTERFACTUAL_DIR in tests), event overnight_record, also one
      "[overnight] overnight_record {json}" INFO line in bot.log. Every failure is logged once a day and swallowed; it
      never delays a tick's orders (it runs after them in RTH). No config, env, configure.sh, unit or schema change.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)

FILE = "overnight_record.jsonl"
TAKE_AT = (9, 20)               # first pass at/after this ET time
LATE_AFTER = (9, 30)
GIVE_UP = (11, 0)
WIN_END = (9, 15)
OVN_START = (21, 0)             # the prior calendar day
PRE_START = (4, 0)
_STATE: Dict[str, object] = {"day": None, "done": False, "restored": False, "said": set()}


def _dir() -> str:
    return os.environ.get("OT_COUNTERFACTUAL_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "counterfactual")


def path() -> str:
    return os.path.join(_dir(), FILE)


def reset() -> None:
    """Tests: forget this process's state (a restart)."""
    _STATE.update(day=None, done=False, restored=False, said=set())


def _warn_once(kind: str, msg: str, *a) -> None:
    key = (str(_STATE.get("day")), kind)
    if key in _STATE["said"]:
        return
    _STATE["said"].add(key)
    try:
        logger.warning("[overnight] " + msg, *a)
    except Exception:                                           # noqa: BLE001
        pass


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _symbol() -> str:
    try:
        import config
        return str(getattr(config, "INSTRUMENT", "") or "")
    except Exception:                                           # noqa: BLE001
        return ""


def _restore(day: str) -> None:
    _STATE["restored"] = True
    try:
        with open(path()) as fh:
            for ln in fh:
                try:
                    if json.loads(ln).get("day") == day:
                        _STATE["done"] = True
                except ValueError:
                    continue
    except FileNotFoundError:
        pass
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("restore", "today's file unread (%s: %s) - a restart may repeat the row", type(exc).__name__, exc)


def _bars(sym: str, lo_ms: int, hi_ms: int):
    import sqlite3
    from utils.paths import feed_db_path
    conn = sqlite3.connect("file:%s?mode=ro" % feed_db_path(), uri=True, timeout=2.0)
    try:
        return conn.execute("SELECT ts_epoch_ms, open, high, low, close, volume FROM candles WHERE symbol=? AND "
                            "interval='1m' AND ts_epoch_ms >= ? AND ts_epoch_ms < ? ORDER BY ts_epoch_ms",
                            (sym, int(lo_ms), int(hi_ms))).fetchall()
    finally:
        conn.close()


def _iso_et(ms):
    from utils.time_utils import ET
    return datetime.fromtimestamp(ms / 1000.0, tz=ET).isoformat()


def summarize(rows, lo_ms: int, hi_ms: int) -> dict:
    """The overnight block of rows [(ts_ms, o, h, l, c, v)]: high / low / open / close / volume / bars / coverage."""
    good = [(t, _f(o), _f(h), _f(l), _f(c), _f(v) or 0.0) for t, o, h, l, c, v in rows]
    good = [g for g in good if None not in g[1:5]]
    minutes = max(1, int((hi_ms - lo_ms) / 60000))
    if not good:
        return {"bars": 0, "expected_minutes": minutes, "coverage": 0.0, "high": None, "low": None, "open": None,
                "close": None, "volume": 0.0, "first_bar": None, "last_bar": None}
    return {"bars": len(good), "expected_minutes": minutes, "coverage": round(len(good) / minutes, 4),
            "high": max(g[2] for g in good), "low": min(g[3] for g in good), "open": good[0][1],
            "close": good[-1][4], "volume": round(sum(g[5] for g in good), 2),
            "first_bar": _iso_et(good[0][0]), "last_bar": _iso_et(good[-1][0])}


def vwap(rows, lo_ms: int, hi_ms: int) -> dict:
    good = [(t, _f(h), _f(l), _f(c), _f(v) or 0.0) for t, o, h, l, c, v in rows if lo_ms <= t < hi_ms]
    good = [g for g in good if None not in g[1:4]]
    minutes = max(1, int((hi_ms - lo_ms) / 60000))
    vol = sum(g[4] for g in good)
    pv = sum((g[1] + g[2] + g[3]) / 3.0 * g[4] for g in good)
    return {"bars": len(good), "expected_minutes": minutes, "coverage": round(len(good) / minutes, 4),
            "volume": round(vol, 2), "vwap": (round(pv / vol, 4) if vol > 0 else None)}


def _at(tz, d, hm):
    """d at hm wall time in tz (pytz: localize, so the offset is that day's, DST included; zoneinfo: tzinfo=)."""
    naive = datetime(d.year, d.month, d.day, hm[0], hm[1])
    return tz.localize(naive) if hasattr(tz, "localize") else naive.replace(tzinfo=tz)


def pass_(now=None) -> None:
    """Every pre-open pass and RTH tick; takes the day's record once. Never raises."""
    try:
        _pass(now)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("pass", "record failed (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)


def _pass(now) -> None:
    from utils.time_utils import ET, now_et
    n = now or now_et()
    if n.tzinfo is None:
        n = _at(ET, n.date(), (n.hour, n.minute)).replace(second=n.second)
    n = n.astimezone(ET)
    day = n.date().isoformat()
    if _STATE["day"] != day:
        reset()
        _STATE["day"] = day
    if _STATE["done"]:
        return
    hm = (n.hour, n.minute)
    if hm < TAKE_AT or hm >= GIVE_UP or n.weekday() >= 5:
        return
    if not _STATE["restored"]:
        _restore(day)
        if _STATE["done"]:
            return
    _STATE["done"] = True                                       # one attempt per process-day, whatever happens below
    d = n.date()
    end = _at(ET, d, WIN_END)
    o_lo = _at(ET, d - timedelta(days=1), OVN_START)
    p_lo = _at(ET, d, PRE_START)
    lo_ms, hi_ms, p_ms = int(o_lo.timestamp() * 1000), int(end.timestamp() * 1000), int(p_lo.timestamp() * 1000)
    sym = _symbol()
    row = {"day": day, "symbol": sym, "store_symbol": f"{sym}_EXT", "interval": "1m",
           "overnight_window": [o_lo.isoformat(), end.isoformat()], "premarket_window": [p_lo.isoformat(), end.isoformat()],
           "taken_at": n.isoformat(), "late": hm >= LATE_AFTER}
    try:
        rows = _bars(f"{sym}_EXT", lo_ms, hi_ms)
        row["overnight"] = summarize(rows, lo_ms, hi_ms)
        row["premarket"] = vwap(rows, p_ms, hi_ms)
        row["ok"] = True
    except Exception as exc:                                    # noqa: BLE001
        row.update(ok=False, why=f"{type(exc).__name__}: {exc}")
    out = {"event": "overnight_record", "ts_epoch": round(time.time(), 3), "rule": "overnight_record", **row}
    try:
        os.makedirs(_dir(), exist_ok=True)
        with open(path(), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("write", "row NOT written (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)
    try:
        logger.info("[overnight] overnight_record %s", json.dumps(out, default=str))
    except Exception:                                           # noqa: BLE001
        pass
