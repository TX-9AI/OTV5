#!/usr/bin/env python3
"""
tests/check_park_ask_cap.py  v5.0
v5.0  2026-12-31  OTV5 r247 (PARK.12) — new. THE PARK ONE-SHOT IS THE LED PRICE CAPPED AT THE LIVE ASK, ONE FALLBACK AT THE
      FRESH ASK AFTER A CONFIRMED-UNFILLED MISS, AND A SPENT FIRE GOES QUIET. The operator 2026-12-31: "I think the mark
      cap is a defect" and "If we miss on leading the mark, get a fresh millisecond quote while you're canceling the first
      order & bid the ask". 12-31 QQQ 11:02 ET 661P: led 1.72 on 1.65 / 1.67, r218's mark cap posted 1.66, the quote ran
      1.68 -> 1.84, cancelled ONE_SHOT_GONE_RAN after 13 s, never re-posted; then 24 "[park] FIRE" re-fires each opened a
      plan_ledger TRIGGERED row closed "superseded". DRIVEN THROUGH THE REAL PATHS (EntryEngine._place_single_leg ->
      _oneshot_entry / _tend / _cancel, live against tests/broker_harness via check_mark_rapid's harness and fake clock;
      paper through execution/paper_fill; the plan through strategy/park.Park on check_park_cont's CONT fixture store).
  A1  lead_entry.ask_cap: a buy over the ask -> the ask; at / under it unchanged; unusable / None unchanged;
      ASK_CAP_STRATEGIES == ("PARK",); r218's mark_cap / MARK_CAP_STRATEGIES are gone
  A2  THE 12-31 REPLAY: 1.65 / 1.67 (QQQ, delta -0.50, the underlying 0.03 lower than at the quote): lead_limit prices 1.72
      (r185 TIGHT, "ceiling 1.92" - the SHARED path is NOT bounded by the ask), ask_cap -> 1.67
  A3  LIVE PARK on a tight 3.40 / 3.42: ONE LIMIT order at the ask 3.42 (never the mark 3.41), "PARK ASK CAP"
  A4  PAPER PARK posts the same ONE price 3.42
  A5  RUNAWAY UNCHANGED (at 09:49, inside its window): the same quote posts lead_limit's price exactly (over the ask),
      no cap text; its RAN cancel (a signal that even carries a late deadline) posts no fallback (one order), the fire
      spent as before; FALLBACK_STRATEGIES == ("PARK",), FALLBACK_ON == (RAN, TIMEOUT)
  A6  THE FALLBACK (live): the quote runs 3.42 -> 3.60 / 3.62, the first is cancelled RAN, the cancel CONFIRMED unfilled,
      then ONE fallback at the FRESH ASK 3.62 (not led, not the mark); never two working orders at any place_order; the
      log says FIRST led @ 3.42 missed -> cancel confirmed unfilled -> FALLBACK @ the fresh ask 3.62 (quote age); on a
      wide fresh quote 3.56 / 3.66 the fallback bids the ask 3.66, not the mark 3.61
  A7  NO THIRD ORDER: the fallback misses too (RAN) -> cancelled, the fire SPENT ("FALLBACK missed"), a further ask posts
      nothing; exactly 2 orders
  A8  THE CANCEL RACE FIRST: the first order fills in its cancel race -> booked, no fallback; a cancel left working
      (Cancel Requested) -> no fallback (never two working orders)
  A9  A PARTIAL: 1 of 3 filled -> the 1 is booked, nothing else posts (the fallback never exceeds the remainder; r247
      posts none after a partial)
  A10 THE QUOTE: a stale stream (the existing guard says no) and no REST snapshot -> no fallback, the fire SPENT; a REST
      snapshot (3.60 / 3.63) when the stream is stale -> the fallback at ITS ask 3.63
  A11 THE LATE WINDOW: signal.park_late_epoch already past at the miss -> no fallback, SPENT; no deadline -> no fallback
  A12 PAPER MODELS THE TWO STEPS: the paper first misses RAN, ONE paper fallback rests at the fresh ask (fallback True),
      and it fills (paper strict fill) when a later quote's ask reaches it
  A13 THE SPENT FIRE GOES QUIET (the plan, in a child process on check_park_cont's CONT fixture): the first fire carries
      park_late_epoch = the trigger close + 180 s; once entry_engine holds the PARK fire SPENT the next asks return no
      signal, write HOLD rows naming SPENT, open NO plan_ledger row (one row for the fire), log ONE "[park] SPENT" line
      and no "[park] FIRE"; still quiet after the engine forgets the pin; 10:38:01 refuses at not_late as before; an
      engine pin older than PIN_IDLE_S (an earlier session's) is not read as spent
  A14 pins: ask_cap is applied in _oneshot_entry for ASK_CAP_STRATEGIES after the None refusal and before the post; the
      fallback gate in _cancel requires a confirmed cancel; no config / env / configure.sh key
Red on r246 (41d6e99): A1-A4, A6-A14 (no ask_cap / fallback / latch). No broker is reached.
Run:  python3 tests/check_park_ask_cap.py   (needs the venv's tastytrade)
"""
import os
import re
import subprocess
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


# ══ A13: the plan's spent latch, in a child (check_park_cont's fixture sets its own scratch env at import) ══════════
def child_spent():
    import logging
    import sqlite3
    import time
    import check_park_cont as C
    from datetime import datetime
    from strategy import plan as PL

    class _Store:
        def __init__(self, path):
            self.conn = sqlite3.connect(path)
            self.conn.row_factory = sqlite3.Row

        def commit(self):
            self.conn.commit()
    st = _Store(os.path.join(C._TD, "led.db"))
    PL.bind_store(st)
    from execution import entry_engine as EE
    from strategy import park_plan as PP
    from strategy.park import Park
    seen = []

    class _H(logging.Handler):
        def emit(self, r):
            seen.append(r.getMessage())
    lg = logging.getLogger("strategy.park_plan")
    lg.addHandler(_H())
    lg.setLevel(logging.INFO)
    P = Park()
    b, pc = C.bars(700.0, 0.20, 0.0, post=C.UP)
    pb, ppc = C.bars(7000.0, 0.25, 0.0, w=10.0)
    C.feed("QQQ", b, pc, "SPX", pb, ppc)

    def ask(now):
        PL.begin_tick(time.time())
        return P.generate_signal(price_now=702.0, now_et=now, chain=C.Chain(702.0, 1.0), day=C.DAY, symbol="QQQ")

    def led():
        try:
            return [tuple(r) for r in st.conn.execute("SELECT state, closed_ts FROM plan_ledger WHERE strategy='PARK'")]
        except sqlite3.OperationalError:
            return []

    def rows():
        try:
            return [tuple(r) for r in st.conn.execute("SELECT verdict, reason FROM plan_tick WHERE strategy='PARK' "
                                                      "ORDER BY rowid")]
        except sqlite3.OperationalError:
            return []
    EE._SPENT.clear()
    EE._SPENT[("L", "PARK", "call", "long")] = {"seen": time.monotonic() - 100.0, "why": "yesterday"}
    s0 = ask("10:35:05")
    want = datetime(C.DAY.year, C.DAY.month, C.DAY.day, 10, 35, tzinfo=C.ET).timestamp() + 180.0
    check("A13a an engine pin older than PIN_IDLE_S (an earlier session's) is not spent: the fire goes out, carrying "
          "park_late_epoch = the 10:34 trigger close + 180 s",
          s0 is not None and abs(float(getattr(s0, "park_late_epoch", 0) or 0) - want) < 1e-6
          and EE.fire_spent("PARK") == "", f"{s0} {getattr(s0, 'park_late_epoch', None)} want {want}")
    EE._SPENT.clear()
    n_led0 = len(led())
    del seen[:]
    EE._SPENT[("L", "PARK", "call", "long")] = {"seen": time.monotonic(), "why": "ONE_SHOT_GONE_RAN; FALLBACK missed"}
    outs = [ask(t) for t in ("10:35:20", "10:35:35", "10:35:50")]
    n_led1 = len(led())
    EE._SPENT.clear()                                           # the engine forgets an unasked pin after 45 s
    outs.append(ask("10:36:05"))
    n_led2 = len(led())
    rr = rows()[-4:]
    spent_lines = [x for x in seen if x.startswith("[park] SPENT")]
    fire_lines = [x for x in seen if x.startswith("[park] FIRE")]
    check("A13b once the fire is SPENT the next asks return NO signal (and after the engine forgot the pin)",
          outs == [None, None, None, None], f"{outs}")
    check("A13c no new plan_ledger row: the fire keeps its one row (no TRIGGERED / superseded churn)",
          n_led0 == 1 and n_led1 == 1 and n_led2 == 1, f"{n_led0} {n_led1} {n_led2} {led()}")
    check("A13d ONE '[park] SPENT' line and no '[park] FIRE' line after the spend",
          len(spent_lines) == 1 and not fire_lines and "ONE_SHOT_GONE_RAN" in spent_lines[0],
          f"{spent_lines} {fire_lines}")
    check("A13e each spent tick writes a HOLD row naming SPENT (the normal working-plan row; HOLD opens no ledger row)",
          len(rr) == 4 and all(v == "HOLD" and "SPENT" in (why or "") for v, why in rr), f"{rr}")
    p = P.prepare(price_now=702.0, now_et="10:38:01", chain=C.Chain(702.0, 1.0), day=C.DAY, symbol="QQQ")
    check("A13f 10:38:01 refuses at not_late exactly as before (the trigger logic unchanged)",
          not p.ready and p.unmet == ["not_late"], f"{p.ready} {p.unmet}")
    check("A13g the latch is per (day, symbol)", list(PP._SPENT_SAID) == [(C.DAY, "QQQ")], f"{list(PP._SPENT_SAID)}")
    return 1 if FAILED else 0


# ══ the harness half ════════════════════════════════════════════════════════════════════════════════════════════
def harness_main():
    import tempfile
    _TD = tempfile.mkdtemp(prefix="check_park_ask_cap.")
    for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
                   ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"),
                   ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"),
                   ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
        os.environ[_k] = os.path.join(_TD, _v)
    os.environ["OT_INSTRUMENT"] = "SOFI"
    try:
        import check_mark_rapid as H
        from execution import lead_entry as LE
    except SystemExit:
        print("NOT RUN - tests/check_mark_rapid could not import its harness")
        return 2
    EE, CLOCK = H.EE, H.CLOCK
    LINES = []

    class _Cap:
        def write(self, s):
            LINES.append(s)

        def flush(self):
            pass
    import logging
    h = logging.StreamHandler(_Cap())
    h.setLevel(logging.INFO)
    logging.getLogger("execution.entry_engine").addHandler(h)
    logging.getLogger("execution.entry_engine").setLevel(logging.INFO)
    PARK_ET = H.ENTRY_ET.replace(hour=11, minute=1, second=5)

    def setup(at=PARK_ET):
        H._setup(at)
        CLOCK.base = at.timestamp()
        EE._RESTING.clear()
        EE._SPENT.clear()
        del LINES[:]

    class B(H.CountingBroker):
        """records how many orders were working at each place_order; race='fill' fills at the limit on delete;
        cancel_mode 'pending' leaves the cancel unconfirmed."""
        def __init__(self):
            super().__init__()
            self.working_at_place, self.race = [], None

        async def place_order(self, session, order, dry_run=False):
            self.working_at_place.append(len(self.working()))
            return await super().place_order(session, order, dry_run)

        async def delete_order(self, session, oid):
            if self.race == "fill" and str(oid) in self.working():
                self.fill(oid, abs(float(self.order(oid).price)))
            return await super().delete_order(session, oid)

    def book(**kw):
        d = dict(sym=H.STREAM, bid=3.40, ask=3.50, q_rx=1000.0, delta=0.0, gamma=0.0, known=1000.0, u=None, u_rx=None,
                 u_at_q=None, v=0.0)
        d.update(kw)
        return NS(**d)

    def sig(bid, ask, strategy="PARK", late=300.0):
        s = H.signal(H.contract(bid, ask), strategy)
        if late is not None:
            s.park_late_epoch = CLOCK.time() + late
        return s

    def ask_again(b, s, paper=False, n=1, contracts=1):
        out = None
        for _ in range(n):
            CLOCK.sleep(15.0)
            with H.bind(b, EE):
                out = EE.EntryEngine(paper_trading=paper)._place_single_leg(s, contracts)
        return out

    def first(b, path, s, paper=False, contracts=1):
        with H.bind(b, EE):
            CLOCK.market = H.Market(b, path)
            return EE.EntryEngine(paper_trading=paper)._place_single_leg(s, contracts)

    def text():
        return " ".join(LINES)

    RUN = [(0, 3.40, 3.42), (10.0, 3.60, 3.62)]                # the quote runs: RAN at the next ask

    def a1():
        a = LE.ask_cap(book(bid=3.40, ask=3.42), 3.45)
        b = LE.ask_cap(book(bid=3.40, ask=3.42), 3.41)
        c = LE.ask_cap(book(bid=3.40, ask=3.42), 3.42)
        e = LE.ask_cap(book(bid=0.0, ask=-1.0), 3.45)
        f = LE.ask_cap(book(), None)
        check("A1a a buy over the ask -> the ask (3.45 on 3.40 / 3.42 -> 3.42, capped)", a == (3.42, True, 3.42), f"{a}")
        check("A1b at / under the ask unchanged (3.41 and 3.42 stay)", b == (3.41, False, 3.42)
              and c == (3.42, False, 3.42), f"{b} {c}")
        check("A1c unusable / None unchanged", e == (3.45, False, None) and f == (None, False, None), f"{e} {f}")
        check("A1d ASK_CAP_STRATEGIES == ('PARK',); r218's mark_cap and MARK_CAP_STRATEGIES are gone",
              getattr(LE, "ASK_CAP_STRATEGIES", None) == ("PARK",) and not hasattr(LE, "mark_cap")
              and not hasattr(LE, "MARK_CAP_STRATEGIES"))

    def a2():
        now = PARK_ET.timestamp()
        bk = book(sym=".QQQ261231P661", bid=1.65, ask=1.67, q_rx=now - 0.1, known=now - 0.05, delta=-0.50, gamma=0.0,
                  u=661.00, u_rx=now, u_at_q=661.03, v=0.0)
        lim, why, cls = LE.lead_limit(bk, now, "QQQ")
        cap = LE.ask_cap(bk, lim)
        check("A2a 12-31 QQQ 661P: lead_limit prices 1.72 on 1.65 / 1.67 (r185 TIGHT, arrival ask 1.685, ceiling 1.92 - "
              "the shared path is NOT bounded by the ask)",
              lim == 1.72 and cls == "POST" and "TIGHT" in why and "ceiling 1.92" in why and "arrival ask 1.685" in why,
              f"{lim} {cls} {why}")
        check("A2b ... and the PARK post is min(led, ask) = 1.67 (r218 posted the mark 1.66)",
              cap == (1.67, True, 1.67), f"{cap}")

    def a3():
        setup()
        b = B()
        r = first(b, [(0, 3.40, 3.42)], sig(3.40, 3.42))
        led = LE.lead_limit(book(bid=3.40, ask=3.42), CLOCK.time(), "SOFI")[0]
        line = " ".join(x for x in LINES if "BUY 1 order" in x)
        check("A3 LIVE PARK on 3.40 / 3.42: ONE LIMIT at the ask 3.42 (led over it; never the mark 3.41), "
              "'PARK ASK CAP 3.42'", r == (None, "", 0) and H.posts(b) == [3.42] and b.types == ["Limit"]
              and led > 3.42 and "PARK ASK CAP 3.42" in line and "MARK CAP" not in line, f"{H.posts(b)} {led} {line[-200:]}")

    def a4():
        setup()
        b = B()
        first(b, [(0, 3.40, 3.42)], sig(3.40, 3.42), paper=True)
        pr = [round(x.limit, 4) for x in EE._RESTING.values()]
        check("A4 PAPER PARK posts the same ONE price 3.42", pr == [3.42], f"{pr}")

    def a5():
        setup(H.ENTRY_ET)                                       # 09:49:33: inside Runaway's window (the cancel is RAN)
        b = B()
        s = sig(3.40, 3.42, "RunawayContinuation")              # it even carries a late deadline: still no fallback
        first(b, [(0, 3.40, 3.42), (10.0, 3.80, 3.82)], s)      # the led 3.52 is outrun: RAN (> 3.52 x 1.05)
        want = LE.lead_limit(book(bid=3.40, ask=3.42), 0.0, "SOFI")[0]
        line = " ".join(x for x in LINES if "BUY 1 order" in x)
        p0 = list(H.posts(b))
        ask_again(b, s)
        ask_again(b, s)
        check("A5a Runaway unchanged: lead_limit's price exactly (over the ask), no ASK CAP / MARK CAP text",
              p0 == [want] and want > 3.42 and "CAP" not in line, f"{p0} want {want} {line[-200:]}")
        check("A5b a Runaway RAN cancel posts no fallback: one order, no FALLBACK line, the fire spent",
              H.posts(b) == [want] and b.n["delete"] == 1 and "FALLBACK" not in text()
              and "ONE_SHOT_GONE_RAN" in text() and "ONE_SHOT_GONE_WINDOW" not in text() and EE._SPENT
              and "RunawayContinuation" in list(EE._SPENT)[0], f"{H.posts(b)} {b.n} {list(EE._SPENT)}")
        check("A5c FALLBACK_STRATEGIES == ('PARK',) and FALLBACK_ON == ('RAN', 'TIMEOUT')",
              getattr(EE, "FALLBACK_STRATEGIES", None) == ("PARK",)
              and getattr(EE, "FALLBACK_ON", None) == ("RAN", "TIMEOUT"))

    def a6m():                                                  # the fallback's price is the fresh ask, not the mark
        setup()
        b = B()
        s = sig(3.40, 3.42)
        first(b, [(0, 3.40, 3.42), (10.0, 3.56, 3.66)], s)      # a wide fresh quote: mark 3.61, ask 3.66
        ask_again(b, s)
        check("A6e on a wide fresh quote (3.56 / 3.66) the fallback bids the ASK 3.66, not the mark 3.61",
              H.posts(b) == [3.42, 3.66], f"{H.posts(b)}")

    def a6_a7():
        setup()
        b = B()
        s = sig(3.40, 3.42)
        first(b, RUN + [(25.0, 3.90, 3.92)], s)
        ask_again(b, s)                                         # t 15: 3.60 / 3.62 -> RAN, cancel, the fallback
        p1, n1 = list(H.posts(b)), dict(b.n)
        t = text()
        check("A6a after the RAN miss and a CONFIRMED cancel: ONE fallback at the fresh ask 3.62 (2 orders: 3.42, 3.62)",
              p1 == [3.42, 3.62] and n1["delete"] == 1 and b.order("O1").status.value == "Cancelled", f"{p1} {n1}")
        check("A6b never two working orders: 0 working at each place_order", b.working_at_place == [0, 0],
              f"{b.working_at_place}")
        i1, i2 = t.find("FIRST led @ 3.42 missed (ONE_SHOT_GONE_RAN"), t.find("cancel confirmed unfilled")
        i3 = t.find("FALLBACK @ the fresh ask 3.62 on 3.60 / 3.62 (quote age")
        check("A6c the log: FIRST led @ 3.42 missed -> cancel confirmed unfilled -> FALLBACK @ the fresh ask 3.62 "
              "(quote age ...)", 0 <= i1 < i2 < i3, f"{i1} {i2} {i3} {t[-600:]}")
        rs = list(EE._RESTING.values())
        check("A6d the fallback rests as THE fire's one order (fallback True, limit 3.62), nothing spent yet",
              len(rs) == 1 and rs[0].fallback and rs[0].limit == 3.62 and not EE._SPENT, f"{rs} {EE._SPENT}")
        ask_again(b, s)                                         # t 30: 3.90 / 3.92 -> the fallback RAN too
        ask_again(b, s)
        why = list(EE._SPENT.values())[0]["why"] if EE._SPENT else ""
        check("A7 no third order: the fallback misses (RAN) -> cancelled, SPENT 'FALLBACK missed', further asks post "
              "nothing", H.posts(b) == [3.42, 3.62] and b.n["delete"] == 2 and "FALLBACK missed" in why
              and not EE._RESTING and b.working_at_place == [0, 0], f"{H.posts(b)} {b.n} {why}")

    def a8():
        setup()
        b = B()
        b.race = "fill"
        s = sig(3.40, 3.42)
        first(b, RUN, s)
        out = ask_again(b, s)
        check("A8a the first order fills in its cancel race -> booked at 3.42, no fallback",
              out is not None and out[0] == 3.42 and H.posts(b) == [3.42] and b.position(H.OCC) == 1
              and "FALLBACK" not in text(), f"{out} {H.posts(b)} {b.positions()}")
        setup()
        b = B()
        b.cancel_mode = "pending"
        s = sig(3.40, 3.42)
        first(b, RUN, s)
        ask_again(b, s)
        ask_again(b, s)
        check("A8b a cancel left working (Cancel Requested) -> no fallback (never two working orders)",
              H.posts(b) == [3.42] and "FALLBACK @" not in text(), f"{H.posts(b)}")

    def a9():
        setup()
        b = B()
        s = sig(3.40, 3.42)
        first(b, [(0, 3.40, 3.42)], s, contracts=3)
        b.fill("O1", 3.42, qty=1)
        out = ask_again(b, s, contracts=3)
        check("A9 a partial (1 of 3): the 1 is booked, nothing else posts (no fallback beyond the remainder)",
              out is not None and int(out[2]) == 1 and H.posts(b) == [3.42] and "FALLBACK @" not in text(),
              f"{out} {H.posts(b)}")

    def a10():
        setup()
        b = B()
        s = sig(3.40, 3.42)
        first(b, RUN, s)
        lb, rq = EE._lead_book, LE.rest_quote
        EE._lead_book = lambda c, strategy="": (None, "quote 4.0 s old (the stale-quote guard)")
        LE.rest_quote = lambda occ, timeout_s=None: (None, "no open session")
        try:
            ask_again(b, s)
        finally:
            EE._lead_book, LE.rest_quote = lb, rq
        why = list(EE._SPENT.values())[0]["why"] if EE._SPENT else ""
        check("A10a a stale stream and no REST snapshot -> no fallback, the fire SPENT naming it",
              H.posts(b) == [3.42] and "FALLBACK not posted: no fresh quote" in why, f"{H.posts(b)} {why}")
        setup()
        b = B()
        s = sig(3.40, 3.42)
        first(b, RUN, s)
        EE._lead_book = lambda c, strategy="": (None, "quote 4.0 s old (the stale-quote guard)")
        LE.rest_quote = lambda occ, timeout_s=None: ((3.60, 3.63), 0.05)
        try:
            ask_again(b, s)
        finally:
            EE._lead_book, LE.rest_quote = lb, rq
        check("A10b the stream stale, one REST snapshot 3.60 / 3.63 -> the fallback at ITS ask 3.63",
              H.posts(b) == [3.42, 3.63] and "REST snapshot" in text(), f"{H.posts(b)}")

    def a11():
        setup()
        b = B()
        s = sig(3.40, 3.42, late=5.0)                           # the window ends 5 s after the post; the miss is at 15 s
        first(b, RUN, s)
        ask_again(b, s)
        why = list(EE._SPENT.values())[0]["why"] if EE._SPENT else ""
        check("A11a past the CONT late window at the miss -> no fallback, SPENT", H.posts(b) == [3.42]
              and "late window" in why, f"{H.posts(b)} {why}")
        setup()
        b = B()
        s = sig(3.40, 3.42, late=None)
        first(b, RUN, s)
        ask_again(b, s)
        check("A11b no late-window deadline on the fire -> no fallback", H.posts(b) == [3.42], f"{H.posts(b)}")

    class Tape(H.Market):
        """H.Market that also stores each NEW quote in quote_series (the paper fill's tape), as the candle feed does."""
        def step(self, t):
            q, prev = self.quote(t), self.cur
            super().step(t)
            if q is not None and q != prev:
                c = H._feed()
                c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT "
                          "NULL, bid_price REAL, ask_price REAL, PRIMARY KEY (streamer_symbol, ts_epoch))")
                c.execute("INSERT OR IGNORE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                          "VALUES (?,?,?,?)", (H.STREAM, CLOCK.time(), q[0], q[1]))
                c.commit()
                c.close()

    def a12():
        setup()
        b = B()
        s = sig(3.40, 3.42)
        with H.bind(b, EE):
            CLOCK.market = Tape(b, RUN + [(20.0, 3.58, 3.61)])
            EE.EntryEngine(paper_trading=True)._place_single_leg(s, 1)
        ask_again(b, s, paper=True)                             # t 15: RAN -> paper cancel race -> the paper fallback
        rs = list(EE._RESTING.values())
        ok1 = len(rs) == 1 and rs[0].fallback and rs[0].limit == 3.62 and not rs[0].live
        out = ask_again(b, s, paper=True)                       # t 30: 3.58 / 3.61 stored -> the fallback fills
        check("A12a PAPER: the first misses RAN, ONE paper fallback rests at the fresh ask 3.62", ok1,
              f"{[(x.limit, x.fallback) for x in rs]} {text()[-400:]}")
        check("A12b ... and it fills when a later quote's ask reaches it (paper strict fill), no broker order",
              out is not None and out[0] is not None and float(out[0]) <= 3.62 and b.n["place"] == 0,
              f"{out} {b.n}")

    def a14():
        src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
        body = src[src.index("def _oneshot_entry("):src.index("def resting_block(")]
        i_none = body.find('logger.info("[oneshot] %s BUY not posted - %s", occ, lwhy)')
        i_cap = body.find("if pid[0] in _LE.ASK_CAP_STRATEGIES:")
        i_post = body.find("key = _lr.intent_key(")
        canc = src[src.index("def _cancel("):src.index("_TEND_LOCK = threading.Lock()")]
        check("A14a ask_cap applied for ASK_CAP_STRATEGIES after the None refusal, before the post; no mark_cap call",
              0 < i_none < i_cap < i_post and "_LE.ask_cap(book, limit)" in body and "mark_cap" not in body,
              f"{i_none} {i_cap} {i_post}")
        check("A14b the fallback gate needs a confirmed cancel, PARK, RAN / TIMEOUT, not already the fallback",
              "not (r.live and fill.working_order_id)" in canc and "str(r.pid[0]) in FALLBACK_STRATEGIES" in canc
              and 'not getattr(r, "fallback", False)' in canc)
        le = open(os.path.join(ROOT, "execution", "lead_entry.py")).read()
        ce = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
        check("A14c no env / config / configure.sh key",
              not re.search(r"(os\.environ|getenv)[^\n]*(ASK_CAP|FALLBACK)", le + src) and "ASK_CAP" not in ce
              and "FALLBACK_" not in ce)

    for fn in (a1, a2, a3, a4, a5, a6_a7, a6m, a8, a9, a10, a11, a12, a14):
        try:
            fn()
        except Exception as exc:                                # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(f"{fn.__name__.upper().split('_')[0]} raised {type(exc).__name__}: {exc}", False)
    return 0


def main():
    print("check_park_ask_cap")
    harness_main()
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--spent"], capture_output=True, text=True,
                       timeout=600, env=dict({k: v for k, v in os.environ.items() if not k.startswith("OT_")
                                              or k in ("OT_SWEEP_NESTED",)}, OT_INSTRUMENT="QQQ"))
    out = r.stdout
    print(out.rstrip())
    for ln in out.splitlines():
        if ln.strip().startswith("FAIL"):
            FAILED.append(ln.strip().split()[1])
    if r.returncode != 0 and not any(ln.strip().startswith("FAIL") for ln in out.splitlines()):
        check("A13 the spent-latch child ran", False, (r.stderr or "")[-600:])
    if "A13a" not in out:
        check("A13 the spent-latch child printed its checks", False, (r.stderr or "")[-600:])
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — PARK posts min(led, live ask), ONE fallback at the fresh ask after a confirmed-unfilled miss, a spent "
          "fire goes quiet; Runaway unchanged")
    return 0


if __name__ == "__main__":
    if "--spent" in sys.argv:
        sys.exit(child_spent())
    sys.exit(main())
