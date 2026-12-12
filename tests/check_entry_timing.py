#!/usr/bin/env python3
"""
tests/check_entry_timing.py — v5.3
v5.3  2026-12-12  OTV5 r192 (REC.3; record only) — RE-POINTED, none dropped. T1: trades has one more record-only column
      (exit_fill_ids, r192): the store is 123 = r167's 109 + these 13 + R192_ADDED (1), the r167-shape store is built
      without all 14 and gains them. T3 / T7: entry_mark_at_fire / entry_bid_at_fire / entry_ask_at_fire are now the
      FILLING order's quote (REC-20261202-5 + REC-20261204-2): T3's O2 posted on 3.43 / 3.45 -> 3.44 / 3.43 / 3.45,
      slippage 0.00 (was the tick's 3.45 / 3.40 / 3.50 and -0.01); T7's O7 (3.43 / 3.45) -> slippage -0.01 (was -0.02
      against the fire's 3.45). T9 also asserts the real _execute_exit writes FillResult.fill_ids to exit_fill_ids (a
      paper result none). Every other assertion unchanged; tests/check_record_fills.py gates the new behaviour.
v5.2  2026-12-04  OTV5 r181 (PAPER.1) — this check's paper fixtures pin the pre-r181 INSTANT paper fill
      (execution/paper_fill.INSTANT = True, set right after the sys.path insert): since r181 a paper order fills only
      when the market reaches its price (tests/check_paper_strict.py). Every assertion is unchanged.
v5.1  2026-12-04  OTV5 r178 (MARK.2) — the LADDER is pinned for this check (execution/mark_order.PLAN_MODULE = {}): its Runaway / PARK records now post rapid mark orders by their plan files (PRICING = "mark"); the mechanics pinned here are the ladder plans' and every assertion is unchanged. The mark path: tests/check_mark_rapid.py.
v5.0  2026-11-30  OTV5 r168 (FILL.5; REC-20261130-7) — new. THE ENTRY IS TIMED AND ITS BROKER IDS ARE KEPT, RECORD ONLY.
      The exit side has been timed since N.5 (exit_submit_ts .. exit_mark_at_trigger); the entry side was not, and no
      broker fill id was stored anywhere (~/reviews/cash_test_20261204/DATA_AUDIT_20261130.md). The operator,
      2026-11-30: "Yes to all. And if our fill rate & timing are eroding P&L it will be a top priority to improve it."
DRIVEN THROUGH THE REAL PATH: EntryEngine.enter -> _place_single_leg -> the real order_guard, buying_power,
ladder_registry, entry_ladder, tick_size and order_confirm.confirm_order_fill against tests/broker_harness (every broker
method counted; fills carry broker fill ids) -> the real _book_fill -> the real TradeLogger on a scratch trades.db. The
monotonic clock is fake (it moves only when the code sleeps or the test advances it), so latencies are exact.
  T1  SCHEMA: a fresh store has the thirteen columns with their types and NO default (122 columns = r167's 109 + 13); a
      store in r167's shape (109 columns, one row) gains them at boot, the row reads NULL in each, nothing else changes
  T2  PAPER: enter() books entry_fire_ts, entry_submit_ts == entry_fill_ts, entry_ladder_steps 1, the signal's mark and
      the contract's bid / ask at the fire, entry_slippage = entry_premium - mark, latencies >= 0; entry_fill_ids,
      entry_order_events and exit_order_id NULL; ZERO broker calls
  T3  LIVE, one call, two rungs (3.43 refused, 3.44 fills, fill id F-O2-1): entry_ladder_steps 2, two events with the
      broker order ids O1 / O2, their limits and outcomes, entry_fill_ids ["F-O2-1"], order_id O2, entry_latency_ms =
      the fake clock's fire-to-fill, entry_submit_latency_ms <= it, entry_slippage = 3.44 - 3.45 (the tick's mark)
  T4  LIVE, a walk across two enter() calls 15 s apart (the mark rung refused, then re-offered and filled): ONE fire
      (the first call's), three rungs, the latency from the first call; a walk idle past PIN_IDLE_S starts a new fire
  T5  ZERO CHANGE TO THE ORDER: T3's scenario with the ledger switched off makes exactly the same broker calls in the
      same order, the same posts and the same (price, order id, qty); with a ledger that RAISES on every access the
      entry books the same row, the thirteen columns NULL
  T6  a booking with no ledger entry (a direct _book_fill: the shape of an ADOPTED row) writes none of the entry columns
  T7  the order guard's late booking (_suspect_booking's closure) carries the walk's submit, rung count and events; no
      fill ids (the guard reads none); the fill instant is the booking's
  T8  order_confirm.fill_ids_of: the basis legs' fill ids in leg order, another leg's excluded, none -> None, an
      unreadable order -> None; EntryFill.fill_ids defaults to None
  T9  exit_order_id: TradeLogger.set_exit_order_id writes a live id and refuses None / ""; the REAL
      PositionManager._execute_exit writes FillResult.order_id after a confirmed close, and a paper FillResult (no order
      id) leaves it NULL
  T10 the warehouse push: warehouse/s3_push.push_trades exports a booked live row with every new column in the record
Born red on r167 (sandbox 43daffc: no columns, no ledger, no fill_ids_of, no set_exit_order_id) at T1-T10 (T5's harness
needs the ledger). Mutants (tools/mutants.py in the build, each red): the columns dropped at _book_fill (T2 T3), the fill
ids dropped (T3), exit_order_id not written (T9), every enter() a new fire (T4), rungs not counted (T3 T4), a broker call
per rung (T5), the exit_order_id column not added (T1 + check_column_writers W1).
Run:  OT_INSTRUMENT=QQQ python3 tests/check_entry_timing.py
"""
import datetime as _dt
import json
import logging
import os
import sqlite3
import sys
import tempfile
import time as _real_time
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# r178 (MARK.2): this check pins the LADDER-plan mechanics; Runaway / PARK now post rapid mark orders by their plan files
# (tests/check_mark_rapid.py). An empty PLAN_MODULE prices every strategy by the ladder, as before r178.
import execution.mark_order as _MO178
_MO178.PLAN_MODULE = {}
sys.path.insert(0, os.path.join(ROOT, "tests"))
import execution.paper_fill as _PF181                         # r181 (PAPER.1): this check's paper fixture pins
_PF181.INSTANT = True                                           # the pre-r181 instant paper fill (every assertion unchanged)
_TD = tempfile.mkdtemp(prefix="check_entry_timing.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
               ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws"), ("OT_ALERT_SPOOL", "spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "QQQ"
FAILED = []

NEW = ("entry_fire_ts", "entry_submit_ts", "entry_fill_ts", "entry_latency_ms", "entry_submit_latency_ms",
       "entry_ladder_steps", "entry_mark_at_fire", "entry_bid_at_fire", "entry_ask_at_fire", "entry_slippage",
       "entry_fill_ids", "entry_order_events", "exit_order_id")
TYPES = {"entry_fire_ts": "TEXT", "entry_submit_ts": "TEXT", "entry_fill_ts": "TEXT", "entry_latency_ms": "INTEGER",
         "entry_submit_latency_ms": "INTEGER", "entry_ladder_steps": "INTEGER", "entry_mark_at_fire": "REAL",
         "entry_bid_at_fire": "REAL", "entry_ask_at_fire": "REAL", "entry_slippage": "REAL", "entry_fill_ids": "TEXT",
         "entry_order_events": "TEXT", "exit_order_id": "TEXT"}
R167_COLUMNS = 109           # r165's 108 + r166's park_stop_level
R192_ADDED = ("exit_fill_ids",)   # r192 (REC.3): one more record-only trades column, after these 13
ENTRY_COLS = NEW[:-1]

try:
    import config                                               # noqa: E402,F401
    from execution import entry_engine as EE                    # noqa: E402
    from execution import order_confirm as OC                   # noqa: E402
    from execution import ladder_registry as LR                 # noqa: E402
    from execution import order_guard as OG                     # noqa: E402
    from execution import buying_power as BP                    # noqa: E402
    from execution import tick_size as TS                       # noqa: E402
    from database import trade_logger as TLM                    # noqa: E402
    from data.options_chain import OptionContract               # noqa: E402
    from risk.risk_manager import SizingResult                  # noqa: E402
    from broker_harness import MisbehavingBroker, bind          # noqa: E402
    from utils import blind_reacquire as BR                     # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable under {sys.executable}: {type(exc).__name__}: {exc}")
    sys.exit(2)

from zoneinfo import ZoneInfo                                   # noqa: E402
_ET = ZoneInfo("America/New_York")
OCC, STREAM = "QQQ   261130P00606000", ".QQQ261130P606"
BASE = _dt.datetime(2026, 11, 30, 10, 0, 0, tzinfo=_ET)


class Clock:
    def __init__(self):
        self.t, self.market, self.sleeps = 0.0, None, 0

    def monotonic(self):
        return self.t

    def time(self):
        return _real_time.time()

    def sleep(self, s):
        self.sleeps += 1
        if self.sleeps > 5000:
            raise RuntimeError("fake clock: runaway sleep loop")
        self.t += max(0.0, float(s))
        if self.market is not None:
            self.market.step(self.t)


CLOCK = Clock()


def _feed():
    c = sqlite3.connect(os.environ["OT_FEED_DB"])
    c.execute("CREATE TABLE IF NOT EXISTS chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, "
              "delta REAL, gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
    return c


def set_quote(bid, ask):
    c = _feed()
    c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch) VALUES (?,?,?,?)",
              (STREAM, bid, ask, _real_time.time()))
    c.commit()
    c.close()


class Broker(MisbehavingBroker):
    """Every broker method call, in order; every fill carries a broker fill id F-<order>-<n>."""

    def __init__(self):
        super().__init__()
        self.calls = []

    def fill(self, oid, price, qty=None):
        super().fill(oid, price, qty)
        for lg in self.order(oid).legs:
            for n, f in enumerate(lg.fills, 1):
                if not hasattr(f, "fill_id"):
                    f.fill_id = f"F-{oid}-{n}"

    async def place_order(self, session, order, dry_run=False):
        self.calls.append("place_order")
        return await super().place_order(session, order, dry_run)

    async def get_order(self, session, oid):
        self.calls.append("get_order")
        return await super().get_order(session, oid)

    async def get_live_orders(self, session):
        self.calls.append("get_live_orders")
        return await super().get_live_orders(session)

    async def delete_order(self, session, oid):
        self.calls.append("delete_order")
        return await super().delete_order(session, oid)

    async def get_positions(self, session, **kw):
        self.calls.append("get_positions")
        return await super().get_positions(session, **kw)

    async def get_balances(self, session, currency="USD"):
        self.calls.append("get_balances")
        return await super().get_balances(session, currency)


class FillNth:
    """A market that fills the working order whose id is in `fill_ids_at` at its own limit; nothing else fills."""

    def __init__(self, broker, oids):
        self.b, self.oids = broker, set(oids)

    def step(self, t):
        for oid in self.b.working():
            if oid in self.oids:
                self.b.fill(oid, abs(float(self.b.order(oid).price)))


def _setup():
    CLOCK.t, CLOCK.sleeps, CLOCK.market = 0.0, 0, None
    OC.time = CLOCK
    EE.time = CLOCK
    EE.now_et = lambda: BASE + _dt.timedelta(seconds=CLOCK.t)
    EE.entries_open = lambda: True
    BR.hold = lambda *a, **k: ""
    EE._hb_touch = lambda note="", *a, **k: True
    EE.EntryEngine._page_if_working = staticmethod(lambda fill, what: None)
    EE.EntryEngine._window_open = staticmethod(lambda name: (True, ""))
    OG._page = lambda text: None
    OG.reset(boot_clean=True)
    BP.reset()
    LR.reset_all()
    EE._PINS.clear()
    EE._TIMING.clear()
    EE._FILLED.clear()
    TS.cache_venue_rule("QQQ", [SimpleNamespace(threshold=None, value=0.01)])
    c = _feed()
    c.execute("DELETE FROM chain_marks")
    c.commit()
    c.close()


def contract(bid=3.40, ask=3.50):
    c = OptionContract(symbol=OCC, underlying="QQQ", expiry="2026-11-30", option_type="P", strike=606.0,
                       bid=bid, ask=ask, mark=round((bid + ask) / 2, 4), streamer_symbol=STREAM)
    c.quote_epoch = _real_time.time() - 4.0
    return c


def signal(c=None):
    c = c or contract()
    return SimpleNamespace(contract=c, strike=c.strike, expiry=c.expiry, entry_premium=c.mark,
                           strategy_name="RunawayContinuation", setup_type="runaway", direction="short",
                           option_side="put", underlying_entry=600.0, underlying_stop=602.0, underlying_target=595.0,
                           vix_at_signal=18.0, is_fed_day=False, notes="", orb_range_high=0.0, orb_range_low=0.0,
                           stop_premium=lambda: 2.5, trail_activation_premium=lambda: 4.0, target_premium=lambda: 6.0)


def row(tid):
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    c.row_factory = sqlite3.Row
    r = c.execute("SELECT * FROM trades WHERE trade_id=?", (tid,)).fetchone()
    c.close()
    return dict(r) if r else {}


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name.split()[0])


for _n in ("execution.entry_engine", "execution.order_confirm", "execution.order_guard", "execution.tick_size",
           "execution.buying_power", "data.options_chain", "database.trade_logger", "risk.risk_manager",
           "execution.position_manager"):
    logging.getLogger(_n).setLevel(logging.CRITICAL)


def _guard(fn, label):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{label} raised", False, f"{type(exc).__name__}: {exc}")


def _make_sizing(n=1):
    import inspect
    params = inspect.signature(SizingResult).parameters
    kw = {}
    for name, p in params.items():
        if name == "contracts":
            kw[name] = n
        elif p.default is inspect.Parameter.empty:
            kw[name] = 0 if p.annotation in (int, float, "int", "float") else None
    return SizingResult(**kw)


# ── T1 schema ───────────────────────────────────────────────────────────────────────────────────────────────────────
def t1():
    fresh = os.path.join(_TD, "t1_fresh.db")
    TLM.TradeLogger(fresh)
    c = sqlite3.connect(fresh)
    info = {r[1]: (r[2], r[4]) for r in c.execute("PRAGMA table_info(trades)")}
    c.close()
    bad = [k for k in NEW if info.get(k) != (TYPES[k], None)]
    ok_fresh = not bad and len(info) == R167_COLUMNS + len(NEW) + len(R192_ADDED)
    # a store in r167's shape: the fresh store minus the thirteen
    old = os.path.join(_TD, "t1_old.db")
    keep = [k for k in info if k not in NEW and k not in R192_ADDED]
    c = sqlite3.connect(fresh)
    ddl = c.execute("SELECT sql FROM sqlite_master WHERE name='trades'").fetchone()[0]
    c.close()
    c = sqlite3.connect(old)
    c.execute(ddl)
    for k in NEW + R192_ADDED:
        try:
            c.execute(f"ALTER TABLE trades DROP COLUMN {k}")
        except sqlite3.OperationalError:
            pass
    c.execute("INSERT INTO trades (trade_id, strategy, entry_premium, order_id) VALUES ('old1', 'PARK', 2.0, 'O-OLD')")
    c.commit()
    n_before = len(list(c.execute("PRAGMA table_info(trades)")))
    c.close()
    TLM.TradeLogger(old)
    c = sqlite3.connect(old)
    c.row_factory = sqlite3.Row
    cols = [r[1] for r in c.execute("PRAGMA table_info(trades)")]
    r = dict(c.execute("SELECT * FROM trades WHERE trade_id='old1'").fetchone())
    c.close()
    ok_old = (n_before == R167_COLUMNS and set(NEW) <= set(cols)
              and len(cols) == R167_COLUMNS + len(NEW) + len(R192_ADDED)
              and all(r[k] is None for k in NEW) and r["order_id"] == "O-OLD" and r["entry_premium"] == 2.0
              and set(keep) <= set(cols))
    check("T1 a fresh store has the 13 columns (types, NO default; 122 = 109 + 13); an r167-shape store gains them, "
          "its row NULL in each", ok_fresh and ok_old,
          f"bad {bad} fresh={len(info)} old {n_before}->{len(cols)} row {[(k, r.get(k)) for k in NEW if r.get(k)]}")


# ── T2 paper ────────────────────────────────────────────────────────────────────────────────────────────────────────
def t2():
    _setup()
    b = Broker()
    with bind(b, EE):
        set_quote(3.43, 3.45)
        rec = EE.EntryEngine(paper_trading=True).enter(signal(), _make_sizing(2))
    r = row(rec["trade_id"]) if rec else {}
    probs = []
    if not r:
        probs.append("no row")
    else:
        if not r["entry_fire_ts"] or not r["entry_submit_ts"] or r["entry_submit_ts"] != r["entry_fill_ts"]:
            probs.append(f"ts {r['entry_fire_ts']} {r['entry_submit_ts']} {r['entry_fill_ts']}")
        if r["entry_ladder_steps"] != 1:
            probs.append(f"steps {r['entry_ladder_steps']}")
        if (r["entry_mark_at_fire"], r["entry_bid_at_fire"], r["entry_ask_at_fire"]) != (3.45, 3.40, 3.50):
            probs.append(f"at fire {r['entry_mark_at_fire']} {r['entry_bid_at_fire']} {r['entry_ask_at_fire']}")
        if r["entry_slippage"] is None or abs(r["entry_slippage"] - (r["entry_premium"] - 3.45)) > 1e-9:
            probs.append(f"slippage {r['entry_slippage']} premium {r['entry_premium']}")
        if not (isinstance(r["entry_latency_ms"], int) and r["entry_latency_ms"] >= 0
                and r["entry_submit_latency_ms"] == 0):
            probs.append(f"latency {r['entry_latency_ms']} / {r['entry_submit_latency_ms']}")
        if any(r[k] is not None for k in ("entry_fill_ids", "entry_order_events", "exit_order_id")):
            probs.append("broker ids on a paper row")
        if r["paper_trade"] != 1 or not str(r["order_id"]).startswith("PAPER-"):
            probs.append(f"paper_trade {r['paper_trade']} order_id {r['order_id']}")
    if b.calls:
        probs.append(f"broker calls {b.calls}")
    check("T2 PAPER: fire / submit == fill / 1 step / mark + bid / ask at the fire / slippage; no broker ids; ZERO broker "
          "calls", not probs, "; ".join(probs))


# ── T3 live, one call, two rungs ────────────────────────────────────────────────────────────────────────────────────
def _live_two_rungs(ledger=True, raising=False):
    _setup()
    saved = {}
    if not ledger:
        for m in ("_timing_fire", "_timing_rung", "_timing_outcome", "_timing_end"):
            saved[m] = EE.EntryEngine.__dict__[m]
            setattr(EE.EntryEngine, m, lambda self, *a, **k: None)
        saved["_timing_columns"] = EE.EntryEngine.__dict__["_timing_columns"]
        EE.EntryEngine._timing_columns = lambda self, *a, **k: {}
    if raising:
        class _Boom(dict):
            def __getattribute__(self, n):
                raise RuntimeError("ledger down")
        saved["T"], saved["F"] = EE._TIMING, EE._FILLED
        EE._TIMING, EE._FILLED = _Boom(), _Boom()
    b = Broker()
    try:
        with bind(b, EE):
            set_quote(3.43, 3.45)
            CLOCK.market = FillNth(b, {"O2"})
            eng = EE.EntryEngine(paper_trading=False)
            CLOCK.t = 100.0
            rec = eng.enter(signal(), _make_sizing(1))
    finally:
        for m, f in saved.items():
            if m == "T":
                EE._TIMING = f
            elif m == "F":
                EE._FILLED = f
            else:
                setattr(EE.EntryEngine, m, f)
    return rec, b


def t3():
    rec, b = _live_two_rungs()
    r = row(rec["trade_id"]) if rec else {}
    probs = []
    if not r:
        probs.append("no row")
    else:
        ev = json.loads(r["entry_order_events"] or "[]")
        if r["entry_ladder_steps"] != 2 or [e[1] for e in ev] != ["O1", "O2"] or [e[2] for e in ev] != [3.43, 3.44]:
            probs.append(f"steps {r['entry_ladder_steps']} events {ev}")
        if ev and not (str(ev[0][5]).startswith("not filled") and "confirmed fill" in str(ev[-1][5])):
            probs.append(f"outcomes {[e[5] for e in ev]}")
        if ev and [e[3:5] for e in ev] != [[3.43, 3.45], [3.43, 3.45]]:
            probs.append(f"event quotes {[e[3:5] for e in ev]}")
        if json.loads(r["entry_fill_ids"] or "null") != ["F-O2-1"] or r["order_id"] != "O2":
            probs.append(f"fill ids {r['entry_fill_ids']} order_id {r['order_id']}")
        lat, sub = r["entry_latency_ms"], r["entry_submit_latency_ms"]
        if not (isinstance(lat, int) and isinstance(sub, int) and 0 < sub <= lat):
            probs.append(f"latency {lat} submit {sub}")
        if (r["entry_mark_at_fire"], r["entry_bid_at_fire"], r["entry_ask_at_fire"]) != (3.44, 3.43, 3.45):   # r192: the filling order (O2)
            probs.append(f"at fire {r['entry_mark_at_fire']} {r['entry_bid_at_fire']} {r['entry_ask_at_fire']}")
        if r["entry_slippage"] is None or abs(r["entry_slippage"] - 0.0) > 1e-9 or r["entry_premium"] != 3.44:   # r192
            probs.append(f"slippage {r['entry_slippage']} premium {r['entry_premium']}")
        if not (r["entry_fire_ts"] <= r["entry_submit_ts"] <= r["entry_fill_ts"]) or r["paper_trade"] != 0:
            probs.append(f"order {r['entry_fire_ts']} {r['entry_submit_ts']} {r['entry_fill_ts']}")
        if r["exit_order_id"] is not None:
            probs.append("exit_order_id set at entry")
    if EE._TIMING or EE._FILLED:
        probs.append(f"ledger not emptied {list(EE._TIMING)} {list(EE._FILLED)}")
    check("T3 LIVE one call, two rungs: steps 2, events O1 / O2 with limits + outcomes, fill id F-O2-1, latencies, "
          "slippage 0.00 vs the FILLING order's mark (r192)", not probs, "; ".join(probs))


# ── T4 live walk across two calls; idle restarts the fire ───────────────────────────────────────────────────────────
def t4():
    _setup()
    b = Broker()
    probs = []
    with bind(b, EE):
        set_quote(3.43, 3.45)
        CLOCK.market = FillNth(b, {"O3"})
        eng = EE.EntryEngine(paper_trading=False)
        CLOCK.t = 1000.0
        first = eng.enter(signal(), _make_sizing(1))           # 3.43, 3.44 refused: the mark-rung stop
        t_fire = CLOCK.t
        key = eng._timing_key(signal())
        fire_ts = (EE._TIMING.get(key) or {}).get("fire_ts")
        fire_mono = (EE._TIMING.get(key) or {}).get("fire_mono")
        CLOCK.t += 15.0
        second = eng.enter(signal(), _make_sizing(1))          # the mark rung re-offered: O3 fills
    r = row(second["trade_id"]) if second else {}
    if first is not None or not r:
        probs.append(f"first {first} second row {bool(r)}")
    else:
        ev = json.loads(r["entry_order_events"] or "[]")
        if r["entry_fire_ts"] != fire_ts or r["entry_ladder_steps"] != 3 or [e[1] for e in ev] != ["O1", "O2", "O3"]:
            probs.append(f"fire {r['entry_fire_ts']} vs {fire_ts}; steps {r['entry_ladder_steps']}; events {ev}")
        if fire_mono != 1000.0 or r["entry_latency_ms"] < 15000:
            probs.append(f"fire_mono {fire_mono} latency {r['entry_latency_ms']} (t_fire {t_fire})")
    # idle: a walk with no enter() for longer than PIN_IDLE_S is a new fire
    _setup()
    eng = EE.EntryEngine(paper_trading=False)
    s = signal()
    CLOCK.t = 50.0
    eng._timing_fire(s)
    k = eng._timing_key(s)
    CLOCK.t = 50.0 + EE.PIN_IDLE_S - 1
    eng._timing_fire(s)
    same = EE._TIMING[k]["fire_mono"] == 50.0
    CLOCK.t = EE._TIMING[k]["seen"] + EE.PIN_IDLE_S + 1
    eng._timing_fire(s)
    renewed = EE._TIMING[k]["fire_mono"] == CLOCK.t
    pk = EE.EntryEngine(paper_trading=True)._timing_key(s)
    if not (same and renewed and pk != k and pk.startswith("P|") and k.startswith("L|")):
        probs.append(f"idle: same {same} renewed {renewed} keys {k} {pk}")
    check("T4 LIVE walk over two calls: one fire (the first call's), 3 rungs, latency >= 15 s; idle > PIN_IDLE_S starts a "
          "new fire; paper and live walks never share an entry", not probs, "; ".join(probs))


# ── T5 zero change to the order ─────────────────────────────────────────────────────────────────────────────────────
def t5():
    a_rec, a = _live_two_rungs(ledger=True)
    b_rec, b = _live_two_rungs(ledger=False)
    c_rec, c = _live_two_rungs(ledger=True, raising=True)

    def shape(rec):
        return (rec or {}).get("entry_premium"), (rec or {}).get("order_id"), (rec or {}).get("contracts")
    same = (a.calls == b.calls == c.calls and a.placed_prices == b.placed_prices == c.placed_prices
            and shape(a_rec) == shape(b_rec) == shape(c_rec) == (3.44, "O2", 1))
    rc = row(c_rec["trade_id"]) if c_rec else {}
    nulls = bool(rc) and all(rc.get(k) is None for k in NEW)
    rb = row(b_rec["trade_id"]) if b_rec else {}
    ra = row(a_rec["trade_id"]) if a_rec else {}
    other = [k for k in ra if k not in NEW and k not in ("trade_id", "entry_time") and ra.get(k) != rb.get(k)]
    check("T5 ZERO CHANGE TO THE ORDER: ledger on / off / raising -> the same broker calls, posts and fill; a raising "
          "ledger books the row with the 13 columns NULL; every other column equal", same and nulls and not other,
          f"calls {a.calls == b.calls} {a.calls == c.calls} posts {a.placed_prices} {b.placed_prices} "
          f"{c.placed_prices} fills {shape(a_rec)} {shape(b_rec)} {shape(c_rec)} nulls {nulls} other {other}")


# ── T6 direct _book_fill (the ADOPTED shape) ────────────────────────────────────────────────────────────────────────
def t6():
    _setup()
    rec = EE.EntryEngine(paper_trading=False)._book_fill(signal(), 3.44, "O-DIRECT", 1, 1)
    r = row(rec["trade_id"])
    check("T6 a booking with no ledger entry writes none of the entry columns (NULL)",
          bool(r) and all(r[k] is None for k in NEW), f"{[(k, r.get(k)) for k in NEW if r.get(k) is not None]}")


# ── T7 the order guard's late booking ───────────────────────────────────────────────────────────────────────────────
def t7():
    _setup()
    eng = EE.EntryEngine(paper_trading=False)
    s = signal()
    CLOCK.t = 10.0
    eng._timing_fire(s)
    CLOCK.t = 11.0
    eng._timing_rung(s, "O7", 3.43, 3.43, 3.45)
    eng._timing_outcome(s, SimpleNamespace(filled=False, net_price=None, detail="deadline; cancel unconfirmed"))
    CLOCK.t = 40.0
    key = LR.intent_key(OCC, "open", "single")
    booking = eng._suspect_booking(s, 1, OCC, key, EE._pin_id(s))
    rec = booking["fn"](3.43, 1, "O7")
    r = row(rec["trade_id"])
    ev = json.loads(r.get("entry_order_events") or "[]")
    ok = (r.get("entry_ladder_steps") == 1 and [e[1] for e in ev] == ["O7"] and r.get("entry_fill_ids") is None
          and r.get("entry_latency_ms") == 30000 and r.get("entry_submit_latency_ms") == 29000
          and r.get("entry_slippage") is not None and abs(r.get("entry_slippage") - (-0.01)) < 1e-9   # r192: O7's mark
          and "order guard" in str(r.get("notes")))
    check("T7 the order guard's late booking carries the walk's submit, 1 rung, the O7 event; no fill ids; fill = "
          "the booking instant (latency 30 000 ms, submit 29 000 ms)", ok,
          f"{ {k: r.get(k) for k in NEW} } notes {r.get('notes')}")


# ── T8 fill_ids_of ──────────────────────────────────────────────────────────────────────────────────────────────────
def t8():
    F = lambda i: SimpleNamespace(fill_id=i, quantity=1, fill_price=1.0)          # noqa: E731
    placed = SimpleNamespace(legs=[SimpleNamespace(symbol="A", fills=[F("a1"), F("a2")]),
                                   SimpleNamespace(symbol="B", fills=[F("b1")]),
                                   SimpleNamespace(symbol="C", fills=[SimpleNamespace(quantity=1, fill_price=1.0)])])
    r1 = OC.fill_ids_of(placed, [("A", 1, +1)])
    r2 = OC.fill_ids_of(placed, [("A", 1, +1), ("B", 1, -1)])
    r3 = OC.fill_ids_of(placed, [("C", 1, +1)])
    r4 = OC.fill_ids_of(object(), [("A", 1, +1)])
    r5 = OC.fill_ids_of(SimpleNamespace(legs=7), [("A", 1, +1)])
    d = OC.EntryFill(filled=False).fill_ids
    check("T8 fill_ids_of: basis legs' ids in order, others excluded, none / unreadable -> None; EntryFill default None",
          r1 == ["a1", "a2"] and r2 == ["a1", "a2", "b1"] and r3 is None and r4 is None and r5 is None and d is None,
          f"{r1} {r2} {r3} {r4} {r5} {d}")


# ── T9 exit_order_id ────────────────────────────────────────────────────────────────────────────────────────────────
def t9():
    import execution.position_manager as PM
    import execution.exit_engine as XE
    tl = TLM.get_trade_logger()
    probs = []
    base = {"trade_id": "", "strategy": "RunawayContinuation", "setup_type": "runaway", "symbol": "QQQ",
            "direction": "short", "option_side": "put", "entry_premium": 3.44, "stop_premium": 2.5,
            "target_premium": 6.0, "trail_stop": 0.0, "contracts": 1, "option_symbol": OCC, "expiry": "2026-11-30",
            "strike": 606.0, "paper_trade": 0}
    for tid in ("t9a", "t9b", "t9c"):
        tl.log_entry(dict(base, trade_id=tid))
    if not tl.set_exit_order_id("t9a", "X-1") or tl.set_exit_order_id("t9a", None) or tl.set_exit_order_id("t9a", ""):
        probs.append("set_exit_order_id returns")
    if row("t9a").get("exit_order_id") != "X-1":
        probs.append(f"t9a {row('t9a').get('exit_order_id')}")

    class _Alert:
        def __getattr__(self, n):
            return lambda *a, **k: None
    PM.get_alert_manager = lambda: _Alert()

    class _Eng:
        def __init__(self, oid):
            self.oid = oid

        def place_exit_order(self, record, reason, mark_price=None):
            return XE.FillResult(confirmed=True, fill_price=4.10, order_id=self.oid,
                                 detail="stub live fill" if self.oid else "paper simulated fill",
                                 fill_ids=(["XF-1", "XF-2"] if self.oid else None))   # r192 (REC.3)
    real = PM.get_exit_engine
    pm = PM.PositionManager(paper_trading=False)
    pm._trade_logger = tl
    try:
        for tid, oid in (("t9b", "X-77"), ("t9c", None)):
            PM.get_exit_engine = lambda paper, _o=oid: _Eng(_o)
            rec = dict(base, trade_id=tid)
            try:
                pm._execute_exit(rec, XE.ExitDecision(should_exit=True, exit_reason="target"), 4.10)
            except Exception as exc:                            # noqa: BLE001 - what follows the booking may need more
                probs.append(f"{tid} raised {type(exc).__name__}: {exc}")
    finally:
        PM.get_exit_engine = real
    rb, rc = row("t9b"), row("t9c")
    if rb.get("status") != "closed" or rb.get("exit_order_id") != "X-77":
        probs.append(f"t9b {rb.get('status')} {rb.get('exit_order_id')}")
    if json.loads(rb.get("exit_fill_ids") or "null") != ["XF-1", "XF-2"] or rc.get("exit_fill_ids") is not None:
        probs.append(f"r192 exit_fill_ids t9b {rb.get('exit_fill_ids')} t9c {rc.get('exit_fill_ids')}")
    if rc.get("status") != "closed" or rc.get("exit_order_id") is not None:
        probs.append(f"t9c {rc.get('status')} {rc.get('exit_order_id')}")
    check("T9 exit_order_id: set_exit_order_id writes / refuses None and ''; the real _execute_exit writes the confirmed "
          "close's order id; a FillResult with none leaves NULL", not probs, "; ".join(probs))


# ── T10 the warehouse push ──────────────────────────────────────────────────────────────────────────────────────────
def t10():
    import warehouse.s3_push as S3P
    rec, _b = _live_two_rungs()
    tid = rec["trade_id"] if rec else None
    TLM.get_trade_logger().log_exit(trade_id=tid, exit_price=4.0, pnl_usd=56.0, exit_reason="t10")
    TLM.get_trade_logger().set_exit_order_id(tid, "X-10")
    sent = []
    real_put = S3P.put_and_verify
    S3P.put_and_verify = lambda s3, bucket, key, body, counters=None: (sent.append((key, body)), True)[1]
    try:
        pushed, failed = S3P.push_trades(None, "scratch-bucket", os.environ["OT_TRADES_DB"], {})
    finally:
        S3P.put_and_verify = real_put
    got = {}
    for _key, body in sent:
        env = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        r = env.get("record") or {}
        if r.get("trade_id") == tid:
            got = r
    missing = [k for k in NEW if k not in got]
    ok = (bool(got) and not missing and failed == 0 and got.get("exit_order_id") == "X-10"
          and got.get("entry_ladder_steps") == 2 and json.loads(got.get("entry_fill_ids") or "null") == ["F-O2-1"])
    check("T10 s3_push.push_trades exports a booked live row with every new column (raw/trades)", ok,
          f"pushed={pushed} failed={failed} missing={missing} got={ {k: got.get(k) for k in NEW} }")


if __name__ == "__main__":
    for fn, label in ((t1, "T1"), (t2, "T2"), (t3, "T3"), (t4, "T4"), (t5, "T5"), (t6, "T6"), (t7, "T7"),
                      (t8, "T8"), (t9, "T9"), (t10, "T10")):
        _guard(fn, label)
    print("\n%s - %d failed" % ("GREEN" if not FAILED else "RED", len(FAILED)))
    if FAILED:
        print("  failed: " + ", ".join(FAILED))
    sys.exit(1 if FAILED else 0)
