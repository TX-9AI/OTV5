#!/usr/bin/env python3
"""
tests/check_hyg15_record.py  v5.0
v5.0  2026-12-29  OTV5 r243 (HYG.15 #2a + #4; the 12-28 triage, operator yes 2026-12-28; record only) — NEW. THE TWO DEAD
      VOL FIELDS ARE PUBLISHED, THE FORK READS ARE THE FRAMES THE ENGINE BUILDS, AND THE FIXED HYG.15 TAGS LEAVE THE OPEN
      SCAN. fire_snapshot / strategy_note iv_slope and expected_move_straddle were empty on every row (0 of 86 since 11-30);
      Runaway's anchor_fork15 and fork_state["15m"] read a 15m fork derived/forks never builds (FRAMES = 1h, 1d).

Pure functions and source reads; no network, no store.
  Y1  chain_vol_inputs: the ATM straddle's mids at the strike nearest spot with a two-sided call AND put (a one-sided
      nearer strike is skipped), and iv_slope = analysis.second_order.iv_slope over the OTM smile (puts <= spot, calls
      >= spot, iv > 0); no chain / no spot -> (None, None, None); never raises on junk
  Y2  _apply_vol_ports on a ctx holding the chain: expected_move_straddle == call mid + put mid and iv_slope == Y1's
      slope; with no chain both stay None (absent, never 0)
  Y3  THE RECORDERS SEE THEM: derived/notes NoteWriter._common(ctx) after Y2 carries both non-null
  Y4  THE FORK READS: _publish_recorder_keys' fork_state carries exactly derived.forks.FRAMES (1h, 1d; no 15m key) from
      anchors.fork_dir; strategy/runaway_plan stamps anchor_fork1h from fork_dir("1h"); no fork_dir("15m") remains in
      strategy/ or main.py while "15m" is not in FRAMES
  Y5  THE OPEN SCAN: tools/open_scan KNOWN holds none of the fixed tags (noise floor, trend vote STARVED 1d, [schema]
      record key, fork:1d, snapshot-empty iv_slope / expected_move_straddle / gap_class / fork); NO VENUE RULE is
      labelled TICK.4; character / character_held_s stay WATCH labelled "BANDS_SET off"
  Y6  RECORD ONLY: no strategy / execution / risk module reads ctx iv_slope, expected_move_straddle or fork_state; the
      anchor stamp writes verdict None; no config / env / configure.sh key
Red on r242 (its build commit): Y1 Y2 Y3 Y4 Y5 (no chain_vol_inputs; summarise without the mids; fork_state 15m / 1h; anchor_fork15;
the stale KNOWN tags). Y6 holds by construction.
Run:  python3 tests/check_hyg15_record.py
"""
import os
import re
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import main as M                                            # noqa: E402
    from analysis.second_order import iv_slope as IVS          # noqa: E402
    from derived import forks as FK                             # noqa: E402
    from derived.notes import NoteWriter                        # noqa: E402
    from data.options_chain import OptionsChain, OptionContract  # noqa: E402
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - imports unavailable: {type(exc).__name__}: {exc}")
    sys.exit(2)
HAVE = hasattr(M, "chain_vol_inputs")


def oc(t, k, bid, ask, iv):
    return OptionContract(symbol=f"QQQ  261229{t}{int(k * 1000):08d}", underlying="QQQ", expiry="2026-12-29",
                          option_type=t, strike=k, bid=bid, ask=ask, mark=(bid + ask) / 2, iv=iv)


def chain():
    """spot 676.30: 676 has a call but a ONE-SIDED put (bid 0) -> skipped; 677 is the nearest two-sided pair. The ITM
    call 668 and ITM put 682 are outside the OTM smile (they would move its ends)."""
    calls = [oc("C", 668.0, 8.30, 8.50, 0.30), oc("C", 674.0, 3.10, 3.20, 0.20), oc("C", 676.0, 1.60, 1.70, 0.19), oc("C", 677.0, 1.10, 1.20, 0.18),
             oc("C", 680.0, 0.30, 0.34, 0.17)]
    puts = [oc("P", 670.0, 0.40, 0.44, 0.26), oc("P", 674.0, 0.90, 1.00, 0.23), oc("P", 676.0, 0.0, 1.40, 0.22),
            oc("P", 677.0, 1.70, 1.80, 0.21), oc("P", 682.0, 5.70, 5.90, 0.15)]
    return OptionsChain(underlying="QQQ", expiry="2026-12-29", spot_price=676.30, calls=calls, puts=puts)


def main():
    print("check_hyg15_record")
    if not HAVE:
        check("Y1 (r243 chain_vol_inputs not present)", False, "r242")
    else:
        got = M.chain_vol_inputs(chain(), 676.30)
        want_slope = IVS([(670.0, 0.26), (674.0, 0.23), (676.0, 0.22), (677.0, 0.18), (680.0, 0.17)])
        junk = [M.chain_vol_inputs(None, 676.3), M.chain_vol_inputs(OptionsChain(), 0), M.chain_vol_inputs("junk", 1.0)]
        check("Y1 chain_vol_inputs: mids at 677 (676's put one-sided) = (1.15, 1.75); iv_slope = second_order.iv_slope "
              "over the OTM smile; None chain / spot / junk -> (None, None, None)",
              got[0] is not None and abs(got[0] - 1.15) < 1e-9 and abs(got[1] - 1.75) < 1e-9
              and got[2] is not None and abs(got[2] - want_slope) < 1e-12
              and all(j == (None, None, None) for j in junk[:2]) and junk[2] == (None, None, None),
              f"got {got} want slope {want_slope} junk {junk}")
    ctx = {"price": 676.30, "atm_iv": 0.20, "chain": chain(), "df_5m": None,
           "iv_slope": None, "expected_move_straddle": None}
    M._apply_vol_ports(ctx)
    ctx0 = {"price": 676.30, "atm_iv": 0.20, "chain": None, "df_5m": None,
            "iv_slope": None, "expected_move_straddle": None}
    M._apply_vol_ports(ctx0)
    check("Y2 _apply_vol_ports: expected_move_straddle 2.90 (1.15 + 1.75) and iv_slope published from the chain; no "
          "chain -> both None",
          ctx.get("expected_move_straddle") is not None and abs(ctx["expected_move_straddle"] - 2.90) < 1e-9
          and ctx.get("iv_slope") is not None and ctx0.get("expected_move_straddle") is None
          and ctx0.get("iv_slope") is None, f"{ctx.get('expected_move_straddle')} {ctx.get('iv_slope')} / {ctx0}")
    com = NoteWriter._common(ctx)
    check("Y3 THE RECORDERS SEE THEM: NoteWriter._common carries iv_slope and expected_move_straddle non-null",
          com.get("iv_slope") is not None and com.get("expected_move_straddle") is not None,
          f"{com.get('iv_slope')} {com.get('expected_move_straddle')}")
    from derived import anchors as AN
    real = AN.fork_dir
    asked = []
    AN.fork_dir = lambda tf: (asked.append(tf), {"1h": "bullish", "1d": "bearish"}.get(tf))[1]
    try:
        c4 = {"price": 676.3}
        M._publish_recorder_keys(c4)
    finally:
        AN.fork_dir = real
    fs = c4.get("fork_state") or {}
    srcs = open(os.path.join(ROOT, "main.py")).read()
    for dp, _d, fs_ in os.walk(os.path.join(ROOT, "strategy")):
        for f in fs_:
            if f.endswith(".py"):
                srcs += open(os.path.join(dp, f)).read()
    rp = open(os.path.join(ROOT, "strategy", "runaway_plan.py")).read()
    check("Y4 THE FORK READS: fork_state keys == FRAMES (1h, 1d) + reject_reason, no 15m; Runaway stamps fork1h from "
          "fork_dir(\"1h\"); no fork_dir(\"15m\") in strategy/ or main.py while 15m is not a FRAME",
          tuple(FK.FRAMES) == ("1h", "1d") and set(fs) == {"1h", "1d", "reject_reason"} and fs.get("1h") == "bullish"
          and fs.get("1d") == "bearish" and "15m" not in asked and 'fork1h=_A.fork_dir("1h")' in rp
          and 'fork_dir("15m")' not in srcs, f"fork_state {fs} asked {asked}")
    import open_scan as OS
    stale = ("warn:__main__: [size] noise floor UNMEASURABLE", "warn:analysis.trend_engine: trend vote STARVED 1d",
             "warn:database.trade_logger: [schema] record key", "fork:1d", "snapshot-empty:iv_slope",
             "snapshot-empty:expected_move_straddle", "snapshot-empty:gap_class", "snapshot-empty:fork")
    check("Y5 THE OPEN SCAN: no fixed HYG.15 tag in KNOWN; NO VENUE RULE -> TICK.4; character WATCH 'BANDS_SET off'",
          not [k for k in stale if k in OS.KNOWN] and OS._known("snapshot-empty:gap_class") == ""
          and OS._known("fork:1d:never-built") == "" and OS._known("snapshot-empty:fork") == ""
          and OS.KNOWN.get("warn:execution.tick_size: [tick] NO VENUE RULE") == "TICK.4"
          and "BANDS_SET off" in OS._known("snapshot-empty:character_held_s"), f"{OS.KNOWN}")
    bad = []
    for top in ("strategy", "execution", "risk"):
        for dp, _d, fs_ in os.walk(os.path.join(ROOT, top)):
            for f in fs_:
                if f.endswith(".py"):
                    t = open(os.path.join(dp, f)).read()
                    if re.search(r"ctx(\.get\(|\[)\s*[\"'](iv_slope|expected_move_straddle|fork_state)[\"']", t):
                        bad.append(f)
    cfg = open(os.path.join(ROOT, "config.py")).read()
    check("Y6 RECORD ONLY: no strategy / execution / risk module reads ctx iv_slope / expected_move_straddle / "
          "fork_state; no config key", not bad and not re.search(r"IV_SLOPE|STRADDLE_|FORK_FRAMES", cfg), f"{bad}")
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — the vol fields are published, the fork reads are real frames, the fixed tags are gone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
