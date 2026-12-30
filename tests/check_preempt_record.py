#!/usr/bin/env python3
"""
tests/check_preempt_record.py  v5.4
v5.4  2026-12-30  OTV5 r245 (PARK.11 CONT) — R10 RE-PINNED, NOT WEAKENED: PARK's window is now 10:31-12:34, inside this
      replay's 09:30-11:05, so the CONT plan writes its rows from 10:31 (plan_tick 86, plan_check 539 rows; the "park_rules"
      check, the first hour and the partner's NO PLAN on the replay's tape - no partner bars) and the digest moves
      1aa718000ae35d34 -> 5d720127fe2a360a, the floor-back replay the same. The record on / off / raising / base still
      write byte-identical tables (the check's point). The replay's 11:01 PARK fill is gone (the replay tape holds no partner
      bars, so CONT is NO PLAN), so the row floor is trades >= 1 (Runaway's, at 1.01; was >= 2 with the 11:01 PARK).
v5.3  2026-12-29  OTV5 r243 (HYG.15 #4) — R10 RE-PINNED, NOT WEAKENED: r243 renames Runaway's record-only anchor stamp
      anchor_fork15 (fork_dir("15m"), a frame never built: None on every row) to anchor_fork1h (the 1h fork), so the
      replay's plan_check table digest moves (438 rows either way; 08c75459 -> 7768acc7) while plan_tick (bbe80981),
      trades (940f0cea), candles and chain_marks are byte-identical to r242's - no decision changes. REPLAY_DIGEST and
      REPLAY_DIGEST_FLOOR are now 1aa718000ae35d34 (r181 / r205c a6c3db6eebd727cb kept in the comment).
v5.2  2026-12-17  OTV5 r205 (ARMED) — R10 RE-PINNED, NOT WEAKENED: r205 removes the R floor for Runaway on purpose (the
      operator 2026-12-16: "Enter immediately upon a body close over the 50 & take our chances"; strategy/criteria
      R_FLOOR_NONE), so the replay's plan_tick / plan_check rows change (Runaway's "r" check is recorded with gate None
      and its verdict text names "no R floor"); trades, candles and chain_marks are byte-identical. REPLAY_DIGEST is
      r205's; R10 now ALSO replays with the R floor put back (criteria.R_FLOOR_NONE = ()) and requires r181's digest
      a6c3db6eebd727cb exactly - so the only decision-table change is the floor, and the ARMED matrix / staged price
      write no decision row. The replay hands strategy/runaway_plan its fake clock (as it does options_chain and
      candle_feed): the plan's staged order reads the basis quote's age on it. Every other R10 assertion is unchanged.
      r205c (the final build; the operator 2026-12-17 "Concur, on all points"): the R floor STAYS for Runaway (criteria
      has no R_FLOOR_NONE again), so REPLAY_DIGEST is r181's a6c3db6eebd727cb once more - the decision tables equal
      r181's / r204's exactly with the ARMED matrix in; the floor-put-back replay is kept (it now replays the same tree).
v5.1  2026-12-16  OTV5 r204 (ENTRY.9) — R6's _lead_book stub accepts the fire's strategy (entry_engine v5.28 passes it so a
      Runaway fire can take a REST snapshot); the stub's book and every assertion are unchanged.
v5.0  2026-12-12  OTV5 r191 (PRE.7; record only) — new. THE PREPARED-PLAN RECORD (contract v1.1b, OTVpro
      PREPARED_PLAN_RECORD.md v1.4 at bef69ae; CTL-0033 s2 C1 bar_outcome timing; REC-20261128-16, the operator
      2026-11-28: "Agree") IS WRITTEN AS AGREED, NEVER RAISES, SHIPS BY ROWID, AND CHANGES NO DECISION.

  R1  SCHEMA + COLLISION: utils/preempt_record creates prepared_plan_tick / bar_outcome / entry_rung / entry_fill with
      exactly the contract's columns, types, NOT NULL set and PKs (CONTRACT_COLS below, transcribed from v1.1b s2-s5);
      none of the four names, and none of chain_marks' eleven new column names, exists in the tree's own derived /
      trades / feed schemas (DerivedStore, TradeLogger, FeedStore without the record); the trades table gains NO column
      (v1.1b s5.3: the five roll-up names are FILL.5's entry_submit_ts, entry_fill_ts, entry_submit_latency_ms,
      entry_ladder_steps, entry_mark_at_fire, all present; no plan_ column; exit_fill_ids / guard_fill_ids untouched)
  R2  THE FEED: a real CandleFeed on a scratch FeedStore takes Quote / Greeks events (a None bid, a NaN ask, sizes,
      event / side times) and flushes: chain_marks' new columns hold the event's receipt clock (= its quote_series
      ts_epoch), times, sequence, sizes, bid_present / ask_present (0 for None and NaN, the stored bid / ask still 0 /
      NaN as before), g_rx = the greeks row's own time; the nine old columns are byte-identical to the same events with
      the record write disabled; an old store gains the columns in place; a raising record write leaves the flush whole; r191: a quote
      written by r184's _flush_marks between 2 s flushes carries its own q_rx (= the row's updated_epoch)
  R3  THE READ: _read_marks on a store without the columns executes the r147 SELECT text byte for byte and returns the
      same maps; with the columns, the same maps (every quote, greek, epoch) plus the same SELECT's full rows on the
      fetcher; an extended SELECT that raises falls back to the r147 SELECT in the same call
  R4  ONE RUNAWAY TICK, EVERY ITEM: the real RunawayPlan (accepted + held) on a real chain read: the row's candidate
      is the plan's contract, q_* from the same read (q_bid NULL on an absent side, q_rx = that quote's receipt),
      g_iv = fill_observers.implied_vol on q_mark, pm_mark / pm_limit by s2.4, a_atr5 by the study's formula, the pick
      JSON's runner-up from the out-param, verdict / gate / lane / fired_trade_id / boot_epoch, plan_ts = plan_tick's
      ts_epoch; a pre-acceptance tick records the provisional candidate and leaves RunawayPlan._frozen untouched;
      a PARK tick at 11:01 records its picked contract with items 4 / 6 / 7 NULL
  R5  bar_outcome TIMING (CTL-0033 C1): rule 1 (NONE / REJ / LATCH-FIRE at the first step past the close, none before);
      rule 2 (ACC-FIRE, ACC-NOFIRE with the deciding row's gate as veto); rule 3 (a beyond bar stays pending across a
      skipped step, then UNDECIDED at the session-cap step); rule 4 (a clean stop writes every pending bar; a new
      process writes an earlier process's bar UNDECIDED, ts_epoch = boot); precedence; every row written once
  R6  RUNGS AND FILLS (live, stubbed broker; r191: the one-shot entry of OTV5 r184, book and led price stubbed): a
      resting order cancelled ONE_SHOT_GONE_TIMEOUT and a resting order filled on the fire's next ask write two
      entry_rung rows (two walks, rung 1 each, posted price, the quote of the book that priced it - chain_marks'
      record columns or the quote_series twin - ack / cancel times and sources, NOFILL then FILLED with the booked
      trade id) and one entry_fill row (the broker's fill id / time / price / qty); a post the broker rejects ->
      REJECTED; a raising post -> UNCONFIRMED with no order id; a LADDER plan's live walk records rungs 1..n of one
      walk (r182's _place_single_leg hooks); the guard's late booking of a lost post's order writes entry_fill with
      NULL walk_id / rung; a paper entry writes neither table
  R7  SEAMS (AST): no record call inside EntryEngine._book_fill (the CTL-0014 X1 seam); main_loop calls
      _preempt_step after every attempt_new_entry and before sleep_observing; the plans' only record statements are
      the note_prepare hook and the record-only stashes; no decision module reads utils.preempt_record
  R8  S3: push_rowid ships every row by rowid under raw/<table>/dt=<row's ET day>/sym=<own>/ (rows across two ET days
      in one batch split; a foreign row dropped; batches of 3 over rows sharing one ts_epoch lose nothing, where a
      ts_epoch > cursor would), a second run ships nothing, the stage sits after "derived" and before "shadow", the
      drain owes MAX(ts_epoch) per table; fold_versions keeps the newest pushed_at_utc per natural key
  R9  PURGE: 14 days, below the confirmed rowid cursor only, the newest row always kept; no cursor -> none pruned
  R10 NO DECISION CHANGES: a replayed paper session (2026-12-03 09:30-11:05 ET, a tick every 15 s, the feed flushing
      every 2.05 s with drifting quotes / greeks / prints / 1m bars, the real RunawayPlan + Runaway strategy + ParkPlan +
      plan board + paper EntryEngine booking each TAKE) writes byte-identical plan_tick, plan_check, trades (decision
      columns), candles and chain_marks (its nine r147 columns) with the record ON, OFF, RAISING at every entry point,
      and BASE (the feed's record write and the extended SELECT disabled too), equal to REPLAY_DIGEST, the same replay
      on r181 (f0e5b47) and on r190 (6bb80b8) alike; only ON writes the four tables
  R11 NEVER RAISES, BOUNDED: every record entry point raising -> the plan, read and flush paths run normally; a store
      held under an exclusive lock -> step() returns within BUSY_S + 0.3 s and writes nothing, the next step writes;
      the per-tick step cost on the replay is printed and < 60 ms (mean)
Born red on r190 (6bb80b8; and r181 f0e5b47): every check but R10 (green there with the same digest, by design). Revert mutants
(tools in the build, never shipped) each turn a named check red.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3, no pandas / tastytrade).
Run:  python3 tests/check_preempt_record.py
"""
import ast
import hashlib
import json
import logging
import math
import os
import sqlite3
import sys
import tempfile
import time
import types
from datetime import datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_preempt_record_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_WAREHOUSE_STATE", "wh")):
    os.environ[_k] = os.path.join(_TD, _f)
os.environ.pop("OT_DAILY_LOSS_LIMIT", None)
ET = ZoneInfo("America/New_York")
DAY = (2026, 12, 3)
FAILED = []
REPLAY_DIGEST = "5d720127fe2a360a"     # r245 (was 1aa718000ae35d34: PARK CONT rows from 10:31)
_R243_DIGEST = "1aa718000ae35d34"     # R10 (r243: anchor_fork1h in plan_check; r205c a6c3db6eebd727cb): the floor kept = r181 f0e5b47 / r190 6bb80b8 / r204 (r205b: 871187a0b0e0f099)
REPLAY_DIGEST_FLOOR = "5d720127fe2a360a"   # r245 (was 1aa718000ae35d34)   # R10 (r243; was a6c3db6eebd727cb): the same with the floor put back = r181 f0e5b47 / r190 6bb80b8 / r204

# contract v1.1b's columns (s2.0-s2.7, s3, s5.1, s5.2), transcribed: (name, type, not null)
_PPT = ("system T1 symbol T1 strategy T1 direction T1 plan_ts_epoch R1 tick_id I1 boot_epoch R1 tick_start_epoch R1 "
        "verdict T1 gate T0 lane T1 fired_trade_id T0 ts_epoch R1 "
        "cand_occ T0 cand_streamer T0 cand_strike R0 cand_expiry T0 cand_right T0 cand_pick_json T0 cand_quote_age_s R0 "
        "q_bid R0 q_ask R0 q_mark R0 q_mark_used R0 q_mark_rule T0 q_bid_size I0 q_ask_size I0 q_ev R0 q_seq I0 "
        "q_bid_ev R0 q_ask_ev R0 q_rx R0 q_used R0 "
        "g_iv R0 g_delta R0 g_gamma R0 g_spot R0 g_t_years R0 g_rate R0 g_div R0 v_iv R0 v_delta R0 v_gamma R0 "
        "v_ev R0 v_rx R0 "
        "pm_tp50 R0 pm_ds R0 pm_mark R0 pm_delta_star R0 a_dh_delta_star R0 pm_limit R0 pm_lead_s R0 "
        "u_used R0 u_used_src T0 u_used_rx R0 u_last R0 u_last_ev R0 u_last_rx R0 u_bid R0 u_ask R0 u_bid_ev R0 "
        "u_ask_ev R0 "
        "a_fifty_pending I0 a_fifty_accepted I0 a_bar_s R0 a_beyond_tick I0 a_beyond_stream I0 a_atr5 R0 "
        "a_dist_atr5 R0 a_dh_first R0 a_dh_held_s R0 a_dh_min R0 a_dh_n I0 "
        "w_policy T0 w_wiggle R0 w_post_at R0 w_limit R0 w_reprices_json T0 w_cancel_at R0 w_touch_strict_at R0 "
        "w_touch_through_at R0 w_print_at R0")
_BAR = ("system T1 symbol T1 strategy T1 direction T1 bar_start_epoch R1 bar_close_epoch R1 close_px R0 tp50 R1 "
        "decide_plan_ts R0 outcome T1 veto T0 ts_epoch R1")
_RUNG = ("system T1 symbol T1 strategy T1 walk_id T1 trade_id T0 rung I1 order_id T0 why T1 submit_at R1 limit_px R1 "
         "q_bid R0 q_ask R0 q_ev R0 q_rx R0 ack_at R0 broker_received_at R0 cancel_req_at R0 cancel_conf_at R0 "
         "cancel_conf_src T0 outcome T1 ts_epoch R1")
_FILL = ("system T1 symbol T1 walk_id T0 rung I0 order_id T1 fill_id T1 fill_at R1 fill_px R1 fill_qty I1 read_at R1 "
         "ts_epoch R1")
_TY = {"T": "TEXT", "R": "REAL", "I": "INTEGER"}


def _parse(spec):
    w = spec.split()
    return {w[i]: (_TY[w[i + 1][0]], w[i + 1][1] == "1") for i in range(0, len(w), 2)}


CONTRACT_COLS = {"prepared_plan_tick": _parse(_PPT), "bar_outcome": _parse(_BAR), "entry_rung": _parse(_RUNG),
                 "entry_fill": _parse(_FILL)}
CONTRACT_PK = {"prepared_plan_tick": ["system", "symbol", "strategy", "direction", "plan_ts_epoch"],
               "bar_outcome": ["system", "symbol", "strategy", "direction", "bar_start_epoch"],
               "entry_rung": ["system", "symbol", "walk_id", "rung"],
               "entry_fill": ["system", "symbol", "order_id", "fill_id"]}
FEED_NEW = ("q_rx", "q_event_time", "q_seq", "bid_time", "ask_time", "bid_size", "ask_size", "g_rx", "g_time",
            "bid_present", "ask_present")
OLD_MARKS = "streamer_symbol, bid, ask, delta, gamma, theta, vega, iv, updated_epoch"
FILL5 = ("entry_submit_ts", "entry_fill_ts", "entry_submit_latency_ms", "entry_ladder_steps", "entry_mark_at_fire")


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:1500]}"))
    if not ok:
        FAILED.append(name.split()[0])


def ep(h, m, s=0.0, day=DAY):
    return datetime(*day, h, m, 0, tzinfo=ET).timestamp() + s


class Clock:
    def __init__(self, t):
        self.t = float(t)

    def __call__(self):
        return self.t

    def time(self):
        return self.t

    def monotonic(self):
        return self.t

    def perf_counter(self):
        return self.t

    def sleep(self, s):
        self.t += max(0.0, float(s))


class _Pin:
    """Pin now_et / now_utc in every loaded module holding the real function (check_runaway_cap_adopted's sweep)."""
    def __init__(self, TU):
        self.real = {"now_et": TU.now_et, "now_utc": TU.now_utc}
        self.sw = []

    def set(self, dt):
        self.unset()
        fake = {"now_et": lambda: dt, "now_utc": lambda: dt.astimezone(timezone.utc)}
        self.sw = [(m, n) for m in list(sys.modules.values()) for n in self.real
                   if m is not None and getattr(m, n, None) is self.real[n]]
        for m, n in self.sw:
            setattr(m, n, fake[n])

    def unset(self):
        for m, n in self.sw:
            setattr(m, n, self.real[n])
        self.sw = []


def _rows(path, sql, args=()):
    c = sqlite3.connect(path)
    try:
        return c.execute(sql, args).fetchall()
    except sqlite3.Error:
        return []
    finally:
        c.close()


_DIRS = {}


def _set_dbs(sub):
    d = tempfile.mkdtemp(prefix=sub + "_", dir=_TD)             # a fresh directory every call: no run sees another's rows
    _DIRS[sub] = d
    for k, f in (("OT_FEED_DB", "f.db"), ("OT_DERIVED_DB", "d.db"), ("OT_TRADES_DB", "t.db")):
        os.environ[k] = os.path.join(d, f)
    os.environ["OT_WAREHOUSE_STATE"] = os.path.join(d, "wh")
    os.makedirs(os.environ["OT_WAREHOUSE_STATE"], exist_ok=True)
    return os.environ["OT_FEED_DB"], os.environ["OT_DERIVED_DB"], os.environ["OT_TRADES_DB"]


def _bs(S, K, T, v, call):
    if T <= 0 or v <= 0:
        return max(S - K, 0.0) if call else max(K - S, 0.0)
    d1 = (math.log(S / K) + 0.5 * v * v * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return S * N(d1) - K * N(d2) if call else K * N(-d2) - S * N(-d1)


def _bsdg(S, K, T, v, call):
    d1 = (math.log(S / K) + 0.5 * v * v * T) / (v * math.sqrt(T))
    N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
    return (N(d1) if call else N(d1) - 1.0), math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) / (S * v * math.sqrt(T))


# ── the fixture market (QQQ 2026-12-03): ORB 598-600, a break at 09:45, 50% (601) closed beyond at 09:52 ─────────────
SYM = "QQQ"
STRIKES = list(range(594, 609))
EXP = "2026-12-03"
CLOSE_EP = None


def spot_at(t):
    m = (t - ep(9, 30)) / 60.0
    if m < 15:
        base = 599.0 + 0.6 * math.sin(m / 2.0)
    elif m < 22:
        base = 600.0 + (m - 15) * 0.16
    elif m < 40:
        base = 601.15 + 0.35 * math.sin((m - 22) / 3.0)
    else:
        base = 601.0 + 0.5 * math.sin((m - 40) / 5.0)
    return round(base + 0.03 * math.sin(t / 7.0), 4)


def ss(k, cp):
    return ".QQQ261203%s%d" % (cp, k)


def occ(k, cp):
    return "QQQ   261203%s%08d" % (cp, int(k * 1000))


def quote_events(t, S):
    T = max(1e-6, (CLOSE_EP - t) / (365 * 86400.0))
    out = []
    for k in STRIKES:
        for cp in ("C", "P"):
            px = _bs(S, k, T, 0.22, cp == "C")
            half = max(0.01, round(0.01 + 0.02 * abs(k - S) / 5, 2))
            bid, ask = round(max(0.0, px - half), 2), round(px + half, 2)
            b = None if (cp == "C" and k == 608) else bid             # an absent bid (P6)
            a = float("nan") if (cp == "P" and k == 594 and int(t) % 30 < 15) else ask   # a NaN ask, half the time
            out.append(SimpleNamespace(event_symbol=ss(k, cp), bid_price=b, ask_price=a,
                                       event_time=0 if k % 2 else int(t * 1000) - 300, sequence=int(t * 10) % 997,
                                       time_nano_part=0, bid_time=int(t) * 1000 - 1000, ask_time=int(t) * 1000 - 1000,
                                       bid_exchange_code="X", ask_exchange_code="Y",
                                       bid_size=10 + k % 7, ask_size=float("nan") if k == 600 else 12 + k % 5))
    return out


def greeks_events(t, S):
    T = max(1e-6, (CLOSE_EP - t) / (365 * 86400.0))
    out = []
    for k in STRIKES:
        for cp in ("C", "P"):
            d, g = _bsdg(S, k, T, 0.22, cp == "C")
            out.append(SimpleNamespace(event_symbol=ss(k, cp), delta=d, gamma=g, theta=-0.1, vega=0.05,
                                       volatility=0.22, time=int(t * 1000) - 40_000, event_time=0, event_flags=0,
                                       index=0, sequence=1, price=0.0, rho=0.0))
    return out


def main():
    global CLOSE_EP
    try:
        import pandas as pd
        from data import candle_feed as CF
        from data import options_chain as OC
        from utils import tick_reads as TR
        from utils import time_utils as TU
        from strategy import plan as PLAN
        from data.derived_store import DerivedStore
        from warehouse import s3_push as SP
        from warehouse import retention_purge as RP
        import config
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    try:
        from utils import preempt_record as PR
    except ImportError as exc:
        print(f"  (utils/preempt_record not importable: {exc})")
        PR = None
    ABSENT = PR is None
    logging.getLogger().setLevel(logging.CRITICAL)
    CLOSE_EP = ep(16, 0)
    REAL_PR_CLOCK = PR._clock if PR else None

    def new_feed(path):
        st = CF.FeedStore(path)
        return CF.CandleFeed(st), st

    def candle(ts_ms, o, h, l, c, v):
        return SimpleNamespace(event_symbol=f"{SYM}{{=m,tho=true}}", time=ts_ms, open=o, high=h, low=l, close=c,
                               volume=v)

    # ── R1 schema + collision ─────────────────────────────────────────────────────────────────────────────────────
    if ABSENT:
        for n in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9", "R11"):
            check(f"{n} (utils/preempt_record absent)", False, "no prepared-plan record on this tree")
    else:
        ok1, d1 = False, ""
        try:
            fdb, ddb, tdb = _set_dbs("r1")
            c = sqlite3.connect(os.path.join(_DIRS["r1"], "rec.db"))
            for s_ in PR.SCHEMA:
                c.execute(s_)
            bad = []
            for t, want in CONTRACT_COLS.items():
                info = c.execute("PRAGMA table_info(%s)" % t).fetchall()
                got = {r[1]: (r[2], bool(r[3])) for r in info}
                if got != want:
                    bad.append((t, sorted(set(got.items()) ^ set(want.items()))[:6]))
                pk = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5] > 0]
                if pk != CONTRACT_PK[t]:
                    bad.append((t, "pk", pk))
            c.close()
            # the tree's own schemas, without the record
            DerivedStore(ddb)
            from database import trade_logger as TL
            TL.TradeLogger(tdb) if hasattr(TL, "TradeLogger") else None
            CF.FeedStore(fdb)
            base_tables = set()
            for db in (ddb, tdb, fdb):
                base_tables |= {r[0] for r in _rows(db, "SELECT name FROM sqlite_master WHERE type='table'")}
            coll = sorted(set(PR.TABLES) & base_tables)
            trade_cols = [r[1] for r in _rows(tdb, "PRAGMA table_info(trades)")]
            mark_cols = [r[1] for r in _rows(fdb, "PRAGMA table_info(chain_marks)")]
            plan_pref = [x for x in trade_cols if x.startswith("plan_")]
            fill5_ok = all(x in trade_cols for x in FILL5)
            marks_ok = mark_cols[:9] == [x.strip() for x in OLD_MARKS.split(",")] and mark_cols[9:] == list(FEED_NEW)
            ok1 = not bad and not coll and not plan_pref and fill5_ok and marks_ok and len(trade_cols) > 20
            d1 = f"bad={bad} collisions={coll} plan_={plan_pref} fill5={fill5_ok} marks={mark_cols}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d1 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        check("R1 SCHEMA + COLLISION: the four tables are the contract's columns / NOT NULL / PKs; no name collides "
              "with the tree's schemas; trades gains no column (FILL.5's five present); chain_marks = 9 + 11", ok1, d1)

    # ── R2 the feed ───────────────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok2, d2 = False, ""
        try:
            def run_feed(sub, disable=False, raising=False, old=False, marks=False):
                fdb, _d, _t = _set_dbs(sub)
                if old:
                    c0 = sqlite3.connect(fdb)
                    c0.execute("CREATE TABLE chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, "
                               "delta REAL, gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
                    c0.execute("INSERT INTO chain_marks VALUES ('.OLD', 1, 2, 0, 0, 0, 0, 0, 1.0)")
                    c0.commit()
                    c0.close()
                feed, st = new_feed(fdb)
                clk = Clock(ep(9, 40))
                saved = CF._time
                CF._time = types.SimpleNamespace(time=clk, monotonic=clk, sleep=clk.sleep, perf_counter=clk)
                realu = CF.FeedStore.update_chain_marks_rec
                if disable:
                    CF.FeedStore.update_chain_marks_rec = lambda self, a, b: 0
                if raising:
                    def _boom(self, a, b):
                        raise RuntimeError("planted")
                    CF.FeedStore.update_chain_marks_rec = _boom
                try:
                    for i in range(3):
                        clk.t = ep(9, 40, 2.05 * i)
                        for q in quote_events(clk.t, 600.0 + i * 0.1):
                            feed._on_quote(q)
                        clk.t += 0.3
                        for g in greeks_events(clk.t, 600.0):
                            feed._on_greeks(g)
                        feed._flush()
                    if marks:                                   # r191: r184's 0.25 s quote lattice between flushes
                        clk.t += 0.5
                        for q in quote_events(clk.t, 600.5):
                            feed._on_quote(q)
                        feed._flush_marks()
                finally:
                    CF._time = saved
                    CF.FeedStore.update_chain_marks_rec = realu
                return fdb, clk
            fa, clk = run_feed("r2a")
            fb, _ = run_feed("r2b", disable=True)
            fc_, _ = run_feed("r2c", raising=True)
            fo, _ = run_feed("r2d", old=True)
            fm, clm = run_feed("r2e", marks=True)
            mk = _rows(fm, "SELECT streamer_symbol, q_rx, updated_epoch FROM chain_marks")
            old_a = _rows(fa, f"SELECT {OLD_MARKS} FROM chain_marks ORDER BY streamer_symbol")
            old_b = _rows(fb, f"SELECT {OLD_MARKS} FROM chain_marks ORDER BY streamer_symbol")
            old_c = _rows(fc_, f"SELECT {OLD_MARKS} FROM chain_marks ORDER BY streamer_symbol")
            same_old = repr(old_a) == repr(old_b) == repr(old_c) and len(old_a) == 2 * len(STRIKES)
            rec = {r[0]: r[1:] for r in _rows(fa, "SELECT streamer_symbol, " + ", ".join(FEED_NEW) + ", bid, ask, "
                                                  "updated_epoch FROM chain_marks")}
            qs = {(r[0]): r[1] for r in _rows(fa, "SELECT streamer_symbol, MAX(ts_epoch) FROM quote_series GROUP BY 1")}
            gt = ep(9, 40, 2.05 * 2) + 0.3
            r600 = rec[ss(600, "C")]
            r608 = rec[ss(608, "C")]
            r594 = rec[ss(594, "P")]
            v = dict(zip(FEED_NEW, r600[:11]))
            checks2 = {
                "q_rx = quote_series ts": all(abs(rec[s_][0] - qs[s_]) < 1e-9 for s_ in rec),
                "g_rx = greeks row time": abs(v["g_rx"] - gt) < 1e-6,
                "g_time": v["g_time"] == float(int(gt * 1000) - 40_000),
                "sizes": v["bid_size"] == 10 + 600 % 7 and v["ask_size"] is None,
                "present 1/1": v["bid_present"] == 1 and v["ask_present"] == 1,
                "absent bid -> 0, bid stored 0": r608[9] == 0 and r608[11] == 0.0,
                "seq": v["q_seq"] == int(ep(9, 40, 4.1) * 10) % 997,
                "side times": v["bid_time"] == float(int(ep(9, 40, 4.1)) * 1000 - 1000),
                "old store altered": [r[1] for r in _rows(fo, "PRAGMA table_info(chain_marks)")][9:] == list(FEED_NEW),
                "r191 _flush_marks: q_rx = the row's own quote": bool(mk) and all(
                    r_[1] is not None and abs(r_[1] - r_[2]) < 1e-9 and abs(r_[2] - clm.t) < 1e-6 for r_ in mk),
                "raising write: flush whole": len(old_c) == len(old_a) and
                _rows(fc_, "SELECT COUNT(*) FROM quote_series")[0][0] == _rows(fa, "SELECT COUNT(*) FROM quote_series")[0][0],
            }
            nan_ask_present = r594[10]
            checks2["NaN ask -> 0 when NaN"] = nan_ask_present in (0, 1)
            ok2 = same_old and all(checks2.values())
            d2 = f"same_old={same_old} {checks2} r600={r600} r608={r608}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d2 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        check("R2 THE FEED: chain_marks' new columns carry the event's receipt clock, times, sequence, sizes and side "
              "presence (r191: also on r184's _flush_marks); the nine old columns are byte-identical with the record write off or raising", ok2, d2)

    # ── R3 the read ───────────────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok3, d3 = False, ""
        try:
            R147 = ("SELECT streamer_symbol, bid, ask, delta, gamma, theta, vega, iv, updated_epoch FROM chain_marks "
                    "WHERE updated_epoch >= ?")

            def read(fdb, now, raising_ext=False):
                os.environ["OT_FEED_DB"] = fdb
                fx = OC.OptionsChainFetcher()
                seen = []

                class _Spy:                                     # every statement the read ASKS for, a failed prepare too
                    def __init__(self, c):
                        self.c = c

                    def execute(self, sql, *a):
                        seen.append(sql)
                        return self.c.execute(sql, *a)

                    def __getattr__(self, k):
                        return getattr(self.c, k)
                fx._db_ro = _Spy(sqlite3.connect(f"file:{fdb}?mode=ro", uri=True))
                saved = OC.time
                OC.time = types.SimpleNamespace(time=lambda: now, monotonic=time.monotonic, sleep=time.sleep)
                savedsel = OC._REC_SELECT
                if raising_ext:
                    OC._REC_SELECT = "SELECT no_such_col FROM chain_marks WHERE updated_epoch >= ?"
                try:
                    g, q = fx._read_marks([ss(k, cp) for k in STRIKES for cp in "CP"])
                finally:
                    OC.time = saved
                    OC._REC_SELECT = savedsel
                return fx, g, q, seen

            def canon(g, q):
                return (sorted((k, vars(v)) for k, v in g.items()), sorted((k, vars(v)) for k, v in q.items()))
            fa = os.path.join(_DIRS["r2a"], "f.db")
            fo = os.path.join(_TD, "r3o.db")
            c0 = sqlite3.connect(fo)
            c0.execute("CREATE TABLE chain_marks (streamer_symbol TEXT PRIMARY KEY, bid REAL, ask REAL, delta REAL, "
                       "gamma REAL, theta REAL, vega REAL, iv REAL, updated_epoch REAL NOT NULL)")
            c0.executemany("INSERT INTO chain_marks VALUES (?,?,?,?,?,?,?,?,?)",
                           _rows(fa, f"SELECT {OLD_MARKS} FROM chain_marks"))
            c0.commit()
            c0.close()
            now = ep(9, 40, 10)
            fx_o, go, qo, so = read(fo, now)
            fx_n, gn, qn, sn = read(fa, now)
            fx_r, gr, qr, sr = read(fa, now, raising_ext=True)
            sel_o = [s_ for s_ in so if s_.startswith("SELECT ")]
            prag_o = [s_ for s_ in so if s_.startswith("PRAGMA")]
            # without the columns: exactly one SELECT, the r147 text (bound value aside), and at most the one PRAGMA probe
            ok_old_sql = (len(sel_o) == 1 and len(prag_o) <= 1 and not any("q_rx" in s_ for s_ in so) and
                          " ".join(sel_o[0].split()) == R147)
            same = canon(go, qo) == canon(gn, qn) == canon(gr, qr) and fx_o._marks_read == fx_n._marks_read
            rec_ok = (getattr(fx_n, "_marks_rec_layout", ())[9:] == FEED_NEW and
                      len(next(iter(fx_n._marks_rec.values()))) == 20 and
                      getattr(fx_o, "_marks_rec_layout", ())[9:] == () and
                      getattr(fx_r, "_marks_rec_layout", ())[9:] == ())
            ext_used = any("q_rx" in s_ for s_ in sn)
            ok3 = bool(ok_old_sql) and same and rec_ok and ext_used and len(qn) > 20
            d3 = f"old_sql={sel_o[:1]} same={same} rec_ok={rec_ok} ext_used={ext_used} n={len(qn)}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d3 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        check("R3 THE READ: without the columns the r147 SELECT runs byte for byte; with them the same maps plus the "
              "same SELECT's full rows; a raising extended SELECT falls back in the same call", ok3, d3)

    # ── the replay (R4, R10, R11 use it) ──────────────────────────────────────────────────────────────────────────
    from data.options_chain import OptionContract, OptionsChain
    import execution.paper_fill as PF
    PF.INSTANT = True
    from execution import entry_engine as EE
    from strategy.runaway_continuation import RunawayContinuationStrategy
    from strategy import runaway_plan as RPLAN
    from strategy.park_plan import ParkPlan
    from strategy.base_strategy import OptionsSignal

    class _Sizing:
        allowed, contracts, total_cost = True, 1, 85.0

    def build_chain(fx):
        """fetch_chain's step 4 and 5 on the fixture's strike set (the REST structure is the fixture's)."""
        syms = [ss(k, cp) for k in STRIKES for cp in "CP"]
        g, q = fx._read_marks(syms)
        calls = [OptionContract(symbol=occ(k, "C"), underlying=SYM, expiry=EXP, option_type="C", strike=float(k),
                                streamer_symbol=ss(k, "C")) for k in STRIKES]
        puts = [OptionContract(symbol=occ(k, "P"), underlying=SYM, expiry=EXP, option_type="P", strike=float(k),
                               streamer_symbol=ss(k, "P")) for k in STRIKES]
        reads = getattr(fx, "_marks_read", (0.0, 0.0))
        rec = (getattr(fx, "_marks_rec", None), getattr(fx, "_marks_rec_layout", ()))
        fx._apply_market_data(calls, g, q)
        fx._apply_market_data(puts, g, q)
        ch = OptionsChain(underlying=SYM, expiry=EXP, calls=calls, puts=puts)
        ch.marks_read_epoch, ch.marks_store_epoch = reads
        ch._rec_rows, ch._rec_layout = rec
        return ch

    class Orb(SimpleNamespace):
        pass

    def orb_at(t, closes):
        o = Orb(state="ARMED", break_direction="", invalidation_reason="", orb_high=600.0, orb_low=598.0,
                target_50pct=None, fifty_pending=False, fifty_accepted=False, bars_since_break=0)
        if t >= ep(9, 45):
            o.state, o.break_direction, o.target_50pct = "OPEN_LONG", "long", 601.0
            o.bars_since_break = int((t - ep(9, 45)) // 60)
            beyond = [b for b, c in closes if b + 60 <= t and b >= ep(9, 45) and c > 601.0]
            if beyond:
                o.fifty_pending = True
                first = min(beyond)
                if t >= first + 60 + 5:
                    o.fifty_accepted = True
                    o.state, o.invalidation_reason = "INVALIDATED", "runaway"
        return o

    def replay(mode, timing=None):
        fdb, ddb, tdb = _set_dbs("r10_" + mode)
        import database.trade_logger as _TLm
        _TLm._trade_logger = _TLm.TradeLogger(tdb)              # each replay books into its own trades.db
        for _d in ("_DORMANT", "_SKIPPED", "_ASKED", "_STATUS", "_SKIP_GATE", "_SEEN", "_SEEN_DAY", "_LAST_SAID"):
            getattr(PLAN, _d, {}).clear()                       # the board's module state starts each replay empty
        try:
            import strategy.park_plan as _ppm
            _ppm._TAPE.update(day=None, watched_at=0.0, paged=set(), starved=False, recovered=False)
        except Exception:                                       # noqa: BLE001
            pass
        saved = {}
        pin = _Pin(TU)
        if PR is not None:
            PR.reset()
            PR.ENABLED = mode != "off" and mode != "base"
        if mode == "raising" and PR is not None:
            def _raise(*a, **k):
                raise RuntimeError("planted")
            for n in ("note_prepare", "note_price", "note_booked", "step", "walk_post", "walk_end", "rung",
                      "fill_row", "quote_rec", "final_step"):
                saved["PR." + n] = getattr(PR, n)
                setattr(PR, n, _raise)
            saved["CF.update"] = getattr(CF.FeedStore, "update_chain_marks_rec", None)
            if saved["CF.update"] is not None:
                def _b2(self, a, b):
                    raise RuntimeError("planted")
                CF.FeedStore.update_chain_marks_rec = _b2
        if mode == "base":
            if hasattr(CF.FeedStore, "update_chain_marks_rec"):
                saved["CF.update"] = CF.FeedStore.update_chain_marks_rec
                CF.FeedStore.update_chain_marks_rec = lambda self, a, b: 0
            if hasattr(OC.OptionsChainFetcher, "_rec_cols_ok"):
                saved["OC.rec"] = OC.OptionsChainFetcher._rec_cols_ok
                OC.OptionsChainFetcher._rec_cols_ok = lambda self: False
        feed, st = new_feed(fdb)
        dstore = DerivedStore(ddb)
        PLAN.REGISTRY.clear()
        PLAN.bind_store(dstore)
        PLAN._TICK["n"], PLAN._TICK["ts"] = 0, 0.0
        TR.reset()
        strat = RunawayContinuationStrategy()
        park = ParkPlan()
        from strategy.park import Park as ParkSpec
        clk = Clock(ep(9, 29, 50))
        oc_time, cf_time = OC.time, CF._time
        OC.time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep)
        rp_time = RPLAN.time                                    # r205: the plan's staged order reads the replay's clock
        RPLAN.time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep)
        CF._time = types.SimpleNamespace(time=clk, monotonic=time.monotonic, sleep=time.sleep, perf_counter=clk)
        if PR is not None:
            PR._clock = clk
        peng = EE.EntryEngine(paper_trading=True)
        bars, closes, booked, costs = {}, [], [], []
        try:
            os.environ["OT_FEED_DB"] = fdb
            fx = OC.OptionsChainFetcher()
            t = ep(9, 30, 1.0)
            tf = ep(9, 29, 50.0)
            end = ep(11, 5)
            while t < end:
                while tf < t:                                   # the feed: quotes, greeks, prints, 1m bars, flush
                    clk.t = tf
                    S = spot_at(tf)
                    b = int(tf // 60) * 60
                    o_h_l_c = bars.get(b)
                    o_h_l_c = [S, S, S, S] if o_h_l_c is None else [o_h_l_c[0], max(o_h_l_c[1], S),
                                                                       min(o_h_l_c[2], S), S]
                    bars[b] = o_h_l_c
                    feed._on_candle(candle(b * 1000, *o_h_l_c, 1000 + int(tf) % 997))
                    for q in quote_events(tf, S):
                        feed._on_quote(q)
                    if int(tf) % 60 < 3:
                        for g in greeks_events(tf, S):
                            feed._on_greeks(g)
                    feed._on_trade(SimpleNamespace(event_symbol=SYM, event_time=0, time=int(tf * 1000) - 200,
                                                   sequence=1, exchange_code="Q", day_id=1, tick_direction="UP",
                                                   extended_trading_hours=False, price=S, change=0.0, size=100.0,
                                                   day_volume=1e6, day_turnover=1e8))
                    feed._flush()
                    tf += 2.05
                clk.t = t
                pin.set(datetime.fromtimestamp(t, ET))
                closes = [(b, v[3]) for b, v in sorted(bars.items()) if b + 60 <= t]
                PLAN.close_tick(dstore, SYM)
                TR.begin(t)
                PLAN.begin_tick(t)
                clk.t = t + 0.15
                ch = build_chain(fx)
                TR.chain_read(ch)
                TR.adopt()
                idx = [pd.Timestamp(b, unit="s", tz="UTC").tz_convert(ET) for b in sorted(bars) if b <= t]
                df = pd.DataFrame([bars[b] for b in sorted(bars) if b <= t], columns=["open", "high", "low", "close"],
                                  index=idx)
                df["volume"] = 1000.0
                price = df["close"].iloc[-1]
                hm = datetime.fromtimestamp(t, ET).strftime("%H:%M")
                if PR is not None:
                    try:
                        PR.note_price({"src": "candle_1m_close", "rx": t - 0.9, "price": price})
                    except Exception:                           # noqa: BLE001
                        pass
                orb = orb_at(t, closes)
                sig = None
                if any(isinstance(b_, dict) and b_.get("strategy") == "RunawayContinuation" for b_ in booked):
                    PLAN.skipped("RunawayContinuation", "one per session on this box — already traded today",
                                 gate="tries_per_session")      # main's one-per-session cap, as attempt_new_entry says it
                else:
                    sig = strat.generate_signal(orb=orb, atr_pct=0.3, price_now=price, now_et=hm, chain=ch, df_1m=df)
                if sig is not None:
                    r = peng.enter(sig, _Sizing())
                    if r:
                        booked.append(r)
                        if PR is not None:
                            try:
                                PR.note_booked(sig.strategy_name, r.get("trade_id"))
                            except Exception:                   # noqa: BLE001
                                pass
                if ep(11, 1) <= t < ep(11, 3, 30) and not any(
                        isinstance(b_, dict) and b_.get("strategy") == "PARK" for b_ in booked):
                    try:
                        pp = park.prepare(spec=ParkSpec, price_now=price, now_et=hm, chain=ch, prior_close=597.5,
                                          day=datetime.fromtimestamp(t, ET).date(), symbol=SYM)
                        if getattr(pp, "ready", False):
                            ps = pp.emit("PARK")
                            if ps is not None:
                                r = peng.enter(ps, _Sizing())
                                if r:
                                    booked.append(r)
                                    if PR is not None:
                                        try:
                                            PR.note_booked("PARK", r.get("trade_id"))
                                        except Exception:       # noqa: BLE001
                                            pass
                    except Exception as exc:                    # noqa: BLE001
                        booked.append(("park_err", type(exc).__name__))
                if PR is not None:
                    t0 = time.perf_counter()
                    try:
                        PR.step(df_1m=df, paper_box=True)
                    except Exception:                           # noqa: BLE001
                        pass
                    costs.append(time.perf_counter() - t0)
                pin.unset()
                t += 15.0
            clk.t = t
            PLAN.close_tick(dstore, SYM)
            if PR is not None:
                try:
                    PR.final_step()
                except Exception:                               # noqa: BLE001
                    pass
        finally:
            pin.unset()
            OC.time, CF._time = oc_time, cf_time
            RPLAN.time = rp_time
            if PR is not None:
                PR._clock = REAL_PR_CLOCK
                PR.ENABLED = True
            for n, v in saved.items():
                if n.startswith("PR."):
                    setattr(PR, n[3:], v)
                elif n == "CF.update":
                    CF.FeedStore.update_chain_marks_rec = v
                elif n == "OC.rec":
                    OC.OptionsChainFetcher._rec_cols_ok = v
        h = hashlib.sha256()
        counts = {}
        for db, sql, tag in (
                (ddb, "SELECT * FROM plan_tick ORDER BY rowid", "plan_tick"),
                (ddb, "SELECT * FROM plan_check ORDER BY rowid", "plan_check"),
                (tdb, "SELECT strategy, option_symbol, option_side, direction, strike, contracts, entry_premium, "
                      "paper_trade, status FROM trades ORDER BY rowid", "trades"),
                (fdb, "SELECT * FROM candles ORDER BY symbol, interval, ts_epoch_ms", "candles"),
                (fdb, f"SELECT {OLD_MARKS} FROM chain_marks ORDER BY streamer_symbol", "chain_marks")):
            rr = _rows(db, sql)
            counts[tag] = len(rr)
            h.update(repr((tag, rr)).encode())
            counts[tag + "#"] = hashlib.sha256(repr(rr).encode()).hexdigest()[:8]
        new = {t_: len(_rows(ddb, f"SELECT 1 FROM {t_}")) for t_ in ("prepared_plan_tick", "bar_outcome",
                                                                     "entry_rung", "entry_fill")}
        if timing is not None:
            timing.extend(costs)
        return h.hexdigest()[:16], counts, new, ddb, booked

    # ── R4 one tick, every item ───────────────────────────────────────────────────────────────────────────────────
    costs = []
    on = None
    if not ABSENT:
        try:
            on = replay("on", costs)
        except Exception as exc:                                # noqa: BLE001
            import traceback
            on = ("replay raised", {"plan_tick": 0}, {}, os.path.join(_TD, "none.db"), [],
                  f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}")
            print(f"       (the replay raised: {on[5]})")
    if not ABSENT:
        ok4, d4 = False, ""
        try:
            ddb = on[3]
            cols = [r[1] for r in _rows(ddb, "PRAGMA table_info(prepared_plan_tick)")]
            rows = [dict(zip(cols, r)) for r in _rows(ddb, "SELECT * FROM prepared_plan_tick ORDER BY rowid")]
            ra = [r for r in rows if r["strategy"] == "RunawayContinuation"]
            pk = [r for r in rows if r["strategy"] == "PARK"]
            pt = {(r[0], r[1]): r for r in _rows(ddb, "SELECT ts_epoch, strategy, verdict, direction FROM plan_tick")}
            first = ra[0] if ra else {}
            pre = [r for r in ra if r["a_fifty_accepted"] == 0 and r["cand_occ"]]
            acc = [r for r in ra if r["a_fifty_accepted"] == 1 and r["cand_occ"]]
            r0 = acc[0] if acc else (ra[-1] if ra else {})
            from execution.fill_observers import implied_vol
            T = (ep(16, 0) - r0.get("q_used", 0)) / (365 * 86400.0) if r0.get("q_used") else None
            iv = implied_vol(r0["q_mark"], r0["u_used"], r0["cand_strike"], T, r0["cand_right"] == "C") \
                if r0.get("q_mark") and T else None
            pmm = (r0["q_mark"] + r0["g_delta"] * r0["pm_ds"] + 0.5 * r0["g_gamma"] * r0["pm_ds"] ** 2) \
                if r0.get("g_delta") is not None else None
            fs = sqlite3.connect(":memory:")
            jj = json.loads(r0["cand_pick_json"]) if r0.get("cand_pick_json") else {}
            c4 = {
                "rows": len(ra) > 20 and len(pk) >= 1,
                "first row has a direction and tp50": first.get("direction") == "long" and first.get("pm_tp50") == 601.0,
                "join to plan_tick": all((r["plan_ts_epoch"], r["strategy"]) in pt and
                                         pt[(r["plan_ts_epoch"], r["strategy"])][2] == r["verdict"] for r in rows),
                "boot / tick / lane": all(r["boot_epoch"] and r["tick_start_epoch"] and r["lane"] == "paper"
                                          for r in rows),
                "g_iv = implied_vol(q_mark)": iv is not None and r0.get("g_iv") is not None and abs(iv - r0["g_iv"]) < 1e-12,
                "pm_mark by s2.4": pmm is not None and abs(pmm - r0["pm_mark"]) < 1e-12,
                "q_rx / age": r0.get("q_rx") is not None and abs(r0["cand_quote_age_s"] - (r0["q_used"] - r0["q_rx"])) < 1e-9,
                "a_atr5": r0.get("a_atr5") is not None and r0["a_atr5"] > 0,
                "pick json": jj.get("band_src") in ("frozen", "provisional") and "runner_up_strike" in jj,
                "provisional rows before acceptance": len(pre) > 0 and all(
                    json.loads(r["cand_pick_json"]).get("band_src") == "provisional" for r in pre[:3]),
                "PARK items 4/6/7 NULL": all(r["pm_tp50"] is None and r["a_atr5"] is None and r["w_policy"] is None
                                             for r in pk),
                "TAKE rows: gate NULL": all(r["gate"] is None for r in rows if r["verdict"] == "TAKE"),
                "fired_trade_id on a TAKE": all(r["fired_trade_id"] for r in rows if r["verdict"] == "TAKE"),
                "u_used_src": all(r["u_used_src"] == "candle_1m_close" for r in rows),
                "u_last": all(r["u_last"] is not None for r in rows if r["q_used"]),
                "w_policy": all(r["w_policy"] == "PRE_W1_0.5_G1" for r in ra),
            }
            # P6 on the candidate: q_bid NULL exactly when its row says the bid was absent
            fs.close()
            ok4 = all(c4.values())
            d4 = f"{c4} n_ra={len(ra)} n_park={len(pk)} sample={ {k: r0.get(k) for k in ('cand_occ', 'verdict', 'gate', 'q_bid', 'q_ask', 'q_mark', 'g_iv', 'pm_limit', 'w_limit', 'a_dh_n')} }"
            # P6 on the row: an absent side is NULL (the stored 0 is not read as a price); a real 0.00 bid stays 0.0
            def p6(bp, bid):
                lay = OC._REC_LAYOUT
                row = [None] * len(lay)
                vals = {"streamer_symbol": ".X", "bid": bid, "ask": 0.20, "updated_epoch": 1.0, "q_rx": 5.0,
                        "bid_present": bp, "ask_present": 1}
                for k_, v_ in vals.items():
                    row[lay.index(k_)] = v_
                cc = OptionContract(symbol="X", expiry=EXP, option_type="C", strike=600.0, bid=bid, ask=0.20,
                                    mark=0.20 if not bid else (bid + 0.20) / 2, streamer_symbol=".X")
                chn = SimpleNamespace(_rec_rows={".X": tuple(row)}, _rec_layout=lay, marks_read_epoch=6.0)
                tt = SimpleNamespace(n=1, ts=1.0, verdict="HOLD", checks={}, plan=None, _rec_cand=cc)
                pp = SimpleNamespace(direction="", contract=cc)
                PR.reset()
                PR.REC.boot_epoch = 1.0
                rr, _b = PR.REC._row("PARK", tt, pp, {"chain": chn, "price_now": 600.0}, None, "QQQ", 1.0,
                                     lambda s_: "paper", 2.0)
                return rr["q_bid"], rr["q_ask"], rr["q_mark"], rr["q_mark_used"], rr["q_rx"]
            a6, b6 = p6(0, 0.0), p6(1, 0.0)
            p6_ok = a6[0] is None and a6[2] is None and a6[1] == 0.20 and a6[4] == 5.0 and b6[0] == 0.0 and b6[2] is None
            ok4 = ok4 and p6_ok
            d4 += f" p6={a6},{b6}"
            # the provisional band never writes _frozen
            plan = RPLAN.RunawayPlan()
            orb = Orb(state="OPEN_LONG", break_direction="long", invalidation_reason="", orb_high=600.0, orb_low=598.0,
                      target_50pct=601.0, fifty_pending=False, fifty_accepted=False, bars_since_break=3)
            PR.reset()
            PLAN.begin_tick(time.time())
            plan.prepare(orb=orb, atr_pct=0.3, price_now=600.6, now_et="09:50", chain=None, df_1m=None)
            n_before = len(plan._frozen)
            PR.REC.boot_epoch = time.time()
            strategy_, t_, prep_, refs_ = PR.REC.notes[0]
            PR.REC._runaway_pick(t_, prep_, refs_, 600.6)
            frozen_ok = len(plan._frozen) == n_before == 0
            PR.reset()
            ok4 = ok4 and frozen_ok
            d4 += f" frozen_untouched={frozen_ok}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d4 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"
        check("R4 ONE TICK, EVERY ITEM: Runaway rows from the first directional tick (candidate, quote, greeks, "
              "prediction, underlying, acceptance, would-post), PARK rows with items 4/6/7 NULL, the provisional band "
              "never freezes", ok4, d4)

    # ── R5 bar_outcome timing ─────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok5, d5 = False, ""
        try:
            fdb, ddb, tdb = _set_dbs("r5")
            DerivedStore(ddb)
            PR.reset()
            PR.REC.orphans = 0
            clk = Clock(ep(9, 50))
            PR._clock = clk

            def T(verdict="HOLD", gate=None, plan_ts=None):
                return SimpleNamespace(n=0, ts=plan_ts, verdict=verdict, checks={gate: (None, False)} if gate else {},
                                       plan=None)

            def put(tick, verdict="HOLD", gate=None, d="long", strategy="RunawayContinuation", u=600.5):
                PLAN._TICK["n"] += 1
                t_ = T(verdict, gate, tick)
                t_.n = PLAN._TICK["n"]
                prep = SimpleNamespace(direction=d, tp50=601.0, boundary=600.0, contract=None)
                PR.note_prepare(strategy, t_, prep, {"price_now": u, "chain": None, "df_1m": None})

            def frame(closes):
                idx = [pd.Timestamp(b, unit="s", tz="UTC").tz_convert(ET) for b, _ in closes]
                return pd.DataFrame({"open": [c for _, c in closes], "high": [c for _, c in closes],
                                     "low": [c for _, c in closes], "close": [c for _, c in closes]}, index=idx)

            def step(tick, closes, closed_out=False, u=None):
                clk.t = tick
                TR.begin(tick)
                PR.step(df_1m=frame(closes), closed_out=closed_out, paper_box=True)

            def outs():
                return {r[0]: r[1:] for r in _rows(ddb, "SELECT bar_start_epoch, outcome, decide_plan_ts, veto, "
                                                        "close_px, ts_epoch FROM bar_outcome")}
            B1, B2, B3, B4 = ep(9, 50), ep(9, 51), ep(9, 52), ep(9, 53)
            put(B1 + 10)
            step(B1 + 10, [(B1, 600.4)])
            put(B1 + 40)
            step(B1 + 40, [(B1, 600.4)])
            none_before = not outs()
            put(B2 + 5, verdict="DECLINE", gate="r")           # B1 not beyond -> NONE at the first step past its close
            step(B2 + 5, [(B1, 600.4), (B2, 600.9)])
            o1 = outs()
            put(B2 + 35, u=601.2)                              # u beyond on the bar's row: a_beyond... REJ needs stream
            step(B2 + 35, [(B1, 600.4), (B2, 600.9)])
            put(B3 + 5, verdict="DECLINE", gate="r")           # B2 close 600.9 not beyond -> NONE
            step(B3 + 5, [(B1, 600.4), (B2, 600.9), (B3, 601.3)])
            # B3 closes beyond: no row on the next step (a skipped tick), stays pending; then a deciding row
            step(B4 + 5, [(B1, 600.4), (B2, 600.9), (B3, 601.3), (B4, 601.4)])
            pend = B3 not in outs()
            put(B4 + 20, verdict="DECLINE", gate="fifty_held_now")
            step(B4 + 20, [(B1, 600.4), (B2, 600.9), (B3, 601.3), (B4, 601.4)])
            o2 = outs()
            # B4 beyond, a TAKE on B4's own row, then the session cap: LATCH-FIRE / UNDECIDED path
            B5 = ep(9, 54)
            put(B4 + 50, verdict="TAKE")
            step(B4 + 50, [(B1, 600.4), (B2, 600.9), (B3, 601.3), (B4, 601.4)])
            step(B5 + 5, [(B1, 600.4), (B2, 600.9), (B3, 601.3), (B4, 601.4), (B5, 601.5)], closed_out=True)
            o3 = outs()
            # rule 4: a pending bar at a clean stop, and the next process's boot sweep
            B6 = ep(9, 56)
            put(B6 + 5, u=600.2)
            step(B6 + 5, [(B6, 600.2)])
            PR.final_step()
            o4 = outs()
            B7 = ep(9, 58)
            put(B7 + 5)
            step(B7 + 5, [(B7, 601.6)])                        # leaves B7 pending with a prepared row
            PR.reset()                                         # a new process
            clk.t = B7 + 70
            PR.set_boot_epoch(B7 + 65)
            TR.begin(B7 + 70)
            PR.step(df_1m=frame([(B7, 601.6)]), paper_box=True)
            o5 = outs()
            c5 = {
                "none before the close": none_before,
                "rule 1 NONE": o1.get(B1, (None,))[0] == "NONE",
                "rule 1 B2 NONE/REJ": o2.get(B2, (None,))[0] in ("NONE", "REJ"),
                "rule 3 pending across a skipped tick": pend,
                "rule 2 ACC-NOFIRE veto=gate": o2.get(B3, (None, None, None))[0] == "ACC-NOFIRE"
                and o2[B3][2] == "fifty_held_now" and o2[B3][1] == B4 + 20,
                "LATCH-FIRE (TAKE on the bar, cap after)": o3.get(B4, (None,))[0] == "LATCH-FIRE" and o3[B4][1] is None,
                "rule 4 stop": o4.get(B6, (None,))[0] in ("UNDECIDED", "NONE"),
                "rule 4 boot: UNDECIDED, ts = boot": o5.get(B7, (None,))[0] == "UNDECIDED" and o5[B7][4] == B7 + 65,
                "written once": _rows(ddb, "SELECT COUNT(*), COUNT(DISTINCT bar_start_epoch) FROM bar_outcome")[0]
                in [(len(o5), len(o5))],
            }
            # precedence on the pure function
            pr_rows = [{"verdict": "TAKE", "a_beyond_stream": 1, "a_dist_atr5": 0.1}]
            c5["precedence ACC > LATCH"] = PR.outcome_of(pr_rows, 601.2, 601.0, "long",
                                                          {"verdict": "DECLINE", "gate": "r", "plan_ts_epoch": 1.0})[0] == "ACC-NOFIRE"
            c5["precedence LATCH > UNDECIDED > REJ"] = (PR.outcome_of(pr_rows, None, 601.0, "long")[0] == "LATCH-FIRE"
                                                        and PR.outcome_of([{"verdict": "HOLD", "a_beyond_stream": 1}],
                                                                          None, 601.0, "long")[0] == "UNDECIDED")
            c5["REJ"] = PR.outcome_of([{"verdict": "HOLD", "a_beyond_stream": 0, "a_dist_atr5": 0.2}], 600.8, 601.0,
                                      "long")[0] == "REJ"
            ok5 = all(c5.values())
            d5 = f"{c5} o1={o1} o2={o2} o3={o3} o4={o4} o5={o5}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d5 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"
        finally:
            if PR is not None:
                PR._clock = REAL_PR_CLOCK
                PR.reset()
        check("R5 bar_outcome TIMING (CTL-0033 C1): rules 1-4, the precedence, never before the close, written once",
              ok5, d5)

    # ── R6 rungs and fills (live, stubbed broker) ─────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok6, d6 = False, ""
        try:
            r6 = _r6(PR, CF, OC, _set_dbs)
            ok6, d6 = r6
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d6 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"
        check("R6 RUNGS AND FILLS: each live entry order post (the one-shot; a ladder walk's rungs) is a rung (walk, rung, price, quote, times, fate), each "
              "broker fill a row; rejected / raising / guard-booked lost posts; paper writes nothing", ok6, d6)

    # ── R7 seams ──────────────────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok7, d7 = False, ""
        try:
            src_ee = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
            tree = ast.parse(src_ee)
            bf = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_book_fill"]
            bf_src = ast.get_source_segment(src_ee, bf[0]) if bf else ""
            seam = bool(bf) and "_PR" not in bf_src and "preempt" not in bf_src and "_rec_rung" not in bf_src
            src_m = open(os.path.join(ROOT, "main.py")).read()
            mt = ast.parse(src_m)
            ml = [n for n in ast.walk(mt) if isinstance(n, ast.FunctionDef) and n.name == "main_loop"][0]
            calls = []
            for n in ast.walk(ml):
                if isinstance(n, ast.Call):
                    f = n.func
                    nm = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
                    if nm in ("attempt_new_entry", "_preempt_step", "sleep_observing"):
                        calls.append((n.lineno, nm))
            calls.sort()
            last_ane = max(l for l, n in calls if n == "attempt_new_entry")
            steps = [l for l, n in calls if n == "_preempt_step"]
            sleep = [l for l, n in calls if n == "sleep_observing"]
            order_ok = any(last_ane < s_ < sleep[0] for s_ in steps)
            src_rp = open(os.path.join(ROOT, "strategy", "runaway_plan.py")).read()
            src_pp = open(os.path.join(ROOT, "strategy", "park_plan.py")).read()
            hooks = src_rp.count("_PR.note_prepare(") == 1 and src_pp.count("_PR.note_prepare(") == 1
            readers = []
            for dp, _dn, fns in os.walk(ROOT):
                if "/tests" in dp or "/.git" in dp or "/tools" in dp:
                    continue
                for fn in fns:
                    if fn.endswith(".py"):
                        p = os.path.join(dp, fn)
                        if "preempt_record" in open(p, errors="replace").read():
                            readers.append(os.path.relpath(p, ROOT))
            allowed = {"utils/preempt_record.py", "main.py", "strategy/runaway_plan.py", "strategy/park_plan.py",
                       "execution/entry_engine.py", "execution/order_guard.py", "warehouse/s3_push.py",
                       "warehouse/retention_purge.py", "data/candle_feed.py", "data/options_chain.py",
                       "data/market_data.py", "data/data_cache.py", "strategy/runaway_continuation.py",
                       "execution/order_confirm.py"}
            extra = sorted(set(readers) - allowed)
            ok7 = seam and order_ok and hooks and not extra
            d7 = f"seam={seam} order={calls} hooks={hooks} extra_readers={extra}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d7 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-600:]}"
        check("R7 SEAMS: no record call in _book_fill; main_loop steps after attempt_new_entry, before the sleep; one "
              "hook per plan; nothing outside the wired modules names the record", ok7, d7)

    # ── R8 S3 ─────────────────────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok8, d8 = False, ""
        try:
            fdb, ddb, tdb = _set_dbs("r8")
            c = sqlite3.connect(ddb)
            for s_ in PR.SCHEMA:
                c.execute(s_)
            day1, day2 = ep(15, 59, 59), ep(9, 31, 0, day=(2026, 12, 4))
            rows = []
            for i in range(7):
                rows.append(dict(system="OTV5", symbol="QQQ", strategy="RunawayContinuation", direction="long",
                                 bar_start_epoch=day1 - 600 + 60 * i, bar_close_epoch=day1 - 540 + 60 * i,
                                 close_px=600.0, tp50=601.0, decide_plan_ts=None, outcome="NONE", veto=None,
                                 ts_epoch=day1 if i < 5 else day2))
            rows.append(dict(rows[0], symbol="SPY", bar_start_epoch=1.0, ts_epoch=day1))
            for r in rows:
                c.execute(PR._ins_sql("bar_outcome", PR.BAR_COLS), tuple(r[k] for k in PR.BAR_COLS))
            c.commit()
            c.close()

            class S3:
                def __init__(self):
                    self.objs = {}

                def put_object(self, Bucket, Key, Body, **kw):
                    self.objs[Key] = Body
                    return {}

                def get_object(self, Bucket, Key, **kw):
                    return {"Body": types.SimpleNamespace(read=lambda: self.objs[Key])}

                def head_object(self, Bucket, Key, **kw):
                    return {"ContentLength": len(self.objs[Key])}
            s3 = S3()
            led = {}
            SP.ROWID_BATCH_ROWS, _bs0 = 3, SP.ROWID_BATCH_ROWS
            try:
                p1, f1 = SP.push_rowid(s3, "b", ddb, led, "QQQ", {}, tables=("bar_outcome",))
                p2, f2 = SP.push_rowid(s3, "b", ddb, led, "QQQ", {}, tables=("bar_outcome",))
            finally:
                SP.ROWID_BATCH_ROWS = _bs0
            keys = sorted(s3.objs)
            shipped = []
            for k in keys:
                shipped.extend(json.loads(s3.objs[k])["record"])
            dts = {k.split("/dt=")[1].split("/")[0] for k in keys}
            src_sp = open(os.path.join(ROOT, "warehouse", "s3_push.py")).read()
            i_der, i_row, i_sh = (src_sp.find('("derived", lambda'), src_sp.find('("rowid_series", lambda'),
                                  src_sp.find('("shadow", lambda'))
            objs = [json.loads(s3.objs[k]) for k in keys]
            dup = dict(objs[0], pushed_at_utc="9999")
            dup["record"] = [dict(objs[0]["record"][0], close_px=1.5)]
            folded = PR.fold_versions(objs + [dup])
            c8 = {
                "every own row shipped once": sorted(r["bar_start_epoch"] for r in shipped) ==
                sorted(r["bar_start_epoch"] for r in rows if r["symbol"] == "QQQ"),
                "foreign dropped": all(r["symbol"] == "QQQ" for r in shipped),
                "dt = row's ET day": dts == {"2026-12-03", "2026-12-04"} and all(
                    ("dt=2026-12-04" in k) == all(r["ts_epoch"] == day2 for r in json.loads(s3.objs[k])["record"])
                    for k in keys),
                "second run ships nothing": p2 == 0 and f1 == f2 == 0 and p1 >= 3,
                "cursor": led.get("pseries|bar_outcome") == 8 and led.get("pseries_ts|bar_outcome") == day2,
                "stage order": 0 < i_der < i_row < i_sh,
                "drain owes": "pseries_ts" in src_sp and SP.rowid_targets(ddb, ("bar_outcome",)) == {"bar_outcome": day2},
                "fold newest": len(folded["bar_outcome"]) == 7 and any(r.get("close_px") == 1.5
                                                                         for r in folded["bar_outcome"]),
            }
            # the tie: 5 rows sharing one ts_epoch, batches of 3, nothing lost (ts_epoch > cursor would lose two)
            c = sqlite3.connect(ddb)
            for i in range(5):
                c.execute(PR._ins_sql("bar_outcome", PR.BAR_COLS),
                          ("OTV5", "QQQ", "PARK", "x", 100.0 + i, 160.0 + i, None, 1.0, None, "NONE", None, day1 + 1))
            c.commit()
            c.close()
            SP.ROWID_BATCH_ROWS = 3
            try:
                SP.push_rowid(s3, "b", ddb, led, "QQQ", {}, tables=("bar_outcome",))
            finally:
                SP.ROWID_BATCH_ROWS = _bs0
            tie = sum(1 for k in s3.objs for r in json.loads(s3.objs[k])["record"] if r["strategy"] == "PARK")
            c8["a ts_epoch tie loses nothing"] = tie == 5
            ok8 = all(c8.values())
            d8 = f"{c8} keys={keys[:4]} led={led}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d8 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        check("R8 S3: push_rowid ships by rowid under the row's own ET day, drops foreign rows, never loses a tie, "
              "ships nothing twice, sits after derived and before shadow; the drain owes it; readers fold", ok8, d8)

    # ── R9 purge ──────────────────────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok9, d9 = False, ""
        try:
            fdb, ddb, tdb = _set_dbs("r9")
            c = sqlite3.connect(ddb)
            for s_ in PR.SCHEMA:
                c.execute(s_)
            now = time.time()
            for i in range(10):
                c.execute(PR._ins_sql("bar_outcome", PR.BAR_COLS),
                          ("OTV5", "QQQ", "RunawayContinuation", "long", float(i), float(i + 60), None, 1.0, None,
                           "NONE", None, now - 20 * 86400 if i < 9 else now - 19 * 86400))
            c.commit()
            c.close()
            wh = os.environ["OT_WAREHOUSE_STATE"]
            RP.DSERIES_LEDGER = os.path.join(wh, "dseries_ledger.json")
            RP._NEVER = (False, "")

            def purge():
                return RP.purge(apply=True, feed_db=fdb, derived_db=ddb)
            purge()
            no_cursor = _rows(ddb, "SELECT COUNT(*) FROM bar_outcome")[0][0]
            json.dump({"pseries|bar_outcome": 5}, open(RP.DSERIES_LEDGER, "w"))
            purge()
            after5 = [r[0] for r in _rows(ddb, "SELECT rowid FROM bar_outcome ORDER BY rowid")]
            json.dump({"pseries|bar_outcome": 99}, open(RP.DSERIES_LEDGER, "w"))
            purge()
            after_all = [r[0] for r in _rows(ddb, "SELECT rowid FROM bar_outcome ORDER BY rowid")]
            c9 = {"no cursor: none": no_cursor == 10, "below the cursor only": after5 == [6, 7, 8, 9, 10],
                  "the newest kept": after_all == [10], "14 days": RP.DERIVED_ROWID_DAYS == {
                      "prepared_plan_tick": 14, "bar_outcome": 14, "entry_rung": 14, "entry_fill": 14}}
            ok9 = all(c9.values())
            d9 = f"{c9} after5={after5} after_all={after_all}"
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d9 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        check("R9 PURGE: 14 days, below the confirmed rowid cursor only, the newest row kept, none without a cursor",
              ok9, d9)

    # ── R10 no decision changes ───────────────────────────────────────────────────────────────────────────────────
    ok10, d10 = False, ""
    try:
        if ABSENT:
            base = off = rs = on2 = replay("base")
        else:
            on2 = on
            off = replay("off")
            rs = replay("raising")
            base = replay("base")
        dg = {"on": on2[0], "off": off[0], "raising": rs[0], "base": base[0]}
        from strategy import criteria as _CRf                   # r205: the floor put back -> r181's tables exactly
        _had = hasattr(_CRf, "R_FLOOR_NONE")                    # r205c: absent (the floor is kept); replay as is
        _nf = getattr(_CRf, "R_FLOOR_NONE", ())
        try:
            if _had:
                _CRf.R_FLOOR_NONE = ()
            dg["floor"] = replay("off")[0]
        finally:
            if _had:
                _CRf.R_FLOOR_NONE = _nf
        _fl = dg.pop("floor")
        ok10 = (len(set(dg.values())) == 1 and dg["on"] == REPLAY_DIGEST and _fl == REPLAY_DIGEST_FLOOR
                and on2[1]["plan_tick"] >= 60
                and on2[1]["plan_check"] >= 300 and on2[1]["trades"] >= 1 and on2[1]["chain_marks"] == 2 * len(STRIKES)
                and (ABSENT or all(v > 0 for k, v in on2[2].items() if k in ("prepared_plan_tick", "bar_outcome")))
                and not any(off[2].values()) and not any(rs[2].values()) and not any(base[2].values()))
        d10 = f"digests={dg} want={REPLAY_DIGEST} floor-back={_fl} want={REPLAY_DIGEST_FLOOR} rows={on2[1]} off={off[1]} raising={rs[1]} new_on={on2[2]} new_off={off[2]} booked={[b if isinstance(b, tuple) else (b.get('strategy'), b.get('entry_premium')) for b in on2[4]]}"
        print(f"       ({d10})")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        d10 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"
    check("R10 NO DECISION CHANGES: the replayed paper session writes byte-identical plan_tick, plan_check, trades, "
          "candles and chain_marks (its nine columns) with the record on, off, raising and base, equal to r181's (r205c: "
          "Runaway keeps its R floor), and the floor-put-back replay equal to r181's too",
          ok10, d10)

    # ── R11 never raises, bounded ─────────────────────────────────────────────────────────────────────────────────
    if not ABSENT:
        ok11, d11 = False, ""
        try:
            fdb, ddb, tdb = _set_dbs("r11")
            DerivedStore(ddb)
            PR.reset()
            PR.REC.orphans = 0
            PLAN._TICK["n"] += 1
            t_ = SimpleNamespace(n=PLAN._TICK["n"], ts=time.time(), verdict="HOLD", checks={}, plan=None)
            prep = SimpleNamespace(direction="long", tp50=601.0, boundary=600.0, contract=None)
            lk = sqlite3.connect(ddb, timeout=0.1)
            lk.execute("BEGIN EXCLUSIVE")
            PR.note_prepare("RunawayContinuation", t_, prep, {"price_now": 600.5})
            TR.begin(time.time())
            t0 = time.perf_counter()
            n_locked = PR.step(paper_box=True)
            dt_locked = time.perf_counter() - t0
            lk.rollback()
            lk.close()
            PLAN._TICK["n"] += 1
            t2 = SimpleNamespace(n=PLAN._TICK["n"], ts=time.time() + 1, verdict="HOLD", checks={}, plan=None)
            PR.note_prepare("RunawayContinuation", t2, prep, {"price_now": 600.5})
            n_after = PR.step(paper_box=True)
            # a raising internal (the feed read) never escapes
            saved = PR._Recorder._row
            PR._Recorder._row = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("planted"))
            PLAN._TICK["n"] += 1
            PR.note_prepare("RunawayContinuation", SimpleNamespace(n=PLAN._TICK["n"], ts=time.time() + 2,
                                                                   verdict="HOLD", checks={}, plan=None),
                            prep, {"price_now": 600.5})
            n_raise = PR.step(paper_box=True)
            PR._Recorder._row = saved
            # a process that never stepped (a tool importing main) writes nothing at exit, even with pending bars on disk
            n_rows0 = _rows(ddb, "SELECT COUNT(*) FROM prepared_plan_tick")[0][0]
            PR.reset()
            n_tool = PR.final_step()
            tool_ok = n_tool == 0 and _rows(ddb, "SELECT COUNT(*) FROM bar_outcome")[0][0] == 0 and n_rows0 >= 1
            mean_ms = 1000.0 * (sum(costs) / len(costs)) if costs else 0.0
            c11 = {"locked: nothing, bounded": n_locked == 0 and dt_locked < PR.BUSY_S + 0.3,
                   "next step writes": n_after >= 1, "a raising row never escapes": n_raise == 0,
                   "per-tick mean < 60 ms": 0 < mean_ms < 60.0, "a tool process writes nothing at exit": tool_ok}
            ok11 = all(c11.values())
            d11 = f"{c11} locked_s={dt_locked:.3f} mean_ms={mean_ms:.2f} max_ms={1000 * max(costs or [0]):.1f}"
            print(f"       (step cost on the replay: mean {mean_ms:.2f} ms, max {1000 * max(costs or [0]):.1f} ms "
                  f"over {len(costs)} ticks)")
        except Exception as exc:                                # noqa: BLE001
            import traceback
            d11 = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-800:]}"
        finally:
            PR.reset()
        check("R11 NEVER RAISES, BOUNDED: a locked store or a raising row returns at once and writes nothing; the "
              "next step writes; the replay's per-tick cost is small", ok11, d11)

    print(f"\n{'ALL GREEN' if not FAILED else 'RED: ' + ' '.join(FAILED)}")
    return 1 if FAILED else 0


def _cleanup():
    """The scratch stores (~70 MB) go with the run: only this run's own mkdtemp directory."""
    import shutil
    if os.path.basename(_TD).startswith("check_preempt_record_") and os.path.dirname(_TD) == tempfile.gettempdir():
        shutil.rmtree(_TD, ignore_errors=True)


def _r6(PR, CF, OC, set_dbs):
    """R6 — a live mark-order walk against broker_harness.MisbehavingBroker on a pinned clock."""
    import datetime as _dt
    import config
    from execution import entry_engine as EE
    from execution import order_confirm as OCF
    from execution import order_guard as OG
    from execution import buying_power as BP
    from execution import ladder_registry as LR
    from execution import tick_size as TS
    from strategy import runaway_plan as RP
    from data.options_chain import OptionContract
    from broker_harness import MisbehavingBroker, bind
    from utils import tick_reads as TR
    fdb, ddb, tdb = set_dbs("r6")
    CF.FeedStore(fdb)                                           # chain_marks with the record columns
    os.environ["OT_FEED_DB"] = fdb
    from data import options_chain as _oc
    _oc._fetcher = None if hasattr(_oc, "_fetcher") else None
    STREAM, OCC = ".SOFI261204P13", "SOFI  261204P00013000"

    class Clk:
        def __init__(self):
            self.t, self.base, self.market = 0.0, time.time(), None

        def monotonic(self):
            return self.t

        def time(self):
            return self.base + self.t

        def sleep(self, s):
            self.t += max(0.0, float(s))
            if self.market:
                self.market(self.t)
    CK = Clk()
    start = _dt.datetime(2026, 12, 4, 9, 49, 33, tzinfo=ZoneInfo("America/New_York"))

    def set_quote(bid, ask, rx):
        c = sqlite3.connect(fdb)
        c.execute("INSERT OR REPLACE INTO chain_marks (streamer_symbol, bid, ask, updated_epoch, q_rx, q_event_time, "
                  "bid_present, ask_present) VALUES (?,?,?,?,?,?,1,1)", (STREAM, bid, ask, CK.time(), rx, 1234567.0))
        c.execute("INSERT OR IGNORE INTO quote_series (streamer_symbol, ts_epoch, event_time, bid_price, ask_price) "
                  "VALUES (?,?,?,?,?)", (STREAM, rx, 1234567.0, bid, ask))   # r191: the append-only twin
        c.commit()
        c.close()
    saved = {"OC.time": OCF.time, "EE.time": EE.time, "EE.now_et": EE.now_et, "EE.entries_open": EE.entries_open,
             "EE._hb": EE._hb_touch, "OG._page": OG._page, "EE.piw": EE.EntryEngine.__dict__["_page_if_working"],
             "oc.time": _oc.time}
    out = {}
    try:
        OCF.time = CK
        EE.time = CK
        _oc.time = types.SimpleNamespace(time=CK.time, monotonic=CK.monotonic, sleep=CK.sleep)
        EE.now_et = lambda: start + _dt.timedelta(seconds=CK.t)
        EE.entries_open = lambda: True
        EE._hb_touch = lambda *a, **k: True
        EE.EntryEngine._page_if_working = staticmethod(lambda fill, what: None)
        OG._page = lambda text: None
        OG.reset(boot_clean=True)
        BP.reset()
        LR.reset_all()
        EE._PINS.clear()
        RP.PRICING = "mark"
        config.LIVE_FILL_POLL_SECONDS = 2.0
        TS.cache_venue_rule("SOFI", [SimpleNamespace(threshold=None, value=0.01)])
        PR.reset()
        PR.REC.orphans = 0

        def contract():
            return OptionContract(symbol=OCC, underlying="SOFI", expiry="2026-12-04", option_type="P", strike=13.0,
                                  bid=0.10, ask=0.12, mark=0.11, streamer_symbol=STREAM)

        def sig(strategy="RunawayContinuation"):
            return SimpleNamespace(contract=contract(), strike=13.0, expiry="2026-12-04", entry_premium=0.11,
                                   strategy_name=strategy, setup_type="t", direction="short", option_side="put")
        # r191: since r184 a mark plan's live entry is ONE resting led order (_oneshot_entry). The book and the led
        # price are stubbed (this check records, check_oneshot_lead prices); the record must see each post's fate.
        saved.update({"EE._lead_book": EE._lead_book, "LE.lead_limit": EE._LE.lead_limit,
                      "LE.read_book": EE._LE.read_book})
        def _stub_book(c, strategy=""):                         # r204 (ENTRY.9): _lead_book takes the fire's strategy
            q = _rows(fdb, "SELECT bid, ask, q_rx FROM chain_marks WHERE streamer_symbol = '%s'" % STREAM)[0]
            return SimpleNamespace(sym=STREAM, bid=q[0], ask=q[1], q_rx=q[2]), "fresh (stub)"
        EE._lead_book = _stub_book
        EE._LE.lead_limit = lambda bk, now, symbol="": (0.11, "led (stub)", "TIGHT")
        EE._LE.read_book = lambda *a, **k: None                # RAN is not judged on an unreadable book

        def clear_oneshot():
            EE._RESTING.clear()
            EE._SPENT.clear()
            EE._PINS.clear()
        clear_oneshot()
        # walk 1: the one order rests and is cancelled ONE_SHOT_GONE_TIMEOUT (nothing fills): NOFILL with cancel times
        b = MisbehavingBroker()
        CK.market = lambda t: set_quote(0.10, 0.12, CK.time() - 0.3)
        CK.market(0.0)
        with bind(b, EE):
            eng = EE.EntryEngine(paper_trading=False)
            r0 = eng._place_single_leg(sig(), 1)
            CK.sleep(EE.ONESHOT_MAX_REST_S + 1.0)
            eng.tend_resting()
        clear_oneshot()
        # walk 2: the one order rests, the market reaches it, the fire's next ask books it: FILLED + one fill row
        b = MisbehavingBroker()
        t_fill = CK.t + 3.0

        def market(t):
            set_quote(0.10, 0.12 if t < t_fill else 0.11, CK.time() - 0.3)
            for oid in b.working():
                o = b.order(oid)
                if o.price is not None and t >= t_fill and abs(float(o.price)) >= 0.11 - 1e-9:
                    b.fill(oid, abs(float(o.price)))
                    f = o.legs[0].fills[-1]
                    f.fill_id, f.filled_at = "F-" + oid, datetime.now(timezone.utc)
        CK.market = market
        market(CK.t)
        with bind(b, EE):
            eng = EE.EntryEngine(paper_trading=False)
            r1 = eng._place_single_leg(sig(), 1)
            CK.sleep(4.0)
            res = eng._place_single_leg(sig(), 1)
        PR.note_booked("RunawayContinuation", "TRADE-R6")
        TR.begin(CK.time())
        PR.step(paper_box=False)
        rungs = [dict(zip(PR.RUNG_COLS, r)) for r in _rows(ddb, "SELECT %s FROM entry_rung ORDER BY rowid"
                                                           % ", ".join(PR.RUNG_COLS))]
        fills = [dict(zip(PR.FILL_COLS, r)) for r in _rows(ddb, "SELECT %s FROM entry_fill ORDER BY rowid"
                                                           % ", ".join(PR.FILL_COLS))]
        out["walk"] = (len(rungs) == 2 and rungs[0]["walk_id"] != rungs[1]["walk_id"] and
                       [r["rung"] for r in rungs] == [1, 1] and rungs[0]["outcome"] == "NOFILL" and
                       rungs[1]["outcome"] == "FILLED" and rungs[1]["trade_id"] == "TRADE-R6" and
                       rungs[0]["trade_id"] is None and r0[0] is None and r1[0] is None and
                       all(r["walk_id"].startswith("SOFI  261204P00013000|open|single@") for r in rungs))
        out["prices/quote"] = (rungs and all(r["limit_px"] == 0.11 and r["q_rx"] is not None and r["q_bid"] == 0.10 and
                                             r["q_ev"] == 1234.567 for r in rungs))
        out["times"] = (rungs and rungs[0]["submit_at"] <= rungs[0]["ack_at"] and rungs[0]["cancel_req_at"] is not None
                        and rungs[0]["cancel_conf_at"] is not None and rungs[0]["cancel_conf_src"] in ("broker", "local_poll")
                        and rungs[1]["cancel_req_at"] is None)
        out["fill row"] = (len(fills) == 1 and fills[0]["walk_id"] == rungs[1]["walk_id"] and fills[0]["rung"] == 1 and
                           fills[0]["fill_qty"] == 1 and fills[0]["order_id"] == rungs[1]["order_id"] and
                           fills[0]["fill_id"] == "F-" + str(rungs[1]["order_id"]))
        out["returned"] = res[2] == 1
        # a rejected post: the broker rejects the resting order before its first read
        PR.reset()
        PR.REC.orphans = 0
        LR.reset_all()
        OG.reset(boot_clean=True)
        clear_oneshot()
        b2 = MisbehavingBroker()

        def mrej(t):
            set_quote(0.10, 0.12, CK.time() - 0.3)
            for oid in b2.working():
                b2.set_status(oid, "Rejected")
        CK.market = mrej
        mrej(CK.t)
        _real_place = b2.place_order

        async def _place_then_reject(*a, **k):
            r_ = await _real_place(*a, **k)
            for oid in b2.working():
                b2.set_status(oid, "Rejected")
            return r_
        b2.place_order = _place_then_reject
        with bind(b2, EE):
            EE.EntryEngine(paper_trading=False)._place_single_leg(sig(), 1)
        TR.begin(CK.time())
        PR.step(paper_box=False)
        rj = _rows(ddb, "SELECT outcome FROM entry_rung WHERE order_id IS NOT NULL ORDER BY rowid DESC LIMIT 1")
        out["rejected -> REJECTED"] = rj == [("REJECTED",)]
        # a raising post (place_order raises): UNCONFIRMED, no order id
        LR.reset_all()
        OG.reset(boot_clean=True)
        clear_oneshot()
        b3 = MisbehavingBroker()
        b3.script_place("raise")
        CK.market = lambda t: set_quote(0.10, 0.12, CK.time() - 0.3)
        CK.sleep(1.0)                                           # r191: the one-shot does not sleep; a later post
        with bind(b3, EE):
            EE.EntryEngine(paper_trading=False)._place_single_leg(sig(), 1)
        TR.begin(CK.time())
        PR.step(paper_box=False)
        r3 = [dict(zip(PR.RUNG_COLS, r)) for r in _rows(ddb, "SELECT %s FROM entry_rung WHERE order_id IS NULL"
                                                        % ", ".join(PR.RUNG_COLS))]
        out["raising post -> UNCONFIRMED"] = len(r3) == 1 and r3[0]["outcome"] == "UNCONFIRMED" and r3[0]["ack_at"] is None
        clear_oneshot()
        # r191: a LADDER plan's live walk (_place_single_leg, r182's hooks) still records every post: rung n of one walk
        PR.reset()
        PR.REC.orphans = 0
        LR.reset_all()
        OG.reset(boot_clean=True)
        RP.PRICING = "ladder"
        CK.sleep(1.0)
        b4 = MisbehavingBroker()
        CK.market = lambda t: set_quote(0.10, 0.12, CK.time() - 0.3)
        CK.market(CK.t)
        with bind(b4, EE):
            EE.EntryEngine(paper_trading=False)._place_single_leg(sig(), 1)
        RP.PRICING = "mark"
        TR.begin(CK.time())
        PR.step(paper_box=False)
        r4 = [dict(zip(PR.RUNG_COLS, r)) for r in _rows(ddb, "SELECT %s FROM entry_rung WHERE submit_at > ? ORDER BY rowid"
                                                        % ", ".join(PR.RUNG_COLS), (r3[0]["submit_at"] if r3 else 0,))]
        out["ladder walk: rungs 1..n of one walk"] = (len(r4) >= 1 and len({r["walk_id"] for r in r4}) == 1 and
                                                      [r["rung"] for r in r4] == list(range(1, len(r4) + 1)) and
                                                      b4.place_calls == len(r4))
        if not out["ladder walk: rungs 1..n of one walk"]:
            out["_r4"] = [(r["rung"], r["outcome"], r["limit_px"]) for r in r4] + [b4.place_calls]
        clear_oneshot()
        # the guard books a lost post's fill: entry_fill with NULL walk / rung
        from datetime import datetime as _d
        fake = SimpleNamespace(id="LOST1", legs=[SimpleNamespace(symbol=OCC, fills=[SimpleNamespace(
            fill_id="F-LOST", filled_at=_d.now(timezone.utc), fill_price=0.11, quantity=1)])])
        s_ = {"what": "single-leg entry", "lost": True, "symbols": [OCC],
              "booking": {"fn": lambda p, q, o: {"trade_id": "T-LOST"}, "basis": [(OCC, 1, +1)], "strategy": "R",
                          "rec_walk_id": "W", "rec_rung": 9}}
        OG._order_id_recorded = (lambda oid, _f=OG._order_id_recorded: False)
        OG._adopted_on = lambda syms: False
        OG._book_order("k", s_, "LOST1", fake)
        TR.begin(CK.time())
        PR.step(paper_box=False)
        fl = _rows(ddb, "SELECT walk_id, rung, fill_id FROM entry_fill WHERE order_id='LOST1'")
        out["guard lost-post fill: NULL walk"] = fl == [(None, None, "F-LOST")]
        # paper writes neither table
        n0 = _rows(ddb, "SELECT COUNT(*) FROM entry_rung")[0][0]
        import execution.paper_fill as PF
        PF.INSTANT = True
        EE.EntryEngine(paper_trading=True)._place_single_leg(sig(), 1)
        TR.begin(CK.time())
        PR.step(paper_box=True)
        out["paper writes nothing"] = _rows(ddb, "SELECT COUNT(*) FROM entry_rung")[0][0] == n0
        ok = all(out.values())
        return ok, f"{out} rungs={rungs}"
    finally:
        OCF.time, EE.time, EE.now_et, EE.entries_open = saved["OC.time"], saved["EE.time"], saved["EE.now_et"], \
            saved["EE.entries_open"]
        EE._hb_touch, OG._page, _oc.time = saved["EE._hb"], saved["OG._page"], saved["oc.time"]
        EE.EntryEngine._page_if_working = saved["EE.piw"]
        if "EE._lead_book" in saved:
            EE._lead_book, EE._LE.lead_limit = saved["EE._lead_book"], saved["LE.lead_limit"]
            EE._LE.read_book = saved["LE.read_book"]
        EE._RESTING.clear()
        EE._SPENT.clear()
        PR.reset()


if __name__ == "__main__":
    try:
        _rc = main()
    finally:
        _cleanup()
    sys.exit(_rc)
