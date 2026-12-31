#!/usr/bin/env python3
"""
tests/check_sofi_data_only.py  v5.2
v5.2  2026-12-30  OTV5 r246 (FADE.3) — D1 / D2 / D7 RE-POINTED (WA section 38.4): the new lane key `fade` (default off) is in
      every box's values and start line (" · fade=off park=off runaway=off · " on SOFI); deploy/box_flags/SPX gains
      `fade = paper_only` (its sha256 pinned 274e499b9a7467f3; values fade = paper_only); every other file and assertion
      unchanged. D9: SCHEMA keys are exactly (fade, park, runaway).
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT; the operator 2026-12-30: PARK live on SPX and QQQ) — D7 / D8 RE-POINTED (WA
      section 38.4): deploy/box_flags/QQQ and SPX drop `park = paper_only` (their r245 sha256 pinned: QQQ 5814bc2eb636ce0e,
      SPX 1e54ff5c90b09da5; both load park = on, runaway = on); the six equity files stay byte-identical to r209 and
      paper_only. D8: on a LIVE box QQQ and SPX route Runaway LIVE and PARK LIVE; SPX keeps its counts (1 / 1). SOFI
      (D1-D6) unchanged.
v5.0  2026-12-21  OTV5 r210 (BOXF.10) — new. SOFI IS A DATA-ONLY BOX: NO ENTRIES IN ANY MODE, PAPER INCLUDED; IT STILL
      WAKES AND RECORDS. The operator, 2026-12-21: "Consider culling SOFI. We added it to test order fills on a cheap
      stock. Not to actually day trade it." and "I agree" to the plan: SOFI stops trading entirely (no Runaway, no PARK,
      paper included), keeps its tag, wakes for data and hosts the nightly chain snapshot (dtp r614 CHAIN.1); its
      history stays. The mechanism is the existing box flag lanes (utils/box_flags SCHEMA park / runaway): deploy/
      box_flags/SOFI reads `park = off` and `runaway = off`. No new key, no config / env / configure.sh knob.

  D1  THE FILE: deploy/box_flags/SOFI loads status ok, nothing refused, values {park: off, runaway: off}, no counts,
      differs names both, and it quotes the 2026-12-21 ruling
  D2  NOTHING IS ASKED, IN ANY MODE (a fresh interpreter, OT_INSTRUMENT=SOFI, the real file, OT_RUNAWAY unset / active /
      1 / on / log): every ENTRY plan in strategy/plan_state.TABLE (all but the condition-management rows, which open
      nothing) reads DORMANT; order_router routes PARK and Runaway DORMANT on a paper box AND a live box; walled_setups
      on a live box lists neither; the [flags] start line reads " · park=off runaway=off · "
  D3  THE REAL DISPATCH DOORS ASK NOTHING: with the admission table forced open and SOFI's flags frozen, the real
      main._safe_strategy never runs Runaway's or PARK's generate, and the real main._attempt_park returns before its
      one-per-session read (paper box and live box); with QQQ's real flags the same calls run both generates and reach
      PARK's one-per-session read (the harness reaches the plans)
  D4  AN ORDER IS REFUSED ANYWAY: the real main._execute_entry_signal with SOFI's flags sends a PARK and a Runaway
      signal to NO engine (the box's or the paper wall's), on a paper box and on a live box, and says "[route] ...
      DORMANT"; QQQ's flags send them (the harness reaches the engines)
  D5  THE ARMED MATRIX NEVER STAGES AN ORDER: the real main._stage_runaway_armed with a priced matrix in
      runaway_plan.ARMED and SOFI's flags reads admission "the lane is DORMANT on this box" on a paper and a live box,
      and the REAL ArmedMatrix.hold_reason (what the fire reads) holds a fully priced row on it: nothing can post
  D6  SOFI STILL RECORDS: the data path (data/candle_feed.py, data/gex_data.py, warehouse/*.py, deploy/data_capture.sh,
      tools/capture_guard.py) never reads utils/box_flags or strategy/plan_state; on SOFI the candle feed still
      subscribes the QQQ pair tape; main._announce_box_flags / _announce_plan_states run on SOFI without raising and
      the [plans] line names PARK and Runaway dormant (the bot starts and runs; nothing in this tree reads a box flag
      to decide whether the bot or its capture runs - the wake is dtp's tag, unchanged)
  D7  THE OTHER EIGHT ARE UNCHANGED: AMZN CVX GOOGL NFLX QQQ SPX TSLA UNH's files are byte-identical to r209 (sha256
      pinned) and load park = paper_only, runaway = on, PARK and Runaway ACTIVE; only SPX holds counts (1 / 1)
  D8  QQQ AND SPX CASH SETTINGS UNTOUCHED: on a LIVE box QQQ and SPX route Runaway LIVE (cash) and PARK PAPER (the
      wall), SPX counts {park_contracts: 1, runaway_contracts: 1}, QQQ none
  D9  A BOX FLAG, NOT A KNOB: SCHEMA keys are exactly (fade (r246), park, runaway); no config.py / configure.sh / module env read
      names a data-only switch; SOFI is the only box file with a lane at off
Born red on r209 (ba47238): SOFI reads park = paper_only, runaway on (D1-D5 fail).
NOT RUN (exit 2), never FAIL, when the imports cannot load (e.g. a bare python3).
Run:  python3 tests/check_sofi_data_only.py
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_sofi_data_only_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ.setdefault(_k, os.path.join(_TD, _f))
for _d in ("sj", "cf"):
    os.makedirs(os.path.join(_TD, _d), exist_ok=True)
os.environ.pop("OT_RUNAWAY", None)
os.environ.pop("OT_PARK", None)

RN = "RunawayContinuation"
RULING = "Not to actually day trade it."
OTHERS = ("AMZN", "CVX", "GOOGL", "NFLX", "QQQ", "SPX", "TSLA", "UNH")
R209_SHA = {                                                    # sha256[:16] of each file at r209 ba47238
    "AMZN": "baa155da6bf68e00",
    "CVX": "ca94317bd48eeeaa",
    "GOOGL": "bdf34699dfdd5f89",
    "NFLX": "55c30834ec1b1de9",
    "QQQ": "5814bc2eb636ce0e",      # r245 (was 908c76559688e664 at r209): park = paper_only dropped (LIVE)
    "SPX": "274e499b9a7467f3",      # r246: + fade = paper_only (r245 1e54ff5c90b09da5: park = paper_only dropped, LIVE;
                                    # r209 982ce1fa2f482763)
    "TSLA": "a0e6824d1324075a",
    "UNH": "f8c425bd1d43b1ba",
}
CONDITION_ROWS = ("CondorManagement", "CreditRoll")             # manage an open condor; no entry of their own
DATA_PATH = ("data/candle_feed.py", "data/gex_data.py", "deploy/data_capture.sh", "tools/capture_guard.py")
FAILED = []


def check(name, ok, detail=""):
    print(f"  {name:<4} {'PASS' if ok else 'FAIL'}  {'' if ok else detail}")
    if not ok:
        FAILED.append(name)


def guard(name, fn):
    try:
        ok, detail = fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        ok, detail = False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-900:]}"
    check(name, ok, detail)


CHILD = r"""
import json, os, sys
sys.path.insert(0, os.getcwd())
out = {"err": ""}
try:
    from utils import box_flags as BF
    from strategy import plan_state as PS
    from execution import order_router as RT
    f = BF.effective()
    out["source"] = f.source
    out["values"] = dict(f.values)
    out["states"] = {n: PS.state(n) for n in PS.TABLE}
    out["routes"] = {n: [RT.route(n, True), RT.route(n, False)] for n in ("PARK", "RunawayContinuation")}
    out["walled_live"] = list(RT.walled_setups(False))
    out["start_line"] = BF.start_line(f, "c")
    try:
        from data import candle_feed as CF
        out["pair"] = CF._park_pair_symbol()
    except Exception as exc:
        out["pair"] = "IMPORT %s" % type(exc).__name__
except Exception as exc:
    out["err"] = "%s: %s" % (type(exc).__name__, exc)
print("CHILD " + json.dumps(out))
"""


def child(sym, runaway_env=None):
    td = tempfile.mkdtemp(prefix="child_", dir=_TD)
    env = {k: v for k, v in os.environ.items() if k not in ("OT_PARK", "OT_RUNAWAY", "OT_INSTRUMENT")}
    env["OT_INSTRUMENT"] = sym
    if runaway_env is not None:
        env["OT_RUNAWAY"] = runaway_env
    for k, f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
                 ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
                 ("OT_PLAN_STATES_FILE", "plan_states.json"), ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"),
                 ("OT_WAREHOUSE_STATE", "ws")):
        env[k] = os.path.join(td, f)
    r = subprocess.run([sys.executable, "-c", CHILD], cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
    for ln in r.stdout.splitlines():
        if ln.startswith("CHILD "):
            return json.loads(ln[6:])
    return {"err": f"no CHILD line rc={r.returncode} {r.stderr[-400:]}"}


class _Spy:
    paper_trading = True

    def __init__(self):
        self.seen = []

    def enter(self, signal=None, sizing=None, **kw):
        self.seen.append(getattr(signal, "strategy_name", "?"))
        return None


class _Macro:
    butterfly_half_size = False


class _State:
    def __init__(self, paper):
        self.paper_trading = paper


class _Cap(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.msgs = []

    def emit(self, r):
        self.msgs.append(r.getMessage())


def main():
    try:
        from utils import box_flags as BF
        from execution import order_router as RT
        from strategy import plan_state as PS
    except Exception as exc:                                    # noqa: BLE001
        print(f"NOT RUN — imports failed: {type(exc).__name__}: {exc}")
        return 2
    print("check_sofi_data_only")

    def freeze(flags):
        BF.reset()
        BF._EFFECTIVE["flags"] = flags

    sofi, qqq, spx = BF.load("SOFI"), BF.load("QQQ"), BF.load("SPX")

    # ── D1 the file ─────────────────────────────────────────────────────────
    def d1():
        txt = open(BF.path_for("SOFI"), encoding="utf-8").read()
        ok = (sofi.status == "ok" and not sofi.problems and sofi.values == {"park": "off", "runaway": "off", "fade": "off"}
              and not sofi.counts and set(sofi.differs) == {"park(off, default on)", "runaway(off, default on)"}
              and RULING in txt and "2026-12-21" in txt)
        return ok, f"{sofi.status} {sofi.values} {sofi.counts} {sofi.problems} {sofi.differs}"
    guard("D1", d1)

    # ── D2 nothing asked, any mode ──────────────────────────────────────────
    def d2():
        bad = {}
        entry = [n for n in PS.TABLE if n not in CONDITION_ROWS]
        for ev in (None, "active", "1", "on", "log"):
            o = child("SOFI", ev)
            if o.get("err"):
                bad[str(ev)] = o["err"]
                continue
            st = {n: o["states"].get(n) for n in entry}
            ok = (o["source"] == os.path.relpath(BF.path_for("SOFI"), ROOT) and all(v == "dormant" for v in st.values())
                  and o["routes"] == {"PARK": ["DORMANT", "DORMANT"], RN: ["DORMANT", "DORMANT"]}
                  and "PARK" not in o["walled_live"] and RN not in o["walled_live"]
                  and " · fade=off park=off runaway=off · " in o["start_line"])
            if not ok:
                bad[str(ev)] = {"states": st, "routes": o["routes"], "walled": o["walled_live"], "line": o["start_line"]}
        return (not bad and "PARK" in entry and RN in entry), f"{bad} entry={entry}"
    guard("D2", d2)

    import main as MN

    # ── D3 the real dispatch asks nothing ───────────────────────────────────
    def ask(flags, paper):
        """The two REAL doors every entry plan is asked through, admission forced open: main._safe_strategy (Runaway's
        and PARK's generate) and main._attempt_park (PARK's door, which returns first on a dormant PARK). -> the names
        whose generate ran + the doors _attempt_park reached."""
        ran, reached = [], []
        o = (MN._admission_allows, MN._one_per_session_used, MN._execute_entry_signal)
        MN._admission_allows = lambda *a, **k: True
        MN._one_per_session_used = lambda name, *a, **k: reached.append(name) or True   # spent: stop there
        MN._execute_entry_signal = lambda *a, **k: ran.append("ENTRY")
        freeze(flags)
        err = ""
        try:
            for n in (RN, "PARK"):
                MN._safe_strategy(n, lambda n=n: ran.append(n), {"price": 100.0, "macro": {}})
            MN._attempt_park({"price": 100.0, "macro": {}}, None, _State(paper), chain=None)
        except Exception as e:                                  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
        finally:
            MN._admission_allows, MN._one_per_session_used, MN._execute_entry_signal = o
            BF.reset()
        return ran, reached, err

    def d3():
        res = {("SOFI", p): ask(sofi, p) for p in (True, False)}
        res[("QQQ", True)] = ask(qqq, True)
        sofi_ok = all(r == ([], [], "") for (s, _), r in res.items() if s == "SOFI")
        return (sofi_ok and res[("QQQ", True)] == ([RN, "PARK"], ["PARK"], "")), f"{res}"
    guard("D3", d3)

    # ── D4 an order is refused anyway ───────────────────────────────────────
    def drive(name, flags, paper):
        from strategy.base_strategy import OptionsSignal
        sig = OptionsSignal(strategy_name=name, setup_type="fixture", direction="long", option_side="call",
                            underlying_entry=100.0, underlying_stop=0.0, strike=100.0, entry_premium=1.50)
        spy, wall, cap = _Spy(), _Spy(), _Cap()
        MN.logger.addHandler(cap)
        saved = (MN.get_entry_engine, MN._paper_wall.entry_engine, MN._hand_booked_to_manager)
        MN.get_entry_engine = lambda *a, **k: spy
        MN._paper_wall.entry_engine = lambda *a, **k: wall
        MN._hand_booked_to_manager = lambda *a, **k: None
        freeze(flags)
        try:
            MN._execute_entry_signal(sig, {"price": 100.0, "macro": _Macro()}, None, _State(paper), None,
                                     additive=True)
        finally:
            MN.get_entry_engine, MN._paper_wall.entry_engine, MN._hand_booked_to_manager = saved
            MN.logger.removeHandler(cap)
            BF.reset()
        return spy.seen + wall.seen, [m for m in cap.msgs if "[route]" in m and "DORMANT" in m]

    def d4():
        res = {(n, p): drive(n, sofi, p) for n in ("PARK", RN) for p in (True, False)}
        ok = all(not seen and len(lines) == 1 for seen, lines in res.values())
        ctrl = {n: drive(n, qqq, True)[0] for n in ("PARK", RN)}
        return (ok and ctrl == {"PARK": ["PARK"], RN: [RN]}), f"sofi={res} qqq={ctrl}"
    guard("D4", d4)

    # ── D5 the armed matrix never stages an order ───────────────────────────
    def d5():
        from strategy import runaway_plan as RP

        class _Row:
            def __init__(self):
                from strategy.base_strategy import OptionsSignal
                self.signal = OptionsSignal(strategy_name=RN, setup_type="fixture", direction="long",
                                            option_side="call", underlying_entry=100.0, underlying_stop=0.0,
                                            strike=100.0, entry_premium=1.50)
                self.S, self.size_ok, self.contracts, self.why, self.sizing = 100.0, False, 0, "", None
                self.fire, self.contract, self.limit, self.floors_ok, self.r_ok = True, "SOFI  261218C00100000", 1.5, True, True

        class _M:
            staged, admit_ok, admit_why, commit2_ok, commit2_why = False, None, "", None, ""
            S0, direction, poster = 100.0, "long", None

            def __init__(self):
                self.rows = [_Row(), _Row()]

            def hold_reason(self, r):
                return RP.ArmedMatrix.hold_reason(self, r)        # the REAL rule the fire reads
        sized = []
        o = (MN._size_rows, RP.ARMED.get(RN))
        MN._size_rows = lambda *a, **k: sized.append(1)
        m = _M()
        RP.ARMED[RN] = m
        freeze(sofi)
        res = {}
        try:
            for paper in (True, False):
                m.staged, m.admit_ok, m.admit_why = False, None, ""
                MN._stage_runaway_armed({"price": 100.0, "macro": {}}, None, _State(paper), None)
                res[paper] = (m.admit_ok, m.admit_why, m.hold_reason(m.rows[0]))
        finally:
            MN._size_rows = o[0]
            if o[1] is None:
                RP.ARMED.pop(RN, None)
            else:
                RP.ARMED[RN] = o[1]
            BF.reset()
        ok = all(v == (False, "the lane is DORMANT on this box", "admission: the lane is DORMANT on this box")
                 for v in res.values())
        return ok, f"{res} sized={len(sized)} (the stager sizes for the record; the admission holds every post)"
    guard("D5", d5)

    # ── D6 SOFI still records ───────────────────────────────────────────────
    def d6():
        rx = re.compile(r"box_flags|plan_state")
        files = list(DATA_PATH) + sorted("warehouse/" + f for f in os.listdir(os.path.join(ROOT, "warehouse"))
                                         if f.endswith(".py"))
        hits = [f for f in files if os.path.isfile(os.path.join(ROOT, f))
                and rx.search(open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read())]
        o = child("SOFI")
        cap = _Cap()
        MN.logger.addHandler(cap)
        freeze(sofi)
        err = ""
        try:
            MN._announce_box_flags()
            MN._announce_plan_states()
        except BaseException as e:                              # noqa: BLE001 - a SystemExit is a fail
            err = f"{type(e).__name__}: {e}"
        finally:
            MN.logger.removeHandler(cap)
            BF.reset()
        plans = [m for m in cap.msgs if m.startswith("[plans]")]
        pl = plans[0] if plans else ""
        ok = (not hits and o.get("pair") == "QQQ" and not err and pl
              and re.search(r"PARK[^,;]*dormant", pl, re.I) and re.search(r"Runaway\w*[^,;]*dormant", pl, re.I))
        return bool(ok), f"hits={hits} pair={o.get('pair')} err={err} plans={pl[:300]}"
    guard("D6", d6)

    # ── D7 the other eight unchanged ────────────────────────────────────────
    def d7():
        bad = {}
        for s in OTHERS:
            p = BF.path_for(s)
            sha = hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
            f = BF.load(s)
            want_counts = {"park_contracts": 1, "runaway_contracts": 1} if s == "SPX" else {}
            o = child(s)
            ok = (sha == R209_SHA[s] and f.status == "ok" and not f.problems
                  and f.values == {"park": "on" if s in ("QQQ", "SPX") else "paper_only", "runaway": "on",
                                   "fade": "paper_only" if s == "SPX" else "off"}
                  and dict(f.counts) == want_counts
                  and not o.get("err") and o["states"].get("PARK") == "active" and o["states"].get(RN) == "active")
            if not ok:
                bad[s] = (sha, f.values, dict(f.counts), o.get("err") or {k: o["states"].get(k) for k in ("PARK", RN)})
        return not bad, f"{bad}"
    guard("D7", d7)

    # ── D8 QQQ and SPX cash settings untouched ──────────────────────────────
    def d8():
        got = {}
        for s, f in (("QQQ", qqq), ("SPX", spx)):
            got[s] = (RT.route(RN, False, f.values.get("runaway")), RT.route("PARK", False, f.values.get("park")),
                      dict(f.counts))
        ok = got == {"QQQ": ("LIVE", "LIVE", {}),                                  # r245: PARK live on QQQ
                     "SPX": ("LIVE", "LIVE", {"park_contracts": 1, "runaway_contracts": 1})}  # r245: and on SPX
        return ok, f"{got}"
    guard("D8", d8)

    # ── D9 a box flag, not a knob ───────────────────────────────────────────
    def d9():
        hits = []
        for rel in ("config.py", "configure.sh", "docs/ENV.md"):
            t = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read().lower()
            for w in ("data_only", "data-only", "dataonly", "ot_sofi"):
                if w in t:
                    hits.append(f"{rel}: {w}")
        envrx = re.compile(r"(environ|getenv)[^\n]*(data_only|DATA_ONLY)")
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__", "venv", ".venv", "tests")]
            for f in fn:
                if f.endswith((".py", ".sh")):
                    pp = os.path.join(dp, f)
                    if envrx.search(open(pp, encoding="utf-8", errors="replace").read()):
                        hits.append(os.path.relpath(pp, ROOT) + " (env read)")
        offs = sorted(s for s in BF.files() if BF.load(s).values.get("runaway") == "off")
        return (not hits and sorted(BF.SCHEMA) == ["fade", "park", "runaway"] and offs == ["SOFI"]), \
            f"hits={hits} schema={sorted(BF.SCHEMA)} runaway-off={offs}"
    guard("D9", d9)

    import shutil
    shutil.rmtree(_TD, ignore_errors=True)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — SOFI is a data-only box: no PARK or Runaway entry is asked, routed, staged or sent on a paper or a "
          "live box; it still starts and records; the other eight and QQQ / SPX's cash lanes are unchanged (D1-D9)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
