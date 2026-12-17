#!/usr/bin/env python3
"""
tests/check_armed_iv_term.py  v5.0
v5.0  2026-12-17  OTV5 r205 (ARMED, the r205b fix-up) — new. THE MATRIX'S IV TERM (strategy/runaway_plan iv_fit /
      iv_points_fit / iv_slope / iv_term, price_row's Vega x dIV; execution/lead_entry read_book's vega / iv). The
      operator 2026-12-17: "If price is outrunning our matrix, that's a bot problem" / "a second or third fire should
      catch it, or we need to work on that matrix." Each cell's m* = m0 + delta dS + 1/2 gamma dS^2 + theta dt + Vega x
      dIV, dIV = beta x dS, beta = the contract's OWN IV-vs-spot slope over the trailing 600 s of the session (the quote
      mid's Black-Scholes IV on the 15 s grid vs the underlying at each quote's receipt, OLS through the origin of the
      changes, shrunk by its t-statistic: beta = b t^2 / (1 + t^2)).

On a scratch feed store (the feed's own tables) and Black-Scholes tapes built here:
  V1  iv_fit (pure): an exact line dIV = 0.002 dS -> beta_raw 0.002 and beta = beta_raw within 1e-6 (a clear slope
      counts in full); a pure-noise tape (no slope, t^2 < 4) -> beta = b t^2 / (1 + t^2), < 0.8 |beta_raw|; under
      ARMED_REALISED_MIN_N (8) changes -> beta None
  V2  iv_points_fit on a 10 min Black-Scholes tape whose IV = 0.40 + 0.004 x (S - S0) (quotes every 1.5 s, the 15 s
      grid): beta_raw within 3% of 0.004, the newest IV within 0.002 of the tape's, vega_bs = the BS vega per vol point
      within 1%
  V3  iv_slope reads the store READ-ONLY (the db file unchanged) and equals iv_points_fit on the same rows; quotes all
      older than ARMED_IV_QUOTE_AGE_S (10 s) at every grid point -> beta None with the reason; a wild IV before 09:30 ET
      (the session's open) moves nothing
  V4  price_row: m* = r205's m* + book.vega x 100 x beta x dS exactly; a book with no vega uses ivs vega_bs; ARMED_IV_TERM
      False -> r205's m* exactly (and iv_term 0); the limit is still min(m*, mid + 0.5 x half, ask - 1 tick), below the
      projected ask; lwhy names the IV term
  V5  build_matrix: ONE iv_slope per distinct contract per build (spied), every cell carries iv_term = vega x 100 x d_iv
      (positive above the price on a positive slope), the ARMED
      line names "IV term" with the slope, t^2, n and IV
  V6  read_book returns the chain row's vega / iv; a chain_marks table without those columns -> the book is still
      returned with vega / iv None (no other field changes)
  V7  no config / env / configure.sh key: ARMED_IV_TERM is a module constant (True)
  V8  the fire path never computes it: tests/check_armed_fire F2 spies iv_slope / iv_points_fit / iv_term /
      fill_observers.implied_vol (this check asserts F2's spied set names them)
Born red on r205 as first built (no iv_slope / iv_term): V1-V8.
Run:  python3 tests/check_armed_iv_term.py
"""
import hashlib
import logging
import math
import os
import random
import sqlite3
import sys
import tempfile
from datetime import datetime
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if not os.environ.get("OT_FEED_DB"):
    _d = tempfile.mkdtemp(prefix="ivterm_")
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
    from zoneinfo import ZoneInfo
    import config
    from strategy import runaway_plan as RP
    from execution import lead_entry as LE
    from execution import fill_observers as FO
    from data.options_chain import OptionContract, OptionsChain
except Exception as _exc:                                       # noqa: BLE001
    print(f"NOT RUN - imports failed: {_exc}")
    sys.exit(2)

ET = ZoneInfo("America/New_York")
SYM = str(config.INSTRUMENT)
HAVE = all(hasattr(RP, n) for n in ("iv_fit", "iv_points_fit", "iv_slope", "iv_term", "ARMED_IV_TERM"))
T0 = datetime(2026, 12, 16, 9, 45, 0, tzinfo=ET).timestamp()
OPEN = datetime(2026, 12, 16, 9, 30, 0, tzinfo=ET).timestamp()
EXP = datetime(2026, 12, 18, 16, 0, tzinfo=ET).timestamp()
K, S0, IV0, BETA = 340.0, 336.0, 0.40, 0.004
SS = f".{SYM}261218C340"
OCC = f"{SYM:<6}261218C00340000"


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.msgs = []

    def emit(self, r):
        self.msgs.append(r.getMessage())


CAP = Cap()
logging.getLogger("strategy.runaway_plan").addHandler(CAP)
logging.getLogger("strategy.runaway_plan").setLevel(logging.INFO)


def u_path(t):
    x = t - T0
    return S0 + 0.002 * x + 0.35 * math.sin(x / 40.0) + 0.12 * math.sin(x / 9.0)


def tape(t_end=T0, span=600.0, beta=BETA, pre_open_wild=False):
    """(option rows, underlying rows): the underlying every 0.5 s, the option every 1.5 s priced by Black-Scholes at
    IV = IV0 + beta (S - S0) with a 2-cent half-spread."""
    us, os_ = [], []
    t = t_end - span
    while t <= t_end + 1e-9:
        m = u_path(t)
        us.append((t, round(m - 0.01, 4), round(m + 0.01, 4)))
        if abs((t - (t_end - span)) % 1.5) < 1e-9:
            v = IV0 + beta * (m - S0)
            if pre_open_wild and t < OPEN:
                v = 1.5 + 2.0 * math.sin(t)                     # nonsense before the open: must be ignored
            p = FO.bs_price(m, K, max(EXP - t, 60.0) / (365.0 * 86400.0), v, True)
            os_.append((t, round(p - 0.02, 4), round(p + 0.02, 4)))
        t += 0.5
    return os_, us


def store(os_, us, vega=0.1, iv=0.4, schema_greeks=True):
    p = os.environ["OT_FEED_DB"]
    if os.path.exists(p):
        os.remove(p)
    c = sqlite3.connect(p)
    cols = "streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, gamma REAL, theta REAL, " + (
        "vega REAL, iv REAL, " if schema_greeks else "") + "updated_epoch REAL NOT NULL"
    c.executescript(f"""
    CREATE TABLE chain_marks ({cols});
    CREATE TABLE marks_flush (id INTEGER PRIMARY KEY CHECK (id = 1), start_epoch REAL NOT NULL, n_quotes INTEGER);
    CREATE TABLE quote_series (streamer_symbol TEXT, ts_epoch REAL, bid_price REAL, ask_price REAL);
    CREATE TABLE candles (symbol TEXT NOT NULL, interval TEXT NOT NULL, ts_epoch_ms INTEGER NOT NULL, open REAL,
        high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY (symbol, interval, ts_epoch_ms));
    """)
    c.executemany("INSERT INTO quote_series VALUES (?,?,?,?)", [(SYM,) + r for r in us])
    c.executemany("INSERT INTO quote_series VALUES (?,?,?,?)", [(SS,) + r for r in os_])
    lo, la = os_[-1], us[-1]
    if schema_greeks:
        c.execute("INSERT INTO chain_marks VALUES (?,?,?,?,?,?,?,?,?)", (SS, lo[1], lo[2], 0.35, 0.03, -1.2, vega, iv, lo[0]))
        c.execute("INSERT INTO chain_marks VALUES (?,?,?,0,0,0,0,0,?)", (SYM, la[1], la[2], la[0]))
    else:
        c.execute("INSERT INTO chain_marks VALUES (?,?,?,?,?,?,?)", (SS, lo[1], lo[2], 0.35, 0.03, -1.2, lo[0]))
        c.execute("INSERT INTO chain_marks VALUES (?,?,?,0,0,0,?)", (SYM, la[1], la[2], la[0]))
    c.execute("INSERT INTO marks_flush VALUES (1, ?, 1)", (T0,))
    c.commit()
    c.close()
    return p


def contract():
    return OptionContract(symbol=OCC, underlying=SYM, expiry="2026-12-18", option_type="C", strike=K, bid=1.0, ask=1.1,
                          mark=1.05, delta=0.35, gamma=0.03, theta=-1.2, iv=0.4, streamer_symbol=SS)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    if not HAVE:
        for n in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8"):
            check(f"{n} (r205b IV term not present)", False, "r205 as first built")
        return 1
    # ── V1 iv_fit ────────────────────────────────────────────────────────────────────────────────────────────────────
    pts = [(336.0 + 0.1 * i * (-1) ** i, 0.4 + 0.002 * 0.1 * i * (-1) ** i) for i in range(20)]
    f1 = RP.iv_fit(pts)
    rnd = random.Random(7)
    noise = [(336.0 + rnd.uniform(-0.5, 0.5), 0.4 + rnd.uniform(-0.01, 0.01)) for _ in range(20)]
    f2 = RP.iv_fit(noise)
    f3 = RP.iv_fit(pts[:8])                                     # 7 changes
    check("V1 iv_fit: an exact line -> beta_raw 0.002 = beta; pure noise (t^2 < 4) -> beta = b t^2 / (1 + t^2), under 0.8 "
          "of its raw slope; < 8 changes -> None",
          abs(f1["beta_raw"] - 0.002) < 1e-9 and abs(f1["beta"] - 0.002) < 1e-6 * 0.002 + 1e-12
          and f2["beta"] is not None and f2["t2"] < 4.0
          and abs(f2["beta"] - f2["beta_raw"] * f2["t2"] / (1.0 + f2["t2"])) < 1e-15
          and abs(f2["beta"]) < 0.8 * abs(f2["beta_raw"]) and f3["beta"] is None and f3["n"] == 7, f"{f1} {f2} {f3}")
    # ── V2 iv_points_fit on a BS tape ─────────────────────────────────────────────────────────────────────────────────
    os_, us = tape()
    t0 = max(T0 - RP.ARMED_REALISED_WINDOW_S, OPEN)
    g = RP.iv_points_fit(os_, us, K=K, call=True, exp_epoch=EXP, t0=t0, now=T0)
    last_u = 0.5 * (os_[-1][1] + os_[-1][2])
    m_last = u_path(os_[-1][0])
    iv_last = IV0 + BETA * (m_last - S0)
    T = (EXP - os_[-1][0]) / (365.0 * 86400.0)
    d1 = (math.log(m_last / K) + 0.5 * iv_last ** 2 * T) / (iv_last * math.sqrt(T))
    vega_pt = m_last * math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) * math.sqrt(T) / 100.0
    check("V2 iv_points_fit on a Black-Scholes tape with IV = 0.40 + 0.004 (S - S0): beta_raw within 3% of 0.004, the "
          "newest IV within 0.002, vega_bs = the BS vega per vol point within 1%",
          g["beta_raw"] is not None and abs(g["beta_raw"] - BETA) <= 0.03 * BETA and g["n"] >= 30
          and abs(g["iv"] - iv_last) < 0.002 and abs(g["vega_bs"] - vega_pt) <= 0.01 * vega_pt,
          f"{g} iv_last {iv_last:.4f} vega {vega_pt:.4f} (last mid {last_u:.3f})")
    # ── V3 iv_slope through the store ────────────────────────────────────────────────────────────────────────────────
    p = store(os_, us)
    h0 = sha(p)
    s3 = RP.iv_slope(contract(), T0)
    same = s3["beta"] is not None and abs(s3["beta"] - g["beta"]) < 1e-12 and s3["n"] == g["n"]
    unchanged = sha(p) == h0
    old = [(t - 30.0, b, a) for t, b, a in os_ if t <= T0 - 620.0] or [(T0 - 700.0, 1.0, 1.1)]
    store(old, us)
    s3b = RP.iv_slope(contract(), T0)
    os_w, us_w = tape(span=1200.0, pre_open_wild=True)             # the tape starts 09:25 with a wild pre-open IV
    store(os_w, us_w)
    s3c = RP.iv_slope(contract(), T0)
    os_c, us_c = tape(span=900.0)                                  # the same session window, sane IV all along
    store(os_c, us_c)
    s3d = RP.iv_slope(contract(), T0)
    check("V3 iv_slope = iv_points_fit on the store's rows, READ-ONLY (db unchanged); quotes older than 10 s at every "
          "grid point -> no slope, with the reason; a wild IV before 09:30 ET moves nothing",
          same and unchanged and s3b["beta"] is None and "no IV term" in s3b["why"]
          and s3c["beta"] is not None and s3d["beta"] is not None and abs(s3c["beta"] - s3d["beta"]) < 1e-12,
          f"same {same} ({s3['beta']} vs {g['beta']}) unchanged {unchanged} old {s3b} wild {s3c['beta']} sane "
          f"{s3d['beta']}")
    # ── V4 price_row ─────────────────────────────────────────────────────────────────────────────────────────────────
    book = NS(sym=SS, bid=3.70, ask=4.10, q_rx=T0 - 1.0, known=T0, delta=0.40, gamma=0.03, u=336.5, u_at_q=336.5,
              v=0.0, atr_s=None, vega=0.1, iv=0.5)
    ivs = {"beta": -0.008, "beta_raw": -0.009, "t2": 8.0, "n": 39, "iv": 0.5, "vega_bs": 0.09, "why": ""}

    def priced(bk, iv_s, on=True):
        RP.ARMED_IV_TERM = on
        try:
            r = RP.ArmedRow(0, 336.9, True, 2.0)
            RP.price_row(r, bk, 336.5, T0, theta=-1.2, drift=0.0, elapsed=0.0, ivs=iv_s)
            return r
        finally:
            RP.ARMED_IV_TERM = True
    m0, h = 3.90, 0.20
    dS = 336.9 - 336.5
    dt = T0 + RP.ARMED_LATENCY_S - book.q_rx
    r205 = m0 + 0.40 * dS + 0.5 * 0.03 * dS * dS + (-1.2) * dt / 86400.0
    ra = priced(book, ivs)
    rb = priced(NS(**dict(vars(book), vega=None)), ivs)
    rc = priced(book, ivs, on=False)
    rd = priced(book, None)
    exp_a = r205 + 0.1 * 100.0 * (-0.008) * dS
    exp_b = r205 + 0.09 * 100.0 * (-0.008) * dS
    lim_ok = all(x.limit is not None and x.limit < x.ask_cap - 1e-9 for x in (ra, rb, rc))
    check("V4 price_row: m* = r205's + chain vega x 100 x beta x dS; no chain vega -> vega_bs; ARMED_IV_TERM False or no "
          "slope -> r205's m* exactly; the limit stays below the projected ask; lwhy names the IV term",
          abs(ra.m_star - round(exp_a, 4)) < 1e-9 and abs(rb.m_star - round(exp_b, 4)) < 1e-9
          and abs(rc.m_star - round(r205, 4)) < 1e-9 and rc.iv_term == 0.0 and abs(rd.m_star - round(r205, 4)) < 1e-9
          and abs(ra.iv_term - 0.1 * 100.0 * (-0.008) * dS) < 1e-12 and lim_ok and "IV term" in (ra.lwhy or ""),
          f"a {ra.m_star} vs {exp_a:.4f} | b {rb.m_star} vs {exp_b:.4f} | off {rc.m_star} none {rd.m_star} vs "
          f"{r205:.4f} | lim {[(x.limit, x.ask_cap) for x in (ra, rb, rc)]} | {ra.lwhy}")
    # ── V5 build_matrix ──────────────────────────────────────────────────────────────────────────────────────────────
    os_, us = tape()
    store(os_, us)
    calls = []
    real = RP.iv_slope

    def spy(c, now, db_path=None):
        calls.append(getattr(c, "symbol", ""))
        return real(c, now, db_path)
    RP.iv_slope = spy
    CAP.msgs.clear()
    try:
        u = round(u_path(T0), 2)
        cons = [contract()]
        ch = OptionsChain(underlying=SYM, expiry="2026-12-18", spot_price=u, calls=cons, puts=[])
        RP.time = NS(time=lambda: T0, monotonic=lambda: T0, sleep=lambda s: None)
        m, why = RP.build_matrix(name="RunawayContinuation", chain=ch, direction="long", tp50=u - 0.5, boundary=u - 2.0,
                                 band=1.0, price_now=u, now=T0, seen_bar_end=int(T0 // 60) * 60,
                                 sigma={"realised": 0.2, "implied": None, "used": 0.2, "n": 30, "drift": 0.0})
    finally:
        RP.iv_slope = real
        import time as _t
        RP.time = _t
    priced_rows = [r for r in (m.rows if m else []) if r.contract is not None and r.cells]
    bad_cells = []
    for r in priced_rows:                                       # each cell: Vega x dIV = 0.1 x 100 x beta x (S_d - u_q)
        for c in r.cells.values():
            if c.limit is None:
                continue
            if not hasattr(c, "iv_term") or not hasattr(c, "d_iv"):
                bad_cells.append((r.S, "no field"))
            elif abs(c.iv_term - 0.1 * 100.0 * c.d_iv) > 1e-12:
                bad_cells.append((r.S, c.iv_term, c.d_iv))
    far = [r for r in priced_rows if abs(r.S - m.S0) > 0.1] if m else []
    signs = [r.cells[0.0].iv_term * (r.S - m.S0) > 0 for r in far if r.cells.get(0.0) is not None]
    cells_ok = bool(priced_rows) and not bad_cells and bool(signs) and all(signs)
    line = RP._ivs_line(m) if m else ""
    check("V5 build_matrix: ONE iv_slope per distinct contract per build; every priced cell carries its IV term (chain "
          "vega x 100 x dIV; above the price it adds on this tape's positive slope); the "
          "ARMED line's IV note names the slope, t^2, n and IV",
          m is not None and calls == [OCC] and cells_ok and "dIV/dS" in line and "t^2" in line and "IV 0." in line,
          f"why {why} calls {calls} bad {bad_cells[:3]} signs {signs[:5]} line {line}")
    # ── V6 read_book ─────────────────────────────────────────────────────────────────────────────────────────────────
    store(os_, us, vega=0.0968, iv=0.494)
    b1 = LE.read_book(SS, SYM, T0)
    store(os_, us, schema_greeks=False)
    b2 = LE.read_book(SS, SYM, T0)
    check("V6 read_book: the chain row's vega / iv ride along; a chain_marks without them -> the same book, vega / iv None",
          b1 is not None and abs(b1.vega - 0.0968) < 1e-12 and abs(b1.iv - 0.494) < 1e-12 and b2 is not None
          and b2.vega is None and b2.iv is None and (b1.bid, b1.ask, b1.q_rx) == (b2.bid, b2.ask, b2.q_rx),
          f"{b1} | {b2}")
    # ── V7 no key ────────────────────────────────────────────────────────────────────────────────────────────────────
    keyed = [f for f in ("config.py", "configure.sh", "docs/ENV.md")
             if os.path.exists(os.path.join(ROOT, f)) and "ARMED_IV_TERM" in open(os.path.join(ROOT, f)).read()]
    check("V7 ARMED_IV_TERM is a module constant (True), no config / env / configure.sh key",
          RP.ARMED_IV_TERM is True and not keyed, f"{RP.ARMED_IV_TERM} {keyed}")
    # ── V8 the fire path ─────────────────────────────────────────────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "tests", "check_armed_fire.py")).read()
    need = ['("RP", "iv_slope")', '("RP", "iv_points_fit")', '("RP", "iv_term")', '("FO", "implied_vol")']
    check("V8 tests/check_armed_fire F2 spies the IV term's calls (iv_slope / iv_points_fit / iv_term / implied_vol) on "
          "the fire path", all(n in src for n in need), f"{[n for n in need if n not in src]}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    rc = main()
    print("FAILED: " + ", ".join(FAILED) if FAILED else "ALL PASS")
    sys.exit(rc)
