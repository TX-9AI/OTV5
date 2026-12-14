#!/usr/bin/env python3
"""
tests/check_doc_strip.py  v5.0
v5.0  2026-12-13  OTV5 r197 (HYG.2 + HYG.30) — new. Docs and deploy hygiene, no code path changes.
  H1  HYG.2 (REC-20261207-3): docs/ROADMAP.md, docs/INHERITED_FINDINGS.md and docs/VISION.md (mainline history) are gone
      and stay gone (docs/PORT_STATE.md went at r7); docs/HANDOFF.md STAYS - it is the box agent's standing brief
      (tools/claude_boot.py DEFAULT_BRIEF)
  H2  no python file names a removed doc as a path string (an exact "X.md" / ".../docs/X.md" literal), so nothing
      reads one
  H3  HYG.30 (REC-20261203-5): deploy/candle-feed.service (its .env never written) and deploy/install_candle_feed.sh
      (no caller) are gone; setup_ec2.sh's heredoc is the ONE form of the unit - the only file that writes
      /etc/systemd/system/candle-feed.service - and it execs `python -m data.candle_feed`
Born red on r196 at H1 and H3.
Run:  python3 tests/check_doc_strip.py
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILED, RAN = [], []
GONE = ("ROADMAP.md", "INHERITED_FINDINGS.md", "VISION.md", "PORT_STATE.md")


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def walk(exts):
    for dp, dn, fs in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "venv", ".venv", "data")]
        for f in fs:
            if f.endswith(exts):
                yield os.path.join(dp, f)


present = [g for g in GONE if os.path.exists(os.path.join(ROOT, "docs", g))]
cb = open(os.path.join(ROOT, "tools", "claude_boot.py")).read()
check("H1 ROADMAP / INHERITED_FINDINGS / VISION / PORT_STATE are gone; HANDOFF.md stays (claude_boot's DEFAULT_BRIEF)",
      not present and os.path.exists(os.path.join(ROOT, "docs", "HANDOFF.md"))
      and 'DEFAULT_BRIEF = os.path.join(_root, "docs", "HANDOFF.md")' in cb, f"present={present}")

hits = []
for p in walk((".py",)):
    if os.path.basename(p) == "check_doc_strip.py":
        continue
    try:
        tree = ast.parse(open(p, encoding="utf-8", errors="ignore").read())
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            v = n.value.strip()
            if any(v == g or v.endswith("/" + g) or v == g[:-3] for g in GONE[:3]):
                hits.append((os.path.relpath(p, ROOT), v))
check("H2 no python file names a removed doc as a path string", not hits, f"{hits[:5]}")

gone = [p for p in ("deploy/candle-feed.service", "deploy/install_candle_feed.sh") if os.path.exists(os.path.join(ROOT, p))]
writers = []
for p in walk((".sh", ".py", ".service")):
    if os.path.basename(p) == "check_doc_strip.py" or "/tests/" in p:
        continue
    s = open(p, encoding="utf-8", errors="ignore").read()
    if "tee /etc/systemd/system/candle-feed.service" in s or "cp deploy/candle-feed.service" in s:
        writers.append(os.path.relpath(p, ROOT))
se = open(os.path.join(ROOT, "setup_ec2.sh")).read()
i = se.find("tee /etc/systemd/system/candle-feed.service > /dev/null << FEEDEOF")
unit = se[i:se.find("\nFEEDEOF", i)] if i >= 0 else ""
check("H3 the two dead unit forms are gone; setup_ec2.sh's heredoc is the only writer and execs -m data.candle_feed",
      not gone and writers == ["setup_ec2.sh"] and "ExecStart=${VENV}/bin/python -m data.candle_feed" in unit,
      f"gone={gone} writers={writers}")

print("\n%s — %d checks, %d failed" % ("GREEN" if not FAILED else "RED", len(RAN), len(FAILED)))
sys.exit(1 if FAILED else 0)
