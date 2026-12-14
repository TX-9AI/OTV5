"""
strategy/runaway_depth.py  v5.0
v5.0  2026-12-13  OTV5 r197 (RUN.13; record only; REC-20261211-5, the operator 2026-12-11 "Yes") — new. PER RUNAWAY
      TRADE: THE LEG'S ORIGIN, THE ENTRY'S DEPTH INTO THE LEG, AND THE PULLBACK DEPTH AT THE EXIT AS IT WAS KNOWN IN REAL
      TIME. RUNAWAY_PULLBACK_DEPTH_20261211 (L-84) measured exits against the leg in HINDSIGHT (1/3 of the "shallow" look on
      the recap chart was the hindsight scale); the nightly chart reads these rows instead. Definitions are the study's
      (code/describe.py), all mirrored by s = +1 call / -1 put so "up" is our direction:
        brk  = the last CLOSED 1m bar known at entry (start + 60 s <= entry) that opened inside the ORB [orb_range_low,
               orb_range_high] and closed beyond the edge in our direction (fallback: the 09:35 bar);
        L0   = the leg origin: the extreme AGAINST us over the 1m bars brk .. last bar known at entry, and the entry spot E;
        X(t) = the leg extreme known at t: the extreme in our direction over CLOSED 1m bars from brk, the entry spot and
               every tick's price seen by this pass up to t (a ~15 s sample of the forming bar);
        P(t) = this pass's price at t (main's tick price);
        entry_depth_w   = (E - L0) / W (W = the trade row's ORB width): how far into the leg the entry bought;
        pullback_frac   = (X - P) / (X - L0); pullback_w = (X - P) / W - at the exit DECISION (the sample at or before
                          exit_submit_ts) and at the FILL (the sample at or before exit_time; else the first after).
      ROWS: data/counterfactual/runaway_depth.jsonl (OT_COUNTERFACTUAL_DIR in tests), events depth_entry / depth_exit,
      each also one "[runaway-depth] <event> {json}" INFO line in bot.log. A trade first seen after a restart (or already
      closed when first seen) is rebuilt from the closed bars only and carries reconstructed=true (no tick samples); a
      restart never writes a trade's event twice (today's file is read once per process).
      SAFETY: main calls pass_ once per tick AFTER the tick's orders (beside _park_shadow_pass, both loop branches). It
      reads trades.db read-only (?mode=ro) and the tick's own price / df_1m; it imports no broker client and no order
      path, holds no lock an order path takes, and every failure is logged once a day and swallowed. Between 16:05 and
      09:30 ET it does nothing. No config, env, configure.sh, unit or schema change; no decision reads it.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import datetime, timezone
from typing import Dict, Optional

logger = logging.getLogger(__name__)

GATES = {}      # WA s36: record only, this file owns no gate

FILE = "runaway_depth.jsonl"
STRATEGY = "RunawayContinuation"
MAX_SAMPLES = 2400                  # a full session of ~15 s ticks is ~1,560
_STATE: Dict[str, object] = {"day": None, "trades": {}, "done": set(), "restored": False, "said": set()}


# ── plumbing ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _dir() -> str:
    return os.environ.get("OT_COUNTERFACTUAL_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "counterfactual")


def path() -> str:
    return os.path.join(_dir(), FILE)


def reset() -> None:
    """Tests: forget this process's state (a restart)."""
    _STATE.update(day=None, trades={}, done=set(), restored=False, said=set())


def _warn_once(kind: str, msg: str, *a) -> None:
    key = (str(_STATE.get("day")), kind)
    if key in _STATE["said"]:
        return
    _STATE["said"].add(key)
    try:
        logger.warning("[runaway-depth] " + msg, *a)
    except Exception:                                           # noqa: BLE001
        pass


def _write(event: str, row: dict) -> None:
    out = {"event": event, "ts_epoch": round(time.time(), 3), "rule": "runaway_depth", **row}
    try:
        os.makedirs(_dir(), exist_ok=True)
        with open(path(), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("write", "row NOT written (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)
    try:
        logger.info("[runaway-depth] %s %s", event, json.dumps(out, default=str))
    except Exception:                                           # noqa: BLE001
        pass


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _epoch(v) -> Optional[float]:
    """Epoch seconds of a db timestamp (ISO, naive = UTC), a datetime / Timestamp, or a number. None if unreadable."""
    try:
        if v is None or v == "":
            return None
        if isinstance(v, (int, float)):
            return float(v)
        if hasattr(v, "to_pydatetime"):
            v = v.to_pydatetime()
        if not isinstance(v, datetime):
            v = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return v.timestamp()
    except Exception:                                           # noqa: BLE001
        return None


def _r(v, n=4):
    return None if v is None else round(float(v), n)


# ── the bars ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _bars(df_1m):
    """[(start_epoch, open, high, low, close)] of the frame, oldest first. [] when unreadable."""
    out = []
    try:
        if df_1m is None or len(df_1m) == 0:
            return out
        for ts, o, h, l, c in zip(df_1m.index, df_1m["open"], df_1m["high"], df_1m["low"], df_1m["close"]):
            t = _epoch(ts)
            o, h, l, c = _f(o), _f(h), _f(l), _f(c)
            if None in (t, o, h, l, c):
                continue
            out.append((t, o, h, l, c))
    except Exception:                                           # noqa: BLE001
        return []
    return out


def origin(bars, s: int, orb_lo: float, orb_hi: float, entry_epoch: float, spot: float, day_open_epoch: float):
    """(brk_epoch, L0, X0) in mirrored (s x price) units from the bars known at entry; None when no bar is known."""
    known = [b for b in bars if b[0] >= day_open_epoch and b[0] + 60.0 <= entry_epoch + 1e-6]
    if not known:
        return None
    edge = orb_hi if s > 0 else orb_lo
    brk = None
    for b in known:
        if orb_lo <= b[1] <= orb_hi and s * b[4] > s * edge:
            brk = b[0]
    if brk is None:
        brk = day_open_epoch + 5 * 60.0                     # the 09:35 bar
    leg = [b for b in known if b[0] >= brk] or known[-1:]
    sE = s * spot
    l0 = min([min(s * b[2], s * b[3]) for b in leg] + [sE])
    x0 = max([max(s * b[2], s * b[3]) for b in leg] + [sE])
    return brk, l0, x0


def _depth(x, sp, l0, w):
    try:
        imp = x - l0
        return (_r((x - sp) / imp) if imp > 0 else None), (_r((x - sp) / w) if w and w > 0 else None)
    except Exception:                                           # noqa: BLE001
        return None, None


def _px(sv, s):
    return None if sv is None else _r(s * sv)


# ── today's rows ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _rows(day_open_epoch: float):
    import sqlite3
    from database.trade_logger import get_trade_logger
    cut = datetime.fromtimestamp(day_open_epoch - 6 * 3600.0, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect("file:%s?mode=ro" % get_trade_logger().db_path, uri=True, timeout=2.0)
    try:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(
            "SELECT trade_id, option_side, entry_time, underlying_entry, orb_range_high, orb_range_low, status, "
            "exit_time, exit_reason, exit_submit_ts, paper_trade, option_symbol FROM trades WHERE strategy=? "
            "AND entry_time >= ? ORDER BY entry_time", (STRATEGY, cut)).fetchall()]
    finally:
        conn.close()


def _restore(day: str) -> None:
    """Once per process per day: the trade ids today's file already holds (so a restart writes nothing twice)."""
    _STATE["restored"] = True
    try:
        with open(path()) as fh:
            for ln in fh:
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                if d.get("day") == day and d.get("trade_id"):
                    _STATE["done"].add((d.get("event"), d["trade_id"]))
    except FileNotFoundError:
        pass
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("restore", "today's file unread (%s: %s) - a restart may repeat a row", type(exc).__name__, exc)


def _open_trade(row: dict, bars, day: str, day_open: float, now_e: float, reconstructed: bool):
    s = 1 if str(row.get("option_side") or "").lower().startswith("c") else -1
    hi, lo, spot = _f(row.get("orb_range_high")), _f(row.get("orb_range_low")), _f(row.get("underlying_entry"))
    te = _epoch(row.get("entry_time"))
    base = {"day": day, "trade_id": row.get("trade_id"), "symbol": _symbol(), "side": "call" if s > 0 else "put",
            "paper": int(row.get("paper_trade") or 0), "option_symbol": row.get("option_symbol"),
            "entry_time": row.get("entry_time")}
    if None in (hi, lo, spot, te) or hi <= lo:
        _write("depth_entry", {**base, "feasible": False, "why": "no ORB width / entry spot / entry time on the row"})
        return {"s": s, "dead": True}
    w = hi - lo
    o = origin(bars, s, lo, hi, te, spot, day_open)
    if o is None:
        _write("depth_entry", {**base, "feasible": False, "why": "no closed 1m bar known at entry"})
        return {"s": s, "dead": True}
    brk, l0, x0 = o
    st = {"s": s, "w": w, "l0": l0, "x": x0, "brk": brk, "te": te, "spot": spot, "samples": [],
          "reconstructed": reconstructed, "base": base, "dead": False}
    pf, pw = _depth(x0, s * spot, l0, w)
    if ("depth_entry", base["trade_id"]) not in _STATE["done"]:
        _STATE["done"].add(("depth_entry", base["trade_id"]))
        _write("depth_entry", {**base, "feasible": True, "orb_high": hi, "orb_low": lo, "orb_w": _r(w),
                               "brk_ts": _iso(brk), "leg_origin": _px(l0, s), "entry_underlying": spot,
                               "entry_depth_w": _r((s * spot - l0) / w), "leg_extreme_at_entry": _px(x0, s),
                               "impulse_at_entry_w": _r((x0 - l0) / w), "pullback_frac_at_entry": pf,
                               "pullback_w_at_entry": pw, "reconstructed": reconstructed})
    return st


def _iso(e):
    try:
        return datetime.fromtimestamp(float(e), tz=timezone.utc).isoformat()
    except Exception:                                           # noqa: BLE001
        return None


def _symbol() -> str:
    try:
        import config
        return str(getattr(config, "INSTRUMENT", "") or "")
    except Exception:                                           # noqa: BLE001
        return ""


def _advance(st: dict, bars, upto: float) -> None:
    """X through the CLOSED bars from brk that ended by `upto`."""
    s = st["s"]
    for b in bars:
        if b[0] >= st["brk"] and b[0] + 60.0 <= upto + 1e-6:
            st["x"] = max(st["x"], s * b[2], s * b[3])


def _sample_at(samples, t):
    """The newest sample at or before t, else the first after; None when there are none or t is unknown."""
    if not samples or t is None:
        return None
    before = [x for x in samples if x[0] <= t + 1e-6]
    if before:
        return before[-1]
    return samples[0]


def _close_trade(st: dict, row: dict, bars) -> None:
    base, s, l0, w = st["base"], st["s"], st["l0"], st["w"]
    t_fill, t_dec = _epoch(row.get("exit_time")), _epoch(row.get("exit_submit_ts"))
    out = {**base, "exit_reason": row.get("exit_reason"), "exit_time": row.get("exit_time"),
           "exit_submit_ts": row.get("exit_submit_ts"), "leg_origin": _px(l0, s), "orb_w": _r(w),
           "brk_ts": _iso(st["brk"]), "reconstructed": bool(st["reconstructed"] or not st["samples"]),
           "samples": len(st["samples"])}
    for tag, t in (("decision", t_dec), ("fill", t_fill)):
        smp = _sample_at(st["samples"], t)
        if smp is None and t is not None:                       # bars only: X through the bars closed by t, P = the
            x = st["x"]                                         # close of the newest bar closed by t
            closed = [b for b in bars if b[0] >= st["brk"] and b[0] + 60.0 <= t + 1e-6]
            for b in closed:
                x = max(x, s * b[2], s * b[3])
            smp = (t, x, s * closed[-1][4]) if closed else None
        if smp is None:
            out.update({f"{tag}_underlying": None, f"{tag}_leg_extreme": None, f"pullback_frac_at_{tag}": None,
                        f"pullback_w_at_{tag}": None})
            continue
        pf, pw = _depth(smp[1], smp[2], l0, w)
        out.update({f"{tag}_sample_ts": _iso(smp[0]), f"{tag}_underlying": _px(smp[2], s),
                    f"{tag}_leg_extreme": _px(smp[1], s), f"impulse_at_{tag}_w": _r((smp[1] - l0) / w),
                    f"pullback_frac_at_{tag}": pf, f"pullback_w_at_{tag}": pw})
    _STATE["done"].add(("depth_exit", base["trade_id"]))
    _write("depth_exit", out)


# ── the pass ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def pass_(price=None, df_1m=None, now=None) -> None:
    """Once per tick, after the tick's orders. Never raises."""
    try:
        _pass(price, df_1m, now)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("pass", "pass failed (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)


def _pass(price, df_1m, now) -> None:
    from utils.time_utils import ET, now_et
    n = now or now_et()
    if n.tzinfo is None:
        n = ET.localize(n) if hasattr(ET, "localize") else n.replace(tzinfo=ET)
    n = n.astimezone(ET)
    hm = n.hour * 60 + n.minute
    if hm < 9 * 60 + 30 or hm > 16 * 60 + 5:
        return
    day = n.date().isoformat()
    if _STATE["day"] != day:
        reset()
        _STATE["day"] = day
    if not _STATE["restored"]:
        _restore(day)
    day_open = n.replace(hour=9, minute=30, second=0, microsecond=0).timestamp()
    now_e = n.timestamp()
    try:
        rows = _rows(day_open)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("db", "trades.db unread (%s: %s) - retried next tick", type(exc).__name__, exc)
        return
    if not rows and not _STATE["trades"]:
        return
    bars = _bars(df_1m)
    p = _f(price)
    trades = _STATE["trades"]
    for row in rows:
        tid = row.get("trade_id")
        if not tid or ("depth_exit", tid) in _STATE["done"]:
            continue
        closed = str(row.get("status") or "").lower() != "open"
        st = trades.get(tid)
        if st is None:
            if _epoch(row.get("entry_time")) is None or _epoch(row.get("entry_time")) < day_open - 3600:
                continue
            reconstructed = closed or ("depth_entry", tid) in _STATE["done"]
            st = trades[tid] = _open_trade(row, bars, day, day_open, now_e, reconstructed)
        if st.get("dead"):
            continue
        _advance(st, bars, now_e if not closed else (_epoch(row.get("exit_time")) or now_e))
        if p is not None and not (closed and st["reconstructed"]):  # a closed trade first seen now: bars only
            st["x"] = max(st["x"], st["s"] * p)
            st["samples"].append((now_e, st["x"], st["s"] * p))
            del st["samples"][:-MAX_SAMPLES]
        if closed:
            _close_trade(st, row, bars)
            trades.pop(tid, None)
