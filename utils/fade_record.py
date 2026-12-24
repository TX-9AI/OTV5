"""
utils/fade_record.py  v5.1
v5.1  2026-12-24  OTV5 r221 (FADE.2; record only; lead L-121, study FADE_SKIP_L121_20261223) — THE ENTRY ROW CARRIES THE
      L-121 FEATURE READINGS AT 15:44. NEW key "l121" on the entry phase: {"rule": L121_RULE, "features": the study's
      analyze.feats() on the same inputs (SPX 1m bars starting 09:30..15:44 from the box's candles, the prior close,
      VIX's 15:44 close per A3): x, prior, d, last_bar, n1m, F1_CLV, F2_LATE (sigma_day from VIX 15:44), F5_SIZE,
      F3_RSI (oriented 5m RSI(14) Wilder at the 15:40 bar), F7_ER5, F8_COIL + F8_parts (coil = median BB(20,2) width
      14:15..15:30 < 11:05..14:10, w_late / w_early, near = CLV >= 0.80, release = the 15:35 / 15:40 close at / through
      the band), F9_MACD + F9_h (oriented MACD(12,26,9) histogram, last three 5m bars), F4_GEX / F4_age_s, F6_UP;
      "skip": the study's skip_calls() with its frozen B1 thresholds (L121_THRESHOLDS, from thresholds.json);
      "vix1544"; "gex": the 0DTE net-GEX ratio within +-2% of spot from the box's own chain snapshot file
      (analysis/chain_snapshot's data/chain_snapshots/<day>/SPX.jsonl.gz, the last 0DTE record 15:00..15:45:00, read
      once; the study's gex() arithmetic) with its ts_et and age_s, or null}. Pure functions, ported verbatim in
      substance (L121 section); nothing reads them; the entry row's other keys and every phase are unchanged. Built
      parity: all 82 study sessions (cache m1 + prior + vix1544 + the cached gex) and 12-23 (day_1223) give
      features.json / calls_1223.json exactly.
v5.0  2026-12-23  OTV5 r217 (FADE.1; record only; lead L-120, study FADE_1545_L120_20261223, PASS for A, B and C on its
      primary-independent read; the operator approved the build 2026-12-23) — new. THE "15:45 TREND FADE" SPX 0DTE DEBIT
      SPREAD, WRITTEN DOWN EVERY FULL SESSION ON THE SPX BOX AND NEVER TRADED. A forward record of the study's frozen rule
      and pricing (PREREG.md + A1 + A2; extract.py / analyze.py), so the forward read uses the same numbers.

      RECORD ONLY. No order, no broker, no stream, no REST call, no subscription: every input is already in the box's own
      feed store, opened read-only (?mode=ro). Nothing here is read by any entry, exit, risk, plan, admission or sizing
      path. No config key, env knob or configure.sh item (code constants only). Never raises.

      THE RULE (the study's, exactly):
        signal  SPX = the close of the SPX 1m bar starting 15:44 ET (the last 1m close at/before 15:45:00); prior close =
                the close of the prior session's last 1m bar before its bell (the 15:59 bar; 12:59 after a 13:00 day).
                SPX > prior -> PUT debit spread; SPX < prior -> CALL debit spread; equal -> a skip row (reason "equal").
        strikes 15 wide on the $5 grid, short = long - 15 (put) / + 15 (call). A NEAREST: floor(x / 5 + 0.5) x 5 (half
                up). B the ITM side: put lowest strike >= SPX, call highest <= SPX. C the OTM side: put highest < SPX,
                call lowest > SPX. SPX exactly on a strike: B that strike, C the next one out (on_strike recorded).
        quotes  per leg (.SPXW<yymmdd><P|C><K>) the LAST quote_series event with ts_epoch <= 15:45:00 whose bid / ask are
                present, finite, ask > 0 and bid <= ask (bid 0 is kept): bid, ask, bid_size, ask_size, ts, age_s. A leg
                older than STALE_S 300 s or missing -> that variant only is unusable (err), as in the study.
        cost    long ASK - short BID at 15:45 (worst case). cost <= 0 -> that variant unusable.
        15:55   the same read at 15:55:00: per leg bid / ask, the spread's bid (long bid - short ask), ask (long ask -
                short bid) and mid (long mid - short mid), each leg <= 300 s old; R1555 = (mid - cost) / cost.
        settle  SPX's 15:59 1m close (the study's settlement proxy); payoff = clamp(intrinsic, 0, 15); pnl = payoff - cost;
                R = pnl / cost; usd = pnl x 100 (one spread). The official close, where the vendor's Summary carries it
                (session_summary: today's day_close_price after 16:00, else the next session's prev_day_close_price),
                is a second payoff (pnl_official / R_official), never mixed with the first.

      WHEN (main calls pass_() in the hard-close branch after the close work and in the observing branch, after
      _iv_rank_pass; nothing else calls it). Four phases per full session, each written ONCE:
        entry     from 15:45:05 ET (the 15:44 bar final, BAR_FINAL_GRACE_S 3 s + 2 s)
        mark1555  from 15:55:05
        settle    from 16:00:05 (the 15:59 bar final)
        official  after settle when the official close was not yet published; looked for on later passes
      A phase runs once its inputs are in the store (the bar present; quote_series flushed past the instant), or
      DEFER_S 300 s after it was due with what is there (gaps flagged, not silent). Every value is read for the fixed
      instant, so a late pass (a restart, the next morning's pre-open pass) records the same numbers with late=true:
      the target session is today from 15:45:05, else the previous session (catch-up) until today's 15:45:05.
      Skipped: a non-trading day, a 13:00 half day (utils.time_utils.no_entries_today) and every box but SPX.

      ROWS: data/counterfactual/fade_1545.jsonl (OT_COUNTERFACTUAL_DIR in tests; the overnight_record / pin_gate
      pattern: box-local, read with the fleet run tool), event "fade_1545", one row per phase, and one
      "[fade1545] <phase> {json}" INFO line in bot.log. Restart-safe: the file is read once per process per session and
      a phase already in it is never written again.
"""
from __future__ import annotations

import json
import logging
import math
import os
import time
from datetime import date, datetime, timedelta
from typing import Dict, Optional

logger = logging.getLogger(__name__)

FILE = "fade_1545.jsonl"
RULE = "fade_1545_v1"          # the study's frozen rule (L-120 PREREG + A1 + A2)
SYMBOL = "SPX"                 # the only box that records
WIDTH = 15.0
GRID = 5
STALE_S = 300.0                # a leg older than this at the instant is unusable (study A1)
LOOKBACK_S = 900.0             # the quote read's lower bound (an older leg is reported stale with its age)
SIGNAL_BAR = (15, 44)          # the bar whose close is "SPX at 15:45"
ENTRY_AT = (15, 45, 0)
MARK_AT = (15, 55, 0)
SETTLE_BAR = (15, 59)
TAKE_AFTER_S = 5.0             # BAR_FINAL_GRACE_S 3 s + 2 s
DEFER_S = 300.0
PHASES = ("entry", "mark1555", "settle", "official")
VARIANTS = ("A", "B", "C")
MIN_RTH_BARS = 380             # the study's full-session filter (analyze.py), recorded as study_usable
L121_RULE = "fade_skip_l121_v1"   # r221 (FADE.2): lead L-121 PREREG + A1 + A2 + A3, the features at 15:44
# r221: the study's B1 thresholds (thresholds.json, outcome-blind terciles of the 66 pre-11-30 sessions), frozen
L121_THRESHOLDS = {
    "F1_CLV": {"q33": 0.6121181598967452, "q67": 0.8008520903332788},
    "F2_LATE": {"q33": -0.01656404887404942, "q67": 0.04080393745612924},
    "F3_RSI": {"q33": 49.44775411796507, "q67": 56.90277708402375},
    "F5_SIZE": {"q33": 0.33020020083365165, "q67": 0.7057402160388078},
    "F7_ER5": {"q33": 0.07268150682109693, "q67": 0.16676776225224052},
}
L121_TERC = ("F1_CLV", "F2_LATE", "F3_RSI", "F5_SIZE", "F7_ER5")
GEX_FROM = (15, 0, 0)          # r221: the chain snapshot window the study read (15:00 .. 15:45:00)
GEX_BAND = 0.02                # strikes within +-2% of spot
_STATE: Dict[str, object] = {"day": None, "rows": {}, "said": set()}


def _dir() -> str:
    return os.environ.get("OT_COUNTERFACTUAL_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "counterfactual")


def path() -> str:
    return os.path.join(_dir(), FILE)


def reset() -> None:
    """Tests: forget this process's state (a restart)."""
    _STATE.update(day=None, rows={}, said=set())


def _warn_once(kind: str, msg: str, *a) -> None:
    key = (str(_STATE.get("day")), kind)
    if key in _STATE["said"]:
        return
    _STATE["said"].add(key)
    try:
        logger.warning("[fade1545] " + msg, *a)
    except Exception:                                           # noqa: BLE001
        pass


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _symbol() -> str:
    try:
        import config
        return str(getattr(config, "INSTRUMENT", "") or "")
    except Exception:                                           # noqa: BLE001
        return ""


# ── the study's arithmetic (analyze.py, verbatim in substance) ────────────────────────────────────────────────────
def strikes(x: float, side: str):
    """{A, B, C} long strikes and the on-strike flag for SPX x and side P / C (analyze.py strikes())."""
    on = abs(x / GRID - round(x / GRID)) < 1e-9
    a = math.floor(x / GRID + 0.5) * GRID
    if side == "P":
        b = math.ceil(x / GRID - 1e-12) * GRID
        c = (math.floor(x / GRID - 1e-12) * GRID) if not on else round(x / GRID) * GRID - GRID
    else:
        b = math.floor(x / GRID + 1e-12) * GRID
        c = (math.ceil(x / GRID + 1e-12) * GRID) if not on else round(x / GRID) * GRID + GRID
    if on:
        b = round(x / GRID) * GRID
    return {"A": int(a), "B": int(b), "C": int(c)}, on


def short_strike(side: str, k: int) -> int:
    return int(k - WIDTH) if side == "P" else int(k + WIDTH)


def intrinsic(side: str, k: float, st: float) -> float:
    """The 15-wide debit spread's value at settlement st, clamped to [0, 15]."""
    ks = k - WIDTH if side == "P" else k + WIDTH
    v = (max(k - st, 0) - max(ks - st, 0)) if side == "P" else (max(st - k, 0) - max(st - ks, 0))
    return min(max(v, 0.0), WIDTH)


def leg_symbol(d: date, side: str, k: int) -> str:
    return ".SPXW%s%s%d" % (d.strftime("%y%m%d"), side, int(k))


# ── r221 (FADE.2): the L-121 features (FADE_SKIP_L121_20261223 analyze.py feats() / skip_calls() / extract.py gex()) ──
def _five(m1, t0):
    b = {}
    for t, o, h, l, c in m1:
        i = int((t - t0) // 300)
        if i < 0:
            continue
        if i not in b:
            b[i] = [o, h, l, c]
        else:
            b[i][1] = max(b[i][1], h)
            b[i][2] = min(b[i][2], l)
            b[i][3] = c
    return [b[i] + [i] for i in sorted(b)]


def _ema(xs, n):
    k = 2 / (n + 1)
    out = []
    e = xs[0]
    for x in xs:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def _rsi(cl, n=14):
    if len(cl) < n + 1:
        return None
    d = [cl[i] - cl[i - 1] for i in range(1, len(cl))]
    g = sum(max(x, 0) for x in d[:n]) / n
    lo = sum(max(-x, 0) for x in d[:n]) / n
    for x in d[n:]:
        g = (g * (n - 1) + max(x, 0)) / n
        lo = (lo * (n - 1) + max(-x, 0)) / n
    return 100.0 if lo == 0 else 100 - 100 / (1 + g / lo)


def _bb(cl, j, n=20):
    if j + 1 < n:
        return None
    w = cl[j + 1 - n:j + 1]
    m = sum(w) / n
    sd = (sum((x - m) ** 2 for x in w) / n) ** .5
    return m, m + 2 * sd, m - 2 * sd


def _med(v):
    v = sorted(v)
    n = len(v)
    return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)


def l121_features(m1, prior, vix, g=None):
    """r221 - the study's feats(m1, prior, vix, g): m1 = [[t_epoch, o, h, l, c]] SPX 1m bars STARTING 09:30..15:44 only;
    vix = VIX's 15:44 1m close (A3: sigma_day = prior x vix / 100 / sqrt(252)); g = a gex dict or None. Same keys and
    arithmetic as analyze.py; None with no bars or no prior. Pure."""
    if not m1 or prior is None:
        return None
    m1 = sorted(m1)
    t0 = m1[0][0]
    from zoneinfo import ZoneInfo
    d0 = datetime.fromtimestamp(t0, ZoneInfo("America/New_York")).replace(hour=9, minute=30, second=0)
    t0 = d0.timestamp()
    t1514 = t0 + (5 * 60 + 44) * 60
    x = m1[-1][4]
    d = 1 if x > prior else -1
    hi = max(b[2] for b in m1)
    lo = min(b[3] for b in m1)
    f = dict(x=x, prior=prior, d=d, last_bar=m1[-1][0] - t0, n1m=len(m1))
    f["F1_CLV"] = ((x - lo) if d > 0 else (hi - x)) / (hi - lo) if hi > lo else None
    sig = prior * vix / 100 / math.sqrt(252) if vix else None
    ref = [b for b in m1 if b[0] <= t1514]
    f["F2_LATE"] = d * (x - ref[-1][4]) / sig if (sig and ref and t1514 - ref[-1][0] <= 300) else None
    f["F5_SIZE"] = abs(x - prior) / sig if sig else None
    b5 = _five(m1, t0)
    cl = [b[3] for b in b5]
    idx = [b[4] for b in b5]
    complete = idx and idx[-1] == 74
    r = _rsi(cl) if complete else None
    f["F3_RSI"] = (r if d > 0 else 100 - r) if r is not None else None
    if complete:
        pts = [m1[0][1]] + cl
        s = sum(abs(pts[i] - pts[i - 1]) for i in range(1, len(pts)))
        f["F7_ER5"] = abs(pts[-1] - pts[0]) / s if s else None
    else:
        f["F7_ER5"] = None
    f["F8_COIL"] = None
    f["F8_parts"] = None
    if complete and f["F1_CLV"] is not None:
        wid = {}
        for j in range(len(cl)):
            q = _bb(cl, j)
            if q:
                wid[idx[j]] = ((q[1] - q[2]) / q[0], q)
        early = [w for i, (w, _) in wid.items() if 19 <= i <= 56]
        late = [w for i, (w, _) in wid.items() if 57 <= i <= 72]
        jmap = {idx[j]: j for j in range(len(cl))}
        rel = None
        if 73 in wid and 74 in wid:
            rel = any((cl[jmap[i]] >= wid[i][1][1]) if d > 0 else (cl[jmap[i]] <= wid[i][1][2]) for i in (73, 74))
        if len(early) >= 20 and len(late) >= 12 and rel is not None:
            a = _med(late) < _med(early)
            bnear = f["F1_CLV"] >= 0.80
            f["F8_parts"] = dict(coil=a, near=bnear, release=rel, w_late=_med(late), w_early=_med(early))
            f["F8_COIL"] = bool(a and bnear and rel)
    f["F9_MACD"] = None
    if complete and len(cl) >= 40 and idx[-3:] == [72, 73, 74]:
        e12, e26 = _ema(cl, 12), _ema(cl, 26)
        mac = [a - b for a, b in zip(e12, e26)]
        sg = _ema(mac, 9)
        h = [d * (a - b) for a, b in zip(mac, sg)]
        f["F9_MACD"] = bool((h[-3] <= 0 < h[-2]) or (h[-2] <= 0 < h[-1]))
        f["F9_h"] = h[-3:]
    f["F4_GEX"] = g["ratio"] if g and g.get("ratio") is not None else None
    f["F4_age_s"] = g and g.get("age_s")
    f["F6_UP"] = d > 0
    return f


def l121_skips(f):
    """r221 - the study's skip_calls(f, th) with the frozen B1 thresholds (L121_THRESHOLDS). Pure; None in -> None."""
    if not f:
        return None
    th = L121_THRESHOLDS
    s = {}
    for k in L121_TERC:
        s[k] = None if f[k] is None else f[k] >= th[k]["q67"]
    s["F3b_RSI_LOW"] = None if f["F3_RSI"] is None else f["F3_RSI"] <= th["F3_RSI"]["q33"]
    s["F3a_RSI_HIGH"] = s.pop("F3_RSI")
    s["F4_GEX_NEG"] = None if f["F4_GEX"] is None else f["F4_GEX"] < 0
    s["F8_COIL"] = f["F8_COIL"]
    s["F9_MACD"] = f["F9_MACD"]
    s["F8c_COMPRESS"] = None if not f.get("F8_parts") else bool(f["F8_parts"]["coil"])
    return s


def gex_from_records(records, day: str, t45: float):
    """r221 - the study's gex(day) over chain snapshot records (newest first by ts): the first 0DTE record (expiry ==
    day) with ts_et <= 15:45:00 -> net GEX within +-2% of spot (calls +, puts -; gamma x OI x 100 x S; OI > 0, gamma !=
    0), gross, ratio = net / gross, the pin, ts_et, age_s. None when there is none. Pure."""
    for r in records:
        if r.get("expiry") != day:
            continue
        ts = datetime.fromisoformat(r["ts_et"]).timestamp()
        if ts > t45:
            continue
        S = float(r["underlying"])
        per = {}
        for x in r.get("contracts") or []:
            K = float(x["strike"])
            oi = x.get("oi") or 0
            g = x.get("gamma") or 0
            if oi <= 0 or g == 0 or abs(K - S) / S > GEX_BAND:
                continue
            per[K] = per.get(K, 0.0) + (1 if x["type"] == "C" else -1) * g * oi * 100 * S
        gross = sum(abs(v) for v in per.values())
        return dict(ts_et=r["ts_et"], age_s=round(t45 - ts), underlying=S, n_strikes=len(per),
                    net=sum(per.values()), gross=gross, ratio=(sum(per.values()) / gross) if gross else None,
                    pin=max(per, key=per.get) if per else None)
    return None


def _gex_local(d: date, t45: float):
    """r221 - the box's own chain snapshot file for d (analysis/chain_snapshot), records 15:00..15:45:00 + 60 s newest
    first -> gex_from_records. None when the file or a record is missing. Read-only, never raises."""
    try:
        import gzip
        from analysis import chain_snapshot as _cs
        p = os.path.join(_cs._OUT_ROOT, d.isoformat(), "%s.jsonl.gz" % SYMBOL)
        if not os.path.exists(p):
            return None
        lo = _ep(d, GEX_FROM)
        recs = []
        with gzip.open(p, "rt") as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                    ts = datetime.fromisoformat(r["ts_et"]).timestamp()
                except Exception:                               # noqa: BLE001
                    continue
                if lo <= ts <= t45 + 60:
                    recs.append((ts, r))
        recs.sort(key=lambda z: z[0], reverse=True)
        return gex_from_records([r for _ts, r in recs], d.isoformat(), t45)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("gex", "gex read failed (%s: %s) - recorded as null", type(exc).__name__, exc)
        return None


def _l121(c, d: date, x, prior, vix):
    """r221 - the entry row's "l121" block: the features at 15:44 from the box's own store. Never raises."""
    try:
        t45 = _ep(d, ENTRY_AT)
        rows = _bars(c, SYMBOL, _ep(d, (9, 30, 0)), _ep(d, SIGNAL_BAR + (0,)))
        m1 = [[int(round(int(t) / 1000.0)), _f(o), _f(h), _f(lo), _f(cl)] for t, o, h, lo, cl in rows]
        m1 = [b for b in m1 if None not in b]
        g = _gex_local(d, t45)
        f = l121_features(m1, prior, vix, g)
        return {"rule": L121_RULE, "features": f, "skip": l121_skips(f), "vix1544": vix, "n1m": len(m1),
                "gex": g}
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("l121", "L-121 features failed (%s: %s) - recorded as null", type(exc).__name__, exc)
        return {"rule": L121_RULE, "features": None, "skip": None, "err": "%s: %s" % (type(exc).__name__, exc)}


# ── clock ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _at(d: date, hms) -> datetime:
    from utils.time_utils import ET
    naive = datetime(d.year, d.month, d.day, *hms)
    return ET.localize(naive) if hasattr(ET, "localize") else naive.replace(tzinfo=ET)


def _ep(d: date, hms) -> float:
    return _at(d, hms).timestamp()


def _full_session(d: date) -> bool:
    from utils import market_calendar as mc
    from utils.time_utils import no_entries_today
    return bool(mc.is_trading_day(d)) and not no_entries_today(_at(d, (12, 0)))


def _prior_session(d: date) -> Optional[date]:
    from utils import market_calendar as mc
    p = d - timedelta(days=1)
    for _ in range(14):
        if mc.is_trading_day(p):
            return p
        p -= timedelta(days=1)
    return None


# ── the store (read-only) ─────────────────────────────────────────────────────────────────────────────────────────
def _conn():
    import sqlite3
    from utils.paths import feed_db_path
    return sqlite3.connect("file:%s?mode=ro" % feed_db_path(), uri=True, timeout=2.0)


def _bar(c, sym: str, t: float):
    r = c.execute("SELECT open, high, low, close FROM candles WHERE symbol=? AND interval='1m' AND ts_epoch_ms=?",
                  (sym, int(round(t * 1000)))).fetchone()
    return None if r is None else tuple(_f(x) for x in r)


def _bars(c, sym: str, lo: float, hi: float):
    return c.execute("SELECT ts_epoch_ms, open, high, low, close FROM candles WHERE symbol=? AND interval='1m' AND "
                     "ts_epoch_ms >= ? AND ts_epoch_ms <= ? ORDER BY ts_epoch_ms",
                     (sym, int(round(lo * 1000)), int(round(hi * 1000)))).fetchall()


def leg_quote(c, sym: str, t: float) -> Optional[dict]:
    """The last valid quote_series event of sym with ts_epoch <= t (study A1): bid / ask present and finite, ask > 0,
    bid <= ask. None when there is none inside LOOKBACK_S."""
    for ts, bid, ask, bsz, asz in c.execute(
            "SELECT ts_epoch, bid_price, ask_price, bid_size, ask_size FROM quote_series WHERE streamer_symbol=? AND "
            "ts_epoch <= ? AND ts_epoch >= ? ORDER BY ts_epoch DESC", (sym, float(t), float(t) - LOOKBACK_S)):
        b, a = _f(bid), _f(ask)
        if b is None or a is None or a <= 0 or b > a:
            continue
        return {"sym": sym, "bid": b, "ask": a, "bid_size": _f(bsz), "ask_size": _f(asz), "ts": float(ts),
                "age_s": round(float(t) - float(ts), 3)}
    return None


def _flushed_past(c, t: float) -> bool:
    """quote_series holds an event after t (the feed's buffer has flushed past the instant)."""
    return c.execute("SELECT 1 FROM quote_series WHERE ts_epoch > ? LIMIT 1", (float(t),)).fetchone() is not None


def _covered(c, t: float) -> bool:
    """The stream was live across t: an event in [t - STALE_S, t] and one after t (the study's 'a quote file covers
    15:45', on the box)."""
    before = c.execute("SELECT 1 FROM quote_series WHERE ts_epoch <= ? AND ts_epoch >= ? LIMIT 1",
                       (float(t), float(t) - STALE_S)).fetchone() is not None
    return before and _flushed_past(c, t)


def _official(c, d: date) -> Optional[dict]:
    """SPX's official close for session d from the vendor Summary, where published: a row after d's bell whose day_id is
    d with day_close_price, else a later row whose prev_day_id is d with prev_day_close_price."""
    did = (d - date(1970, 1, 1)).days
    bell = _ep(d, (16, 0, 0))
    best = None
    for ts, day_id, prev_id, close, prev_close in c.execute(
            "SELECT ts_epoch, day_id, prev_day_id, day_close_price, prev_day_close_price FROM session_summary WHERE "
            "symbol=? AND ts_epoch > ? ORDER BY ts_epoch", (SYMBOL, bell)):
        if day_id == did and _f(close) is not None:
            best = {"close": _f(close), "src": "summary.day_close_price", "ts": float(ts)}
        elif prev_id == did and _f(prev_close) is not None and best is None:
            best = {"close": _f(prev_close), "src": "summary.prev_day_close_price", "ts": float(ts)}
    return best


def _summary_prev_close(c, d: date) -> Optional[float]:
    """Informational: the vendor's prev_day_close_price on session d (the official prior close; the rule uses the 1m
    bar, as the study did)."""
    did = (d - date(1970, 1, 1)).days
    r = c.execute("SELECT prev_day_close_price FROM session_summary WHERE symbol=? AND day_id=? AND "
                  "prev_day_close_price IS NOT NULL ORDER BY ts_epoch DESC LIMIT 1", (SYMBOL, did)).fetchone()
    return _f(r[0]) if r else None


# ── the phases ────────────────────────────────────────────────────────────────────────────────────────────────────
def _due(d: date, phase: str) -> float:
    hms = {"entry": ENTRY_AT, "mark1555": MARK_AT, "settle": (16, 0, 0), "official": (16, 0, 0)}[phase]
    return _ep(d, hms) + TAKE_AFTER_S


def _entry(c, d: date, now: float, force: bool):
    t45 = _ep(d, ENTRY_AT)
    sig = _bar(c, SYMBOL, _ep(d, SIGNAL_BAR + (0,)))
    if not force and (sig is None or not _flushed_past(c, t45)):
        return None                                             # the store has not caught up: next pass
    p = _prior_session(d)
    prior, prior_bar = None, None
    if p is not None:
        from utils import market_calendar as mc
        ct = mc.close_time(p)
        pb = (datetime(2000, 1, 1, ct.hour, ct.minute) - timedelta(minutes=1)).time()
        b = _bar(c, SYMBOL, _ep(p, (pb.hour, pb.minute, 0)))
        prior, prior_bar = (b[3] if b else None), "%s %02d:%02d" % (p.isoformat(), pb.hour, pb.minute)
    x = sig[3] if sig else None
    row = {"spx1544": x, "prior_session": p.isoformat() if p else None, "prior_bar": prior_bar, "prior_close": prior,
           "prior_close_summary": _summary_prev_close(c, d)}
    vb = _bar(c, "VIX", _ep(d, SIGNAL_BAR + (0,)))
    row["vix1544"] = vb[3] if vb else None
    if x is None:
        return dict(row, skip="no SPX 15:44 bar")
    if prior is None:
        return dict(row, skip="no prior-session close bar")
    row["l121"] = _l121(c, d, x, prior, row["vix1544"])          # r221 (FADE.2): record only, the features at 15:44
    if x == prior:
        return dict(row, skip="equal")
    side = "P" if x > prior else "C"
    ks, on = strikes(x, side)
    cov = _covered(c, t45)
    row.update(side=side, on_strike=on, covered=cov, v={})
    for v in VARIANTS:
        k = ks[v]
        kt = short_strike(side, k)
        ls, ss = leg_symbol(d, side, k), leg_symbol(d, side, kt)
        lq, sq = leg_quote(c, ls, t45), leg_quote(c, ss, t45)
        out = {"K": k, "Ks": kt, "long": lq or {"sym": ls}, "short": sq or {"sym": ss}}
        if not cov:
            out["err"] = "no 15:45 quote coverage"
        elif lq is None or sq is None:
            out["err"] = "missing leg %s/%s" % (lq is not None, sq is not None)
        elif lq["age_s"] > STALE_S or sq["age_s"] > STALE_S:
            out["err"] = "stale leg"
        else:
            cost = round(lq["ask"] - sq["bid"], 4)
            out["cost"] = cost
            if cost <= 0:
                out["err"] = "cost<=0 %.2f" % cost
        row["v"][v] = out
    return row


def _mark(c, d: date, now: float, force: bool, entry: dict):
    t55 = _ep(d, MARK_AT)
    if not force and not _flushed_past(c, t55):
        return None
    row = {"v": {}}
    for v in VARIANTS:
        e = (entry.get("v") or {}).get(v) or {}
        if "K" not in e:
            continue
        lq, sq = leg_quote(c, e["long"]["sym"], t55), leg_quote(c, e["short"]["sym"], t55)
        out = {"long": lq or {"sym": e["long"]["sym"]}, "short": sq or {"sym": e["short"]["sym"]}}
        if lq is None or sq is None or lq["age_s"] > STALE_S or sq["age_s"] > STALE_S:
            out["err"] = "missing or stale leg"
        else:
            out.update(bid=round(lq["bid"] - sq["ask"], 4), ask=round(lq["ask"] - sq["bid"], 4),
                       mid=round((lq["bid"] + lq["ask"]) / 2 - (sq["bid"] + sq["ask"]) / 2, 4))
            cost = e.get("cost")
            if "err" not in e and cost:
                out["R1555"] = round((out["mid"] - cost) / cost, 6)
        row["v"][v] = out
    return row


def _pnl(side, e, st):
    pay = round(intrinsic(side, e["K"], st), 4)
    pnl = round(pay - e["cost"], 4)
    return {"payoff": pay, "pnl": pnl, "R": round(pnl / e["cost"], 6), "usd": round(pnl * 100, 2)}


def _settle(c, d: date, now: float, force: bool, entry: dict, mark: Optional[dict]):
    b59 = _bar(c, SYMBOL, _ep(d, SETTLE_BAR + (0,)))
    if not force and b59 is None:
        return None
    rth = _bars(c, SYMBOL, _ep(d, (9, 30, 0)), _ep(d, SETTLE_BAR + (0,)))
    o = _ep(d, (9, 30, 0)) * 1000
    opn = next((_f(r[1]) for r in rth if r[0] == int(round(o))), None)
    his = [_f(r[2]) for r in rth if _f(r[2]) is not None]
    los = [_f(r[3]) for r in rth if _f(r[3]) is not None]
    st = b59[3] if b59 else None
    s1544 = _bar(c, SYMBOL, _ep(d, SIGNAL_BAR + (0,)))
    row = {"spx1559": st, "n_rth": len(rth), "open": opn, "hi": max(his) if his else None, "lo": min(los) if los else None,
           "spx1544_at_settle": s1544[3] if s1544 else None}
    row["trend"] = (abs(st - opn) / ((row["hi"] - row["lo"]) or 1e-9) >= 0.5) if None not in (st, opn, row["hi"],
                                                                                              row["lo"]) else None
    row["study_usable"] = bool(st is not None and len(rth) >= MIN_RTH_BARS)
    off = _official(c, d)
    row["official"] = off
    row["v"] = {}
    side = entry.get("side")
    for v in VARIANTS:
        e = (entry.get("v") or {}).get(v) or {}
        if "K" not in e:
            continue
        if "err" in e:
            row["v"][v] = {"err": e["err"]}
            continue
        out = {"K": e["K"], "Ks": e["Ks"], "cost": e["cost"]}
        if st is None:
            out["err"] = "no SPX 15:59 bar"
        else:
            out.update(_pnl(side, e, st))
        m = ((mark or {}).get("v") or {}).get(v) or {}
        out["mid1555"] = m.get("mid")
        out["R1555"] = m.get("R1555")
        if off is not None:
            q = _pnl(side, e, off["close"])
            out.update(payoff_official=q["payoff"], pnl_official=q["pnl"], R_official=q["R"], usd_official=q["usd"])
        row["v"][v] = out
    return row


def _official_row(c, d: date, entry: dict):
    off = _official(c, d)
    if off is None:
        return None
    row = {"official": off, "v": {}}
    for v in VARIANTS:
        e = (entry.get("v") or {}).get(v) or {}
        if "K" in e and "err" not in e:
            q = _pnl(entry.get("side"), e, off["close"])
            row["v"][v] = {"payoff_official": q["payoff"], "pnl_official": q["pnl"], "R_official": q["R"],
                           "usd_official": q["usd"]}
    return row


# ── the pass ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _restore(d: str) -> None:
    rows: Dict[str, dict] = {}
    try:
        with open(path()) as fh:
            for ln in fh:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if r.get("day") == d and r.get("phase") in PHASES:
                    rows.setdefault(r["phase"], r)
    except FileNotFoundError:
        pass
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("restore", "the file is unread (%s: %s) - a restart may repeat a row", type(exc).__name__, exc)
    _STATE.update(day=d, rows=rows)


def _write(d: date, phase: str, body: dict, now: float) -> None:
    from utils.time_utils import ET
    out = {"event": "fade_1545", "rule": RULE, "phase": phase, "day": d.isoformat(), "symbol": SYMBOL,
           "ts_epoch": round(now, 3), "taken_at": datetime.fromtimestamp(now, tz=ET).isoformat(),
           "late": now > _due(d, phase) + 60.0, **body}
    _STATE["rows"][phase] = out
    try:
        os.makedirs(_dir(), exist_ok=True)
        with open(path(), "a") as fh:
            fh.write(json.dumps(out, default=str) + "\n")
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("write", "row NOT written (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)
    try:
        logger.info("[fade1545] %s %s", phase, json.dumps(out, default=str))
    except Exception:                                           # noqa: BLE001
        pass


def _target(now_dt) -> Optional[date]:
    """Today from 15:45:05 on a full session, else the previous session (catch-up) when it was a full one."""
    today = now_dt.date()
    if _full_session(today) and now_dt.timestamp() >= _due(today, "entry"):
        return today
    p = _prior_session(today)
    return p if (p is not None and _full_session(p)) else None


def pass_(now=None) -> None:
    """The hard-close branch and every observing pass. Writes each due phase once. Never raises."""
    try:
        _pass(now)
    except Exception as exc:                                    # noqa: BLE001
        _warn_once("pass", "record failed (%s: %s) - record only, trading unaffected", type(exc).__name__, exc)


def _pass(now) -> None:
    if _symbol() != SYMBOL:
        return
    from utils.time_utils import ET, now_et
    n = now or now_et()
    if n.tzinfo is None:
        n = _at(n.date(), (n.hour, n.minute, n.second))
    n = n.astimezone(ET)
    d = _target(n)
    if d is None:
        return
    if _STATE["day"] != d.isoformat():
        _STATE["said"] = set()
        _restore(d.isoformat())
    rows = _STATE["rows"]
    if "settle" in rows and ("official" in rows or (rows["settle"].get("official") is not None)):
        return
    t = n.timestamp()
    if "entry" in rows and rows["entry"].get("skip"):
        return
    pending = next(ph for ph in PHASES if ph not in rows)
    if t < _due(d, pending):
        return                                                  # nothing due: no store read this pass
    c = _conn()
    try:
        _phases(c, d, t, rows)
    finally:
        c.close()


def _phases(c, d: date, t: float, rows: Dict[str, dict]) -> None:
    if "entry" not in rows:
        body = _entry(c, d, t, force=t >= _due(d, "entry") + DEFER_S)
        if body is None:
            return
        _write(d, "entry", body, t)
        if body.get("skip"):
            return
    entry = rows["entry"]
    if "mark1555" not in rows:
        if t < _due(d, "mark1555"):
            return
        body = _mark(c, d, t, t >= _due(d, "mark1555") + DEFER_S, entry)
        if body is None:
            return
        _write(d, "mark1555", body, t)
    if "settle" not in rows:
        if t < _due(d, "settle"):
            return
        body = _settle(c, d, t, t >= _due(d, "settle") + DEFER_S, entry, rows.get("mark1555"))
        if body is None:
            return
        _write(d, "settle", body, t)
        if body.get("official") is not None:
            return
    if "official" not in rows:
        body = _official_row(c, d, entry)
        if body is not None:
            _write(d, "official", body, t)
