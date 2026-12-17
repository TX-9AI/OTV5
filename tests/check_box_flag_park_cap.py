#!/usr/bin/env python3
"""
tests/check_box_flag_park_cap.py  v5.0
v5.0  2026-12-17  OTV5 r206 (BOXF.8) — new. SPX PARK AT ONE CONTRACT: A BOX-FLAG CONTRACT CAP, APPLIED AFTER THE RISK SIZING.
      The operator, 2026-12-17: "Yes to the cap" (SPX contracts are dear: 12-17 PARK sized 3 lots, about $4,700 at risk;
      REC-20261217-2). utils/box_flags CAPS holds ONE key, `park_max_contracts` (setup PARK, whole number >= 1, default
      none = no cap); deploy/box_flags/SPX sets it to 1 and keeps `park = paper_only`; main._execute_entry_signal applies
      risk_manager.apply_contract_cap(sizing, box_flags.cap_for(name)) right after the sizer's answer is accepted.

  P1  THE CAP PARSES: the real deploy/box_flags/SPX loads status ok, nothing refused, caps {park_max_contracts: 1},
      park = paper_only (the wall is untouched), differs names "park_max_contracts(1, default none)", the [flags] start
      line keeps its pinned shape (values part lanes only); with SPX's flags frozen cap_for("PARK") is 1; the show tool
      (python3 -I) prints SPX caps {park_max_contracts: 1}
  P2  IT BINDS 3 -> 1: the real RiskManager at SPX's $5,000 sizes a 15.80 PARK at 3 (the 12-17 trade); apply_contract_cap
      returns a NEW result at 1 (total_cost / max_loss 1,580, rule budget+box_cap) and leaves the sizer's own object at
      3; driving the REAL main._execute_entry_signal with SPX's flags, a PARK signal reaches enter() with sizing.contracts
      1 and signal.contracts 1 on a PAPER box (paper fills book the capped size) AND on a LIVE box through the paper wall
      (park = paper_only), with ONE "[size] box cap binds" INFO line
  P3  NO CAP -> UNCHANGED: QQQ's real file (no cap) sends the same PARK signal to enter() at 3; a file holding only
      `park = paper_only` loads caps {}; apply_contract_cap(sizing, None) and a cap at or above the size return the SAME
      object; no "box cap binds" line
  P4  RUNAWAY UNAFFECTED: with SPX's flags a RunawayContinuation signal at the same premium reaches enter() at 3;
      cap_for("RunawayContinuation") is None; CAPS holds park_max_contracts (setup PARK) only; the armed matrix's sizer
      (main._size_rows) never reads a cap
  P5  A CAP BELOW 1 IS REFUSED: `park_max_contracts = 0`, `= -1`, `= 1.5`, `= one`, `= 01` and a duplicate cap each load
      with PARK OFF (fail closed: never a bigger size), no cap, the line named - also when `park = paper_only` follows the
      bad line; cap_value refuses 0 / 00 / -1 / "" and keeps 1 / 2 / 10; check_box_flags' F4 rule refuses the 0 line
  P6  AN UNKNOWN KEY IS REFUSED: `park_max_contract = 1` (typo) and `runaway_max_contracts = 1` load as unknown keys,
      ignored and named, no cap, park untouched; check_box_flags' F3 rule refuses them
  P7  A BOX FLAG, NOT A KNOB: no config.py / configure.sh / docs/ENV.md line names max_contracts, and no module reads it
      from the environment; only deploy/box_flags/SPX sets a cap (every other box file loads caps {})

Born red on r205 (b13a130 + the r205d tar) at P1-P7: utils/box_flags has no CAPS / cap_for / Flags.caps and
risk_manager no apply_contract_cap. Mutants, each red: no apply in main (P2); CAP_MIN 0 (P4 P5); a refused cap not
failing closed (P5); the cap keyed to Runaway (P1 P2 P4 P5); SPX's cap at 2 (P1 P2).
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


def _sig(name):
    from strategy.base_strategy import OptionsSignal
    return OptionsSignal(strategy_name=name, setup_type="fixture", direction="long", option_side="call",
                         underlying_entry=6800.0, underlying_stop=0.0, strike=6800.0, entry_premium=PREM)


def drive(name, flags, paper=True):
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
        MN._execute_entry_signal(_sig(name), {"price": 6800.0, "macro": _Macro()}, None, _State(paper), None,
                                 additive=True)
    finally:
        MN.get_risk_manager, MN.get_entry_engine, MN._paper_wall.entry_engine = saved
        MN.logger.removeHandler(cap)
        BF.reset()
    return ([("box",) + t for t in spy.seen] + [("wall",) + t for t in wall.seen],
            [m for m in cap.msgs if "box cap binds" in m])


def main():
    print("check_box_flag_park_cap")
    spx = BF.load("SPX")
    qqq = BF.load("QQQ")

    # ── P1 the cap parses ───────────────────────────────────────────────────
    def p1():
        line = BF.start_line(spx, "c0ffee0000")
        freeze(spx)
        try:
            c = BF.cap_for("PARK")
        finally:
            BF.reset()
        env = {k: v for k, v in os.environ.items() if not k.startswith("OT_")}
        r = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "box_flags_show.py"), "--json",
                            "--symbol", "SPX"], capture_output=True, text=True, timeout=60, env=env, cwd=_TD)
        doc = json.loads(r.stdout)
        shown = {b["symbol"]: b.get("caps") for b in doc["boxes"]}
        ok = (spx.status == "ok" and not spx.problems and spx.caps == {"park_max_contracts": 1}
              and spx.values == {"park": "paper_only"}
              and "park_max_contracts(1, default none)" in spx.differs and "park(paper_only, default on)" in spx.differs
              and LINE_RX.match(line) is not None and " · park=paper_only · differs: " in line
              and c == 1 and shown == {"SPX": {"park_max_contracts": 1}}
              and "park_max_contracts" in doc.get("caps_schema", {}))
        return ok, f"spx={spx} line={line!r} cap_for={c} shown={shown} rc={r.returncode} {r.stderr[-200:]}"
    guard("P1", p1)

    # ── P2 it binds 3 -> 1 ──────────────────────────────────────────────────
    def p2():
        rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
        z = rm.size_for("long_debit", premium=PREM, grade="UNGRADED")
        z2, wanted = RM.apply_contract_cap(z, 1)
        pure = (z.allowed and z.contracts == 3 and wanted == 3 and z2 is not z and z2.contracts == 1
                and abs(z2.total_cost - 1580.0) < 1e-6 and abs(z2.max_loss - 1580.0) < 1e-6
                and z2.rule == z.rule + "+box_cap" and z2.allowed and z2.cost_per_contract == z.cost_per_contract
                and z.contracts == 3 and abs(z.total_cost - 4740.0) < 1e-6)
        seen_p, logs_p = drive("PARK", spx, paper=True)
        seen_l, logs_l = drive("PARK", spx, paper=False)
        ok = (pure and seen_p == [("box", "PARK", 1, 1)] and len(logs_p) == 1 and "sized 3" in logs_p[0]
              and "caps it at 1" in logs_p[0] and seen_l == [("wall", "PARK", 1, 1)] and len(logs_l) == 1)
        return ok, f"pure={pure} z={z} z2={z2} paper={seen_p} {logs_p} live/wall={seen_l} {logs_l}"
    guard("P2", p2)

    # ── P3 no cap -> unchanged ──────────────────────────────────────────────
    def p3():
        only = BF.load("SPX", path=put("ONLY", "park = paper_only  # no cap\n"))
        rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
        z = rm.size_for("long_debit", premium=PREM, grade="UNGRADED")
        same = (RM.apply_contract_cap(z, None)[0] is z and RM.apply_contract_cap(z, 3)[0] is z
                and RM.apply_contract_cap(z, 5)[0] is z)
        seen_q, logs_q = drive("PARK", qqq)
        seen_o, logs_o = drive("PARK", only)
        ok = (qqq.caps == {} and only.caps == {} and not only.problems and same
              and seen_q == [("box", "PARK", 3, 3)] and seen_o == [("box", "PARK", 3, 3)] and not logs_q and not logs_o)
        return ok, f"qqq={qqq.caps} only={only} same={same} qqq_drive={seen_q} {logs_q} only_drive={seen_o} {logs_o}"
    guard("P3", p3)

    # ── P4 Runaway unaffected ───────────────────────────────────────────────
    def p4():
        import inspect
        import main as MN
        freeze(spx)
        try:
            c = BF.cap_for("RunawayContinuation")
        finally:
            BF.reset()
        seen, logs = drive("RunawayContinuation", spx)
        roster = {k: (r.setup, r.minimum) for k, r in BF.CAPS.items()}
        srows = inspect.getsource(MN._size_rows)
        ok = (c is None and seen == [("box", "RunawayContinuation", 3, 3)] and not logs
              and roster == {"park_max_contracts": ("PARK", 1)}
              and "cap_for" not in srows and "apply_contract_cap" not in srows)
        return ok, f"cap_for={c} drive={seen} {logs} roster={roster}"
    guard("P4", p4)

    # ── P5 a cap below 1 is refused ─────────────────────────────────────────
    def p5():
        bad = {}
        for tag, text in (("zero", "park = paper_only\npark_max_contracts = 0\n"),
                          ("neg", "park = paper_only\npark_max_contracts = -1\n"),
                          ("frac", "park = paper_only\npark_max_contracts = 1.5\n"),
                          ("word", "park = paper_only\npark_max_contracts = one\n"),
                          ("lead0", "park = paper_only\npark_max_contracts = 01\n"),
                          ("dup", "park = paper_only\npark_max_contracts = 1\npark_max_contracts = 1\n"),
                          ("order", "park_max_contracts = 0\npark = paper_only\n")):
            f = BF.load("SPX", path=put("B_" + tag, text))
            if not (f.values.get("park") == "off" and f.caps == {} and f.problems
                    and "park_max_contracts" in " ".join(f.problems) and "park reads off" in " ".join(f.problems)):
                bad[tag] = (f.values, f.caps, f.problems)
        cv = ([BF.cap_value(x, BF.CAPS["park_max_contracts"]) for x in ("0", "00", "-1", "", "1", "2", "10")]
              == [None, None, None, None, 1, 2, 10])
        gate = _gate_refuses("park_max_contracts = 0  # bad\n", "F4")
        return (not bad and cv and gate), f"not refused: {bad} cap_value={cv} gate_F4={gate}"
    guard("P5", p5)

    # ── P6 an unknown key is refused ────────────────────────────────────────
    def p6():
        bad = {}
        for tag, text in (("typo", "park = paper_only\npark_max_contract = 1\n"),
                          ("runaway", "park = paper_only\nrunaway_max_contracts = 1\n")):
            f = BF.load("SPX", path=put("U_" + tag, text))
            k = text.splitlines()[1].split()[0]
            if not (f.values.get("park") == "paper_only" and f.caps == {}
                    and f"unknown key {k!r}" in " ".join(f.problems)):
                bad[tag] = (f.values, f.caps, f.problems)
        gate = (_gate_refuses("park_max_contract = 1\n", "F3") and _gate_refuses("runaway_max_contracts = 1\n", "F3"))
        return (not bad and gate), f"not refused: {bad} gate_F3={gate}"
    guard("P6", p6)

    # ── P7 a box flag, not a knob; only SPX sets a cap ──────────────────────
    def p7():
        hits = []
        for rel in ("config.py", "configure.sh", "docs/ENV.md"):
            p = os.path.join(ROOT, rel)
            if os.path.exists(p) and "max_contracts" in open(p, encoding="utf-8", errors="replace").read().lower():
                hits.append(rel)
        envrx = re.compile(r"(environ|getenv)[^\n]*max_contracts", re.I)
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__", "venv", ".venv", "tests")]
            for f in fn:
                if f.endswith((".py", ".sh")):
                    pp = os.path.join(dp, f)
                    if envrx.search(open(pp, encoding="utf-8", errors="replace").read()):
                        hits.append(os.path.relpath(pp, ROOT) + " (env read)")
        others = {s: BF.load(s).caps for s in BF.files() if s != "SPX" and BF.load(s).caps}
        return (not hits and not others), f"knob hits={hits} other boxes with a cap={others}"
    guard("P7", p7)

    shutil.rmtree(_TD, ignore_errors=True)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — SPX PARK is capped at one contract by its box flag, after the risk sizing; no cap, Runaway and "
          "every other box size as before; a cap below 1 or an unknown key is refused (P1-P7)")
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
