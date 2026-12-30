#!/usr/bin/env python3
"""
tests/check_runaway_no_pin.py  v5.1
v5.1  2026-12-30  OTV5 r245 (PARK.11 CONT) — N6 RE-POINTED, NOT WEAKENED (WA section 38.4): _execute_entry_signal gains r245's
      3-line PARK size block (R245_EES: _apply_park_cont_size after the box count, PARK only); like r213's lines it is
      removed before hashing, so the r211 digest 269dac887f60982b still pins every other line. Every other check unchanged.
v5.0  2026-12-22  OTV5 r213 (RUNW.3) — NEW. THE PIN-PROXIMITY GATE NO LONGER REFUSES A RUNAWAY ENTRY. The operator
      2026-12-21: "If it's inconclusive, I'd lean towards disabling it for a runaway at the open." The L-113 study
      (PIN_PULL_TOD_L113_20261221, sealed holdout read once) found no first-hour pull toward the pin: pooled -0.013 ATR,
      CI90 [-0.065, +0.039]. Runaway's entry window (09:35-10:29) is all "at the open", so the gate is retired for
      Runaway outright, no time-of-day split. Where the old gate would have refused, ONE INFO audit line
      "[pin] would-refuse (gate retired for Runaway r213) prox=..." - no journal row, no counterfactual, no score.

Driven on the REAL main (and, for the ARMED matrix, check_armed_matrix's scratch store, the REAL plan, strategy and
main._stage_runaway_armed, as check_armed_fire does). The pin context: a PINNING regime with the pin AT the price
(0 EM away, inside PIN_PROXIMITY_MIN_FRAC) - pin_proximity_verdict refuses it.
  N1  ARMED MATRIX: a Runaway matrix staged in pin proximity is ADMITTED (admit_ok True, "admitted"), logs ONE
      would-refuse line, and its fire posts ONE resting order (r211: admit_ok False "pin proximity: ...", the fire HELD)
  N2  ARMED NOTHING ELSE: the same matrix staged with no GEX in the context stages identical rows (S, contract, limit,
      contracts, size_ok, hold reason), the same admission and COMMIT.2 answers, and logs no would-refuse line
  N3  TICK FUNNEL: a Runaway signal through the REAL _execute_entry_signal in pin proximity passes the pin block (it
      reaches the noise-floor read that follows it), logs ONE would-refuse line naming prox=, writes no "[pin] REFUSED"
      line and no pin_proximity journal row
  N4  OUTSIDE THE BAND / TRENDING / UNMEASURABLE: a Runaway signal passes with no would-refuse line
  N5  OTHER STRATEGIES UNCHANGED: Breakout with the pin BEHIND is still REFUSED (the "[pin] REFUSED" line, the
      pin_proximity journal row, never reaches the noise floor) and with the pin AHEAD still ALLOWED (BRK.16); PARK and
      OGAP are not refused, write their PIN_EXEMPT counterfactual row and log no would-refuse line
  N6  NOTHING ELSE CHANGED (source digests, measured on r211 589dfa5): pin_proximity_verdict, pin_ahead_allows,
      _record_pin_counterfactual and _log_only are byte-identical to r211; _execute_entry_signal less its 3-line r213
      branch, and _stage_runaway_armed with its r213 lines put back, are r211's byte for byte
  N7  NOT A KNOB: PIN_RETIRED is the literal tuple ("RunawayContinuation",) in main; no config / env / configure.sh
      name for it; config.PIN_PROXIMITY_ACTIVE still True (the gate stays on for everyone else)
Born red on r211 (589dfa5): N1, N2, N3, N6, N7 (5 of 7; N2 because r211 HOLDS the pinned matrix's rows on
"pin proximity"). N4 / N5 are green on r211 by design: what they pin is unchanged.
Run:  python3 tests/check_runaway_no_pin.py
"""
import ast
import hashlib
import json
import os
import sys
import tempfile
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
_CF = tempfile.mkdtemp(prefix="check_runaway_no_pin.")
os.environ["OT_COUNTERFACTUAL_DIR"] = _CF
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_armed_fire as AF                               # check_armed_matrix's store + clock, the log capture
except SystemExit:
    print("NOT RUN - tests/check_armed_fire could not import")
    sys.exit(2)
A, RP, LE = AF.A, AF.RP, AF.LE
import main as M                                                # noqa: E402
import config as C                                              # noqa: E402
from execution import entry_engine as EE                       # noqa: E402

AUDIT = "[pin] would-refuse (gate retired for Runaway r213)"
R211 = {"pin_proximity_verdict": "372a0dca72dab599", "pin_ahead_allows": "2cfddcacb18d9c86",
        "_record_pin_counterfactual": "2142ab42109d5ef5", "_log_only": "bfc3f3fb082790ee",
        "_execute_entry_signal": "269dac887f60982b", "_stage_runaway_armed": "c770093a048cd460"}
R213_EES = ('    elif PIN_PROXIMITY_ACTIVE and _struct == "long_debit" and signal.strategy_name in PIN_RETIRED:\n'
            '        # r213 (RUNW.3) — the gate retired for Runaway (the operator 2026-12-21; L-113): never refused, one '
            'audit line.\n'
            '        _pin_retired_audit(signal, ctx)\n')
R245_EES = ("    # r245 (PARK.11 CONT) — PARK's size is the plan's: round(OT_RISK_USD / (ask x 100)) on QQQ / equities, EXACTLY 1 on SPX (a\n"
            "    # hard cap the box flag count cannot raise). Applied after the box count, so it is the last word for PARK.\n"
            "    sizing = _apply_park_cont_size(signal, sizing)\n")
R213_STAGE = [('        elif PIN_PROXIMITY_ACTIVE and name in PIN_RETIRED:\n'
               '            _pin_retired_audit(cen.signal, ctx)                # r213 (RUNW.3): the pin gate never '
               'refuses Runaway\n',
               '        elif PIN_PROXIMITY_ACTIVE and name not in PIN_EXEMPT:\n'
               '            _v = pin_proximity_verdict(ctx)\n'
               '            if _v[1] is not None and _v[0] and not pin_ahead_allows(cen.signal, ctx, _v):\n'
               '                why = f"pin proximity: {_v[1]:.3f} EM from pin {_v[3]:g} in a PINNING regime"\n'),
              ("session cap, the afternoon debit cutoff, OBS.1; r213: the pin gate is retired for Runaway - an audit "
               "line), COMMIT.2 as ONE",
               "session cap, the afternoon debit cutoff, OBS.1, the pin-proximity gate on the centre row's signal), "
               "COMMIT.2 as ONE")]


def gx(pin, env="PINNING"):
    return NS(pin_strike=pin, gex_environment=env)


def audits():
    return AF.msgs(AUDIT)


# ── the ARMED matrix ─────────────────────────────────────────────────────────────────────────────────────────────────
def armed_with(extra):
    AF.fresh_engine_state()
    ch, u = A.seed()
    AF.setup_clock(A.T0)
    st = AF.RunawayContinuationStrategy()
    st.generate_signal(orb=A.orb(), atr_pct=0.2, price_now=u, now_et="09:40", chain=ch, df_1m=A.df_1m(A.T0, 335.9))
    m = RP.ARMED.get("RunawayContinuation")
    ctx = {"price": u, "commitment": {"long": {"state": "COMMITTED"}, "short": {"state": "NEUTRAL"}}}
    ctx.update(extra(u))
    if m is not None:
        M._stage_runaway_armed(ctx, None, NS(paper_trading=True))
    return m, ctx, u


def rows_of(m):
    return [(r.S, r.occ, r.limit, r.contracts, r.size_ok, m.hold_reason(r)) for r in m.rows]


def armed_checks():
    real_rest, real_lead = LE.rest_quote, RP.ARMED_ROW_LEAD
    LE.rest_quote = lambda occ, timeout_s=None: (None, "stubbed: no session")
    undo_resend = AF.resend_at_post()
    real_ptr = getattr(RP, "pointer_1m", None)
    if real_ptr is not None:
        RP.pointer_1m = lambda *a, **k: None
    RP.ARMED_ROW_LEAD = 0
    try:
        end = int(A.T0 // 60) * 60 + 60.0
        # N1
        AF.CAP.msgs.clear()
        pinctx = lambda u: {"gex": gx(round(u)), "atm_iv": 0.20}            # noqa: E731
        m, ctx, u = armed_with(pinctx)
        v = M.pin_proximity_verdict(ctx)
        n_aud = len(audits())
        adm = (m.admit_ok, m.admit_why) if m is not None else None
        rows_pin = rows_of(m) if m is not None else None
        c2_pin = (m.commit2_ok, m.commit2_why) if m is not None else None
        AF.setup_clock(end + 0.6)
        rec = RP.fire_armed(now=end + 0.6, reader=AF.bar(336.05))
        rs = list(EE._RESTING.values())
        check("N1 ARMED: a Runaway matrix in pin proximity (PINNING, the pin at the price - the verdict refuses) is "
              "ADMITTED, logs ONE would-refuse line, and its fire posts ONE resting order",
              v[0] is True and v[1] is not None and adm == (True, "admitted") and n_aud == 1
              and rec is not None and not rec.get("held") and len(rs) == 1,
              f"verdict {v} admit {adm} audits {n_aud} rec {rec} resting {len(rs)}")
        # N2
        AF.CAP.msgs.clear()
        m2, ctx2, u2 = armed_with(lambda u: {})
        rows_plain = rows_of(m2) if m2 is not None else None
        check("N2 ARMED NOTHING ELSE: with no GEX in the context the same matrix stages identical rows (S, contract, "
              "limit, contracts, size_ok, hold), admission and COMMIT.2, and no would-refuse line",
              m2 is not None and rows_plain == rows_pin and bool(rows_plain)
              and (m2.admit_ok, m2.admit_why) == adm and (m2.commit2_ok, m2.commit2_why) == c2_pin and not audits(),
              f"rows equal {rows_plain == rows_pin} n {len(rows_plain or [])} admit {(m2 and m2.admit_why)} "
              f"commit {(m2 and m2.commit2_why)} vs {c2_pin} audits {audits()}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        for n in ("N1", "N2"):
            if n not in RAN:
                check(f"{n} (raised)", False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}")
    finally:
        undo_resend()
        if real_ptr is not None:
            RP.pointer_1m = real_ptr
        RP.ARMED_ROW_LEAD = real_lead
        LE.rest_quote = real_rest
        AF.fresh_engine_state()


# ── the tick funnel ──────────────────────────────────────────────────────────────────────────────────────────────────
class Reached(BaseException):
    """raised by the noise-floor read that follows the pin block: the entry got PAST the gate."""


class Journal:
    def __init__(self):
        self.rows = []

    def journal(self, kind, **kw):
        self.rows.append((kind, kw.get("outcome")))

    def signal_ctx(self, s):
        return {}


def funnel(name, ctx, direction="long"):
    """(reached the noise floor, journal rows) for a signal of `name` through the REAL _execute_entry_signal."""
    saved = {k: getattr(M, k) for k in ("_log_only", "get_entry_engine", "_x1_arm", "_freeze_contract",
                                        "_noise_floor_of", "_stamp_vix", "_stamp_adx")}
    real_route = M._router.route

    def nf(df):
        raise Reached()
    M._log_only = lambda s, c: False
    M.get_entry_engine = lambda *a, **k: NS()
    M._x1_arm = M._freeze_contract = M._stamp_vix = M._stamp_adx = lambda *a, **k: None
    M._noise_floor_of = nf
    M._router.route = lambda *a, **k: M._router.PAPER
    sig = NS(strategy_name=name, direction=direction, option_side="call" if direction == "long" else "put",
             is_valid=True, strike=500.0, entry_premium=1.50, underlying_stop=0.0, underlying_entry=500.0,
             contract=None, sizes_on_geometry=False)
    j = Journal()
    reached = False
    try:
        M._execute_entry_signal(sig, ctx, None, NS(paper_trading=True), j, additive=True)
    except Reached:
        reached = True
    finally:
        for k, v in saved.items():
            setattr(M, k, v)
        M._router.route = real_route
    return reached, j.rows


def funnel_checks():
    from analysis.volatility_measures import expected_move_session as em_fn
    px, iv = 500.0, 0.20
    em = em_fn(px, iv)
    near = em * C.PIN_PROXIMITY_MIN_FRAC * 0.5
    far = em * (C.PIN_PROXIMITY_MIN_FRAC + 0.2)
    cx = lambda pin, env="PINNING", p=px, i=iv: {"gex": gx(pin, env), "price": p, "atm_iv": i, "macro": {}}  # noqa: E731
    try:
        # N3
        AF.CAP.msgs.clear()
        v = M.pin_proximity_verdict(cx(px))
        got, rows = funnel("RunawayContinuation", cx(px))
        a = audits()
        check("N3 TICK FUNNEL: a Runaway signal in pin proximity passes the pin block (reaches the noise floor), ONE "
              "would-refuse line naming prox=, no '[pin] REFUSED' line, no pin_proximity journal row",
              v[0] is True and got and len(a) == 1 and "prox=0.000 EM from pin 500" in a[0]
              and not AF.msgs("[pin] REFUSED") and not [r for r in rows if r[1] == "pin_proximity"],
              f"verdict {v} reached {got} audits {a} refused {AF.msgs('[pin] REFUSED')} journal {rows}")
        # N4
        res = {}
        for tag, c in (("outside", cx(px + far)), ("trending", cx(px, "TRENDING")), ("no pin", cx(0)),
                       ("no iv", cx(px, i=0))):
            AF.CAP.msgs.clear()
            got, rows = funnel("RunawayContinuation", c)
            res[tag] = (got, len(audits()), rows)
        check("N4 outside the band / TRENDING / no pin / no IV: a Runaway signal passes with no would-refuse line",
              all(r[0] and r[1] == 0 and not r[2] for r in res.values()), f"{res}")
        # N5
        out = {}
        AF.CAP.msgs.clear()
        got, rows = funnel("Breakout", cx(px - near), "long")                # pin BEHIND a long
        out["brk_behind"] = (got, bool(AF.msgs("[pin] REFUSED Breakout")),
                             [r for r in rows if r[1] == "pin_proximity"], len(audits()))
        AF.CAP.msgs.clear()
        got, rows = funnel("Breakout", cx(px + near), "long")                # pin AHEAD (BRK.16)
        out["brk_ahead"] = (got, bool(AF.msgs("[pin] ALLOWED Breakout")), len(audits()))
        for nm in ("PARK", "OGAP"):
            fp = os.path.join(_CF, "pin_gate.jsonl")
            n0 = sum(1 for _ in open(fp)) if os.path.exists(fp) else 0
            AF.CAP.msgs.clear()
            got, rows = funnel(nm, cx(px))
            rr = [json.loads(x) for x in open(fp)][n0:] if os.path.exists(fp) else []
            out[nm] = (got, bool(AF.msgs(f"[pin] {nm} NOT gated (PIN_EXEMPT)")), len(audits()),
                       [(x.get("strategy"), x.get("would_refuse")) for x in rr])
        ok5 = (out["brk_behind"][0] is False and out["brk_behind"][1] and len(out["brk_behind"][2]) == 1
               and out["brk_behind"][3] == 0
               and out["brk_ahead"] == (True, True, 0)
               and all(out[n][:3] == (True, True, 0) and out[n][3] == [(n, True)] for n in ("PARK", "OGAP")))
        check("N5 OTHER STRATEGIES UNCHANGED: Breakout pin behind REFUSED (line + journal row), pin ahead ALLOWED "
              "(BRK.16); PARK / OGAP not refused, their PIN_EXEMPT counterfactual row written (would_refuse True); "
              "none logs a would-refuse line", ok5, f"{out}")
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        for n in ("N3", "N4", "N5"):
            if n not in RAN:
                check(f"{n} (raised)", False, f"{type(exc).__name__}: {exc} {traceback.format_exc()[-700:]}")


# ── source ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def source_checks():
    path = os.path.join(ROOT, "main.py")
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    seg = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)}
    h = lambda s: hashlib.sha256(s.encode()).hexdigest()[:16]               # noqa: E731
    got = {}
    for fn in ("pin_proximity_verdict", "pin_ahead_allows", "_record_pin_counterfactual", "_log_only"):
        got[fn] = h(seg.get(fn, ""))
    ees = seg.get("_execute_entry_signal", "")
    if ees.count(R245_EES) == 1:                                            # r245: the PARK size block, PARK only
        ees = ees.replace(R245_EES, "", 1)
    got["_execute_entry_signal"] = h(ees.replace(R213_EES, "", 1)) if ees.count(R213_EES) == 1 else "no r213 branch"
    stg = seg.get("_stage_runaway_armed", "")
    if all(stg.count(new) == 1 for new, _ in R213_STAGE):
        for new, old in R213_STAGE:
            stg = stg.replace(new, old, 1)
        got["_stage_runaway_armed"] = h(stg)
    else:
        got["_stage_runaway_armed"] = "no r213 lines"
    bad = {k: (got.get(k), v) for k, v in R211.items() if got.get(k) != v}
    check("N6 NOTHING ELSE CHANGED: the pin verdict, BRK.16's lift, the PIN_EXEMPT counterfactual and _log_only are "
          "r211's byte for byte; _execute_entry_signal / _stage_runaway_armed differ from r211 only by r213's lines",
          not bad, f"{bad}")
    assigns = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            assigns[n.targets[0].id] = n.value
    pr = assigns.get("PIN_RETIRED")
    lit = None
    try:
        lit = ast.literal_eval(pr) if pr is not None else None
    except ValueError:
        lit = "not a literal"
    names = []
    for f in ("config.py", "configure.sh", "deploy/configure.sh"):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            t = open(p, encoding="utf-8", errors="replace").read()
            names += [f"{f}:{w}" for w in ("PIN_RETIRED", "PIN_RETIRE", "RUNAWAY_PIN", "OT_PIN_RETIRED") if w in t]
    env_read = [w for w in ("OT_PIN_RETIRED", "OT_RUNAWAY_PIN") if w in src]
    check("N7 NOT A KNOB: PIN_RETIRED is the literal ('RunawayContinuation',) in main; no config / env / configure.sh "
          "name; config.PIN_PROXIMITY_ACTIVE still True",
          lit == ("RunawayContinuation",) and not names and not env_read and C.PIN_PROXIMITY_ACTIVE is True
          and getattr(M, "PIN_EXEMPT", None) == ("PARK", "OGAP"),
          f"PIN_RETIRED {lit} names {names} env {env_read} active {C.PIN_PROXIMITY_ACTIVE} exempt "
          f"{getattr(M, 'PIN_EXEMPT', None)}")


def main():
    armed_checks()
    funnel_checks()
    source_checks()
    print()
    if FAILED:
        print(f"RED — {len(FAILED)} of {len(RAN)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
