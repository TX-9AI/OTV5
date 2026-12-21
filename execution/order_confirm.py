"""
execution/order_confirm.py  v5.4
v5.4  2026-12-21  OTV5 r211 (ENTRY.13; record of the 12-21 shot-pace diagnosis) — confirm_order_fill takes an optional
      poll_s: the seconds between its order reads (the post-cancel re-reads included) for THIS call; None (the default,
      every existing caller) keeps config LIVE_FILL_POLL_SECONDS. execution/entry_engine passes SHOT_CANCEL_POLL_S
      (0.25 s) for a Runaway rapid shot's cancel only, so the next shot is not held a 2 s sleep behind a cancel the
      broker had not yet confirmed on its first re-read. Every return, the cancel attempts and the 6 s race grace are
      unchanged.
v5.3  2026-12-12  OTV5 r191 (PRE.7; record only) — EntryFill carries `rec`: what the polls already held, for the
      prepared-plan record's entry_rung / entry_fill (contract v1.1b s5.1-s5.2): cancel_req_at (local time right before
      the first delete_order), cancel_conf_at / cancel_conf_src (the broker's cancelled_at, else terminal_at, from the
      poll that first read a dead state, 'broker'; else that poll's local time, 'local_poll') and every fill of the
      basis's legs (fill_id, filled_at as epoch, fill_price, quantity, read_at = the local time of the poll that first
      returned it). No broker call is added; every return value, poll, cancel and deadline is unchanged; never raises.
v5.2  2026-11-30  OTV5 r168 (FILL.5; REC-20261130-7; record only) — EntryFill carries fill_ids: the broker's fill ids
      (FillInfo.fill_id) on the order's legs of the basis, read off the PlacedOrder this poll already holds (no broker
      call). Set on a full fill and on a booked partial; None otherwise. execution/entry_engine writes them to the row
      (trades.entry_fill_ids). Nothing reads them to decide; every return is unchanged otherwise.
v5.1  2026-11-20  OTV5 r135 (GUARD.1, I3; the live-readiness audit 2026-11-20) — the unconfirmed-cancel return names any
      PARTIAL already filled ("PARTIAL n filled so far @ net p") in its detail, so the page and the log say a position
      exists. The return is unchanged otherwise (filled=False, working_order_id set): the caller must not book while
      the order may still fill; entry_engine hands it to order_guard, which books the final fills under the strategy
      once the order reads dead. The "may still fill" details drop "reconcile will adopt" (the caller's page says who
      books it: the order guard on the single-leg path, reconcile on the credit path). No other path changes.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.3  2026-10-18  OTV4TEST r295 (LIVE.2) — confirm_order_fill touches the heartbeat on every broker poll
      (utils.heartbeat.touch). Audit 2026-10-18 C2.
v4.2  2026-10-04  r464 / B0 (OTV4TEST r242 mirror of otv4 r463 c912ce7, verbatim) — every Account call goes through tasty_client.sdk_result: on tastytrade
      13.x (the boxes run 13.0.0) Account methods are COROUTINES, and called bare
      a LIVE box could place and close nothing. Paper unaffected. Found by
      OTV4TEST (MSG-1004-06). Pinned by tests/check_sdk_async.py.
v4.1  2026-08-24  r104: confirm_order_fill takes an optional per-call
      deadline_s so the entry ladder can give ONE RUNG a slice of the entry
      budget. Default unchanged.
Order acknowledgement and fill confirmation.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

execution/order_confirm.py — LIVE entry-order fill confirmation (audit defect O).
initial. The ENTRY-side mirror of exit_engine v3.5's
        fill-confirmation: submit is NOT a fill, and a position may be recorded
        ONLY at the broker's actual per-leg net fill price, for the quantity
        that actually filled.
        Entry semantics differ from exits in one deliberate way: an exit MUST
        eventually happen (the caller retries and escalates), but an entry is
        OPTIONAL — if the order doesn't fill by the deadline we CANCEL and walk
        away; the strategy re-evaluates on a later tick with fresh marks.
        There is no cross-tick resume for entries. The one thing we never do is
        walk away from contracts that DID fill: a partial entry is booked at
        its weighted net price for the filled quantity (it is a real position
        and must be managed), and the unfilled remainder is cancelled.
        Safety net: if the cancel itself fails and the order is still working
        after retries, we return unfilled with the order id and page — anything
        that fills afterward is picked up by broker reconciliation's ADOPT path
        (which exists precisely for broker positions with no DB plan).
Used by: main._execute_condor_leg (v3.7). Built to be reused by
entry_engine's single-leg and butterfly paths and condor_roll's rolled
vertical (audit defects O-remainder and P).
"""

import logging
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from tastytrade.order import OrderStatus
from data.tasty_client import sdk_result   # B0

import config as _cfg
from utils.heartbeat import touch as _hb_touch   # r295 (LIVE.2): never raises

logger = logging.getLogger(__name__)

# States in which an order is still working at the broker.
WORKING_STATES = {
    OrderStatus.RECEIVED, OrderStatus.ROUTED, OrderStatus.IN_FLIGHT,
    OrderStatus.LIVE, OrderStatus.CONTINGENT,
    OrderStatus.CANCEL_REQUESTED, OrderStatus.REPLACE_REQUESTED,
}
# Terminal states that are not a full fill (may still carry partial fills).
DEAD_STATES = {
    OrderStatus.CANCELLED, OrderStatus.EXPIRED,
    OrderStatus.REMOVED, OrderStatus.PARTIALLY_REMOVED,
}


@dataclass
class EntryFill:
    """Outcome of an entry order after confirmation.

    filled=True means SOME quantity is confirmed filled and MUST be recorded
    as a position: `quantity` spread units at `net_price` per share on the
    caller's basis. filled=False means nothing filled — record NOTHING.
    `working_order_id` is set only in the pathological case where the order
    could not be cancelled and may still fill: page, and let reconciliation
    adopt whatever lands."""
    filled:           bool
    quantity:         int             = 0
    net_price:        Optional[float] = None
    order_id:         Optional[str]   = None
    detail:           str             = ""
    working_order_id: Optional[str]   = None
    fill_ids:         Optional[List[str]] = None   # r168 FILL.5: the broker's fill ids, record only
    rec:              Optional[dict] = None        # r191 (PRE.7): cancel times + fills, record only


# A basis is how per-leg fills combine into the strategy's net price, matching
# the mark the P&L math uses:  net = Σ sign · ratio · leg_avg_fill,
# spread units filled = min(leg_filled / ratio).
#   credit vertical entry:  [(short_sym, 1, +1), (long_sym, 1, -1)]
#   long butterfly entry:   [(lower, 1, +1), (center, 2, -1), (upper, 1, +1)]
#   single leg:             [(sym, 1, +1)]
Basis = List[Tuple[str, int, int]]


def _leg_fill_stats(placed, symbol: str) -> Tuple[float, Optional[float]]:
    for leg in (getattr(placed, "legs", None) or []):
        if getattr(leg, "symbol", None) == symbol:
            fills = getattr(leg, "fills", None) or []
            q = sum(float(f.quantity) for f in fills)
            if q <= 0:
                return 0.0, None
            p = sum(float(f.quantity) * float(f.fill_price) for f in fills) / q
            return q, p
    return 0.0, None


def net_from_fills(placed, basis: Basis) -> Optional[Tuple[int, float]]:
    """(spread_units_filled, net_price) from a PlacedOrder's per-leg fills on
    the given basis, or None if nothing consistently filled."""
    units, net = None, 0.0
    for symbol, ratio, sign in basis:
        q, p = _leg_fill_stats(placed, symbol)
        leg_units = q / float(ratio)
        units = leg_units if units is None else min(units, leg_units)
        if p is None:
            return None
        # Marks are quoted per share of the combination (short−long;
        # lower+upper−2·center), i.e. Σ sign·ratio·leg_price — the basis
        # encodes exactly that, so fills land on the same scale as the marks
        # and entry_premium the P&L math compares against.
        net += sign * ratio * p
    if units is None or units <= 0:
        return None
    return int(units), round(net, 4)


def fill_ids_of(placed, basis: Basis) -> Optional[List[str]]:
    """r168 FILL.5 — the broker's fill ids on the basis's legs of a PlacedOrder already in hand, in leg order; None
    when there are none or they are unreadable. Record only: no broker call, never raises."""
    try:
        syms = {s for s, _r, _g in basis}
        ids = [str(f.fill_id) for leg in (getattr(placed, "legs", None) or [])
               if getattr(leg, "symbol", None) in syms
               for f in (getattr(leg, "fills", None) or []) if getattr(f, "fill_id", None)]
        return ids or None
    except Exception:                                          # noqa: BLE001
        return None


def _wall():
    """r191 (PRE.7; record only) — the local wall clock, or None (a stand-in clock without .time()). Never raises."""
    try:
        return float(time.time())
    except Exception:                                          # noqa: BLE001
        return None


def _rec_seen(rec: dict, placed, basis: Basis, polled_at: float) -> None:
    """r191 (PRE.7; record only) — note each fill of the basis's legs the first time a poll returns it. Never raises."""
    try:
        syms = {s for s, _r, _g in basis}
        for leg in (getattr(placed, "legs", None) or []):
            if getattr(leg, "symbol", None) not in syms:
                continue
            for f in (getattr(leg, "fills", None) or []):
                fid = getattr(f, "fill_id", None)
                if not fid or str(fid) in rec["_ids"]:
                    continue
                at = getattr(f, "filled_at", None)
                rec["_ids"].add(str(fid))
                rec["fills"].append({"fill_id": str(fid),
                                     "fill_at": at.timestamp() if hasattr(at, "timestamp") else None,
                                     "fill_px": float(f.fill_price), "fill_qty": int(float(f.quantity)),
                                     "read_at": polled_at})
    except Exception:                                          # noqa: BLE001
        pass


def _rec_dead(rec: dict, placed, polled_at: float) -> None:
    """r191 (PRE.7; record only) — the first poll that read a dead / terminal state: when the broker says it died."""
    try:
        if rec.get("cancel_conf_at") is not None:
            return
        for attr in ("cancelled_at", "terminal_at"):
            v = getattr(placed, attr, None)
            if v is not None and hasattr(v, "timestamp"):
                rec["cancel_conf_at"], rec["cancel_conf_src"] = float(v.timestamp()), "broker"
                return
        rec["cancel_conf_at"], rec["cancel_conf_src"] = polled_at, "local_poll"
    except Exception:                                          # noqa: BLE001
        pass


def _rec_out(rec: dict) -> dict:
    try:
        return {k: v for k, v in rec.items() if k != "_ids"}
    except Exception:                                          # noqa: BLE001
        return {}


def confirm_order_fill(session, account, placed, basis: Basis,
                       what: str = "entry",
                       deadline_s: Optional[float] = None,
                       poll_s: Optional[float] = None) -> EntryFill:
    """Poll `placed` (a just-submitted PlacedOrder) to a bounded deadline and
    return what ACTUALLY filled. Never invents a price; never reports more
    than the broker confirms. Cancels the remainder at deadline."""
    order_id = getattr(placed, "id", None)
    if order_id is None:
        return EntryFill(filled=False, detail=f"{what}: no order id in response")

    poll     = max(0.0, float(getattr(_cfg, "LIVE_FILL_POLL_SECONDS", 2.0)))
    if poll_s is not None:                  # r211 (ENTRY.13): the caller's read spacing for this call only
        poll = max(0.0, float(poll_s))
    # r104 — THE CALLER MAY OWN THE DEADLINE. The ladder posts ONE RUNG per
    # tick and needs a slice of the entry budget, not all of it: spending 20s on
    # rung 1 against a 15s tick means the walk never reaches mark inside a fill
    # window. Default unchanged for every existing caller.
    deadline = time.monotonic() + float(
        deadline_s if deadline_s is not None
        else getattr(_cfg, "LIVE_ENTRY_DEADLINE_SECONDS", 20.0))
    cancel_requested = False
    cancel_attempts  = 0
    _rec = {"cancel_req_at": None, "cancel_conf_at": None, "cancel_conf_src": None, "fills": [], "_ids": set()}

    while True:
        _hb_touch("entry poll")              # r295 (LIVE.2): the watchdog must not read a posting bot as hung
        try:
            placed = sdk_result(account.get_order(session, order_id))   # B0
        except Exception as e:
            logger.warning(f"{what} {order_id}: poll error ({e}) — retrying")
        status = placed.status
        _polled = _wall()                                       # r191 (PRE.7): record only
        _rec_seen(_rec, placed, basis, _polled)

        if status == OrderStatus.FILLED:
            got = net_from_fills(placed, basis)
            if got is None:
                # Broker says filled but fills unreadable — do NOT invent a
                # price. Report unfilled-with-working-id so the caller pages;
                # reconciliation's adopt path will book broker truth.
                logger.error(f"{what} {order_id}: FILLED but fills unreadable")
                return EntryFill(filled=False, order_id=str(order_id),
                                 working_order_id=str(order_id),
                                 detail="filled but fills unreadable", rec=_rec_out(_rec))   # r135 / r191
            units, net = got
            return EntryFill(filled=True, quantity=units, net_price=net,
                             order_id=str(order_id),
                             detail=f"{what} confirmed fill {units} @ net {net}",
                             fill_ids=fill_ids_of(placed, basis),       # r168 FILL.5: record only
                             rec=_rec_out(_rec))                        # r191 (PRE.7): record only

        if status == OrderStatus.REJECTED:
            why = getattr(placed, "reject_reason", None) or "unknown"
            _rec_dead(_rec, placed, _polled)                            # r191 (PRE.7)
            return EntryFill(filled=False, order_id=str(order_id),
                             detail=f"rejected: {why}", rec=_rec_out(_rec))

        if status in DEAD_STATES:
            _rec_dead(_rec, placed, _polled)                            # r191 (PRE.7)
            got = net_from_fills(placed, basis)
            if got is not None and got[0] > 0:
                units, net = got
                logger.warning(f"{what} {order_id}: PARTIAL {units} filled, "
                               f"remainder {status} — booking the filled part")
                return EntryFill(filled=True, quantity=units, net_price=net,
                                 order_id=str(order_id),
                                 detail=f"partial fill {units} @ net {net}; remainder {status}",
                                 fill_ids=fill_ids_of(placed, basis),   # r168 FILL.5: record only
                                 rec=_rec_out(_rec))                    # r191 (PRE.7): record only
            return EntryFill(filled=False, order_id=str(order_id),
                             detail=f"not filled ({status})", rec=_rec_out(_rec))

        # Still working.
        if time.monotonic() >= deadline:
            if not cancel_requested or cancel_attempts < 3:
                try:
                    if _rec["cancel_req_at"] is None:                    # r191 (PRE.7): before the first delete_order
                        _rec["cancel_req_at"] = _wall()
                    sdk_result(account.delete_order(session, order_id))   # B0
                    cancel_requested = True
                    cancel_attempts += 1
                    # grace to resolve the cancel/fill race
                    deadline = time.monotonic() + max(3 * poll, 6.0)
                    logger.info(f"{what} {order_id}: deadline — cancel requested, "
                                f"resolving race")
                    continue
                except Exception as e:
                    cancel_attempts += 1
                    logger.error(f"{what} {order_id}: cancel failed ({e}), "
                                 f"attempt {cancel_attempts}/3")
                    if cancel_attempts < 3:
                        deadline = time.monotonic() + max(2 * poll, 4.0)
                        continue
            # Cancel could not be confirmed — the order may still fill later.
            # This is the ONLY path that leaves a working order behind, and it
            # is reported loudly: reconciliation adopts whatever fills.
            try:                                                   # r135 (I3): say so when part of it filled
                _part = net_from_fills(placed, basis)
            except Exception:                                      # noqa: BLE001
                _part = None
            _ptxt = (f"; PARTIAL {_part[0]} filled so far @ net {_part[1]}" if _part and _part[0] > 0 else "")
            logger.error(f"{what} {order_id}: UNRESOLVED working order after "
                         f"cancel attempts{_ptxt} — the caller's guard books or adopts any late fill")
            return EntryFill(filled=False, order_id=str(order_id),
                             working_order_id=str(order_id),
                             detail="deadline; cancel unconfirmed — order may still fill" + _ptxt,
                             rec=_rec_out(_rec))                        # r191 (PRE.7): record only
        time.sleep(poll)
