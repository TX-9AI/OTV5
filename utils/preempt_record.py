"""
utils/preempt_record.py  v5.1
v5.1  2026-12-26  OTV5 r223 (PRE.8; REC-20261218-6; the operator 2026-12-26 "yes") — NO PREPARED-PLAN ROW IS LOST TO "database
      is locked", AND A ROW THAT IS LOST ANYWAY IS AN ERROR. THE CAUSE, FROM THE CODE: this writer had its OWN connection
      to derived_store.db with a 0.25 s busy timeout, beside the bot's one DerivedStore connection, and the bot's
      connection holds an open write transaction across the step: main._note_evaluation writes a strategy_note row
      (derived/notes.NoteWriter.write, no commit) after every asked strategy, and the next commit is the plan board's at
      the start of the NEXT tick (derived/plans close_tick). So on nearly every asked tick the step met a held write
      lock, the 0.25 s wait lost, and the tick's prepared_plan_tick rows were dropped by design (contract s4 "not
      retried"), with their bar_outcome evidence pruned. S3 holds 4 prepared_plan_tick rows and 4 bar_outcome rows in
      all since r191 (12-18 AMZN, 12-22 GOOGL and UNH, 12-23 SPX): each a TAKE tick, where gate_report.fired's commit
      happened to release the lock first. entry_rung / entry_fill were kept buffered and written later (not lost). The
      WARNING throttle (one line per 15 min, with an event count) is why 2-5 lines a box-day stood for every lost tick.
      THE FIX: (1) THE SINGLE WRITER - the step writes through the bot's own DerivedStore connection (its lock, one
      SAVEPOINT, then commit), so no lock inside the process can stand against it; its busy timeout is set to BUSY_S
      for these statements and restored (another process's lock is still bounded: the tick never waits longer than
      before). A failed statement rolls back only to the savepoint (the connection's other pending writes are kept).
      Own connection only when there is no DerivedStore for this path (a tool, a test on another file). (2) RETRY - a
      failed write keeps the tick's prepared_plan_tick rows and its decided bar_outcome rows (the bars are decided once,
      as before) and writes them at the next step, with the buffered entry_rung / entry_fill rows. (3) A LOST ROW IS AN
      ERROR - a row dropped because a buffer is full (MAX_ROWS), a failed write at the clean stop, or a step that raised
      logs at ERROR ("... LOST ...", the count and the process's total), one line per LOST_EVERY_S at most; the clean
      stop logs the session total at ERROR when any row was lost. A failed write that keeps its rows stays a throttled
      WARNING. Record only, as before: no decision, order, timing or sizing path reads any of it. Gate NEW
      tests/check_preempt_lock.py.
v5.0  2026-12-12  OTV5 r191 (PRE.7; record only) — new. THE PREPARED-PLAN RECORD: PER TICK, WHAT THE PLAN WOULD BUY AND
      WHAT IT SAW; PER CLOSED 1m BAR, HOW THE 50 WAS DECIDED; PER POSTED ENTRY ORDER AND PER BROKER FILL, WHEN AND AT
      WHAT (REC-20261128-16, the operator 2026-11-28: "Agree"). The column contract is the AGREED shared contract v1.1b
      (OTVpro docs/design/PREPARED_PLAN_RECORD.md v1.4 at OTVpro bef69ae, sha256 d4fc2efa...3530f; v1.1a + PRO-0059),
      with CTL-0033 s2's bar_outcome write-timing text (in that file since its v1.1). Items 1-7 and 9 only: item 8
      (option_prints) needs its own yes and is NOT built.

      RECORD ONLY. Every value is written after the verdict and is read by no decision, order, timing or sizing path.
      No broker call, no config key, no env read. ENABLED = False turns every entry point into a no-op (the gate's off
      mode, not a knob).

      FOUR TABLES in derived_store.db (beside plan_tick), each row written ONCE and never updated:
        prepared_plan_tick  one row per (system, symbol, strategy, direction, plan_ts_epoch) on a tick where the plan
                            was ASKED inside its window: Runaway from the first tick with a direction and tp50 to the
                            first TAKE or the cutoff (OBS.1 observed ticks are not written), PARK 11:01-11:03 (items 4
                            and 6 NULL). Items 1-7 of contract s2.
        bar_outcome         one row per closed 1m bar of a Runaway key with a prepared_plan_tick row, written by the
                            CTL-0033 C1 timing rule (pending from the bar's first row; rule 1 not beyond / no close at
                            the first step past the close; rule 2 beyond at the same process's deciding row; rule 3
                            beyond with no deciding row possible; rule 4 every pending bar at a clean stop and at boot;
                            precedence ACC > LATCH > UNDECIDED > REJ > NONE; TAKE is the verdict, not a booking).
        entry_rung          one row per LIVE entry order posted (OTV5 r178 MARK.2: each rapid mark order post IS a rung;
                            a ladder walk's rungs as before), written when its fate is known: FILLED / PARTIAL / NOFILL /
                            REJECTED / UNCONFIRMED. walk_id = intent_key + '@' + repr(first post's submit_at); rung is
                            1-based over the walk's life (ladder: LadderState.rung + 1 at post).
        entry_fill          one row per broker fill of those orders (partials included), and the fills the order guard
                            books later (walk_id / rung NULL only for a lost post's order).
      The trade roll-up adds NO trades column (contract v1.1b s5.3: the five names map onto OTV5 r168 FILL.5's columns).

      WHERE IT RUNS (contract s4). The plans hand references to note_prepare() and do nothing else there; every extra
      read (quote_series, last_trade, feed_meta), every Black-Scholes solve and every SQLite write runs in step(), which
      main.py calls after attempt_new_entry returns and before the observing sleep. The rung / fill calls only append to
      a bounded buffer; step() writes them. One transaction per step (r223: a SAVEPOINT on the bot's own DerivedStore
      connection, BUSY_S busy timeout for its statements): a failure writes nothing for that step, KEEPS its rows for the
      next step (r223; was: the tick's rows dropped) and logs once per LOG_EVERY_S; a row actually dropped logs at ERROR.
      Never raises.

      THE PUSH (contract s8): warehouse/s3_push.push_rowid ships these tables by a rowid high-water cursor
      (WHERE rowid > ? ORDER BY rowid LIMIT ?), each object filed under the ET day of its rows' ts_epoch; they are not
      in push_series (ts_epoch cursor) nor push_derived (whole-table CDC, push-day dt=). READERS fold across partitions
      keeping the newest pushed_at_utc per (symbol, NATURAL_KEY[table]) (CTL-0031 s3); fold_versions() is that rule.
"""
from __future__ import annotations

import json
import logging
import math
import os
import sqlite3
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

ENABLED = True
SYSTEM = "OTV5"
CONTRACT = "v1.1b"
ET = ZoneInfo("America/New_York")
BUSY_S = 0.25
LOG_EVERY_S = 900.0
LOST_EVERY_S = 60.0              # r223 (PRE.8): a LOST row's ERROR line, at most one per minute (with the count)
MAX_ROWS = 2_000                 # bounded buffers (rungs / fills / notes per step)
W_POLICY = "PRE_W1_0.5_G1"       # contract s2.7: one shadow policy per contract version
W_WIGGLE = 0.5
W_LATENCY_S = 1.0                # the study's "+1 s"
W_REPRICE_S = 6.0
W_CANCEL_BUDGET_S = 15.0         # G1's first post-close tick budget: bar_start + 60 + 15
DH_EPS = 0.005
YEAR_S = 365.0 * 86400.0
RUNAWAY = "RunawayContinuation"
PARK = "PARK"

TABLES = ("prepared_plan_tick", "bar_outcome", "entry_rung", "entry_fill")
NATURAL_KEY = {
    "prepared_plan_tick": ("system", "symbol", "strategy", "direction", "plan_ts_epoch"),
    "bar_outcome": ("system", "symbol", "strategy", "direction", "bar_start_epoch"),
    "entry_rung": ("system", "symbol", "walk_id", "rung"),
    "entry_fill": ("system", "symbol", "order_id", "fill_id"),
}

PPT_COLS = (
    "system", "symbol", "strategy", "direction", "plan_ts_epoch", "tick_id", "boot_epoch", "tick_start_epoch",
    "verdict", "gate", "lane", "fired_trade_id",
    "cand_occ", "cand_streamer", "cand_strike", "cand_expiry", "cand_right", "cand_pick_json", "cand_quote_age_s",
    "q_bid", "q_ask", "q_mark", "q_mark_used", "q_mark_rule", "q_bid_size", "q_ask_size", "q_ev", "q_seq",
    "q_bid_ev", "q_ask_ev", "q_rx", "q_used",
    "g_iv", "g_delta", "g_gamma", "g_spot", "g_t_years", "g_rate", "g_div", "v_iv", "v_delta", "v_gamma", "v_ev", "v_rx",
    "pm_tp50", "pm_ds", "pm_mark", "pm_delta_star", "a_dh_delta_star", "pm_limit", "pm_lead_s",
    "u_used", "u_used_src", "u_used_rx", "u_last", "u_last_ev", "u_last_rx", "u_bid", "u_ask", "u_bid_ev", "u_ask_ev",
    "a_fifty_pending", "a_fifty_accepted", "a_bar_s", "a_beyond_tick", "a_beyond_stream", "a_atr5", "a_dist_atr5",
    "a_dh_first", "a_dh_held_s", "a_dh_min", "a_dh_n",
    "w_policy", "w_wiggle", "w_post_at", "w_limit", "w_reprices_json", "w_cancel_at", "w_touch_strict_at",
    "w_touch_through_at", "w_print_at",
    "ts_epoch",
)
_INT_COLS = {"tick_id", "q_bid_size", "q_ask_size", "q_seq", "a_fifty_pending", "a_fifty_accepted", "a_beyond_tick",
             "a_beyond_stream", "a_dh_n"}
_TEXT_COLS = {"system", "symbol", "strategy", "direction", "verdict", "gate", "lane", "fired_trade_id", "cand_occ",
              "cand_streamer", "cand_expiry", "cand_right", "cand_pick_json", "q_mark_rule", "u_used_src", "w_policy",
              "w_reprices_json"}
_NOT_NULL = {"system", "symbol", "strategy", "direction", "plan_ts_epoch", "tick_id", "boot_epoch", "tick_start_epoch",
             "verdict", "lane", "ts_epoch"}


def _coltype(c):
    return "TEXT" if c in _TEXT_COLS else ("INTEGER" if c in _INT_COLS else "REAL")


SCHEMA = (
    "CREATE TABLE IF NOT EXISTS prepared_plan_tick (\n    "
    + ",\n    ".join("%s %s%s" % (c, _coltype(c), " NOT NULL" if c in _NOT_NULL else "") for c in PPT_COLS)
    + ",\n    PRIMARY KEY (system, symbol, strategy, direction, plan_ts_epoch))",
    """CREATE TABLE IF NOT EXISTS bar_outcome (
    system TEXT NOT NULL, symbol TEXT NOT NULL, strategy TEXT NOT NULL, direction TEXT NOT NULL,
    bar_start_epoch REAL NOT NULL, bar_close_epoch REAL NOT NULL, close_px REAL, tp50 REAL NOT NULL,
    decide_plan_ts REAL, outcome TEXT NOT NULL, veto TEXT, ts_epoch REAL NOT NULL,
    PRIMARY KEY (system, symbol, strategy, direction, bar_start_epoch))""",
    """CREATE TABLE IF NOT EXISTS entry_rung (
    system TEXT NOT NULL, symbol TEXT NOT NULL, strategy TEXT NOT NULL, walk_id TEXT NOT NULL, trade_id TEXT,
    rung INTEGER NOT NULL, order_id TEXT, why TEXT NOT NULL, submit_at REAL NOT NULL, limit_px REAL NOT NULL,
    q_bid REAL, q_ask REAL, q_ev REAL, q_rx REAL, ack_at REAL, broker_received_at REAL, cancel_req_at REAL,
    cancel_conf_at REAL, cancel_conf_src TEXT, outcome TEXT NOT NULL, ts_epoch REAL NOT NULL,
    PRIMARY KEY (system, symbol, walk_id, rung))""",
    """CREATE TABLE IF NOT EXISTS entry_fill (
    system TEXT NOT NULL, symbol TEXT NOT NULL, walk_id TEXT, rung INTEGER, order_id TEXT NOT NULL,
    fill_id TEXT NOT NULL, fill_at REAL NOT NULL, fill_px REAL NOT NULL, fill_qty INTEGER NOT NULL,
    read_at REAL NOT NULL, ts_epoch REAL NOT NULL,
    PRIMARY KEY (system, symbol, order_id, fill_id))""",
)
RUNG_COLS = ("system", "symbol", "strategy", "walk_id", "trade_id", "rung", "order_id", "why", "submit_at", "limit_px",
             "q_bid", "q_ask", "q_ev", "q_rx", "ack_at", "broker_received_at", "cancel_req_at", "cancel_conf_at",
             "cancel_conf_src", "outcome", "ts_epoch")
FILL_COLS = ("system", "symbol", "walk_id", "rung", "order_id", "fill_id", "fill_at", "fill_px", "fill_qty",
             "read_at", "ts_epoch")
BAR_COLS = ("system", "symbol", "strategy", "direction", "bar_start_epoch", "bar_close_epoch", "close_px", "tp50",
            "decide_plan_ts", "outcome", "veto", "ts_epoch")
# the feed-side chain_marks columns (contract s2.2 "Feed change"); data/options_chain stashes them per read
FEED_COLS = ("q_rx", "q_event_time", "q_seq", "bid_time", "ask_time", "bid_size", "ask_size", "g_rx", "g_time",
             "bid_present", "ask_present")

def _vals(cols):
    return " (%s) VALUES (%s)" % (", ".join(cols), ",".join("?" * len(cols)))


# the writers, one literal per table (tests/gen_write_map reads the INSERT text)
INS_PPT = "INSERT OR IGNORE INTO prepared_plan_tick" + _vals(PPT_COLS)
INS_BAR = "INSERT OR IGNORE INTO bar_outcome" + _vals(BAR_COLS)
INS_RUNG = "INSERT OR IGNORE INTO entry_rung" + _vals(RUNG_COLS)
INS_FILL = "INSERT OR IGNORE INTO entry_fill" + _vals(FILL_COLS)
_INS = {"prepared_plan_tick": INS_PPT, "bar_outcome": INS_BAR, "entry_rung": INS_RUNG, "entry_fill": INS_FILL}


def _ins_sql(table, cols):
    return _INS[table]

_clock = time.time                                              # the gate pins it




# ── small value helpers (s1: NaN / inf -> NULL; sizes truncated toward zero; *_ev ms -> s, <= 0 -> NULL) ─────────────
def _num(v):
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _pos(v):
    f = _num(v)
    return f if f is not None and f > 0 else None


def _ev(ms):
    f = _num(ms)
    return f / 1000.0 if f is not None and f > 0 else None


def _size(v):
    f = _num(v)
    return int(f) if f is not None else None


class _Throttle:
    def __init__(self, level=logging.WARNING, every=None):
        self.last, self.n = 0.0, 0
        self.level, self.every = level, every                   # r223: the LOST throttle logs at ERROR, each minute

    def warn(self, msg, *args):
        self.n += 1
        try:
            now = time.monotonic()
            if self.last == 0.0 or now - self.last >= (LOG_EVERY_S if self.every is None else self.every):
                self.last = now
                logger.log(self.level, "PRE.7 preempt_record: " + msg + " (%d event(s) since the last line)",
                           *args, self.n)
                self.n = 0
        except Exception:                                       # noqa: BLE001
            pass


_THR = _Throttle()
_LOST = _Throttle(logging.ERROR, LOST_EVERY_S)                  # r223 (PRE.8): a row this process dropped


def _symbol() -> str:
    try:
        from config import INSTRUMENT
        return str(INSTRUMENT or "")
    except Exception:                                           # noqa: BLE001
        return ""


# ── the bot-computed greeks (contract s2.3, exact) ──────────────────────────────────────────────────────────────────
def _N(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _phi(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_iv(price, S, K, T, call):
    """fill_observers.implied_vol (bisection on [1e-4, 5.0], 60 halvings, the midpoint) or None (its own guard)."""
    try:
        if price is None or S is None or K is None or T is None:
            return None
        from execution.fill_observers import implied_vol
        return implied_vol(float(price), float(S), float(K), float(T), bool(call))
    except Exception:                                           # noqa: BLE001
        return None


def bs_delta_gamma(S, K, T, v, call):
    try:
        if None in (S, K, T, v) or S <= 0 or K <= 0 or T <= 0 or v <= 0:
            return None, None
        d1 = (math.log(S / K) + 0.5 * v * v * T) / (v * math.sqrt(T))
        delta = _N(d1) if call else _N(d1) - 1.0
        gamma = _phi(d1) / (S * v * math.sqrt(T))
        return delta, gamma
    except (ValueError, ZeroDivisionError, OverflowError):
        return None, None


def expiry_close_epoch(expiry):
    try:
        from execution.fill_observers import _expiry_close
        return _expiry_close({"expiry": expiry})
    except Exception:                                           # noqa: BLE001
        return None


def strict_mid(bid, ask):
    """q_mark: (bid + ask) / 2 only when bid > 0 and ask >= bid; else None."""
    if bid is None or ask is None or not (bid > 0) or ask < bid:
        return None
    return (bid + ask) / 2.0


def _snap_down(px, symbol, bid, ask):
    """Down to the underlying's venue increment (execution/tick_size.resolve via entry_ladder._increment):
    tick_size.snap_fill's sell side with no bid floor. The contract's `_snap_mark_in_our_favour(q_mark, inc,
    sell=False)` (a buy's mark rounded DOWN) left the tree at OTV5 r177 ROUND.1; this is its arithmetic."""
    try:
        from execution.entry_ladder import _increment
        from execution.tick_size import snap_fill
        inc = _increment(symbol, px, bid or 0.0, ask or 0.0)
        return snap_fill(px, "sell", inc=inc)
    except Exception:                                           # noqa: BLE001
        return None


def pm_limit_of(q_mark, q_bid, q_ask, delta, gamma, ds, symbol):
    """(pm_mark, pm_limit) from s2.4: pm_mark = q_mark + delta ds + 0.5 gamma ds^2; pm_limit = max(q_bid, min(pm_mark,
    snapped_mark) - W (q_ask - q_bid)), unsnapped."""
    if None in (q_mark, delta, gamma, ds):
        return None, None
    pm = q_mark + delta * ds + 0.5 * gamma * ds * ds
    if q_bid is None or q_ask is None:
        return pm, None
    sm = _snap_down(q_mark, symbol, q_bid, q_ask)
    if sm is None:
        return pm, None
    return pm, max(q_bid, min(pm, sm) - W_WIGGLE * (q_ask - q_bid))


def w_limit_of(pm_limit, q_bid, symbol, q_ask=None):
    """w_limit: pm_limit snapped DOWN to the venue increment, floored at the bid ("snapped" by definition)."""
    if pm_limit is None:
        return None
    s = _snap_down(pm_limit, symbol, q_bid, q_ask)
    if s is None:
        return None
    return max(s, q_bid) if q_bid is not None else s


def atr5(df_1m, bar_start):
    """a_atr5 (PREREG s2 / code/episodes.py:66): the mean 1m true range (from the previous close) over the last 14
    CLOSED bars before bar_start, x sqrt(5); over min(14, n) ranges when 5 <= n < 14; None under 5 ranges."""
    try:
        if df_1m is None or len(df_1m) < 2:
            return None
        from utils.time_utils import _epoch_s
        idx = list(df_1m.index)
        hi, lo, cl = list(df_1m["high"]), list(df_1m["low"]), list(df_1m["close"])
        keep = [i for i, ix in enumerate(idx) if (_epoch_s(ix) or 1e18) + 60.0 <= bar_start + 1e-6]
        trs = []
        for i in keep:
            if i == 0:
                continue
            pc = float(cl[i - 1])
            h, lw = float(hi[i]), float(lo[i])
            trs.append(max(h - lw, abs(h - pc), abs(lw - pc)))
        trs = trs[-14:]
        if len(trs) < 5:
            return None
        return (sum(trs) / len(trs)) * math.sqrt(5.0)
    except Exception:                                           # noqa: BLE001
        return None


def close_px_of(df_1m, bar_start):
    """The bar's close as the plan reads it (df_1m), or None when the frame lacks that bar."""
    try:
        if df_1m is None or len(df_1m) == 0:
            return None
        from utils.time_utils import _epoch_s
        for ix, c in zip(reversed(list(df_1m.index)), reversed(list(df_1m["close"]))):
            s = _epoch_s(ix)
            if s is None:
                continue
            if abs(s - bar_start) < 0.5:
                return _num(c)
            if s < bar_start - 0.5:
                return None
        return None
    except Exception:                                           # noqa: BLE001
        return None


def beyond(px, tp50, direction):
    if px is None or tp50 is None:
        return False
    return px > tp50 if direction == "long" else px < tp50


def outcome_of(rows, close_px, tp50, direction, deciding=None, closed_out=False):
    """(outcome, decide_plan_ts, veto) by CTL-0033 C1's precedence. rows: this bar's rows (dicts with verdict,
    a_beyond_stream, a_dist_atr5); deciding: the deciding row (dict) or None; closed_out: the plan can no longer be
    asked this session (rule 3), or a clean stop / boot (rule 4). Returns None when the bar must stay pending."""
    take = any(r.get("verdict") == "TAKE" for r in rows)
    if close_px is not None and beyond(close_px, tp50, direction):
        if deciding is not None:
            v = deciding.get("verdict")
            if v == "TAKE":
                return "ACC-FIRE", deciding.get("plan_ts_epoch"), None
            veto = "LOG-ONLY" if v == "LOG-ONLY" else deciding.get("gate")
            return "ACC-NOFIRE", deciding.get("plan_ts_epoch"), veto
        if not closed_out:
            return None
        return ("LATCH-FIRE" if take else "UNDECIDED"), None, None
    if take:
        return "LATCH-FIRE", None, None
    if close_px is None:
        return "UNDECIDED", None, None
    for r in rows:
        if r.get("a_beyond_stream") == 1 or (r.get("a_dist_atr5") is not None and r["a_dist_atr5"] <= 0.25):
            return "REJ", None, None
    return "NONE", None, None


def fold_versions(objects):
    """CTL-0031 s3 reader rule for these tables: given pushed objects (the s3_push envelope: datatype, symbol,
    pushed_at_utc, record = [rows]), keep per (symbol, NATURAL_KEY[table]) the row from the newest pushed_at_utc.
    -> {table: [rows]}. Rows are never updated on the box, so two versions differ only by a re-push."""
    best = {}
    for o in objects or []:
        try:
            t = o.get("datatype")
            nk = NATURAL_KEY.get(t)
            if nk is None:
                continue
            at = str(o.get("pushed_at_utc") or "")
            for r in o.get("record") or []:
                k = (t, str(o.get("symbol") or ""), tuple(r.get(c) for c in nk))
                if k not in best or at >= best[k][0]:
                    best[k] = (at, r)
        except Exception:                                       # noqa: BLE001
            continue
    out = {}
    for (t, _s, _k), (_at, r) in sorted(best.items(), key=lambda kv: (kv[0][0], repr(kv[0][2]))):
        out.setdefault(t, []).append(r)
    return out


# ── the recorder ────────────────────────────────────────────────────────────────────────────────────────────────────
class _Recorder:
    def __init__(self):
        self.pid = os.getpid()
        self.boot_epoch = None
        self.notes = []                    # (strategy, t, prep, refs) of this tick
        self.price = None                  # {"src", "rx", "price"} of the tick's ctx price
        self.booked = {}                   # strategy -> trade_id booked this tick
        self.rungs = []                    # entry_rung rows waiting for step()
        self.fills = []                    # entry_fill rows waiting for step()
        self.walks = {}                    # intent key -> {"first": submit_at, "n": rungs, "seen": mono}
        self.pending = {}                  # (strategy, direction) -> {bar_start: {"rows": [...], "tp50": x}}
        self.orphans = None                # boot: earlier processes' bars, loaded once
        self.wstate = {}                   # (strategy, direction) -> would-post order state
        self.dh = {}                       # (strategy, direction) -> delta-hold state of the current bar
        self.prev_q_used = {}              # (strategy, direction) -> the previous row's q_used
        self.df_last = None                # the newest df_1m a step saw (a clean stop's close reads)
        self._db = None
        self._path = None
        self._lk = threading.Lock()
        self.errors = 0
        self.steps = 0
        self.dropped = 0
        self.kept_ppt = []                 # r223 (PRE.8): prepared_plan_tick rows a failed write kept for the next step
        self.kept_bars = []                # r223: decided bar_outcome rows a failed write kept
        self.lost = 0                      # r223: rows this process dropped (each counted in an ERROR line)
        self._ddl = None                   # r223: id() of the shared connection the four tables were created on

    def lose(self, n, why) -> None:
        """r223 (PRE.8) - n rows dropped: counted, and an ERROR line (at most one per LOST_EVERY_S, with the count)."""
        try:
            if n <= 0:
                return
            self.lost += int(n)
            _LOST.warn("%d row(s) LOST (%s); %d lost by this process", int(n), why, self.lost)
        except Exception:                                       # noqa: BLE001
            pass

    def _bound(self, rows, what):
        """r223 - the kept rows, the newest MAX_ROWS; the overflow is LOST (an ERROR)."""
        if len(rows) <= MAX_ROWS:
            return rows
        self.lose(len(rows) - MAX_ROWS, "%s backlog over %d rows" % (what, MAX_ROWS))
        return rows[-MAX_ROWS:]

    def _shared(self):
        """r223 (PRE.8) - the bot's one DerivedStore (data.derived_store.get_derived_store()) when it serves this
        process's derived_db_path(), else None. Writing through it is what makes the strategy_note transaction the
        bot holds across a tick no obstacle: same connection, same transaction."""
        try:
            from data import derived_store as _ds
            st = _ds.get_derived_store()
            if st is not None and os.path.realpath(st.path) == os.path.realpath(_ds.derived_db_path()):
                return st
        except Exception:                                       # noqa: BLE001
            pass
        return None

    # the writer ---------------------------------------------------------------------------------------------------
    def _conn(self):
        from data.derived_store import derived_db_path
        p = derived_db_path()
        if self._db is None or self._path != p:
            c = sqlite3.connect(p, timeout=BUSY_S, check_same_thread=False)
            c.execute("PRAGMA journal_mode=WAL;")
            c.execute("PRAGMA synchronous=NORMAL;")
            for s in SCHEMA:
                c.execute(s)
            c.commit()
            self._db, self._path = c, p
        return self._db

    def _drop_conn(self):
        try:
            if self._db is not None:
                self._db.close()
        except Exception:                                       # noqa: BLE001
            pass
        self._db = None

    @staticmethod
    def _ins(c, ppt, bars, rungs, fills) -> None:
        if ppt:
            c.executemany(INS_PPT, [tuple(r.get(k) for k in PPT_COLS) for r in ppt])
        if bars:
            c.executemany(INS_BAR, [tuple(r.get(k) for k in BAR_COLS) for r in bars])
        if rungs:
            c.executemany(INS_RUNG, [tuple(r.get(k) for k in RUNG_COLS) for r in rungs])
        if fills:
            c.executemany(INS_FILL, [tuple(r.get(k) for k in FILL_COLS) for r in fills])

    def _write(self, ppt, bars, rungs, fills) -> bool:
        """Raises on a failed write (nothing of this call is then in the store). r223 (PRE.8): through the bot's own
        DerivedStore connection when there is one - its lock, a SAVEPOINT (a failure rolls back to it only: the
        connection's other pending writes stay), its busy timeout BUSY_S for these statements then restored, and a
        commit (which also commits the connection's pending strategy_note rows: record-only rows, a tick early)."""
        if not (ppt or bars or rungs or fills):
            return True
        st = self._shared()
        if st is None:
            c = self._conn()
            with c:
                self._ins(c, ppt, bars, rungs, fills)
            return True
        self._drop_conn()                                       # never a second connection of ours beside it
        with st._lock:
            c = st.conn
            old = c.execute("PRAGMA busy_timeout").fetchone()[0]
            c.execute("PRAGMA busy_timeout=%d" % int(BUSY_S * 1000))
            try:
                c.execute("SAVEPOINT pre7_rec")
                try:
                    if self._ddl != id(c):
                        for s_ in SCHEMA:
                            c.execute(s_)
                    self._ins(c, ppt, bars, rungs, fills)
                    c.execute("RELEASE pre7_rec")
                except BaseException:
                    c.execute("ROLLBACK TO pre7_rec")
                    c.execute("RELEASE pre7_rec")
                    raise
                self._ddl = id(c)
                try:
                    c.commit()
                except Exception as exc:                        # noqa: BLE001
                    # the rows are in the connection's open transaction; its next commit (the plan board's, next
                    # tick) carries them. Not a loss.
                    _THR.warn("commit deferred to the store's next commit: %s", exc)
            finally:
                c.execute("PRAGMA busy_timeout=%d" % int(old))
        return True

    # feed-store reads (local, read-only, after the decision) ------------------------------------------------------
    def _feed(self):
        try:
            from utils.paths import feed_db_path
            c = sqlite3.connect("file:%s?mode=ro" % feed_db_path(), uri=True, timeout=BUSY_S)
            return c
        except Exception:                                       # noqa: BLE001
            return None

    @staticmethod
    def _last_trade_at(fc, sym, t):
        try:
            r = fc.execute("SELECT price, ev_time, ts_epoch FROM last_trade WHERE symbol=? AND ts_epoch<=? "
                           "ORDER BY ts_epoch DESC LIMIT 1", (sym, t)).fetchone()
            return r
        except Exception:                                       # noqa: BLE001
            return None

    @staticmethod
    def _prints_between(fc, sym, a, b):
        try:
            return fc.execute("SELECT ts_epoch, price FROM last_trade WHERE symbol=? AND ts_epoch>=? AND ts_epoch<=? "
                              "ORDER BY ts_epoch", (sym, a, b)).fetchall()
        except Exception:                                       # noqa: BLE001
            return []

    @staticmethod
    def _quotes_between(fc, ss, a, b, lo_open=True):
        try:
            op = ">" if lo_open else ">="
            return fc.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol=? AND "
                              "ts_epoch %s ? AND ts_epoch<=? ORDER BY ts_epoch" % op, (ss, a, b)).fetchall()
        except Exception:                                       # noqa: BLE001
            return []

    @staticmethod
    def _quote_at(fc, ss, t):
        try:
            return fc.execute("SELECT ts_epoch, bid_price, ask_price FROM quote_series WHERE streamer_symbol=? AND "
                              "ts_epoch<=? ORDER BY ts_epoch DESC LIMIT 1", (ss, t)).fetchone()
        except Exception:                                       # noqa: BLE001
            return None

    @staticmethod
    def _feed_meta_1m(fc, sym):
        try:
            r = fc.execute("SELECT last_write_epoch FROM feed_meta WHERE symbol=? AND interval='1m'",
                           (sym,)).fetchone()
            return _pos(r[0]) if r else None
        except Exception:                                       # noqa: BLE001
            return None

    # one row -------------------------------------------------------------------------------------------------------
    def _row(self, strategy, t, prep, refs, fc, sym, tick_start, lane_of, now):
        r = dict.fromkeys(PPT_COLS)
        r.update(system=SYSTEM, symbol=sym, strategy=strategy, direction=str(getattr(prep, "direction", "") or ""),
                 plan_ts_epoch=float(t.ts), tick_id=int(t.n), boot_epoch=self.boot_epoch,
                 tick_start_epoch=tick_start, ts_epoch=now)
        plan = getattr(t, "plan", None)
        v = str(getattr(t, "verdict", "") or "")
        if not v and plan is not None and getattr(plan, "_last", (None,))[0] == t.n:
            v = str(plan._last[1] or "")
        r["verdict"] = v or "NO PLAN"
        gate = None
        if r["verdict"] != "TAKE":
            for name, (_val, ok) in (getattr(t, "checks", {}) or {}).items():
                if ok is False:
                    gate = name
                    break
        r["gate"] = gate
        r["lane"] = lane_of(strategy)
        r["fired_trade_id"] = self.booked.get(strategy) if r["verdict"] == "TAKE" else None

        chain = refs.get("chain")
        rec_rows = getattr(chain, "_rec_rows", None) or {}
        q_used = _pos(getattr(chain, "marks_read_epoch", None)) if chain is not None else None
        r["q_used"] = q_used
        price = refs.get("price_now")
        u_used = _pos(price)
        r["u_used"] = u_used
        ps = self.price or {}
        if u_used is not None and ps.get("price") is not None and abs(float(ps["price"]) - u_used) < 1e-12 \
                and ps.get("src") in ("candle_1m_close", "rest_mark", "rest_mid", "rest_last", "cache"):
            r["u_used_src"] = ps.get("src")
            r["u_used_rx"] = _pos(ps.get("rx"))

        # item 1 — the candidate
        c, pick = None, None
        if strategy == RUNAWAY:
            pick = self._runaway_pick(t, prep, refs, u_used)
            c = pick.get("c")
            r["cand_pick_json"] = pick.get("json")
        else:
            c = getattr(t, "_rec_cand", None) or getattr(prep, "contract", None)
        if c is not None:
            r["cand_occ"] = str(getattr(c, "symbol", "") or "") or None
            r["cand_streamer"] = str(getattr(c, "streamer_symbol", "") or "") or None
            r["cand_strike"] = _num(getattr(c, "strike", None))
            r["cand_expiry"] = str(getattr(c, "expiry", "") or "")[:10] or None
            ot = str(getattr(c, "option_type", "") or "").upper()
            r["cand_right"] = "C" if ot.startswith("C") else ("P" if ot.startswith("P") else None)

        # item 2 — the candidate's quote as used (the same SELECT, contract s2.2 P6)
        row = rec_rows.get(r["cand_streamer"]) if r["cand_streamer"] else None
        layout = getattr(chain, "_rec_layout", None) or ()
        g = (lambda k: row[layout.index(k)] if (row is not None and k in layout) else None)
        in_quotes = row is not None and ((_num(g("bid")) or 0) > 0 or (_num(g("ask")) or 0) > 0)
        in_greeks = row is not None and any(_num(g(k)) for k in ("delta", "gamma", "theta", "vega", "iv"))
        if c is not None and in_quotes:
            bp, ap = g("bid_present"), g("ask_present")
            r["q_bid"] = _num(getattr(c, "bid", None)) if bp == 1 else None
            r["q_ask"] = _num(getattr(c, "ask", None)) if ap == 1 else None
            r["q_mark_used"] = _num(getattr(c, "mark", None))
            r["q_mark_rule"] = "chain_mid_or_side" if r["q_mark_used"] is not None else None
            r["q_bid_size"], r["q_ask_size"] = _size(g("bid_size")), _size(g("ask_size"))
            r["q_ev"], r["q_seq"] = _ev(g("q_event_time")), _size(g("q_seq"))
            r["q_bid_ev"], r["q_ask_ev"] = _ev(g("bid_time")), _ev(g("ask_time"))
            r["q_rx"] = _pos(g("q_rx"))
        r["q_mark"] = strict_mid(r["q_bid"], r["q_ask"])
        if q_used is not None and r["q_rx"] is not None:
            r["cand_quote_age_s"] = q_used - r["q_rx"]
        if c is not None and in_greeks:
            r["v_iv"], r["v_delta"], r["v_gamma"] = (_num(getattr(c, "iv", None)), _num(getattr(c, "delta", None)),
                                                     _num(getattr(c, "gamma", None)))
            r["v_ev"], r["v_rx"] = _ev(g("g_time")), _pos(g("g_rx"))

        # item 3 — the bot-computed greeks
        call = r["cand_right"] == "C"
        T = None
        ec = expiry_close_epoch(r["cand_expiry"]) if r["cand_expiry"] else None
        if ec is not None and q_used is not None:
            T = (ec - q_used) / YEAR_S
        if r["q_mark"] is not None:
            iv = bs_iv(r["q_mark"], u_used, r["cand_strike"], T, call)
            if iv is not None:
                r["g_iv"], r["g_spot"], r["g_t_years"], r["g_rate"], r["g_div"] = iv, u_used, T, 0.0, 0.0
                r["g_delta"], r["g_gamma"] = bs_delta_gamma(u_used, r["cand_strike"], T, iv, call)
        if r["g_iv"] is None and u_used is not None and T is not None:
            r["g_spot"], r["g_t_years"] = u_used, T

        # item 5 — the underlying
        if fc is not None:
            if q_used is not None:
                lt = self._last_trade_at(fc, sym, q_used)
                if lt:
                    r["u_last"], r["u_last_ev"], r["u_last_rx"] = _num(lt[0]), _ev(lt[1]), _pos(lt[2])
        urow = rec_rows.get(sym)
        if urow is not None and sym.upper() != "SPX":
            ub = urow[layout.index("bid")] if "bid" in layout else None
            ua = urow[layout.index("ask")] if "ask" in layout else None
            bp = urow[layout.index("bid_present")] if "bid_present" in layout else None
            ap = urow[layout.index("ask_present")] if "ask_present" in layout else None
            r["u_bid"] = _num(ub) if bp == 1 else None
            r["u_ask"] = _num(ua) if ap == 1 else None
            if "bid_time" in layout:
                r["u_bid_ev"], r["u_ask_ev"] = _ev(urow[layout.index("bid_time")]), _ev(urow[layout.index("ask_time")])

        if strategy != RUNAWAY:
            return r, None
        # items 4, 6, 7 — Runaway only
        tp50 = _num(getattr(prep, "tp50", None))
        d = r["direction"]
        bar_start = math.floor(tick_start / 60.0) * 60.0
        r["pm_tp50"] = tp50
        r["pm_lead_s"] = (bar_start + 60.0) - tick_start
        r["a_bar_s"] = tick_start - bar_start
        r["a_fifty_pending"] = refs.get("fifty_pending")
        r["a_fifty_accepted"] = refs.get("fifty_accepted")
        r["a_beyond_tick"] = (1 if beyond(u_used, tp50, d) else 0) if (u_used is not None and tp50 is not None) else None
        if r["g_spot"] is not None and tp50 is not None:
            crossed = beyond(r["g_spot"], tp50, d)
            r["pm_ds"] = 0.0 if crossed else tp50 - r["g_spot"]
        r["pm_mark"], r["pm_limit"] = pm_limit_of(r["q_mark"], r["q_bid"], r["q_ask"], r["g_delta"], r["g_gamma"],
                                                  r["pm_ds"], sym)
        if r["g_iv"] is not None and tp50 is not None:
            r["pm_delta_star"] = bs_delta_gamma(tp50, r["cand_strike"], r["g_t_years"], r["g_iv"], call)[0]
        key = (strategy, d)
        dh = self.dh.get(key)
        if dh is None or dh["bar"] != bar_start or dh["ss"] != r["cand_streamer"]:
            dh = {"bar": bar_start, "ss": r["cand_streamer"], "iv0": r["g_iv"], "first": None, "min": None,
                  "broke": False, "n": 0, "last": bar_start}
            self.dh[key] = dh
        if dh["iv0"] is not None and tp50 is not None:
            ds_ = bs_delta_gamma(tp50, r["cand_strike"], r["g_t_years"], dh["iv0"], call)[0]
            r["a_dh_delta_star"] = abs(ds_) if (ds_ is not None and not call) else ds_
        df = refs.get("df_1m")
        r["a_atr5"] = atr5(df, bar_start)
        if r["a_atr5"] and tp50 is not None and u_used is not None:
            r["a_dist_atr5"] = ((tp50 - u_used) if d == "long" else (u_used - tp50)) / r["a_atr5"]
        if fc is not None and q_used is not None and tp50 is not None:
            prints = self._prints_between(fc, sym, bar_start, q_used)
            r["a_beyond_stream"] = 1 if any(beyond(_num(p[1]), tp50, d) for p in prints) else 0
            self._delta_hold(r, dh, fc, sym, call, ec, q_used)
        self._would_post(r, key, fc, sym, call, ec, tp50, bar_start, q_used)
        self.prev_q_used[key] = q_used if q_used is not None else self.prev_q_used.get(key)
        return r, {"bar_start": bar_start, "tp50": tp50}

    def _runaway_pick(self, t, prep, refs, u_used):
        """Item 1 for Runaway (contract s2.1). The tick's own pick when the plan ran it (accepted and held: t._rec_pick,
        set by runaway_plan from gamma_leverage_pick's return and its record-only out-param); otherwise the same pick
        function, now, on the tick's chain and the vendor greeks, with the frozen band or the provisional one
        (runaway_plan._measure_compute, which writes nothing)."""
        out = {"c": None, "json": None}
        try:
            d = str(getattr(prep, "direction", "") or "")
            boundary = _num(getattr(prep, "boundary", None))
            chain = refs.get("chain")
            pick = getattr(t, "_rec_pick", None)
            info = {"spot": u_used, "run": None, "band": None, "band_src": None, "run_x_band": None,
                    "floor_pct": None, "considered": None, "spread_rejected": None, "first_otm_strike": None,
                    "score": None, "runner_up_strike": None, "runner_up_score": None, "pick_bid": None,
                    "pick_ask": None, "pick_vendor_delta": None, "pick_vendor_gamma": None, "refusal": None}
            from strategy.runaway_plan import MAX_LOSS_PCT
            info["floor_pct"] = float(MAX_LOSS_PCT)
            if pick is None:
                if boundary is not None and u_used is not None and d in ("long", "short"):
                    run = (u_used - boundary) if d == "long" else (boundary - u_used)
                    info["run"] = run
                    planobj = refs.get("plan_obj")
                    band, src = None, None
                    fk = refs.get("frozen_key")
                    if planobj is not None and fk is not None and fk in getattr(planobj, "_frozen", {}):
                        band, src = planobj._frozen[fk].get("band"), "frozen"
                    elif planobj is not None:
                        m = planobj._measure_compute(refs.get("orb"), refs.get("df_1m"), d, now=refs.get("now_et"))
                        band, src = m.get("band"), "provisional"
                    info["band"], info["band_src"] = band, src
                    if run <= 0:
                        info["refusal"] = "run <= 0"
                    elif chain is None:
                        info["refusal"] = "no chain"
                    elif band is not None:
                        from strategy.runaway_continuation import gamma_leverage_pick
                        contracts = chain.calls if d == "long" else chain.puts
                        why, rec = [], {}
                        c, lev, n, sr = gamma_leverage_pick(contracts, d, u_used, run * band, floor_pct=MAX_LOSS_PCT,
                                                            note=why, rec=rec)
                        pick = {"c": c, "lev": lev, "n": n, "sr": sr, "why": why, "rec": rec}
                        info["run_x_band"] = run * band
            else:
                info["run"], info["band"], info["band_src"] = pick.get("run"), pick.get("band"), "frozen"
                if info["run"] is not None and info["band"] is not None:
                    info["run_x_band"] = info["run"] * info["band"]
            if pick is not None:
                c = pick.get("c")
                rec = pick.get("rec") or {}
                info["considered"], info["spread_rejected"] = pick.get("n"), pick.get("sr")
                info["first_otm_strike"] = rec.get("first_otm_strike")
                info["runner_up_strike"], info["runner_up_score"] = rec.get("runner_up_strike"), rec.get("runner_up_score")
                if c is not None:
                    out["c"] = c
                    info["score"] = _num(pick.get("lev"))
                    info["pick_bid"], info["pick_ask"] = _num(getattr(c, "bid", None)), _num(getattr(c, "ask", None))
                    info["pick_vendor_delta"] = _num(getattr(c, "delta", None))
                    info["pick_vendor_gamma"] = _num(getattr(c, "gamma", None))
                else:
                    info["refusal"] = (pick.get("why") or ["no candidates"])[0]
            out["json"] = json.dumps(info, sort_keys=True, default=str, allow_nan=False) \
                if all(not isinstance(v, float) or math.isfinite(v) for v in info.values()) else None
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            _THR.warn("candidate failed: %s", exc)
        return out

    def _delta_hold(self, r, dh, fc, sym, call, ec, q_used):
        """a_dh_* (contract s2.6): over every quote with bar_start <= q_rx <= q_used, delta(t) on the s2.3 model (spot =
        the newest last_trade at or before t), |delta| for puts; read for the interval since the previous tick."""
        try:
            ss, K = r["cand_streamer"], r["cand_strike"]
            star = r["a_dh_delta_star"]
            if not ss or K is None or ec is None or star is None:
                return
            qs = self._quotes_between(fc, ss, dh["last"], q_used, lo_open=dh["last"] > dh["bar"])
            for (tq, b, a) in qs:
                tq = float(tq)
                m = strict_mid(_num(b), _num(a))
                lt = self._last_trade_at(fc, sym, tq)
                S = _num(lt[0]) if lt else None
                T = (ec - tq) / YEAR_S
                iv = bs_iv(m, S, K, T, call) if m is not None else None
                dl = bs_delta_gamma(S, K, T, iv, call)[0] if iv is not None else None
                if dl is None:
                    continue
                dl = abs(dl) if not call else dl
                dh["n"] += 1
                if dh["first"] is None:
                    if dl >= star:
                        dh["first"], dh["min"], dh["broke"] = tq, dl, False
                else:
                    dh["min"] = min(dh["min"], dl)
                    if dl < star - DH_EPS:
                        dh["broke"] = True
            dh["last"] = max(dh["last"], q_used)
            r["a_dh_n"] = dh["n"]
            if dh["first"] is not None:
                r["a_dh_first"], r["a_dh_min"] = dh["first"], dh["min"]
                r["a_dh_held_s"] = 0.0 if dh["broke"] else q_used - dh["first"]
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            _THR.warn("delta-hold failed: %s", exc)

    def _limit_at(self, fc, ss, sym, K, call, ec, tp50, d, t):
        """The policy's limit at instant t: s2.3/s2.4 from the newest quote with q_rx <= t and the newest last_trade at
        or before t (both from the feed series), snapped as w_limit."""
        q = self._quote_at(fc, ss, t)
        lt = self._last_trade_at(fc, sym, t)
        if not q or not lt:
            return None
        b, a = _num(q[1]), _num(q[2])
        m = strict_mid(b, a)
        S = _num(lt[0])
        T = (ec - t) / YEAR_S if ec is not None else None
        iv = bs_iv(m, S, K, T, call) if m is not None else None
        if iv is None:
            return None
        dl, gm = bs_delta_gamma(S, K, T, iv, call)
        ds = 0.0 if beyond(S, tp50, d) else tp50 - S
        _pm, lim = pm_limit_of(m, b, a, dl, gm, ds, sym)
        return w_limit_of(lim, b, sym, a)

    def _would_post(self, r, key, fc, sym, call, ec, tp50, bar_start, q_used):
        """Item 7 (contract s2.7): PRE_W1_0.5_G1, evidence scoped to (previous row's q_used, this row's q_used]."""
        r["w_policy"], r["w_wiggle"] = W_POLICY, W_WIGGLE
        try:
            r["w_limit"] = w_limit_of(r["pm_limit"], r["q_bid"], sym, r["q_ask"])
            st = self.wstate.get(key)
            lo = self.prev_q_used.get(key)
            if q_used is None:
                return
            if lo is None:
                lo = q_used
            reprices, cancel, strict, through = [], None, None, None
            if st is not None and st.get("open"):
                ss = st["ss"]
                # re-price instants, G1 cancel, touches inside (lo, q_used]
                events = []
                k = int(math.floor((lo - st["post_at"]) / W_REPRICE_S)) + 1 if lo >= st["post_at"] else 1
                while True:
                    tr = st["post_at"] + W_REPRICE_S * k
                    if tr > q_used:
                        break
                    if tr > lo:
                        events.append((tr, "reprice"))
                    k += 1
                cancel_t = st["bar"] + 60.0 + W_CANCEL_BUDGET_S
                if fc is not None:
                    for (tp, px) in self._prints_between(fc, sym, max(lo, st["post_at"]), q_used):
                        if float(tp) > lo and float(tp) >= st["post_at"] and not beyond(_num(px), tp50, key[1]):
                            cancel_t = min(cancel_t, float(tp))
                            break
                if lo < cancel_t <= q_used:
                    cancel = cancel_t
                limit = st["limit"]
                quotes = self._quotes_between(fc, ss, max(lo, st["post_at"]), min(q_used, cancel or q_used)) \
                    if fc is not None else []
                evs = sorted(events + [(float(q[0]), "q", q) for q in quotes], key=lambda e: e[0])
                for e in evs:
                    if cancel is not None and e[0] >= cancel:
                        break
                    if e[1] == "reprice":
                        nl = self._limit_at(fc, ss, sym, st["K"], call, ec, tp50, key[1], e[0])
                        reprices.append([e[0], nl])
                        if nl is not None:
                            limit = nl
                    elif limit is not None and e[0] >= st["post_at"]:
                        ask = _num(e[2][2])
                        if ask is not None and ask > 0:
                            if strict is None and ask <= limit:
                                strict = e[0]
                            if through is None and ask < limit:
                                through = e[0]
                st["limit"] = limit
                if cancel is not None:
                    st["open"] = False
            r["w_reprices_json"] = json.dumps(reprices, allow_nan=False) if all(
                x[1] is None or math.isfinite(x[1]) for x in reprices) else None
            r["w_cancel_at"], r["w_touch_strict_at"], r["w_touch_through_at"] = cancel, strict, through
            # the post: the first row of a bar with a_beyond_tick = 1 while nothing stands (G1 re-posts when beyond again)
            standing = st is not None and st.get("open")
            fresh_bar = st is None or st.get("posted_bar") != bar_start or not standing
            if r["a_beyond_tick"] == 1 and not standing and fresh_bar and r["w_limit"] is not None \
                    and r["cand_streamer"]:
                r["w_post_at"] = r["plan_ts_epoch"] + W_LATENCY_S
                self.wstate[key] = {"open": True, "post_at": r["w_post_at"], "limit": r["w_limit"],
                                    "bar": bar_start, "posted_bar": bar_start, "ss": r["cand_streamer"],
                                    "K": r["cand_strike"]}
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            _THR.warn("would-post failed: %s", exc)

    # bar_outcome ---------------------------------------------------------------------------------------------------
    def _bars(self, tick_start, df, rows_now, closed_out, now):
        out = []
        for key, bars in list(self.pending.items()):
            strategy, d = key
            deciding = rows_now.get(key)
            for bs in sorted(list(bars)):
                b = bars[bs]
                if tick_start < bs + 60.0:
                    continue
                cpx = close_px_of(df, bs)
                if b.get("orphan"):                             # an earlier process's bar: never decided across a restart
                    o = outcome_of(b["rows"], cpx, b["tp50"], d, None, closed_out=True)
                else:
                    o = outcome_of(b["rows"], cpx, b["tp50"], d, deciding, closed_out=closed_out)
                if o is None:
                    continue
                _ts = self.boot_epoch if (b.get("orphan") and self.boot_epoch is not None
                                          and bs + 60.0 <= self.boot_epoch) else now   # rule 4: ts_epoch = boot time
                out.append(dict(system=SYSTEM, symbol=b["symbol"], strategy=strategy, direction=d,
                                bar_start_epoch=bs, bar_close_epoch=bs + 60.0, close_px=cpx, tp50=b["tp50"],
                                decide_plan_ts=o[1], outcome=o[0], veto=o[2], ts_epoch=_ts, _key=(key, bs)))
        return out

    def _load_orphans(self, sym, now):
        """Rule 4 at boot: today's prepared_plan_tick bars with no bar_outcome row (an earlier process)."""
        self.orphans = 0
        try:
            st = self._shared()                                 # r223: the bot's own connection when there is one
            c = st.conn if st is not None else self._conn()
            day0 = datetime.fromtimestamp(now, ET).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
            rows = c.execute(
                "SELECT strategy, direction, tick_start_epoch, plan_ts_epoch, verdict, a_beyond_stream, a_dist_atr5, "
                "pm_tp50 FROM prepared_plan_tick p WHERE system=? AND symbol=? AND strategy=? AND tick_start_epoch>=? "
                "AND pm_tp50 IS NOT NULL AND NOT EXISTS (SELECT 1 FROM bar_outcome b WHERE b.system=p.system AND "
                "b.symbol=p.symbol AND b.strategy=p.strategy AND b.direction=p.direction AND "
                "b.bar_start_epoch=CAST(p.tick_start_epoch/60 AS INTEGER)*60.0) ORDER BY rowid",
                (SYSTEM, sym, RUNAWAY, day0)).fetchall()
            for s, d, ts, pts, v, abs_, dist, tp in rows:
                bs = math.floor(float(ts) / 60.0) * 60.0
                b = self.pending.setdefault((s, d), {}).setdefault(bs, {"rows": [], "tp50": tp, "symbol": sym,
                                                                       "orphan": True})
                b["orphan"] = True
                b["tp50"] = tp
                b["rows"].append({"verdict": v, "a_beyond_stream": abs_, "a_dist_atr5": dist, "plan_ts_epoch": pts})
                self.orphans += 1
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            _THR.warn("boot read of pending bars failed: %s", exc)

    # the step --------------------------------------------------------------------------------------------------------
    def step(self, df_1m=None, closed_out=False, paper_box=True, final=False):
        """After attempt_new_entry returns (main.py), or at a clean stop (final). Never raises."""
        if not self._lk.acquire(blocking=False):
            return 0
        try:
            return self._step(df_1m, closed_out, paper_box, final)
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self.lose(len(self.notes or ()), "step failed, the tick's notes not recorded: %s" % exc)   # r223: ERROR
            return 0
        finally:
            self.notes, self.booked, self.price = [], {}, None
            self._lk.release()

    def _step(self, df_1m, closed_out, paper_box, final):
        if final and self.orphans is None and not self.rungs and not self.fills:
            return 0                                            # a process that never stepped (a tool importing main)
        now = _clock()
        sym = _symbol()
        if self.boot_epoch is None:
            self.boot_epoch = now
        if df_1m is not None:
            self.df_last = df_1m
        df = df_1m if df_1m is not None else self.df_last
        if self.orphans is None:
            self._load_orphans(sym, self.boot_epoch)
        try:
            from utils import tick_reads as _tr
            tick_start = _pos(_tr.latest().get("tick_start_epoch"))
        except Exception:                                       # noqa: BLE001
            tick_start = None
        if tick_start is None:
            tick_start = now
        lane_of = _lane_fn(paper_box)
        ppt, rows_now, fc = [], {}, None
        try:
            if self.notes and not final:
                fc = self._feed()
                cur_n = _board_tick()
                for strategy, t, prep, refs in self.notes:
                    if cur_n is not None and getattr(t, "n", None) != cur_n:
                        continue                                # a stale note (a tick with no step) is not recorded
                    if not _in_scope(strategy, t, prep, refs):
                        continue
                    r, bar = self._row(strategy, t, prep, refs, fc, sym, tick_start, lane_of, now)
                    ppt.append(r)
                    if bar is not None and bar["tp50"] is not None:
                        key = (strategy, r["direction"])
                        rows_now[key] = r
                        b = self.pending.setdefault(key, {}).setdefault(
                            bar["bar_start"], {"rows": [], "tp50": bar["tp50"], "symbol": sym})
                        b["tp50"] = bar["tp50"]
                        b["rows"].append({"verdict": r["verdict"], "a_beyond_stream": r["a_beyond_stream"],
                                          "a_dist_atr5": r["a_dist_atr5"], "plan_ts_epoch": r["plan_ts_epoch"],
                                          "gate": r["gate"]})
        finally:
            if fc is not None:
                try:
                    fc.close()
                except Exception:                               # noqa: BLE001
                    pass
        if not final and not closed_out:
            closed_out = _closed_now(self.notes)
        if final:
            bars = self._bars(float("inf"), df, {}, True, now)
            for b in bars:                                      # a bar still open at the stop has no close
                if b["bar_close_epoch"] > now:
                    b.update(close_px=None, outcome="LATCH-FIRE" if any(
                        x.get("verdict") == "TAKE" for x in self.pending[b["_key"][0]][b["_key"][1]]["rows"])
                        else "UNDECIDED", decide_plan_ts=None, veto=None)
        else:
            bars = self._bars(tick_start, df, rows_now, closed_out, now)
        rungs, fills = list(self.rungs), list(self.fills)
        for b in bars:                                          # r223: a bar is decided ONCE; kept until written
            key, bs = b["_key"]
            self.pending.get(key, {}).pop(bs, None)
        ppt_all, bars_all = self.kept_ppt + ppt, self.kept_bars + bars
        try:
            self._write(ppt_all, bars_all, rungs, fills)
        except Exception as exc:                                # noqa: BLE001
            self.errors += 1
            self._drop_conn()
            if final:                                           # r223: nothing after the clean stop - LOST, an ERROR
                self.kept_ppt, self.kept_bars = [], []
                del self.rungs[:len(rungs)]
                del self.fills[:len(fills)]
                self.lose(len(ppt_all) + len(bars_all) + len(rungs) + len(fills),
                          "the write at the clean stop failed: %s" % exc)
                self._say_total()
                return 0
            # r223 (PRE.8): KEPT for the next step (was: the tick's rows dropped, contract s4); rungs / fills stay buffered
            self.kept_ppt = self._bound(ppt_all, "prepared_plan_tick")
            self.kept_bars = self._bound(bars_all, "bar_outcome")
            _THR.warn("write failed (%d rows, %d bars, %d rungs, %d fills KEPT for the next step): %s",
                      len(self.kept_ppt), len(self.kept_bars), len(rungs), len(fills), exc)
            return 0
        self.kept_ppt, self.kept_bars = [], []
        del self.rungs[:len(rungs)]
        del self.fills[:len(fills)]
        self.steps += 1
        if final:
            self._say_total()
        return len(ppt_all) + len(bars_all) + len(rungs) + len(fills)

    def _say_total(self) -> None:
        """r223 - at the clean stop: the session's LOST total at ERROR when any row was lost."""
        try:
            if self.lost:
                logger.error("PRE.7 preempt_record: session total - %d row(s) LOST by this process (pid %d)",
                             self.lost, os.getpid())
        except Exception:                                       # noqa: BLE001
            pass


def _closed_now(notes) -> bool:
    """CTL-0033 C1 rule 3: on this tick Runaway can no longer be asked this session - the session cap reads used (its
    plan skip at gate tries_per_session), or its window verdict is DORMANT / past the cutoff (an OBS.1 observed tick).
    A blind, no-chain or other skipped tick is not one."""
    try:
        from strategy import plan as _plan
        if str(getattr(_plan, "_SKIP_GATE", {}).get(RUNAWAY, "")) == "tries_per_session":
            return True
        n = _board_tick()
        for strategy, t, prep, refs in notes:
            if strategy != RUNAWAY or getattr(t, "n", None) != n:
                continue
            if refs.get("obs"):
                return True
            last = getattr(getattr(t, "plan", None), "_last", (None, None, None))
            if not getattr(prep, "direction", "") and last[0] == t.n and last[1] == "DORMANT":
                return True
    except Exception:                                           # noqa: BLE001
        pass
    return False


def _board_tick():
    try:
        from strategy import plan as _plan
        return _plan.tick_now()[0]
    except Exception:                                           # noqa: BLE001
        return None


def _in_scope(strategy, t, prep, refs) -> bool:
    """Contract s2.0 row scope. Runaway: asked inside 09:35-cutoff with a direction and tp50 (OBS.1 observed ticks
    are NOT written); PARK: asked inside 11:01-11:03 (prepare passed its entry_window check)."""
    if strategy == RUNAWAY:
        return bool(getattr(prep, "direction", "")) and getattr(prep, "tp50", None) is not None and not refs.get("obs")
    if strategy == PARK:
        try:
            ck = (getattr(t, "checks", {}) or {}).get("entry_window")
            return ck is not None and ck[1] is True
        except Exception:                                       # noqa: BLE001
            return False
    return False


def _lane_fn(paper_box):
    def lane(strategy):
        try:
            if paper_box is True:
                return "paper"
            from execution import order_router as _r
            return "live" if _r.route(strategy, False) == _r.LIVE else "wall"
        except Exception:                                       # noqa: BLE001
            return "paper" if paper_box is True else "wall"
    return lane


REC = _Recorder()


# ── entry points (each wrapped; never raises) ───────────────────────────────────────────────────────────────────────
def set_boot_epoch(epoch) -> None:
    """main.py's import-time constant (contract s2.0 boot_epoch, CTL-0023 s2.3)."""
    try:
        if REC.boot_epoch is None and _pos(epoch) is not None:
            REC.boot_epoch = float(epoch)
    except Exception:                                           # noqa: BLE001
        pass


def note_prepare(strategy, t, prep, refs=None) -> None:
    """Called by RunawayPlan.prepare / ParkPlan.prepare right after the tick opens: references only. `refs` is the
    plan's own dict (kept by reference: the plan adds obs / frozen_key to it later in the same call)."""
    if not ENABLED:
        return
    try:
        refs = refs if refs is not None else {}
        if REC.notes and getattr(REC.notes[-1][1], "n", None) != getattr(t, "n", None):
            REC.notes = []                                      # one board tick's notes at most (a tick with no step)
        if len(REC.notes) < MAX_ROWS:
            orb = refs.get("orb")
            if orb is not None:
                refs["fifty_pending"] = 1 if bool(getattr(orb, "fifty_pending", False)) else 0
                refs["fifty_accepted"] = 1 if bool(getattr(orb, "fifty_accepted", False)) else 0
            REC.notes.append((strategy, t, prep, refs))
    except Exception:                                           # noqa: BLE001
        pass


def note_price(rec) -> None:
    """main.run_analysis: where the tick's ctx price came from (data/data_cache.price_src())."""
    if not ENABLED:
        return
    try:
        REC.price = dict(rec) if rec else None
    except Exception:                                           # noqa: BLE001
        pass


def note_booked(strategy, trade_id) -> None:
    """main._execute_entry_signal after enter() returned a record (outside _book_fill: the CTL-0014 X1 seam)."""
    if not ENABLED:
        return
    try:
        if trade_id:
            REC.booked[str(strategy or "")] = str(trade_id)
            for r in REC.rungs:
                if r.get("_await") == str(strategy or "") and not r.get("trade_id"):
                    r["trade_id"] = str(trade_id)
                    r.pop("_await", None)
    except Exception:                                           # noqa: BLE001
        pass


def walk_post(key, submit_at, ladder_rung=None):
    """A live entry order is about to post: -> (walk_id, rung). The walk's first submit_at is kept here, record only,
    keyed by the intent key; walk_end (ladder_registry.clear's twin, at _walk_done) and the 3600 s stale rule start a
    new walk. ladder_rung: LadderState.rung (0-based) on a ladder walk, so rung = walk.rung + 1."""
    if not ENABLED:
        return None, None
    try:
        now_m = time.monotonic()
        for k in [k for k, v in REC.walks.items() if now_m - v["seen"] > 3600.0]:
            REC.walks.pop(k, None)
        w = REC.walks.get(key)
        if w is None:
            w = REC.walks[key] = {"first": float(submit_at), "n": 0, "seen": now_m}
        w["n"] += 1
        w["seen"] = now_m
        rung = int(ladder_rung) + 1 if ladder_rung is not None else w["n"]
        return "%s@%r" % (key, w["first"]), rung
    except Exception:                                           # noqa: BLE001
        return None, None


def walk_end(key) -> None:
    try:
        REC.walks.pop(key, None)
    except Exception:                                           # noqa: BLE001
        pass


def rung_outcome(fill, contracts) -> str:
    """FILLED / PARTIAL / NOFILL / REJECTED / UNCONFIRMED from an order_confirm.EntryFill."""
    try:
        if getattr(fill, "working_order_id", None):
            return "UNCONFIRMED"
        if getattr(fill, "filled", False):
            return "FILLED" if int(getattr(fill, "quantity", 0) or 0) >= int(contracts or 0) else "PARTIAL"
        if str(getattr(fill, "detail", "") or "").startswith("rejected"):
            return "REJECTED"
        return "NOFILL"
    except Exception:                                           # noqa: BLE001
        return "NOFILL"


def rung(strategy, walk_id, rung_n, order_id, why, submit_at, limit_px, q, ack_at=None, received_at=None,
         fill=None, outcome="NOFILL", trade_id=None) -> None:
    """One entry_rung row (buffered; step() writes it). q: quote_rec() of the quote the rung was priced on."""
    if not ENABLED or walk_id is None:
        return
    try:
        rec = getattr(fill, "rec", None) or {}
        q = q or {}
        row = dict(system=SYSTEM, symbol=_symbol(), strategy=str(strategy or ""), walk_id=walk_id, trade_id=trade_id,
                   rung=int(rung_n), order_id=(str(order_id) if order_id else None), why=str(why or ""),
                   submit_at=float(submit_at), limit_px=float(limit_px), q_bid=q.get("bid"), q_ask=q.get("ask"),
                   q_ev=q.get("ev"), q_rx=q.get("rx"), ack_at=_pos(ack_at), broker_received_at=_ts(received_at),
                   cancel_req_at=_pos(rec.get("cancel_req_at")), cancel_conf_at=_pos(rec.get("cancel_conf_at")),
                   cancel_conf_src=rec.get("cancel_conf_src") if _pos(rec.get("cancel_conf_at")) else None,
                   outcome=str(outcome), ts_epoch=_clock())
        if row["outcome"] in ("FILLED", "PARTIAL") and not trade_id:
            row["_await"] = row["strategy"]                     # note_booked fills trade_id before step() writes
        if len(REC.rungs) < MAX_ROWS:
            REC.rungs.append(row)
        else:
            REC.dropped += 1
            REC.lose(1, "entry_rung buffer full (%d)" % MAX_ROWS)                # r223 (PRE.8): an ERROR
        for f in rec.get("fills") or []:
            fill_row(walk_id, rung_n, order_id, f)
    except Exception as exc:                                    # noqa: BLE001
        REC.errors += 1
        _THR.warn("rung record failed: %s", exc)


def fill_row(walk_id, rung_n, order_id, f) -> None:
    """One entry_fill row: f = {"fill_id", "fill_at", "fill_px", "fill_qty", "read_at"} (order_confirm.fills_rec)."""
    if not ENABLED:
        return
    try:
        if not order_id or not f.get("fill_id") or f.get("fill_at") is None or f.get("fill_px") is None:
            return
        row = dict(system=SYSTEM, symbol=_symbol(), walk_id=walk_id, rung=(int(rung_n) if rung_n is not None else None),
                   order_id=str(order_id), fill_id=str(f["fill_id"]), fill_at=float(f["fill_at"]),
                   fill_px=float(f["fill_px"]), fill_qty=int(f.get("fill_qty") or 0),
                   read_at=float(f.get("read_at") or _clock()), ts_epoch=_clock())
        if len(REC.fills) < MAX_ROWS:
            REC.fills.append(row)
        else:
            REC.dropped += 1
            REC.lose(1, "entry_fill buffer full (%d)" % MAX_ROWS)                # r223 (PRE.8): an ERROR
    except Exception as exc:                                    # noqa: BLE001
        REC.errors += 1
        _THR.warn("fill record failed: %s", exc)


def _ts(v):
    """A broker datetime -> epoch (.timestamp()); a number passes; else None."""
    try:
        if v is None:
            return None
        if hasattr(v, "timestamp"):
            return float(v.timestamp())
        return _pos(v)
    except Exception:                                           # noqa: BLE001
        return None


def quote_rec(streamer_symbol, bid=None, ask=None):
    """The newest data/options_chain read's feed-side values for one streamer symbol (the read the rung was priced on):
    {"bid", "ask" (P6: None when that side is absent), "ev", "rx"}; a contract with no streamer symbol prices on the
    tick's chain values, whose presence is unknown: bid / ask None there."""
    out = {"bid": None, "ask": None, "ev": None, "rx": None}
    try:
        if not streamer_symbol:
            return out
        from data.options_chain import get_chain_fetcher
        fx = get_chain_fetcher()
        rows = getattr(fx, "_marks_rec", None) or {}
        layout = getattr(fx, "_marks_rec_layout", None) or ()
        row = rows.get(streamer_symbol)
        if row is None or not layout:
            return out
        g = (lambda k: row[layout.index(k)] if k in layout else None)
        out["bid"] = _num(bid) if g("bid_present") == 1 else None
        out["ask"] = _num(ask) if g("ask_present") == 1 else None
        out["ev"], out["rx"] = _ev(g("q_event_time")), _pos(g("q_rx"))
    except Exception:                                           # noqa: BLE001
        pass
    return out


def quote_rec_book(book):
    """r191 — the quote record of the book a one-shot entry was priced on (execution/lead_entry.read_book: chain_marks
    or quote_series, whichever is newer; OTV5 r184): {"bid", "ask", "ev", "rx"}, rx = the book's q_rx (the receipt
    time of the quote that priced the order). Read at the order's fate, AFTER the post (never on the post's path):
    chain_marks' record columns when its q_rx is still that quote's, else the append-only quote_series row stamped
    q_rx (an absent side is stored 0 there, read as NULL), else the book's bid / ask with no event time. Never raises."""
    out = {"bid": None, "ask": None, "ev": None, "rx": None}
    try:
        if book is None:
            return out
        rx = _pos(getattr(book, "q_rx", None))
        out["rx"] = rx
        bid, ask = _num(getattr(book, "bid", None)), _num(getattr(book, "ask", None))
        out["bid"] = bid if bid else None
        out["ask"] = ask if ask else None
        sym = str(getattr(book, "sym", "") or "")
        fc = REC._feed() if (sym and rx is not None) else None
        if fc is None:
            return out
        try:
            try:
                r = fc.execute("SELECT q_rx, q_event_time, bid_present, ask_present FROM chain_marks "
                               "WHERE streamer_symbol = ?", (sym,)).fetchone()
            except sqlite3.Error:
                r = None
            if r is not None and r[0] is not None and abs(float(r[0]) - rx) < 1e-6:
                out["ev"] = _ev(r[1])
                out["bid"] = bid if r[2] == 1 else None
                out["ask"] = ask if r[3] == 1 else None
                return out
            try:
                q = fc.execute("SELECT event_time, bid_price, ask_price FROM quote_series WHERE streamer_symbol = ? "
                               "AND ts_epoch = ? LIMIT 1", (sym, rx)).fetchone()
            except sqlite3.Error:
                q = None
            if q is not None:
                out["ev"] = _ev(q[0])
                out["bid"] = _num(q[1]) if q[1] else None
                out["ask"] = _num(q[2]) if q[2] else None
        finally:
            fc.close()
    except Exception:                                           # noqa: BLE001
        pass
    return out


def step(df_1m=None, closed_out=False, paper_box=True) -> int:
    if not ENABLED:
        REC.notes, REC.booked, REC.price = [], {}, None
        return 0
    try:
        return REC.step(df_1m=df_1m, closed_out=closed_out, paper_box=paper_box)
    except Exception:                                           # noqa: BLE001
        return 0


def final_step() -> int:
    """Rule 4 at a clean stop (atexit): every pending bar written, the buffered rungs / fills written."""
    if not ENABLED:
        return 0
    try:
        return REC.step(final=True)
    except Exception:                                           # noqa: BLE001
        return 0


def reset() -> None:
    global REC
    try:
        REC._drop_conn()
    except Exception:                                           # noqa: BLE001
        pass
    REC = _Recorder()


try:
    import atexit as _atexit
    _atexit.register(lambda: final_step())
except Exception:                                               # noqa: BLE001
    pass
