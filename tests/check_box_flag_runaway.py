#!/usr/bin/env python3
"""
tests/check_box_flag_runaway.py  v5.3
v5.3  2026-12-21  OTV5 r210 (BOXF.10) — R9 RE-POINTED, NOT WEAKENED: deploy/box_flags/SOFI now sets `runaway = off` (SOFI is
      a data-only box, the operator 2026-12-21: "Not to actually day trade it." / "I agree"), so R9's "no box file sets a
      `runaway` lane" becomes "the ONLY box file with a `runaway` lane is SOFI, and it reads off" (every other box reads on,
      no file sets paper_only). SOFI's own gate is tests/check_sofi_data_only.py.
v5.2  2026-12-20  OTV5 r209 (ENTRY.12) — R5 RE-POINTED, NOT WEAKENED: its fire runs the candle path (the fallback; the live
      pointer stubbed to None exactly as check_armed_fire v5.6's F1-F15 - the pointer path is check_live_pointer_fire's);
      every R5 assertion (N staged on every row, the spied fire reads exactly CAP_READ, one staged note) unchanged.
v5.1  2026-12-18  OTV5 r208 (ENTRY.11) — R5 RE-POINTED, NOT WEAKENED: a staged post now reads the live quote once to cap
      at the live ask (execution/entry_engine._live_ask_cap), so R5's fire runs under check_armed_fire v5.5's
      resend_at_post (the fixture's stream resends the unchanged quote at the post) and its "before" list must be
      exactly check_armed_fire.CAP_READ (lead_entry.read_book + fresh); still no sizing / count read / count apply
      before the order rests, still N (1) posted and the staged note logged.
v5.0  2026-12-17  OTV5 r207 (BOXF.9) — new. SPX RUNAWAY IS A NUMBER OF CONTRACTS, AND RUNAWAY HAS A PAPER / LIVE / OFF LANE.
      The operator, 2026-12-17: "Make 1 contract the default for SPX trades on paper & cash. With the option to increase
      it later." / "SPX will be number of contracts. Make sure the cash risk limit doesn't conflict with or override it."
      / "When we start to scale, we'll go to 2, 3, 4..." (REC-20261217-7). utils/box_flags COUNTS `runaway_contracts`
      (setup RunawayContinuation, the EXACT order size, whole number >= 1, default none = the risk sizer) and the NEW
      lane key `runaway` (on | off | paper_only, default on); deploy/box_flags/SPX sets `runaway_contracts = 1` and no
      `runaway` lane line (Friday's cash-gate read decides SPX Runaway's lane). risk_manager.box_count_sizing; main
      _apply_box_count on the tick path (_execute_entry_signal) and at the ARMED matrix's staging (_size_rows).

  R1  THE COUNT PARSES: SPX loads counts {park_contracts: 1, runaway_contracts: 1}, runaway = on (no lane line), nothing
      refused; count_for("RunawayContinuation") is 1 with SPX's flags frozen; SCHEMA["runaway"] is (runaway,
      RunawayContinuation, on/off/paper_only, on); deploy/box_flags/SPX holds no `runaway =` lane line
  R2  N IS THE ORDER ON THE TICK PATH, WHATEVER THE SIZER SAYS: the REAL _execute_entry_signal with SPX's flags and the
      real RiskManager at $5,000 sends a Runaway signal to enter() at exactly 1 when the sizer says 3 (15.80), 5 (9.00)
      and 1 (40.00), and when it REFUSES (55.00: a $5,500 contract against $5,000 - insufficient_capital); ONE
      "[size] box count: SPX Runaway 1 contract(s) ... risk sizer bypassed (it would have sized X)" line per entry
  R3  N = 2 GIVES 2: a file with `runaway_contracts = 2` sends 2 at 15.80 and at 55.00; box_count_sizing is pure (the
      sizer's own result untouched, a NEW result, rule box_count, total_cost = max_loss = N x premium x 100), None
      returns the SAME object, a non-positive premium keeps a refusal (zero_premium)
  R4  NO COUNT -> UNCHANGED: QQQ's real file sends 3 at 15.80 and NOTHING at 55.00 (the sizer's refusal stands); no
      "box count" line; PARK's count does not touch Runaway (a file with only park_contracts = 1 sends Runaway at 3)
  R5  THE ARMED MATRIX IS STAGED WITH N: with SPX's flags, main's REAL stager (check_armed_fire's fixture) stages every
      sized row at exactly 1 (rule box_count, its note staged) while size_for at $5,000 says more on every row, also with
      a $50 risk manager whose sizer refuses every row; N = 2 stages 2; QQQ's flags stage size_for's own count; the
      FIRE posts the row's N with ZERO computation (F2's spy set + RiskManager.size_for + box_flags.count_for +
      risk_manager.box_count_sizing + main._apply_box_count record nothing before the order rests but, r208, the live-ask
      cap's one read check_armed_fire.CAP_READ) and logs the staged
      note
  R6  THE DAILY LOSS CAP STILL HALTS: with SPX's counts frozen, attempt_new_entry() with the risk manager halted asks no
      PARK, stages no Runaway matrix and sends no entry (intercepted); un-halted at 11:01 it asks PARK (the harness
      reaches the dispatch). box_count_sizing never reads the cap (kept: it protects the account; it does not resize)
  R7  `runaway = paper_only` IS THE PAPER WALL: on a LIVE box the router routes Runaway PAPER (walled) and PARK (on)
      LIVE (walled_setups: OGAP, RunawayContinuation); the REAL _execute_entry_signal books Runaway through the wall's engine (at the count when set) and never the
      box's; with the default (no lane line) a live box routes Runaway LIVE as today; on a paper box paper_only is on;
      plan_state keeps Runaway ACTIVE on paper_only
  R8  A BAD VALUE TURNS RUNAWAY OFF: `runaway = maybe`, a duplicate `runaway`, `runaway_contracts = 0 / -1 / 1.5 / two /
      01` and a duplicate count each load with runaway OFF (named), PARK untouched; the router reads Runaway DORMANT and
      plan_state DORMANT; check_box_flags' F4 refuses `runaway = maybe` and `runaway_contracts = 0`
  R9  A BOX FLAG, NOT A KNOB: no config.py / configure.sh / docs/ENV.md line names runaway_contracts / park_contracts or
      a runaway lane, no module reads them from the environment; only deploy/box_flags/SPX sets a count; (v5.3) the only
      box file that sets a `runaway` lane is deploy/box_flags/SOFI, at off (r210, the data-only box)

Born red on r206 (BOXF.8, the park cap tree) at R1-R9: no `runaway` key, no COUNTS / count_for / box_count_sizing.
Mutants, each red: the count applied after the refusal (R2 R3 R5); _size_rows without the count (R5); the count read at
the fire (R5); runaway missing from SCHEMA (R1 R7 R8); a refused count not failing closed (R8); SPX's count at 2 (R1 R2).
Run:  python3 tests/check_box_flag_runaway.py
"""
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
_TD = tempfile.mkdtemp(prefix="check_box_flag_runaway_")
for _k, _f in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_ALERT_SPOOL", "alert_spool.jsonl"), ("OT_PLAN_STATES_FILE", "plan_states.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT")):
    os.environ.setdefault(_k, os.path.join(_TD, _f))
for _d in ("sj", "cf"):
    os.makedirs(os.path.join(_TD, _d), exist_ok=True)
os.environ.pop("OT_RUNAWAY", None)
os.environ.pop("OT_PARK", None)
FAILED = []
SPX_RISK = 5000.0
RN = "RunawayContinuation"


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


from utils import box_flags as BF                               # noqa: E402
from risk import risk_manager as RM                             # noqa: E402


def put(name, text):
    p = os.path.join(_TD, name)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    return p


def fx(name, text, sym="SPX"):
    return BF.load(sym, path=put(name, text))


def freeze(flags):
    BF.reset()
    BF._EFFECTIVE["flags"] = flags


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


def _sig(name, prem):
    from strategy.base_strategy import OptionsSignal
    return OptionsSignal(strategy_name=name, setup_type="fixture", direction="long", option_side="call",
                         underlying_entry=6800.0, underlying_stop=0.0, strike=6800.0, entry_premium=prem)


def drive(name, flags, prem, paper=True):
    """The REAL main._execute_entry_signal with `flags` frozen, the real RiskManager at $5,000, spy engines (the box's,
    the wall's). -> (seen [(engine, name, sizing.contracts, signal.contracts)], box-count log lines)."""
    import main as MN
    spy, wall, cap = _Spy(), _Spy(), _Cap()
    MN.logger.addHandler(cap)
    saved = (MN.get_risk_manager, MN.get_entry_engine, MN._paper_wall.entry_engine, MN._hand_booked_to_manager)
    rm = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)
    MN.get_risk_manager = lambda *a, **k: rm
    MN.get_entry_engine = lambda *a, **k: spy
    MN._paper_wall.entry_engine = lambda *a, **k: wall
    MN._hand_booked_to_manager = lambda *a, **k: None
    freeze(flags)
    try:
        MN._execute_entry_signal(_sig(name, prem), {"price": 6800.0, "macro": _Macro()}, None, _State(paper), None,
                                 additive=True)
    finally:
        MN.get_risk_manager, MN.get_entry_engine, MN._paper_wall.entry_engine, MN._hand_booked_to_manager = saved
        MN.logger.removeHandler(cap)
        BF.reset()
    return ([("box",) + t for t in spy.seen] + [("wall",) + t for t in wall.seen],
            [m for m in cap.msgs if "box count" in m])


def sizer(prem, risk=SPX_RISK):
    return RM.RiskManager(risk_per_trade=risk, paper_trading=True).size_for("long_debit", premium=prem,
                                                                            grade="UNGRADED")


def main():
    print("check_box_flag_runaway")
    spx = BF.load("SPX")
    qqq = BF.load("QQQ")

    # ── R1 the count parses ─────────────────────────────────────────────────
    def r1():
        freeze(spx)
        try:
            c = BF.count_for(RN)
        finally:
            BF.reset()
        ra = BF.SCHEMA.get("runaway")
        spx_text = open(os.path.join(ROOT, "deploy", "box_flags", "SPX"), encoding="utf-8").read()
        lane_line = [ln for ln in spx_text.splitlines() if re.match(r"^\s*runaway\s*=", ln)]
        ok = (spx.status == "ok" and not spx.problems
              and spx.counts == {"park_contracts": 1, "runaway_contracts": 1}
              and spx.values.get("runaway") == "on" and "runaway_contracts(1, default none)" in spx.differs
              and c == 1 and ra is not None
              and (ra.key, ra.setup, tuple(ra.allowed), ra.default) == ("runaway", RN, ("on", "off", "paper_only"),
                                                                        "on")
              and not lane_line)
        return ok, f"spx={spx} count_for={c} runaway={ra} lane_line={lane_line}"
    guard("R1", r1)

    # ── R2 N is the order on the tick path ──────────────────────────────────
    def r2():
        res, bad = {}, []
        for prem, want_sz in ((15.80, 3), (9.00, 5), (40.00, 1), (55.00, 0)):
            z = sizer(prem)
            said = z.contracts if z.allowed else 0
            seen, logs = drive(RN, spx, prem)
            res[prem] = (said, seen, logs)
            if not (said == want_sz and seen == [("box", RN, 1, 1)] and len(logs) == 1
                    and logs[0].startswith("[size] box count: SPX Runaway 1 contract(s)")
                    and ("it would have sized %d" % said) in logs[0] and "risk sizer bypassed" in logs[0]):
                bad.append(prem)
        refused = not sizer(55.00).allowed and "insufficient_capital" in sizer(55.00).reject_reason
        seen_w, logs_w = drive(RN, spx, 15.80, paper=False)          # a live box, runaway on: the box's (cash) engine
        ok = not bad and refused and seen_w == [("box", RN, 1, 1)] and len(logs_w) == 1
        return ok, f"bad={bad} res={res} refused={refused} live={seen_w} {logs_w}"
    guard("R2", r2)

    # ── R3 N = 2 gives 2; box_count_sizing is pure ──────────────────────────
    def r3():
        two = fx("TWO", "runaway_contracts = 2  # scale\n")
        s1, l1 = drive(RN, two, 15.80)
        s2, l2 = drive(RN, two, 55.00)
        z = sizer(15.80)
        z2, would = RM.box_count_sizing(z, 2, 15.80, "SPX Runaway")
        pure = (z2 is not z and z.contracts == 3 and abs(z.total_cost - 4740.0) < 1e-6 and would == 3
                and z2.contracts == 2 and z2.allowed and z2.rule == "box_count" and z2.reject_reason == ""
                and abs(z2.total_cost - 3160.0) < 1e-6 and abs(z2.max_loss - 3160.0) < 1e-6
                and abs(z2.cost_per_contract - 1580.0) < 1e-6 and "box count: SPX Runaway 2" in z2.box_note)
        same = RM.box_count_sizing(z, None, 15.80)[0] is z
        zr = RM.box_count_sizing(z, 1, 0.0)[0]
        zp = (not zr.allowed and zr.reject_reason == "zero_premium" and zr.contracts == 0)
        ok = (two.counts == {"runaway_contracts": 2} and s1 == [("box", RN, 2, 2)] and s2 == [("box", RN, 2, 2)]
              and len(l1) == 1 and len(l2) == 1 and "it would have sized 0" in l2[0] and pure and same and zp)
        return ok, f"two={two} 15.80={s1} {l1} 55={s2} {l2} pure={pure} z2={z2} same={same} zero={zr}"
    guard("R3", r3)

    # ── R4 no count -> unchanged ────────────────────────────────────────────
    def r4():
        pk = fx("PKONLY", "park_contracts = 1  # park only\n")
        sq, lq = drive(RN, qqq, 15.80)
        sr, lr = drive(RN, qqq, 55.00)
        sp, lp = drive(RN, pk, 15.80)
        spk, lpk = drive("PARK", pk, 15.80)
        ok = (qqq.counts == {} and sq == [("box", RN, 3, 3)] and sr == [] and not lq and not lr
              and sp == [("box", RN, 3, 3)] and not lp and spk == [("box", "PARK", 1, 1)] and len(lpk) == 1
              and "SPX PARK 1 contract(s)" in lpk[0])
        return ok, f"qqq 15.80={sq} {lq} 55={sr} {lr} park-only runaway={sp} {lp} park={spk} {lpk}"
    guard("R4", r4)

    # ── R5 the armed matrix is staged with N; the fire computes nothing ─────
    def r5():
        return _r5(spx)
    guard("R5", r5)

    # ── R6 the daily loss cap still halts ───────────────────────────────────
    def r6():
        c_cap, e_cap = _drive_dispatch(spx, True)
        c_ok, e_ok = _drive_dispatch(spx, False)
        import inspect
        src = inspect.getsource(RM.box_count_sizing)
        ok = (not e_cap and not e_ok and c_cap == [] and ("park", True) in c_ok and "is_halted" not in src
              and "halt" not in src.lower().replace("halts", ""))
        return ok, f"capped={c_cap} {e_cap} normal={c_ok} {e_ok}"
    guard("R6", r6)

    # ── R7 runaway = paper_only is the paper wall ───────────────────────────
    def r7():
        from execution import order_router as R
        from strategy import plan_state as PS
        wall = fx("WALL", "runaway = paper_only  # wall\nrunaway_contracts = 1  # one\n")
        freeze(wall)
        try:
            rt = (R.route(RN, False), R.route("PARK", False), R.route(RN, True), R.walled(RN, False),
                  R.walled("PARK", False), R.walled_setups(False), PS.state(RN))
        finally:
            BF.reset()
        freeze(qqq)
        try:
            rt_def = (R.route(RN, False), R.walled(RN, False))
        finally:
            BF.reset()
        s_live, l_live = drive(RN, wall, 15.80, paper=False)
        s_park, _ = drive("PARK", wall, 15.80, paper=False)
        s_pap, _ = drive(RN, wall, 15.80, paper=True)
        ok = (rt == ("PAPER", "LIVE", "PAPER", True, False, ("OGAP", RN), "active")   # OGAP: PAPER_ALWAYS and rt_def == ("LIVE", False)
              and s_live == [("wall", RN, 1, 1)] and len(l_live) == 1 and s_park == [("box", "PARK", 3, 3)]
              and s_pap == [("box", RN, 1, 1)] and not wall.problems)
        return ok, f"routes={rt} default={rt_def} live={s_live} park={s_park} paper={s_pap} {wall.problems}"
    guard("R7", r7)

    # ── R8 a bad value turns Runaway off ────────────────────────────────────
    def r8():
        from execution import order_router as R
        from strategy import plan_state as PS
        bad = {}
        cases = (("lane", "runaway = maybe\n", "'maybe'"), ("ldup", "runaway = off\nrunaway = off\n", "duplicate"),
                 ("zero", "runaway_contracts = 0\n", "runaway_contracts"),
                 ("neg", "runaway_contracts = -1\n", "malformed"),
                 ("frac", "runaway_contracts = 1.5\n", "malformed"),
                 ("word", "runaway_contracts = two\n", "runaway_contracts"),
                 ("lead0", "runaway_contracts = 01\n", "runaway_contracts"),
                 ("cdup", "runaway_contracts = 1\nrunaway_contracts = 1\n", "duplicate"),
                 ("order", "runaway_contracts = 0\nrunaway = paper_only\n", "runaway_contracts"))
        for tag, text, word in cases:
            f = fx("B_" + tag, text)
            freeze(f)
            try:
                rr, st = R.route(RN, True), PS.state(RN)
            finally:
                BF.reset()
            if not (f.values.get("runaway") == "off" and f.values.get("park") == "on" and "runaway_contracts" not in
                    f.counts and f.problems and word in " ".join(f.problems) and "runaway reads off" in
                    " ".join(f.problems) and rr == "DORMANT" and st == "dormant"):
                bad[tag] = (f.values, f.counts, f.problems, rr, st)
        cv = ([BF.count_value(x, BF.COUNTS["runaway_contracts"]) for x in ("0", "00", "-1", "", "1", "2", "10")]
              == [None, None, None, None, 1, 2, 10])
        gate = (_gate_refuses("runaway = maybe  # bad\n", "F4")
                and _gate_refuses("runaway_contracts = 0  # bad\n", "F4"))
        return (not bad and cv and gate), f"not refused: {bad} count_value={cv} gate_F4={gate}"
    guard("R8", r8)

    # ── R9 a box flag, not a knob ───────────────────────────────────────────
    def r9():
        hits = []
        for rel in ("config.py", "configure.sh", "docs/ENV.md"):
            p = os.path.join(ROOT, rel)
            t = open(p, encoding="utf-8", errors="replace").read().lower() if os.path.exists(p) else ""
            for w in ("runaway_contracts", "park_contracts", "ot_runaway_lane", "ot_runaway_contracts"):
                if w in t:
                    hits.append(f"{rel}: {w}")
        envrx = re.compile(r"(environ|getenv)[^\n]*(runaway_contracts|park_contracts|_contracts\b)", re.I)
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [d for d in dn if d not in (".git", "__pycache__", "venv", ".venv", "tests")]
            for f in fn:
                if f.endswith((".py", ".sh")):
                    pp = os.path.join(dp, f)
                    if envrx.search(open(pp, encoding="utf-8", errors="replace").read()):
                        hits.append(os.path.relpath(pp, ROOT) + " (env read)")
        others = {s: BF.load(s).counts for s in BF.files() if s != "SPX" and BF.load(s).counts}
        lanes = {s: BF.load(s).values.get("runaway") for s in BF.files() if BF.load(s).values.get("runaway") != "on"}
        return (not hits and not others and lanes == {"SOFI": "off"}), \
            f"knob hits={hits} counts elsewhere={others} lanes={lanes} (r210: only SOFI = off)"
    guard("R9", r9)

    shutil.rmtree(_TD, ignore_errors=True)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {' '.join(FAILED)}")
        return 1
    print("GREEN — SPX Runaway is exactly its box count on the tick path and the armed matrix, the risk sizer neither "
          "resizes nor refuses it, the loss cap still halts, no count sizes as before, and `runaway` is a paper / "
          "live / off lane (R1-R9)")
    return 0


def _r5(spx):
    import check_armed_fire as AF
    M, EE, RP = AF.M, AF.EE, AF.RP
    real_rest = AF.LE.rest_quote
    AF.LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    real_lead = RP.ARMED_ROW_LEAD
    RP.ARMED_ROW_LEAD = 0
    real_grm = M.get_risk_manager
    out = {}
    try:
        def staged(flags, rm=None):
            freeze(flags)
            if rm is not None:
                M.get_risk_manager = lambda *a, **k: rm
            try:
                m, ctx, u = AF.armed()
            finally:
                M.get_risk_manager = real_grm
            return m
        base_rm = real_grm()
        # SPX's count (1): every sized row is 1 while the sizer says more
        big = RM.RiskManager(risk_per_trade=SPX_RISK, paper_trading=True)      # SPX's $5,000: the sizer says many
        m1 = staged(spx, big)
        rows1 = [r for r in m1.rows if r.signal is not None and r.size_ok]
        said1 = [big.size_for("long_debit", premium=r.signal.entry_premium, budget_usd=None,
                                  stop_premium=M._sizing_stop_premium(r.signal), grade="UNGRADED", noise_floor=0.0,
                                  scaled=M._scaling_on(r.signal)) for r in rows1]
        ok1 = (m1.staged and rows1 and all(r.contracts == 1 and r.sizing.rule == "box_count"
                                           and "box count" in r.sizing.box_note for r in rows1)
               and all(z.allowed and int(z.contracts) > 1 for z in said1))
        out["spx"] = (len(rows1), sorted({r.contracts for r in rows1}), sorted({int(z.contracts) for z in said1}))
        # a $50 risk manager: the sizer refuses every row; the count still stages 1
        tiny = RM.RiskManager(risk_per_trade=50.0, paper_trading=True)
        mt = staged(spx, tiny)
        rowst = [r for r in mt.rows if r.signal is not None and r.signal.is_valid]
        refused = all(not tiny.size_for("long_debit", premium=r.signal.entry_premium, grade="UNGRADED").allowed
                      for r in rowst)
        okt = rowst and refused and all(r.size_ok and r.contracts == 1 for r in rowst)
        out["tiny"] = (len(rowst), refused, sorted({(r.size_ok, r.contracts) for r in rowst}))
        # N = 2
        m2 = staged(fx("ARM2", "runaway_contracts = 2  # two\n"), big)
        rows2 = [r for r in m2.rows if r.signal is not None and r.size_ok]
        ok2 = rows2 and all(r.contracts == 2 for r in rows2)
        out["two"] = sorted({r.contracts for r in rows2})
        # no count: size_for's own
        mq = staged(BF.load("QQQ"))
        rowsq = [r for r in mq.rows if r.signal is not None and r.size_ok]
        okq = rowsq and all(r.sizing.rule != "box_count" and not r.sizing.box_note and r.contracts == int(
            base_rm.size_for("long_debit", premium=r.signal.entry_premium, budget_usd=None,
                             stop_premium=M._sizing_stop_premium(r.signal), grade="UNGRADED", noise_floor=0.0,
                             scaled=M._scaling_on(r.signal)).contracts) for r in rowsq)
        out["qqq"] = sorted({r.contracts for r in rowsq})
        # the fire: N posted, nothing computed (the count read included), the staged note logged
        mf = staged(spx)
        T0 = AF.A.T0
        end = int(T0 // 60) * 60 + 60.0
        ev = []
        EE._RESTING = AF.Tracing(ev)
        undo = AF.spy_on(ev)
        extra = []
        for mod, fn in ((BF, "count_for"), (RM, "box_count_sizing"), (M, "_apply_box_count")):
            real = getattr(mod, fn)

            def mk(real=real, tag=f"{mod.__name__}.{fn}"):
                def spy(*a, **k):
                    ev.append(tag)
                    return real(*a, **k)
                return spy
            extra.append((mod, fn, real))
            setattr(mod, fn, mk())
        cap = _Cap()
        M.logger.addHandler(cap)
        freeze(spx)
        undo_resend = AF.resend_at_post()                       # r208: the stream resends at the post
        real_ptr = RP.pointer_1m if hasattr(RP, "pointer_1m") else None
        if real_ptr is not None:                                # r209: the candle path (check_armed_fire v5.6's F1-F15)
            RP.pointer_1m = lambda *a, **k: None
        try:
            AF.setup_clock(end + 0.6)
            rec = RP.fire_armed(now=end + 0.6, reader=AF.bar(336.05))
        finally:
            if real_ptr is not None:
                RP.pointer_1m = real_ptr
            undo_resend()
            undo()
            for mod, fn, real in extra:
                setattr(mod, fn, real)
            M.logger.removeHandler(cap)
            tr = EE._RESTING
            EE._RESTING = dict(tr)
            BF.reset()
        rs = list(EE._RESTING.values())
        before = ev[:ev.index("POST")] if "POST" in ev else ev
        notes = [m for m in cap.msgs if "box count" in m and "(armed row, staged)" in m]
        okf = (rec is not None and "POST" in ev and before == AF.CAP_READ and len(rs) == 1 and rs[0].contracts == 1
               and len(notes) == 1)
        out["fire"] = (rec is not None, before, [x.contracts for x in rs], notes)
        return bool(ok1 and okt and ok2 and okq and okf), f"{out}"
    finally:
        M.get_risk_manager = real_grm
        RP.ARMED_ROW_LEAD = real_lead
        AF.LE.rest_quote = real_rest
        AF.fresh_engine_state()
        BF.reset()


def _drive_dispatch(flags, halted):
    """check_cap_all C5's harness: the REAL attempt_new_entry at 11:01 on a paper box with `flags` frozen, the risk manager
    halted or not, PARK's door / the Runaway stager / the entry funnel intercepted. -> (calls, error)."""
    import main as MN
    from utils import time_utils as TU
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")

    class _MS:
        adx, trend_direction, structure_sequence = 20.0, "NEUTRAL", ""

    class _Ch:
        calls, puts, spot = [], [], 6800.0

    calls = []
    o = (MN._attempt_park, MN._attempt_ogap, MN.get_risk_manager, MN._stage_runaway_armed, MN._execute_entry_signal)
    MN._attempt_park = lambda ctx, ms, state, chain=None: calls.append(("park", chain is not None))
    MN._attempt_ogap = lambda ctx, ms, state, chain=None: None
    MN._stage_runaway_armed = lambda *a, **k: calls.append(("stage", True))
    MN._execute_entry_signal = lambda *a, **k: calls.append(("entry", True))
    real_rm = o[2]()

    class _RM:
        def __getattr__(self, n):
            return getattr(real_rm, n)

        def is_halted(self):
            return halted
    MN.get_risk_manager = lambda *a, **k: _RM()
    st = MN.BotState()
    st.paper_trading = True
    pin = datetime(2026, 12, 16, 11, 1, 5, tzinfo=ET)
    real = {"now_et": TU.now_et, "now_utc": TU.now_utc}
    fake = {"now_et": lambda: pin, "now_utc": lambda: pin.astimezone(timezone.utc)}
    sw = [(m, n) for m in list(sys.modules.values()) for n in real
          if m is not None and getattr(m, n, None) is real[n]]
    for m, n in sw:
        setattr(m, n, fake[n])
    freeze(flags)
    err = ""
    try:
        MN.attempt_new_entry({"price": 6800.0, "chain": _Ch(), "macro": {}, "symbol": "SPX"}, _MS(), st)
    except Exception as e:                                      # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    finally:
        (MN._attempt_park, MN._attempt_ogap, MN.get_risk_manager, MN._stage_runaway_armed,
         MN._execute_entry_signal) = o
        for m, n in sw:
            setattr(m, n, real[n])
        BF.reset()
    return calls, err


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
