#!/usr/bin/env python3
"""
tests/check_absent_inputs.py  v5.1
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): PARK's exit is the 15:45 close alone (the lock and
      the delta floor are retired). A1: an armed row on a hostile mark (NaN 0 -1 -inf inf) still exits nothing and raises
      nothing at 12:00, and the control (mark 1.10, which the lock used to exit) now HOLDS at 12:00 and exits
      park_close_15:45_ET at 15:45. A2: no delta (None '' 0 0.0 NaN -inf, and the old trigger 0.10) exits at 14:00; the
      control exits park_close_15:45_ET at 15:45. Every other check unchanged.
v5.0  2026-11-27  OTV5 r170 (GATE.11) — new. AN ABSENT, NaN, ZERO OR INFINITE INPUT NEVER DECIDES A TRADE, AND AN ARMED
      TRAIL IS NEVER BELOW ENTRY (the gauntlet class P2 `gx_numeric_absent_not_zero`, ~/reviews/otvpro/GAUNTLET.md
      Appendix A: TEST r44 "10 of 210 trail-exited fleet trades finished negative with the trail armed"; OTV4 r43 "a NaN
      ATR INVERTED the feasibility veto" / "NaN/-inf prices fired entry signals"; OTV4 r383 "chain_iv_rank recorded 0 on
      56 of 56 trades"). tests/check_stress_entry_path.py already drives the Runaway's entry on NaN ATR / price; this
      gate covers what it does not: PARK's exits, the mark the position manager hands the exits, the trail, the decay
      read, the X1 stop level (r166), sizing and the entry-contract record. Tests only: nothing a box trades changes.

  The clock is pinned through the engine's own seams (exit_engine.datetime, is_hard_close_time, now_et and
  utils.time_utils.now_et) to Fri 2026-11-27 12:00 ET (A1) and 14:00 ET (A2); every store is a scratch file.

  A1  (r245 re-pointed: see v5.1) PARK's lock, armed (+60% seen), is never read off a hostile mark: NaN, 0, -1, -inf and inf exit nothing and raise
      nothing at 12:00 ET; the control (mark 1.10 <= the 1.20 floor) exits park_lock. (The mark is always a float here:
      the position manager skips the tick on None, A3; _evaluate_park's own P&L line would raise on a None mark before
      its mark guard, unreachable from both callers, noted, not gated.)
  A2  PARK's delta floor never fires on an unread delta: None, "", 0, 0.0, NaN and -inf hold at 14:00 ET; the control
      (|delta| 0.10 <= 0.30) exits park_delta_floor
  A3  the mark the position manager hands every exit (_fetch_current_premium, a single leg priced from the chain) is
      never NaN, <= 0, infinite or 1e12: a contract quoting any of those (or None) gives None on a live box (the no-chain
      fallback stubbed empty) and the last good mark on a paper box; the control quotes 1.25 and gets 1.25
  A4  the live REST mark (_get_option_marks, the broker stubbed) drops every symbol whose mid / mark is NaN, <= 0,
      infinite or 1e12, and keeps the control at the bid / ask mid
  A5  an ARMED trail is never below entry: the REAL ExitEngine._update_trail, driven over 400 seeded random premium
      paths for a Runaway record (its own structure-trail flag) and a non-structure debit, never returns a trail stop
      below entry_premium (TEST r44's ten negative trail exits), and the floor it ratchets on (_gain_floor) is
      entry + lock x the gain over 2000 seeded (entry, peak, lock) triples, never below entry
  A6  the decay read (forced on for a non-exempt strategy) gives no reading - never a fire - when entry or mark is NaN,
      None, 0, -1, infinite or 1e12
  A7  PARK's X1 underlying stop (r166; skipped by version where _park_stop_read does not exist) never fires off an absent
      level: park_stop_level NaN, None, "", 0, -1 and "x" give no reason with a stored close that would fire a real
      level; the control level fires
  A8  sizing never hands the order a contract count on a hostile premium: NaN, None, 0, -1, inf and 1e12 through
      RiskManager.size_for on the budget, geometry and flat rules are refused (allowed False, 0 contracts) or raise -
      never allowed; an absent stop (NaN, inf, None) sizes exactly as no stop
  A9  the entry-contract record keeps an absent field ABSENT: TradeLogger.set_entry_contract with a field None stores
      NULL, never 0.0, and the executable-price reader TradeLogger._px reads NaN / inf / 0 / -1 / 1e12 / None as None

  Found while building it (NOT gated here: red on the current tree, handed back as a finding, no production change in a
  tests-only land): data/options_chain.OptionsChain.iv_rank defaults to 0.0 and nothing sets it since the uncalled
  get_iv_rank went (r119), so main._capture_entry_contract writes chain_iv_rank = 0.0 on every trade - a default wearing
  the costume of a measurement (OTV4 r383's exact shape).

Run:  python3 tests/check_absent_inputs.py   (exit 0 green, 1 red)
"""
import math
import os
import random
import sqlite3
import sys
import tempfile
from datetime import datetime as _real_dt
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_tmp = tempfile.mkdtemp(prefix="check_absent_inputs_")
os.environ.setdefault("OT_PAPER_TRADING", "1")
for _k, _f in (("OT_TRADES_DB", "trades.db"), ("OT_DERIVED_DB", "derived_store.db"), ("OT_FEED_DB", "feed_store.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_COUNTERFACTUAL_DIR", "counterfactual"),
               ("OT_SIGNAL_JOURNAL_DIR", "signal_journal"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"),
               ("OT_PLAN_STATES_FILE", "plan_states.json")):
    os.environ.setdefault(_k, os.path.join(_tmp, _f))

FAILED, RAN = [], []
NAN, INF = float("nan"), float("inf")


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


import utils.time_utils as TU                                   # noqa: E402
import execution.exit_engine as XE                              # noqa: E402
ET = TU.ET
_PIN = {"t": ET.localize(_real_dt(2026, 11, 27, 12, 0, 0))}


class _FakeDT(_real_dt):
    @classmethod
    def now(cls, tz=None):
        t = _PIN["t"]
        return t.astimezone(tz) if tz is not None else t.replace(tzinfo=None)


_saved = {(m, a): getattr(m, a) for m, a in ((XE, "datetime"), (XE, "is_hard_close_time"), (TU, "now_et"))
          if hasattr(m, a)}
if hasattr(XE, "now_et"):
    _saved[(XE, "now_et")] = XE.now_et
XE.datetime = _FakeDT
XE.is_hard_close_time = lambda *a, **k: False
TU.now_et = lambda: _PIN["t"]
if hasattr(XE, "now_et"):
    XE.now_et = lambda: _PIN["t"]


def _at(h, m):
    _PIN["t"] = ET.localize(_real_dt(2026, 11, 27, h, m, 0))


ENG = XE.ExitEngine(True)
_n = [0]


def _park(**kw):
    _n[0] += 1
    r = {"trade_id": "absent%04d" % _n[0], "strategy": "PARK", "symbol": "QQQ", "option_side": "call",
         "direction": "long", "contracts": 1, "entry_premium": 1.00, "current_delta": 0.50, "_park_seeded": 1,
         "entry_time": "2026-11-27 11:01:00"}
    r.update(kw)
    return r


def _ev_park(rec, mark):
    try:
        d = ENG._evaluate_park(rec, mark)
        return bool(d.should_exit), d.exit_reason, None
    except Exception as exc:                                    # noqa: BLE001
        return None, "", "%s: %s" % (type(exc).__name__, exc)


# ── A1 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
_at(12, 0)
bad = []
for v in (NAN, 0, 0.0, -1.0, -INF, INF):
    ex, why, err = _ev_park(_park(_park_armed=1), v)
    if ex is not False:
        bad.append("%r -> %s" % (v, err or why))
hold, _hw, _he = _ev_park(_park(_park_armed=1), 1.10)
_at(15, 45)
ex, why, err = _ev_park(_park(_park_armed=1), 1.10)
_at(12, 0)
check("A1 PARK on a hostile mark (NaN 0 -1 -inf inf) never exits or raises at 12:00; 1.10 holds at 12:00 (r245: no "
      "lock) and exits park_close_15:45_ET at 15:45",
      not bad and hold is False and ex is True and why == "park_close_15:45_ET",
      "; ".join(bad) + " | hold %s %r | control %s %r %s" % (hold, _hw, ex, why, err))

# ── A2 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
_at(14, 0)
bad = []
for v in (None, "", 0, 0.0, NAN, -INF, 0.10):
    ex, why, err = _ev_park(_park(current_delta=v), 1.30)
    if ex is not False:
        bad.append("%r -> %s" % (v, err or why))
_at(15, 45)
ex, why, err = _ev_park(_park(current_delta=0.10), 1.30)
_at(14, 0)
check("A2 no delta exits PARK at 14:00 (None '' 0 0.0 NaN -inf, and 0.10: r245 retired the delta floor); 15:45 exits "
      "park_close_15:45_ET",
      not bad and ex is True and why == "park_close_15:45_ET",
      "; ".join(bad) + " | control %s %r %s" % (ex, why, err))
_at(12, 0)

# ── A3 / A4 the mark the exits see ───────────────────────────────────────────────────────────────────────────────
import execution.position_manager as PM                         # noqa: E402


def _pm(paper):
    pm = PM.PositionManager.__new__(PM.PositionManager)
    pm.paper_trading = paper
    pm.blind_rest_marks = False
    pm._open_records = []
    pm._rest_premium = lambda rec: None
    return pm


def _chain(mark):
    c = NS(strike=600.0, mark=mark, bid=1.20, ask=1.30, theta=-0.1, delta=0.45, iv=0.2, gamma=0.01, vega=0.02,
           symbol="QQQ   261127C00600000", streamer_symbol=".QQQ261127C600", quote_epoch=0.0)
    return NS(calls=[c], puts=[], spot_price=600.0, iv_rank=0.0)


def _single(**kw):
    r = {"trade_id": "pm%04d" % random.randint(0, 9999), "strategy": "RunawayContinuation", "option_side": "call",
         "strike": 600.0, "option_symbol": "QQQ   261127C00600000", "entry_premium": 1.00, "contracts": 1}
    r.update(kw)
    return r


def _good(x):
    return x is None or (isinstance(x, float) and math.isfinite(x) and 0 < x < 1e6) or \
        (isinstance(x, int) and 0 < x < 1e6)


bad = []
for v in (NAN, 0.0, -1.0, INF, -INF, 1e12, None):
    try:
        live = _pm(False)._fetch_current_premium(_single(), _chain(v))
        paper = _pm(True)._fetch_current_premium(_single(current_premium=1.11), _chain(v))
    except Exception as exc:                                    # noqa: BLE001
        bad.append("%r -> %s: %s" % (v, type(exc).__name__, exc))
        continue
    if live is not None or paper != 1.11:
        bad.append("%r -> live %r, paper %r" % (v, live, paper))
ctl = _pm(False)._fetch_current_premium(_single(), _chain(1.25))
check("A3 the mark handed to the exits is never NaN / <=0 / inf / 1e12: live gives None, paper the last good mark; "
      "1.25 gives 1.25", not bad and ctl == 1.25, "; ".join(bad) + " | control %r" % ctl)

_fake_md = type(sys)("tastytrade.market_data")
_ROWS = []
_fake_md.get_market_data_by_type = lambda client, options=None: list(_ROWS)
_saved_md = sys.modules.get("tastytrade.market_data")
_saved_sdk = PM.sdk_result
sys.modules["tastytrade.market_data"] = _fake_md
PM.sdk_result = lambda x: x
try:
    rows = {"S_NAN": (NAN, NAN, NAN), "S_ZERO": (0.0, 0.0, NAN), "S_HUGE": (NAN, 1.0, 1e12), "S_INF": (INF, INF, 0.0),
            "S_NEG": (-1.0, -1.0, -1.0), "S_NONE": (None, None, None), "S_GOOD": (1.00, 1.10, 1.07)}
    _ROWS[:] = [NS(symbol=s, bid=b, ask=a, mark=m, last=None) for s, (b, a, m) in rows.items()]
    pm = _pm(False)
    pm.MARK_RETRY_BACKOFF_S = ()
    try:
        out = pm._get_option_marks(object(), list(rows))
        err = ""
    except Exception as exc:                                    # noqa: BLE001
        out, err = {}, "%s: %s" % (type(exc).__name__, exc)
finally:
    PM.sdk_result = _saved_sdk
    if _saved_md is not None:
        sys.modules["tastytrade.market_data"] = _saved_md
    else:
        sys.modules.pop("tastytrade.market_data", None)
check("A4 the live REST mark drops NaN / <=0 / inf / 1e12 / None symbols and keeps the control at the mid",
      not err and set(out) == {"S_GOOD"} and abs(out["S_GOOD"] - 1.05) < 1e-9, "%s %s" % (out, err))

# ── A5 the trail ─────────────────────────────────────────────────────────────────────────────────────────────────
rng = random.Random(20261127)
bad, armed = [], 0
for kind in ("RunawayContinuation", "Breakout_debit"):
    rec = {"strategy": kind if kind != "Breakout_debit" else "SomeDebit"}
    st = XE._is_structure_trail(rec)
    for path in range(200):
        eng = XE.ExitEngine(True)
        tid = "trail%s%03d" % (kind[:3], path)
        entry = round(rng.uniform(0.30, 6.0), 2)
        act = entry * (1 + rng.choice((0.0, 0.2, 0.5)))
        hard = entry * (1 - 0.25) if not st else entry * 0.80
        p = entry
        for step in range(120):
            p = max(0.01, p * math.exp(rng.gauss(0.0, 0.06)))
            try:
                t = eng._update_trail(tid, p, entry, act, hard, structure_trail=st)
            except Exception as exc:                            # noqa: BLE001
                bad.append("%s raised %s" % (tid, exc))
                break
            t = eng._trail_stops.get(tid, t) if eng._trail_active.get(tid) else t
            if t is not None:
                armed += 1
                if not st and t < entry - 1e-9:
                    bad.append("%s step %d: trail %.4f < entry %.4f (mark %.4f)" % (tid, step, t, entry, p))
                    break
for _ in range(2000):                                            # the trail's own floor, keep `lock` of the gain
    e, pk, lk = rng.uniform(0.05, 20.0), rng.uniform(0.01, 60.0), rng.choice((0.25, 0.5, 0.75, 0.85))
    g = XE._gain_floor(e, pk, lk)
    if g < e - 1e-9 or (pk > e and abs(g - (e + (pk - e) * lk)) > 1e-9):
        bad.append("_gain_floor(%.3f, %.3f, %.2f) = %.4f" % (e, pk, lk, g))
        break
check("A5 an armed trail is never below entry over 400 seeded premium paths (Runaway's own trail flag and a debit); "
      "_gain_floor keeps `lock` of the gain and never gives back entry",
      not bad and armed > 1000 and not XE._is_structure_trail({"strategy": "RunawayContinuation"}),
      "; ".join(bad[:4]) + " | armed readings %d, runaway structure_trail %s"
      % (armed, XE._is_structure_trail({"strategy": "RunawayContinuation"})))

# ── A6 the decay read ────────────────────────────────────────────────────────────────────────────────────────────
_cfg = XE._cfg
_sv = (getattr(_cfg, "DECAY_STOP", None), getattr(_cfg, "DECAY_STOP_EXEMPT", ()))
_cfg.DECAY_STOP, _cfg.DECAY_STOP_EXEMPT = True, ()
bad = []
try:
    for e, m in ((NAN, 1.0), (None, 1.0), (0, 1.0), (-1, 1.0), (INF, 1.0), (1e12, 1.0),
                 (1.0, NAN), (1.0, None), (1.0, 0), (1.0, -1), (1.0, INF), (1.0, 1e12)):
        rec = {"trade_id": "decay%r%r" % (e, m), "strategy": "SomeDebit", "entry_premium": e, "contracts": 1,
               "max_premium_seen": 3.0, "mfe_premium": 3.0}
        try:
            rd = XE.ExitEngine(True)._decay_read(rec, m)
        except Exception as exc:                                # noqa: BLE001
            bad.append("(%r, %r) raised %s" % (e, m, exc))
            continue
        if rd is not None:
            bad.append("(%r, %r) -> %s" % (e, m, {k: rd.get(k) for k in ("armed", "fired")}))
    ctl = XE.ExitEngine(True)._decay_read({"trade_id": "decayctl", "strategy": "SomeDebit", "entry_premium": 1.0,
                                           "contracts": 1, "max_premium_seen": 3.0, "mfe_premium": 3.0}, 1.2)
finally:
    _cfg.DECAY_STOP, _cfg.DECAY_STOP_EXEMPT = _sv
check("A6 the decay read gives no reading on an absent entry or mark (NaN None 0 -1 inf 1e12); the control fires",
      not bad and ctl is not None and ctl.get("fired"), "; ".join(bad[:4]) + " | control %s"
      % (None if ctl is None else ctl.get("fired")))

# ── A7 PARK's X1 stop level (r166) ───────────────────────────────────────────────────────────────────────────────
if hasattr(XE.ExitEngine, "_park_stop_read"):
    from data.candle_feed import FeedStore, feed_db_path
    fs = FeedStore(feed_db_path())
    _at(13, 0)
    bar = int(ET.localize(_real_dt(2026, 11, 27, 12, 58)).timestamp() * 1000)
    fs.upsert_candles([("QQQ", "1m", bar, 590.0, 590.5, 589.5, 590.0, 1000.0)])
    fs.commit()
    bad = []
    for v in (NAN, None, "", 0, -1.0, "x"):
        try:
            why = ENG._park_stop_read(_park(park_stop_level=v), _PIN["t"])
        except Exception as exc:                                # noqa: BLE001
            why = "raised %s" % exc
        if why:
            bad.append("%r -> %r" % (v, why))
    ctl = ENG._park_stop_read(_park(park_stop_level=595.0), _PIN["t"])
    check("A7 PARK's X1 stop never fires off an absent level (NaN None '' 0 -1 'x'); a real 595.00 level fires",
          not bad and str(ctl).startswith("park_stop"), "; ".join(bad) + " | control %r" % ctl)
    _at(12, 0)
else:
    print("  SKIP  A7 PARK's X1 stop (r166) is not in this tree - nothing to read")

# ── A8 sizing ────────────────────────────────────────────────────────────────────────────────────────────────────
from risk.risk_manager import RiskManager                       # noqa: E402

rm = RiskManager()
bad, raised = [], []
for prem in (NAN, None, 0.0, -1.0, INF, 1e12):
    for kw in ({}, {"orb_width": 1.0, "orb_stop_distance": 0.5},
               {"orb_width": 1.0, "orb_stop_distance": 0.5, "scaled": False}):
        try:
            r = rm.size_for("long_debit", premium=prem, stop_premium=0.5, **kw)
        except Exception as exc:                                # noqa: BLE001
            raised.append("%r %s" % (prem, type(exc).__name__))
            continue
        if r.allowed or int(r.contracts or 0) > 0:
            bad.append("%r %s -> allowed %s, %s contracts" % (prem, sorted(kw), r.allowed, r.contracts))
base = rm.size_for("long_debit", premium=1.0, stop_premium=0.0)
for st in (NAN, INF, None):
    r = rm.size_for("long_debit", premium=1.0, stop_premium=st)
    if (r.allowed, r.contracts) != (base.allowed, base.contracts):
        bad.append("stop %r sized %s/%s, no stop %s/%s" % (st, r.allowed, r.contracts, base.allowed, base.contracts))
check("A8 sizing never allows a contract on a hostile premium (NaN None 0 -1 inf 1e12; budget, geometry, flat); an "
      "absent stop sizes as no stop", not bad and base.allowed and base.contracts > 0,
      "; ".join(bad[:6]))
if raised:
    print("        (refused by raising, not by a SizingResult: %s)" % ", ".join(sorted(set(raised))))

# ── A9 the entry-contract record ─────────────────────────────────────────────────────────────────────────────────
from database.trade_logger import TradeLogger                   # noqa: E402

tl = TradeLogger()
con = sqlite3.connect(os.environ["OT_TRADES_DB"])
con.execute("INSERT INTO trades (trade_id, symbol, strategy, status) VALUES ('a9row', 'QQQ', 'PARK', 'open')")
con.commit()
con.close()
ok_w = tl.set_entry_contract("a9row", {"entry_delta": 0.45, "entry_gamma": None, "entry_theta": None,
                                       "entry_iv": None, "entry_bid": 1.20, "entry_ask": 1.30, "chain_iv_rank": None})
con = sqlite3.connect(os.environ["OT_TRADES_DB"])
row = con.execute("SELECT entry_delta, entry_gamma, entry_theta, entry_iv, chain_iv_rank FROM trades "
                  "WHERE trade_id='a9row'").fetchone()
con.close()
px_bad = [v for v in (NAN, INF, -INF, 0, 0.0, -1.0, 1e12, None, "x") if TradeLogger._px(v) is not None]
check("A9 set_entry_contract stores an absent field as NULL (never 0.0); _px reads NaN inf 0 -1 1e12 None 'x' as None",
      ok_w and row == (0.45, None, None, None, None) and not px_bad and TradeLogger._px(1.25) == 1.25,
      "write %s row %s px %s" % (ok_w, row, px_bad))

for (m, a), v in _saved.items():
    setattr(m, a, v)
print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
