#!/usr/bin/env python3
"""
tests/check_paper_strict.py  v5.12
v5.12 2027-01-01  OTV5 r248 (EOD.4) — P4a RE-PINS ONE live-close digest: _post_mark (its hand-built-record escape no longer
      serves a mark-priced close of an unstamped record that names its option_symbol and carries a mark: nothing posts
      this pass, _exit_quote_stale "unpriced pass: no quote stamp"; the 15:55 cross still crosses; tests/check_eod_chain_pass
      G3 / G6). The other 28 digests are untouched; every assertion is unchanged.
v5.11  2026-12-29  OTV5 r242 (TICK.4) — P4a RE-PINS ONE digest: execution/tick_size.py (the no-venue-rule fallback prices
      config.PENNY_ALL at 0.01 at any premium; a failed venue-rule fetch is retried after FETCH_RETRY_S instead of never).
      The other 28 digests are untouched; every assertion is unchanged (tests/check_tick_penny_all K1-K7).
v5.10  2026-12-29  OTV5 r239 (PAGE.3) — P4a RE-PINS ONE live-close digest: _confirm_and_book_live_exit_pass (the poll loop
      keeps a HARD CAP refusal's page head, NEW _cap_note, and sends the close-cap page with the cancel's outcome; text
      only, every order, cancel, read and booking unchanged). The other 28 digests are untouched; every assertion is
      unchanged (tests/check_cap_page_outcome P1-P6 prove the new text).
v5.9  2026-12-23  OTV5 r216b (LEAD.6) — P4a RE-PINS THREE live-close digests: _exit_limit (an index stop-class close posts
      lead_matrix.stop_limit through NEW _stop_close_px), _close_single_leg (its tick snap does not clamp an index stop to
      the bid: NEW _snap_bid) and _confirm_and_book_live_exit_pass (the poll loop's re-read is NEW _close_px_now). Every
      assertion unchanged; tests/check_index_stop IS1-IS10 prove the new behaviour.
v5.8  2026-12-23  OTV5 r216 (LEAD.5) — P4a RE-PINS TWO live-close digests for r216's named changes:
      ExitEngine._exit_limit (a mark-priced single-leg close posts lead_matrix's led price through NEW _led_close_px when
      the leg's fresh read can move the map; else the r178 mark price, unchanged) and
      ExitEngine._confirm_and_book_live_exit_pass (a LED close rests min_life_s, polls lead_matrix.POLL_S and is replaced
      only when its led price moves to another row). The other 27 digests are untouched; every assertion is unchanged
      (tests/check_lead_exit LX1-LX9 prove the new behaviour).
v5.7  2026-12-21  OTV5 r214 (EXIT.21) — P4a RE-PINS THREE live-close digests for r214's named changes:
      ExitEngine._confirm_and_book_live_exit_pass (the replace at a mark order's deadline, the hard cap before a fresh
      close, the replaced-order harvest / follow), _mark_close_loop (ctl: the tick's order count and ceiling asked by the
      pass) and _place (the replace branch). The other 26 digests are untouched. live_close() seeds the broker's position
      (r214's cap reads it; the fixture's broker held nothing); P4b runs through check_mark_rapid v5.5's close_passes,
      which seeds it too. Every assertion is unchanged.
v5.6  2026-12-21  OTV5 r211 (ENTRY.13) — P4a RE-PINS execution/order_confirm.py: confirm_order_fill takes an optional
      poll_s (the caller's read spacing for that call; None = config LIVE_FILL_POLL_SECONDS, every existing caller), passed
      as SHOT_CANCEL_POLL_S 0.25 s by entry_engine for a Runaway rapid shot's cancel only (tests/check_shot_pace SP4).
      Every other price, order, cancel, deadline and return is unchanged; the other 28 digests are untouched.
v5.5  2026-12-16  OTV5 r203 (PAPER.4) — RE-POINTED TO THE LIQUID-CHAIN MODEL, NONE DROPPED (paper_fill v5.3: a paper close
      fills no later than its 3rd post, at that post's price; the operator 2026-12-16). P2a: on the static 1.00 / 1.20
      book posts 1 and 2 at 1.10 stay unfilled (filled = 0) and post 3 fills at 1.10 ("liquid-chain"); was: never
      confirmed. P5d: paper posts live's prices order for order up to its fill, and fills as live wherever live fills
      within two posts; where live is still unfilled at its 3rd post, paper fills that post at its own price or better
      (was: misses as live). Entries (P1, P3, P5c) are unchanged.
v5.4  2026-12-12  OTV5 r192 (REC.3; record only) — P4a RE-PINS EntryEngine._suspect_booking (its closure hands the
      guard's fill ids to _book_fill) and execution/order_guard.py (_book_order puts the order's fill ids on the
      booking). Every price, order, poll, cancel and return is unchanged (tests/check_record_fills.py F6).
v5.3  2026-12-12  OTV5 r191 (PRE.7; record only) — P4a RE-PINS four live-path digests for r191's record-only hooks (the
      prepared-plan record's entry_rung / entry_fill): EntryEngine._place_single_leg (the walk id / quote record before
      each post, the fate after it; a ladder plan's live walk since r184), EntryEngine._walk_done (the record's walk ends with the ladder's),
      execution/order_confirm.py (EntryFill.rec: cancel times and fills from the polls already made) and
      execution/order_guard.py (the guard's late booking hands its fills to the record). Every price, order, poll,
      cancel and return is unchanged (tests/check_preempt_record.py R6, R10); nothing else re-pinned.
v5.2  2026-12-10  OTV5 r186 (PAPER.2) — P9b: the ladder close (a SELL posted 1.15, touched by a 1.20 bid) is booked at
      max(posted, the triggering bid) = 1.20 (paper_fill v5.2: a marketable order fills at the touch), not at 1.15; the
      paper_orders row keeps posted = 1.15 and fill_bid = 1.20.
v5.1  2026-12-10  OTV5 r184 (LEAD.1) — P1 drives paper_fill.rest directly (a mark plan's entry is one led resting order
      now) and adds P1c (REC-20261208-6: SPX 12-08 09:51:04, the priced-on quote never fills its own order) and P1d (the
      same for a sale); P3c / P5c / P6a / P9a read the ONE resting entry (filled on a post-time quote, booked by
      tend_resting); P4a re-pins _place_single_leg and mark_order.py (named r184 changes); P4b: the live entry posts once.
v5.0  2026-12-04  OTV5 r181 (PAPER.1) — new. PAPER FILLS ONLY WHEN THE MARKET REACHES THE POSTED PRICE (REC-20261204-4,
      approved 2026-12-04: "the paper engine fills only when the opposite quote reaches the posted price ... so paper
      misses where live misses").
DRIVEN THROUGH THE REAL PATHS: the paper EntryEngine._place_single_leg (-> _paper_fill_single) and the paper
ExitEngine.place_exit_order (-> _paper_close_strict), and for the parity sections the LIVE ones against
tests/broker_harness.MisbehavingBroker. The harness and fake clock are tests/check_mark_rapid's (one clock serves
time.monotonic / time.time / sleep; it moves only when the code sleeps, each sleep steps a scripted book that writes
chain_marks AND a quote_series event, as the candle feed does). The live broker's market fills a working order with
execution/paper_fill.strict_fills itself, so paper and live are judged by one fill rule. SOFI, venue rule 0.01.
  P1  a paper BUY posted below the ask does NOT fill until the ask comes down to it: Runaway 3.40 / 3.50 posts 3.45
      and stays unfilled on a static book (None, every paper_orders row filled = 0, never booked at once); when the ask
      reaches 3.45 the resting 3.45 fills at 3.45, no earlier than the quote that reached it
  P2  a paper SELL posted above the bid likewise: a Runaway close on 1.00 / 1.20 posts 1.10 and is NOT confirmed on a
      static book (the position stays open); when the bid reaches 1.10 it fills at 1.10
  P3  THE SOFI 2026-12-04 SEQUENCE on paper: under the ladder (PRICING = "ladder") the entry BUY on 0.06 / 0.07 posts the
      0.06 opener and MISSES it (as live did), exactly as the live walk on the same tape; under MARK.2 it posts 0.07
      and fills at once; the 0.07 / 0.08 close posts 0.07 and fills
  P4  live code paths untouched: the live entry walk, the live close (pass, loop, submit, single-leg post, _post_mark,
      _exit_limit, LIVE.6, the 90 s watch, place_exit_order's LIVE tail) and order_confirm / mark_order / order_guard /
      buying_power / ladder_registry / entry_ladder / tick_size are byte-identical to r179 (source digests); a live
      entry and a live close run with paper_fill made to raise and never reach it; a paper entry and close make ZERO
      broker calls
  P5  paper and live share the fill decision: over scripted tapes (static, falling ask, rising bid, one-tick SOFI, a
      moving mark) paper and live post the same prices and fill / miss the same orders at the same price; the live
      harness market fills through paper_fill.strict_fills; strict_fills unit cases (buy ask <= P, sell bid >= P,
      zero bid never sells, side required)
  P6  the record: one paper_orders row per paper order (kind, strategy, contract, posted, bid / ask at post, quote why,
      filled, seconds_to_fill, fill quote, deadline, n, PAPER- id; exits carry the trade id and reason);
      s3_push ships it (stage "paper_orders", datatype paper_order); partial fills are not modelled (a fill is the
      whole order, the module says so)
  P7  a stale quote posts nothing on paper, as live: a 10 s old row on a silent store -> no paper order, no row
  P9  the feed's flush lag does not hide a fill: a brief touch stored 1.5 s late still fills the order it reached
      (the order re-posted meanwhile never existed - live filled the first in its cancel race); the last order of a
      pass is settled before the pass returns
  P8  unchanged paper rules: the 15:55 hard_close cross books at once (EOD.1); before it the close is held; a ladder
      plan's paper stop steps to the bid after LIVE_STOP_AT_BID_AFTER misses (LIVE.6's touch step) without a page
Red on r179 (f15ed5e): P0 P1a-c P2a P3a-c P4b P5a P5c P5d P6a-c P7 P8b P9a-b (paper books every order at once at its own
price; no paper_fill, no paper_orders). Green there by construction: P2b P3d (a marketable sale fills either way), P4a
(the digests are r179's), P5b (this file's text), P8a (EOD unchanged). No broker is reached.
Run:  python3 tests/check_paper_strict.py   (needs the venv's tastytrade)
"""
import ast
import datetime as _dt
import hashlib
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TD = tempfile.mkdtemp(prefix="check_paper_strict.")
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
EE, XE, RP, PP, config, TL = H.EE, H.XE, H.RP, H.PP, H.config, H.TL
try:
    from execution import paper_fill as PF                      # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    PF = None
    check("P0 execution/paper_fill imports", False, f"{type(exc).__name__}: {exc}")

STREAM = H.STREAM


# ── the tape: chain_marks (H.set_quote) + a quote_series event per step, as the candle feed writes both ──────────
def _qs_table():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, "
              "event_time REAL, sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, "
              "ask_time REAL, ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    return c


class Tape(H.Market):
    """H.Market whose live fills use paper_fill.strict_fills (one rule for both) and which stores every quote it
    shows in quote_series too."""

    def step(self, t):
        q = self.quote(t)
        if q is not None and (self.refresh or q != self.cur):
            H.set_quote(STREAM, *q)
            c = _qs_table()
            c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                      "VALUES (?,?,?,?)", (STREAM, H.CLOCK.time(), q[0], q[1]))
            c.commit()
            c.close()
            self.cur = q
        if self.touch is None or q is None:
            return
        for oid in self.b.working():
            o = self.b.order(oid)
            if o.price is None:
                continue
            lim = abs(float(o.price))
            if _fills(self.touch, lim, q[0], q[1]):
                self.b.fill(oid, lim)


def _fills(side, lim, bid, ask):
    if PF is not None:
        return PF.strict_fills(side, lim, bid, ask)
    return (side == "buy" and ask <= lim + 1e-9) or (side == "sell" and bid >= lim - 1e-9)


def setup(start=H.ENTRY_ET):
    H._setup(start)
    H.CLOCK.market = None
    c = _qs_table()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()


def rows_since(mark):
    try:
        c = sqlite3.connect(os.environ["OT_TRADES_DB"])
        c.row_factory = sqlite3.Row
        r = [dict(x) for x in c.execute("SELECT * FROM paper_orders WHERE id > ? ORDER BY id", (mark,))]
        c.close()
        return r
    except sqlite3.Error:
        return []


def last_id():
    try:
        c = sqlite3.connect(os.environ["OT_TRADES_DB"])
        r = c.execute("SELECT COALESCE(MAX(id), 0) FROM paper_orders").fetchone()[0]
        c.close()
        return int(r)
    except sqlite3.Error:
        return 0


def paper_enter(path, strategy="RunawayContinuation", broker=None):
    b = broker or H.CountingBroker()
    with H.bind(b, EE):
        H.CLOCK.market = Tape(b, path, touch=None)
        q = path[0]
        return EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(q[1], q[2]), strategy), 1)


def live_enter(path, strategy="RunawayContinuation"):
    b = H.CountingBroker()
    with H.bind(b, EE):
        H.CLOCK.market = Tape(b, path, touch="buy")
        q = path[0]
        r = EE.EntryEngine(paper_trading=False)._place_single_leg(H.signal(H.contract(q[1], q[2]), strategy), 1)
    return r, b


def paper_close(rec, reason, path, passes=1, broker=None):
    b = broker or H.CountingBroker()
    x = XE.ExitEngine(paper_trading=True)
    x._alert_live_exit_once = lambda tid, kind, msg: H.PAGES.append((kind, msg))
    res = []
    with H.bind(b, XE):
        H.CLOCK.market = Tape(b, path, touch=None)
        for _ in range(passes):
            m = H.CLOCK.market.quote(H.CLOCK.t)
            r = x.place_exit_order(rec, reason, round((m[0] + m[1]) / 2, 4))
            res.append(r)
            if getattr(r, "confirmed", False):
                break
            H.CLOCK.sleep(15.0 - (H.CLOCK.t % 15.0) if H.CLOCK.t % 15.0 else 0.001)
    return res


def live_close(rec, reason, path, passes=1):
    b = H.CountingBroker()
    b.hold(str(rec.get("option_symbol") or H.OCC), int(rec.get("contracts") or 1), 0.10)   # r214: the cap reads it
    x = H.live_exit()
    res = []
    with H.bind(b, XE):
        H.CLOCK.market = Tape(b, path, touch="sell")
        for _ in range(passes):
            m = H.CLOCK.market.quote(H.CLOCK.t)
            r = x.place_exit_order(rec, reason, round((m[0] + m[1]) / 2, 4))
            res.append(r)
            if getattr(r, "confirmed", False):
                break
            H.CLOCK.sleep(15.0 - (H.CLOCK.t % 15.0) if H.CLOCK.t % 15.0 else 0.001)
    return res, b


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


# ── P1 ── (r184: driven through paper_fill.rest itself - a mark plan's entry is now ONE led resting order)
class _Tick:
    """A tape for paper_fill.rest: quote_series events (arrival t, bid, ask) stored as the clock passes them."""
    def __init__(self, path):
        self.path, self.done = sorted(path), set()
        self.step(H.CLOCK.t)

    def step(self, t):
        for k, (t0, b, a) in enumerate(self.path):
            if k not in self.done and t >= t0 - 1e-9:
                c = _qs_table()
                c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                          "VALUES (?,?,?,?)", (STREAM, H.CLOCK.base + t0, b, a))
                c.commit()
                c.close()
                self.done.add(k)


def _rest(side, posted, path, q_at_post, deadline=2.0):
    H.CLOCK.market = _Tick(path)
    out = PF.rest(side, posted, q_at_post, deadline, streamer_symbol=STREAM, clock=H.CLOCK)
    if not out.filled and out.window is not None:
        out = PF.settle(out.window, H.CLOCK, wait=True) or out
    return out


def p1():
    setup()
    o = _rest("buy", 3.45, [(-1.0, 3.40, 3.50), (0.5, 3.40, 3.50), (1.5, 3.40, 3.50)], (3.40, 3.50))
    check("P1a a paper BUY at 3.45 on a static 3.40 / 3.50 book does NOT fill", not o.filled, f"{o}")
    setup()
    o = _rest("buy", 3.45, [(-1.0, 3.40, 3.50), (1.2, 3.40, 3.45)], (3.40, 3.50))
    check("P1b the ask coming down to 3.45 at +1.2 s fills it at 3.45, 1.2 s after the post",
          o.filled and abs(o.seconds - 1.2) < 1e-6 and o.fill_ask == 3.45, f"{o}")
    setup()
    o = _rest("buy", 10.60, [(-1.8, 10.50, 10.60), (-0.55, 10.60, 10.80), (2.4, 10.50, 10.60)], (10.50, 10.60))
    check("P1c REC-20261208-6, SPX 12-08 09:51:04: a buy 10.60 priced on the 1.8 s old 10.50 / 10.60 does NOT fill on that "
          "quote (the stream showed 10.60 / 10.80 at -0.55 s; nothing <= 10.60 until +2.4 s, after its 2 s rest)",
          not o.filled, f"{o}")
    setup()
    o = _rest("sell", 1.00, [(-0.5, 1.00, 1.20)], (1.00, 1.20))
    check("P1d (exits too) a sale at the bid does not fill on the quote it was priced on - only on one received after",
          not o.filled, f"{o}")


# ── P2 ───────────────────────────────────────────────────────────────────────
def p2():
    setup(H.EXIT_ET)
    m0 = last_id()
    rec = H.record()
    res = paper_close(rec, "runaway_fizzle: x", [(0, 1.00, 1.20)])
    rows = rows_since(m0)
    check("P2a a paper SELL at 1.10 on a static 1.00 / 1.20 book: posts 1 and 2 are NOT filled (filled = 0); r203 "
          "(PAPER.4) post 3 fills at its posted 1.10 (liquid-chain model)",
          res and res[-1].confirmed and res[-1].fill_price == 1.10 and "liquid-chain" in str(res[-1].detail)
          and len(rows) == 3 and all(x["posted"] == 1.10 and x["kind"] == "exit" for x in rows)
          and [x["filled"] for x in rows] == [0, 0, 1],
          f"{[(r.confirmed, r.detail) for r in res]} rows {[(x['posted'], x['filled']) for x in rows]}")
    setup(H.EXIT_ET)
    rec = H.record()
    res = paper_close(rec, "runaway_fizzle: x", [(0, 1.00, 1.20), (6, 1.10, 1.20)])
    check("P2b the bid reaching 1.10 fills the paper sale at 1.10",
          res and res[-1].confirmed and res[-1].fill_price == 1.10, f"{[(r.confirmed, r.fill_price) for r in res]}")


# ── P3 ───────────────────────────────────────────────────────────────────────
def p3():
    setup()
    RP.PRICING = "ladder"
    m0 = last_id()
    pr = paper_enter([(0, 0.06, 0.07)])
    prow = rows_since(m0)
    setup()
    RP.PRICING = "ladder"
    lr, lb = live_enter([(0, 0.06, 0.07)])
    lposts = H.posts(lb)
    check("P3a SOFI 12-04 09:49:33 under the ladder: the paper BUY posts the 0.06 opener and MISSES it, as live did on "
          "the same tape",
          prow[:1] and prow[0]["posted"] == 0.06 and prow[0]["filled"] == 0 and lposts[:1] == [0.06],
          f"paper {[(x['posted'], x['filled']) for x in prow]} -> {pr}; live posts {lposts} -> {lr}")
    check("P3b ... and paper's walk equals live's: the same rung prices, the same fill (price, quantity)",
          [x["posted"] for x in prow] == lposts and (pr[0], pr[2]) == (lr[0], lr[2]),
          f"paper {[x['posted'] for x in prow]} {pr}; live {lposts} {lr}")
    setup()
    RP.PRICING = "mark"
    m0 = last_id()
    pr = paper_enter([(0, 0.06, 0.07)])
    prow = rows_since(m0)
    H.CLOCK.sleep(15.0)
    got = EE.EntryEngine(paper_trading=True).tend_resting()
    prow = rows_since(m0)
    check("P3c (r184) under the one-shot the same entry posts ONE order at 0.07 and fills on the first quote received "
          "after its post (booked on the next tick)",
          pr[0] is None and len(got) == 1 and len(prow) == 1 and prow[0]["posted"] == 0.07 and prow[0]["filled"] == 1,
          f"{pr} got {len(got)} {[(x['posted'], x['filled'], x['seconds_to_fill']) for x in prow]}")
    setup(H.EXIT_ET)
    res = paper_close(H.record(), "hard_stop_20% pnl=-30.0%", [(0, 0.07, 0.08)])
    check("P3d the 09:51:22 hard_stop close on 0.07 / 0.08 posts 0.07 and fills at 0.07",
          res and res[-1].confirmed and res[-1].fill_price == 0.07, f"{[(r.confirmed, r.fill_price) for r in res]}")


# ── P4 ───────────────────────────────────────────────────────────────────────
LIVE_DIGESTS = {   # r179 f15ed5e: sha256(source)[:16]. A deliberate later LIVE change re-pins here, named in its land.
    "EntryEngine._fresh_quote": "6dfffabbc2e59651",
    "EntryEngine._mark_quote": "9e71938277e4b48d",
    "EntryEngine._page_if_working": "40ccfbbf91fc28a9",
    "EntryEngine._place_single_leg": "ad0d3c66273c905e",    # r184 (LEAD.1) re-pin: a mark plan's entry -> _oneshot_entry; r191 (PRE.7): record only
    "EntryEngine._suspect_booking": "1889633ecec26eeb",   # r192 (REC.3): record only (the guard's fill ids)
    "EntryEngine._walk_done": "f7533575f3fc2230",   # r191 (PRE.7): record only
    "EntryEngine._walk_price": "bd4f6e3bece0b396",
    "EntryEngine._walk_refused": "2a45250e4165c703",
    "EntryEngine._walk_stop": "e2e4c907e8d50e73",
    "ExitEngine._close_single_leg": "ac26cd8f12c6ca9f",   # r216b (LEAD.6) the index stop's snap (was 662988b4507ec611)
    "ExitEngine._close_watch_begin": "22b056c8eea2ca5b",
    "ExitEngine._close_watch_end": "807a2ad179cf561c",
    "ExitEngine._confirm_and_book_live_exit": "683592aab82a2268",
    "ExitEngine._confirm_and_book_live_exit_pass": "2b8ed560e3132248",   # r239 (PAGE.3) the cap page's outcome (r216b c7aebfebf5612188, r216 19b9f1a61146f955, r214 afc3891eaeb64810)
    "ExitEngine._exit_limit": "0aad118bb1d3a90f",   # r216b (LEAD.6) the index stop (r216 a5e2b058118409c6, r214 1327533387211c81)
    "ExitEngine._mark_close_loop": "ade8d83a55875f1d",   # r214 (EXIT.21) ctl (was 055a772ffe3950ea)
    "ExitEngine._place": "d85b962ea8577f39",   # r214 (EXIT.21) replace branch (was 083fff7ad374d5f9)
    "ExitEngine._post_mark": "75ff63373d34221a",   # r248 (EOD.4) the unpriced-pass tripwire (was 2aa6378cf19ddabd)
    "ExitEngine._round_to_tick": "7c770a7b9dd717e1",
    "ExitEngine._stop_escalation": "ba92795047e35848",
    "ExitEngine._submit_live_close": "a0db5f30bcef481c",
    "ExitEngine.place_exit_order[LIVE tail]": "b493cce81666bcb8",
    "execution/buying_power.py": "dab95d6995e90f8a",
    "execution/entry_ladder.py": "4cdea9ea89e606d4",
    "execution/ladder_registry.py": "2ded5d4517b99793",
    "execution/mark_order.py": "6e81cc4cf8139fb7",           # r184 (LEAD.1) re-pin: stream_epoch = known_through
    "execution/order_confirm.py": "d5b73b1a1ee78956",   # r191 (PRE.7) record only; r211 (ENTRY.13) poll_s (was ac2f9389d6f80f24)
    "execution/order_guard.py": "b21a134e760dc671",   # r191 (PRE.7) + r192 (REC.3): record only
    "execution/tick_size.py": "85c22e4f26ca45d0",   # r242 (TICK.4) PENNY_ALL + the fetch retry (was 5a92b2650cc24b77)
}
_DIG_FUNCS = {
    "execution/entry_engine.py": ("EntryEngine", ["_place_single_leg", "_walk_stop", "_mark_quote", "_fresh_quote",
                                                  "_walk_price", "_walk_refused", "_walk_done", "_suspect_booking",
                                                  "_page_if_working"]),
    "execution/exit_engine.py": ("ExitEngine", ["_confirm_and_book_live_exit", "_mark_close_loop",
                                                "_confirm_and_book_live_exit_pass", "_submit_live_close",
                                                "_close_single_leg", "_post_mark", "_exit_limit", "_round_to_tick",
                                                "_stop_escalation", "_close_watch_begin", "_close_watch_end",
                                                "_place"]),
}
_DIG_FILES = ["execution/order_confirm.py", "execution/mark_order.py", "execution/order_guard.py",
              "execution/buying_power.py", "execution/ladder_registry.py", "execution/entry_ladder.py",
              "execution/tick_size.py"]


def live_digests(root=ROOT):
    def h(t):
        return hashlib.sha256(t.encode()).hexdigest()[:16]
    out = {}
    for f, (cls, names) in _DIG_FUNCS.items():
        src = open(os.path.join(root, f)).read()
        tree = ast.parse(src)
        c = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls][0]
        for n in c.body:
            if isinstance(n, ast.FunctionDef) and n.name in names:
                out[f"{cls}.{n.name}"] = h(ast.get_source_segment(src, n))
        if cls == "ExitEngine":
            fn = [n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == "place_exit_order"][0]
            seg = ast.get_source_segment(src, fn)
            out["ExitEngine.place_exit_order[LIVE tail]"] = h(seg[seg.index("# ── LIVE:"):])
    for f in _DIG_FILES:
        out[f] = h(open(os.path.join(root, f)).read())
    return out


def p4():
    got = live_digests()
    bad = {k: (v, got.get(k)) for k, v in LIVE_DIGESTS.items() if got.get(k) != v}
    check(f"P4a the live order paths are byte-identical to r179 ({len(LIVE_DIGESTS)} digests: the entry walk, the live "
          f"close, order_confirm, mark_order, order_guard, buying_power, ladder_registry, entry_ladder, tick_size)",
          not bad and len(LIVE_DIGESTS) == len(got), f"changed {bad}; pinned {len(LIVE_DIGESTS)} of {len(got)}")
    if PF is None:
        check("P4b live never reaches paper_fill", False, "no execution/paper_fill")
        return
    saved = (PF.rest, PF.record, PF.strict_fills)

    def boom(*a, **k):
        raise AssertionError("paper_fill reached from a LIVE path")
    PF.rest = PF.record = PF.strict_fills = boom
    try:
        setup()
        b = H.CountingBroker()
        r = H.enter(b, [(0, 3.40, 3.50), (2, 3.40, 3.45)], touch="buy")
        setup(H.EXIT_ET)
        b2 = H.CountingBroker()
        res = H.close_passes(b2, H.record(), "runaway_fizzle: x", 1, [(0, 1.00, 1.20), (2, 1.10, 1.20)], touch="sell",
                             via_place=True)
    finally:
        PF.rest, PF.record, PF.strict_fills = saved
    check("P4b a live entry (r184: one led order, resting) and a live close run with paper_fill raising and never reach "
          "it (entry posted once; close filled 1.10)",
          len(b.placed_prices) == 1 and res and res[-1].confirmed and res[-1].fill_price == 1.10,
          f"entry {r} posts {b.placed_prices} close {res}")
    setup()
    b = H.CountingBroker()
    paper_enter([(0, 3.40, 3.50), (6, 3.40, 3.45)], broker=b)
    setup(H.EXIT_ET)
    b2 = H.CountingBroker()
    paper_close(H.record(), "runaway_fizzle: x", [(0, 1.00, 1.20), (6, 1.10, 1.20)], broker=b2)
    check("P4c a paper entry and a paper close make ZERO broker calls", b.calls() == 0 and b2.calls() == 0,
          f"entry {b.n} close {b2.n}")
    check("P4d paper_fill.INSTANT (the pre-r181 instant fill, kept for checks that pin it) is False on a box: no config, "
          "env or configure.sh key names it",
          PF.INSTANT is False and not any("INSTANT" in open(os.path.join(ROOT, f)).read()
                                          for f in ("config.py", "configure.sh") if os.path.exists(os.path.join(ROOT, f))),
          f"INSTANT={PF.INSTANT}")


# ── P5 ───────────────────────────────────────────────────────────────────────
def p5():
    if PF is not None:
        u = [PF.strict_fills("buy", 0.07, 0.06, 0.07), not PF.strict_fills("buy", 0.06, 0.06, 0.07),
             PF.strict_fills("sell", 0.07, 0.07, 0.08), not PF.strict_fills("sell", 0.08, 0.07, 0.08),
             not PF.strict_fills("sell", 0.01, 0.0, 0.05), not PF.strict_fills("buy", 0.05, 0.0, 0.0)]
        try:
            PF.strict_fills("", 1.0, 1.0, 1.1)
            u.append(False)
        except ValueError:
            u.append(True)
        check("P5a strict_fills: a buy fills when ask <= P, a sale when bid >= P; a zero bid never sells; no ask never "
              "buys; side required", all(u), f"{u}")
    else:
        check("P5a strict_fills", False, "no execution/paper_fill")
    src = open(os.path.join(ROOT, "tests", "check_paper_strict.py")).read()
    check("P5b the live harness market fills through paper_fill.strict_fills (one rule for paper and live)",
          "return PF.strict_fills(side, lim, bid, ask)" in src and "_fills(self.touch, lim, q[0], q[1])" in src)
    tapes_in = {"static wide": [(0, 3.40, 3.50)], "falling ask": [(0, 3.40, 3.50), (6, 3.40, 3.45)],
                "one-tick SOFI": [(0, 0.06, 0.07)], "running away": [(0, 3.40, 3.50), (4, 3.50, 3.60), (8, 3.60, 3.70)],
                "comes in late": [(0, 1.00, 1.10), (10, 1.00, 1.05)]}
    bad = []
    for name, tape in tapes_in.items():
        setup()
        m0 = last_id()
        pr = paper_enter(tape)
        pp = [x["posted"] for x in rows_since(m0)] or [round(x.limit, 4) for x in EE._RESTING.values() if x.rk[0] == "P"]
        setup()
        lr, lb = live_enter(tape)
        lp = H.posts(lb)
        if pp != lp or len(lp) != 1:
            bad.append((name, pp, pr[:1] + pr[2:], lp, lr[:1] + lr[2:]))
    check("P5c entries (r184): on every tape paper and live post the SAME ONE led price (static, falling ask, one-tick, "
          "running away, late)", not bad, f"{bad}")
    tapes_out = {"static wide": [(0, 1.00, 1.20)], "rising bid": [(0, 1.00, 1.20), (6, 1.10, 1.20)],
                 "one-tick": [(0, 0.07, 0.08)], "falling": [(0, 0.30, 0.32), (4, 0.27, 0.29), (8, 0.24, 0.26)]}
    bad = []
    for name, tape in tapes_out.items():
        setup(H.EXIT_ET)
        m0 = last_id()
        pres = paper_close(H.record(), "runaway_fizzle: x", tape)
        pp = [x["posted"] for x in rows_since(m0)]
        setup(H.EXIT_ET)
        lres, lb = live_close(H.record(), "runaway_fizzle: x", tape)
        lp = H.posts(lb)
        pf = (pres[-1].confirmed, pres[-1].fill_price)
        lf = (lres[-1].confirmed, lres[-1].fill_price)
        live_early = lf[0] and len(lp) <= 2                     # live filled at its 1st or 2nd post
        if live_early:
            ok = pp == lp and pf == lf
        else:                                                   # r203: paper fills its 3rd post at its price or better
            ok = (len(pp) == 3 and pp == lp[:3] and pf[0] and pf[1] is not None and pf[1] >= pp[2] - 1e-9)
        if not ok:
            bad.append((name, pp, pf, lp, lf))
    check("P5d closes: on every tape paper posts live's prices order for order and fills as live where live fills within "
          "two posts; r203 (PAPER.4) otherwise paper fills its 3rd post at that price or better (static, rising bid, "
          "one-tick, falling)", not bad, f"{bad}")


# ── P6 ───────────────────────────────────────────────────────────────────────
def p6():
    setup()
    m0 = last_id()
    paper_enter([(0, 3.40, 3.50), (6, 3.40, 3.45)])
    H.CLOCK.sleep(15.0)
    EE.EntryEngine(paper_trading=True).tend_resting()           # r184: the resting order is read on the next tick
    setup(H.EXIT_ET)
    rec = H.record()
    paper_close(rec, "runaway_fizzle: x", [(0, 1.00, 1.20), (6, 1.10, 1.20)])
    rows = rows_since(m0)
    ent = [x for x in rows if x["kind"] == "entry"]
    ext = [x for x in rows if x["kind"] == "exit"]
    need = ("ts", "symbol", "strategy", "option_symbol", "posted", "bid_at_post", "ask_at_post", "quote_why",
            "filled", "deadline_s", "n", "order_id", "side", "pricing")
    ok_e = ent and all(all(x.get(k) is not None for k in need) for x in ent) and ent[0]["bid_at_post"] == 3.40 \
        and ent[0]["ask_at_post"] == 3.50 and ent[-1]["filled"] == 1 and ent[-1]["seconds_to_fill"] is not None \
        and ent[0]["order_id"].startswith("PAPER-") and ent[0]["side"] == "buy" \
        and ent[0]["strategy"] == "RunawayContinuation" and ent[0]["option_symbol"] == H.OCC \
        and ent[0]["pricing"] == "mark" and len(ent) == 1 and ent[0]["n"] == 1 and "lead:" in ent[0]["quote_why"]
    ok_x = ext and ext[-1]["trade_id"] == rec["trade_id"] and ext[-1]["reason"] == "runaway_fizzle: x" \
        and ext[-1]["side"] == "sell" and ext[-1]["filled"] == 1 and ext[-1]["fill_bid"] == 1.10
    check("P6a one paper_orders row per paper order: posted, quote at post, filled, seconds to fill, the fill quote, "
          "deadline, n, PAPER- id; exits carry the trade id and reason", bool(ok_e and ok_x),
          f"entry {ent} exit {ext}")
    s3 = open(os.path.join(ROOT, "warehouse", "s3_push.py")).read()
    check("P6b s3_push ships paper_orders (stage 'paper_orders', datatype paper_order)",
          '"paper_orders", lambda: push_table(' in s3 and '"paper_orders", "ts", "paper_order"' in s3)
    pf = open(os.path.join(ROOT, "execution", "paper_fill.py")).read() if PF is not None else ""
    check("P6c partial fills are not modelled, said plainly; a paper fill is the whole order",
          "partial fills" in pf and "fills whole or not at all" in pf)


# ── P7 ───────────────────────────────────────────────────────────────────────
def p7():
    setup()
    m0 = last_id()
    b = H.CountingBroker()
    with H.bind(b, EE):
        H.set_quote(STREAM, 3.40, 3.50, epoch=H.CLOCK.time() - 10.0)
        r = EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
    rows = rows_since(m0)
    check("P7 a 10 s old quote on a silent store: the paper entry posts nothing (no fill, no paper_orders row), as live",
          r[0] is None and not rows, f"{r} rows {rows}")


# ── P8 ───────────────────────────────────────────────────────────────────────
def p8():
    setup(_dt.datetime(2026, 12, 4, 15, 55, 30, tzinfo=H._ET))
    res = paper_close(H.record(), "hard_close", [(0, 1.00, 1.20)])
    setup(_dt.datetime(2026, 12, 4, 15, 50, 0, tzinfo=H._ET))
    held = paper_close(H.record(), "hard_close", [(0, 1.00, 1.20)])
    check("P8a the paper 15:55 hard_close cross books at once (EOD.1, unchanged); at 15:50 it is held",
          res and res[0].confirmed and held and not held[0].confirmed and getattr(held[0], "held", False),
          f"cross {res} held {held}")
    setup(H.EXIT_ET)
    RP.PRICING = "ladder"
    m0 = last_id()
    H.PAGES.clear()
    res = paper_close(H.record(), "hard_stop_20% pnl=-30.0%", [(0, 1.00, 1.20)], passes=4)
    rows = rows_since(m0)
    RP.PRICING = "mark"
    check("P8b a ladder plan's paper stop steps to the bid after LIVE_STOP_AT_BID_AFTER misses (LIVE.6's touch) and "
          "fills there; no page",
          res and res[-1].confirmed and res[-1].fill_price == 1.00 and len(rows) == 3
          and [x["filled"] for x in rows] == [0, 0, 1] and not H.PAGES,
          f"{[(r.confirmed, r.fill_price) for r in res]} rows {[(x['posted'], x['filled']) for x in rows]} "
          f"pages {H.PAGES}")


# ── P9 ───────────────────────────────────────────────────────────────────────
class LaggedTape:
    """A feed that stores each quote LAG seconds after it arrived (the candle feed's 2 s flush), stamped with its
    arrival: path [(arrival t, bid, ask)], the first point stored at once. A second contract streams every step,
    also LAG late, so the stream reads live and the store is complete only up to now - LAG."""
    LAG = 1.5

    def __init__(self, path):
        self.path, self.stored = sorted(path), set()
        self._store(0)
        self.step(H.CLOCK.t)

    def _store(self, k):
        t0, b, a = self.path[k]
        ep = H.CLOCK.base + t0
        c = _qs_table()
        c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) "
                  "VALUES (?,?,?,?)", (STREAM, ep, b, a))
        if all(t0 >= self.path[i][0] for i in self.stored | {k}):
            c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
                      (STREAM, b, a, ep))
        c.commit()
        c.close()
        self.stored.add(k)

    def step(self, t):
        for k, (t0, _b, _a) in enumerate(self.path):
            if k not in self.stored and t >= t0 + self.LAG - 1e-9:
                self._store(k)
        H.set_quote(".OTHER", 1.0, 1.1, epoch=H.CLOCK.base + max(0.0, t - self.LAG))


def p9():
    setup()
    m0 = last_id()
    b = H.CountingBroker()
    with H.bind(b, EE):
        H.CLOCK.market = LaggedTape([(0, 3.40, 3.50), (1.0, 3.40, 3.45), (1.8, 3.40, 3.70)])
        lim = H._led(3.40, 3.50) if hasattr(H, "_led") else None
        r = EE.EntryEngine(paper_trading=True)._place_single_leg(H.signal(H.contract(3.40, 3.50)), 1)
        H.CLOCK.sleep(15.0)
        got = EE.EntryEngine(paper_trading=True).tend_resting()
    rows = rows_since(m0)
    check("P9a a touch the feed stores late (stored 1.5 s after it arrived) still fills the ONE resting order at its first "
          "post-time quote, 1.0 s after the post; one row; booked on the next tick",
          r[0] is None and len(got) == 1 and len(rows) == 1 and rows[0]["filled"] == 1 and rows[0]["posted"] == lim
          and abs((rows[0]["seconds_to_fill"] or -1) - 1.0) < 1e-6,
          f"{r} got {len(got)} rows {[(x['n'], x['posted'], x['filled'], x['seconds_to_fill']) for x in rows]}")
    setup(H.EXIT_ET)
    RP.PRICING = "ladder"
    m0 = last_id()
    rec = H.record()
    x = XE.ExitEngine(paper_trading=True)
    with H.bind(H.CountingBroker(), XE):
        H.CLOCK.market = LaggedTape([(0, 1.00, 1.20), (7.5, 1.20, 1.25), (7.9, 1.00, 1.20)])
        res = x.place_exit_order(rec, "runaway_fizzle: x", 1.10)
    RP.PRICING = "mark"
    rows = rows_since(m0)
    check("P9b the last order of a pass is settled before the pass ends: a ladder close's 8 s order touched at 7.5 s "
          "(stored at 9 s) is booked filled at max(posted, the triggering bid) (r186: the touch, never under the limit)",
          res.confirmed and len(rows) == 1 and rows[0]["filled"] == 1
          and abs(res.fill_price - max(rows[0]["posted"], rows[0]["fill_bid"])) < 1e-9
          and abs((rows[0]["seconds_to_fill"] or -1) - 7.5) < 1e-6,
          f"{res} rows {[(x['posted'], x['filled'], x['seconds_to_fill']) for x in rows]}")


def main():
    print("check_paper_strict")
    for fn in (p1, p2, p3, p4, p5, p6, p7, p8, p9):
        run(fn)
    RP.PRICING = "mark"
    PP.PRICING = "mark"
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — paper fills only when the market reaches the posted price; unfilled paper orders take live's path")
    return 0


if __name__ == "__main__":
    sys.exit(main())
