#!/usr/bin/env python3
"""
tests/check_box_flag_park_cap.py  v5.3
v5.3  2026-12-30  OTV5 r246 (FADE.3) — RE-POINTED: deploy/box_flags/SPX gains `fade = paper_only`, so P1's values are {park: on,
      runaway: on, fade: paper_only}, its differs may name fade(...), and the start line reads " · fade=paper_only park=on
      runaway=on · ". The count, its parse and every other assertion unchanged.
v5.2  2026-12-30  OTV5 r245 (PARK.11 CONT; the operator 2026-12-30: "make it live on SPX") — RE-POINTED (WA section 38.4):
      deploy/box_flags/SPX has no `park` line (PARK on: LIVE on the live box). P1 pins values {park: on, runaway: on}, no
      park(...) in differs and the start line's "park=on runaway=on"; P2's live drive reaches the BOX's engine (not the
      wall) at 1 contract with the one box-count line. The count, its parse and every other assertion are unchanged.
v5.1  2026-12-17  OTV5 r207 (BOXF.9; REC-20261217-7; the operator 2026-12-17: "SPX will be number of contracts. Make sure the
      cash risk limit doesn't conflict with or override it.") — RE-POINTED TO THE EXACT COUNT, NO ASSERTION DROPPED: the
      key is `park_contracts` (r206's `park_max_contracts` is gone - an unknown key, P6), the order is N whatever the
      sizer says (risk_manager.box_count_sizing; r206's apply_contract_cap is gone). P1 reads counts / count_for / the
      show tool's "counts" and the start line's values part "park=paper_only runaway=on"; P2 still binds 3 -> 1 (pure +
      paper + the wall, one "[size] box count" line) and GAINS: the sizer's refusal (55.00 = $5,500 against $5,000) still
      sends 1, and N = 2 sends 2; P3 still: no count -> 3 and the SAME object, no line (box_count_sizing(z, None)); P4:
      PARK's count leaves Runaway at 3 on a file with no runaway count, and the roster is {park_contracts: PARK,
      runaway_contracts: RunawayContinuation}; _size_rows now applies the count (tests/check_box_flag_runaway R5);
      P5 / P6 / P7 on the new keys. Runaway's own count and lane: tests/check_box_flag_runaway.py R1-R9.
v5.0  2026-12-17  OTV5 r206 (BOXF.8) — new. SPX PARK AT ONE CONTRACT: A BOX-FLAG CONTRACT CAP, APPLIED AFTER THE RISK SIZING.
      The operator, 2026-12-17: "Yes to the cap" (SPX contracts are dear: 12-17 PARK sized 3 lots, about $4,700 at risk;
      REC-20261217-2). utils/box_flags CAPS holds ONE key, `park_max_contracts` (setup PARK, whole number >= 1, default
      none = no cap); deploy/box_flags/SPX sets it to 1 and keeps `park = paper_only`; main._execute_entry_signal applies
      risk_manager.apply_contract_cap(sizing, box_flags.cap_for(name)) right after the sizer's answer is accepted.

  P1  THE COUNT PARSES (v5.1): the real deploy/box_flags/SPX loads status ok, nothing refused, counts {park_contracts: 1,
      runaway_contracts: 1}, park = paper_only (the wall is untouched) and runaway = on, differs names
      "park_contracts(1, default none)", the [flags] start line keeps its pinned shape (values part lanes only:
      "park=paper_only runaway=on"); with SPX's flags frozen count_for("PARK") is 1; the show tool (python3 -I) prints
      SPX counts {park_contracts: 1, runaway_contracts: 1} and counts_schema names park_contracts
  P2  N IS THE ORDER: the real RiskManager at SPX's $5,000 sizes a 15.80 PARK at 3 (the 12-17 trade); box_count_sizing
      returns a NEW result at 1 (total_cost / max_loss 1,580, rule box_count) and leaves the sizer's own object at 3;
      driving the REAL main._execute_entry_signal with SPX's flags, a PARK signal reaches enter() with sizing.contracts
      1 and signal.contracts 1 on a PAPER box AND on a LIVE box through the paper wall (park = paper_only), with ONE
      "[size] box count: SPX PARK 1 contract(s) ..., risk sizer bypassed (it would have sized 3)" INFO line; (v5.1) at
      55.00 the sizer REFUSES (insufficient_capital) and the order is still 1 ("it would have sized 0"); N = 2 sends 2
      at 15.80 and at 55.00
  P3  NO COUNT -> UNCHANGED: QQQ's real file (no count) sends the same PARK signal to enter() at 3; a file holding only
      `park = paper_only` loads counts {}; box_count_sizing(sizing, None / 0 / "x") returns the SAME object; no
      "box count" line
  P4  RUNAWAY UNAFFECTED BY PARK'S COUNT: on a file with park_contracts = 1 and no runaway count, a RunawayContinuation
      signal at the same premium reaches enter() at 3 and count_for("RunawayContinuation") is None; COUNTS is
      {park_contracts: PARK, runaway_contracts: RunawayContinuation}; main._size_rows applies the count
      (_apply_box_count; its rows: check_box_flag_runaway R5); r206's apply_contract_cap is gone
  P5  A COUNT BELOW 1 IS REFUSED: `park_contracts = 0`, `= -1`, `= 1.5`, `= one`, `= 01` and a duplicate count each load
      with PARK OFF (fail closed), no count, the line named, runaway untouched - also when `park = paper_only` follows
      the bad line; count_value refuses 0 / 00 / -1 / "" and keeps 1 / 2 / 10; check_box_flags' F4 refuses the 0 line
  P6  AN UNKNOWN KEY IS REFUSED: `park_contract = 1` (typo), r206's `park_max_contracts = 1` (gone) and
      `runaway_max_contracts = 1` load as unknown keys, ignored and named, no count, park untouched; check_box_flags' F3
      rule refuses them
  P7  A BOX FLAG, NOT A KNOB: no config.py / configure.sh / docs/ENV.md line names max_contracts / park_contracts, and no
      module reads them from the environment; only deploy/box_flags/SPX sets a count (every other box loads counts {})

Born red on r205 (b13a130 + the r205d tar) at P1-P7: utils/box_flags has no CAPS / cap_for / Flags.caps and
risk_manager no apply_contract_cap. Mutants, each red: no apply in main (P2); CAP_MIN 0 (P4 P5); a refused cap not
failing closed (P5); the cap keyed to Runaway (P1 P2 P4 P5); SPX's cap at 2 (P1 P2).
v5.1 is red on r206 (the cap tree) at P1-P7: no COUNTS / count_for / box_count_sizing.
Run:  python3 tests/check_box_flag_park_cap.py
"""
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_box_flag_park_cap_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ.setdefault(_k, os.path.join(_TD, _f))
for _d in ("sj", "cf"):
    os.makedirs(os.path.join(_TD, _d), exist_ok=True)
FAILED = []
LINE_RX = re.compile(r"^\[flags\] [A-Z0-9?]+ source=(none \(defaults\)|deploy/box_flags/[A-Z0-9]+|\S+) "
                     r"sha256=([0-9a-f]{12}|-) commit=(\S+) · (schema v\d+: no keys|([a-z0-9_]+=[a-z_]+)( [a-z0-9_]+=[a-z_]+)*)"
                     r" · differs: (none|.+?)( · REFUSED: .+)?$")       # check_box_flags F10's pinned shape
SPX_RISK = 5000.0                     # SPX's OT_RISK_USD (configure.sh item 2; the 12-17 read)
PREM = 15.80                          # 12-17 SPX PARK: 3 x 15.80 = $4,740


def check(name, ok, detail=""):
    print(f"  {name:<4} {'PASS' if ok else 'FAIL'}  {'' if ok else detail}")
    if not ok:
        FAILED.append(name)


def guard(name, fn):
    try:
        ok, detail = fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        ok, detail = False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}"
    check(name, ok, detail)


from utils import box_flags as BF                               # noqa: E402
from risk import risk_manager as RM                             # noqa: E402


def put(name, text):
    p = os.path.join(_TD, name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def freeze(flags):
    BF.reset()
    BF._EFFECTIVE["flags"] = flags


# ── the funnel harness (check_entry_underwater's pattern: a spy on enter) ─────
class _Spy:
    paper_trading = True

    def __init__(self):
        self.seen = []

    def enter(self, signal=None, sizing=None, **kw):
        self.seen.append((getattr(signal, "strategy_name", "?"), int(getattr(sizing, "contracts", -1)),
                          int(getattr(signal, "contracts", -1) or -1)))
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


def _sig(name, prem=PREM):
    from strategy.base_strategy import OptionsSignal
    return OptionsSignal(strategy_name=name, setup_type="fixture", direction="long", option_side="call",
                         underlying_entry=6800.0, underlying_stop=0.0, strike=6800.0, entry_premium=prem)


def drive(name, flags, paper=True, prem=PREM):
    """The REAL main._execute_entry_signal with `flags` frozen, the real RiskManager at SPX's $5,000, a spy engine (the
    box's own on a paper box, the paper wall's on a live box). -> (spy.seen, cap-bind log lines)."""
    import main as MN
    spy = _Spy()                      # paper_trading True: the box's paper engine, or the wall's (a paper engine too)
    cap = _Cap()
    MN.logger.addHandler(cap)
    saved = (MN.get_risk_manager, MN.get_entry_engine, MN._paper_wall.entry_engine)
    rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
    MN.get_risk_manager = lambda *a, **k: rm
    wall = _Spy()
    MN.get_entry_engine = lambda *a, **k: spy
    MN._paper_wall.entry_engine = lambda *a, **k: wall
    freeze(flags)
    try:
        MN._execute_entry_signal(_sig(name, prem), {"price": 6800.0, "macro": _Macro()}, None, _State(paper), None,
                                 additive=True)
    finally:
        MN.get_risk_manager, MN.get_entry_engine, MN._paper_wall.entry_engine = saved
        MN.logger.removeHandler(cap)
        BF.reset()
    return ([("box",) + t for t in spy.seen] + [("wall",) + t for t in wall.seen],
            [m for m in cap.msgs if "box count" in m])


def main():
    print("check_box_flag_park_cap")
    spx = BF.load("SPX")
    qqq = BF.load("QQQ")

    # ── P1 the cap parses ───────────────────────────────────────────────────
    def p1():
        line = BF.start_line(spx, "c0ffee0000")
        freeze(spx)
        try:
            c = BF.count_for("PARK")
        finally:
            BF.reset()
        env = {k: v for k, v in os.environ.items() if not k.startswith("OT_")}
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "box_flags_show.py"), "--json",
                            "--symbol", "SPX"], capture_output=True, text=True, timeout=60, env=env, cwd=_TD)
        doc = json.loads(r.stdout)
        shown = {b["symbol"]: b.get("counts") for b in doc["boxes"]}
        want = {"park_contracts": 1, "runaway_contracts": 1}
        ok = (spx.status == "ok" and not spx.problems and spx.counts == want
              and spx.values == {"park": "on", "runaway": "on", "fade": "paper_only"}
              and "park_contracts(1, default none)" in spx.differs and not any(d.startswith("park(") for d in spx.differs)
              and LINE_RX.match(line) is not None and " · fade=paper_only park=on runaway=on · differs: " in line
              and c == 1 and shown == {"SPX": want}
              and "park_contracts" in doc.get("counts_schema", {}))
        return ok, f"spx={spx} line={line!r} count_for={c} shown={shown} rc={r.returncode} {r.stderr[-200:]}"
    guard("P1", p1)

    # ── P2 it binds 3 -> 1 ──────────────────────────────────────────────────
    def p2():
        rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
        z = rm.size_for("long_debit", premium=PREM, grade="UNGRADED")
        z2, wanted = RM.box_count_sizing(z, 1, PREM, "SPX PARK")
        pure = (z.allowed and z.contracts == 3 and wanted == 3 and z2 is not z and z2.contracts == 1
                and abs(z2.total_cost - 1580.0) < 1e-6 and abs(z2.max_loss - 1580.0) < 1e-6
                and z2.rule == "box_count" and z2.allowed and z2.cost_per_contract == z.cost_per_contract
                and z.contracts == 3 and abs(z.total_cost - 4740.0) < 1e-6)
        seen_p, logs_p = drive("PARK", spx, paper=True)
        seen_l, logs_l = drive("PARK", spx, paper=False)
        # r207: the sizer's refusal does not refuse N (55.00 = $5,500 a contract against $5,000), and N = 2 is 2
        zr = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True).size_for("long_debit", premium=55.0,
                                                                                  grade="UNGRADED")
        seen_r, logs_r = drive("PARK", spx, paper=True, prem=55.0)
        two = BF.load("SPX", path=put("TWO", "park = paper_only  # wall\npark_contracts = 2  # two\n"))
        seen_2, _ = drive("PARK", two, paper=True)
        seen_2r, _ = drive("PARK", two, paper=True, prem=55.0)
        ok = (pure and seen_p == [("box", "PARK", 1, 1)] and len(logs_p) == 1 and "would have sized 3" in logs_p[0]
              and logs_p[0].startswith("[size] box count: SPX PARK 1 contract(s)") and "risk sizer bypassed" in logs_p[0]
              and seen_l == [("box", "PARK", 1, 1)] and len(logs_l) == 1
              and not zr.allowed and seen_r == [("box", "PARK", 1, 1)] and len(logs_r) == 1
              and "would have sized 0" in logs_r[0]
              and seen_2 == [("box", "PARK", 2, 2)] and seen_2r == [("box", "PARK", 2, 2)])
        return ok, (f"pure={pure} z={z} z2={z2} paper={seen_p} {logs_p} live/wall={seen_l} {logs_l} refused={seen_r} "
                    f"{logs_r} two={seen_2} {seen_2r}")
    guard("P2", p2)

    # ── P3 no cap -> unchanged ──────────────────────────────────────────────
    def p3():
        only = BF.load("SPX", path=put("ONLY", "park = paper_only  # no cap\n"))
        rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
        z = rm.size_for("long_debit", premium=PREM, grade="UNGRADED")
        same = (RM.box_count_sizing(z, None, PREM)[0] is z and RM.box_count_sizing(z, 0, PREM)[0] is z
                and RM.box_count_sizing(z, "x", PREM)[0] is z)
        seen_q, logs_q = drive("PARK", qqq)
        seen_o, logs_o = drive("PARK", only)
        ok = (qqq.counts == {} and only.counts == {} and not only.problems and same
              and seen_q == [("box", "PARK", 3, 3)] and seen_o == [("box", "PARK", 3, 3)] and not logs_q and not logs_o)
        return ok, f"qqq={qqq.counts} only={only} same={same} qqq_drive={seen_q} {logs_q} only_drive={seen_o} {logs_o}"
    guard("P3", p3)

    # ── P4 Runaway unaffected ───────────────────────────────────────────────
    def p4():
        import inspect
        import main as MN
        pk = BF.load("SPX", path=put("PKONLY", "park = paper_only  # wall\npark_contracts = 1  # one\n"))
        freeze(pk)
        try:
            c = BF.count_for("RunawayContinuation")
        finally:
            BF.reset()
        seen, logs = drive("RunawayContinuation", pk)
        roster = {k: (r.setup, r.minimum) for k, r in BF.COUNTS.items()}
        srows = inspect.getsource(MN._size_rows)
        ok = (c is None and seen == [("box", "RunawayContinuation", 3, 3)] and not logs
              and roster == {"park_contracts": ("PARK", 1), "runaway_contracts": ("RunawayContinuation", 1)}
              and "_apply_box_count" in srows and not hasattr(RM, "apply_contract_cap"))
        return ok, f"count_for={c} drive={seen} {logs} roster={roster}"
    guard("P4", p4)

    # ── P5 a cap below 1 is refused ─────────────────────────────────────────
    def p5():
        bad = {}
        for tag, text in (("zero", "park = paper_only\npark_contracts = 0\n"),
                          ("neg", "park = paper_only\npark_contracts = -1\n"),
                          ("frac", "park = paper_only\npark_contracts = 1.5\n"),
                          ("word", "park = paper_only\npark_contracts = one\n"),
                          ("lead0", "park = paper_only\npark_contracts = 01\n"),
                          ("dup", "park = paper_only\npark_contracts = 1\npark_contracts = 1\n"),
                          ("order", "park_contracts = 0\npark = paper_only\n")):
            f = BF.load("SPX", path=put("B_" + tag, text))
            if not (f.values.get("park") == "off" and f.counts == {} and f.problems
                    and ("park_contracts" in " ".join(f.problems) or "malformed" in " ".join(f.problems))
                    and "park reads off" in " ".join(f.problems) and f.values.get("runaway") == "on"):
                bad[tag] = (f.values, f.counts, f.problems)
        cv = ([BF.count_value(x, BF.COUNTS["park_contracts"]) for x in ("0", "00", "-1", "", "1", "2", "10")]
              == [None, None, None, None, 1, 2, 10])
        gate = _gate_refuses("park_contracts = 0  # bad\n", "F4")
        return (not bad and cv and gate), f"not refused: {bad} count_value={cv} gate_F4={gate}"
    guard("P5", p5)

    # ── P6 an unknown key is refused ────────────────────────────────────────
    def p6():
        bad = {}
        for tag, text in (("typo", "park = paper_only\npark_contract = 1\n"),
                          ("r206", "park = paper_only\npark_max_contracts = 1\n"),          # r207: r206's key is gone
                          ("runaway", "park = paper_only\nrunaway_max_contracts = 1\n")):
            f = BF.load("SPX", path=put("U_" + tag, text))
            k = text.splitlines()[1].split()[0]
            if not (f.values.get("park") == "paper_only" and f.counts == {}
                    and f"unknown key {k!r}" in " ".join(f.problems)):
                bad[tag] = (f.values, f.counts, f.problems)
        gate = (_gate_refuses("park_contract = 1\n", "F3") and _gate_refuses("runaway_max_contracts = 1\n", "F3")
                and _gate_refuses("park_max_contracts = 1\n", "F3"))
        return (not bad and gate), f"not refused: {bad} gate_F3={gate}"
    guard("P6", p6)

    # ── P7 a box flag, not a knob; only SPX sets a cap ──────────────────────
    def p7():
        hits = []
        for rel in ("config.py", "configure.sh", "docs/ENV.md"):
            p = os.path.join(ROOT, rel)
            t = open(p, encoding="utf-8", errors="replace").read().lower() if os.path.exists(p) else ""
            if "max_contracts" in t or "park_contracts" in t:                    # r207: + the count key
                hits.append(rel)
        envrx = re.compile(r"(environ|getenv)[^\n]*(max_contracts|park_contracts)", re.I)
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__", "venv", ".venv", "tests")]
            for f in fn:
                if f.endswith((".py", ".sh")):
                    pp = os.path.join(dp, f)
                    if envrx.search(open(pp, encoding="utf-8", errors="replace").read()):
                        hits.append(os.path.relpath(pp, ROOT) + " (env read)")
        others = {s: BF.load(s).counts for s in BF.files() if s != "SPX" and BF.load(s).counts}
        return (not hits and not others), f"knob hits={hits} other boxes with a cap={others}"
    guard("P7", p7)

    shutil.rmtree(_TD, ignore_errors=True)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — SPX PARK is exactly its box count (1), whatever the risk sizer says; no count, Runaway without a "
          "count and every other box size as before; a count below 1 or an unknown key is refused (P1-P7)")
    return 0


def _gate_refuses(text, fid):
    """check_box_flags' OWN F1-F6 rules (its source, extracted, not a copy) run over a scratch copy of deploy/box_flags
    whose SPX file is `text`: True when check `fid` reads FAIL there (the land gate would refuse that file)."""
    tree = tempfile.mkdtemp(prefix="gate_" + fid + "_", dir=_TD)
    folder = os.path.join(tree, "box_flags")
    shutil.copytree(os.path.join(ROOT, "deploy", "box_flags"), folder)
    with open(os.path.join(folder, "SPX"), "w", encoding="utf-8") as fh:
        fh.write(text)
    src = open(os.path.join(ROOT, "tests", "check_box_flags.py"), encoding="utf-8").read()
    body = src[src.index("    # ── F1-F6 the files"):src.index("    # ── F7 the loader")]
    prog = ("import os, re, sys\nsys.path.insert(0, %r)\nfrom utils import box_flags as BF\nimport config\n"
            "FAILED = []\n"
            "def check(name, ok, detail=''):\n    print(name, 'PASS' if ok else 'FAIL', detail)\n"
            "folder = %r\nnames = sorted(n for n in os.listdir(folder) if n != 'README' and not n.startswith('.'))\n"
            "def _f():\n%s\n_f()\n" % (ROOT, folder, body))
    pp = os.path.join(tree, "gate.py")
    with open(pp, "w", encoding="utf-8") as fh:
        fh.write(prog)
    r = subprocess.run([sys.executable, pp], capture_output=True, text=True, timeout=120, cwd=tree,
                       env=dict(os.environ))
    return any(ln.startswith(fid + " FAIL") for ln in r.stdout.splitlines())


if __name__ == "__main__":
    sys.exit(main())
