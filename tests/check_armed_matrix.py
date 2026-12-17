#!/usr/bin/env python3
"""
tests/check_armed_matrix.py  v5.3
v5.3  2026-12-17  OTV5 r205 (r205d LEAD; the operator 2026-12-17: "lead the Mark by padding which row of the matrix we
      select based on our impression of the tape speed... We have to lead it by one or more rows to properly one-shot
      it.") — A4 RE-POINTED, NOT WEAKENED: its independent formula now checks each cell's UNLED limit (cell.limit0, the
      r205c limit, byte for byte the same assertion); the posted limit leads it. NEW A11 proves the lead: the tape speed
      z from the 30 s before the build (recomputed here), row_lead (fixed / ADAPTIVE map, never below 1 on ADAPTIVE),
      every priced cell's posted limit = min(the same contract's cell k rows ahead, its own ask - 1 tick), never below
      its own unled limit, k = 0 leaves every limit unled, and nothing about it is a config / env key.
v5.2  2026-12-17  OTV5 r205 (r205c, the final build; the operator 2026-12-17 "Concur, on all points") — RE-POINTED, NONE
      DROPPED: A2 the grid spans +/- 2 sigma (ARMED_SPAN_SIGMA 2.0) at the same step max(tick, sigma / 20), at most 81
      rows (ARMED_MAX_ROWS) - every A2 sigma is still asserted, now against 2 sigma and 81; A5 the R floor is restored for
      Runaway (R_FLOOR 1.00, the plan's criteria.r_verdict, worked out per cell at BUILD): R* is still recorded on every
      priced row, a row whose R* < 1 is now HELD ("R floor: R 0.xx below 1.00") and a row whose R* >= 1 is ready.
v5.1  2026-12-17  OTV5 r205 (the r205b fix-up: the matrix's IV term) — A9 RE-WORDED, ITS ASSERTION UNCHANGED: r205b adds
      Vega x dIV to m* (dIV = the contract's OWN IV-vs-spot slope x dS, strategy/runaway_plan iv_slope; tests/
      check_armed_iv_term V1-V8), so "no vega term" no longer describes the map. What A9 proves still holds and is still
      asserted byte for byte: the CHAIN's IV level (0.30 vs 0.60) does not move any row's m* - it moves only the implied
      sigma; this fixture stores one quote per contract, so no IV slope exists and the IV term is 0 (A4's independent
      formula, unchanged, therefore still matches). Nothing dropped.
v5.0  2026-12-17  OTV5 r205 (ARMED) — new. THE PLAN IS THE STAGED ORDER: the Runaway plan's ARMED matrix (strategy/
      runaway_plan v5.7 build_matrix / ArmedMatrix / ArmedRow / stage_one), built while the plan holds only for the 50's
      acceptance. The operator, 2026-12-16: "There should be no calculation when it fires, if you worked out the
      multi-point matrix ahead of it." / "The matrix should cover everything within 1SD of the expected move for a
      15-second tick." / "We don't need a 'fresh' quote because we already know what the quote should be."

Driven on the REAL plan, strategy and lead_entry against a scratch feed store (the feed's own tables) and a fake clock:
  A1  sigma: realised = the RMS of the 15 s changes of the underlying's quote mid over the trailing 600 s of this session
      (recomputed here from the raw rows), implied = S x IV_atm x sqrt(15 / (252 x 6.5 x 3600)), used = the larger;
      under 8 changes -> realised None (the implied stands); neither -> no matrix ("no sigma")
  A2  the grid: step = max(one tick, sigma / 20) on the cent grid, centred on the price, at least +/- 2 sigma each side
      (r205c; r205: 1), never more than 81 rows (r205c; r205: 41) (tiny sigma: +/- one tick)
  A3  the rows: on the wrong side of the 50 = kept, fire False; the lookup is TOTAL (any close returns a row), off-grid
      exactly when the close is more than half a step outside, and a close beyond the 50 never snaps to a no-fire row
  A4  per row and column: the contract = gamma_leverage_pick over the chain projected to S_i by its own delta / gamma (an
      independent projection here); m* at the DRIFTED point S_i + mu x (elapsed + dt_lat) = m0 + delta x dS + 1/2 gamma
      x dS^2 + theta x dt off the basis quote carried forward; projected ask = m* + the half-spread; the limit =
      min(m*, m* + 0.5 x half-spread, projected ask - 1 tick) - NEVER the ask (the operator 2026-12-17: "We have to
      account for some drift without paying the ask on entry.")
  A10 the TIME axis (the operator 2026-12-17: "If we account for all the possibilities, not knowing what to bid should
      not be one of our problems."): every fire row has a cell per ARMED_ELAPSED_S (0 / 1 / 2 / 3 s from the close),
      each priced at its own drifted point; no reachable cell lacks a bid or a planned NO_FIRE reason
  A5  (r205c) R* is recorded on every priced row AND the R floor gates it, pre-evaluated at BUILD: a chain whose R* < 1
      stages rows HELD on "R floor: R x below 1.00"; a chain whose R* >= 1 stages rows ready to post
  A6  the basis: a stored quote <= 10 s old is used with ZERO REST calls; a dead one (> 10 s) takes ONE rest_quote per
      distinct contract AT BUILD; no REST reply -> the rows carry "no basis quote" and no limit
  A7  prepare(): holding only for the acceptance (with a chain, inside the window, ATR reachable) -> prep.armed and
      runaway_plan.ARMED; the one "[armed] ... ARMED" line names sigma realised / implied / used, the span and the rows;
      the plan's own tick (checks, hold text) is IDENTICAL to the same tick with the matrix build disabled; accepted and
      held -> no matrix, prep.staged priced at the price and the fire's signal carries it (sig.staged); observed past
      the cutoff or no chain -> no matrix
  A8  pre-break: WAITING_FOR_BREAK with the price below the range and the forming 1m bar opened inside it -> armed SHORT,
      provisional, 50 = low - width / 2; the forming bar opened outside, or the price inside the range -> not armed
  A11 (r205d) THE ROW LEAD: z = the underlying mid's 30 s change before the build in the run's direction / (sigma x
      sqrt(2)); k = row_lead(z); each cell's posted limit = min(cell k rows ahead (same contract, same column), own ask -
      1 tick) and >= its unled limit; k = 0 -> unled; no config / env key names it
  A9  (v5.1 wording) the chain's IV LEVEL is not the IV term: the same S row prices the same m* whatever the chain's IV
      (the IV moves only the implied sigma; the IV term needs the contract's own IV-vs-spot slope - none here)
Born red on r204 (no runaway_plan.build_matrix): A1-A10.
Run:  python3 tests/check_armed_matrix.py
"""
import logging
import math
import os
import sqlite3
import sys
import tempfile
from datetime import datetime
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if not os.environ.get("OT_FEED_DB"):
    _d = tempfile.mkdtemp(prefix="armed_")
    for _k, _v in (("OT_FEED_DB", "f.db"), ("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
                   ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_LOG_FILE", "b.log"),
                   ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb")):
        os.environ[_k] = os.path.join(_d, _v)
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import pandas as pd
    from zoneinfo import ZoneInfo
    import config
    import utils.time_utils as TU
    from strategy import runaway_plan as RP
    from execution import lead_entry as LE
    from data.options_chain import OptionContract, OptionsChain
except Exception as _exc:                                       # noqa: BLE001
    print(f"NOT RUN - imports failed: {_exc}")
    sys.exit(2)

ET = ZoneInfo("America/New_York")
SYM = str(config.INSTRUMENT)
HAVE = hasattr(RP, "build_matrix")
T0 = datetime(2026, 12, 16, 9, 40, 48, tzinfo=ET).timestamp()
U0 = 335.95
STRIKES = (335.0, 337.5, 340.0, 342.5, 345.0)
IV = 0.30
THETA = -1.2


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.msgs = []

    def emit(self, r):
        self.msgs.append(r.getMessage())


CAP = Cap()
logging.getLogger("strategy.runaway_plan").addHandler(CAP)
logging.getLogger("strategy.runaway_plan").setLevel(logging.INFO)


class Clock:
    def __init__(self, t):
        self.t = float(t)

    def time(self):
        return self.t

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += max(0.0, float(s))


CLOCK = Clock(T0)


def set_clock(t):
    CLOCK.t = float(t)
    RP.time = CLOCK
    TU.now_et = lambda: datetime.fromtimestamp(CLOCK.t, ET)


def db():
    p = os.environ["OT_FEED_DB"]
    c = sqlite3.connect(p)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL,
        open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms));
    CREATE TABLE IF NOT EXISTS feed_meta (symbol TEXT NOT NULL, interval TEXT NOT NULL, last_write_epoch REAL NOT NULL,
        PRIMARY KEY (symbol, interval));
    CREATE TABLE IF NOT EXISTS chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, gamma REAL,
        theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS marks_flush (id INTEGER PRIMARY KEY CHECK (id = 1), start_epoch REAL NOT NULL,
        n_quotes INTEGER);
    CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, ask_price REAL);
    """)
    return c


def u_path(t):
    """the scripted underlying mid at t (a deterministic wiggle ending at U0 at T0)."""
    x = (t - T0)
    return round(U0 + 0.0004 * x + 0.06 * math.sin(x / 7.0) + 0.03 * math.sin(x / 2.3), 4)


def seed(t_end=T0, span=600.0, quote_age=0.4, chain_shift=0.0, iv=IV, strikes=STRIKES, prem_mult=1.0, side="C"):
    """the store: the underlying every 0.5 s over `span` s to t_end (+ its chain_marks row), each option's quote
    received at t_end - quote_age (chain_marks + quote_series), marks_flush current. Returns (chain, u_now)."""
    c = db()
    for tb in ("candles", "feed_meta", "chain_marks", "marks_flush", "quote_series"):
        c.execute(f"DELETE FROM {tb}")
    rows, t = [], t_end - span
    while t <= t_end + 1e-9:
        m = u_path(t)
        rows.append((SYM, t, round(m - 0.01, 4), round(m + 0.01, 4)))
        t += 0.5
    c.executemany("INSERT INTO quote_series VALUES (?,?,?,?)", rows)
    u = u_path(t_end)
    c.execute("INSERT OR REPLACE INTO chain_marks VALUES (?,?,?,0,0,0,0,0,?)", (SYM, u - 0.01, u + 0.01, t_end))
    cons = []
    for k in strikes:
        dist = (k - u) if side == "C" else (u - k)
        delta = max(0.05, 0.5 - dist * 0.06) * (1 if side == "C" else -1)
        gamma = 0.04
        mid = max(0.3, 2.6 - dist * 0.5) * prem_mult + chain_shift
        bid, ask = round(mid - 0.15, 2), round(mid + 0.15, 2)
        ss = f".{SYM}261218{side}{k:g}"
        occ = f"{SYM:<6}261218{side}{int(round(k * 1000)):08d}"
        cons.append(OptionContract(symbol=occ, underlying=SYM, expiry="2026-12-18", option_type=side, strike=float(k),
                                   bid=bid, ask=ask, mark=round(mid, 2), delta=delta, gamma=gamma, theta=THETA, iv=iv,
                                   streamer_symbol=ss))
        q_t = t_end - quote_age
        c.execute("INSERT OR REPLACE INTO chain_marks VALUES (?,?,?,?,?,?,?,?,?)",
                  (ss, bid, ask, delta, gamma, THETA, 0.1, iv, q_t))
        c.execute("INSERT INTO quote_series VALUES (?,?,?,?)", (ss, q_t, bid, ask))
    c.execute("INSERT OR REPLACE INTO marks_flush VALUES (1, ?, 1)", (t_end,))
    c.commit()
    c.close()
    ch = OptionsChain(underlying=SYM, expiry="2026-12-18", spot_price=u,
                      calls=cons if side == "C" else [], puts=cons if side == "P" else [])
    return ch, u


def df_1m(t_now, close_last, open_forming=None, n=11):
    """closed 1m bars to the minute before t_now's minute, plus the forming row (open_forming) when given."""
    m0 = int(t_now // 60) * 60
    starts = [m0 - 60 * (n - i) for i in range(n)]
    data = [{"open": close_last, "high": close_last + 0.1, "low": close_last - 0.1, "close": close_last,
             "volume": 1000.0} for _ in starts]
    if open_forming is not None:
        starts.append(m0)
        data.append({"open": open_forming, "high": open_forming + 0.05, "low": open_forming - 0.05,
                     "close": close_last, "volume": 100.0})
    idx = [pd.Timestamp(s, unit="s", tz="UTC").tz_convert(ET) for s in starts]
    return pd.DataFrame(data, index=idx)


def orb(state="ARMED_LONG", direction="long", hi=334.0, lo=330.0, accepted=False):
    tp = (hi + 0.5 * (hi - lo)) if direction == "long" else (lo - 0.5 * (hi - lo))
    return NS(state=state, break_direction=direction if state != "WAITING_FOR_BREAK" else "",
              invalidation_reason="", orb_high=hi, orb_low=lo,
              target_50pct=tp if state != "WAITING_FOR_BREAK" else 0.0, fifty_accepted=accepted, bars_since_break=3)


def build(ch, u, tp50=336.0, boundary=334.0, direction="long", sigma=None, now=T0):
    set_clock(now)
    m, why = RP.build_matrix(name="RunawayContinuation", chain=ch, direction=direction, tp50=tp50, boundary=boundary,
                             band=1.0, price_now=u, now=now, seen_bar_end=int(now // 60) * 60, sigma=sigma)
    return m, why


def stage_all(m, contracts=1):
    """a stand-in for main._stage_runaway_armed: admitted, COMMIT.2 clear, every priced row sized."""
    m.admit_ok, m.admit_why, m.commit2_ok, m.commit2_why = True, "admitted", True, "COMMITTED"
    for r in m.rows:
        if r.limit is not None:
            r.size_ok, r.contracts = True, contracts
    m.staged = True


def main():
    if not HAVE:
        for n in ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11"):
            check(f"{n} (r205 ARMED not present)", False, "r204")
        return 1
    real_rest = LE.rest_quote
    rest_calls = []
    LE.rest_quote = lambda occ, timeout_s=None: (rest_calls.append(occ) or (None, "stubbed: no session"))
    try:
        return _main(rest_calls)
    finally:
        LE.rest_quote = real_rest


def _main(rest_calls):
    # ── A1 sigma ───────────────────────────────────────────────────────────────────────────────────────────────────
    ch, u = seed()
    set_clock(T0)
    sg = RP.sigma_15s(SYM, T0, u, ch.atm_iv)
    t0 = max(T0 - 600.0, RP._session_open_epoch(T0))
    grid, tk = [], t0
    while tk <= T0 + 1e-9:
        # the newest row at or before tk (rows every 0.5 s from T0 - 600)
        k = math.floor((tk - (T0 - 600.0)) / 0.5 + 1e-9)
        tt = (T0 - 600.0) + 0.5 * k
        grid.append(u_path(tt))
        tk += 15.0
    dd = [b - a for a, b in zip(grid, grid[1:])]
    want_r = math.sqrt(sum(x * x for x in dd) / len(dd))
    want_i = u * ch.atm_iv * math.sqrt(15.0 / (252 * 6.5 * 3600))
    ch2, u2 = seed(span=60.0)
    sg2 = RP.sigma_15s(SYM, T0, u2, ch2.atm_iv)
    sg3 = RP.sigma_15s(SYM, T0, u2, 0.0)
    m3, why3 = build(ch2, u2, sigma={"realised": None, "implied": None, "used": None, "n": 0})
    check("A1 sigma: realised = RMS of the 15 s changes over 600 s, implied = S x IV x sqrt(15/(252x6.5x3600)), used = "
          "the larger; < 8 changes -> realised None; neither -> no matrix",
          abs(sg["realised"] - want_r) < 1e-6 and abs(sg["implied"] - want_i) < 1e-6
          and sg["used"] == max(sg["realised"], sg["implied"]) and sg["n"] == len(dd)
          and sg2["realised"] is None and abs(sg2["used"] - sg2["implied"]) < 1e-12
          and sg3["realised"] is None and sg3["used"] is None and m3 is None and "no sigma" in why3,
          f"sg {sg} want r {want_r} i {want_i} | short {sg2} | none {sg3} {why3}")

    # ── A2 grid ────────────────────────────────────────────────────────────────────────────────────────────────────
    bad = []
    for sigma in (0.003, 0.05, 0.1607, 0.5, 2.0, 7.3):
        step, Ss = RP.grid_prices(336.004, sigma)
        c = round(336.004, 2)
        want_step = math.ceil(max(0.01, sigma / 20.0) / 0.01 - 1e-9) * 0.01
        if (abs(step - want_step) > 1e-9 or len(Ss) > 81 or len(Ss) % 2 != 1 or abs(Ss[len(Ss) // 2] - c) > 1e-9
                or Ss[-1] - c < 2 * sigma - 1e-9 or c - Ss[0] < 2 * sigma - 1e-9
                or any(abs(round(x * 100) - x * 100) > 1e-6 for x in Ss)):
            bad.append((sigma, step, len(Ss), Ss[0], Ss[-1]))
    t_step, t_S = RP.grid_prices(100.0, 0.003)
    check("A2 the grid: step = max(tick, sigma/20) on the cent grid, centred, >= +/- 2 sigma, <= 81 rows; tiny sigma "
          "-> +/- one tick", not bad and t_S == [99.99, 100.0, 100.01] and RP.ARMED_MAX_ROWS == 81
          and RP.ARMED_SPAN_SIGMA == 2.0,
          f"{bad} tiny {t_S}")

    # ── A3 rows / lookup ───────────────────────────────────────────────────────────────────────────────────────────
    ch, u = seed()
    m, why = build(ch, u)
    ok = m is not None
    bad = []
    if ok:
        for r in m.rows:
            if r.fire != (r.S > 336.0):
                bad.append(("fire", r.S, r.fire))
        lo, hi = m.S_list[0], m.S_list[-1]
        x = lo - 0.5
        while x <= hi + 0.5:
            row, off = m.lookup(round(x, 4))
            if row is None:
                bad.append(("none", x))
            want_off = x < lo - 0.5 * m.step - 1e-9 or x > hi + 0.5 * m.step + 1e-9
            if off != want_off:
                bad.append(("off", x, off))
            if x > 336.0 and not row.fire:
                bad.append(("beyond->nofire", x, row.S))
            x += 0.003
        nofire = [r for r in m.rows if not r.fire]
        row_e, _ = m.lookup(336.0001)
    check("A3 rows: the wrong side of the 50 kept as no-fire rows; the lookup is total; off-grid exactly outside +/- "
          "half a step; a close beyond the 50 never snaps to a no-fire row",
          ok and not bad and nofire and row_e.fire and row_e.S > 336.0,
          f"{why} {bad[:5]}")

    # ── A4 per-row pick and price ──────────────────────────────────────────────────────────────────────────────────
    from strategy.runaway_continuation import gamma_leverage_pick
    bad = []
    book_by = {}
    if ok:
        for r in m.rows:
            if r.run <= 0:
                continue
            dS = r.S - u
            proj = [NS(strike=c.strike, bid=c.bid + c.delta * dS + 0.5 * c.gamma * dS * dS,
                       ask=c.ask + c.delta * dS + 0.5 * c.gamma * dS * dS,
                       mark=c.mark + c.delta * dS + 0.5 * c.gamma * dS * dS, delta=c.delta + c.gamma * dS,
                       gamma=c.gamma) for c in ch.calls]
            pc, _l, _n, _sr = gamma_leverage_pick(proj, "long", r.S, r.run * 1.0, floor_pct=0.20)
            if (pc is None) != (r.contract is None) or (pc is not None and float(pc.strike) != r.strike):
                bad.append(("pick", r.S, None if pc is None else pc.strike, r.strike))
                continue
            if r.contract is None:
                continue
            ss = r.contract.streamer_symbol
            if ss not in book_by:
                book_by[ss] = LE.read_book(ss, SYM, T0)
            bk = book_by[ss]
            m0, h = 0.5 * (bk.bid + bk.ask), 0.5 * (bk.ask - bk.bid)
            mu = float(m.sig.get("drift") or 0.0)
            for e, cell in sorted(r.cells.items()):
                t_at = math.floor(T0 / 60) * 60 + 60 + e
                Sd = r.S + mu * (e + RP.ARMED_LATENCY_S)
                dSq = Sd - bk.u_at_q
                want_m = (m0 + bk.delta * dSq + 0.5 * bk.gamma * dSq * dSq
                          + THETA * (t_at + RP.ARMED_LATENCY_S - bk.q_rx) / 86400.0)
                if abs(cell.m_star - round(want_m, 4)) > 1e-4 or abs(cell.ask_cap - round(want_m + h, 4)) > 1e-4:
                    bad.append(("m*", r.S, e, cell.m_star, want_m, cell.ask_cap))
                terms = [round(round(want_m * 100) / 100, 2), math.floor((want_m + 0.5 * h) * 100 + 1e-6) / 100.0,
                         math.floor((want_m + h - 0.005) * 100 + 1e-6) / 100.0]
                _l0 = cell.limit0 if getattr(cell, "limit0", None) is not None else cell.limit   # r205d: unled
                if _l0 is None or abs(_l0 - min(terms)) > 1e-6 or _l0 >= want_m + h - 1e-9:
                    bad.append(("limit", r.S, e, _l0, terms))
    check("A4 per row and per elapsed column: the pick at S_i over the chain projected by its own delta / gamma; m* at the "
          "DRIFTED point S_i + mu x (elapsed + dt_lat) = m0 + delta dS + 1/2 gamma dS^2 + theta dt off the carried-forward "
          "basis; projected ask = m* + half-spread; limit = min(m*, m* + 0.5 x half, ask - 1 tick) - never the ask",
          ok and not bad and book_by, f"{bad[:4]}")

    # ── A10 the time axis: no unknown bid ──────────────────────────────────────────────────────────────────────────
    fire_rows = [r for r in m.rows if r.fire] if ok else []
    cols_ok = all(sorted(r.cells) == sorted(RP.ARMED_ELAPSED_S) for r in fire_rows if r.contract is not None)
    drift_ok = all(abs(c.drift - float(m.sig.get("drift") or 0.0) * (e + RP.ARMED_LATENCY_S)) < 1e-9
                   for r in fire_rows for e, c in r.cells.items())
    unknown = RP.unknown_cells(m) if ok else ["no matrix"]
    planted = None
    if ok and fire_rows:
        import copy as _cp
        mp = _cp.copy(m)
        rr = _cp.copy(fire_rows[0])
        rr.why = ""
        rr.cells = {0.0: NS(limit=None, why="")}
        mp.rows = [rr]
        planted = RP.unknown_cells(mp)
    nofire_why = all(r.why for r in m.rows if not r.fire) if ok else False
    check("A10 the TIME axis: every fire row carries cells for elapsed 0 / 1 / 2 / 3 s, each at its own drifted point mu x "
          "(elapsed + dt_lat); every reachable cell has a bid or a planned NO_FIRE reason (unknown_cells empty; a planted "
          "blank cell is found); every no-fire row says why",
          ok and RP.ARMED_ELAPSED_S == (0.0, 1.0, 2.0, 3.0) and cols_ok and drift_ok and unknown == []
          and planted == [(fire_rows[0].S, 0.0)] and nofire_why,
          f"cols {cols_ok} drift {drift_ok} unknown {unknown[:3]} planted {planted} nofire_why {nofire_why}")

    # ── A5 R recorded AND gating (r205c: the R floor restored) ─────────────────────────────────────────────────────
    chR, uR = seed(prem_mult=6.0)
    mR, _w = build(chR, uR)
    okR = mR is not None
    lowR, hiR = [], []
    if okR:
        stage_all(mR)
        lowR = [r for r in mR.rows if r.fire and r.limit is not None and r.r is not None and r.r < 1.0]
    chH, uH = seed()
    mH, _w = build(chH, uH)
    if mH is not None:
        stage_all(mH)
        hiR = [r for r in mH.rows if r.fire and r.limit is not None and r.r is not None and r.r >= 1.0 and r.floors_ok]
    rec_all = okR and all(r.r is not None for r in mR.rows if r.limit is not None)
    check("A5 R* is recorded on every priced row and the R floor gates at BUILD: rows with R* < 1 are HELD ('R floor: R "
          "x below 1.00'), rows with R* >= 1 are ready to post (hold_reason '')",
          rec_all and lowR and all(mR.hold_reason(r).startswith("R floor: R ") and "below 1.00" in mR.hold_reason(r)
                                   and r.r_ok is False for r in lowR if r.floors_ok)
          and any(r.floors_ok for r in lowR) and hiR and all(mH.hold_reason(r) == "" and r.r_ok is True for r in hiR),
          f"low {[(r.S, r.r, r.floors_ok, mR.hold_reason(r)) for r in lowR][:3]} "
          f"high {[(r.S, r.r, mH.hold_reason(r)) for r in hiR][:3] if mH is not None else None}")

    # ── A6 the basis: stream vs REST at build ──────────────────────────────────────────────────────────────────────
    del rest_calls[:]
    ch, u = seed(quote_age=0.4)
    mF, _w = build(ch, u)
    n_fresh = len(rest_calls)
    ch, u = seed(quote_age=12.0)
    mD, _w = build(ch, u)
    distinct = {r.occ for r in mD.rows if r.contract is not None} if mD is not None else set()
    dead_calls = list(rest_calls)
    real = LE.rest_quote
    LE.rest_quote = lambda occ, timeout_s=None: (rest_calls.append(occ) or ((1.60, 1.80), 0.2))
    try:
        del rest_calls[:]
        mG, _w = build(ch, u)
    finally:
        LE.rest_quote = real
    good = [r for r in mG.rows if r.limit is not None] if mG is not None else []
    check("A6 the basis: a <= 10 s stored quote -> zero REST; a dead one -> ONE rest_quote per distinct contract AT BUILD "
          "(no reply -> 'no basis quote', no limit; a reply -> rows priced off it)",
          n_fresh == 0 and mD is not None and distinct and sorted(dead_calls) == sorted(distinct)
          and all(r.limit is None and "no basis quote" in r.why for r in mD.rows if r.contract is not None)
          and len(rest_calls) == len({r.occ for r in mG.rows if r.contract is not None}) and good
          and all("REST" in r.basis and "at build" in r.basis for r in good),
          f"fresh {n_fresh} dead {dead_calls} distinct {distinct} good {len(good)} calls {rest_calls}")

    # ── A7 prepare ─────────────────────────────────────────────────────────────────────────────────────────────────
    from strategy.runaway_plan import RunawayPlan
    ch, u = seed()
    set_clock(T0)
    CAP.msgs.clear()
    RP.ARMED.clear()
    plan = RunawayPlan()
    p1 = plan.prepare(orb=orb(), atr_pct=0.2, price_now=u, now_et="09:40", chain=ch, df_1m=df_1m(T0, 335.9))
    line = [x for x in CAP.msgs if "[armed]" in x and " ARMED " in x]
    in_module = p1.armed is not None and RP.ARMED.get("RunawayContinuation") is p1.armed
    real_bm = RP.build_matrix
    RP.build_matrix = lambda **k: (None, "disabled by the check")
    try:
        plan2 = RunawayPlan()
        p2 = plan2.prepare(orb=orb(), atr_pct=0.2, price_now=u, now_et="09:40", chain=ch, df_1m=df_1m(T0, 335.9))
    finally:
        RP.build_matrix = real_bm
    same = (p1.tick.checks == p2.tick.checks and getattr(p1.tick, "verdict", None) == getattr(p2.tick, "verdict", None)
            and getattr(p1.tick, "reason", None) == getattr(p2.tick, "reason", None) and p2.armed is None)
    # accepted and held -> staged
    RP.ARMED.clear()
    from strategy.runaway_continuation import RunawayContinuationStrategy
    st = RunawayContinuationStrategy()
    sig = st.generate_signal(orb=orb(accepted=True), atr_pct=0.2, price_now=336.10, now_et="09:41", chain=ch,
                             df_1m=df_1m(T0 + 15, 336.10))
    staged_ok = (sig is not None and getattr(sig, "staged", None) is not None and sig.staged.limit
                 and not RP.ARMED)
    # observed / no chain -> no matrix
    RP.ARMED.clear()
    p3 = RunawayPlan().prepare(orb=orb(), atr_pct=0.2, price_now=u, now_et="09:40", chain=None, df_1m=df_1m(T0, 335.9))
    from strategy import observe as _obs
    _ia = _obs.is_active
    _obs.is_active = lambda n: True
    try:
        p4 = RunawayPlan().prepare(orb=orb(), atr_pct=0.2, price_now=u, now_et="10:45", chain=ch,
                                   df_1m=df_1m(T0, 335.9))
    finally:
        _obs.is_active = _ia
    check("A7 prepare: holding only for the acceptance -> ARMED (prep.armed, runaway_plan.ARMED) with one line naming "
          "sigma realised / implied / used, the span, the rows; the plan's own tick identical with the build disabled; "
          "accepted + held -> no matrix, sig.staged priced; no chain / observed -> no matrix",
          p1.armed is not None and in_module and line
          and all(k in line[0] for k in ("sigma15 realised", "implied", "used", "span +/-", "rows"))
          and same and staged_ok and p3.armed is None and p4.armed is None,
          f"armed {p1.armed is not None} line {line[:1]} same {same} staged {staged_ok} "
          f"{getattr(sig, 'staged', None)} p3 {p3.armed} p4 {p4.armed}")

    # ── A8 pre-break ───────────────────────────────────────────────────────────────────────────────────────────────
    chP, uP = seed(side="P", strikes=(325.0, 327.5, 330.0, 332.5), t_end=T0)
    # the underlying sits below the 330 low: shift its quotes there
    c = db()
    c.execute("UPDATE quote_series SET bid_price = bid_price - 6.2, ask_price = ask_price - 6.2 WHERE streamer_symbol = ?",
              (SYM,))
    c.execute("UPDATE chain_marks SET bid = bid - 6.2, ask = ask - 6.2 WHERE streamer_symbol = ?", (SYM,))
    c.commit()
    c.close()
    px = round(u_path(T0) - 6.2, 2)                              # ~329.75: under the 330 low, the 50 at 328.0
    RP.ARMED.clear()
    set_clock(T0)
    o = orb(state="WAITING_FOR_BREAK", direction="short")
    pa = RunawayPlan().prepare(orb=o, atr_pct=0.2, price_now=px, now_et="09:40", chain=chP,
                               df_1m=df_1m(T0, 330.4, open_forming=330.3))
    mA = pa.armed
    RP.ARMED.clear()
    pb_ = RunawayPlan().prepare(orb=o, atr_pct=0.2, price_now=px, now_et="09:40", chain=chP,
                                df_1m=df_1m(T0, 329.8, open_forming=329.7))
    pc_ = RunawayPlan().prepare(orb=o, atr_pct=0.2, price_now=331.0, now_et="09:40", chain=chP,
                                df_1m=df_1m(T0, 331.0, open_forming=331.0))
    check("A8 pre-break: below the range, the forming bar opened inside -> ARMED short, provisional, 50 = low - W/2; "
          "the forming bar opened outside / the price inside -> not armed",
          mA is not None and mA.direction == "short" and mA.provisional and abs(mA.tp50 - 328.0) < 1e-9
          and mA.boundary == 330.0 and pb_.armed is None and pc_.armed is None,
          f"{mA and (mA.direction, mA.provisional, mA.tp50)} {pb_.armed} {pc_.armed}")

    # ── A9 the chain's IV level (r205b wording) ───────────────────────────────────────────────────────────────────────
    ch, u = seed(iv=0.30)
    ma, _w = build(ch, u, sigma={"realised": 0.1, "implied": None, "used": 0.1, "n": 9})
    ch2, u2 = seed(iv=0.60)
    mb, _w = build(ch2, u2, sigma={"realised": 0.1, "implied": None, "used": 0.1, "n": 9})
    pairs = [(x.m_star, y.m_star) for x, y in zip(ma.rows, mb.rows) if x.m_star is not None] if ma and mb else []
    check("A9 the chain's IV level is not the IV term: the same S rows price the same m* at chain IV 0.30 and 0.60 (no "
          "IV slope on this fixture: the IV term is 0)",
          pairs and all(abs(a - b) < 1e-12 for a, b in pairs), f"{pairs[:3]}")
    RP.ARMED.clear()
    # ── A11 the row lead (r205d) ───────────────────────────────────────────────────────────────────────────────────
    ok11, d11 = False, ""
    real_lead, real_map = RP.ARMED_ROW_LEAD, RP.ARMED_LEAD_MAP
    try:
        ch, u = seed()
        sg = RP.sigma_15s(SYM, T0, u, IV)
        c = db()
        rows_u = c.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? AND "
                           "ts_epoch <= ? ORDER BY ts_epoch", (SYM, T0)).fetchall()
        c.close()
        mids = [(t, 0.5 * (b + a)) for t, b, a in rows_u]
        old = [m_ for t, m_ in mids if t <= T0 - 30.0]
        want_z = round((mids[-1][1] - old[-1]) / (float(sg["used"]) * math.sqrt(2.0)), 4)
        z, _k = RP.tape_lead(sg, "long")
        zs = RP.tape_lead(sg, "short")[0]
        RP.ARMED_ROW_LEAD = "ADAPTIVE"
        RP.ARMED_LEAD_MAP = ((float("-inf"), 1), (0.5, 2), (1.5, 4))
        mp = (RP.row_lead(-3.0), RP.row_lead(0.7), RP.row_lead(2.0), RP.row_lead(None))
        RP.ARMED_LEAD_MAP = ((float("-inf"), 0),)
        never0 = RP.row_lead(1.0)
        res = {}
        for k in (0, 2):
            RP.ARMED_ROW_LEAD = k
            mk, _w = build(ch, u, sigma=dict(sg))
            res[k] = mk
        bad11 = []
        m0, m2 = res[0], res[2]
        for r0, r2 in zip(m0.rows, m2.rows):
            for e, c0 in r0.cells.items():
                if c0.limit is None:
                    continue
                if c0.limit0 is not None and abs(c0.limit - c0.limit0) > 1e-9:
                    bad11.append(("k0 led", r0.S, e))
        for occ in {r.occ for r in m2.rows if r.contract is not None}:
            rl = m2.rows_of(occ)
            for i, r in enumerate(rl):
                for e, c2 in r.cells.items():
                    if c2.limit is None or c2.staged_price is None:
                        continue
                    j = min(i + 2, len(rl) - 1)
                    while j != i and (rl[j].cells.get(e) is None or rl[j].cells[e].limit is None):
                        j -= 1
                    ahead = rl[j].cells[e].limit0 if rl[j].cells[e].limit0 is not None else rl[j].cells[e].limit
                    want = max(min(ahead, c2.ask1), c2.limit0) if j != i else c2.limit0
                    if abs(c2.limit - want) > 1e-9 or c2.limit > c2.ask1 + 1e-9 or c2.staged_price.limit != c2.limit \
                            or c2.lead[0] != 2:
                        bad11.append((r.S, e, c2.limit, want, c2.ask1, c2.lead))
        keyed = []
        for f in ("config.py", "configure.sh", "docs/ENV.md"):
            pth = os.path.join(ROOT, f)
            if os.path.exists(pth) and ("ARMED_ROW_LEAD" in open(pth, errors="replace").read()
                                        or "ARMED_LEAD_MAP" in open(pth, errors="replace").read()):
                keyed.append(f)
        ok11 = (z is not None and abs(z - want_z) < 1e-3 and zs is not None and abs(zs + want_z) < 1e-3
                and mp == (1, 2, 4, 1) and never0 == 1 and not bad11 and m2.lead_k == 2 and m0.lead_k == 0
                and not keyed)
        d11 = f"z {z} want {want_z} short {zs} map {mp} never0 {never0} bad {bad11[:4]} k {m0.lead_k}/{m2.lead_k} keyed {keyed}"
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d11 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}"
    finally:
        RP.ARMED_ROW_LEAD, RP.ARMED_LEAD_MAP = real_lead, real_map
    check("A11 THE ROW LEAD (r205d): z from the 30 s before the build (signed by the run, in sqrt(2) x sigma15); row_lead "
          "fixed / ADAPTIVE (map, never below 1); each posted cell limit = min(the same contract's cell k rows ahead, its "
          "own ask - 1 tick), never below its unled limit; k = 0 unled; no config / env key", ok11, d11)
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "ALL PASS")
    sys.exit(rc)
