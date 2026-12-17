#!/usr/bin/env python3
"""
tests/check_exit_latch.py  v5.1
v5.1  2026-12-16  OTV5 r203 (PAPER.4) — THE RIG PINS THE STRICT PAPER CLOSE: PF.FORCED_KINDS = frozenset() at import (the
      r178 / r181 precedent: a check that uses the paper engine as a harness pins the model its scenario needs - a close
      that stays unfilled across ticks). paper_fill v5.3 fills a paper close at its 3rd post, which would end every latch
      scenario on tick 1; the latch logic under test is unchanged. Also covers tests/check_fizzle_floor_label (imports
      this rig). The liquid-chain model itself is tests/check_paper_liquid.
v5.0  2026-12-11  OTV5 r189 (EXIT.8) — new. A FIRED EXIT STAYS WORKING UNTIL IT FILLS.

  THE DEFECT (OTV5 r187 cd79a9a; 12-10 CVX d4d288e4, reviews/studies/CVX_1210_FORENSIC): runaway_thesis_dead fired at
  10:01:03 on a 1m close 1.7c past the line and the close posted at the mark (rounded down). Every later 1m close back
  inside the line made the trigger say HOLD, and position_manager._manage_one ran the close only while the trigger
  said exit (exit_engine.started_close covers a LIVE partial / kept order id only - never paper, never a cancelled
  unfilled mark order). 15 gaps, 54 min with no order working; the bid touched 1.24 (10:02:23) and 1.30 (11:43); it
  filled 0.80 at 12:42 via the floor: -$518 vs -$210 had the mark orders kept working.

  DRIVEN THROUGH THE REAL PATHS: PositionManager._manage_one / _execute_exit and ExitEngine.place_exit_order (paper:
  _paper_close_strict + execution/paper_fill.rest on a scripted quote tape; live: _confirm_and_book_live_exit against
  tests/broker_harness), on tests/check_mark_rapid's fake clock and feed store. The trigger is scripted: the
  management plan's decide() (None -> the engine's evaluate(), also scripted). One tick = 15 s.
  L1  paper: the trigger fires on tick 1 (0.97 / 1.49, unfilled), says HOLD on tick 2 -> tick 2 still posts the close
      under the SAME reason at the mark (paper_orders rows on tick 2), the record stays latched
  L2  paper, the CVX tape: during the un-fired tick 2 the bid reaches the resting mark (1.00 / 1.49 -> 1.24 / 1.49)
      -> the close fills 1.24 on tick 2, the row is closed under runaway_thesis_dead at 1.24
  L3  a fresh plan evaluation (a HOLD Intent from decide(), which clears _exit_pricing) does not un-make the exit: the
      close keeps posting under the latched reason, and the pricing the CLOSE intent declared rides with it again
  L4  no double close: after the fill, ticks with the trigger false (the record in memory and re-read) post nothing,
      the row is closed once, live_exit_state is NULL, latched_exit() says None; LIVE: fire unfilled on tick 1, HOLD
      on tick 2 re-posts and fills, tick 3 posts nothing; the broker is flat, never short, one fill
  L5  escalation still allowed: latched thesis_dead, then the trigger says the hard floor -> the close goes out under
      the floor reason and the latch follows it; the floor's own decision is never overridden by the latch
  L6  restart: the latch is in the row (live_exit_state "latch"); a new engine + manager on the re-read record with the
      trigger false keeps closing under the latched reason (paper and live)
  L7  no fired exit, the trigger false -> nothing posts, no paper_orders row, no broker call (unchanged)
  L8  pricing / fill rule untouched: the latched close's posted prices are mark_limit(bid, ask, "sell") of each quote
      (the mark rounded toward the fill), exactly what a fresh trigger posts
BORN RED on r187 cd79a9a: L1-L6 (tick 2 posts nothing; no latch, no latched_exit); L7 L8 hold there too.

Run:  python3 tests/check_exit_latch.py   (needs the venv's tastytrade; exit 0 green, 1 red)
"""
import json
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TD = tempfile.mkdtemp(prefix="check_exit_latch.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
               ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "SOFI"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_mark_rapid as H                                # the harness: clock, market, broker, records
except SystemExit:
    print("NOT RUN - tests/check_mark_rapid could not import its harness")
    sys.exit(2)
XE, TL, MO = H.XE, H.TL, H.MO
from execution import paper_fill as PF                          # noqa: E402
PF.FORCED_KINDS = frozenset()   # r203 (PAPER.4): the rig's closes must stay unfilled across ticks (strict touch only)
import execution.position_manager as PM                         # noqa: E402
import strategy.management as MG                                # noqa: E402

STREAM, OCC = H.STREAM, H.OCC
THESIS = "runaway_thesis_dead: 1m close 210.745 > line 210.683"
FLOOR = "hard_stop_20% pnl=-30.1%"


# ── the tape (check_paper_strict's): chain_marks + a quote_series event per change, as the candle feed writes ────
def _qs():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, "
              "event_time REAL, sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, "
              "ask_time REAL, ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    return c


class Tape(H.Market):
    def step(self, t):
        q = self.quote(t)
        if q is not None and (self.refresh or q != self.cur):
            H.set_quote(STREAM, *q)
            c = _qs()
            c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                      "VALUES (?,?,?,?)", (STREAM, H.CLOCK.time(), q[0], q[1]))
            c.commit()
            c.close()
            self.cur = q
        if self.touch is None or q is None:
            return
        for oid in self.b.working():
            o = self.b.order(oid)
            if o.price is not None and PF.strict_fills(self.touch, abs(float(o.price)), q[0], q[1]):
                self.b.fill(oid, abs(float(o.price)))


def setup():
    H._setup(H.EXIT_ET)
    c = _qs()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()


def rows(tid):
    try:
        c = sqlite3.connect(os.environ["OT_TRADES_DB"])
        c.row_factory = sqlite3.Row
        r = [dict(x) for x in c.execute("SELECT * FROM paper_orders WHERE trade_id=? AND kind='exit' ORDER BY id",
                                        (tid,))]
        c.close()
        return r
    except sqlite3.Error:
        return []


def reread(tid):
    with TL.get_trade_logger()._db() as conn:
        row = conn.execute("SELECT * FROM trades WHERE trade_id=?", (tid,)).fetchone()
    return TL.make_record(**dict(row))


class _Quiet:
    def __getattr__(self, name):
        return lambda *a, **k: True


class _Plan:
    def __init__(self):
        self.intent = [None]

    def decide(self, *a, **k):
        return self.intent[0]


def intent(action, reason="", pricing=None):
    it = MG.Intent(action, reason=reason)
    if pricing is not None:
        it.pricing = pricing
    return it


class Rig:
    """One engine + one real PositionManager; trig[0] = (should_exit, reason) answers evaluate(); plan.intent[0] is
    decide()'s answer (None -> evaluate). place_exit_order is spied (reasons) and then runs for real."""

    def __init__(self, paper=True, plan=None):
        self.x = XE.ExitEngine(paper_trading=paper)
        self.x._alert_live_exit_once = lambda tid, kind, msg: H.PAGES.append((kind, msg))
        self.plan = plan or _Plan()
        self.trig = [(False, "")]
        self.reasons = []
        _peo = self.x.place_exit_order

        def _spy(r, why, mark_price=None):
            self.reasons.append(why)
            return _peo(r, why, mark_price)
        self.x.place_exit_order = _spy
        self.x.evaluate = lambda record, prem, **k: XE.ExitDecision(
            should_exit=self.trig[0][0], exit_reason=self.trig[0][1] if self.trig[0][0] else "")
        PM.get_exit_engine = lambda *a, **k: self.x
        MG.get_management_plan = lambda: self.plan
        self.pm = PM.PositionManager(paper_trading=paper)
        self.pm._trade_logger = TL.get_trade_logger()

        def _prem(record, chain=None):
            q = H.CLOCK.market.quote(H.CLOCK.t)
            record["_mark_legs"] = [(STREAM, 1)]
            record["_mark_epoch"] = H.CLOCK.time()
            return round((q[0] + q[1]) / 2, 4)
        self.pm._fetch_current_premium = _prem

    def tick(self, rec, broker):
        """The next 15 s tick boundary, then one _manage_one. Returns keep (True = still open)."""
        t = H.CLOCK.t
        nxt = (int(t // 15) + 1) * 15.0 if t > 0 else 0.0
        if nxt > t:
            H.CLOCK.sleep(nxt - t)
        with H.bind(broker, XE):
            return self.pm._manage_one(rec, None, None)


def new_record(**kw):
    r = H.record(entry_premium=1.54, total_cost=154.0, max_loss=154.0, stop_premium=1.076, **kw)
    return r


_SAVED = {}


def _wire():
    _SAVED.update(gee=PM.get_exit_engine, gam=PM.get_alert_manager, grm=PM.get_risk_manager,
                  gmp=MG.get_management_plan)
    PM.get_alert_manager = lambda: _Quiet()
    PM.get_risk_manager = lambda: _Quiet()


def _unwire():
    if _SAVED:
        PM.get_exit_engine = _SAVED["gee"]
        PM.get_alert_manager, PM.get_risk_manager = _SAVED["gam"], _SAVED["grm"]
        MG.get_management_plan = _SAVED["gmp"]


# the CVX 12-10 option tape, in tick seconds: fire on 0.97 / 1.49; 1.00 / 1.49 by tick 2; the bid jumps to 1.24 inside
# tick 2 (10:02:23), while the trigger says HOLD
CVX = [(0, 0.97, 1.49), (14.0, 1.00, 1.49), (20.5, 1.24, 1.49), (22.0, 1.21, 1.49)]
STATIC = [(0, 0.97, 1.49)]


def l1_l2_l8():
    setup()
    b = H.CountingBroker()
    H.CLOCK.market = Tape(b, STATIC, touch=None)
    g = Rig()
    rec = new_record()
    tid = rec["trade_id"]
    g.trig[0] = (True, THESIS)
    k1 = g.tick(rec, b)
    n1 = len(rows(tid))
    g.trig[0] = (False, "")
    k2 = g.tick(rec, b)
    r2 = rows(tid)[n1:]
    check("L1 paper: fired on tick 1 (unfilled), HOLD on tick 2 -> tick 2 still posts the close under the same reason",
          k1 is True and k2 is True and n1 >= 1 and len(r2) >= 1 and all(r["reason"] == THESIS[:120] for r in r2)
          and g.reasons == [THESIS, THESIS] and (g.x.latched_exit(rec) or ("",))[0] == THESIS
          if hasattr(g.x, "latched_exit") else False,
          f"keep {k1}/{k2} rows tick1={n1} tick2={len(r2)} reasons={g.reasons}")
    exp = MO.mark_limit(0.97, 1.49, "sell", "SOFI")
    posted = sorted({round(float(r["posted"]), 4) for r in rows(tid)})
    check("L8 the latched close posts what a fresh trigger posts: mark_limit(0.97, 1.49, sell) every order",
          posted == [round(float(exp), 4)], f"posted {posted} expected {exp}")

    setup()
    H.CLOCK.market = Tape(b, CVX, touch=None)
    g = Rig()
    rec = new_record()
    tid = rec["trade_id"]
    g.trig[0] = (True, THESIS)
    k1 = g.tick(rec, b)
    g.trig[0] = (False, "")
    k2 = g.tick(rec, b)
    row = reread(tid)
    check("L2 paper, the CVX tape: the bid reaches the resting mark (1.00/1.49 -> 1.24) during the un-fired tick 2 -> "
          "filled 1.24 under runaway_thesis_dead",
          k1 is True and k2 is False and row.get("status") == "closed" and row.get("exit_reason") == THESIS
          and abs(float(row.get("exit_premium") or 0) - 1.24) < 1e-9,
          f"keep {k1}/{k2} row {row.get('status')} {row.get('exit_reason')} {row.get('exit_premium')}")
    return rec, g, b


def l4(rec, g, b):
    tid = rec["trade_id"]
    n0 = len(rows(tid))
    k3 = g.tick(rec, b)
    k4 = g.tick(reread(tid), b)
    row = reread(tid)
    check("L4a paper, no double close: after the fill, ticks with the trigger false post nothing; closed once, "
          "live_exit_state NULL, latched_exit None",
          len(rows(tid)) == n0 and k3 is True and k4 is True and row.get("status") == "closed"
          and not row.get("live_exit_state") and g.x.latched_exit(row) is None and "_exit_latch" not in rec,
          f"rows {n0}->{len(rows(tid))} keep {k3}/{k4} state={row.get('live_exit_state')!r}")

    # LIVE: fire unfilled on tick 1, HOLD on tick 2 -> re-posts and fills on the bid's jump; tick 3 posts nothing
    setup()
    lb = H.CountingBroker()
    lb.hold(OCC, 1, 1.54)
    H.CLOCK.market = Tape(lb, CVX, touch="sell")
    g = Rig(paper=False)
    rec = new_record()
    tid = rec["trade_id"]
    g.trig[0] = (True, THESIS)
    k1 = g.tick(rec, lb)
    p1 = lb.n["place"]
    g.trig[0] = (False, "")
    k2 = g.tick(rec, lb)
    p2 = lb.n["place"]
    k3 = g.tick(rec, lb)
    row = reread(tid)
    check("L4b LIVE: fired unfilled on tick 1, HOLD on tick 2 -> re-posted and filled 1.24; tick 3 posts nothing; "
          "flat, never short, closed once",
          k1 is True and k2 is False and k3 is True and p1 >= 1 and p2 > p1 and lb.n["place"] == p2
          and lb.position(OCC) == 0 and row.get("status") == "closed" and row.get("exit_reason") == THESIS
          and abs(float(row.get("exit_premium") or 0) - 1.24) < 1e-9 and not row.get("live_exit_state")
          and len(lb.working()) == 0,
          f"keep {k1}/{k2}/{k3} places {p1}/{p2}/{lb.n['place']} pos={lb.position(OCC)} "
          f"row={row.get('status')} {row.get('exit_reason')} {row.get('exit_premium')} state={row.get('live_exit_state')!r}")


def l3():
    setup()
    b = H.CountingBroker()
    H.CLOCK.market = Tape(b, STATIC, touch=None)
    g = Rig()
    rec = new_record()
    tid = rec["trade_id"]
    g.plan.intent[0] = intent("CLOSE", THESIS, pricing="floor")
    k1 = g.tick(rec, b)
    n1 = len(rows(tid))
    g.plan.intent[0] = intent("HOLD")
    k2 = g.tick(rec, b)
    r2 = rows(tid)[n1:]
    check("L3 a fresh plan evaluation (HOLD Intent) does not un-make the exit: tick 2 posts under the latched reason, "
          "the declared pricing rides again",
          k1 is True and k2 is True and len(r2) >= 1 and all(r["reason"] == THESIS[:120] for r in r2)
          and g.reasons == [THESIS, THESIS] and rec.get("_exit_pricing") == (THESIS, "floor")
          and (rec.get("_exit_latch") or {}).get("pricing") == "floor",
          f"keep {k1}/{k2} tick2 rows={len(r2)} reasons={g.reasons} pricing={rec.get('_exit_pricing')} "
          f"latch={rec.get('_exit_latch')}")


def l5():
    setup()
    b = H.CountingBroker()
    H.CLOCK.market = Tape(b, STATIC, touch=None)
    g = Rig()
    rec = new_record()
    g.trig[0] = (True, THESIS)
    g.tick(rec, b)
    g.trig[0] = (True, FLOOR)
    k2 = g.tick(rec, b)
    g.trig[0] = (False, "")
    k3 = g.tick(rec, b)
    check("L5 escalation allowed: latched thesis_dead, then the hard floor fires -> the close goes out under the floor "
          "reason, and the latch follows the floor (tick 3, trigger false, still the floor)",
          k2 is True and k3 is True and g.reasons == [THESIS, FLOOR, FLOOR]
          and (rec.get("_exit_latch") or {}).get("reason") == FLOOR,
          f"reasons={g.reasons} latch={rec.get('_exit_latch')}")


def l6():
    for paper in (True, False):
        setup()
        b = H.CountingBroker()
        b.hold(OCC, 1, 1.54)
        H.CLOCK.market = Tape(b, STATIC, touch=None if paper else "sell")
        g = Rig(paper=paper)
        rec = new_record()
        tid = rec["trade_id"]
        g.trig[0] = (True, THESIS)
        g.tick(rec, b)
        st = reread(tid).get("live_exit_state")
        latch = (json.loads(st) or {}).get("latch") if st else None
        g2 = Rig(paper=paper)                                    # the restart: new engine, new manager, re-read row
        rec2 = reread(tid)
        p0 = b.n["place"]
        n0 = len(rows(tid))
        k = g2.tick(rec2, b)
        posted_again = (len(rows(tid)) > n0) if paper else (b.n["place"] > p0)
        check(f"L6 {'paper' if paper else 'LIVE'} restart: the latch is in the row and the re-read record keeps "
              f"closing under it with the trigger false",
              isinstance(latch, dict) and latch.get("reason") == THESIS and k is True and posted_again
              and g2.reasons == [THESIS] and b.position(OCC) == 1 and len(b.working()) <= 1,
              f"latch={latch!r} keep={k} reasons={g2.reasons} posted_again={posted_again} pos={b.position(OCC)}")


def l7():
    setup()
    b = H.CountingBroker()
    b.hold(OCC, 1, 1.54)
    H.CLOCK.market = Tape(b, STATIC, touch="sell")
    for paper in (True, False):
        g = Rig(paper=paper)
        rec = new_record()
        ks = [g.tick(rec, b) for _ in range(3)]
        check(f"L7 {'paper' if paper else 'LIVE'}: no fired exit, the trigger false -> nothing posts (no row, no "
              f"broker call), nothing latched",
              ks == [True] * 3 and not g.reasons and not rows(rec["trade_id"]) and b.calls() == 0
              and "_exit_latch" not in rec and not reread(rec["trade_id"]).get("live_exit_state"),
              f"keeps={ks} reasons={g.reasons} rows={len(rows(rec['trade_id']))} calls={b.calls()}")


def main():
    print("check_exit_latch")
    _wire()
    try:
        for fn in (l1_l2_l8, l3, l5, l6, l7):
            try:
                out = fn()
                if fn is l1_l2_l8 and out:
                    l4(*out)
            except Exception as exc:                            # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")
    finally:
        _unwire()
    if FAILED:
        print(f"\nRED — {len(FAILED)} failed: {', '.join(FAILED)}")
        return 1
    print("\nGREEN — a fired exit stays working at the mark until it fills; escalation, restart and no double close hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
