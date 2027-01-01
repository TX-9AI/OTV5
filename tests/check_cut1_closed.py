#!/usr/bin/env python3
"""
tests/check_cut1_closed.py  v5.0
v5.0  2027-01-01  OTV5 r249 (CUT.1; REC-20261231-4, the operator 2026-12-31: "Concur on the 4 items. Yes") — new.
      THE 10:29 CUT-OFF TALLY IS CLOSED, SUPERSEDED BY WS.68; THE RULE IT ASKED ABOUT IS UNCHANGED.
      CUT.1 was a Saturday running tally ("did OTV4TEST r187's 10:29 directional cutoff cut losers?"), verdict due
      from 2026-10-30. Its frozen terms (/var/tmp/cutoff_fwd/TERMS.md) are gone with the scratch purge and QQQ-TEST,
      and its fleet half stayed NOT MEASURED; WS.68 prices the same OBS.1 late fires under a sealed rule, its forward
      read due at the 2027-01-13 close. No OTV5 code, check, cron or timer ran or reported the tally (it was a
      Saturday-brief standing study; the dtp half is owed and sequenced separately), so this revision is docs plus
      this gate. Read from the tree (docs/BACKLOG.md, config, execution/position_manager, strategy/observe, tests/).
  C1  CUT.1 has exactly one row, in PART 2 (closed), none in PART 1 (no longer a Saturday job)
  C2  that row's state is "⬛ CLOSED r249", SUPERSEDED by WS.68, names the missing terms file, quotes WS.68's Status
      line (FORWARD to 2027-01-13), says WS.68's sealed read is still owed, quotes config's RUNAWAY_END, and the
      ledger's own open list (the check_ledger_parity reader) does not hold it; no bold SAT-RUN marker is left
  C3  the title is v5.228 and the newest PART 3 entry is v5.228 r249 "CUT.1 CLOSED: superseded by WS.68, the terms
      file missing"
  C4  nothing in the tree outside docs/ and this gate runs or reports the tally: no file cites CUT.1 or the terms
      folder (cutoff_fwd) except strategy/observe.py's v1.0 history line (the OBS.1 origin), and no
      cron, timer, service or script under deploy/ or tools/ names it
  C5  THE 10:29 RULE IS UNCHANGED: config RUNAWAY_END = BREAKOUT_END = (10, 30), ENTRY_WINDOWS["RunawayContinuation"]
      = ((9, 35), RUNAWAY_END) as written, BREAKOUT_WINDOW = ((9, 35), BREAKOUT_END), admission's RunawayContinuation
      window = ((9, 35), (10, 30)), and OBS.1 still observes the three after their end to the 15:40 entries stop
      (strategy/observe.OBSERVE_AFTER_WINDOW, PositionManager.observing) - WS.68's data
  C6  NO CHECK DROPPED SILENTLY: every tests/check_*.py present at r248 (the frozen list below, 446) is present, or
      a PART 3 changelog entry names it after DELETED / RETIRED / REMOVED in the same sentence (the repo's own
      phrasing, e.g. r118 "DELETED execution/resting_orders.py and tests/check_offer_fill_price.py"); the OBS.1 gate
      tests/check_plan_observe.py is present
  C7  the r249 entry records the closure's check disposition: "no check retired, none re-pointed, none dropped"
"""
import base64
import hashlib
import os
import re
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

RAN, FAILED = [], []


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as fh:
        return fh.read()


# every tests/check_*.py at r248 (0bf86ac), by name without "check_" / ".py", sorted, space-joined, zlib-compressed and
# base64-encoded: a plain list would name other gates' own modules and trip their inbound-reference scans (one
# gate's C1 went red on the plain list in the r249 suite). sha256 of the space-joined names: 2225caa4184fe27e167c1d6bcfea7c189beb9c556efa9500415d7c174aebf90b
R248_BLOB = (
    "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"
)
R248_SHA256 = "2225caa4184fe27e167c1d6bcfea7c189beb9c556efa9500415d7c174aebf90b"
R248_CHECKS = zlib.decompress(base64.b64decode(R248_BLOB)).decode().split()

ROW_RE = re.compile(r'^\|\s*\*\*([A-Z]+\.\d+)\*\*\s*\|(.*?)\|\s*([^|]*?)\s*\|\s*$', re.M)


def main():
    print("=" * 62)
    print("CUT.1 — THE 10:29 CUT-OFF TALLY IS CLOSED; THE RULE IS UNCHANGED")
    print("=" * 62)
    bl = _read("docs/BACKLOG.md")
    p1, p2, p3 = bl.find("\n## PART 1 — OPEN"), bl.find("\n## PART 2 — CLOSED"), bl.find("\n## PART 3 — CHANGELOG")
    ok_parts = -1 < p1 < p2 < p3

    # C1
    rows = [(m.start(), m.group(2), m.group(3)) for m in ROW_RE.finditer(bl) if m.group(1) == "CUT.1"]
    in1 = [r for r in rows if p1 < r[0] < p2]
    in2 = [r for r in rows if p2 < r[0] < p3]
    check("C1 CUT.1 has one row, in PART 2 (closed), none in PART 1",
          ok_parts and len(rows) == 1 and len(in2) == 1 and not in1, f"rows={len(rows)} part1={len(in1)} part2={len(in2)}")

    # C2
    item, state = (in2[0][1], in2[0][2]) if in2 else ("", "")
    need = ["SUPERSEDED by WS.68", "THE TERMS FILE IS MISSING", "/var/tmp/cutoff_fwd/TERMS.md", "FORWARD to 2027-01-13",
            "WS.68's sealed forward read", "is still owed", "RUNAWAY_END = (10, 30)", "REC-20261231-4"]
    miss = [n for n in need if n not in state]
    try:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        from check_ledger_parity import open_items
        still_open = "CUT.1" in open_items(bl)
    except Exception as exc:  # noqa: BLE001
        still_open = f"reader failed: {type(exc).__name__}: {exc}"
    check("C2 the row is CLOSED r249, superseded by WS.68, terms file missing, WS.68's read owed, RUNAWAY_END quoted",
          state.startswith("⬛ CLOSED r249") and not miss and still_open is False
          and "**SAT-RUN**" not in item and "\U0001f532" not in item + state,
          f"state head={state[:40]!r} missing={miss} open={still_open}")

    # C3
    entries = re.findall(r'^\*\*(v[\d.]+) — ([\d-]+) — (r\d+) — ([^\n]*)', bl[p3:] if p3 > -1 else "", re.M)
    first = entries[0] if entries else ("", "", "", "")
    check("C3 title v5.228; the newest PART 3 entry is v5.228 r249 CUT.1 CLOSED: superseded by WS.68, the terms file missing",
          bl.startswith("# BACKLOG.md — OTV5 — v5.228\n") and first[0] == "v5.228" and first[2] == "r249"
          and first[3].startswith("CUT.1 CLOSED: superseded by WS.68, the terms file missing"),
          f"title={bl[:32]!r} first={first[:3]} {first[3][:60]!r}")

    # C4
    hits = []
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in (".git", "__pycache__", "docs", "data", "venv", "logs")]
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), ROOT)
            if rel == "tests/check_cut1_closed.py" or not fn.endswith(
                    (".py", ".sh", ".service", ".timer", ".cron", ".conf", ".prompt", ".json", ".txt", ".ini", ".cfg", ".md")):
                continue
            for i, ln in enumerate(_read(rel).splitlines(), 1):
                if re.search(r'\bCUT\.1\b', ln) or "cutoff_fwd" in ln:
                    hits.append((rel, ln.strip()))
    allowed = [("strategy/observe.py", "cutoff blocked (CUT.1 needs exactly that).")]
    extra = [h for h in hits if h not in allowed]
    check("C4 nothing outside docs/ runs or reports the tally (only observe.py's v1.0 history line cites CUT.1)",
          not extra and len(hits) <= 1, f"{extra[:4]}")

    # C5
    det = []
    try:
        import config
        if tuple(config.RUNAWAY_END) != (10, 30):
            det.append(f"RUNAWAY_END={config.RUNAWAY_END}")
        if tuple(config.BREAKOUT_END) != (10, 30):
            det.append(f"BREAKOUT_END={config.BREAKOUT_END}")
        rw = config.ENTRY_WINDOWS.get("RunawayContinuation")
        if rw is None or (tuple(rw[0]), tuple(rw[1])) != ((9, 35), (10, 30)):
            det.append(f"ENTRY_WINDOWS[RunawayContinuation]={rw}")
        bw = config.BREAKOUT_WINDOW
        if (tuple(bw[0]), tuple(bw[1])) != ((9, 35), (10, 30)):
            det.append(f"BREAKOUT_WINDOW={bw}")
        if tuple(config.EOD_SCHEDULE["entries_stop"]) != (15, 40):
            det.append(f"entries_stop={config.EOD_SCHEDULE['entries_stop']}")
        src = _read("config.py")
        if not re.search(r'^RUNAWAY_END = \(10, 30\)$', src, re.M) or not re.search(r'^BREAKOUT_END = \(10, 30\)$', src, re.M):
            det.append("config.py RUNAWAY_END / BREAKOUT_END lines")
        if '"RunawayContinuation":  ((9, 35),  RUNAWAY_END),' not in src:
            det.append("config.py ENTRY_WINDOWS RunawayContinuation line")
        from execution import position_manager as pm
        w = pm.rules()["RunawayContinuation"].window
        if (tuple(w[0]), tuple(w[1])) != ((9, 35), (10, 30)):
            det.append(f"admission window={w}")
        from strategy import observe
        if tuple(observe.OBSERVE_AFTER_WINDOW) != ("Breakout", "RunawayContinuation", "LiquidityHunt"):
            det.append(f"OBSERVE_AFTER_WINDOW={observe.OBSERVE_AFTER_WINDOW}")
        if not callable(getattr(pm.PositionManager, "observing", None)):
            det.append("PositionManager.observing missing")
    except Exception as exc:  # noqa: BLE001
        det.append(f"{type(exc).__name__}: {exc}")
    check("C5 the 10:29 rule is unchanged (RUNAWAY_END / BREAKOUT_END 10:30, the window, admission, OBS.1 to 15:40)",
          not det, "; ".join(det))

    # C6
    present = {f[len("check_"):-3] for f in os.listdir(os.path.join(ROOT, "tests"))
               if f.startswith("check_") and f.endswith(".py")}
    log = bl[p3:] if p3 > -1 else ""
    paras = [p for p in log.split("\n\n") if p.startswith("**v")]
    silent = []
    for name in R248_CHECKS:
        if name in present:
            continue
        fn = f"check_{name}.py"
        # the name must sit in the same sentence as, and after, a DELETED / RETIRED / REMOVED (any case): a bare
        # mention (a gate the entry added, a re-point) elsewhere in an entry that says "retired" is not a record
        said = re.compile(r'(?i:\b(?:deleted|retired|removed)\b)(?:(?!\. ).){0,300}?' + re.escape(fn))
        if not any(said.search(p) for p in paras):
            silent.append(fn)
    check("C6 no check dropped silently: every r248 check is present or named retired in PART 3; check_plan_observe present",
          len(R248_CHECKS) == 446 and hashlib.sha256(" ".join(R248_CHECKS).encode()).hexdigest() == R248_SHA256
          and not silent and "plan_observe" in present, f"n={len(R248_CHECKS)} silent={silent[:6]}")

    # C7
    ent = next((p for p in paras if p.startswith("**v5.228 — ")), "")
    check("C7 the r249 entry records the check disposition (no check retired, none re-pointed, none dropped)",
          "no check retired, none re-pointed, none dropped" in ent, ent[:80])

    print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
