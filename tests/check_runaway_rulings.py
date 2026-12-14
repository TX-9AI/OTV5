#!/usr/bin/env python3
"""
tests/check_runaway_rulings.py  v5.0
v5.0  2026-12-13  OTV5 r198 (RUN.14) — new. THE TWO RUNAWAY RULINGS OF 2026-12-08 (the operator: "Agree"), on the real
      code: REC-20261127-3 (the ATR veto reads CLOSED 5m bars only, by time, from a frame read after the close) and
      REC-20261208-2 (the 50 is accepted on ONE 1m close beyond it, explicitly; NOT a bare de-dup of the double call,
      which would have switched the rejected one-tick hold ON).

  ── REC-20261127-3: the ATR veto, closed 5m bars only ──
  A1  analysis/volatility_engine.closed_atr_pct on the ATR_FORMING_BAR fixture (a 5m frame whose FORMING bar pulls the
      EWM-14 ATR under the 0.08 floor): at +3.5 s / +20 s / +150 s / +299 s into the forming bar the value is the
      closed-bars ATR (atr_series over the closed rows / price x 100), identical with the forming row present or absent,
      and it clears the floor (target_delta not None) while the old read (VolatilityEngine.analyze on the frame as
      handed) vetoes
  A2  "frame refreshed after close": a frame read BEFORE the latest 5m close (its last row is the then-forming bar,
      partial) is not read - refetch() supplies the frame read after the close and its final bar is used; refetch
      failing -> only the rows already final when the old frame was read count (never the partial one)
  A3  main._runaway_atr_pct: the closed value from ctx (df_5m, price, df_5m_fetched_at) at the pinned clock; a frame
      older than the latest close re-reads the feed store ONCE per 5m bar (memo), never through the shared DataCache
      (its frames and fetch times unchanged); unreadable -> 0.0, which target_delta refuses (fails closed)
  A4  the wiring: attempt_new_entry hands RunawayContinuation atr_pct=_atr_pct with _atr_pct = _runaway_atr_pct(ctx)
      and no longer reads ctx["vol"].atr_pct for it; run_analysis records ctx["df_5m_fetched_at"] from
      DataCache.fetched_at; VolatilityEngine.analyze is unchanged (still reads the frame as handed) so ctx["vol"],
      the exits and every other reader keep their value

  ── REC-20261208-2: acceptance, one close ──
  B1  as traded: an ARMED engine driven through update()'s body (as-of pinned, forming bar in the frame) accepts the 50
      on the FIRST tick that reads one closed 1m bar beyond it -> INVALIDATED "runaway", fifty_accepted
  B2  explicit: ONE _track_fifty_acceptance call on one closed bar beyond accepts (no pending step); fifty_pending is
      never set; a wick through the 50, a close short of it, and a FORMING bar beyond (3 clocks) accept nothing
  B3  a break bar that itself closes beyond the 50 is accepted on that tick (r196: pending, accepted one tick later live
      and one BAR later in the replay)
  B4  restart replay = live: rebuild_from_tape over a tape and the live tick loop (4 ticks per minute, release_unowned
      as main calls it) accept the 50 on the same closed bar, on a plain run, on a break bar beyond the 50, and on a
      one-bar poke beyond that falls straight back (single close: accepted, the latch holds)
  B5  NOT A DE-DUP: both callers still call the tracker (_update_break_latches and _advance_state's ARMED branch, before
      the retest read), and no line in analysis/orb_engine.py sets fifty_pending True
  B6  docs say one close: docs/TRADES.md and docs/PLAN_SPEC.md no longer say "held at the next close"; both name the
      single close and the closed-bar ATR

Born red on r196 (4936935): A1-A4 (no closed_atr_pct / _runaway_atr_pct), B2 B3 B4 B5 B6; B1 green on both (as traded).
Run:  python3 tests/check_runaway_rulings.py
"""
import ast
import os
import sys
import tempfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_runaway_rulings_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "feed.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "ws")):
    os.environ[_k] = os.path.join(_TD, _f)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
ET = ZoneInfo("America/New_York")
FAILED, RAN = [], []
DAY = (2026, 12, 14)


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    RAN.append(name.split()[0])
    if not ok:
        FAILED.append(name.split()[0])


def et(h, m, s=0.0):
    return datetime(*DAY, h, m, tzinfo=ET) + timedelta(seconds=s)


def src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


# ── the 5m fixture: quiet closed bars, a FORMING bar with a tiny range that drags the EWM down ───────────────────
def frame5(n_closed=20, forming=True, last_start=(10, 0), partial_last=False):
    import pandas as pd
    px, rows, idx = 600.0, [], []
    t0 = et(*last_start) - timedelta(minutes=5 * (n_closed - 1))
    for i in range(n_closed):
        rng = 0.50 if i % 2 else 0.48
        o = px
        c = px + (0.05 if i % 2 else -0.05)
        rows.append({"open": o, "high": max(o, c) + rng / 2, "low": min(o, c) - rng / 2, "close": c, "volume": 1000})
        idx.append(t0 + timedelta(minutes=5 * i))
        px = c
    if partial_last:                   # the last CLOSED bar as a frame read mid-bar saw it: barely any range yet
        rows[-1] = {"open": rows[-1]["open"], "high": rows[-1]["open"] + 0.01, "low": rows[-1]["open"] - 0.01,
                    "close": rows[-1]["open"], "volume": 10}
    if forming:
        rows.append({"open": px, "high": px + 0.005, "low": px - 0.005, "close": px, "volume": 5})
        idx.append(idx[-1] + timedelta(minutes=5))
    return pd.DataFrame(rows, index=pd.DatetimeIndex(idx))


def closed_ref(df, price, n_closed):
    from config import ATR_PERIOD
    from utils.math_utils import atr_series
    return float(atr_series(df.iloc[:n_closed], ATR_PERIOD).iloc[-1]) / price * 100.0


def part_a():
    print("── REC-20261127-3: the ATR veto, closed 5m bars only")
    try:
        from analysis import volatility_engine as VE
        from strategy.runaway_continuation import target_delta, ATR_FLOOR_PCT
        cap = VE.closed_atr_pct
    except Exception as exc:                                    # noqa: BLE001
        for n in ("A1", "A2", "A3", "A4"):
            check(f"{n} closed_atr_pct importable", False, f"{type(exc).__name__}: {exc}")
        return
    # price chosen so the closed ATR sits just above the floor and the forming bar drags it below
    with_f = frame5(forming=True)
    no_f = frame5(forming=False)
    base_atr_pct = closed_ref(no_f, 1.0, 20)                     # ATR in $ (price 1)
    price = base_atr_pct / 0.0819                                # closed-only 0.0819 %
    from config import ATR_PERIOD
    from utils.math_utils import atr_series
    forming_pct = float(atr_series(with_f, ATR_PERIOD).iloc[-1]) / price * 100.0
    old = VE.VolatilityEngine().analyze(with_f, with_f, price).atr_pct
    bad = []
    forming_start = with_f.index[-1]
    for off in (3.5, 20.0, 150.0, 299.0):            # ticks run >= 3 s past a boundary (BAR.2)
        now = forming_start + timedelta(seconds=off)
        a = cap(with_f, price, now, fetched_at=now.timestamp() - 0.2)
        b = cap(no_f, price, now, fetched_at=now.timestamp() - 0.2)
        ref = closed_ref(with_f, price, 20)
        if a is None or b is None or abs(a - ref) > 1e-12 or abs(b - ref) > 1e-12 or target_delta(a) is None:
            bad.append(f"+{off}s with={a} without={b} ref={ref:.5f}")
    check("A1 the forming 5m bar is never read: the closed-bars ATR at 4 clocks, row in or out, clears the floor "
          f"(closed {closed_ref(with_f, price, 20):.4f} vs forming {forming_pct:.4f}; old read {old:.4f} vetoes)",
          not bad and target_delta(old) is None and old < ATR_FLOOR_PCT <= closed_ref(with_f, price, 20),
          "; ".join(bad) or f"old={old}")

    # A2 — a frame read before the latest close: its last closed row is partial
    stale = frame5(n_closed=20, forming=False, last_start=(9, 55), partial_last=True)   # read 09:59:50: 09:55 partial
    fresh = frame5(n_closed=20, forming=True, last_start=(9, 55))    # read 10:00:03: 09:55 final + 10:00 forming
    now = et(10, 0, 4.0)
    calls = []

    def refetch_ok():
        calls.append(1)
        return fresh

    a_ok = cap(stale, price, now, fetched_at=et(9, 59, 50).timestamp(), refetch=refetch_ok)
    a_fail = cap(stale, price, now, fetched_at=et(9, 59, 50).timestamp(), refetch=lambda: None)
    ref_fresh = closed_ref(fresh, price, 20)
    ref_fail = closed_ref(stale, price, 19)                         # the partial 09:55 row is NOT used
    a_cur = cap(fresh, price, now, fetched_at=et(10, 0, 3.5).timestamp(), refetch=refetch_ok)
    check("A2 a frame read before the latest 5m close is re-read (its partial bar never used); refetch failing -> "
          "only the rows final at the old read",
          a_ok is not None and abs(a_ok - ref_fresh) < 1e-12 and len(calls) == 1
          and a_fail is not None and abs(a_fail - ref_fail) < 1e-12
          and a_cur is not None and abs(a_cur - ref_fresh) < 1e-12 and len(calls) == 1,
          f"ok={a_ok} ref={ref_fresh} fail={a_fail} ref_fail={ref_fail} cur={a_cur} calls={len(calls)}")

    # A3 — main._runaway_atr_pct
    try:
        import main as M
        from data import market_data as MD
        from data.data_cache import get_cache
        n_fetch = []
        real = MD.fetch_candles

        answer = {"df": fresh}

        def fake_fetch(sym, tf, count):
            n_fetch.append((sym, tf, count))
            return answer["df"]
        MD.fetch_candles = fake_fetch
        try:
            M._RUNAWAY_ATR_FRAME.update(bar=None, df=None)
            cache = get_cache()
            before = (dict(cache._fetched_at), {k: id(v) for k, v in cache._cache.items()})
            ctx = {"df_5m": stale, "price": price, "df_5m_fetched_at": et(9, 59, 50).timestamp(), "vol": object()}
            v1 = M._runaway_atr_pct(ctx, now=et(10, 0, 3.2))
            v2 = M._runaway_atr_pct(ctx, now=et(10, 0, 18.2))
            v3 = M._runaway_atr_pct(ctx, now=et(10, 5, 3.2))            # a new 5m bar -> one more read
            after = (dict(cache._fetched_at), {k: id(v) for k, v in cache._cache.items()})
            n_two = len(n_fetch)
            answer["df"] = None                                          # the store unreadable from here
            M._RUNAWAY_ATR_FRAME.update(bar=None, df=None)
            cur = M._runaway_atr_pct({"df_5m": fresh, "price": price, "df_5m_fetched_at": et(10, 0, 3.1).timestamp()},
                                     now=et(10, 0, 33.0))
            z1 = M._runaway_atr_pct({"df_5m": None, "price": price, "df_5m_fetched_at": None}, now=et(10, 0, 3.2))
            z2 = M._runaway_atr_pct({"df_5m": fresh, "price": None, "df_5m_fetched_at": et(10, 0, 3.1).timestamp()},
                                    now=et(10, 0, 33.0))
        finally:
            MD.fetch_candles = real
            M._RUNAWAY_ATR_FRAME.update(bar=None, df=None)
        check("A3 main._runaway_atr_pct: the closed value; a stale frame re-reads the store ONCE per 5m bar, never via "
              "the shared cache; unreadable -> 0.0, refused by target_delta",
              abs(v1 - ref_fresh) < 1e-12 and abs(v2 - ref_fresh) < 1e-12 and n_two == 2
              and n_fetch[0][1] == "5m" and before == after and abs(cur - ref_fresh) < 1e-12
              and z1 == 0.0 and z2 == 0.0 and target_delta(z1) is None,
              f"v1={v1} v2={v2} v3={v3} fetches={n_fetch} cache_same={before == after} cur={cur} z={z1},{z2}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        check("A3 main._runaway_atr_pct", False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-400:]}")

    # A4 — wiring
    try:
        ms = src("main.py")
        tree = ast.parse(ms)
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "attempt_new_entry")
        body = ast.get_source_segment(ms, fn)
        assigns = [ast.get_source_segment(ms, n) for n in ast.walk(fn)
                   if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_atr_pct" for t in n.targets)]
        passes = "atr_pct       = _atr_pct" in body
        reads_vol = 'getattr(ctx["vol"], "atr_pct"' in "".join(assigns)
        ra = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "run_analysis")
        ra_src = ast.get_source_segment(ms, ra)
        an = src("analysis/volatility_engine.py")
        an_fn = an[an.index("    def analyze("):an.index("    def stop_distance(")]
        check("A4 wiring: Runaway gets _runaway_atr_pct(ctx) (not ctx['vol'].atr_pct); run_analysis records "
              "df_5m_fetched_at; VolatilityEngine.analyze still reads the frame as handed",
              passes and assigns == ["_atr_pct = _runaway_atr_pct(ctx)"] and not reads_vol
              and '"df_5m_fetched_at": _cache_fetched_at(cache, "5m")' in ra_src
              and "atr_s = atr_series(df_5m, ATR_PERIOD)" in an_fn and "closed_atr_pct" not in an_fn,
              f"passes={passes} assigns={assigns}")
    except Exception as exc:                                    # noqa: BLE001
        check("A4 wiring", False, f"{type(exc).__name__}: {exc}")


# ── part B: the ORB engine's 50 acceptance ───────────────────────────────────────────────────────────────────────
def frame1(rows, start=(9, 36)):
    import pandas as pd
    t0 = et(*start)
    return pd.DataFrame([{"open": o, "high": h, "low": l, "close": c, "volume": 100} for o, h, l, c in rows],
                        index=pd.DatetimeIndex([t0 + timedelta(minutes=i) for i in range(len(rows))]))


def engine(OE):
    e = OE.ORBEngine()
    d = e._data
    d.orb_high, d.orb_low, d.orb_width = 101.0, 100.0, 1.0      # long 50 = 101.5
    d.state = OE.ORBState.WAITING_FOR_BREAK
    return e


def live_tick(OE, e, tape, now):
    """main's tick as update() runs it: as-of pinned, the forming bar in the frame, then release_unowned."""
    df = tape[tape.index <= now]
    OE.now_et = lambda: now
    e._asof = now
    try:
        e._update_at(e._data, df, None, False)
    finally:
        e._asof = None
    if e._data.state in (OE.ORBState.OPEN_LONG, OE.ORBState.OPEN_SHORT):
        e.release_unowned("test")


def run_live(OE, tape):
    """-> the closed bar (start, HH:MM) whose read accepted the 50, or None."""
    e = engine(OE)
    for i in range(1, len(tape)):
        bar_start = tape.index[i]
        for s in (3.0, 18.0, 33.0, 48.0):
            now = bar_start + timedelta(seconds=s)
            live_tick(OE, e, tape, now)
            if e._data.fifty_accepted:
                return tape.index[i - 1].strftime("%H:%M"), s, e
    return None, None, e


def run_replay(OE, tape):
    e = engine(OE)
    d = e._data
    OE.now_et = lambda: tape.index[-1] + timedelta(seconds=3)
    # replay the bar loop exactly as rebuild_from_tape walks it (same calls, same order, same as-of)
    acc = None
    for i in range(2, len(tape) + 1):
        sub = tape.iloc[:i]
        e._asof = sub.index[-1]
        e._update_break_latches(sub)
        e._advance_state(sub, None)
        if e._data.state in (OE.ORBState.OPEN_LONG, OE.ORBState.OPEN_SHORT):
            e.release_unowned("replay")
        e._asof = None
        if e._data.fifty_accepted and acc is None:
            acc = sub.index[-2].strftime("%H:%M")
    return acc, e


def part_b():
    print("── REC-20261208-2: the 50 accepted on one close")
    from analysis import orb_engine as OE
    real_now = OE.now_et
    try:
        # B1 — as traded: break at 09:36 (close 101.2), 09:37 closes 101.6 beyond the 50
        tape = frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.7, 101.15, 101.6), (101.6, 101.8, 101.5, 101.7),
                       (101.7, 101.9, 101.6, 101.8), (101.8, 101.9, 101.7, 101.85)])
        bar, sec, e = run_live(OE, tape)
        check("B1 as traded: the first tick reading one closed bar beyond the 50 accepts it -> INVALIDATED runaway",
              bar == "09:37" and sec == 3.0 and e._data.state == OE.ORBState.INVALIDATED
              and e._data.invalidation_reason == "runaway", f"bar={bar} s={sec} state={e._data.state}")

        # B2 — one call, one close; wick / short close / forming bar accept nothing
        e = engine(OE)
        e._asof = et(9, 37, 3)
        e._check_for_break(frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.3, 101.1, 101.25)]))
        armed = e._data.state == OE.ORBState.ARMED_LONG
        e._asof = et(9, 38, 3)
        e._track_fifty_acceptance(frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.7, 101.15, 101.6),
                                          (101.6, 101.7, 101.55, 101.65)]))
        one = e._data.fifty_accepted and not e._data.fifty_pending
        bad = []
        for case, rows in (("wick", [(100.6, 101.3, 100.5, 101.2), (101.2, 101.9, 101.1, 101.4),
                                     (101.4, 101.45, 101.3, 101.35)]),
                           ("short", [(100.6, 101.3, 100.5, 101.2), (101.2, 101.5, 101.1, 101.5),
                                      (101.5, 101.5, 101.4, 101.45)])):
            e2 = engine(OE)
            e2._asof = et(9, 37, 3)
            e2._check_for_break(frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.3, 101.1, 101.25)]))
            e2._asof = et(9, 38, 3)
            e2._track_fifty_acceptance(frame1(rows))
            e2._track_fifty_acceptance(frame1(rows))
            if e2._data.fifty_accepted or e2._data.fifty_pending:
                bad.append(case)
        for off in (0.4, 2.0, 30.0):
            e3 = engine(OE)
            e3._asof = et(9, 37, 3)
            e3._check_for_break(frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.3, 101.1, 101.25)]))
            rows = [(100.6, 101.3, 100.5, 101.2), (101.2, 101.4, 101.1, 101.3), (101.3, 101.9, 101.3, 101.8)]
            e3._asof = et(9, 38, off)                       # 09:38 is forming: its 101.8 must not be read
            e3._track_fifty_acceptance(frame1(rows))
            e3._track_fifty_acceptance(frame1(rows))
            if e3._data.fifty_accepted or e3._data.fifty_pending:
                bad.append(f"forming+{off}s")
        check("B2 explicit: ONE tracker call on one closed bar beyond accepts (no pending); a wick, a close short of "
              "the 50 and a forming bar beyond accept nothing", armed and one and not bad,
              f"armed={armed} one={one} bad={bad}")

        # B3 — the break bar itself closes beyond the 50 (09:36: opens inside, closes 101.6)
        tape3 = frame1([(100.6, 101.7, 100.5, 101.6), (101.6, 101.8, 101.5, 101.7), (101.7, 101.9, 101.6, 101.8),
                        (101.8, 101.9, 101.7, 101.85)])
        bar3, sec3, e = run_live(OE, tape3)
        check("B3 a break bar that itself closes beyond the 50 is accepted on that tick",
              bar3 == "09:36" and sec3 == 3.0 and e._data.fifty_accepted, f"bar={bar3} s={sec3}")

        # B4 — replay parity on three tapes
        tape4 = frame1([(100.6, 101.3, 100.5, 101.2), (101.2, 101.7, 101.15, 101.6), (101.6, 101.6, 101.2, 101.3),
                        (101.3, 101.4, 101.2, 101.35), (101.35, 101.4, 101.3, 101.38)])
        res = []
        for nm, tp in (("plain", tape), ("break-bar", tape3), ("poke", tape4)):
            lb, _, le = run_live(OE, tp)
            rb, re_ = run_replay(OE, tp)
            res.append((nm, lb, rb, le._data.fifty_accepted, re_._data.fifty_accepted))
        ok4 = all(lb == rb and lb is not None and la and ra for _, lb, rb, la, ra in res)
        check("B4 restart replay = live: the same closed bar accepts the 50 (plain / break bar beyond / one-bar poke)",
              ok4, str(res))
    finally:
        OE.now_et = real_now

    # B5 — not a de-dup
    s = src("analysis/orb_engine.py")
    tree = ast.parse(s)
    fns = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}

    def calls(fn):
        return [n for n in ast.walk(fns[fn]) if isinstance(n, ast.Call)
                and getattr(n.func, "attr", "") == "_track_fifty_acceptance"]
    adv = ast.get_source_segment(s, fns["_advance_state"])
    order_ok = (adv.find("self._track_fifty_acceptance(df_1m)") != -1
                and adv.find("self._track_fifty_acceptance(df_1m)") < adv.find("self._check_for_retest(df_1m, ms)"))
    sets_pending = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Assign)
                    and any(getattr(t, "attr", "") == "fifty_pending" for t in n.targets)
                    and isinstance(n.value, ast.Constant) and n.value.value is True]
    check("B5 NOT A DE-DUP: both callers keep the tracker (latches + _advance_state before the retest read); nothing "
          "sets fifty_pending True",
          len(calls("_update_break_latches")) == 1 and len(calls("_advance_state")) == 1 and order_ok
          and not sets_pending, f"latch={len(calls('_update_break_latches'))} adv={len(calls('_advance_state'))} "
          f"order={order_ok} pending_set_at={sets_pending}")

    # B6 — docs
    t, p = src("docs/TRADES.md"), src("docs/PLAN_SPEC.md")
    check("B6 docs: no 'held at the next close'; TRADES and PLAN_SPEC name the single close and the closed-bar ATR",
          "held at the next close" not in t and "held at the next close" not in p
          and "ONE 1m close beyond" in t and "ONE 1m close beyond" in p
          and "CLOSED 5m bars only" in t and "CLOSED 5m bars only" in p)


def main():
    print("check_runaway_rulings — REC-20261127-3 (closed-bar ATR veto) + REC-20261208-2 (single-close acceptance)")
    import logging
    logging.disable(logging.CRITICAL)
    part_a()
    part_b()
    print()
    if FAILED:
        print(f"FAILED {len(FAILED)}: {', '.join(FAILED)}")
        return 1
    print(f"check_runaway_rulings: ALL PASS ({len(RAN)} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
