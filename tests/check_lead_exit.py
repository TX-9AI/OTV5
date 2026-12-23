#!/usr/bin/env python3
"""
tests/check_lead_exit.py  v5.0
v5.0  2026-12-23  OTV5 r216 (LEAD.5) — NEW. A MARK CLOSE POSTS ONE LED ORDER: THE EXIT MATRIX'S ROW AT THE UNDERLYING
      EXPECTED WHEN THE ORDER RESTS, NEVER UNDER THE BID; IT IS REPLACED ONLY WHEN THE LED PRICE MOVES TO ANOTHER ROW.
      The operator 2026-12-22: "you know what the price should be, and you know that it's moving. What part am I
      missing here?" / "We have a matrix & millisecond confirmation--use it." The SPX 12-22 floor exit posted the
      current mark three times (7.50 / 7.20 / 6.90), each stale by the time it rested, and filled 6.50 at 10:15:20.

  OFFLINE: execution/lead_matrix (pure) and the real ExitEngine (live: _confirm_and_book_live_exit / the poll loop /
  _mark_close_loop; paper: _paper_post_price) against check_exit_replace's broker (replace_order) and
  check_mark_rapid's fake clock, the feed store a scratch feed_store.db with chain_marks (delta / gamma) and
  quote_series (the underlying's history for the velocity). No network, no credentials.
  LX1  the pure price: the SPX 12-22 10:15:04 book (7.40 / 7.60, delta -0.40, the underlying rising) posts 7.40 (the bid)
       where r214 posts the mark 7.50; over a sweep of books a SELL is never under the bid and never over today's mark
       price, a BUY never over the ask and never under today's price; a still tape posts exactly mark_order.mark_limit
  LX2  the matrix: adjacent rows are one option tick apart (step = tick / |delta|); velocity only picks the row
       (S_rest = S + v x latency, the nearest row; at most MAX_ROWS); a delta under MIN_DELTA or no underlying -> no
       lead (row None, today's price)
  LX3  live, a falling put on a rising underlying: the FIRST post is the led price (0.30, the bid), not the mark 0.31;
       every later order is the led price of the read at its post and never under that read's bid
  LX4  live, the row does not move (a still book with delta): ONE order rests the whole pass - zero replaces, no
       re-post at the same price; the pass's end cancels it as before (r214)
  LX5  live, the row moves: the order is REPLACED (replace_order, one working close) at the new row's price, never
       younger than lead_matrix.min_life_s, polls every lead_matrix.POLL_S
       LX5c: a move 0.3 s after the post is replaced no sooner than min_life_s
  LX3c a stale option read (over lead_entry's freshness rule) leads nothing - today's mark close
  LX6  no lead (a store without delta / quote_series): r214's mark close exactly - orders 0 / 2 / 4 / 6 s at the mark
  LX7  paper posts the live price on the same store (_paper_post_price == the live first post)
  LX8  not a knob, entries untouched: no config / configure.sh / env key; lead_matrix reads no environment; the entry
       engine and the Runaway plan do not import lead_matrix; ExitEngine reaches it only through _led_close_px
  LX9  the 12-22 SPX tape (warehouse quotes 10:15:02.67-10:15:20.66, delta -0.40): ONE led order at 10:15:04.31 posts
       7.40 (the bid) where r214 posts 7.50; on the arrival model no price at or over the bid fills by 10:15:20.66 (the
       bid fell 7.40 -> 7.30 -> 7.20 ahead of every order) - recorded, not claimed as a saving
Red on r215 (a9c40b4): no execution/lead_matrix (every LX red on import).
Run:  python3 tests/check_lead_exit.py   (needs the venv's tastytrade)
"""
import os
import random
import re
import sqlite3
import sys
from types import SimpleNamespace as N

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_exit_replace as XR                             # the broker with replace_order + the harness
    from execution import lead_matrix as LM
except (SystemExit, ImportError) as exc:
    print(f"RED - NOT RUN: {exc}")
    sys.exit(1)
H, XE, MO, config = XR.H, XR.XE, XR.MO, XR.config
OCC, STREAM, CLOCK = H.OCC, H.STREAM, H.CLOCK
UND = str(getattr(config, "INSTRUMENT", "") or "QQQ")


# ── the feed store with greeks and the underlying ────────────────────────────
def _store():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, "
              "ask_price REAL)")
    return c


def _drop_store():
    c = H._feed()
    c.execute("DROP TABLE IF EXISTS quote_series")
    c.execute("DELETE FROM chain_marks")
    c.commit()
    c.close()


class LeadMkt(XR.Mkt):
    """XR.Mkt + the option row's delta / gamma and the underlying's 0.25 s path S(t) (chain_marks + quote_series)."""

    def __init__(self, broker, path, s_of_t, delta=-0.40, gamma=0.0, touch=None):
        self.s_of_t, self.delta, self.gamma = s_of_t, delta, gamma
        self.last_u = None
        super().__init__(broker, path, touch=touch)

    def step(self, t):
        super().step(t)
        c = _store()
        now = CLOCK.time()
        c.execute("UPDATE chain_marks SET delta = ?, gamma = ? WHERE streamer_symbol = ?", (self.delta, self.gamma,
                                                                                              STREAM))
        q = self.quote(t)
        if q is not None:
            c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (STREAM, now, q[0], q[1]))
        s = float(self.s_of_t(t))
        if self.last_u is None or now - self.last_u >= 0.25 - 1e-9:
            c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (UND, now, s - 0.005, s + 0.005))
            c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
                      (UND, s - 0.005, s + 0.005, now))
            self.last_u = now
        c.commit()
        c.close()


def _prime(s_of_t, path, seconds=6.0):
    """a 6 s underlying history before t = 0 (the velocity's window)"""
    c = _store()
    t0 = CLOCK.time()
    k = 0
    while k * 0.25 <= seconds:
        tt = -seconds + k * 0.25
        s = float(s_of_t(tt))
        c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (UND, t0 + tt, s - 0.005, s + 0.005))
        k += 1
    c.commit()
    c.close()


def lead_pass(b, rec, reason, path, s_of_t, delta=-0.40, touch=None):
    x = H.live_exit()
    with H.bind(b, XE):
        _prime(s_of_t, path)
        CLOCK.market = LeadMkt(b, path, s_of_t, delta=delta, touch=touch)
        m = CLOCK.market.quote(CLOCK.t)
        return x._confirm_and_book_live_exit(rec, reason, round((m[0] + m[1]) / 2, 4))


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")
    finally:
        try:
            _drop_store()
        except Exception:                                       # noqa: BLE001
            pass


# ── LX1 / LX2 (pure) ─────────────────────────────────────────────────────────
SPX_BOOK = N(bid=7.40, ask=7.60, delta=-0.40, gamma=0.0, u=7301.30, u_at_q=7301.30, v=0.17)


def lx1():
    import execution.tick_size as TS
    TS.cache_venue_rule("SPX", [N(threshold=3.0, value=0.05), N(threshold=None, value=0.10)])
    px, how, lead = LM.led_limit(SPX_BOOK, "sell", "SPX")
    base = MO.mark_limit(7.40, 7.60, "sell", "SPX")
    check("LX1a the SPX 12-22 10:15:04 book 7.40 / 7.60 (delta -0.40, the underlying rising 0.17/s) posts 7.40 - the bid "
          "(r214: the mark 7.50)", abs(px - 7.40) < 1e-9 and abs(base - 7.50) < 1e-9 and lead.bound in ("bid", "row"),
          f"{px} {how} base {base}")
    rnd = random.Random(216)
    bad = []
    for _ in range(3000):
        mid = rnd.uniform(0.2, 20.0)
        sp = rnd.choice([0.01, 0.02, 0.05, 0.10, 0.20, 0.40])
        b, a = round(max(0.01, mid - sp / 2), 2), round(mid + sp / 2, 2)
        d = rnd.choice([-1, 1]) * rnd.uniform(0.0, 1.0)
        u = 500.0
        bk = N(bid=b, ask=a, delta=d, gamma=rnd.uniform(0, 0.05), u=u, u_at_q=u + rnd.uniform(-0.5, 0.5),
               v=rnd.uniform(-2.0, 2.0))
        for sd in ("sell", "buy"):
            base = MO.mark_limit(b, a, sd, "SOFI")
            p, _h, _l = LM.led_limit(bk, sd, "SOFI")
            if sd == "sell" and not (b - 1e-9 <= p <= base + 1e-9):
                bad.append((sd, b, a, d, bk.v, p, base))
            if sd == "buy" and not (base - 1e-9 <= p <= a + 1e-9):
                bad.append((sd, b, a, d, bk.v, p, base))
    check("LX1b over 3,000 books x both sides: a SELL is never under the bid and never over today's mark price; a BUY "
          "never over the ask and never under today's price", not bad, bad[:5])
    still = [(b, a) for b, a in ((0.30, 0.32), (1.53, 1.54), (7.40, 7.60), (0.06, 0.07))
             if LM.led_limit(N(bid=b, ask=a, delta=-0.5, gamma=0.01, u=100.0, u_at_q=100.0, v=0.0), "sell", "SOFI")[0]
             != MO.mark_limit(b, a, "sell", "SOFI")]
    check("LX1c a still tape (v 0, the underlying where the quote saw it) posts exactly mark_order.mark_limit", not still,
          still)


def lx2():
    rows = []
    for i in range(-3, 4):
        bk = N(bid=1.00, ask=1.02, delta=0.5, gamma=0.0, u=100.0, u_at_q=100.0, v=i * 0.02 / 1.0)
        r = LM.matrix_row(bk, 0.01, 1.0)
        rows.append((r[0], round(r[2], 4), round(r[3], 4)))
    steps = [round(rows[k + 1][1] - rows[k][1], 4) for k in range(len(rows) - 1)]
    check("LX2a adjacent rows are one option tick apart (step = tick / |delta| = 0.02), the row the nearest to S + v x "
          "latency", [r[0] for r in rows] == [-3, -2, -1, 0, 1, 2, 3] and all(abs(s - 0.01) < 1e-6 for s in steps)
          and all(abs(r[2] - 0.02) < 1e-9 for r in rows), rows)
    far = LM.matrix_row(N(bid=1.0, ask=1.02, delta=0.5, gamma=0.0, u=100.0, u_at_q=100.0, v=50.0), 0.01, 1.0)
    check("LX2b the pick never leads more than MAX_ROWS rows", far[0] == LM.MAX_ROWS, far)
    nd = LM.led_limit(N(bid=1.0, ask=1.02, delta=0.01, gamma=0.0, u=100.0, u_at_q=100.0, v=1.0), "sell", "SOFI")
    nu = LM.led_limit(N(bid=1.0, ask=1.02, delta=0.5, gamma=0.0, u=None, u_at_q=None, v=1.0), "sell", "SOFI")
    check("LX2c delta under MIN_DELTA or no underlying -> no lead (row None, today's price)",
          nd[2].row is None and nu[2].row is None and nd[0] == nu[0] == MO.mark_limit(1.0, 1.02, "sell", "SOFI"),
          (nd, nu))


# ── LX3 - LX6 (live) ─────────────────────────────────────────────────────────
FALL = [(0, 0.30, 0.32), (1.0, 0.27, 0.29), (3.0, 0.24, 0.26), (5.0, 0.21, 0.23), (7.0, 0.18, 0.20)]


def rising(t):
    return 500.0 + 0.05 * t                                     # +0.05/s: with delta -0.40 two option ticks a second


def flat(t):
    return 500.0


def lx3():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    lead_pass(b, rec, "runaway_fizzle: higher_low_broken", FALL, rising)
    pr, ot = XR.prices(b), XR.order_times(b)
    under = [(t, p) for t, p in zip(ot, pr) if p < CLOCK.market.quote(t)[0] - 1e-9]
    check("LX3a the FIRST post is the led price 0.30 (the bid; the row 0.29 is under it), not the mark 0.31",
          pr[:1] == [0.30], f"prices {pr} times {ot}")
    check("LX3b every order is never under its read's bid, and each later order is the led price at the new book "
          "(0.27 at 1 s, 0.24 at 3 s ...)", not under and pr[1:3] == [0.27, 0.24], f"prices {pr} times {ot} {under}")


def lx4():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    res = lead_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32)], flat)
    dels = [e for e in b.events if e[0] == "delete"]
    check("LX4 the row does not move: ONE order rests the pass (one place, zero replaces, no re-post at the same price); "
          "the pass's end cancels it once (r214) and the position stays",
          b.n["place"] == 1 and b.n["replace"] == 0 and len(dels) == 1 and b.position(OCC) == 1
          and not res.confirmed and XR.prices(b) == [0.31], f"n {b.n} dels {dels} prices {XR.prices(b)} {res}")


def lx5():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    rec = H.record()
    lead_pass(b, rec, "runaway_fizzle: x", FALL, rising)
    ot = XR.order_times(b)
    gaps = [round(ot[k + 1] - ot[k], 3) for k in range(len(ot) - 1)]
    life = LM.min_life_s("SOFI")
    check("LX5a the row moves -> the order is REPLACED (one place then replace_order), one working close, never younger "
          "than min_life_s", b.n["place"] == 1 and b.n["replace"] >= 2 and all(g >= life - 1e-6 for g in gaps)
          and XR.STATS["max_working"] <= 1, f"n {b.n} times {ot} gaps {gaps} life {life}")
    check("LX5b each replace follows the book within one POLL_S of the move (1.0 s and 3.0 s moves)",
          len(ot) >= 3 and abs(ot[1] - max(1.0, life)) <= LM.POLL_S + 1e-6 and abs(ot[2] - 3.0) <= LM.POLL_S + 1e-6,
          f"times {ot}")


def lx5c():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    lead_pass(b, H.record(), "runaway_fizzle: x", [(0, 0.30, 0.32), (0.3, 0.27, 0.29), (5.0, 0.24, 0.26)], rising)
    ot = XR.order_times(b)
    life = LM.min_life_s("SOFI")
    check("LX5c a row move 0.3 s after the post waits for the order's life: the replace is not sent before min_life_s "
          "(the order cannot have rested before)", len(ot) >= 2 and ot[1] >= life - 1e-6, f"times {ot} life {life}")


def lx3c():
    H._setup(H.EXIT_ET)
    c = _store()
    now = CLOCK.time()
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, delta, gamma, updated_epoch) VALUES "
              "(?,?,?,?,?,?)", (STREAM, 0.30, 0.32, -0.40, 0.0, now - 5.0))
    for k in range(25):
        c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (UND, now - 6.0 + 0.25 * k, 499.995 + 0.0125 * k,
                                                                 500.005 + 0.0125 * k))
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
              (UND, 500.3, 500.31, now))
    c.commit()
    c.close()
    rec = H.record()
    rec["_mark_legs"] = [(STREAM, 1)]
    px, how = XE.ExitEngine._led_close_px(rec, "sell")
    check("LX3c a stale option read (the contract's own quote 5 s old, over lead_entry.QUOTE_HARD_CAP_S) leads nothing: "
          "no price, today's mark close", px is None and "_exit_lead" not in rec, f"{px} {how!r}")


def lx6():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    XR.live_pass(b, H.record(), "runaway_fizzle: higher_low_broken", XR.FALLING)
    check("LX6 no lead (chain_marks without delta, no quote_series): r214's mark close exactly - orders 0 / 2 / 4 / 6 s "
          "at 0.31 / 0.28 / 0.25 / 0.22", XR.order_times(b) == [0.0, 2.0, 4.0, 6.0]
          and XR.prices(b) == [0.31, 0.28, 0.25, 0.22], f"{XR.order_times(b)} {XR.prices(b)}")


# ── LX7 (paper) ──────────────────────────────────────────────────────────────
def lx7():
    H._setup(H.EXIT_ET)
    b = XR.RB()
    b.hold(OCC, 1, 0.40)
    lead_pass(b, H.record(), "runaway_fizzle: x", FALL, rising)
    live_first = XR.prices(b)[0]
    H._setup(H.EXIT_ET)
    _drop_store()
    rec = H.record()
    x = XE.ExitEngine(paper_trading=True)
    with H.bind(XR.RB(), XE):
        _prime(rising, FALL)
        CLOCK.market = LeadMkt(XR.RB(), FALL, rising)
        m = x._post_mark(rec, 0.31)
        px, why, _c = x._paper_post_price(rec, "runaway_fizzle: x", float(m or 0.31), "sell")
    check("LX7 paper posts the live price on the same store (_paper_post_price == the live first post 0.30, led)",
          px is not None and abs(px - live_first) < 1e-9 and "led" in why, f"paper {px} {why!r} live {live_first}")


# ── LX8 (not a knob; entries untouched) ──────────────────────────────────────
def lx8():
    rd = lambda *p: open(os.path.join(ROOT, *p)).read() if os.path.exists(os.path.join(ROOT, *p)) else ""
    cfg, conf, lm = rd("config.py"), rd("configure.sh"), rd("execution", "lead_matrix.py")
    ee, rp, xe = rd("execution", "entry_engine.py"), rd("strategy", "runaway_plan.py"), rd("execution", "exit_engine.py")
    knob = re.findall(r"\bLEAD_MATRIX\b|\bOT_LEAD[A-Z_]*|lead_matrix", cfg + conf)
    env = re.findall(r"environ|getenv", lm)
    xe_uses = re.findall(r"lead_matrix", xe)
    check("LX8 not a knob (no config / configure.sh key), lead_matrix reads no environment, entries untouched (entry_engine "
          "and runaway_plan never import lead_matrix), the exit engine reaches it in _led_close_px and the poll loop only",
          not knob and not env and "lead_matrix" not in ee and "lead_matrix" not in rp and len(xe_uses) >= 2
          and "def _led_close_px" in xe, f"knob {knob} env {env} xe {len(xe_uses)}")


# ── LX9 (the 12-22 SPX tape) ─────────────────────────────────────────────────
# .SPXW261222P7285 quote_series (S3 warehouse, read-only) and the SPX index mid, ET seconds after 10:15:00
SPX_TAPE = [(2.67, 7.70, 7.80), (4.21, 7.40, 7.60), (5.66, 7.30, 7.50), (7.17, 7.20, 7.40), (8.66, 7.20, 7.30),
            (10.18, 6.90, 7.00), (11.75, 6.90, 7.10), (13.29, 6.90, 7.00), (14.66, 6.80, 6.90), (16.25, 6.60, 6.70),
            (17.67, 6.50, 6.60), (19.17, 6.50, 6.60), (20.66, 6.50, 6.60)]
SPX_U = [(-1.71, 7300.605), (-0.71, 7300.60), (0.29, 7300.78), (1.30, 7300.95), (2.30, 7300.605), (3.29, 7301.175),
         (4.29, 7301.295), (5.29, 7301.63)]


def _state(t):
    s = None
    for q in SPX_TAPE:
        if q[0] <= t + 1e-9:
            s = q
    return s


def lx9():
    import execution.tick_size as TS
    TS.cache_venue_rule("SPX", [N(threshold=3.0, value=0.05), N(threshold=None, value=0.10)])
    from execution import lead_entry as LE
    t_post = 4.31
    q = _state(t_post)
    rows = [(t, m) for t, m in SPX_U if t <= t_post]
    u_q = [m for t, m in SPX_U if t <= q[0]][-1]                # the underlying when the option quote was received
    bk = N(bid=q[1], ask=q[2], delta=-0.40, gamma=0.0, u=rows[-1][1], u_at_q=u_q, v=LE.velocity(rows, rows[-1][0]))
    px, how, lead = LM.led_limit(bk, "sell", "SPX")
    nxt = [q for q in SPX_TAPE if q[0] > t_post + 0.3]
    arrival_fill = next((q for q in nxt if q[1] >= px - 1e-9), None)
    ok = (abs(px - 7.40) < 1e-9 and abs(MO.mark_limit(q[1], q[2], "sell", "SPX") - 7.50) < 1e-9
          and q[1] - 1e-9 <= px and arrival_fill is None)
    check("LX9 the 12-22 SPX tape: ONE led order at 10:15:04.31 posts 7.40 (the bid; r214 posts the mark 7.50) and stays "
          "inside [bid, mark]; on the ARRIVAL model (only quotes that arrive after the post count) the bid never "
          "returns to 7.40 by 10:15:20.66 - so no order at or over the bid could have caught this tape (the record "
          "this check keeps; the state model's 'fills at 7.40' is contradicted by the live misses at the bid 7.20 / 6.90)",
          ok, f"px {px} ({how}) next fill {arrival_fill}")


def main():
    print("check_lead_exit")
    for fn in (lx1, lx2, lx3, lx3c, lx4, lx5, lx5c, lx6, lx7, lx8, lx9):
        run(fn)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — a mark close posts one led order, never under the bid, replaced only when its row moves")
    return 0


if __name__ == "__main__":
    sys.exit(main())
