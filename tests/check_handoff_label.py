#!/usr/bin/env python3
"""
tests/check_handoff_label.py  v5.0
v5.0  2026-12-24  OTV5 r222 (LABEL.2; REC-20261125-8; label only) — new. THE REJECTED-POOL HANDOFF EXIT KEEPS ITS RULE AND
      PREFIX AND NO LONGER NAMES THE RETIRED SWEEP. The operator's 2026-09-08 design keeps the handoff; only "— sweep owns
      it" (the sweep went at r76, the Hunt at r153) was wrong. Replaces the parked r180 removal (handoff_off).
  K1  DRIVEN: ExitEngine._rejected_handoff (the real helper, a stub derived store answering latest_rejection as the real
      query does) on a long with a resistance pool REJECTED beyond its entry after it -> "handoff: pool 101.50 (prev_day)
      REJECTED on close (shallow pierce 0.01%, bar x) — the move reversed at the pool: exit (the 09-08 handoff)" exactly;
      no "sweep" in it; a short mirrors on a support pool below its entry
  K2  THE RULE IS KEPT: a pool not beyond the entry, an older rejection, or no rejection -> "" (no exit); _evaluate_orb
      still asks _rejected_handoff after the Hunt's target check and before the r190 structure exit, and still exits
      with it ("HANDOFF:" log line)
  K3  EVERY READER SEES THE SAME CLASS: lead_matrix.is_stop_reason False (STOP_EXCLUDE "handoff"), the live floor-class
      prefixes still carry "handoff:", query.py's reason bucket and the key vocabulary still key on "handoff", and the
      new reason classifies exactly as the old one did in each
  K4  no live code string says "sweep owns" any more (module changelog docstrings excepted: history); PLAN_SPEC's r3 exit
      list names the new label; no env / config / configure.sh key
Red on r221 (the reason still ends "— sweep owns it").
Run:  python3 tests/check_handoff_label.py
"""
import ast
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_S = tempfile.mkdtemp(prefix="chk_holabel_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_LOG_FILE", "bot.log"),
               ("OT_WAREHOUSE_STATE", "ws"), ("OT_PLAN_STATES_FILE", "ps.json")):
    os.environ[_k] = os.path.join(_S, _v)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
FAILED = []
LABEL = "— the move reversed at the pool: exit (the 09-08 handoff)"
OLD = "— sweep owns it"
ENTRY_EPOCH = 1792764000.0


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


class _Store:
    def __init__(self, rows):
        self.rows = rows

    def latest_rejection(self, sym, since, kind=None):
        hit = [r for r in self.rows if r["ts"] >= float(since) and (kind is None or r["kind"] == kind)]
        return max(hit, key=lambda r: r["ts"]) if hit else None


def _row(ts, price, kind="resistance"):
    return {"ts": ts, "price": price, "kind": kind, "provenance": "prev_day", "depth": "shallow",
            "pierce_pct": 0.0001, "bar_ts": "x"}


def main():
    import data.derived_store as DS
    from execution.exit_engine import ExitEngine
    from execution import lead_matrix as LM

    class _Self:
        _entry_epoch = staticmethod(ExitEngine._entry_epoch)

    def run(rec, rows, direction):
        orig = DS.get_derived_store
        DS.get_derived_store = lambda *a, **k: _Store(rows)
        try:
            return ExitEngine._rejected_handoff(_Self(), rec, direction)
        finally:
            DS.get_derived_store = orig

    base = {"trade_id": "t1", "underlying_entry": 100.0, "entry_time": ENTRY_EPOCH}
    lng = run(dict(base), [_row(ENTRY_EPOCH + 300, 101.5)], "long")
    sht = run(dict(base), [_row(ENTRY_EPOCH + 300, 98.25, "support")], "short")
    want = f"handoff: pool 101.50 (prev_day) REJECTED on close (shallow pierce 0.01%, bar x) {LABEL}"
    check("K1 the handoff reason keeps its prefix and fields and ends with the new label; no 'sweep'; a short mirrors",
          lng == want and "sweep" not in lng.lower() and sht.startswith("handoff: pool 98.25") and sht.endswith(LABEL),
          f"long {lng!r} short {sht!r}")

    k2a = run(dict(base), [_row(ENTRY_EPOCH + 300, 99.5)], "long")            # not beyond the entry
    k2b = run(dict(base), [_row(ENTRY_EPOCH - 300, 101.5)], "long")           # before the entry
    k2c = run(dict(base), [], "long")
    src = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    i_hunt = src.find("_ht = self._hunt_at_target(record, df_1m)")
    i_ho = src.find("_ho = self._rejected_handoff(record, direction)")
    i_st = src.find("# ── r190 (STRUCTURE.1) — the Runaway exits on a completed 5m close through its structure line")
    blk = src[i_ho:i_st]
    check("K2 the rule is kept: not beyond / older / none -> no exit; _evaluate_orb asks it after the Hunt target and "
          "before the structure exit, and exits with it",
          k2a == "" and k2b == "" and k2c == "" and 0 < i_hunt < i_ho < i_st and "decision.should_exit = True" in blk
          and "decision.exit_reason = _ho" in blk and 'logger.info("HANDOFF: %s %s"' in blk,
          f"{k2a!r} {k2b!r} {k2c!r} {i_hunt} {i_ho} {i_st}")

    old = want.replace(LABEL, OLD)
    stop_same = LM.is_stop_reason(lng) is False and LM.is_stop_reason(lng) == LM.is_stop_reason(old)
    floor_ok = '"handoff:"' in src[src.find('"thesis_dead", "runaway_backstop", "handoff:"') - 5:][:80]
    q = open(os.path.join(ROOT, "query.py")).read()
    kv = open(os.path.join(ROOT, "tests", "check_key_vocabulary.py")).read()
    check("K3 every reader classifies the new reason as the old: lead_matrix stop class, the live floor-class prefix "
          "'handoff:', query.py's bucket, the key vocabulary",
          stop_same and floor_ok and '("handoff", "handoff")' in q and '"handoff": "floor"' in kv
          and lng.startswith("handoff:") and old.startswith("handoff:"), f"stop {stop_same} floor {floor_ok}")

    files = subprocess.run(["git", "-C", ROOT, "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    hits = []
    for f in files:
        if f == "tests/check_handoff_label.py":
            continue
        try:
            s = open(os.path.join(ROOT, f)).read()
            tree = ast.parse(s)
        except Exception:                                       # noqa: BLE001
            continue
        doc = tree.body[0] if tree.body and isinstance(tree.body[0], ast.Expr) else None
        for n in ast.walk(tree):
            if n is getattr(doc, "value", None):
                continue
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and "sweep owns" in n.value:
                hits.append(f)
    ps = open(os.path.join(ROOT, "docs", "PLAN_SPEC.md")).read()
    item2 = [ln for ln in ps.splitlines() if ln.startswith("2. **REJECTED handoff**")]
    cfg = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    check("K4 no live code string says 'sweep owns' (module changelogs excepted); PLAN_SPEC's item 2 names the new label; "
          "no env / configure.sh key", not hits and item2 and LABEL in item2[0] and "HANDOFF_LABEL" not in cfg
          and not re.search(r"(environ|getenv)[^\n]*HANDOFF", src), f"hits {sorted(set(hits))} item2 {item2}")
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — the handoff exit stays; its label no longer names the retired sweep")
    return 0


if __name__ == "__main__":
    sys.exit(main())
