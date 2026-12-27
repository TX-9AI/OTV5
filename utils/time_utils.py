"""
utils/time_utils.py  v5.8
v5.8  2026-12-27  OTV5 r230 (ERC.3 + WDOG.4; REC-20261128-12 F3, the FABLE audit 2026-11-15 FA.8) — AFTER THE BELL A LIVE
      CLOSE KEEPS TRYING WHILE THE INSTRUMENT'S OPTIONS CAN STILL TRADE. NEW AFTER_BELL_CLOSE_SYMBOLS (the index / ETF
      underlyings whose options the audit found trading to 16:15: SPX SPXW XSP NDX QQQ SPY IWM; a single stock's
      options stop at the bell, so nothing changes there), AFTER_BELL_CLOSE_END (16:15, close-anchored: 13:15 on a
      13:00 day) and NEW after_bell_close_open(instrument, now): a trading day, at or after the day's bell and before
      AFTER_BELL_CLOSE_END, for one of those symbols. Read by main's observing branch (_after_bell_close_pass: a LIVE
      box still holding a position keeps running handle_hard_close) and by tools/emergency_watchdog. Constants of the
      rule, no env or config key. Every other answer of this module unchanged.
v5.7  2026-12-26  OTV5 r227 (HALF.2; study L-123 PASS, HALFDAY_RUNAWAY_NOON_L123_20261224; the operator 2026-12-26 "yes") —
      ON A 13:00 HALF DAY RUNAWAY MAY OPEN AND EVERY POSITION IS FLATTENED AT 12:00:00 ET. HALF_DAY_ENTRY_SETUPS
      (RunawayContinuation) are the setups a half day opens, under their normal rules (Runaway's window still ends 10:30);
      every other setup stays blocked (PARK included: r145's rule, now per setup). no_entries_today(now, strategy=None):
      True on a half day unless the strategy is in HALF_DAY_ENTRY_SETUPS (a call with no strategy - the credit verticals'
      choke point, the record passes - still reads True all session). entries_open(now, strategy=None) passes it through.
      NEW is_half_day_session(now) (the calendar read, factored out) and half_day_flatten_due(now): a half day at or after
      HALF_DAY_FLATTEN (12:00:00 ET). is_hard_close_time and eod_close_due (both kinds) are True from then on a half day,
      so main's hard-close branch runs handle_hard_close -> flatten_all on every open record at 12:00 (a blanket flatten
      through the existing hard close; the 12:45 / 12:50 / 12:55 anchors stay as the backstop and the cross). Full days:
      every function byte-for-byte the same answers (tests/check_half_day_runaway H6).
v5.6  2026-12-14  OTV5 r199 (ORB.11; REC-20261128-2) — COMMENTS ONLY: is_hard_close_time's docstring said "≥ 15:40 ET";
      the window opens at FLATTEN_WINDOW_OPEN = EOD_SCHEDULE["resting_at"], 15:45 since r149. Code unchanged.
v5.5  2026-11-22  OTV5 r145 (HALF.1) — NOTHING OPENS ON A 13:00 HALF DAY. The operator, 2026-11-22: "given our trading
      system, I don't think we should trade on half days" ("our end of day sequence is already structured for a 1600
      close"); ruling: "Yes, just treat them as bank holidays. No trading." no_entries_today(now) is the one predicate:
      True on a listed early close (utils/market_calendar.is_half_day). entries_open() returns False all session on such a
      day (it used to close at the bell minus config.HALF_DAY_ENTRY_LEAD_MIN, 11:30, and that key goes), so both order
      choke points (entry_engine.enter and main._execute_condor_leg) and the walk's re-offer (_window_open) refuse every
      opening; risk/session_guard.can_enter asks the same predicate so the dispatch asks no setup. The bot still wakes,
      is_rth is unchanged (09:30-13:00), and every close-anchored time, exit and the end-of-day sequence are unchanged.
      A full day is byte-identical. A calendar that cannot be read reads a full day (the pre-r145 behaviour; entries_open
      still fails closed on its own). GATE tests/check_no_half_day_entries.py.
v5.4  2026-11-14  OTV5 r119 (HYG §5.5, HYG.24) — is_orb_window, is_within_minutes and seconds_until_hard_close (its own 15:45 literal) go (uncalled). is_orb_complete, minutes_since and is_hard_close_time stay. No caller anywhere (OTV5 code, tests, tools, docs, dtp: token scan + grep on r118). Nothing else changes; the module's behaviour is identical.
v5.3  2026-10-30  OTV5 r59 (ENT.1) — ENTRY_OPEN_ET APPLIES ON THE PRODUCTION CLOCK, AND ONLY EVER LATER THAN THE RANGE.
      entries_open() honoured config.ENTRY_OPEN_ET (OT_ENTRY_OPEN_ET) only when the caller passed `now`; both production
      choke points call it bare (main._execute_condor_leg, entry_engine.enter), so the bare call fell through to
      is_orb_complete (09:35) and the override was dead in production. 2026-10-30, the approved session floor
      OT_ENTRY_OPEN_ET=10,0 on AMZN/CVX: AMZN's Breakout opened at 09:38 (Hunt and Runaway, which read the constant at
      their own windows, were held). Now the floor is ENTRY_OPEN_ET on every call, clamped to never open before the
      range closes (ORB_END): an override can only move the floor LATER. Default 09:35 = ORB_END, so no default box
      changes. Malformed still fails closed. Operator: "obviously fix this". GATE tests/check_entry_floor_env.py.
v5.2  2026-10-28  OTV5 r51 (BAR.2) — A BAR IS FINAL A FEW SECONDS AFTER ITS MINUTE ENDS: THE LOOP WAITS THEM OUT.
      r44's closed_pos calls the newest row closed the instant start + bar_s passes, but the feed is still folding the
      minute's last prints in: CRM 2026-10-28 (98806a54) read the 09:48 bar's close as 241.78 at 09:49:00.84 ET and
      cut its Runaway on runaway_thesis_dead (line 241.85); the final bar closed 241.93, above the line, and CRM ran to
      243.75. Fleet-wide that day, 12 of the 38 logged 1m-close decisions made in the first 2 s of a minute read a
      close that differs from the final bar (QQQ's 09:38 and AMZN's 10:55 ORB latches armed on such a close); 0 of 14
      made at 2 s or later did. Before r44 the same instant read the bar before (the META 10-27 defect), so no choice
      of row is right inside that window: bar_grace_wait(now) says how long a tick must wait for the minute's bar to
      be final (BAR_FINAL_GRACE_S = 3.0 s after every minute boundary - every 5m boundary is one), and main_loop
      sleeps it before each tick. closed_pos / closed_part are unchanged. GATE tests/check_bar_final_grace.py.
v5.1  2026-10-27  OTV5 r44 (BAR.1) — THE LAST CLOSED BAR IS FOUND BY TIME, NOT BY POSITION. closed_pos(df, now, bar_s) /
      closed_part(df, now, bar_s): every strategy, engine and exit read "the last CLOSED 1m bar" as iloc[-2], assuming
      the frame's newest row is the still-forming minute. On a tick in the first instant of a minute, before that
      minute's first row exists, the newest row IS the just-closed bar and iloc[-2] is one minute stale. META 2026-10-27
      (3f2b1372): Breakout short fired 10:10:00 ET on the 10:08 bar (close 623.01, "1m stop 623.57" = its high 623.5659)
      while 10:09 had already closed back inside the 623.20 edge (623.21). The newest row is closed when its start +
      bar_s <= now; then it is the answer (-1), else the row before it (-2, today's reading). A frame that is not live
      (its newest row started LIVE_FRAME_BARS = 3 bar-lengths or more before now: a stalled feed, a replay, a fixture -
      the width market_data already calls stale) and anything unreadable keep -2. GATE tests/check_last_closed_bar.py.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.8  2026-10-11  OTV4TEST r269 (OPS.22, mirror of otv4 r479) - the zone NAME is "America/New_York", the zone the legacy link
      US/Eastern pointed to: identical rules, no behaviour change. tzdata 2026c moved the US/* links into tzdata-legacy;
      without it ZoneInfo of the old name raises (it broke control's fleet.py on 10-09).
v4.7  2026-10-11  OTV4TEST r268 (DEP.12, MIRROR OF otv4 r478 044d837) - HALF DAYS. close_shift()/close_anchored()/past_close_anchor(): every
      close-anchored constant (written against a 16:00 bell) moves to the day's real bell, CLOSE SIDE ONLY. is_rth's close,
      is_hard_close_time (now takes an optional clock), current_session_label AND (fork-only) eod_close_due read it.
      entries_open closes at the bell minus config.HALF_DAY_ENTRY_LEAD_MIN (90 -> 11:30) on a listed early close; a full
      day is unchanged. The added functions are byte-identical to otv4's (WA 38.9 criterion 1).
v4.6  2026-10-03  OTV4TEST r220 (TIME.1) — parse_hm: the one HH:MM parser (a datetime-like or a string; None when unreadable or out of range). Eight plans carried private copies.
v4.5  2026-09-26  OTV4TEST r149 (EOD.1): HARD_CLOSE reads config.HARD_CLOSE_ET (was a literal 15:45 beside the config value); is_hard_close_time() opens at the first EOD action (15:45); eod_close_due() says when a given position's close begins — assignment risk 15:45, everything else 15:50.
v4.4  2026-09-07  r304 / DEP.9 - is_rth consults utils/market_calendar; a market holiday is no longer RTH. It failed toward TRADING on holidays, and entries_open wraps it.
v4.3  2026-08-24  r102: entries_open() defers to is_orb_complete() — the floor
      session_guard has enforced since v3 — instead of carrying a rival
      constant, and now carries the RTH test (a bare time floor is True all
      evening). is_rth/is_orb_complete take an optional clock.
v4.2  2026-08-24  r101: entries_open() — the 09:35 order gate (config
      ENTRY_OPEN_ET), fail-closed. Openings only; no exit path reads it.

v4.1  2026-08-21  r60: is_past_entry_cutoff + NO_ENTRY deleted with the
      unauthorized global cutoff.
Timezone, RTH session helpers, market-clock utilities.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

utils/time_utils.py — Timezone, RTH session helpers, and time utilities.
All bot logic operates in US/Eastern time to match market hours.
NO_ENTRY is READ FROM CONFIG (defect H). It was hardcoded
        as dtime(14, 0), so editing config could not move the global cutoff.
        It now derives from config.ORB_NO_ENTRY_AFTER_ET.
        NOT a behaviour change: ORB_NO_ENTRY_AFTER_ET is (14, 0), the same value
        that was hardcoded. Note the config constant this does NOT read is
        ORB_NO_ENTRY_AFTER_ET (11:00) — that is the ORB-scoped cutoff, a
        different rule. Wiring NO_ENTRY to it would silently move the global
        0DTE cutoff three hours earlier.
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
"""

import logging
from datetime import datetime, timezone, timedelta, time as dtime
from typing import Optional, Tuple
import pytz

from config import ORB_NO_ENTRY_AFTER_ET

logger = logging.getLogger(__name__)

ET = pytz.timezone("America/New_York")

# RTH boundaries (ET)
RTH_OPEN    = dtime(9, 30)
RTH_CLOSE   = dtime(16, 0)
from config import HARD_CLOSE_ET as _HCE, EOD_RESTING_AT_ET as _EOD_REST, EOD_LADDER_AT_ET as _EOD_LAD
HARD_CLOSE  = dtime(*_HCE)      # r149: the final cross, from config (was a literal 15:45)
ORB_END     = dtime(9, 35)   # ORB defined by 9:30–9:35 candle


# v3.8 — 2026-07-22 — is_hard_close_time() now opens the flatten window at
# FLATTEN_WINDOW_OPEN (15:40 ET then; 15:45 since r149 = EOD_SCHEDULE["resting_at"]), before the cross, so the
# mark-limit phase has time to fill before the order is forced marketable.

from utils import market_calendar   # r304 — the ONE holiday source


def parse_hm(value):
    """(hour, minute) from a datetime-like or an 'HH:MM[:SS]' string; None when unreadable.

    r220 (TIME.1) — THE ONE PARSER. Eight plans each carried a private copy of
    this (`_hm` / `_hhmm`). A caller that gets None must treat the clock as
    unreadable and NOT trade: a window that cannot be checked is not open."""
    try:
        if hasattr(value, "hour") and hasattr(value, "minute"):
            return int(value.hour), int(value.minute)
        h, m = str(value).split(":")[:2]
        h, m = int(h), int(m)
        return (h, m) if (0 <= h <= 23 and 0 <= m <= 59) else None
    except (ValueError, AttributeError, TypeError):
        return None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_et() -> datetime:
    return datetime.now(ET)


# ══ r44 (BAR.1) — THE LAST CLOSED BAR, BY TIME ══════════════════════════════
# A frame's index is each bar's START. The feed writes the forming minute as a
# row, so the newest row is USUALLY still forming and iloc[-2] is the last closed
# bar - but not in the first instant of a minute, before the new minute's first
# row exists: then the newest row has closed and iloc[-2] is a minute stale
# (META 2026-10-27 10:10:00 ET fired a Breakout on 10:08 while 10:09 had closed
# back inside the range). The newest row is closed once start + bar_s <= now.
# ⚠️ A FRAME THAT IS NOT LIVE KEEPS TODAY'S READING. When the newest row started
# LIVE_FRAME_BARS bar-lengths or more before `now` (the width data/market_data
# calls a stale frame: a stalled feed, a replay, a fixture) the boundary race
# this fixes cannot be told from a dead tape, so -2 stands, exactly as before.
LIVE_FRAME_BARS = 3.0


def _epoch_s(v) -> Optional[float]:
    """Epoch seconds of a datetime/Timestamp (naive is read as ET) or a number;
    None for anything else (a "HH:MM" string, None, NaT)."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, datetime):
        try:
            if v.tzinfo is None:
                v = ET.localize(v)
            out = v.timestamp()
            return None if out != out else float(out)
        except Exception:                                       # noqa: BLE001
            return None
    return None


def closed_pos(df, now=None, bar_s: float = 60.0) -> int:
    """r44 (BAR.1) — the position (-1 or -2) of the frame's newest CLOSED bar.

    -1 when the newest row has closed by `now` (start + bar_s <= now) on a live
    frame; -2 otherwise - the reading every caller made before r44. `now` is a
    datetime / Timestamp / epoch seconds; anything else (None, a "HH:MM" string)
    reads the clock, now_et(). bar_s is the frame's bar length (300 for 5m).
    Never raises; an empty, short or untimed frame answers -2, so each caller's
    own length guard behaves exactly as it did."""
    try:
        if df is None or len(df) == 0:
            return -2
        start = df.index[-1]
        if not isinstance(start, datetime):
            return -2
        s0 = _epoch_s(start)
        t = _epoch_s(now)
        if t is None:
            t = _epoch_s(now_et())
        if s0 is None or t is None:
            return -2
        b = float(bar_s)
        return -1 if (s0 + b <= t < s0 + LIVE_FRAME_BARS * b) else -2
    except Exception:                                           # noqa: BLE001
        return -2


# ══ r51 (BAR.2) — THE MINUTE'S BAR IS FINAL A FEW SECONDS AFTER IT ENDS ═════
# The feed folds a minute's last prints in after the minute ends, so for a
# moment the just-ended row is PROVISIONAL (CRM 2026-10-28 09:49:00.84 ET read
# 09:48 as 241.78; final 241.93). Inside that moment neither row is right: the
# newest is provisional and the one before it is a minute stale (r44's META
# case). So no tick runs inside it: main_loop sleeps bar_grace_wait() first.
# 📊 MEASURED 2026-10-28, 14 boxes: 12/38 decisions at 0-2 s off the final close,
# 0/14 at 2 s or later. Every 5m (and 15m, 1h) boundary is a minute boundary.
BAR_FINAL_GRACE_S = 3.0
_GRACE_MARGIN_S = 0.001     # a sleep of exactly (grace - into) can wake a float-hair short of the grace


def bar_grace_wait(now=None, grace_s: float = BAR_FINAL_GRACE_S) -> float:
    """r51 (BAR.2) — seconds until the minute's just-ended bar is final: grace_s
    minus the seconds since the last minute boundary (plus a 1 ms margin) when
    that is under grace_s, else 0.0. `now` is epoch seconds / datetime / Timestamp; anything
    else reads the clock. Never raises (0.0: an unreadable clock never stalls)."""
    try:
        t = _epoch_s(now)
        if t is None:
            t = _epoch_s(now_et())
        if t is None:
            return 0.0
        into = t % 60.0
        g = float(grace_s)
        return (g - into) + _GRACE_MARGIN_S if 0.0 <= into < g else 0.0
    except Exception:                                           # noqa: BLE001
        return 0.0


def closed_part(df, now=None, bar_s: float = 60.0):
    """r44 (BAR.1) — the frame's CLOSED bars: `df` itself when its newest row has
    closed (closed_pos -1), else df.iloc[:-1] (the reading before r44)."""
    if df is None:
        return df
    return df if closed_pos(df, now, bar_s) == -1 else df.iloc[:-1]


def fmt_et_short(dt: Optional[datetime] = None) -> str:
    dt = dt or now_et()
    if dt.tzinfo is None:
        dt = ET.localize(dt)
    return dt.strftime("%m/%d %H:%M ET")


def fmt_et_full(dt: Optional[datetime] = None) -> str:
    dt = dt or now_et()
    if dt.tzinfo is None:
        dt = ET.localize(dt)
    return dt.strftime("%Y-%m-%d %H:%M:%S ET")


def ts_for_db(dt: Optional[datetime] = None) -> str:
    dt = dt or now_utc()
    return dt.isoformat()


def is_rth(now: Optional[datetime] = None) -> bool:
    """True if ET time is within RTH (9:30–16:00 ET, weekdays).

    r102: takes an OPTIONAL clock so a caller (and a check) can ask about a
    specific moment. No argument = now, which is every existing call site.
    """
    now = now or now_et()
    # 🔴 r304 / DEP.9 — THE CALENDAR, NOT JUST THE WEEKDAY. Until now this
    # tested `weekday() >= 5` and nothing else, so on a market holiday it
    # returned True and `entries_open()` — the universal floor every order site
    # sits behind (r102) — said the market was open. Surfaced 2026-09-07,
    # Labor Day, when the orchestrator correctly kept the bots down while
    # devtools 35 refused a bake as "inside RTH".
    # ⚠️ ONE CALENDAR, NOT A SECOND IMPLEMENTATION. Adding a holiday set here
    # would have been a THIRD copy beside shadow/trading_day.py and
    # day_trader_pro's market_calendar.
    # ⚠️ IT FAILS TOWARD TRADING: an unlisted date is a session, including one
    # past the list's coverage. A wrong holiday costs a silent dark fleet; a
    # missed one costs an armed morning on a dead tape.
    if not market_calendar.is_trading_day(now.date()):
        return False
    t = now.time()
    # r478 / DEP.12 — the OPEN side is raw; the CLOSE side is the day's bell.
    return RTH_OPEN <= t < close_anchored(RTH_CLOSE, now)


# ── r478 / DEP.12 — THE DAY'S BELL ──────────────────────────────────────────
# Every close-anchored time in this tree (15:40 flatten, 15:45 cross and credit
# hold, 15:50/15:57 reconciles, the watchdog's 15:50-16:00, the 16:00 bell) is
# written against a 16:00 close. On an early close (market_calendar
# .EARLY_CLOSES) each moves earlier by the same number of minutes, so the
# constants stay the one source and nothing grows a half-day twin.
# ⚠️ CLOSE SIDE ONLY. Never shift an OPEN-side boundary (09:30, 09:35, the
# reconcile slots' 09:30 base): on 11-27 the market still opens at 09:30.
# ⚠️ THE CONSTANT MOVES, NOT THE CLOCK. Shifting `now` forward by 3 h wraps past
# midnight after 21:00 and reads "00:30 < 16:00" as RTH; moving the anchor
# cannot. Log lines and slot keys therefore stay in true ET.
def close_shift(now: Optional[datetime] = None) -> timedelta:
    """How much earlier than 16:00 the session at `now` closes (0 on a full day)."""
    now = now or now_et()
    try:
        return timedelta(minutes=market_calendar.close_shift_minutes(now.date()))
    except Exception:                                          # noqa: BLE001
        return timedelta(0)        # fails toward a FULL day: the pre-r478 clock


def close_anchored(t, now: Optional[datetime] = None) -> dtime:
    """A 16:00-bell constant (dtime or (h, m)) moved to the bell of `now`'s day.

    15:40 -> 12:40 on a 13:00 close; unchanged on a full day.
    """
    if not isinstance(t, dtime):
        h, m = tuple(t)[:2]
        t = dtime(int(h), int(m))
    mins = t.hour * 60 + t.minute - int(close_shift(now).total_seconds() // 60)
    mins = max(0, mins)
    return dtime(mins // 60, mins % 60, t.second)


def past_close_anchor(t, now: Optional[datetime] = None) -> bool:
    """True once the clock is at or past `t` moved to the day's bell (minute grain)."""
    now = now or now_et()
    a = close_anchored(t, now)
    return (now.hour, now.minute) >= (a.hour, a.minute)


# v3.8: flatten window opens 5 min before the hard cross so the mark-limit
# phase has time to work. Falls back to HARD_CLOSE if config is older.
try:
    from config import FLATTEN_WINDOW_OPEN_ET as _FWO
    FLATTEN_WINDOW_OPEN = dtime(*_FWO)
except Exception:
    FLATTEN_WINDOW_OPEN = HARD_CLOSE


# r230 (ERC.3) — AFTER THE BELL: the underlyings whose options can still trade to 16:15 (the FABLE audit 2026-11-15
# FA.8: "QQQ/SPX options trade until 16:15"). A LIVE position still open at the bell (a close rejected or unfilled in
# 15:55-16:00, a restart across the bell) keeps being closed until then, so an in-the-money 0DTE long is not left to
# be exercised overnight. A single stock's options stop at the bell: not listed, nothing changes. Rule constants.
AFTER_BELL_CLOSE_SYMBOLS = ("SPX", "SPXW", "XSP", "NDX", "QQQ", "SPY", "IWM")
AFTER_BELL_CLOSE_END = dtime(16, 15)


def after_bell_close_open(instrument: str, now: Optional[datetime] = None) -> bool:
    """r230 (ERC.3) — True on a trading day from the day's bell (16:00; 13:00 on a half day) to AFTER_BELL_CLOSE_END
    (16:15; 13:15) when `instrument` is one of AFTER_BELL_CLOSE_SYMBOLS. False otherwise, and on any error."""
    try:
        now = now or now_et()
        if str(instrument or "").strip().upper().lstrip("$") not in AFTER_BELL_CLOSE_SYMBOLS:
            return False
        if not market_calendar.is_trading_day(now.date()):
            return False
        t = now.time()
        return close_anchored(RTH_CLOSE, now) <= t < close_anchored(AFTER_BELL_CLOSE_END, now)
    except Exception:                                          # noqa: BLE001
        return False


# r227 (HALF.2) — the setups a 13:00 half day opens (under their normal rules), and the half-day flatten. Constants of
# the rule, not knobs: no env, no config key (the operator's L-123 ruling, 2026-12-26).
HALF_DAY_ENTRY_SETUPS = ("RunawayContinuation",)
HALF_DAY_FLATTEN = dtime(12, 0)


def is_half_day_session(now: Optional[datetime] = None) -> bool:
    """r227 — True on a listed 13:00 early close (market_calendar.is_half_day). An unreadable calendar reads a FULL day
    (False), the pre-r145 behaviour, so a broken read never darkens a full session."""
    try:
        n = now or now_et()
        return bool(market_calendar.is_half_day(n.date()))
    except Exception:                                          # noqa: BLE001
        return False


def no_entries_today(now: Optional[datetime] = None, strategy: Optional[str] = None) -> bool:
    """r145 (HALF.1) / r227 (HALF.2) — True when THIS session opens nothing for `strategy`: a listed 13:00 early close,
    unless the strategy is one of HALF_DAY_ENTRY_SETUPS (RunawayContinuation, r227: study L-123). No strategy (the
    credit verticals' choke point, the records that only ask "is this a half day") -> True all half day, as r145.

    The operator, 2026-11-22: half days are treated as bank holidays for trading, the boxes still wake and record data;
    2026-12-26 (L-123): Runaway may open on a half day under its normal rules, PARK stays blocked, and everything is
    flattened at 12:00. The one predicate: entries_open(), risk/session_guard.can_enter and main._safe_strategy ask it.
    ⚠️ A calendar that cannot be read reads a FULL day (False); entries_open keeps its own fail-closed guard.
    """
    if not is_half_day_session(now):
        return False
    return str(strategy or "") not in HALF_DAY_ENTRY_SETUPS


def half_day_flatten_due(now: Optional[datetime] = None) -> bool:
    """r227 (HALF.2) — True on a 13:00 half day at or after HALF_DAY_FLATTEN (12:00:00 ET): every open position is
    flattened (is_hard_close_time and eod_close_due read it). Full days: always False."""
    try:
        n = now or now_et()
        return is_half_day_session(n) and n.time() >= HALF_DAY_FLATTEN
    except Exception:                                          # noqa: BLE001
        return False


def entries_open(now: Optional[datetime] = None, strategy: Optional[str] = None) -> bool:
    """r101 — True once ORDERS MAY BE PLACED (config.ENTRY_OPEN_ET, 09:35 ET).

    The deciding logic runs whenever the service is up; this is the only thing
    that stops it from placing. OPENINGS ONLY — every exit path ignores it.

    ⚠️ FAILS CLOSED. A bad clock read or a malformed override returns False:
    a missed entry costs a trade, an entry placed against a range that does not
    exist costs a position nobody anchored.
    """
    # 🔴 r102 — DEFERS TO is_orb_complete(), WHICH IS THE RULE THAT ALREADY
    # EXISTED. r101 added ENTRY_OPEN_ET without grepping first; session_guard
    # line ~98 has enforced the same floor since v3 and its comment already
    # calls it "the universal floor for EVERY strategy". Two constants for one
    # rule is how two gates come to disagree, so this one is now a WRAPPER: the
    # ORB close decides, and ENTRY_OPEN_ET only survives as an override for a
    # caller passing an explicit clock (tests) or an operator moving the floor.
    # ⚠️ AND IT CARRIES THE RTH TEST. A time-of-day floor is TRUE at 16:53, so
    # on its own it would have permitted an outside-RTH fill the moment the RTH
    # short-circuit above was loosened. The floor answers "is it late enough";
    # it must also answer "is the market open".
    try:
        n = now or now_et()
        if not is_rth(n):
            return False
        # 🔴 r145 (HALF.1) — ON A 13:00 HALF DAY NOTHING OPENS, ALL SESSION.
        # The operator, 2026-11-22: "Yes, just treat them as bank holidays. No
        # trading." (the end-of-day sequence is built for a 16:00 close). This
        # replaces r478's clip at the bell minus 90 minutes (11:30), which let
        # every setup open 09:35-11:30. The bot still runs and records data;
        # is_rth and every close-anchored time are unchanged. Full days: no
        # change (the r60 ruling stands — there is no global afternoon cutoff).
        if no_entries_today(n, strategy):                      # r227 (HALF.2): HALF_DAY_ENTRY_SETUPS open on a half day
            return False
        # 🔴 r59 (ENT.1) — THE OVERRIDE APPLIES ON THE PRODUCTION CLOCK TOO. It used to
        # need an explicit `now`, and both choke points call this bare, so
        # OT_ENTRY_OPEN_ET was dead in production (AMZN 2026-10-30: a 10:00 floor,
        # a 09:38 Breakout). It can only move the floor LATER than the range.
        import config as _cfg
        if not is_orb_complete(n):
            return False
        _override = getattr(_cfg, "ENTRY_OPEN_ET", None)
        if _override is not None:
            h, m = tuple(_override)[:2]
            return (n.hour, n.minute) >= (int(h), int(m))
        return True
    except Exception:                                          # noqa: BLE001
        return False


def eod_close_due(assignment_risk: bool, now: Optional[datetime] = None) -> bool:
    """r149 (EOD.1) — has THIS position's end-of-day close begun? Assignment
    risk (a short leg) from 15:45, on a resting best-case limit; everything
    else from 15:50, on the ladder. Both cross at 15:55 (HARD_CLOSE)."""
    # r268 (DEP.12, fork-only site) — anchored to the day's bell: 12:45 / 12:50 on a 13:00 close.
    n = now or now_et()
    # r227 (HALF.2): on a 13:00 half day every position's close is due from 12:00:00 ET (the blanket flatten).
    return n.time() >= close_anchored(_EOD_REST if assignment_risk else _EOD_LAD, n) or half_day_flatten_due(n)


def is_hard_close_time(now: Optional[datetime] = None) -> bool:
    """True if the end-of-day flatten window is open (≥ FLATTEN_WINDOW_OPEN: 15:45 ET since r149, config
    EOD_SCHEDULE["resting_at"]; 15:40 is the entries stop, not this window. r199 ORB.11: was "≥ 15:40 ET").

    v3.8: the window now OPENS FIVE MINUTES EARLIER than the hard close itself.
    15:40-15:44 the flatten posts mark-limits (re-priced each tick) so a
    position can close without paying the spread; at 15:45 it crosses and the
    position closes unconditionally. Opening at 15:45 would have left zero time
    for the limit phase — the escalation would never fire before the bell. The
    cross-over instant is still HARD_CLOSE (15:45); see
    execution/limit_ladder.hard_close_order_mode.
    r478 / DEP.12: 12:40 on a 13:00 close (close_anchored)."""
    now = now or now_et()
    # r227 (HALF.2): on a 13:00 half day the window opens at 12:00:00 ET (the blanket flatten).
    return now.time() >= close_anchored(FLATTEN_WINDOW_OPEN, now) or half_day_flatten_due(now)


# r60 (2026-08-21): is_past_entry_cutoff() DELETED with ORB_NO_ENTRY_AFTER_ET —
# the 14:00 number was never an operator decision (provenance in config.py).
# Callers rerouted: session_guard's global block is deleted outright;
# orb_engine's re-arm check now reads ORB's OWN specced cutoff (11:00), which
# is what actually bounds an ORB re-entry and always did.


def is_orb_complete(now: Optional[datetime] = None) -> bool:
    """True if the ORB window has closed and we can look for setups.

    r102: THIS IS THE AUTHORITY FOR THE 09:35 ENTRY FLOOR. `entries_open()`
    wraps it rather than carrying a second constant — session_guard has
    enforced this same floor since v3 and calls it "the universal floor for
    EVERY strategy". Optional clock, as is_rth.
    """
    now = now or now_et()
    return now.time() >= ORB_END


def minutes_since(dt: datetime) -> float:
    """Minutes elapsed since dt (handles timezone-aware and naive)."""
    now = now_utc()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (now - dt).total_seconds() / 60


def today_et() -> datetime:
    """Today's date at midnight ET."""
    return now_et().replace(hour=0, minute=0, second=0, microsecond=0)


def seconds_until_rth_open() -> float:
    """Seconds until next RTH open (9:30 ET). Returns 0 if already open."""
    now = now_et()
    if is_rth():
        return 0
    open_today = now.replace(hour=9, minute=30, second=0, microsecond=0)
    if now < open_today and now.weekday() < 5:
        return (open_today - now).total_seconds()
    # Next weekday
    days_ahead = 1
    while (now + timedelta(days=days_ahead)).weekday() >= 5:
        days_ahead += 1
    next_open = (now + timedelta(days=days_ahead)).replace(
        hour=9, minute=30, second=0, microsecond=0
    )
    return (next_open - now).total_seconds()


def current_session_label() -> str:
    """Human-readable session label."""
    now = now_et()
    t = now.time()
    if t < RTH_OPEN:
        return "pre_market"
    if RTH_OPEN <= t < ORB_END:
        return "orb_window"
    if ORB_END <= t < dtime(11, 0):
        return "early_session"
    if dtime(11, 0) <= t < dtime(14, 0):
        return "mid_session"
    if dtime(14, 0) <= t < close_anchored(HARD_CLOSE, now):
        return "late_session"
    return "closed"
