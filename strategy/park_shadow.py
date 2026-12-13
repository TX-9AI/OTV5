"""
strategy/park_shadow.py  v5.0
v5.0  2026-12-13  OTV5 r196 (PARK.SHADOW) — new. RECORD ONLY: EVERY PARK FIRE A FILTER REFUSED, AND EVERY FIRE THAT
      PASSED, IS TRACKED AT THE MARK UNDER TODAY'S PARK EXITS, SO THE GATES' VALUE CAN BE READ. The operator, 2026-12-13:
      "All boxes run the PARK setup, paper only until the edge is reconfirmed ... Yes to the shadow question."
      THE FIRE. strategy/park_plan.prepare, inside the 11:01-11:03 window, once BASE holds (the first-hour move >=
      PARK_MOVE_PCT and GATE-G: the PARK_REGIME_20261213 PREREG s2 BASE) hands the preparation here at each point a
      FILTER refuses it - the equity commitment gate (STARVED: "commit_starved"; refused: the unmet conditions, e.g.
      "pair_agrees", "commitment") and C8.1 ("c8_first_hour_extended") - and once the plan is READY (filters = none). A
      later gate added to prepare between BASE and READY joins by calling note_refused with its condition name.
      note_refused / note_fire only STASH the facts in memory (no I/O, no read): nothing is written or read on the
      tick that may post a real order. ONE shadow per box per session: the first refusal opens it; a later READY on
      the same session supersedes a refused shadow (closed "superseded", unscored) and opens the passed one.
      THE CONTRACT. A passed fire's is the plan's own (contract, mark = prep.premium). A refused fire's is picked here
      exactly as prepare picks (the strike nearest the 11:00 1m close on the side, the chain handed to prepare; two-
      sided, ask >= PARK_MIN_ASK; the mark snapped by execution/tick_size.snap_fill as a buy); no such contract -> one
      "shadow_infeasible" row, never priced (the PREREG s2 feasibility rule). Size, beside only: floor(RISK_PER_TRADE_USD
      / (mark x 100)) - the size PARK books at; the return on premium is the size-free unit.
      THE EXITS - TODAY'S PARK EXITS (execution/exit_engine._evaluate_park, first match), on the shadow's own mark:
        0. X1 (QQQ / SPX only): the last COMPLETED 1m close at / beyond the level park_plan.stop_fire_read gives at the
           fire (the 11:00 close -/+ ATR5), read by park_plan.stop_close_read; asked only on a tick with a fresh mark
        1. LOCK: armed once the mark >= entry x (1 + PARK_LOCK_ARM); armed, out when the mark <= entry x (1 +
           PARK_LOCK_FLOOR). X1 wins the tick, as in _evaluate_park
        2. DELTA FLOOR: |delta| <= PARK_DELTA_FLOOR from PARK_DELTA_FROM_ET (0 / None unread: hold)
        3. CLOSE at PARK_CLOSE_ET (the last fresh mark when the 15:45 tick has none: mark_stale = true)
      The exit price is the deciding tick's mark (paper books the mark; PARK_REGIME_20261213 PREREG s3 / s7b score
      at the mark). THE MARK: the shadow contract's own chain_marks row in the feed store, read-only (bid / ask /
      delta / updated_epoch; mark = (bid + ask) / 2; a row older than data/options_chain.OT_CHAIN_STALE_S, one-sided or
      missing is UNREAD that tick, counted) - the same rows the bot's chain is built from. No broker call, no REST.
      pass_() runs once per tick from main AFTER the tick's entries, exits and the paper wall (main_loop; and in the
      15:40 hard-close branch after the wall's close pass), so it can never delay an order.
      TRADED. A passed shadow reads trades.db (read-only) for today's PARK row on this box: found -> one
      "shadow_traded" row, traded = 1, trade_id named; none by the shadow's exit -> traded = 0 (refused after the
      signal, or the order never filled). A refused shadow is traded = 0.
      ROWS (append-only, data/counterfactual/park_shadow.jsonl, OT_COUNTERFACTUAL_DIR in tests; each also logged as one
      "[park-shadow] <event> {json}" INFO line, which reaches control in the nightly journal copy):
        shadow_entry      shadow_id, day, symbol, is_index, direction, side, filters (list; [] = passed), first_hour
                          move_pct, gap, spot, strike, expiry, option_symbol, streamer_symbol, bid, ask, entry_mark,
                          contracts, risk_usd, stop_level, ts_entry
        shadow_infeasible shadow_id, day, symbol, direction, filters, reason (no row is priced)
        shadow_armed      shadow_id, mark, ts
        shadow_traded     shadow_id, trade_id, paper_trade, entry_premium, contracts
        shadow_exit       shadow_id, reason, kind (x1_stop | lock | delta_floor | close | superseded | unscored),
                          exit_mark, mark_stale, entry_mark, contracts, ret (exit / entry - 1), pnl_usd ((exit - entry)
                          x contracts x 100, fees not in it), mfe_mark, giveback_usd (giveback.py: peak = max(MFE, exit);
                          (max(peak, e) - max(exit, e)) x contracts x 100), hold_min, ticks_unread, traded, trade_id,
                          filters, ts_exit
      RESTART-SAFE: the first pass of a process re-reads today's rows and resumes every open shadow (armed / traded
      kept); an earlier day's shadow left open (the process was down at its close) is closed "unscored", no $.
      NEVER RAISES, NEVER BLOCKS: every entry point catches, logs one warning per kind per day and returns. Module
      constants only: no config, env, configure.sh, unit or schema change; reads OT_COUNTERFACTUAL_DIR only as every
      counterfactual writer does. Imports no broker client and no order path.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import datetime
from typing import Dict, Optional

logger = logging.getLogger(__name__)

GATES = {}      # WA s36: record only, this file owns no gate

FILE = "park_shadow.jsonl"
_STATE: Dict[str, object] = {"day": None, "open": {}, "seen": set(), "pending": [], "restored": False, "said": set()}


# ── plumbing ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _dir() -> str:
    return os.environ.get("OT_COUNTERFACTUAL_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "counterfactual")


def path() -> str:
    return os.path.join(_dir(), FILE)


def _warn_once(kind: str, msg: str, *a) -> None:
    key = (str(_STATE.get("day")), kind)
    said = _STATE["said"]
    if key in said:
        return
    said.add(key)
    try:
        logger.warning("[park-shadow] " + msg, *a)
    except Exception:                                           # noqa: BLE001
        pass


def _write(event: str, row: dict) -> None:
    out = {"event": event, "ts_epoch": time.time(), "rule": "park_shadow", **row}
    try:
        os.makedirs(_dir(), exist_ok=True)
        with open(path(), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("write", "row NOT written (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)
    try:
        logger.info("[park-shadow] %s %s", event, json.dumps(out, default=str))
    except Exception:                                           # noqa: BLE001
        pass


def _now_et():
    from utils.time_utils import now_et
    return now_et()


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def reset() -> None:
    """Tests: forget this process's state (a restart)."""
    _STATE.update(day=None, open={}, seen=set(), pending=[], restored=False, said=set())


# ── the plan's two hooks: stash only ─────────────────────────────────────────────────────────────────────────────────
def _facts(prep, symbol, day, filters, chain, passed: bool) -> dict:
    return {"passed": passed, "symbol": str(symbol or ""), "day": str(day), "filters": list(filters or ()),
            "direction": getattr(prep, "direction", ""), "side": getattr(prep, "side", ""),
            "move_pct": getattr(prep, "move_pct", None), "gap": getattr(prep, "gap", None),
            "spot": getattr(prep, "spot", None), "contract": getattr(prep, "contract", None),
            "premium": getattr(prep, "premium", None), "bid": getattr(prep, "bid", None),
            "ask": getattr(prep, "ask", None), "stop": getattr(prep, "stop", None), "chain": chain,
            "ts": time.time()}


def note_refused(prep, *, symbol, day, filters, chain=None) -> None:
    """park_plan.prepare: BASE held and a filter refused the fire. Stash only (no I/O). Never raises."""
    try:
        _STATE["pending"].append(_facts(prep, symbol, day, filters, chain, False))
    except Exception:                                           # noqa: BLE001
        pass


def note_fire(prep, *, symbol, day) -> None:
    """park_plan.prepare: the plan is READY (every filter passed). Stash only (no I/O). Never raises."""
    try:
        _STATE["pending"].append(_facts(prep, symbol, day, (), None, True))
    except Exception:                                           # noqa: BLE001
        pass


# ── the contract of a refused fire, picked as prepare picks ──────────────────────────────────────────────────────────
def pick(chain, direction: str, spot, symbol: str):
    """(contract, bid, ask, mark) or (None, ..., why). The strike nearest spot on the side (ties: the lower strike),
    two-sided, ask >= PARK_MIN_ASK; the mark snapped as a buy (execution/tick_size.snap_fill) - prepare's own rule."""
    import config
    rows = (getattr(chain, "calls", None) if direction == "long" else getattr(chain, "puts", None)) or []
    s0 = _f(spot)
    if chain is None or not rows or s0 is None:
        return None, None, None, "no chain"
    best = None
    for k in rows:
        s = _f(getattr(k, "strike", None))
        if s is None:
            continue
        key = (abs(s - s0), s)
        if best is None or key < best[0]:
            best = (key, k)
    k = best[1] if best else None
    bid, ask = (_f(getattr(k, "bid", None)), _f(getattr(k, "ask", None))) if k is not None else (None, None)
    if not (k is not None and bid is not None and ask is not None and ask >= bid > 0
            and ask >= float(config.PARK_MIN_ASK)):
        return None, bid, ask, "no two-sided ATM contract with ask >= %.2f" % float(config.PARK_MIN_ASK)
    from execution.tick_size import snap_fill
    return k, bid, ask, snap_fill((bid + ask) / 2.0, "buy", symbol=symbol, bid=bid, ask=ask)


def _open_from(fx: dict) -> None:
    import config
    from strategy import park_plan as PP
    sym, day = fx["symbol"], fx["day"]
    sid = "%s-%s" % (sym, day)
    base = {"shadow_id": sid, "day": day, "symbol": sym, "is_index": PP.is_index(sym), "direction": fx["direction"],
            "side": fx["side"], "filters": fx["filters"], "move_pct": fx["move_pct"], "gap": fx["gap"],
            "spot": fx["spot"]}
    if fx["passed"]:
        k, bid, ask, mark = fx["contract"], _f(fx["bid"]), _f(fx["ask"]), _f(fx["premium"])
        stop = (fx.get("stop") or {}).get("level")
    else:
        k, bid, ask, mark = pick(fx["chain"], fx["direction"], fx["spot"], sym)
        stop = None
        if k is not None and PP.stop_in_scope(sym):
            from datetime import date as _date
            stop = PP.stop_fire_read(sym, _date.fromisoformat(day), fx["spot"], fx["side"]).get("level")
    if k is None or mark is None or not mark > 0:
        _write("shadow_infeasible", {**base, "reason": mark if isinstance(mark, str) else "no contract"})
        return
    risk = float(getattr(config, "RISK_PER_TRADE_USD", 0.0) or 0.0)
    per = risk / (mark * 100.0)                                 # a SIZE, beside only: never an order price
    n_size = int(per // 1) if per > 0 else 0
    rec = {**base, "strike": _f(getattr(k, "strike", None)), "expiry": str(getattr(k, "expiry", "") or ""),
           "option_symbol": str(getattr(k, "symbol", "") or ""),
           "streamer_symbol": str(getattr(k, "streamer_symbol", "") or ""), "bid": bid, "ask": ask,
           "entry_mark": mark, "contracts": n_size,
           "risk_usd": risk, "stop_level": _f(stop), "ts_entry": fx["ts"]}
    _write("shadow_entry", rec)
    rec.update(armed=False, mfe=mark, last_mark=mark, unread=0, traded=None, trade_id=None)
    _STATE["open"][sid] = rec


def _take_pending() -> None:
    pend, _STATE["pending"] = _STATE["pending"], []
    for fx in pend:
        try:
            sid = "%s-%s" % (fx["symbol"], fx["day"])
            seen = _STATE["seen"]
            cur = _STATE["open"].get(sid)
            if fx["passed"]:
                if sid in seen and not (cur is not None and cur.get("filters")):
                    continue                                    # already passed (or closed) this session
                if cur is not None:                             # a refused shadow superseded by a READY tick
                    _close(cur, "superseded by a later READY tick", "superseded", None, False, scored=False)
            elif sid in seen:
                continue                                        # first refusal wins; one shadow per session
            seen.add(sid)
            _open_from(fx)
        except Exception as exc:                                # noqa: BLE001
            _warn_once("open", "shadow NOT opened (%s: %s) - record only", type(exc).__name__, exc)


# ── restart: resume today's open shadows from the file ──────────────────────────────────────────────────────────────
def _restore(today: str) -> None:
    _STATE["restored"] = True
    try:
        p = path()
        if not os.path.exists(p):
            return
        ent, closed, armed, traded = {}, set(), set(), {}
        with open(p) as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except Exception:                               # noqa: BLE001
                    continue
                sid, ev = r.get("shadow_id"), r.get("event")
                if not sid:
                    continue
                if ev == "shadow_entry":
                    ent[sid] = r
                elif ev in ("shadow_exit", "shadow_infeasible"):
                    closed.add(sid)
                elif ev == "shadow_armed":
                    armed.add(sid)
                elif ev == "shadow_traded":
                    traded[sid] = r.get("trade_id")
        for sid, r in ent.items():
            _STATE["seen"].add(sid)
            if sid in closed:
                continue
            rec = {k: v for k, v in r.items() if k not in ("event", "ts_epoch", "rule")}
            rec.update(armed=sid in armed, mfe=r.get("entry_mark"), last_mark=None, unread=0,
                       traded=1 if sid in traded else None, trade_id=traded.get(sid))
            if str(r.get("day")) != today:
                _close(rec, "unscored: the process was down at this shadow's close", "unscored", None, False,
                       scored=False)
                continue
            _STATE["open"][sid] = rec
            logger.info("[park-shadow] resumed %s after a restart (armed=%s)", sid, rec["armed"])
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("restore", "restore failed (%s: %s) - record only", type(exc).__name__, exc)


# ── the mark, the trade, the exits ──────────────────────────────────────────────────────────────────────────────────
def read_mark(streamer_symbol: str, now_epoch: float):
    """(mark, |delta| or None) from the feed store's chain_marks row, or (None, None) when missing, one-sided or older
    than OT_CHAIN_STALE_S. Read-only; no broker call."""
    import sqlite3
    from data.options_chain import _feed_db_path, OT_CHAIN_STALE_S
    if not streamer_symbol:
        return None, None
    conn = sqlite3.connect("file:%s?mode=ro" % _feed_db_path(), uri=True, timeout=2.0)
    try:
        row = conn.execute("SELECT bid, ask, delta, updated_epoch FROM chain_marks WHERE streamer_symbol=?",
                           (streamer_symbol,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None, None
    bid, ask, d, ue = (_f(x) for x in row)
    if bid is None or ask is None or not (ask >= bid > 0) or ue is None or now_epoch - ue > float(OT_CHAIN_STALE_S):
        return None, None
    return (bid + ask) / 2.0, (abs(d) if d else None)


def _trade_today(day: str):
    """(trade_id, paper_trade, entry_premium, contracts) of today's first PARK row on this box (trades.db read-only),
    or None."""
    import sqlite3
    from datetime import date as _date, timezone
    from database.trade_logger import get_trade_logger
    from utils.time_utils import ET
    d = _date.fromisoformat(day)
    cut = datetime(d.year, d.month, d.day, tzinfo=ET).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect("file:%s?mode=ro" % get_trade_logger().db_path, uri=True, timeout=2.0)
    try:
        return conn.execute("SELECT trade_id, paper_trade, entry_premium, contracts FROM trades WHERE strategy='PARK' "
                            "AND entry_time >= ? ORDER BY entry_time LIMIT 1", (cut,)).fetchone()
    finally:
        conn.close()


def _close(rec: dict, reason: str, kind: str, mark, stale: bool, scored: bool = True) -> None:
    e = _f(rec.get("entry_mark"))
    n = int(rec.get("contracts") or 0)
    out = {"shadow_id": rec.get("shadow_id"), "day": rec.get("day"), "symbol": rec.get("symbol"),
           "is_index": rec.get("is_index"), "direction": rec.get("direction"), "filters": rec.get("filters"),
           "reason": reason, "kind": kind, "entry_mark": e, "contracts": n,
           "traded": 1 if rec.get("traded") == 1 else 0, "trade_id": rec.get("trade_id"),
           "ticks_unread": rec.get("unread", 0), "ts_exit": time.time()}
    if scored and e and mark is not None:
        x = float(mark)
        peak = max(_f(rec.get("mfe")) or e, x)
        out.update(exit_mark=round(x, 4), mark_stale=bool(stale), ret=round(x / e - 1.0, 6),
                   pnl_usd=round((x - e) * n * 100.0, 2), mfe_mark=round(peak, 4),
                   giveback_usd=round((max(peak, e) - max(x, e)) * n * 100.0, 2),
                   hold_min=round((out["ts_exit"] - float(rec.get("ts_entry") or out["ts_exit"])) / 60.0, 1))
    else:
        out.update(exit_mark=None, mark_stale=bool(stale), ret=None, pnl_usd=None)
    _write("shadow_exit", out)
    _STATE["open"].pop(rec.get("shadow_id"), None)


def decide(rec: dict, mark, delta, now, stop_close=None) -> str:
    """The exit reason this tick ("" = hold), _evaluate_park's order: X1 (fresh mark only) / LOCK, X1 winning the
    tick; DELTA FLOOR; CLOSE. Updates rec's armed / mfe. stop_close: park_plan.stop_close_read's answer (tests)."""
    import config
    from strategy import park_plan as PP
    e = _f(rec.get("entry_mark")) or 0.0
    hm = (now.hour, now.minute)
    stop_why = ""
    lvl = _f(rec.get("stop_level"))
    if mark is not None and lvl and PP.stop_in_scope(rec.get("symbol")):
        got = stop_close if stop_close is not None else PP.stop_close_read(rec.get("symbol"), now)
        if not isinstance(got, str):
            hhmm, c = got
            side = rec.get("side")
            if (side == "call" and c <= lvl) or (side == "put" and c >= lvl):
                stop_why = "park_stop: %s 1m close %.2f %s stop_level %.2f" % (
                    hhmm, c, "<=" if side == "call" else ">=", lvl)
    why = ""
    if e > 0 and mark is not None:
        rec["mfe"] = max(_f(rec.get("mfe")) or e, mark)
        if not rec.get("armed") and mark >= e * (1 + config.PARK_LOCK_ARM):
            rec["armed"] = True
            _write("shadow_armed", {"shadow_id": rec.get("shadow_id"), "mark": round(mark, 4), "ts": time.time()})
        if rec.get("armed") and mark <= e * (1 + config.PARK_LOCK_FLOOR):
            why = "park_lock: mark %.2f <= %.2f after +%.0f%%" % (mark, e * (1 + config.PARK_LOCK_FLOOR),
                                                                  config.PARK_LOCK_ARM * 100)
    if stop_why:
        why = stop_why
    if not why and mark is not None and hm >= tuple(config.PARK_DELTA_FROM_ET) and delta \
            and delta <= config.PARK_DELTA_FLOOR:
        why = "park_delta_floor: |delta| %.3f <= %.2f" % (delta, config.PARK_DELTA_FLOOR)
    if not why and hm >= tuple(config.PARK_CLOSE_ET):
        why = "park_close_%02d:%02d_ET" % tuple(config.PARK_CLOSE_ET)
    return why


_KIND = (("park_stop", "x1_stop"), ("park_lock", "lock"), ("park_delta_floor", "delta_floor"), ("park_close", "close"))


def pass_(now=None) -> None:
    """Once per tick, from main AFTER the tick's orders. Opens stashed shadows, then walks every open one. Never
    raises."""
    try:
        now = now or _now_et()
        today = now.date().isoformat()
        if _STATE["day"] != today:
            _STATE.update(day=today, seen=set(), said=set())
            for _old in [v for v in _STATE["open"].values() if str(v.get("day")) != today]:
                _close(_old, "unscored: still open when the session day ended", "unscored", None, False, scored=False)
            _STATE["restored"] = False
        if not _STATE["restored"]:
            _restore(today)
        if _STATE["pending"]:
            _take_pending()
        if not _STATE["open"]:
            return
        ep = now.timestamp()
        for sid, rec in list(_STATE["open"].items()):
            try:
                if not rec.get("filters") and rec.get("traded") is None:
                    try:
                        tr = _trade_today(str(rec.get("day")))
                    except Exception as exc:                    # noqa: BLE001
                        tr = None
                        _warn_once("trades", "trades.db unreadable (%s) - traded read next tick", type(exc).__name__)
                    if tr:
                        rec["traded"], rec["trade_id"] = 1, tr[0]
                        _write("shadow_traded", {"shadow_id": sid, "trade_id": tr[0], "paper_trade": tr[1],
                                                 "entry_premium": tr[2], "contracts": tr[3]})
                try:
                    mark, delta = read_mark(str(rec.get("streamer_symbol") or ""), ep)
                except Exception as exc:                        # noqa: BLE001
                    mark, delta = None, None
                    _warn_once("marks", "chain_marks unreadable (%s: %s) - the shadow holds", type(exc).__name__, exc)
                if mark is None:
                    rec["unread"] = int(rec.get("unread") or 0) + 1
                else:
                    rec["last_mark"] = mark
                why = decide(rec, mark, delta, now)
                if why:
                    kind = next((k for p, k in _KIND if why.startswith(p)), "close")
                    px = mark if mark is not None else _f(rec.get("last_mark"))
                    _close(rec, why, kind, px, mark is None, scored=px is not None)
            except Exception as exc:                            # noqa: BLE001
                _warn_once("walk", "walk failed for %s (%s: %s) - retried next tick", sid, type(exc).__name__, exc)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("pass", "pass failed (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)
