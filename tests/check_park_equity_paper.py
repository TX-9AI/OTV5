#!/usr/bin/env python3
"""
tests/check_park_equity_paper.py  v5.4
v5.4  2026-12-30  OTV5 r246 (FADE.3) — RE-POINTED: the [flags] start line's values part now names the new lane key `fade`
      first (sorted): " · fade=off park=paper_only runaway=on · " on the equities, " · fade=off park=on runaway=on · " on
      QQQ and " · fade=paper_only park=on runaway=on · " on SPX. Every other assertion unchanged.
v5.3  2026-12-30  OTV5 r245 (PARK.11 CONT) — RE-POINTED (WA section 38.4): PARK IS LIVE ON SPX AND QQQ (the operator,
      2026-12-30: "make it live on SPX ... then make live on SPX cash allowed"; relayed: "QQQ PARK goes LIVE"):
      deploy/box_flags/SPX and QQQ carry no `park` line (the default, on). The six equities stay park = paper_only and
      SOFI park = off, exactly as before. E1: the six equities read paper_only (differs names it), QQQ / SPX exist, load
      ok and read park = on with no park(...) in differs, SOFI off. E2: the equities as before; QQQ / SPX in their own
      interpreter read PARK ACTIVE, route LIVE on a live box (not walled, not in walled_setups), PAPER on a paper box,
      Service words "trade", the [flags] line " · park=on runaway=on · ", a paper row still closes PAPER; SOFI DORMANT.
      E3: is_index / PARK_INDEXES unchanged and the equity tape refill's _park_pair_symbol is QQQ on the equities and
      "" on QQQ / SPX (as before); the CONT partner feed (_park_partner_symbol, NEW r245) is QQQ on the equities, SPX on
      QQQ and QQQ on SPX. E4: no EQUITY box can send a live PARK order (the six PAPER, SOFI DORMANT) and QQQ / SPX route
      LIVE. E5: the equities quote the 2026-12-13 ruling, QQQ and SPX the 2026-12-30 decision, SOFI 2026-12-21.
v5.2  2026-12-21  OTV5 r210 (BOXF.10) — RE-POINTED, NOTHING DROPPED: SOFI IS A DATA-ONLY BOX (the operator, 2026-12-21:
      "Consider culling SOFI. We added it to test order fills on a cheap stock. Not to actually day trade it." / "I
      agree"): deploy/box_flags/SOFI reads park = off and runaway = off. E1 / E2 / E5 read the EIGHT trading roster files
      (the six equities AMZN CVX GOOGL NFLX TSLA UNH + QQQ + SPX) exactly as before, and E1 also reads SOFI at park = off,
      nothing refused; E2's child also runs on SOFI and must read PARK and Runaway DORMANT, both routes DORMANT; E3 runs on
      all nine (SOFI keeps the QQQ pair tape - data); E4 over the nine: never LIVE, the eight PAPER, SOFI DORMANT; E5:
      SOFI quotes the 2026-12-21 ruling. SOFI's own gate is tests/check_sofi_data_only.py.
v5.1  2026-12-17  OTV5 r207 (BOXF.9) — E2 RE-POINTED, NOTHING DROPPED: the [flags] start line's values part now names every
      lane key, park and r207's `runaway` (default on, no file sets it), so E2 reads " · park=paper_only runaway=on · ".
v5.0  2026-12-13  OTV5 r195 (BOXF.7) — new. PARK RUNS ON ALL NINE ROSTER BOXES, ON PAPER ONLY, WHATEVER THE BOX'S ACCOUNT
      MODE. The operator, 2026-12-13: "PARK stays on paper until we see it start winning trades again. I want the setup
      turned back on for our non-index symbols"; then "All boxes run the PARK setup, paper only until the edge is
      reconfirmed. It will likely stay index-only, but since we're on paper there's no reason to stop collecting data."
      deploy/box_flags/AMZN, CVX, GOOGL, NFLX, SOFI, TSLA and UNH carry `park = paper_only` (was r156 BOXF.3's
      `park = off`), QQQ carries it (was r165's default on, the cash PARK), SPX keeps it (r172). paper_only is r161
      LANE.1's lane: on a paper box it is `park = on` byte for byte; on a live box PARK books on the paper wall
      (execution/paper_wall: zero broker calls, outside the cash cap) - tests/check_park_paper_wall.py W1-W12 prove the
      wall itself for any box at paper_only. This check proves the nine REAL files put each box in that lane.

  E1  THE REAL FILES: each of the nine roster files (AMZN CVX GOOGL NFLX QQQ SOFI SPX TSLA UNH) exists, loads status ok,
      nothing refused, park = paper_only, and differs names park(paper_only, default on) - a missing file would read
      the default (on), which routes PARK LIVE on a live box
  E2  EACH BOX, IN ITS OWN FRESH INTERPRETER (OT_INSTRUMENT = the symbol, the real file as its flags): PARK is ACTIVE
      (asked), order_router routes an opening PARK order PAPER on a LIVE box (walled; walled_setups lists PARK) and PAPER
      on a paper box (not walled), never LIVE; the Service words read "paper_only (walled on a live box)", the [flags]
      start line reads " · park=paper_only runaway=on · " (v5.1), and a closing order of a paper row (paper_trade 1) on a live box is
      PAPER; Runaway stays ACTIVE
  E3  THE GATES STAY: on the seven equities park_plan.is_index is False (the r72 commitment gate and the QQQ pair
      agreement are asked) and the candle feed subscribes the QQQ pair tape; on QQQ and SPX is_index is True and no
      pair is subscribed; config.PARK_INDEXES is still (SPX, QQQ)
  E4  NO ROSTER BOX CAN SEND A LIVE PARK ORDER: order_router.route("PARK", live box, flag) over the nine real flag
      values is never LIVE
  E5  EACH FILE QUOTES A 2026-12-13 RULING (the box flag README's rule for a file change): the seven equities the
      first order, QQQ the second (SPX keeps its r172 ruling)
Born red on r194 (e651c06): the seven files read park = off and QQQ reads on, so E1, E2, E4 and E5 fail.
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3).
Run:  python3 tests/check_park_equity_paper.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NON_INDEX = ("AMZN", "CVX", "GOOGL", "NFLX", "TSLA", "UNH")     # r210: SOFI is data-only (DATA_ONLY)
INDEXES = ("QQQ", "SPX")
ROSTER = tuple(sorted(NON_INDEX + INDEXES))                       # r210: the eight TRADING roster boxes
DATA_ONLY = ("SOFI",)                                             # r210 (BOXF.10): park = off, runaway = off
NINE = tuple(sorted(ROSTER + DATA_ONLY))
RULING_SOFI = "Not to actually day trade it."
RULING_ALL = "All boxes run the PARK setup, paper only until the edge is reconfirmed"
RULING_LIVE = {"SPX": "make it live on SPX", "QQQ": "QQQ PARK goes LIVE"}     # r245 (2026-12-30)
RULING = "PARK stays on paper until we see it start winning trades again. I want the setup turned back on for our non-index symbols"
FAILED = []

CHILD = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
import config
from utils import box_flags as BF
from strategy import plan_state as PS
from execution import order_router as RT
from strategy import park_plan as PP
out = {"err": ""}
try:
    f = BF.effective()
    out["source"] = f.source
    out["park"] = f.value("park")
    out["state"] = PS.state("PARK")
    out["runaway"] = PS.state("RunawayContinuation")
    out["route_live"] = RT.route("PARK", False)
    out["route_paper"] = RT.route("PARK", True)
    out["walled_live"] = RT.walled("PARK", False)
    out["walled_paper"] = RT.walled("PARK", True)
    out["walled_setups"] = list(RT.walled_setups(False))
    out["describe"] = RT.describe("PARK", False)
    out["close_live_paper_row"] = RT.route_close({"paper_trade": 1}, False)
    out["start_line"] = BF.start_line(f, "c")
    out["is_index"] = PP.is_index(config.INSTRUMENT)
    out["indexes"] = list(config.PARK_INDEXES)
    try:
        from data import candle_feed as CF0
        out["partner"] = CF0._park_partner_symbol()
    except Exception as exc:
        out["partner"] = "IMPORT %s" % type(exc).__name__
    try:
        from data import candle_feed as CF
        out["pair"] = CF._park_pair_symbol()
    except Exception as exc:
        out["pair"] = "IMPORT %s" % type(exc).__name__
except Exception as exc:
    out["err"] = "%s: %s" % (type(exc).__name__, exc)
print("CHILD " + json.dumps(out))
"""


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def child(sym):
    td = tempfile.mkdtemp(prefix="check_park_equity_paper_")
    env = {k: v for k, v in os.environ.items() if k not in ("OT_PARK", "OT_RUNAWAY", "OT_INSTRUMENT")}
    env["OT_INSTRUMENT"] = sym
    for k, f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
                 ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
                 ("OT_PLAN_STATES_FILE", "plan_states.json"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"),
                 ("OT_WAREHOUSE_STATE", "ws")):
        env[k] = os.path.join(td, f)
    r = subprocess.run([sys.executable, "-c", CHILD], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    for ln in r.stdout.splitlines():
        if ln.startswith("CHILD "):
            return json.loads(ln[6:]), r
    return None, r


def main():
    try:
        from utils import box_flags as BF
        from execution import order_router as RT
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    print("check_park_equity_paper")

    # ── E1 the real files ───────────────────────────────────────────────────
    bad = {}
    for s in NON_INDEX:
        f = BF.load(s)
        if not (os.path.isfile(BF.path_for(s)) and f.status == "ok" and not f.problems and f.values.get("park") == "paper_only"
                and "park(paper_only, default on)" in f.differs):
            bad[s] = (f.status, f.values, f.problems, f.differs)
    for s in INDEXES:                                           # r245: LIVE - no park line, the default on
        f = BF.load(s)
        if not (os.path.isfile(BF.path_for(s)) and f.status == "ok" and not f.problems and f.values.get("park") == "on"
                and not any(str(d).startswith("park(") for d in f.differs)):
            bad[s] = (f.status, f.values, f.problems, f.differs)
    for s in DATA_ONLY:                                         # r210: SOFI reads park = off (data-only)
        f = BF.load(s)
        if not (os.path.isfile(BF.path_for(s)) and f.status == "ok" and not f.problems and f.values.get("park") == "off"
                and "park(off, default on)" in f.differs):
            bad[s] = (f.status, f.values, f.problems, f.differs)
    check("E1 the eight trading roster box files exist, status ok, nothing refused: the six equities read park = "
          "paper_only, QQQ and SPX (r245) park = on with no park line; SOFI (data-only, r210) reads park = off",
          not bad, f"{bad}")

    # ── E2 / E3 each box in its own interpreter ─────────────────────────────
    e2, e3 = {}, {}
    for s in NINE:
        o, r = child(s)
        if o is None or o.get("err"):
            e2[s] = e3[s] = f"child failed: {o and o.get('err')} rc={r.returncode} {r.stderr[-400:]}"
            continue
        ok2 = (o["park"] == "paper_only" and o["source"] == os.path.relpath(BF.path_for(s), ROOT)
               and o["state"] == "active"
               and o["route_live"] == "PAPER" and o["walled_live"] is True and "PARK" in o["walled_setups"]
               and o["route_paper"] == "PAPER" and o["walled_paper"] is False
               and o["describe"] == "paper_only (walled on a live box)"
               and " · fade=off park=paper_only runaway=on · " in o["start_line"] and o["close_live_paper_row"] == "PAPER"
               and o["runaway"] == "active")
        if s in INDEXES:                                        # r245: LIVE on its own account, never walled
            ok2 = (o["park"] == "on" and o["source"] == os.path.relpath(BF.path_for(s), ROOT)
                   and o["state"] == "active"
                   and o["route_live"] == "LIVE" and o["walled_live"] is False and "PARK" not in o["walled_setups"]
                   and o["route_paper"] == "PAPER" and o["walled_paper"] is False
                   and o["describe"] == "trade"
                   and (" · fade=%s park=on runaway=on · " % ("paper_only" if s == "SPX" else "off")) in o["start_line"] and o["close_live_paper_row"] == "PAPER"
                   and o["runaway"] == "active")
        if s in DATA_ONLY:                                      # r210: data-only - nothing asked, nothing routed
            ok2 = (o["park"] == "off" and o["source"] == os.path.relpath(BF.path_for(s), ROOT)
                   and o["state"] == "dormant" and o["runaway"] == "dormant"
                   and o["route_live"] == "DORMANT" and o["route_paper"] == "DORMANT"
                   and " · fade=off park=off runaway=off · " in o["start_line"])
        if not ok2:
            e2[s] = {k: o.get(k) for k in ("park", "source", "state", "route_live", "walled_live", "route_paper",
                                           "walled_paper", "describe", "start_line", "close_live_paper_row",
                                           "runaway")}
        idx = s in INDEXES
        ok3 = (o["is_index"] is idx and o["indexes"] == ["SPX", "QQQ"]
               and o["pair"] == ("" if idx else "QQQ")
               and o["partner"] == {"QQQ": "SPX", "SPX": "QQQ"}.get(s, "QQQ"))   # r245: the CONT partner feed
        if not ok3:
            e3[s] = {k: o.get(k) for k in ("is_index", "indexes", "pair", "partner")}
    check("E2 on each box (its own interpreter, the real file): on the six equities PARK ACTIVE, an opening PARK order "
          "routes PAPER on a LIVE box (walled) and PAPER on a paper box, 'paper_only (walled on a live box)', "
          "park=paper_only; on QQQ / SPX (r245) PARK ACTIVE, LIVE on a live box (not walled), 'trade', park=on; a paper "
          "row closes PAPER on a live box; Runaway ACTIVE; on SOFI (r210) PARK and Runaway DORMANT", not e2, f"{e2}")
    check("E3 the feeds: the equity refill's QQQ pair on the six equities and none on QQQ / SPX, is_index / "
          "PARK_INDEXES (SPX, QQQ) unchanged; the CONT partner (r245) QQQ on the equities, SPX on QQQ, QQQ on SPX",
          not e3, f"{e3}")

    # ── E4 never LIVE ───────────────────────────────────────────────────────
    live = {s: RT.route("PARK", False, BF.load(s).values.get("park")) for s in NINE}
    check("E4 no equity box can send a live PARK order: route(PARK, live box) over the real flags is PAPER on the six "
          "equities, DORMANT on SOFI, and LIVE only on QQQ and SPX (r245)",
          all(live[s] == RT.PAPER for s in NON_INDEX) and all(live[s] == RT.LIVE for s in INDEXES)
          and all(live[s] == RT.DORMANT for s in DATA_ONLY), f"{live}")

    # ── E5 the ruling quoted ────────────────────────────────────────────────
    miss = []
    for s in NON_INDEX:
        try:
            txt = open(BF.path_for(s), encoding="utf-8").read()
        except OSError:
            txt = ""
        if RULING not in txt or "2026-12-13" not in txt:
            miss.append(s)
    for s in INDEXES:                                           # r245: the 2026-12-30 decision
        try:
            txt = open(BF.path_for(s), encoding="utf-8").read()
        except OSError:
            txt = ""
        if RULING_LIVE[s] not in txt or "2026-12-30" not in txt:
            miss.append(s)
    for s in DATA_ONLY:                                         # r210: SOFI quotes the 2026-12-21 ruling
        try:
            txt = open(BF.path_for(s), encoding="utf-8").read()
        except OSError:
            txt = ""
        if RULING_SOFI not in txt or "2026-12-21" not in txt:
            miss.append(s)
    check("E5 the six equity files quote the operator's 2026-12-13 ruling, QQQ and SPX the 2026-12-30 decision (r245); "
          "SOFI its 2026-12-21 ruling",
          not miss, f"missing: {miss}")

    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — PARK is asked on the eight trading roster boxes: PAPER on the six equities on any box (the wall on a "
          "live one), LIVE on QQQ and SPX (r245); SOFI (data-only, r210) asks nothing and routes DORMANT; the partner "
          "feeds follow CONT (E1-E5)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
