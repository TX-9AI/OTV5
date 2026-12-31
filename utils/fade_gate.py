"""
utils/fade_gate.py  v5.0
v5.0  2026-12-30  OTV5 r246 (FADE.3; the L-143f forward test, FORWARD_PREREG.md frozen 2026-12-30 in
      ~/reviews/studies/FADE_GATE_L143_20261230/forward, definitions = that study's features.py / AMENDMENT_A0 / A0b) — new.
      RECORD ONLY: THE DAILY FADE RECORD FIELDS THE PREREG NAMES, with its names, written on every FADE plan row
      (strategy/fade_plan: one plan_check per numeric field, the dict / text fields in check notes), on the
      "[fade] DECISION" log line (gate={json}) and in the settled trade's notes ("| gate {json}"); the outcome block at the
      settlement ("| settle_rec {json}", the PAPER SETTLED line's settle={json}). NOTHING READS THEM TO DECIDE.

      CAUSAL: every pre-entry field reads 1m bars STARTING at or before 15:44 ET, quotes at or before 15:45:00 (09:35:00 for
      the morning straddle), daily bars of EARLIER sessions only. tests/check_fade_paper.py P10 proves wild later data
      changes nothing.

      THE FIELDS (record(); the prereg's list; a value that cannot be computed is null and named in "na"):
        trade      day, prior_day, prior_close, spx1544, d, side, K_long, K_short, long_bid, long_ask, short_bid, short_ask,
                   quote_ts_long, quote_ts_short, debit, debit_pct (debit / 15), long_dist (d x (K_long - spx1544))
        implied    put_mids_1545 | call_mids_1545 ({strike: mid}, the fade side, K_long - 25 .. K_long + 25, legs <= 300 s),
                   p_impl_digital (risk-neutral P of settling beyond BE from adjacent $5 vertical mids, linear in m, clipped
                   [0, 1], both bracketing verticals within 25 points of BE else null), p_impl_long (the same at K_long),
                   p_impl_debit (debit / 15), atm_strike_1545, strad1545 (ATM call + put mid at 15:45), sigma_15
                   (strad1545 / 0.8), BE (put K_long - debit, call K_long + debit), z_need (d x (spx1544 - BE) / sigma_15)
        morning    spx0934, atm_strike_0935, strad0935 (legs <= 300 s at 09:35:00), em (strad0935, else VIX-scaled:
                   spx0934 x vix0934 / 100 / sqrt(252) x K_VIX_TO_STRADDLE, the study's frozen calibration), em_src
                   ("straddle" | "vix_scaled"), vix0934
        gap (A0)   open_0930, open_0931, or15_hi, or15_lo, prior_day_high, prior_day_low (the prior session's SPX 1d bar),
                   atr14 (14 true ranges of the 15 prior SPX 1d bars), gap_pts (|open - prior close|), gap_em, gap_or,
                   gap_prange, gap_go, gap_fill, GAP_ATR (d x gap / atr14)
        snap (A0b) snap_pts, snap_sig (snap_pts / (em / 0.8)), snap_sig15 (snap_pts / sigma_15), gapo_sig
        move       EM_RATIO (d x (spx1544 - spx0934) / em), absmove_em, vwap (SPX tp weighted by QQQ 1m volume, 09:30..15:44,
                   >= 300 bars), vwap_sd, VWAP_SIG, PB_O (5m %B(20,2) at the 15:40 bar, oriented), bbw, RSI_O (r221 F3_RSI),
                   CLV (r221 F1_CLV)
        vol        rv (1m log returns 09:35..15:44, x sqrt(390 x 252)), iv_em (em / spx0934 / 0.8 x sqrt(252)), rv_iv,
                   coil_ratio (r221 F8 w_late / w_early), lasthr_range_frac (14:45..15:44 range / 09:30..15:44 range)
        volume     qqq_vol_0930_1544, qqq_vol_1500_1544, VOLDAY, VOLLATE (vs the prior-20 full-tape sessions' same windows,
                   >= 5 sessions), vol_ndays; spy_vol_0930_1544, spy_vol_1500_1544, spy_VOLDAY, spy_VOLLATE (the SPX box
                   holds no SPY 1m bars today: null, named in na)
        gex        gex_ratio, gex_age_s (r221 F4_GEX / F4_age_s, the record's own reading)
        outcome    (outcome(): at the settlement) settle (SPX 15:59 1m close, the prereg's proxy), payoff, pnl, ev_usd
                   (100 x pnl - 3.56), win, z_real (-d x (settle - spx1544) / sigma_15), mid1555 (the spread's 15:55 mid),
                   trade_settle_px / trade_settle_src (what the paper trade itself booked)
        books      schema_version, computed_at_utc, source ({block: table}), na ({field: reason})
      Never raises.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timezone
from typing import Dict, Optional

SCHEMA_VERSION = "l143f_v1"
SYMBOL = "SPX"
VOL_SYMBOL = "QQQ"
SPY_SYMBOL = "SPY"
STALE_S = 300.0
K_VIX_TO_STRADDLE = 0.40654334926786984   # L-143 features.json k_vix_to_straddle (median of 80 straddle / VIX sigma), frozen
FEES_USD = 3.56
MIDS_BAND = 25

TRADE = ("day", "prior_day", "prior_close", "spx1544", "d", "side", "K_long", "K_short", "long_bid", "long_ask",
         "short_bid", "short_ask", "quote_ts_long", "quote_ts_short", "debit", "debit_pct", "long_dist")
IMPLIED = ("p_impl_digital", "p_impl_long", "p_impl_debit", "atm_strike_1545", "strad1545", "sigma_15", "BE", "z_need")
MORNING = ("spx0934", "atm_strike_0935", "strad0935", "em", "vix0934")
GAP = ("open_0930", "open_0931", "or15_hi", "or15_lo", "prior_day_high", "prior_day_low", "atr14", "gap_pts", "gap_em",
       "gap_or", "gap_prange", "gap_go", "gap_fill", "GAP_ATR")
SNAP = ("snap_pts", "snap_sig", "snap_sig15", "gapo_sig")
MOVE = ("EM_RATIO", "absmove_em", "vwap", "vwap_sd", "VWAP_SIG", "PB_O", "bbw", "RSI_O", "CLV")
VOL = ("rv", "iv_em", "rv_iv", "coil_ratio", "lasthr_range_frac")
VOLUME = ("qqq_vol_0930_1544", "qqq_vol_1500_1544", "VOLDAY", "VOLLATE", "vol_ndays", "spy_vol_0930_1544",
          "spy_vol_1500_1544", "spy_VOLDAY", "spy_VOLLATE")
GEX = ("gex_ratio", "gex_age_s")
NUMERIC = tuple(k for k in TRADE + IMPLIED + MORNING + GAP + SNAP + MOVE + VOL + VOLUME + GEX
                if k not in ("day", "prior_day", "side"))
TEXT = ("day", "prior_day", "side", "em_src", "put_mids_1545", "call_mids_1545", "schema_version", "computed_at_utc",
        "source", "na")
FIELDS = NUMERIC + TEXT
OUTCOME = ("settle", "payoff", "pnl", "ev_usd", "win", "z_real", "mid1555", "trade_settle_px", "trade_settle_src")


def _f(v) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _r(v, n=6):
    v = _f(v)
    return None if v is None else round(v, n)


def _ep(d: date, hms) -> float:
    from utils import fade_record as FR
    return FR._ep(d, hms)


def _m1(c, sym: str, lo: float, hi: float) -> Dict[int, tuple]:
    """{t_epoch: (o, h, l, c, v)} of 1m bars STARTING in [lo, hi]."""
    out = {}
    for t, o, h, l, cl, v in c.execute(
            "SELECT ts_epoch_ms, open, high, low, close, volume FROM candles WHERE symbol=? AND interval='1m' AND "
            "ts_epoch_ms >= ? AND ts_epoch_ms <= ? ORDER BY ts_epoch_ms", (sym, int(round(lo * 1000)),
                                                                          int(round(hi * 1000)))):
        if None in (_f(o), _f(h), _f(l), _f(cl)):
            continue
        out[int(round(t / 1000.0))] = (_f(o), _f(h), _f(l), _f(cl), _f(v) or 0.0)
    return out


def _daily(c, before: date) -> Dict[str, tuple]:
    """SPX 1d bars keyed by their UTC date (features.py spx_daily), keys before `before` only, open > 0."""
    out = {}
    lo = int(datetime(before.year, before.month, before.day, tzinfo=timezone.utc).timestamp() * 1000) - 60 * 86400000
    for t, o, h, l, cl in c.execute(
            "SELECT ts_epoch_ms, open, high, low, close FROM candles WHERE symbol=? AND interval='1d' AND ts_epoch_ms >= ? "
            "ORDER BY ts_epoch_ms", (SYMBOL, lo)):
        if not (_f(o) or 0) > 0 or None in (_f(h), _f(l), _f(cl)):
            continue
        k = datetime.fromtimestamp(int(t) / 1000, timezone.utc).date().isoformat()
        if k >= before.isoformat():
            continue
        out[k] = (_f(o), _f(h), _f(l), _f(cl))
    return out


def _atr14(daily) -> Optional[float]:
    ks = sorted(daily)
    if len(ks) < 15:
        return None
    tr = []
    for a, b in zip(ks[-15:-1], ks[-14:]):
        h, l, pc = daily[b][1], daily[b][2], daily[a][3]
        tr.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(tr) / 14


def _mid(c, sym: str, t: float) -> Optional[float]:
    from utils import fade_record as FR
    q = FR.leg_quote(c, sym, t)
    if q is None or q["age_s"] > STALE_S:
        return None
    return (q["bid"] + q["ask"]) / 2.0


def _straddle(c, d: date, spot, t: float):
    from utils import fade_record as FR
    if spot is None:
        return None, None
    k = int(5 * math.floor(spot / 5 + 0.5))
    mc, mp = _mid(c, FR.leg_symbol(d, "C", k), t), _mid(c, FR.leg_symbol(d, "P", k), t)
    return k, (mc + mp if mc is not None and mp is not None else None)


def digital(mids: Dict[int, float], side: str, at: float) -> Optional[float]:
    """The prereg's P_impl_digital at `at` from the fade-side mids on the $5 grid: puts D(m) = (P(k) - P(k-5)) / 5 =
    P(S_T < m) at m = k - 2.5; calls D(m) = (C(k) - C(k+5)) / 5 = P(S_T > m) at m = k + 2.5; linear in m between the two
    bracketing points (each within MIDS_BAND of `at`), clipped [0, 1]; None without both."""
    if at is None:
        return None
    pts = []
    for k in sorted(mids):
        j = k - 5 if side == "P" else k + 5
        if j in mids:
            m = k - 2.5 if side == "P" else k + 2.5
            pts.append((m, (mids[k] - mids[j]) / 5.0))
    pts.sort()
    lo = [p for p in pts if p[0] <= at and at - p[0] <= MIDS_BAND]
    hi = [p for p in pts if p[0] >= at and p[0] - at <= MIDS_BAND]
    if not lo or not hi:
        return None
    (m0, d0), (m1, d1) = lo[-1], hi[0]
    v = d0 if m1 == m0 else d0 + (d1 - d0) * (at - m0) / (m1 - m0)
    return min(1.0, max(0.0, v))


def record(c, d: date, entry: dict, variant: str = "A") -> Dict:
    """The prereg's pre-entry record for session d from the record's entry row (fade_record._entry). Never raises."""
    from utils import fade_record as FR
    out: Dict = {k: None for k in FIELDS}
    na: Dict[str, str] = {}
    src = {"trade": "quote_series (fade_record._entry)", "implied": "quote_series", "morning": "quote_series + candles",
           "gap": "candles 1m + 1d", "move": "candles 1m (SPX, QQQ volume)", "vol": "candles 1m",
           "volume": "candles 1m QQQ", "gex": "chain_snapshot (fade_record L-121)"}
    out.update(schema_version=SCHEMA_VERSION, computed_at_utc=datetime.now(timezone.utc).isoformat(), source=src, na=na)

    def step(block, fn):
        try:
            fn()
        except Exception as exc:                                # noqa: BLE001
            na[block] = "failed: %s" % type(exc).__name__

    x, pc = _f(entry.get("spx1544")), _f(entry.get("prior_close"))
    out.update(day=d.isoformat(), prior_day=entry.get("prior_session"), prior_close=pc, spx1544=x)
    dd = 1 if (x is not None and pc is not None and x > pc) else -1 if (x is not None and pc is not None) else None
    out["d"] = dd
    side = entry.get("side")
    out["side"] = side
    v = (entry.get("v") or {}).get(variant) or {}
    lq, sq = v.get("long") or {}, v.get("short") or {}
    t45 = _ep(d, FR.ENTRY_AT)

    def trade():
        out.update(K_long=v.get("K"), K_short=v.get("Ks"), long_bid=_f(lq.get("bid")), long_ask=_f(lq.get("ask")),
                   short_bid=_f(sq.get("bid")), short_ask=_f(sq.get("ask")), quote_ts_long=_f(lq.get("ts")),
                   quote_ts_short=_f(sq.get("ts")))
        if v.get("cost") is not None and not v.get("err"):
            out["debit"] = _r(v["cost"])
            out["debit_pct"] = _r(v["cost"] / 15.0)
        else:
            na["debit"] = str(v.get("err") or entry.get("skip") or "no debit")
        if dd is not None and v.get("K") is not None:
            out["long_dist"] = _r(dd * (v["K"] - x))
    step("trade", trade)

    def implied():
        k_atm, strad = _straddle(c, d, x, t45)
        out["atm_strike_1545"], out["strad1545"] = k_atm, _r(strad)
        if strad:
            out["sigma_15"] = _r(strad / 0.8)
        else:
            na["strad1545"] = "no ATM call / put quote <= 300 s at 15:45:00"
        if side in ("P", "C") and v.get("K") is not None:
            mids = {}
            for k in range(int(v["K"]) - MIDS_BAND, int(v["K"]) + MIDS_BAND + 1, 5):
                m = _mid(c, FR.leg_symbol(d, side, k), t45)
                if m is not None:
                    mids[k] = round(m, 4)
            out["put_mids_1545" if side == "P" else "call_mids_1545"] = {str(k): m for k, m in sorted(mids.items())}
            out["p_impl_long"] = _r(digital(mids, side, float(v["K"])))
            if out["debit"] is not None:
                be = v["K"] - out["debit"] if side == "P" else v["K"] + out["debit"]
                out["BE"] = _r(be)
                out["p_impl_debit"] = out["debit_pct"]
                out["p_impl_digital"] = _r(digital(mids, side, be))
                if out["p_impl_digital"] is None:
                    na["p_impl_digital"] = "no bracketing fade-side verticals within 25 points of BE"
                if out["sigma_15"] and dd is not None:
                    out["z_need"] = _r(dd * (x - be) / out["sigma_15"])
    step("implied", implied)

    m1 = {}
    step("bars", lambda: m1.update(_m1(c, SYMBOL, _ep(d, (9, 30, 0)), _ep(d, (15, 44, 0)))))
    em = [None]

    def morning():
        b = m1.get(int(_ep(d, (9, 34, 0))))
        s = b[3] if b else None
        out["spx0934"] = s
        vb = FR._bar(c, "VIX", _ep(d, (9, 34, 0)))
        out["vix0934"] = vb[3] if vb else None
        k, strad = _straddle(c, d, s, _ep(d, (9, 35, 0)))
        out["atm_strike_0935"], out["strad0935"] = k, _r(strad)
        if strad:
            em[0], out["em_src"] = strad, "straddle"
        elif s and out["vix0934"]:
            em[0], out["em_src"] = s * out["vix0934"] / 100 / math.sqrt(252) * K_VIX_TO_STRADDLE, "vix_scaled"
        else:
            na["em"] = "no 09:35 straddle and no VIX 09:34 bar"
        out["em"] = _r(em[0])
    step("morning", morning)

    day_rng = [m1[t] for t in sorted(m1)]

    def gap():
        rng = [m1[t] for t in sorted(m1) if t <= _ep(d, (9, 44, 0))]
        o, o31 = m1.get(int(_ep(d, (9, 30, 0)))), m1.get(int(_ep(d, (9, 31, 0))))
        out["open_0930"], out["open_0931"] = (o[0] if o else None), (o31[0] if o31 else None)
        if rng:
            out["or15_hi"], out["or15_lo"] = max(b[1] for b in rng), min(b[2] for b in rng)
        daily = _daily(c, d)
        pk = sorted(daily)
        if pk:
            out["prior_day_high"], out["prior_day_low"] = daily[pk[-1]][1], daily[pk[-1]][2]
        a = _atr14(daily)
        out["atr14"] = _r(a)
        if a is None:
            na["atr14"] = "fewer than 15 prior SPX 1d bars"
        if not o or pc is None:
            na["gap"] = "no 09:30 bar or prior close"
            return
        gp = o[0] - pc
        ag = abs(gp)
        out["gap_pts"] = _r(ag)
        if a and dd is not None:
            out["GAP_ATR"] = _r(dd * gp / a)
        if em[0]:
            out["gap_em"] = _r(ag / em[0])
        if rng:
            orr = out["or15_hi"] - out["or15_lo"]
            if orr:
                out["gap_or"] = _r(ag / orr)
        if pk:
            pr = daily[pk[-1]][1] - daily[pk[-1]][2]
            if pr > 0:
                out["gap_prange"] = _r(ag / pr)
        if dd is not None:
            out["gap_go"] = 0 if ag < 1 else (1 if (gp > 0) == (dd > 0) else -1)
        if ag < 1:
            fill = 1.0
        elif gp > 0:
            fill = (o[0] - min(b[2] for b in day_rng)) / gp
        else:
            fill = (max(b[1] for b in day_rng) - o[0]) / ag
        out["gap_fill"] = _r(max(0.0, min(1.0, fill)))
    step("gap", gap)

    def snap():
        if x is None or pc is None:
            return
        out["snap_pts"] = _r(abs(x - pc))
        if em[0]:
            sig = em[0] / 0.8
            out["snap_sig"] = _r(abs(x - pc) / sig)
            if out["gap_pts"] is not None:
                out["gapo_sig"] = _r(out["gap_pts"] / sig)
        if out["strad1545"]:
            out["snap_sig15"] = _r(abs(x - pc) / (out["strad1545"] / 0.8))
    step("snap", snap)

    q1 = {}
    step("qqq", lambda: q1.update(_m1(c, VOL_SYMBOL, _ep(d, (9, 30, 0)), _ep(d, (15, 44, 0)))))

    def move():
        if em[0] and out["spx0934"] and dd is not None:
            out["EM_RATIO"] = _r(dd * (x - out["spx0934"]) / em[0])
            out["absmove_em"] = _r(abs(x - pc) / em[0])
            out["iv_em"] = _r(em[0] / out["spx0934"] / 0.8 * math.sqrt(252))
        num = den = 0.0
        pts = []
        for t in sorted(m1):
            b = m1[t]
            w = q1[t][4] if t in q1 else 0.0
            tp = (b[1] + b[2] + b[3]) / 3
            pts.append((tp, w))
            num += tp * w
            den += w
        if den > 0 and len(pts) >= 300:
            vw = num / den
            sd = math.sqrt(sum(w * (tp - vw) ** 2 for tp, w in pts) / den)
            out["vwap"], out["vwap_sd"] = _r(vw), _r(sd)
            if sd > 0 and dd is not None:
                out["VWAP_SIG"] = _r(dd * (x - vw) / sd)
        else:
            na["vwap"] = "no QQQ 1m volume to weight by (or under 300 SPX bars)"
        c5 = []
        t = int(_ep(d, (9, 30, 0)))
        while t <= int(_ep(d, (15, 40, 0))):
            last = m1.get(t + 240)
            if last:
                c5.append(last[3])
            t += 300
        if len(c5) >= 20 and dd is not None:
            w = c5[-20:]
            m = sum(w) / 20
            sd = math.sqrt(sum((z - m) ** 2 for z in w) / 20)
            if sd:
                lo, hi = m - 2 * sd, m + 2 * sd
                pb = (c5[-1] - lo) / (hi - lo)
                out["PB_O"] = _r(pb if dd > 0 else 1 - pb)
                out["bbw"] = _r((hi - lo) / m)
        lf = (entry.get("l121") or {}).get("features") or {}
        out["RSI_O"], out["CLV"] = _r(lf.get("F3_RSI")), _r(lf.get("F1_CLV"))
        p8 = lf.get("F8_parts") or {}
        out["coil_ratio"] = _r(p8["w_late"] / p8["w_early"]) if p8.get("w_early") else None
        out["gex_ratio"], out["gex_age_s"] = _r(lf.get("F4_GEX")), _r(lf.get("F4_age_s"))
        if not lf:
            na["l121"] = "the record's L-121 readings absent"
    step("move", move)

    def vol():
        cl = [m1[t][3] for t in sorted(m1) if t >= _ep(d, (9, 35, 0))]
        if len(cl) > 100:
            r = [math.log(b2 / a2) for a2, b2 in zip(cl, cl[1:])]
            out["rv"] = _r(math.sqrt(sum(z * z for z in r) / len(r) * 390 * 252))
            if out["iv_em"]:
                out["rv_iv"] = _r(out["rv"] / out["iv_em"])
        hr = [m1[t] for t in sorted(m1) if t >= _ep(d, (14, 45, 0))]
        if day_rng and hr:
            rr = max(b[1] for b in day_rng) - min(b[2] for b in day_rng)
            out["lasthr_range_frac"] = _r((max(b[1] for b in hr) - min(b[2] for b in hr)) / rr) if rr else None
    step("vol", vol)

    def volume():
        for sym in (VOL_SYMBOL, SPY_SYMBOL):
            pre = "qqq_" if sym == VOL_SYMBOL else "spy_"
            tag = "" if sym == VOL_SYMBOL else "spy_"
            today = q1 if sym == VOL_SYMBOL else _m1(c, sym, _ep(d, (9, 30, 0)), _ep(d, (15, 44, 0)))
            if not today:
                na[pre + "vol"] = "no %s 1m bars on this box" % sym
                continue
            a1500 = _ep(d, (15, 0, 0))
            vday = sum(b[4] for b in today.values())
            vlate = sum(b[4] for t, b in today.items() if t >= a1500)
            out[pre + "vol_0930_1544"], out[pre + "vol_1500_1544"] = vday, vlate
            hist, p = [], d
            for _ in range(45):
                p = FR._prior_session(p)
                if p is None or len(hist) >= 20:
                    break
                bp = _m1(c, sym, _ep(p, (9, 30, 0)), _ep(p, (15, 59, 0)))
                if len(bp) < 370:
                    continue
                hist.append((sum(b[4] for t, b in bp.items() if t <= _ep(p, (15, 44, 0))),
                             sum(b[4] for t, b in bp.items() if _ep(p, (15, 0, 0)) <= t <= _ep(p, (15, 44, 0)))))
            if sym == VOL_SYMBOL:
                out["vol_ndays"] = len(hist)
            if len(hist) < 5:
                na[tag + "VOLDAY"] = "only %d prior full-tape %s sessions (need 5)" % (len(hist), sym)
                continue
            ad, al = sum(h[0] for h in hist) / len(hist), sum(h[1] for h in hist) / len(hist)
            out[tag + "VOLDAY"] = _r(vday / ad) if ad else None
            out[tag + "VOLLATE"] = _r(vlate / al) if al else None
    step("volume", volume)
    for k in NUMERIC:
        if out.get(k) is None and k not in na:
            if k.startswith("spy_") and "spy_vol" in na:
                na[k] = na["spy_vol"]
            elif k.startswith("gex_"):
                na[k] = "no 0DTE chain snapshot 15:00..15:45 on this box (the record's L-121 F4 read)"
            else:
                na[k] = "not computable from this session's inputs"
    return out


def outcome(rec: Optional[dict], settle_1559, mid1555, trade_px, trade_src) -> Dict:
    """The prereg's outcome block (at the settlement): settle = the 15:59 1m close (the prereg's proxy), payoff, pnl,
    ev_usd, win, z_real, mid1555; and what the paper trade booked (trade_settle_px / _src). Never raises."""
    rec = rec or {}
    out = {k: None for k in OUTCOME}
    try:
        out.update(settle=_f(settle_1559), mid1555=_r(mid1555), trade_settle_px=_f(trade_px), trade_settle_src=trade_src)
        st, k, debit, side = _f(settle_1559), _f(rec.get("K_long")), _f(rec.get("debit")), rec.get("side")
        if None not in (st, k, debit) and side in ("P", "C"):
            from utils import fade_record as FR
            pay = FR.intrinsic(side, k, st)
            pnl = pay - debit
            out.update(payoff=_r(pay, 4), pnl=_r(pnl, 4), ev_usd=_r(100 * pnl - FEES_USD, 2), win=bool(pnl > 0))
            if rec.get("sigma_15") and rec.get("d") is not None and rec.get("spx1544") is not None:
                out["z_real"] = _r(-rec["d"] * (st - rec["spx1544"]) / rec["sigma_15"])
    except Exception as exc:                                    # noqa: BLE001
        out["na"] = "outcome failed: %s" % type(exc).__name__
    return out


def mid_1555(c, d: date, entry: dict, variant: str = "A") -> Optional[float]:
    """The spread's 15:55:00 mid (long mid - short mid, legs <= 300 s), the prereg's secondary."""
    v = (entry.get("v") or {}).get(variant) or {}
    from utils import fade_record as FR
    t = FR._ep(d, FR.MARK_AT)
    a = _mid(c, (v.get("long") or {}).get("sym") or "", t)
    b = _mid(c, (v.get("short") or {}).get("sym") or "", t)
    return None if a is None or b is None else round(a - b, 4)
