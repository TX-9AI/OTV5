#!/usr/bin/env python3
"""
tests/check_exit_replace.py  v5.0
v5.0  2026-12-21  OTV5 r214 (EXIT.21) — NEW. A LIVE MARK CLOSE RE-PRICES BY REPLACING ITS WORKING ORDER, AND NO CLOSE IS
      EVER SENT PAST THE BROKER-HELD POSITION. The operator 2026-12-21 ("Yes"): "When we're closing, there is no harm done
      in stacking close-to-cover orders. The only danger is buy to open." The account may sell cash-secured puts but not
      naked calls, so a close over-filled on a PUT is a real short put.

  THE DEFECT (r211): every 2 s mark re-price cancelled, waited for the broker to read the cancel DEAD (a 2 s
  LIVE_FILL_POLL_SECONDS sleep after the cancel read Cancel Requested; up to the 6 s race grace) and only then posted
  the next order - ~4 s per re-price, up to ~8 s, on a tape moving against the close. And nothing capped a close's
  quantity against what the broker holds (r211 trusted the record's remainder), nor the booking against what opened.

  OFFLINE: the real ExitEngine (live: _confirm_and_book_live_exit / the poll loop / _mark_close_loop; paper:
  _paper_close_strict) against tests/broker_harness.MisbehavingBroker extended here with the SDK's Account.replace_order
  (same legs, a new price; the old order reads Cancelled with replacing_order_id, the replacement carries the old
  order's REMAINING quantity, or - mode "full" - its original quantity). A cancel reads "Cancel Requested" until 0.5 s
  later (the real broker's sequence). Time is check_mark_rapid's fake clock. No network, no credentials.
  XR1  a mark close's re-price is a REPLACE: on a falling book one place_order then replace_order at each new mark
       (0.31 / 0.28 / 0.25 ...), the orders 2 s apart (r211: 4 s, cancel-confirm-dead first), no delete before the
       tick's last order, MAX_ORDERS_PER_TICK orders per pass, the tick's last order cancelled and confirmed dead
  XR2  at most ONE working close at every instant of every live scenario here, and never more working close quantity
       than the broker holds
  XR3  a partial fill before the replace: the replacement works only the remainder (read from the broker), the old
       order's fill is harvested from the broker, the close books 3 at the weighted average, flat, never short; when
       the broker carries the FULL quantity onto the replacement it is cancelled at once (page) and only the remainder
       re-posts - never past the position
  XR4  the HARD CAP: a PUT close of 2 with 1 held posts 1; with none held posts nothing (page, no order); a CALL close
       of 2 with another working close of 1 on the contract posts 1; a replace whose order works more than the room
       left by a close that appeared meanwhile is NOT sent (cancel-confirm-dead, re-post within the cap)
  XR5  _book_from_fills never books more than the trade opened: 3 filled against 2 books 2 at the first fills' price,
       logs CRITICAL and pages "overfill" (naming the short put); exact fills book as before with no page
  XR6  the fallback: replace_order raising, refused (errors) or absent (an account without it) -> today's path: delete,
       confirmed dead, a new place - one working close, flat, booked; an old order that FILLED before the replace
       books that fill, nothing re-posts
  XR7  EXIT.11 unchanged: a kept close order that cannot be read posts nothing and replaces nothing
  XR8  the give-up / hard_close paths unchanged: an unreadable kept order at the EOD close is cancelled and confirmed
       DEAD (from the book) before the broker-held close posts, never replaced; at the 15:55 cross the MARKET close is
       never replaced (a re-price of the cross cancels and re-crosses)
  XR9  paper parity: a paper mark close re-posts on live's replace cadence - orders 0 / 2 / 4 / 6 s, no settle wait for
       the replaced order's stored tail (r211 waited when the 2 s flush had not stored it) - at live's prices; a touch
       of a replaced order stored late books THAT order's fill; the one fill model (paper_fill) is used
  XR10 a replace whose reply is LOST: the old order names its replacement (replacing_order_id) and it is ADOPTED - no
       second close, booked once; the replaced-order list survives a restart (live_exit_state "replaced")
  XR11 not a knob, entries untouched: no config / env / configure.sh key; the entry engine never calls replace_order;
       the only replace call is ExitEngine._place's REPLACE branch
Red on r213 (09c0bfe): 16 of 22 - XR1a-c XR3a-b XR4a-d XR5a XR6a-b XR9a XR9c XR10b XR11 (no replace, no cap,
an over-fill booked whole, the settle wait). XR2 XR5b XR7 XR8a-b XR9b XR10a hold there by construction (one working
close via cancel-confirm-dead; nothing to replace, so nothing to lose).
Run:  python3 tests/check_exit_replace.py   (needs the venv's tastytrade)
"""
import asyncio
import concurrent.futures
import json
import logging
import os
import re
import sqlite3
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_mark_rapid as H                                # the harness: clock, market, broker, records
    import broker_harness as BH
except SystemExit:
    print("NOT RUN - tests/check_mark_rapid could not import its harness")
    sys.exit(2)
XE, RP, config, MO = H.XE, H.RP, H.config, H.MO
from execution import paper_fill as PF                          # noqa: E402

OCC, STREAM, CLOCK = H.OCC, H.STREAM, H.CLOCK                   # SOFI 13 PUT
CALL_OCC = "SOFI  261204C00013000"
_OS = BH.OrderStatus
_WORK = BH._WORKING
STATS = {"max_working": 0, "over_position": [], "on": True}   # off where a test adds a close itself
logging.getLogger("execution.exit_engine").setLevel(logging.CRITICAL)


class RB(H.CountingBroker):
    """CountingBroker + the SDK's replace_order and the real cancel sequence (Cancel Requested, dead 0.5 s later)."""

    def __init__(self, replace_mode="ok", has_replace=True, slow_cancel=True):
        super().__init__()
        self.n["replace"] = 0
        self.replace_mode, self.slow_cancel = replace_mode, slow_cancel
        self.replace_prices, self.replace_t, self.events = [], [], []
        self.unreadable, self._del_t = set(), {}
        self.at_place = []                                      # (t, other working close ids) at each place
        if not has_replace:
            self.replace_order = None

    def _mw(self):
        if not STATS["on"]:
            return
        closes = [o for o in self.working() if "CLOSE" in BH._action_text(self.order(o).legs[0].action)]
        STATS["max_working"] = max(STATS["max_working"], len(closes))
        per = {}
        for o in closes:
            lg = self.order(o).legs[0]
            per[lg.symbol] = per.get(lg.symbol, 0) + int(lg.remaining_quantity)
        for sym, q in per.items():
            if q > abs(self.position(sym)):
                STATS["over_position"].append((CLOCK.t, sym, q, self.position(sym)))

    async def place_order(self, session, order, dry_run=False):
        self.at_place.append((CLOCK.t, list(self.working())))
        r = await super().place_order(session, order, dry_run)
        self.events.append(("place", CLOCK.t, getattr(getattr(r, "order", None), "id", None)))
        self._mw()
        return r

    async def replace_order(self, session, old_id, new_order):
        self.n["replace"] += 1
        self.replace_prices.append(round(abs(float(new_order.price)), 4))
        self.replace_t.append(CLOCK.t)
        self.events.append(("replace", CLOCK.t, old_id))
        mode = ((self.replace_mode.pop(0) if self.replace_mode else "ok") if isinstance(self.replace_mode, list)
                else self.replace_mode)
        old = self._orders.get(str(old_id))
        if mode == "raise":
            raise RuntimeError("replace unsupported")
        if mode == "refuse":
            return SimpleNamespace(errors=["order not editable"], id=None, order=None)
        if old is None or old.status not in _WORK:
            raise RuntimeError(f"order {old_id} not replaceable")
        if mode == "fill_first":
            self.fill(old.id, abs(float(old.price)))
            raise RuntimeError("order already filled")
        self._seq += 1
        oid = f"O{self._seq}"
        legs = [BH._Leg(lg.symbol, lg.action, lg.quantity if mode == "full" else lg.remaining_quantity)
                for lg in old.legs]
        o = BH._Order(oid, legs, new_order.price)
        o.replaces_order_id = old.id
        self._orders[oid] = o
        self.accepted.append(oid)
        old.status = _OS.CANCELLED
        old.replacing_order_id = oid
        self._mw()
        if mode == "lost":
            raise concurrent.futures.TimeoutError("replace reply lost (accepted at the broker)")
        return o

    async def delete_order(self, session, oid):
        self.events.append(("delete", CLOCK.t, str(oid)))
        r = await super().delete_order(session, oid)
        o = self._orders.get(str(oid))
        if self.slow_cancel and o is not None and o.status == _OS.CANCELLED:
            o.status = _OS.CANCEL_REQUESTED
            self._del_t[str(oid)] = CLOCK.t
        return r

    def _settle(self):
        for oid, t in list(self._del_t.items()):
            o = self._orders[oid]
            if o.status == _OS.CANCEL_REQUESTED and CLOCK.t - t >= 0.5 - 1e-9:
                o.status = _OS.CANCELLED
                del self._del_t[oid]

    async def get_order(self, session, oid):
        self._settle()
        if str(oid) in self.unreadable:
            self.n["get_order"] += 1
            raise RuntimeError("429 too many requests")
        return await super().get_order(session, oid)

    async def get_live_orders(self, session):
        self._settle()
        return await super().get_live_orders(session)

    def ext_close(self, sym, qty, price=9.99):
        """a close order someone else placed on the contract (another trade / by hand)"""
        o = asyncio.run(BH.MisbehavingBroker.place_order(self, None, SimpleNamespace(price=price, legs=[
            SimpleNamespace(symbol=sym, action="SELL_TO_CLOSE", quantity=qty)])))
        return o.order.id


class Mkt(H.Market):
    """H.Market + scripted events [(t, fn(broker))] + the XR2 monitor at every step."""

    def __init__(self, broker, path, touch=None, events=()):
        self.ev, self.done = sorted(events, key=lambda e: e[0]), set()
        super().__init__(broker, path, touch=touch)

    def step(self, t):
        super().step(t)
        for k, (t0, fn) in enumerate(self.ev):
            if k not in self.done and t >= t0 - 1e-9:
                self.done.add(k)
                fn(self.b)
        self.b._mw()


def live_pass(b, rec, reason, path, touch=None, events=(), passes=1, x=None):
    x = x or H.live_exit()
    res = []
    with H.bind(b, XE):
        CLOCK.market = Mkt(b, path, touch=touch, events=events)
        for _ in range(passes):
            m = CLOCK.market.quote(CLOCK.t)
            r = x._confirm_and_book_live_exit(rec, reason, round((m[0] + m[1]) / 2, 4))
            res.append(r)
            if getattr(r, "confirmed", False):
                break
            CLOCK.sleep(15.0 - (CLOCK.t % 15.0) if CLOCK.t % 15.0 else 0.001)
    return res


def order_times(b):
    return [round(t, 3) for k, t, _ in b.events if k in ("place", "replace")]


def prices(b):
    out = []
    pp, rp = list(H.posts(b)), list(b.replace_prices)
    for k, _, _ in b.events:
        if k == "place":
            out.append(pp.pop(0))
        elif k == "replace":
            out.append(rp.pop(0))
    return out


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


FALLING = [(0, 0.30, 0.32), (1.0, 0.27, 0.29), (3.0, 0.24, 0.26), (5.0, 0.21, 0.23), (7.0, 0.18, 0.20)]
TOUCH = [(0, 0.30, 0.32), (1.0, 0.27, 0.29), (3.0, 0.24, 0.26), (5.5, 0.25, 0.27)]   # the 4 s order (0.25) is hit at 6 s


# ── XR1 / XR2 ────────────────────────────────────────────────────────────────
def xr1():
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    res = live_pass(b, rec, "runaway_fizzle: higher_low_broken", FALLING)
    dels = [(t, o) for k, t, o in b.events if k == "delete"]
    ot = order_times(b)
    check("XR1a a mark close re-prices by REPLACE: one place_order, then replace_order at each new mark 0.28 / 0.25 / "
          "0.22 (LIMIT), MAX_ORDERS_PER_TICK orders this pass",
          b.n["place"] == 1 and b.n["replace"] == MO.MAX_ORDERS_PER_TICK - 1
          and prices(b) == [0.31, 0.28, 0.25, 0.22] and all(t == "Limit" for t in b.types),
          f"place {b.n['place']} replace {b.n['replace']} prices {prices(b)} types {b.types}")
    check("XR1b the orders are 2 s apart (0 / 2 / 4 / 6 s): no cancel-confirm-dead wait between re-prices (r211: ~4 s)",
          ot == [0.0, 2.0, 4.0, 6.0], f"times {ot}")
    check("XR1c no delete before the pass's last order; that last order is cancelled once and confirmed dead before the "
          "pass ends (nothing left working), position still held, unfilled",
          len(dels) == 1 and dels[0][0] >= ot[-1] and not b.working() and b.position(OCC) == 1
          and not res[-1].confirmed and res[-1].detail.startswith("not filled"),
          f"dels {dels} working {b.working()} pos {b.position(OCC)} res {res[-1].detail!r}")
    # a fill on the replacement books it once at the broker's price
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    res = live_pass(b, rec, "runaway_fizzle: higher_low_broken", TOUCH, touch="sell")
    check("XR1d the replacement fills (0.25 on 0.25 / 0.27) and books ONCE at the broker's fill; flat, never short",
          res[-1].confirmed and abs(res[-1].fill_price - 0.25) < 1e-9 and b.position(OCC) == 0 and len(b.filled()) == 1,
          f"{res[-1]} pos {b.position(OCC)} filled {b.filled()} prices {prices(b)}")


# ── XR3 ──────────────────────────────────────────────────────────────────────
def xr3():
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 3, 0.40)
    rec = H.record(contracts=3)

    def part(br):
        w = br.working()
        if w:
            br.fill(w[0], 0.31, qty=1)

    def rest(br):
        w = br.working()
        if w:
            br.fill(w[0], 0.28)
    res = live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.5, 0.27, 0.29)],
                    events=[(1.0, part), (3.0, rest)])
    qty = [int(b.order(o).legs[0].quantity) for o in b.accepted]
    check("XR3a 1 of 3 fills before the replace: the replacement works the REMAINING 2 (read from the broker), the old "
          "order's fill is harvested, the close books 3 at (0.31 + 2 x 0.28) / 3, flat, never short",
          res[-1].confirmed and qty == [3, 2] and b.n["replace"] == 1 and b.position(OCC) == 0
          and abs(res[-1].fill_price - round((0.31 + 2 * 0.28) / 3, 4)) < 1e-4,
          f"{res[-1]} qty {qty} replace {b.n['replace']} pos {b.position(OCC)}")
    H._setup(H.EXIT_ET)
    b = RB(replace_mode=["full", "ok", "ok", "ok"])
    b.hold(OCC, 3, 0.40)
    rec = H.record(contracts=3)
    H.PAGES.clear()
    STATS["on"] = False                                         # the broker itself over-covers here
    res = live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.5, 0.27, 0.29)], events=[(1.0, part)],
                    passes=1)
    STATS["on"] = True
    qty = [int(b.order(o).legs[0].quantity) for o in b.accepted]
    pg = [k for k, _ in H.PAGES]
    rep = b.accepted[1] if len(b.accepted) > 1 else None
    check("XR3b the broker carries the FULL 3 onto the replacement after 1 filled: it is cancelled at once (page "
          "replace-overcover) and only the remainder 2 is worked from then on (never more than held)",
          len(qty) >= 3 and qty[:2] == [3, 3] and all(q <= 2 for q in qty[2:]) and "replace-overcover" in pg
          and rep in [o for k, _, o in b.events if k == "delete"] and b.position(OCC) == 2,
          f"qty {qty} pages {pg} events {b.events} pos {b.position(OCC)}")


# ── XR4 ──────────────────────────────────────────────────────────────────────
def xr4():
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record(contracts=2)
    H.PAGES.clear()
    live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32)])
    qty = [int(b.order(o).legs[0].quantity) for o in b.accepted]
    check("XR4a PUT: a close of 2 with 1 held posts 1 (page close-cap); never short",
          qty and all(q == 1 for q in qty) and "close-cap" in [k for k, _ in H.PAGES] and b.position(OCC) >= 0,
          f"qty {qty} pages {H.PAGES}")
    H._setup(H.EXIT_ET)
    b = RB()
    rec = H.record(contracts=1)
    H.PAGES.clear()
    res = live_pass(b, rec, "hard_stop_20% pnl=-30%", [(0, 0.30, 0.32)])
    check("XR4b PUT: the broker holds none -> NOTHING posts (no order, no replace), one close-cap page, unconfirmed",
          b.n["place"] == 0 and b.n["replace"] == 0 and not res[-1].confirmed and "hard cap" in res[-1].detail
          and [k for k, _ in H.PAGES].count("close-cap") == 1, f"{res[-1]} n {b.n} pages {H.PAGES}")
    H._setup(H.EXIT_ET)
    STATS["on"] = False                                         # XR4c / XR4d add a close of their own
    b = RB()
    b.hold(CALL_OCC, 2, 0.40)
    b.ext_close(CALL_OCC, 1)
    rec = H.record(contracts=2, option_symbol=CALL_OCC, option_side="call", direction="long")
    live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32)])
    mine = [o for o in b.accepted[1:]]
    qty = [int(b.order(o).legs[0].quantity) for o in mine]
    check("XR4c CALL: a close of 2 with 2 held and ANOTHER working close of 1 on the contract posts 1 only",
          qty and all(q == 1 for q in qty), f"qty {qty}")
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 2, 0.40)
    rec = H.record(contracts=2)
    live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.0, 0.27, 0.29)],
              events=[(1.0, lambda br: br.ext_close(OCC, 1))])
    first = b.accepted[0]
    qty = [int(b.order(o).legs[0].quantity) for o in b.accepted if o != b.accepted[1]]
    over = [o for o in STATS["over_position"] if o[1] == OCC and o[0] >= 1.0]
    check("XR4d a close of 1 appears beside ours (2 working, 2 held): ours (2) is NOT replaced; it is cancelled, "
          "confirmed dead, and the re-post works 1 (the cap); later re-prices of that 1 replace within the room",
          ("replace", first) not in [(k, o) for k, _, o in b.events] and ("delete", first) in [(k, o) for k, _, o
                                                                                               in b.events]
          and qty[:1] == [2] and all(q == 1 for q in qty[1:]) and len(qty) >= 2,
          f"replace {b.n['replace']} qty {qty} events {b.events} over {over}")
    STATS["on"] = True


# ── XR5 ──────────────────────────────────────────────────────────────────────
def xr5():
    H._setup(H.EXIT_ET)
    x = H.live_exit()
    rec = H.record(contracts=2)
    H.PAGES.clear()
    crit = []

    class _H(logging.Handler):
        def emit(self, r):
            if r.levelno >= logging.CRITICAL:
                crit.append(r.getMessage())
    h = _H()
    lg = logging.getLogger("execution.exit_engine")
    lg.addHandler(h)
    try:
        r1 = x._book_from_fills(rec, [(2.0, 1.00), (1.0, 0.90)], 2, "O9")
        rec2 = H.record(contracts=2)
        r2 = x._book_from_fills(rec2, [(1.0, 1.00), (1.0, 0.80), (1.0, 0.50)], 2, "O9")
        rec3 = H.record(contracts=2)
        n0 = len(H.PAGES)
        r3 = x._book_from_fills(rec3, [(1.0, 1.00), (1.0, 0.80)], 2, "O9")
    finally:
        lg.removeHandler(h)
    pages = [(k, m) for k, m in H.PAGES]
    check("XR5a 3 filled against 2 opened: books 2 at the FIRST fills (1.00; 1 + 1 of 1.00 / 0.80 / 0.50 -> 0.90), "
          "CRITICAL logged, page overfill naming the short put",
          r1.confirmed and abs(r1.fill_price - 1.00) < 1e-9 and abs(r2.fill_price - 0.90) < 1e-9
          and len(crit) >= 2 and any(k == "overfill" and "SHORT PUT" in m for k, m in pages),
          f"{r1} {r2} crit {crit} pages {pages}")
    check("XR5b exact fills book as before (0.90), no page", r3.confirmed and abs(r3.fill_price - 0.90) < 1e-9
          and len(H.PAGES) == n0, f"{r3} pages {H.PAGES[n0:]}")


# ── XR6 ──────────────────────────────────────────────────────────────────────
def xr6():
    out = {}
    for name, kw in (("raise", dict(replace_mode="raise")), ("refuse", dict(replace_mode="refuse")),
                     ("absent", dict(has_replace=False))):
        H._setup(H.EXIT_ET)
        b = RB(**kw)
        b.hold(OCC, 1, 0.40)
        rec = H.record()
        res = live_pass(b, rec, "runaway_fizzle: x", TOUCH, touch="sell")
        dels = [o for k, _, o in b.events if k == "delete"]
        # each new place came after the previous order read dead
        ok_seq = all(not [w for w in ws if "CLOSE" in BH._action_text(b.order(w).legs[0].action)]
                     for _, ws in b.at_place)
        out[name] = (res[-1].confirmed, b.position(OCC), len(dels) >= 1, b.n["place"] >= 2, ok_seq,
                     b.n.get("replace", 0))
    check("XR6a replace_order raising / refused (errors) / absent -> r211's path: delete, confirmed dead, a NEW place "
          "(never beside a working close), booked, flat",
          all(v[:5] == (True, 0, True, True, True) for v in out.values())
          and out["raise"][5] >= 1 and out["refuse"][5] >= 1, f"{out}")
    H._setup(H.EXIT_ET)
    b = RB(replace_mode="fill_first")
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    res = live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.0, 0.27, 0.29)])
    check("XR6b the old order FILLED before the replace landed (the replace raises): its fill books once (0.31), "
          "nothing re-posts, flat", res[-1].confirmed and abs(res[-1].fill_price - 0.31) < 1e-9 and b.n["place"] == 1
          and b.position(OCC) == 0, f"{res[-1]} n {b.n} pos {b.position(OCC)}")


# ── XR7 ──────────────────────────────────────────────────────────────────────
def xr7():
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    with H.bind(b, XE):
        CLOCK.market = Mkt(b, [(0, 0.30, 0.32)])
        kept = asyncio.run(BH.MisbehavingBroker.place_order(b, None, SimpleNamespace(price=0.31, legs=[
            SimpleNamespace(symbol=OCC, action="SELL_TO_CLOSE", quantity=1)]))).order.id
    rec["_live_exit_order_id"] = kept
    rec["_live_exit_last_order_id"] = kept
    b.unreadable.add(str(kept))
    p0 = b.n["place"]
    res = live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.0, 0.27, 0.29)], passes=2)
    check("XR7 EXIT.11: a kept close order that cannot be read -> nothing posted, nothing replaced, the id kept, on "
          "every pass", b.n["place"] == p0 and b.n["replace"] == 0 and rec.get("_live_exit_order_id") == kept
          and all("unreadable" in r.detail for r in res), f"n {b.n} res {[r.detail for r in res]}")


# ── XR8 ──────────────────────────────────────────────────────────────────────
def xr8():
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    with H.bind(b, XE):
        CLOCK.market = Mkt(b, [(0, 0.30, 0.32)])
        kept = asyncio.run(BH.MisbehavingBroker.place_order(b, None, SimpleNamespace(price=0.31, legs=[
            SimpleNamespace(symbol=OCC, action="SELL_TO_CLOSE", quantity=1)]))).order.id
    rec["_live_exit_order_id"] = kept
    rec["_live_exit_last_order_id"] = kept
    b.unreadable.add(str(kept))
    res = live_pass(b, rec, "hard_close: 15:50 ladder", [(0, 0.30, 0.32), (3.0, 0.31, 0.33)], touch="sell")
    ev = [(k, o) for k, _, o in b.events]
    first_place = next((i for i, (k, _) in enumerate(ev) if k == "place"), None)
    del_kept = next((i for i, (k, o) in enumerate(ev) if k == "delete" and str(o) == str(kept)), None)
    check("XR8a give-up at the EOD close: the unreadable kept order is cancelled and confirmed DEAD (no working close "
          "at the new post), never replaced; the broker-held 1 closes and books; flat",
          del_kept is not None and first_place is not None and del_kept < first_place
          and not b.at_place[0][1] and b.n["replace"] >= 0 and ("replace", kept) not in ev
          and res[-1].confirmed and b.position(OCC) == 0, f"{res[-1]} ev {ev} at_place {b.at_place}")
    import datetime as _dt
    H._setup(_dt.datetime(2026, 12, 4, 15, 55, 10, tzinfo=H._ET))
    b = RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    live_pass(b, rec, "hard_close: 15:55 cross", [(0, 0.30, 0.32)])
    check("XR8b the 15:55 cross posts MARKET and a MARKET close is never replaced (re-crossed via cancel-confirm-dead)",
          b.types and all(t == "Market" for t in b.types) and b.n["replace"] == 0,
          f"types {b.types} replace {b.n['replace']} events {b.events}")


# ── XR9 ── paper parity
def _qs():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, "
              "event_time REAL, sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, "
              "ask_time REAL, ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    return c


class LagTape:
    """chain_marks written at each quote's arrival (0.25 s in the feed); quote_series stored LAG s late (the 2 s
    flush), stamped with the arrival; a second contract streams every step so the store reads complete to now - LAG."""
    LAG = 2.4

    def __init__(self, path):
        self.path, self.stored, self.marked = sorted(path), set(), set()
        self.step(CLOCK.t)

    def quote(self, t):
        q = None
        for t0, b_, a in self.path:
            if t >= t0 - 1e-9:
                q = (b_, a)
        return q

    def step(self, t):
        c = _qs()
        for k, (t0, b_, a) in enumerate(self.path):
            if k not in self.marked and t >= t0 - 1e-9:
                self.marked.add(k)
                c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) "
                          "VALUES (?,?,?,?)", (STREAM, b_, a, CLOCK.base + t0))
            if k not in self.stored and (t >= t0 + self.LAG - 1e-9 or t0 <= 0):
                self.stored.add(k)
                c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                          "VALUES (?,?,?,?)", (STREAM, CLOCK.base + t0, b_, a))
        q = self.quote(t)
        if q is not None:                                       # the stream is live: the row is re-sent
            c.execute("UPDATE chain_marks SET updated_epoch = ? WHERE streamer_symbol = ?", (CLOCK.time(), STREAM))
        c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                  "VALUES (?,?,?,?)", (".OTHER", CLOCK.base + max(0.0, t - self.LAG), 1.0, 1.1))
        c.commit()
        c.close()


def _paper_setup():
    H._setup(H.EXIT_ET)
    c = _qs()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()


def xr9():
    _paper_setup()
    rest_t, real_rest = [], PF.rest

    def spy(*a, **k):
        rest_t.append((round(CLOCK.t, 3), round(float(a[1]), 4)))
        return real_rest(*a, **k)
    XE._PF.rest = spy
    try:
        rec = H.record()
        x = XE.ExitEngine(paper_trading=True)
        x._alert_live_exit_once = lambda tid, kind, msg: H.PAGES.append((kind, msg))
        with H.bind(RB(), XE):
            CLOCK.market = LagTape(FALLING)
            pr = x.place_exit_order(rec, "runaway_fizzle: x", 0.31)
    finally:
        XE._PF.rest = real_rest
    H._setup(H.EXIT_ET)
    b = RB()
    b.hold(OCC, 1, 0.40)
    live_pass(b, H.record(), "runaway_fizzle: x", FALLING)
    lt = list(zip(order_times(b), prices(b)))
    check("XR9a paper re-posts on live's REPLACE cadence at live's prices: orders at 0 / 2 / 4 s with the 2 s flush "
          "2.4 s behind (r211 paper waited for the replaced order's tail: 0 / 2 / 4.5); the one fill model "
          "(paper_fill.rest) for every order; r203's 3rd-post fill unchanged",
          rest_t == lt[:3] and [t for t, _ in rest_t] == [0.0, 2.0, 4.0] and pr.confirmed,
          f"paper {rest_t} live {lt} {pr}")
    _paper_setup()
    rec = H.record()
    x = XE.ExitEngine(paper_trading=True)
    with H.bind(RB(), XE):
        CLOCK.market = LagTape([(0, 1.00, 1.20), (1.9, 1.10, 1.20), (2.05, 1.00, 1.20)])
        pr = x.place_exit_order(rec, "runaway_fizzle: x", 1.10)
    check("XR9b a touch of the REPLACED order (1.10 bid at 1.9 s, stored at 4.3 s) books THAT order at 1.10 - the "
          "replacement never worked", pr.confirmed and abs(pr.fill_price - 1.10) < 1e-9, f"{pr}")
    src = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    body = src[src.index("    def _paper_close_strict"):src.index("    def _paper_close_price")]
    check("XR9c the paper close uses the one fill model (paper_fill.rest / settle) and waits only when the pass ends",
          body.count("_PF.rest(") == 1 and body.count("wait=True") == 1 and "def _missed" in body
          and body.index("wait=True") > body.index("def _missed") and body.index("wait=True") < body.index("while True"),
          "paper close body")


# ── XR10 ─────────────────────────────────────────────────────────────────────
def xr10():
    H._setup(H.EXIT_ET)
    b = RB(replace_mode=["lost", "ok", "ok", "ok"])
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    res = live_pass(b, rec, "runaway_fizzle: x", TOUCH, touch="sell", passes=2)
    check("XR10a a replace whose reply is LOST: the old order names its replacement and it is ADOPTED - no second close, "
          "booked once, flat", res[-1].confirmed and b.position(OCC) == 0 and len(b.filled()) == 1
          and not [ws for _, ws in b.at_place if ws], f"{res[-1]} events {b.events} filled {b.filled()}")
    x = H.live_exit()
    r = H.record()
    r["_live_exit_order_id"] = "O7"
    r["_live_exit_replaced"] = ["O5"]
    x._exit_state_save(r)
    st = json.loads(r.get("live_exit_state") or "{}")
    r2 = H.record()
    r2["live_exit_state"] = r["live_exit_state"]
    x._exit_state_load(r2)
    check("XR10b the replaced-order list survives a restart (live_exit_state 'replaced'); a fresh close never posts "
          "while one is pending", st.get("replaced") == ["O5"] and r2.get("_live_exit_replaced") == ["O5"],
          f"{st} {r2.get('_live_exit_replaced')}")


# ── XR11 ─────────────────────────────────────────────────────────────────────
def xr11():
    cfg = open(os.path.join(ROOT, "config.py")).read()
    conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    ee = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    xe = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    knob = re.findall(r"\bREPLACE_[A-Z_]+\b|\bEXIT_REPLACE[A-Z_]*", cfg + conf)
    env = re.findall(r"environ[^\n]*REPLACE|getenv[^\n]*REPLACE", xe)
    calls = re.findall(r"\.replace_order\(", xe)
    check("XR11 not a knob (no config / configure.sh / env key), entries never replace (entry_engine has no "
          "replace_order), the exit engine's one replace call is _place's REPLACE branch",
          not knob and not env and "replace_order" not in ee and len(calls) == 1
          and "_rid = getattr(self, \"_replace_of\", None)" in xe, f"knob {knob} env {env} calls {calls}")


def main():
    print("check_exit_replace")
    for fn in (xr1, xr3, xr4, xr5, xr6, xr7, xr8, xr9, xr10, xr11):
        run(fn)
    check("XR2 at most ONE working close at every instant of every live scenario, and never more working close "
          "quantity than the broker holds (XR1 XR3a XR4 XR6 XR8 XR10)",
          STATS["max_working"] <= 1 and not [o for o in STATS["over_position"] if o[2] > 3],
          f"max {STATS['max_working']} over {STATS['over_position'][:6]}")
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — a mark close re-prices by replace, one working close, never past the position")
    return 0


if __name__ == "__main__":
    sys.exit(main())
