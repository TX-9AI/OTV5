"""
execution/runaway_structure.py  v5.0
v5.0  2026-12-11  OTV5 r190 (STRUCTURE.1; REC-20261211-6 + REC-20261211-7) — NEW. THE RUNAWAY INVALIDATES ON STRUCTURE,
      NOT ON A CENTS-WIDE BAND. The operator, 12-11: "It must invalidate on structure. Getting shaken out on normal price
      action is ridiculous" (SOFI 12-11: put 12.60 at 09:41:18, runaway_thesis_dead on a 1m close of 12.63 at 09:43:04,
      -$297, then new lows 12.53; CVX 12-10 thesis_dead on a 1.7c cross; GOOGL 12-11 hard_stop_21% 12 s after entry).
      Then, from his 5m + 1m SOFI charts: "structure is judged on the 5-MINUTE frame, not 1m" (09:55 retest wicked
      ~12.68, 1m closed ~12.66, the 5m bars closed 12.64 / 12.60 and price fell to 12.53).
      Pure functions on the box's own 1m frame, recomputed from the frame each pass (no state, restart-safe):
      - THE LINE. 5m bars aligned to 09:30 built from the CLOSED 1m bars. ICT 3-candle FVG in the trade's direction
        (RUNAWAY_FVG_SHAKEOUT_20261211 PREREG s2, T=5, g=0): long c1.high < c3.low (far edge c1.high), short
        c1.low > c3.high (far edge c1.low); c3 ends at/after the break bar (the LAST 1m bar from 09:35 known at entry
        that opened inside the ORB and closed at/beyond the edge, default 09:35). At entry: the nearest such gap known
        at entry (bar end + 2 s <= entry) and unfilled at entry (no known 1m bar after c3 reached its far edge),
        nearest = near edge capped at the underlying entry closest to it (ties: the later). No gap at entry: the broken
        ORB edge; the FIRST 5m gap completing after entry then becomes the line when its far edge is at least as tight
        (beyond the sealed cell; the rules of RUNAWAY_STRUCTURE_TAPES_20261211 PREREG s2, which CONTROL scores). A 5m
        close is judged against the line in force before that bar's own updates (they apply from the next bar).
      - THE WINNER SIDE (REC-20261211-7 and CONTROL amendments 3-4), tightening only, gated together by
        RATCHET_ENABLED and chosen by WINNER_MODE ("profit_lock" | "swing5" | "both"): (a) a new 5m gap completing
        after entry whose far edge is tighter moves the line there; (b) swing5 (TAPES AMENDMENTS A2): active from the
        first 5m bar ending at/after the entry minute past the entry-time session extreme (1m bars known at entry);
        then at each 5m close the most recent CONFIRMED 5m pivot (short: a bar whose high >= both neighbours' highs,
        confirmed at the next bar's close; long mirrored) replaces the swing line when tighter; the tighter of it and
        the line governs; (c) the PROFIT LOCK on the live mark (exit_engine): armed at
        +PROFIT_LOCK_ARM over the entry fill, floor = entry + PROFIT_LOCK_KEEP x (peak - entry). The 5m-close
        break-even lock (RATCHET_BE_W) is RECORDED ONLY (GOOGL 12-11: it would have exited near 1.05 on a 1.45 put
        that had marked 1.87).
      - THE EXIT: a COMPLETED 5m bar (ending at/after the entry minute) CLOSING beyond the line (long close < line,
        short close > line). Wicks and 1m closes never exit.
      - THE FLOOR: -35% of the entry premium (FLOOR_PCT) replaces the -20% hard stop.
      - RECORD ONLY (exit_engine._rw_cf): the frozen R2_T1_g0.0 rule (1m close past the CE of the nearest 1m gap at
        entry), the base walk, the FVG-ratchet / BE-lock / swing5 walks, the profit lock when not acting, the old
        thesis_dead / backstop and the old -20% stop, the -35%-only control: when each WOULD have exited.
      Module constants only, no config / env / configure.sh / schema change.
"""
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional, Tuple

STRUCT_TF_MIN = 5            # the structure frame (operator 12-11 amendment)
FVG_MIN_GAP_W = 0.0          # g: any gap > 0 qualifies (PREREG s2, g = 0)
FLOOR_PCT = 0.35             # bs35: the premium floor replacing the -20% hard stop
OLD_STOP_PCT = 0.20          # the retired Runaway hard stop, recorded only
RATCHET_ENABLED = True       # gates the winner side together: the 5m FVG ratchet, swing5 and the profit lock
WINNER_MODE = "profit_lock"  # "profit_lock" | "swing5" | "both" (operator 12-11: profit_lock; swing5 records only)
PROFIT_LOCK_ARM = 0.25       # the profit lock arms once the mark has been >= +25% over the entry fill
PROFIT_LOCK_KEEP = 0.50      # ...and keeps entry + 50% of (peak mark - entry)
RATCHET_BE_W = 0.5           # the 5m-close break-even lock (RECORDED ONLY, amendment 3): 0.5 ORB widths past entry
CTRL_TF_MIN = 1              # the frozen R2_T1 rule, recorded only
STORE_LAG_S = 2.0            # a bar is known at entry when its end + this <= the entry time (PREREG s2)
OPEN_MIN, CLOSE_MIN, BREAK_FROM_MIN = 570, 960, 575   # 09:30, 16:00, 09:35 as minutes of the ET day

Bars = Dict[int, Tuple[float, float, float, float]]


def _et():
    from utils.time_utils import ET
    return ET


def _epoch(v) -> Optional[float]:
    from utils.time_utils import _epoch_s
    return _epoch_s(v)


def day_midnight(t_epoch: float) -> float:
    """Epoch of 00:00 ET of the ET day holding t_epoch."""
    ET = _et()
    d = datetime.fromtimestamp(float(t_epoch), ET)
    return ET.localize(datetime(d.year, d.month, d.day)).timestamp()


def minute_bars(df_1m, midnight: float, now_epoch: float) -> Bars:
    """{minute_of_day: (o, h, l, c)} of the session's 1m bars (09:30-16:00) CLOSED by now (start + 60 <= now)."""
    out: Bars = {}
    if df_1m is None or len(df_1m) == 0:
        return out
    for idx, row in zip(df_1m.index, df_1m[["open", "high", "low", "close"]].itertuples(index=False)):
        s = _epoch(idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else idx)
        if s is None or s + 60.0 > now_epoch:
            continue
        m = int((s - midnight) // 60)
        if OPEN_MIN <= m < CLOSE_MIN:
            out[m] = (float(row[0]), float(row[1]), float(row[2]), float(row[3]))
    return out


def tbars(B: Bars, T: int) -> List[tuple]:
    """(k, first_min, last_min_present, o, h, l, c, bar_last_min) per T-bar aligned to 09:30 (study fvg.tbars)."""
    acc: Dict[int, list] = {}
    for m in sorted(B):
        if m < OPEN_MIN or m >= CLOSE_MIN:
            continue
        k = (m - OPEN_MIN) // T
        o, h, l, c = B[m]
        if k not in acc:
            acc[k] = [k, m, m, o, h, l, c]
        else:
            x = acc[k]
            x[2] = m; x[4] = max(x[4], h); x[5] = min(x[5], l); x[6] = c
    return [(x[0], x[1], x[2], x[3], x[4], x[5], x[6], OPEN_MIN + (x[0] + 1) * T - 1) for x in
            (acc[k] for k in sorted(acc))]


def break_min(B: Bars, s: int, hi: float, lo: float, known_last: int) -> int:
    """PREREG s2 break bar (study fvg.break_min): the LAST 1m bar from 09:35 known at entry that opened inside the ORB
    and closed at/beyond the edge on the trade's side; none -> 09:35."""
    b = None
    for m in sorted(B):
        if m < BREAK_FROM_MIN or m > known_last:
            continue
        o, h, l, c = B[m]
        if not (lo <= o <= hi):
            continue
        if (s > 0 and c >= hi and l <= hi) or (s < 0 and c <= lo and h >= lo):
            b = m
    return b if b is not None else BREAK_FROM_MIN


def _gap(c1, c3, s) -> Optional[Tuple[float, float]]:
    """(near, far) of an in-direction 3-candle gap, else None."""
    if s > 0 and c1[4] < c3[5]:
        return c3[5], c1[4]
    if s < 0 and c1[5] > c3[4]:
        return c3[4], c1[5]
    return None


def fvgs(B: Bars, T: int, s: int, W: float, b: int, last_complete: int, filled_through: Optional[int]) -> List[dict]:
    """In-direction FVGs on T whose c3 is complete by minute last_complete and ends at/after the break bar b. With
    filled_through, a gap is dropped when a 1m bar after c3 up to that minute reached its far edge (unfilled at entry)."""
    bars = [x for x in tbars(B, T) if x[7] <= last_complete]
    out = []
    for i in range(2, len(bars)):
        c1, c3 = bars[i - 2], bars[i]
        if c3[0] - c1[0] != 2 or c3[7] < b:
            continue
        g = _gap(c1, c3, s)
        if g is None:
            continue
        near, far = g
        if filled_through is not None:
            hit = False
            for m in range(c3[7] + 1, filled_through + 1):
                x = B.get(m)
                if x and ((s > 0 and x[2] <= far) or (s < 0 and x[1] >= far)):
                    hit = True
                    break
            if hit:
                continue
        size = abs(near - far) / W if W > 0 else 0.0
        if not (size > 0 if FVG_MIN_GAP_W == 0 else size >= FVG_MIN_GAP_W - 1e-12):
            continue
        out.append(dict(T=T, c3_end=c3[7], near=near, far=far, ce=(near + far) / 2.0, size=size))
    return out


def nearest(fs: List[dict], s: int, E: float) -> Optional[dict]:
    """PREREG s2: the gap whose near edge, capped at E, is closest to E (ties: the later)."""
    if not fs:
        return None

    def dist(f):
        return abs(E - (min(f["near"], E) if s > 0 else max(f["near"], E)))
    return min(fs, key=lambda f: (dist(f), -f["c3_end"]))


def _tighter(a: float, b: float, s: int) -> bool:
    """True when line a is tighter (closer to price on the trade's side) than line b."""
    return a > b if s > 0 else a < b


def px(x: float) -> str:
    """A price to the cent, or to the tenth of a cent when it has one (12.653, not 12.65)."""
    t = f"{float(x):.3f}"
    return t[:-1] if t.endswith("0") else t


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def walk(B: Bars, s: int, hi: float, lo: float, E: float, known_last: int, m_entry: int,
         fvg_ratchet: bool = False, be: bool = False, swing: bool = False) -> dict:
    """The structure line through the trade, bar by completed 5m bar, and the first 5m close beyond it (the rules of
    RUNAWAY_STRUCTURE_TAPES_20261211 PREREG s2 + AMENDMENTS A2, which CONTROL scores). A bar's CLOSE is judged against
    the line in force BEFORE that bar's own updates; updates apply from the next bar. Every move tightens only.
    fvg_ratchet: every 5m FVG completing after entry moves the line to its far edge if tighter (without it only the
    FIRST one counts, and only when there was none at entry). be: the 5m-close break-even lock (RECORDED ONLY).
    swing: the swing5 trail. -> {line, source, gap, moves [(min, old, new, why)], exit (bar_last_min, close, line,
    source) or None, ...}; source "fvg5" | "orb5" | "ratchet_fvg5" | "ratchet_be" | "swing5"."""
    W = hi - lo
    T = STRUCT_TF_MIN
    b = break_min(B, s, hi, lo, known_last)
    F0 = nearest(fvgs(B, T, s, W, b, known_last, known_last), s, E)
    if F0 is not None:
        line, source, gap = F0["far"], "fvg5", F0
    else:
        line, source, gap = (hi if s > 0 else lo), "orb5", None
    moves: List[tuple] = []
    any_gap = F0 is not None
    be_armed = False
    be_level = E + s * RATCHET_BE_W * W
    known = [B[m] for m in B if OPEN_MIN <= m <= known_last]
    ext0 = (max(x[1] for x in known) if s > 0 else min(x[2] for x in known)) if known else E
    sw_active = False
    swing_line = None
    last_closed = max(B) if B else -1
    res = dict(line=line, source=source, gap=gap, moves=moves, exit=None, be_armed=False, break_min=b,
               be_level=be_level, line0=line, source0=source, gap0=gap, swing=None)
    bars = [x for x in tbars(B, T) if x[7] <= last_closed]

    def eff():
        if swing_line is not None and _tighter(swing_line, line, s):
            return swing_line, "swing5"
        return line, source

    for i, bt in enumerate(bars):
        if bt[7] <= known_last:
            continue
        # the completed 5m close, against the line in force before this bar's updates
        if bt[7] >= m_entry:
            ln, src = eff()
            c = bt[6]
            if (s > 0 and c < ln) or (s < 0 and c > ln):
                res["exit"] = (bt[7], c, ln, src)
                break
        # a 5m gap completing with this bar (c3 = this bar), after entry
        if i >= 2 and bars[i][0] - bars[i - 2][0] == 2 and bt[7] >= b:
            g = _gap(bars[i - 2], bt, s)
            if g is not None and abs(g[0] - g[1]) > 0:
                near, far = g
                newgap = dict(T=T, c3_end=bt[7], near=near, far=far, ce=(near + far) / 2.0)
                if not any_gap:
                    any_gap = True
                    if not _tighter(line, far, s):           # tighter (or equal): the gap is the structure now
                        moves.append((bt[7], line, far, "first 5m FVG after entry"))
                        line, source, gap = far, "fvg5", newgap
                elif fvg_ratchet and _tighter(far, line, s):
                    moves.append((bt[7], line, far, f"ratchet: new 5m FVG {px(min(near, far))}-{px(max(near, far))}"))
                    line, source, gap = far, "ratchet_fvg5", newgap
        # the break-even lock (recorded variant): the first 1m bar after the entry minute trading BE_W x W past E
        if be and not be_armed:
            for m in range(max(m_entry + 1, bt[1]), bt[7] + 1):
                x = B.get(m)
                if x is not None and ((s > 0 and x[1] >= be_level) or (s < 0 and x[2] <= be_level)):
                    be_armed = True
                    if _tighter(E, line, s):
                        moves.append((bt[7], line, E, f"break-even lock ({px(x[1] if s > 0 else x[2])} traded past "
                                                      f"{px(be_level)})"))
                        line, source = E, "ratchet_be"
                    break
        # swing5: active from the first 5m bar (ending at/after the entry minute) past the entry-time extreme; then
        # the most recent CONFIRMED 5m pivot (bar j: high >= both neighbours' highs for a short, low <= both lows for
        # a long; confirmed at the close of j+1) replaces the swing line when tighter
        if swing:
            if not sw_active and bt[7] >= m_entry and ((s > 0 and bt[4] > ext0) or (s < 0 and bt[5] < ext0)):
                sw_active = True
            if sw_active:
                for j in range(i - 1, 0, -1):
                    p0, p1, p2 = bars[j - 1], bars[j], bars[j + 1]
                    if p1[0] - p0[0] != 1 or p2[0] - p1[0] != 1:
                        continue
                    if (s < 0 and p1[4] >= p0[4] and p1[4] >= p2[4]) or (s > 0 and p1[5] <= p0[5] and p1[5] <= p2[5]):
                        cand = p1[4] if s < 0 else p1[5]
                        if swing_line is None or _tighter(cand, swing_line, s):
                            moves.append((bt[7], swing_line if swing_line is not None else line, cand,
                                          f"swing5: confirmed 5m swing {'high' if s < 0 else 'low'} "
                                          f"{_hhmm(OPEN_MIN + p1[0] * T)}"))
                            swing_line = cand
                        break
    ln, src = eff()
    res.update(line=ln, source=src, gap=gap, be_armed=be_armed, swing=swing_line, struct_line=line, sw_active=sw_active)
    return res


def ctrl_r2t1(B: Bars, s: int, hi: float, lo: float, E: float, known_last: int, m_entry: int) -> dict:
    """RECORD ONLY — the frozen R2_T1_g0.0 rule: the nearest 1m gap known and unfilled at entry, exit at the first 1m
    close (bar ending at/after the entry minute) beyond its CE. -> {gap or None, exit (min, close) or None}."""
    W = hi - lo
    b = break_min(B, s, hi, lo, known_last)
    F = nearest(fvgs(B, CTRL_TF_MIN, s, W, b, known_last, known_last), s, E)
    out = {"gap": F, "exit": None}
    if F is None:
        return out
    for bt in tbars(B, CTRL_TF_MIN):
        if bt[7] < m_entry:
            continue
        if (s > 0 and bt[6] < F["ce"]) or (s < 0 and bt[6] > F["ce"]):
            out["exit"] = (bt[7], bt[6])
            break
    return out


def bar_end_epoch(midnight: float, bar_last_min: int) -> float:
    return midnight + (bar_last_min + 1) * 60.0


def entry_minutes(midnight: float, te: float) -> Tuple[int, int]:
    """(known_last, m_entry): the last 1m minute known at entry (end + 2 s <= te) and the entry's own minute."""
    m_entry = int((te - midnight) // 60)
    known_last = int((te - STORE_LAG_S - midnight) // 60) - 1
    return known_last, m_entry


def winner_active() -> Tuple[bool, bool]:
    """(swing5 acts, profit lock acts) under RATCHET_ENABLED and WINNER_MODE."""
    if not RATCHET_ENABLED:
        return False, False
    return WINNER_MODE in ("swing5", "both"), WINNER_MODE in ("profit_lock", "both")


def read(df_1m, record: dict, now_epoch: float, te: float) -> Optional[dict]:
    """Everything the engine needs this pass, from the frame: the acting walk, the base walk (no ratchet) and the
    recorded variants (FVG ratchet only, BE lock, swing5), plus the R2_T1 control. None when unreadable."""
    try:
        hi = float(record.get("orb_range_high") or 0.0)
        lo = float(record.get("orb_range_low") or 0.0)
        E = float(record.get("underlying_entry") or 0.0)
        if hi <= 0 or lo <= 0 or hi <= lo or E <= 0 or te <= 0:
            return None
        s = 1 if str(record.get("direction") or "") == "long" else -1
        mid = day_midnight(te)
        B = minute_bars(df_1m, mid, now_epoch)
        if not B:
            return None
        known_last, m_entry = entry_minutes(mid, te)
        a = (B, s, hi, lo, E, known_last, m_entry)
        sw_on, _pl_on = winner_active()
        return dict(s=s, hi=hi, lo=lo, E=E, mid=mid, B=B, known_last=known_last, m_entry=m_entry,
                    act=walk(*a, fvg_ratchet=RATCHET_ENABLED, swing=sw_on),
                    base=walk(*a),
                    fvg_ratchet=walk(*a, fvg_ratchet=True),
                    be_lock=walk(*a, fvg_ratchet=True, be=True),
                    swing5=walk(*a, fvg_ratchet=True, swing=True),
                    r2t1=ctrl_r2t1(*a), last_min=max(B))
    except Exception:                                            # noqa: BLE001
        return None


def profit_lock(entry: float, peak: float) -> Optional[float]:
    """The premium profit lock: armed once the peak mark is >= entry x (1 + PROFIT_LOCK_ARM); the floor is
    entry + PROFIT_LOCK_KEEP x (peak - entry) (rises with the peak, never falls). None when not armed."""
    if entry <= 0 or peak < entry * (1.0 + PROFIT_LOCK_ARM) - 1e-12:
        return None
    return round(entry + PROFIT_LOCK_KEEP * (peak - entry), 4)


def exit_label(ex: tuple) -> str:
    """The exit reason for a walk's exit tuple (bar_last_min, close, line, source)."""
    m, c, line, src = ex
    end = _hhmm(m + 1)
    if src == "swing5":
        return f"runaway_structure_swing5: 5m close {px(c)} through the 5m swing {px(line)} (5m bar ending {end})"
    if src.startswith("ratchet_"):
        which = src[len("ratchet_"):]
        return f"runaway_structure_ratchet: {which} 5m close {px(c)} through {px(line)} (5m bar ending {end})"
    if src == "orb5":
        return f"runaway_structure_orb5: 5m close {px(c)} through the ORB edge {px(line)} (5m bar ending {end})"
    return f"runaway_structure_fvg5: 5m close {px(c)} through the 5m FVG far edge {px(line)} (5m bar ending {end})"


def floor_premium(entry_premium: float) -> float:
    return round(float(entry_premium) * (1.0 - FLOOR_PCT), 4)
