#!/usr/bin/env python3
"""
tests/check_eod_chain_pass.py  v5.0
v5.0  2027-01-01  OTV5 r248 (EOD.4; REC-20261231-8, the operator 2026-12-31: "Build the fix tonight & deploy it") — new.
      THE 15:45-15:50 MANAGE PASS PRICES OFF A CHAIN, AND A MARK CLOSE NEVER POSTS AN UNSTAMPED (STALE) MARK.
      From 15:45 the hard-close branch ran its held-position manage pass with run_analysis(state) - no chain - so
      position_manager._fetch_current_premium unstamped the record and (paper) returned the previous tick's mark, about
      16 s old; exit_engine._post_mark's hand-built-record escape passed it straight through (no MARK.2 2 s rule),
      paper rested it on no streamer symbol and force-filled on "quote 0.00 / 0.00". Every paper PARK 15:45 close from
      11-10 was priced so; the trades row's exit_bid / exit_ask were a quote from an earlier pass.
DRIVEN THROUGH THE REAL PATHS: main.main_loop's hard-close branch (one tick, the clock pinned at 15:45:05 ET, the
chain fetcher stubbed), main.handle_hard_close, PositionManager._fetch_current_premium / flatten_all / _execute_exit,
ExitEngine.place_exit_order (_post_mark, _exit_limit, the paper strict close and paper_fill.rest, the live close loop)
on the tests/check_mark_rapid harness (fake clock, scratch feed_store.db chain_marks + quote_series, MisbehavingBroker).
  G1  the hard-close branch at 15:45:05: manage_open_position gets a chain, the SAME object flatten_all got (and the
      real run_analysis puts its chain on ctx["chain"])
  G2  a paper PARK record holding the previous pass's stash (mark 0.57) and a stored chain_marks row 0.57 / 0.65 at
      0.5 s old, priced with the chain G1's branch hands the manage pass: the close posts mark_limit 0.61, not 0.57; no
      "(bid 0.00 / ask 0.00)" line for it
  G3  _post_mark: a mark-priced record with no quote stamp but an option_symbol posts nothing and sets
      _exit_quote_stale "unpriced pass: no quote stamp"; a record with no option_symbol and a ladder-priced record keep
      the escape (the tick's mark, no stale reason)
  G4  the paper close rests on the real streamer symbol, and a stored bid at or above the limit fills it at the touch
  G5  a chain-less pass leaves no _q_bid / _q_ask / _q_iv (the trades row's exit_bid / exit_ask are NULL, not stale); a
      chain pass notes the current quote
  G6  no stranding: a LIVE PARK record whose 15:45 pass posts nothing (unstamped) still closes by 15:50 through
      flatten_all (it gets a chain), and at the 15:55 cross an unstamped record still posts its MARKET close; a
      REST-priced live pass (its read time stamped) still posts at 15:45
"""
import datetime as _dt
import logging
import os
import sqlite3
import sys
import tempfile
import time as _real_time
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_TD = tempfile.mkdtemp(prefix="check_eod_chain_pass.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"),
               ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "SOFI"
FAILED = []
RAN = []


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_mark_rapid as H                                # the harness: clock, broker, records, chain_marks
except SystemExit:
    print("NOT RUN - tests/check_mark_rapid could not import its harness")
    sys.exit(2)
XE, PP, TL, config = H.XE, H.PP, H.TL, H.config
from execution import paper_fill as PF                          # noqa: E402
from execution import position_manager as PMM                   # noqa: E402
from execution import mark_order as MO                          # noqa: E402
from data.options_chain import OptionContract, OptionsChain     # noqa: E402
import utils.time_utils as TU                                   # noqa: E402

STREAM, OCC = H.STREAM, H.OCC
DAY = (2026, 12, 30)                                            # a Wednesday, a full session
T1545 = _dt.datetime(*DAY, 15, 45, 5, tzinfo=H._ET)
T1550 = _dt.datetime(*DAY, 15, 50, 5, tzinfo=H._ET)
T1555 = _dt.datetime(*DAY, 15, 55, 5, tzinfo=H._ET)
REASON = "park_close_15:45_ET"

# ── a log capture on the exit engine (the harness silences it) ────────────────────────────────────────────────
LINES = []


class _Cap(logging.Handler):
    def emit(self, rec):
        try:
            LINES.append(rec.getMessage())
        except Exception:                                       # noqa: BLE001
            pass


_XL = logging.getLogger("execution.exit_engine")
_XL.setLevel(logging.INFO)
_XL.propagate = False
_XL.addHandler(_Cap())


def _qs_table():
    c = H._feed()
    c.execute("CREATE TABLE IF NOT EXISTS quote_series (streamer_symbol TEXT NOT NULL, ts_epoch REAL NOT NULL, "
              "event_time REAL, sequence INTEGER, time_nano_part INTEGER, bid_time REAL, bid_exchange_code TEXT, "
              "ask_time REAL, ask_exchange_code TEXT, bid_price REAL, ask_price REAL, bid_size REAL, ask_size REAL, "
              "PRIMARY KEY (streamer_symbol, ts_epoch))")
    return c


def store(bid, ask, epoch, series=True):
    H.set_quote(STREAM, bid, ask, epoch)
    if series:
        c = _qs_table()
        c.execute("INSERT OR REPLACE INTO quote_series (streamer_symbol, ts_epoch, bid_price, ask_price) VALUES "
                  "(?,?,?,?)", (STREAM, epoch, bid, ask))
        c.commit()
        c.close()


class Later:
    """CLOCK.market hook: from `at` s on the fake clock, the feed stores (bid, ask) as a quote RECEIVED then."""

    def __init__(self, at, bid, ask):
        self.at, self.q, self.done = at, (bid, ask), False

    def step(self, t):
        if not self.done and t >= self.at:
            self.done = True
            store(self.q[0], self.q[1], H.CLOCK.time())


def setup(start):
    H._setup(start)
    H.CLOCK.market = None
    c = _qs_table()
    c.execute("DELETE FROM quote_series")
    c.commit()
    c.close()
    TU.now_et = lambda: start + _dt.timedelta(seconds=H.CLOCK.t)
    XE._exit_engine = None                                      # the singleton is built per mode, per case
    LINES.clear()


def chain(bid, ask, age=0.5):
    k = OptionContract(symbol=OCC, underlying="SOFI", expiry="2026-12-04", option_type="P", strike=13.0, bid=bid,
                       ask=ask, mark=round((bid + ask) / 2, 4), streamer_symbol=STREAM, delta=-0.5, theta=-0.01,
                       iv=0.4, quote_epoch=H.CLOCK.time() - age)
    return OptionsChain(underlying="SOFI", expiry="2026-12-04", spot_price=13.0, calls=[], puts=[k])


def park_record(strategy="PARK", **kw):
    r = H.record(strategy=strategy, **kw)
    r.pop("_mark_legs", None)                                   # the previous pass's stash, no stamp this pass
    r.pop("_mark_epoch", None)
    r["current_premium"] = 0.57
    r["_exit_bid"], r["_exit_ask"] = 0.56, 0.58
    r["_q_bid"], r["_q_ask"], r["_q_iv"] = 0.56, 0.58, 0.41
    return r


def paper_rows_since(m0):
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    try:
        return [tuple(x) for x in c.execute("SELECT posted, filled, detail FROM paper_orders WHERE id > ? ORDER BY id",
                                            (m0,))]
    except sqlite3.Error:
        return []
    finally:
        c.close()


def paper_max_id():
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    try:
        return int(c.execute("SELECT COALESCE(MAX(id), 0) FROM paper_orders").fetchone()[0])
    except sqlite3.Error:
        return 0
    finally:
        c.close()


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised", False, f"{type(exc).__name__}: {exc}")


# ── G1: the real hard-close branch, one tick ────────────────────────────────────────────────────────────────
SEEN = {}


class _Stop(BaseException):
    pass


def g1():
    from utils import box_flags as BF
    BF._EFFECTIVE["flags"] = BF.load("SOFI", path=os.path.join(_TD, "NO_FLAGS"))
    import main as M
    setup(T1545)
    CH = chain(0.57, 0.65)
    SEEN.clear()
    SEEN["fetched"] = CH

    class PM:
        paper_trading = True
        blind_rest_marks = False

        def has_open_position(self):
            return True

        def get_open_records(self):
            return [{"trade_id": "G1"}]

        def flatten_all(self, reason="", chain=None, spot=None):
            SEEN["flatten"] = chain
            return []

        def manage_open_position(self, df_1m=None, chain=None, df_5m=None, vol_state=None, trend=None):
            SEEN["manage"] = chain
            SEEN["manage_called"] = True
            return True

    pm = PM()

    def ra(state, chain=None):
        SEEN["ra_chain"] = chain
        return {"chain": chain, "df_1m": None, "df_5m": None, "vol": None, "trend": None}

    class T:
        def __getattr__(self, n):
            return getattr(_real_time, n)

        @staticmethod
        def sleep(s):
            raise _Stop()

    noop = (lambda *a, **k: None)
    saved = {n: getattr(M, n) for n in (
        "_bar_grace_wait", "_touch_heartbeat", "_armed_disarm", "_apply_log_level", "_disk_watch", "is_rth",
        "handle_session_reset", "_check_blindness", "_tend_resting_entries", "_resolve_entry_suspects",
        "is_hard_close_time", "get_position_manager", "get_chain_fetcher", "get_cache", "run_analysis", "_blind_clear",
        "_paper_wall_close_pass", "_park_shadow_pass", "_runaway_depth_pass", "_fade_record_pass", "_fade_pass",
        "_preempt_step", "_hard_close_observe", "time", "now_et") if hasattr(M, n)}
    try:
        M._bar_grace_wait = lambda t: 0
        M._touch_heartbeat = noop
        M._armed_disarm = noop
        M._apply_log_level = noop
        M._disk_watch = NS(check=noop)
        M.is_rth = lambda *a, **k: True
        M.handle_session_reset = noop
        M._check_blindness = noop
        M._tend_resting_entries = noop
        M._resolve_entry_suspects = noop
        M.now_et = lambda: T1545
        M.is_hard_close_time = lambda *a, **k: TU.is_hard_close_time(T1545)
        M.get_position_manager = lambda paper=True: pm
        M.get_chain_fetcher = lambda: NS(fetch_chain=lambda: CH)
        M.get_cache = lambda: NS(get_price=lambda: 13.0)
        M.run_analysis = ra
        for n in ("_blind_clear", "_paper_wall_close_pass", "_park_shadow_pass", "_runaway_depth_pass",
                  "_fade_record_pass", "_fade_pass", "_preempt_step", "_hard_close_observe"):
            setattr(M, n, noop)
        M.time = T()
        st = NS(paper_trading=True, tick_count=0, hard_close_alerted=False, last_reconcile_slot=None)
        try:
            M.main_loop(st)
        except _Stop:
            pass
    finally:
        for n, v in saved.items():
            setattr(M, n, v)
    import inspect
    ra_src = inspect.getsource(M.run_analysis)
    check("G1 the hard-close branch at 15:45:05 (the real main_loop tick): manage_open_position gets a chain, the SAME "
          "object flatten_all got, through run_analysis(chain=)",
          SEEN.get("manage_called") and SEEN.get("flatten") is CH and SEEN.get("manage") is CH
          and SEEN.get("ra_chain") is CH and 'ctx["chain"] = chain' in ra_src,
          f"flatten={SEEN.get('flatten')!r:.40} manage={SEEN.get('manage')!r:.40} ra={SEEN.get('ra_chain')!r:.40} "
          f"called={SEEN.get('manage_called')}")


# ── G2 / G4 / G5: the paper PARK close priced with the chain the branch hands the manage pass ────────────────────
def g2():
    setup(T1545)
    CH = chain(0.57, 0.65, age=0.5)
    store(0.57, 0.65, H.CLOCK.time() - 0.5)
    handed = SEEN.get("manage")                 # the chain G1's branch handed manage_open_position (None on r247)
    rec = park_record()
    pm = PMM.PositionManager(paper_trading=True)
    pm._open_records = [rec]
    seen_rest = []
    real_rest = PF.rest

    def spy(*a, **k):
        seen_rest.append(k.get("streamer_symbol", ""))
        out = real_rest(*a, **k)
        seen_rest.append(out)
        return out

    XE._PF.rest = spy
    m0 = paper_max_id()
    try:
        H.CLOCK.market = Later(1.0, 0.62, 0.66)                 # received after the post: bid 0.62 >= the limit
        prem = pm._fetch_current_premium(rec, chain=handed)
        rec["current_premium"] = prem
        from execution.exit_engine import ExitDecision
        closed = pm._execute_exit(rec, ExitDecision(should_exit=True, exit_reason=REASON), prem)
    finally:
        XE._PF.rest = real_rest
    rows = paper_rows_since(m0)
    want = MO.mark_limit(0.57, 0.65, "sell", "SOFI")
    posted = rows[0][0] if rows else None
    zero = [ln for ln in LINES if "(bid 0.00 / ask 0.00)" in ln]
    check(f"G2 the 15:45 paper PARK close posts mark_limit {want} off the stored 0.57 / 0.65 (0.5 s old), not the "
          f"previous pass's 0.57; no '(bid 0.00 / ask 0.00)' line",
          posted is not None and abs(posted - want) < 1e-9 and abs(want - 0.61) < 1e-9 and not zero,
          f"posted={posted} want={want} rows={rows} zero={zero[:2]}")
    sym = seen_rest[0] if seen_rest else None
    out = seen_rest[1] if len(seen_rest) > 1 else None
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    tr = c.execute("SELECT status, exit_premium, exit_bid, exit_ask FROM trades WHERE trade_id = ?",
                   (rec["trade_id"],)).fetchone()
    c.close()
    check("G4 the paper close rests on the real streamer symbol, and the stored bid 0.62 (>= the limit 0.61) fills it "
          "at the touch (rule touch, not the liquid-chain force)",
          sym == STREAM and out is not None and out.filled and getattr(out, "rule", None) == PF.RULE_TOUCH
          and abs(float(out.fill_price) - 0.62) < 1e-9 and closed and tr is not None and tr[0] == "closed"
          and abs(float(tr[1]) - 0.62) < 1e-9,
          f"sym={sym!r} out={out} closed={closed} trade={tr}")
    check("G5b the booked close records THIS pass's quote (exit_bid / exit_ask 0.57 / 0.65, not the earlier 0.56 / "
          "0.58)", tr is not None and tr[2] is not None and abs(float(tr[2]) - 0.57) < 1e-9
          and abs(float(tr[3]) - 0.65) < 1e-9, f"trade={tr}")


def g3():
    setup(T1545)
    x = XE.ExitEngine(paper_trading=True)
    a = park_record()
    ra = x._post_mark(a, 0.57)
    b = park_record()
    b.pop("option_symbol", None)
    b["option_symbol"] = ""
    rb = x._post_mark(b, 0.57)
    c = park_record(strategy="BreakoutStrategy")
    rc = x._post_mark(c, 0.57)
    check("G3a a mark-priced record (PARK) with no quote stamp but an option_symbol: nothing to post, "
          "_exit_quote_stale = 'unpriced pass: no quote stamp'",
          ra is None and a.get("_exit_quote_stale") == "unpriced pass: no quote stamp", f"ret={ra} rec={a.get('_exit_quote_stale')}")
    check("G3b a record with no option_symbol (hand-built) and a ladder-priced record keep the escape: the tick's mark, "
          "no stale reason", rb == 0.57 and "_exit_quote_stale" not in b and rc == 0.57 and "_exit_quote_stale" not in c
          and XE.ExitEngine._mark_priced(b) and not XE.ExitEngine._mark_priced(c),
          f"rb={rb} rc={rc} b={b.get('_exit_quote_stale')} c={c.get('_exit_quote_stale')}")
    # the whole paper close of an unstamped PARK posts nothing (no paper order row) and leaves it open
    d = park_record()
    m0 = paper_max_id()
    res = x.place_exit_order(d, REASON, 0.57)
    check("G3c the paper close of that record posts NO order this pass (no paper_orders row) and stays open",
          not getattr(res, "confirmed", True) and paper_rows_since(m0) == [], f"res={res} rows={paper_rows_since(m0)}")


def g5():
    setup(T1545)
    pm = PMM.PositionManager(paper_trading=True)
    r = park_record()
    pm._fetch_current_premium(r, chain=None)
    gone = [k for k in ("_q_bid", "_q_ask", "_q_iv") if k in r]
    r2 = park_record()
    pm._fetch_current_premium(r2, chain=chain(0.57, 0.65))
    check("G5 a chain-less pass leaves no _q_bid / _q_ask / _q_iv (exit_bid / exit_ask NULL, never an earlier pass's); "
          "a chain pass notes the current 0.57 / 0.65",
          not gone and r2.get("_q_bid") == 0.57 and r2.get("_q_ask") == 0.65, f"left={gone} chain={r2.get('_q_bid')}/"
          f"{r2.get('_q_ask')}")


# ── G6: no stranding on a live box ──────────────────────────────────────────────────────────────────────────
def g6():
    XE.ExitEngine._alert_live_exit_once = lambda self, tid, kind, msg: H.PAGES.append((kind, msg))
    # 15:45: the chain-less pass - the record unstamped - posts nothing
    setup(T1545)
    b = H.CountingBroker()
    b.hold(OCC, 1, 0.10)
    rec = park_record()
    x = XE.ExitEngine(paper_trading=False)
    with H.bind(b, XE):
        store(0.57, 0.65, H.CLOCK.time() - 0.5, series=False)
        r45 = x.place_exit_order(rec, REASON, 0.57)
    n45 = b.n["place"]
    # 15:50: flatten_all (the ladder) gets the chain and closes it
    setup(T1550)
    b2 = H.CountingBroker()
    b2.hold(OCC, 1, 0.10)
    pm = PMM.PositionManager(paper_trading=False)
    pm._open_records = [rec]
    saved = XE._EXIT_ENGINES if hasattr(XE, "_EXIT_ENGINES") else None
    with H.bind(b2, XE, PMM):
        H.CLOCK.market = H.Market(b2, [(0.0, 0.57, 0.65), (1.0, 0.61, 0.65)], touch="sell")   # the bid reaches it
        failed = pm.flatten_all(chain=chain(0.57, 0.65, age=0.2), spot=13.0)
    c = sqlite3.connect(os.environ["OT_TRADES_DB"])
    tr = c.execute("SELECT status FROM trades WHERE trade_id = ?", (rec["trade_id"],)).fetchone()
    c.close()
    check("G6a LIVE: the 15:45 pass of an unstamped PARK record posts nothing (no broker order); at 15:50 flatten_all "
          "(it gets a chain) closes it - no stranding",
          n45 == 0 and not getattr(r45, "confirmed", True) and failed == [] and b2.n["place"] >= 1
          and not pm._open_records and tr is not None and tr[0] == "closed",
          f"n45={n45} r45={r45} failed={failed} place={b2.n['place']} open={len(pm._open_records)} trade={tr}")
    # 15:55: the cross - an unstamped record still posts its MARKET close (the stale reason never holds a cross)
    setup(T1555)
    b3 = H.CountingBroker()
    b3.hold(OCC, 1, 0.10)
    rec3 = park_record()
    x3 = XE.ExitEngine(paper_trading=False)
    with H.bind(b3, XE):
        H.CLOCK.market = H.Market(b3, [(0.0, 0.57, 0.65)], touch=None)
        x3.place_exit_order(rec3, REASON, 0.57)
    check("G6b LIVE at the 15:55 cross: an unstamped record's close still POSTS (a MARKET order) - the tripwire never "
          "holds the cross", b3.n["place"] >= 1 and any("MARKET" in t.upper() for t in b3.types),
          f"place={b3.n['place']} types={b3.types}")
    _ = saved
    # a LIVE REST-priced pass (position_manager stamps the read's time, no legs) is a priced pass: it still posts
    setup(T1545)
    b4 = H.CountingBroker()
    b4.hold(OCC, 1, 0.10)
    rec4 = park_record()
    rec4["_mark_epoch"] = H.CLOCK.time()
    x4 = XE.ExitEngine(paper_trading=False)
    with H.bind(b4, XE):
        H.CLOCK.market = H.Market(b4, [(0.0, 0.57, 0.65), (1.0, 0.61, 0.65)], touch="sell")
        r4 = x4.place_exit_order(rec4, REASON, 0.61)
    check("G6c LIVE: a REST-priced pass (its read time stamped, no legs) is not the unpriced pass - the 15:45 close "
          "posts at the mark and fills", b4.n["place"] >= 1 and getattr(r4, "confirmed", False)
          and not any("unpriced pass" in ln for ln in LINES), f"place={b4.n['place']} r4={r4}")


def main():
    print("=" * 62)
    print("EOD.4 — THE 15:45 MANAGE PASS HAS A CHAIN; NO STALE MARK CLOSE")
    print("=" * 62)
    for fn in (g1, g2, g3, g5, g6):
        run(fn)
    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
