#!/usr/bin/env python3
"""tests/check_land_interpreter.py — v5.0
v5.0  2026-12-27  OTV5 r237 (CHK.11; REC-20261216-4) — EVERY PYTHON tools/land.sh RUNS IS THE CONTROL VENV.
      land.sh v5.6 ran the env-doc generator, every CHECK, both map generators and check_land_discipline as bare
      `python3`, whatever the caller's PATH resolved (the dtp venv from a login shell, /usr/bin/python3 without numpy /
      pytz / tzdata from a non-login one). v5.7 pins LAND_PY=/home/ubuntu/day_trader_pro/venv/bin/python, as dtp's
      lander does since v1.22 (dtp r611, CHK.9), and refuses before any extract when it is missing.
  I1  a CHECK that exits 3 unless it runs inside a venv LANDS with PATH=/usr/bin:/bin (python3 = /usr/bin/python3)
  I2  no non-comment lander line runs bare python3, and the env-doc generator, the FILE / WRITE map generators and the
      tree's own discipline checker each ran inside the venv in I1's land
  I3  LAND_PY pointing at a missing interpreter REFUSES ("THE LAND INTERPRETER IS MISSING"), nothing extracted, HEAD and
      origin untouched
  I4  the fixture bites: land.sh v5.6's bare `python3 "$chk"` restored on the CHECK line refuses I1's world
  I5  OTV5's LAND_PY is the very path dtp's lander pins (control parity; read from ~/day_trader_pro/tools/land.sh)
Born red on r236 (land.sh v5.6) at I1-I5 (I3 and I4 find no v5.7 line to mutate there).
SAFETY: every land runs in a throwaway HOME with its own bare origin; the lander under test resolves only the scratch
repo (its REPO markers exist nowhere else) and the run is refused if it names any other.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAND = os.path.join(ROOT, "tools", "land.sh")
VENV_PY = "/home/ubuntu/day_trader_pro/venv/bin/python"
FAILED, RAN = [], []

SPEC = """REPO   .landint_a .landint_b
BASE   @SHA@
REV    rINT
DESC   an interpreter gate fixture, never landed
POS    payload.txt|NEWCONTENT
CHECK  tests/check_venv.py
"""
_INVENV = "import sys\nIN_VENV = sys.prefix != sys.base_prefix\n"
_MARK = ("import os, sys\nopen(os.path.join(os.environ['HOME'], %r), 'w')"
         ".write('venv' if sys.prefix != sys.base_prefix else 'bare')\n")


def check(name, ok, detail=""):
    RAN.append(name)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _world(lander_text):
    root = tempfile.mkdtemp(prefix="landint-")
    home = os.path.join(root, "home")
    os.makedirs(home)
    bare = os.path.join(root, "origin.git")
    subprocess.run(["git", "init", "--bare", "-q", bare], check=True)
    repo = os.path.join(home, "target")
    subprocess.run(["git", "clone", "-q", bare, repo], check=True, stderr=subprocess.DEVNULL)
    _git(repo, "config", "user.email", "gate@local")
    _git(repo, "config", "user.name", "gate")
    for m in (".landint_a", ".landint_b"):
        open(os.path.join(repo, m), "w").write("marker\n")
    os.makedirs(os.path.join(repo, "tests"))
    os.makedirs(os.path.join(repo, "tools"))
    os.makedirs(os.path.join(repo, "docs"))
    open(os.path.join(repo, "tracked.txt"), "w").write("OLDCONTENT\n")
    open(os.path.join(repo, "tests", "check_venv.py"), "w").write(_INVENV + "sys.exit(0 if IN_VENV else 3)\n")
    open(os.path.join(repo, "tests", "gen_env_doc.py"), "w").write(
        _MARK % "gen_env" + "open(os.path.join('docs', 'ENV.md'), 'w').write('ENV\\n')\n")
    open(os.path.join(repo, "tests", "gen_file_map.py"), "w").write(_MARK % "gen_file")
    open(os.path.join(repo, "tests", "gen_write_map.py"), "w").write(_MARK % "gen_write")
    open(os.path.join(repo, "tools", "check_land_discipline.py"), "w").write(_MARK % "discipline")
    open(os.path.join(repo, "docs", "GENESIS.md"), "w").write("# ledger\n\n| rev | what |\n|---|---|\n")
    open(os.path.join(repo, "docs", "ENV.md"), "w").write("STALE\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    _git(repo, "branch", "--set-upstream-to=origin/master")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    stage = os.path.join(root, "stage")
    half = os.path.join(stage, "half")
    os.makedirs(half)
    open(os.path.join(stage, "land.sh"), "w", encoding="utf-8").write(lander_text)
    open(os.path.join(half, "payload.txt"), "w").write("NEWCONTENT\n")
    open(os.path.join(half, "land.spec"), "w").write(SPEC.replace("@SHA@", sha))
    return root, home, repo, bare, stage, sha


def _land(lander_text):
    root, home, repo, bare, stage, sha = _world(lander_text)
    env = {k: v for k, v in os.environ.items()
           if k not in ("LAND_ARCHIVE", "LAND_STAGE", "VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME")
           and not k.startswith("GIT_")}
    env.update(HOME=home, PATH="/usr/bin:/bin")
    r = subprocess.run(["bash", os.path.join(stage, "land.sh"), "half"], capture_output=True, text=True, env=env,
                       cwd=root, timeout=300)
    out = r.stdout + r.stderr
    resolved = [l.split("repo:")[1].strip() for l in out.splitlines() if "repo:" in l]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    origin = subprocess.run(["git", "rev-parse", "master"], cwd=bare, capture_output=True, text=True).stdout.strip()
    marks = {}
    for m in ("gen_env", "gen_file", "gen_write", "discipline"):
        p = os.path.join(home, m)
        marks[m] = open(p).read() if os.path.exists(p) else "not run"
    payload = os.path.exists(os.path.join(repo, "payload.txt"))
    shutil.rmtree(root, ignore_errors=True)
    return dict(rc=r.returncode, out=out, sha=sha, head=head, origin=origin, marks=marks, payload=payload,
                resolved=resolved)


def main():
    print("check_land_interpreter")
    if not os.access(VENV_PY, os.X_OK):
        print(f"NOT RUN - the control venv {VENV_PY} is absent (this gate runs where the lander runs: control)")
        return 2
    src = open(LAND, encoding="utf-8").read()

    r1 = _land(src)
    if r1["resolved"] and not all("landint-" in p for p in r1["resolved"]):
        print(f"  RED — ABORTING: the lander resolved a repo outside the sandbox: {r1['resolved']}")
        return 1
    check("I1 a CHECK that fails outside a venv LANDS with PATH=/usr/bin:/bin (the CHECK ran under LAND_PY)",
          r1["rc"] == 0 and "check: tests/check_venv.py PASS" in r1["out"] and r1["head"] != r1["sha"]
          and r1["origin"] == r1["head"], f"rc={r1['rc']} {r1['out'][-300:]}")

    code = [l for l in src.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    bare = [l.strip()[:90] for l in code if re.search(r'(^|[\s(;&|])python3(\s|$)', l)]
    check("I2 no lander line runs bare python3; the env doc, both maps and the discipline checker ran in the venv",
          not bare and all(v == "venv" for v in r1["marks"].values()), f"bare={bare[:3]} marks={r1['marks']}")

    m3 = src.replace("\nLAND_PY=" + VENV_PY + "\n", "\nLAND_PY=/nonexistent/venv/bin/python\n", 1)
    r3 = _land(m3) if m3 != src else {}
    check("I3 a missing LAND_PY REFUSES before any extract (THE LAND INTERPRETER IS MISSING), HEAD and origin untouched",
          m3 != src and r3["rc"] != 0 and "THE LAND INTERPRETER IS MISSING" in r3["out"] and r3["head"] == r3["sha"]
          and r3["origin"] == r3["sha"] and not r3["payload"],
          f"mutated={m3 != src} {({k: v for k, v in r3.items() if k != 'out'})} {r3.get('out', '')[-200:]}")

    m4 = src.replace('"$LAND_PY" "$chk" </dev/null )', 'python3 "$chk" </dev/null )', 1)
    r4 = _land(m4) if m4 != src else {}
    check("I4 the fixture bites: v5.6's bare python3 on the CHECK line refuses I1's world (CHECK FAILED, HEAD untouched)",
          m4 != src and r4["rc"] != 0 and "CHECK FAILED: tests/check_venv.py" in r4["out"] and r4["head"] == r4["sha"],
          f"mutated={m4 != src} rc={r4.get('rc')}")

    dtp = os.path.join(os.path.expanduser("~"), "day_trader_pro", "tools", "land.sh")
    ours = re.findall(r"(?m)^LAND_PY=(\S+)$", src)
    theirs = re.findall(r"(?m)^LAND_PY=(\S+)$", open(dtp, encoding="utf-8").read()) if os.path.exists(dtp) else None
    check("I5 OTV5's LAND_PY is the one path dtp's lander pins (control parity)",
          ours == [VENV_PY] and (theirs is None or theirs == ours), f"ours={ours} dtp={theirs}")

    print()
    if FAILED:
        print(f"RED — {len(FAILED)} of {len(RAN)} failed: {', '.join(FAILED)}")
        return 1
    print(f"GREEN — {len(RAN)} checks: every python the lander runs is the control venv (I1-I5)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
