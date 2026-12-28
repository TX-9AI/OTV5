#!/usr/bin/env python3
"""tests/check_land_spec_parse.py — v5.4
v5.4  2026-12-27  OTV5 r237 (CHK.11) — L19/L20 RE-POINTED (section 38.4): their v5.3-loop mutant swaps the CHECK line's
      `"$LAND_PY" "$chk" </dev/null )` (land.sh v5.7) for `"$LAND_PY" "$chk" )`; it matched the old `python3 "$chk"`
      text. What L18-L20 assert is unchanged.
v5.3  2026-11-28  OTV5 r174 (LAND.14) — CTL-0004's harness as gates (every lander copy has /tmp/ rewritten into a fake
      root; HOME, TMPDIR and git's global config fake; canaries in the fake /tmp and HOME). L21 the deploy.sh shape lands
      and removes only its staging; L22 a run from inside a checkout is REFUSED by name; L23 C (from a checkout with a
      <tmp>/half present) refused, canary kept; L24 D (archive in /tmp) and L25 E (archive in $HOME) land and leave the
      directory ("staging left at"); L26 F2 an inherited GIT_INDEX_FILE pushes the full tree; L27 G LAND_STAGE honoured;
      L28-L30 revert mutants (re-exec restored; LAND_STAGE ignored; cleanup guard removed; git env not cleared) each turn
      their case red. Born red on land.sh v5.5 at L22-L27 (C/D/E delete the canary, F2 pushes a gutted tree, B/G re-exec
      to STAGE=/tmp) and L28-L30 (no v5.6 text to mutate).
v5.2  2026-11-14  OTV5 r121 (LAND.11, mirrors dtp check_land_sh SK1-SK2) — L18: a first CHECK that drains stdin does not
      skip the second (it runs, and the land says "2 of 2 declared CHECK(s) ran"); L19: the fixture bites — under a
      lander with the v5.3 loop restored and no guard the second CHECK never runs; L20: the v5.3 loop WITH the v5.4 count
      guard is REFUSED as CHECK COUNT MISMATCH, HEAD untouched. Born red on land.sh v5.3 at L18, L19 and L20.
v5.1  2026-10-25  (DEP.2 mirror, HYG.14) — L15: a POS whose text begins with `-` (the payload carries "--dash-led line")
      passes the content gate; L16: a NEG of that same present text FAILS as STILL PRESENT (grep read it as an option:
      the POS refused and the NEG could never fire). L17: a CHECK that calls tempfile.mkdtemp() and records the path got
      a dir OUTSIDE /tmp's top level (under the land's per-check TMPDIR), and that dir is GONE once the land returns.
      Born red on ffe10bf at L15, L16 and L17.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
THE LAND REGENERATES docs/ENV.md, BEFORE THE CHECKS, AND FAILS CLOSED (DOC.35).

v1.2  2026-10-25  OTV5 r5 — L12: the scratch repo carries a stub tests/gen_env_doc.py that writes a marker into docs/ENV.md
      (committed stale); after the land the working tree's docs/ENV.md carries the marker, i.e. the lander ran the
      generator after the payload landed. L13: a spec with check_env_doc in CHECK plus the same drift still LANDS, because
      the regeneration runs before the check stage. L14: a generator that exits 1 refuses the land by name, HEAD untouched
      (QQQ-TEST MSG-QQQ-1025-05). Born red on land.sh v1.23 at L12, L13 and L14.

TWO CHECKOUTS WITH THE SAME MARKERS ARE REFUSED; ORIGIN SAYS WHICH (LAND.2).

v1.1  2026-10-24  OTV5 r1 — L6-L8 drive the v1.22 resolver: the scratch HOME gains a SECOND marker-carrying
      checkout (`twin`, cloned from its own bare origin2.git). L6 no ORIGIN -> AMBIGUOUS refusal naming both,
      HEAD untouched; L7 `ORIGIN origin2` resolves the land into the twin (the repo: line names it); L8 an ORIGIN
      that matches neither is refused. L9 a LONE checkout whose origin disagrees with a declared ORIGIN is refused (a
      resolver that refuses only on 0 or 2+ matches survives L6-L8). L10 _origin_matches on the suffix boundary: the
      declared owner/repo matches the https, https-with-.git and ssh spellings and NOT a longer owner or repo name
      (kills a bare endswith and a missing .git strip). L11 the bookkeeping checker is THE TARGET TREE'S OWN
      tools/check_land_discipline.py when it carries one: a stub at $HOME/day_trader_pro that always fails must not be
      the one consulted (QQQ-TEST MSG-QQQ-1024-45). Born red on v1.21 at L6, L7, L8, L9 and L11 (it landed into the first
      match, never read ORIGIN, and asked day_trader_pro's checker first).
A `NEG` THAT CANNOT BE EVALUATED IS REFUSED, NOT PASSED (LAND.3).

v1.0  2026-09-19  OTV4TEST r65 — every directive in `land.spec` was parsed by
      stripping EXACTLY ONE SPACE (`${line#NEG }`), while the format block in
      `tools/land.sh` itself documents COLUMN-ALIGNED examples. A spec written
      from that documentation mangled its own paths, and the two directives then
      failed in OPPOSITE directions: `POS` greps with `!` so a missing file
      FLAGS (it refused the r61 archive, loudly); `NEG` greps without `!` and
      swallows the error, so a missing file reads as "the string is absent" and
      THE ASSERTION PASSES. A NEG is the only thing proving superseded code is
      gone, so a vacuous one certifies that without looking.

🔑 IT DRIVES THE REAL LANDER. Reading the source would prove nothing about what
bash does with it (§21). Each case runs `bash land.sh` end to end against a
throwaway git repo.

🔴 SAFETY, AND IT IS NOT OPTIONAL. `land.sh` finds its target by scanning
`"$HOME"/*/` for the spec's REPO markers — and the REAL checkout carries
`docs/GENESIS-TEST.md`. So every case runs with **HOME redirected into a scratch
tree** and markers (`.landgate_a`/`.landgate_b`) that exist NOWHERE else, and L0
ABORTS THE WHOLE FILE if the lander ever names a repo outside that tree. A gate
that could reach the live checkout is worse than no gate.

  L0  the harness resolves ONLY the scratch repo (guard; runs first)
  L1  an ALIGNED-COLUMN spec parses — POS is satisfied, the gate passes
  L2  a NEG whose string IS still present fails (the gate still works)
  L3  a NEG naming a MISSING file is REFUSED          <- the fail-open closure
  L4  a POS naming a MISSING file is refused          (control: red both sides)
  L5  a refused land leaves the repo's HEAD untouched

Born red at 71b89ab on L3 (there, the unresolvable NEG PASSES).
Run:  python3 tests/check_land_spec_parse.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILED, RAN = [], []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _world(spec_body, payload=("payload.txt", "NEWCONTENT\n"), twin=False, checkers=False, envdoc=False,
           tmpcheck=False, stdincheck=False, lander_text=None):
    """A throwaway HOME containing one uniquely-marked repo, plus a stage."""
    root = tempfile.mkdtemp(prefix="landgate-")
    home = os.path.join(root, "home")
    os.makedirs(home)
    bare = os.path.join(root, "origin.git")
    subprocess.run(["git", "init", "--bare", "-q", bare], check=True)
    repo = os.path.join(home, "target")
    subprocess.run(["git", "clone", "-q", bare, repo], check=True)
    _git(repo, "config", "user.email", "gate@local")
    _git(repo, "config", "user.name", "gate")
    for m in (".landgate_a", ".landgate_b"):
        open(os.path.join(repo, m), "w").write("marker\n")
    open(os.path.join(repo, "tracked.txt"), "w").write("OLDCONTENT\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    _git(repo, "branch", "--set-upstream-to=origin/master")
    if checkers:                               # v1.1 / L11 — the tree's OWN checker, and a hostile stub beside it
        own = os.path.join(repo, "tools")
        os.makedirs(own)
        open(os.path.join(own, "check_land_discipline.py"), "w").write(
            "import sys\nprint('OWN-CHECKER consulted', sys.argv[1:])\nsys.exit(0)\n")
        os.makedirs(os.path.join(repo, "docs"))             # the lander appends the ledger BEFORE it asks the checker
        open(os.path.join(repo, "docs", "GENESIS.md"), "w").write("# ledger\n\n| rev | what |\n|---|---|\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "own checker")
        _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
        stub = os.path.join(home, "day_trader_pro", "tools")
        os.makedirs(stub)
        open(os.path.join(stub, "check_land_discipline.py"), "w").write(
            "import sys\nprint('STUB-DTP consulted')\nsys.exit(1)\n")
    if envdoc:                                 # v1.2 / L12 — a generated doc the land must regenerate
        os.makedirs(os.path.join(repo, "tests"), exist_ok=True)
        os.makedirs(os.path.join(repo, "docs"), exist_ok=True)
        if envdoc == "fail":                   # L14: a generator that exits 1 and writes nothing
            open(os.path.join(repo, "tests", "gen_env_doc.py"), "w").write("import sys\nsys.exit(1)\n")
        else:
            open(os.path.join(repo, "tests", "gen_env_doc.py"), "w").write(
                "import os\nopen(os.path.join('docs', 'ENV.md'), 'w').write('ENV-REGEN\\n')\n")
        # a stub check_env_doc: green only once the generator has run (L13 lists it in CHECK)
        open(os.path.join(repo, "tests", "check_env_doc.py"), "w").write(
            "import sys\nsys.exit(0 if 'ENV-REGEN' in open('docs/ENV.md').read() else 1)\n")
        open(os.path.join(repo, "docs", "ENV.md"), "w").write("STALE\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "env doc")
        _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    if tmpcheck:                               # v5.1 / L17 — a CHECK that leaks a mkdtemp dir and says where
        os.makedirs(os.path.join(repo, "tests"), exist_ok=True)
        open(os.path.join(repo, "tests", "check_tmpleak.py"), "w").write(
            "import os, tempfile\nd = tempfile.mkdtemp(prefix='leak_')\n"
            "open(os.path.join(os.environ['HOME'], 'tmpleak.txt'), 'w').write(d)\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "tmp leak check")
        _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    if stdincheck:                             # v5.2 / L18-L20 — a CHECK that drains stdin, and one after it
        os.makedirs(os.path.join(repo, "tests"), exist_ok=True)
        open(os.path.join(repo, "tests", "check_eat.py"), "w").write("import sys\nsys.stdin.read()\n")
        open(os.path.join(repo, "tests", "check_after.py"), "w").write(
            "import os\nopen(os.path.join(os.environ['HOME'], 'after_ran'), 'w').write('1')\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "stdin checks")
        _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                         capture_output=True, text=True).stdout.strip()
    if twin:                                   # v1.1 — a SECOND checkout carrying the same markers
        bare2 = os.path.join(root, "origin2.git")
        subprocess.run(["git", "init", "--bare", "-q", bare2], check=True)
        repo2 = os.path.join(home, "twin")
        subprocess.run(["git", "clone", "-q", bare2, repo2], check=True)
        _git(repo2, "config", "user.email", "gate@local")
        _git(repo2, "config", "user.name", "gate")
        for m in (".landgate_a", ".landgate_b"):
            open(os.path.join(repo2, m), "w").write("marker\n")
        open(os.path.join(repo2, "tracked.txt"), "w").write("OLDCONTENT\n")
        _git(repo2, "add", "-A")
        _git(repo2, "commit", "-qm", "base")
        _git(repo2, "push", "-q", "origin", "HEAD:refs/heads/master")
        _git(repo2, "branch", "--set-upstream-to=origin/master")
    stage = os.path.join(root, "stage")
    half = os.path.join(stage, "half")
    os.makedirs(half)
    if lander_text is None:
        shutil.copy(os.path.join(_root, "tools", "land.sh"),
                    os.path.join(stage, "land.sh"))
    else:                                      # v5.2 — a mutated lander (L19/L20)
        open(os.path.join(stage, "land.sh"), "w", encoding="utf-8").write(lander_text)
    open(os.path.join(half, payload[0]), "w").write(payload[1])
    open(os.path.join(half, "land.spec"), "w").write(spec_body.replace("@SHA@", sha))
    return root, home, repo, stage, sha


def _land(spec_body, **kw):
    root, home, repo, stage, sha = _world(spec_body, **kw)
    env = dict(os.environ)
    env["HOME"] = home
    env.pop("LAND_ARCHIVE", None)
    env.pop("LAND_STAGE", None)
    r = subprocess.run(["bash", os.path.join(stage, "land.sh"), "half"],
                       capture_output=True, text=True, env=env, cwd=root,
                       timeout=180)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                          capture_output=True, text=True).stdout.strip()
    out = r.stdout + r.stderr
    _AFTER["ran"] = os.path.exists(os.path.join(home, "after_ran"))
    try:                                       # v5.1 — where a CHECK's mkdtemp went, and whether it survived
        _leak = open(os.path.join(home, "tmpleak.txt")).read().strip()
        _TMPLEAK.update(path=_leak, survived=os.path.exists(_leak))
        if _leak.startswith("/tmp/leak_"):     # a pristine lander leaks it into /tmp: do not leave it there
            shutil.rmtree(_leak, ignore_errors=True)
    except OSError:
        pass
    try:                                       # v1.2 — what the land left in the generated doc
        _ENVDOC["after"] = open(os.path.join(repo, "docs", "ENV.md")).read()
    except OSError:
        _ENVDOC["after"] = None
    shutil.rmtree(root, ignore_errors=True)
    return r.returncode, out, sha, head


_ENVDOC = {}
_AFTER = {}
_TMPLEAK = {}


BASE_SPEC = """REPO   .landgate_a .landgate_b
BASE   @SHA@
REV    rTEST
DESC   a gate fixture, never landed
{extra}
"""

# ── L0 — the guard. Nothing below may run if this fails. ───────────────────
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|NEWCONTENT"))
resolved = [l.split("repo:")[1].strip() for l in out.splitlines() if "repo:" in l]
safe = bool(resolved) and all("landgate-" in p for p in resolved)
check("L0 the harness resolves ONLY a scratch repo", safe,
      resolved[0] if resolved else "no repo line — lander did not run")
if not safe:
    print("\n  RED — ABORTING: the lander did not resolve to a scratch repo.")
    sys.exit(1)

check("L1 an aligned-column spec parses (POS satisfied, gate passes)",
      "content gate: pass" in out, out.strip().splitlines()[-1][:60] if out else "")

rc, out, sha, head = _land(BASE_SPEC.format(
    extra="NEG    tracked.txt|OLDCONTENT"))
check("L2 a NEG whose string IS present fails",
      rc != 0 and "STILL PRESENT" in out, "")

rc, out, sha, head = _land(BASE_SPEC.format(
    extra="NEG    no_such_file.txt|anything"))
# ⚠️ THE DETAIL NAMES WHICH HALF FAILED. A first cut printed "refused" whenever
# the lander exited non-zero — which it does at base for an UNRELATED later
# reason — so the red line described the opposite of the finding. A diagnostic
# that contradicts its own diagnosis is the guard() defect r49 fixed in four
# checkers, and it is worth no less care in a detail string.
_named = "DOES NOT EXIST" in out
check("L3 a NEG naming a MISSING file is REFUSED (the fail-open closure)",
      rc != 0 and _named,
      "refused by name" if _named else
      "NOT refused for this reason — the NEG was never evaluated "
      f"(lander rc={rc}, which is a different failure)")

rc2, out2, sha2, head2 = _land(BASE_SPEC.format(
    extra="POS    no_such_file.txt|anything"))
check("L4 a POS naming a MISSING file is refused", rc2 != 0, "")

check("L5 a refused land leaves HEAD untouched", sha == head,
      f"{sha[:8]} -> {head[:8]}")

# ── L6-L8 (v1.1 / LAND.2) — two checkouts carry the markers ────────────────
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|NEWCONTENT"), twin=True)
_both = "AMBIGUOUS" in out and "/target" in out and "/twin" in out
check("L6 two marker-carrying checkouts and no ORIGIN -> refused as AMBIGUOUS, both named, HEAD untouched",
      rc != 0 and _both and sha == head,
      f"rc={rc} named={_both} {sha[:8]}->{head[:8]}")

rc, out, sha, head = _land(BASE_SPEC.format(extra="ORIGIN origin2\nPOS    payload.txt|NEWCONTENT"), twin=True)
_res = [l.split("repo:")[1].strip() for l in out.splitlines() if "repo:" in l]
check("L7 ORIGIN naming the twin's origin resolves the land INTO the twin",
      bool(_res) and _res[0].endswith("/twin") and "AMBIGUOUS" not in out,
      _res[0] if _res else "no repo line")

rc, out, sha, head = _land(BASE_SPEC.format(extra="ORIGIN nowhere/else\nPOS    payload.txt|NEWCONTENT"), twin=True)
check("L8 an ORIGIN that matches no checkout is refused", rc != 0 and "ORIGIN nowhere/else matches 0" in out, "")

# ── L9 — ONE checkout, ORIGIN disagrees -> refused (no twin) ───────────────
rc, out, sha, head = _land(BASE_SPEC.format(extra="ORIGIN nowhere/else\nPOS    payload.txt|NEWCONTENT"))
check("L9 a LONE checkout whose origin disagrees with the declared ORIGIN is refused, HEAD untouched",
      rc != 0 and "ORIGIN nowhere/else matches 0 of the 1" in out and sha == head,
      f"rc={rc} {sha[:8]}->{head[:8]}")

# ── L10 — the suffix boundary of _origin_matches, called as bash does ──────
_fn = subprocess.run(["sed", "-n", "/^_origin_matches()/,/^}/p", os.path.join(_root, "tools", "land.sh")],
                     capture_output=True, text=True).stdout
def _m(want, url):
    r = subprocess.run(["bash", "-c", _fn + '\n_origin_matches "$1" "$2"', "_", want, url])
    return r.returncode == 0
_yes = ["https://github.com/TX-9AI/OTV5.git", "https://github.com/TX-9AI/OTV5", "git@github.com:TX-9AI/OTV5.git"]
_no = ["https://github.com/TX-9AI/XOTV5.git", "https://github.com/ATX-9AI/OTV5.git", "https://github.com/TX-9AI/OTV5x.git"]
_bad = [u for u in _yes if not _m("TX-9AI/OTV5", u)] + [u for u in _no if _m("TX-9AI/OTV5", u)]
check("L10 ORIGIN TX-9AI/OTV5 matches the https / .git / ssh spellings and no longer owner or repo name",
      bool(_fn) and not _bad, "" if (_fn and not _bad) else (f"wrong on: {_bad}" if _fn else "no _origin_matches in land.sh"))

# ── L11 — the bookkeeping checker is the target tree's own ─────────────────
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|NEWCONTENT"), checkers=True)
check("L11 the discipline checker consulted is the target tree's own tools/check_land_discipline.py, not $HOME/day_trader_pro's",
      "OWN-CHECKER consulted" in out and "STUB-DTP" not in out,
      "" if ("OWN-CHECKER consulted" in out and "STUB-DTP" not in out) else
      ("stub consulted" if "STUB-DTP" in out else "own checker never ran"))

# ── L12 (v1.2 / DOC.35) — the land regenerates docs/ENV.md ─────────────────
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|NEWCONTENT"), envdoc=True)
_env_after = _ENVDOC.get("after") or ""
check("L12 the land runs tests/gen_env_doc.py after the payload lands (docs/ENV.md regenerated, 'env doc: regenerated' said)",
      "ENV-REGEN" in _env_after and "env doc: regenerated" in out,
      "" if "ENV-REGEN" in _env_after else f"docs/ENV.md after the land: {_env_after.strip()[:40]!r}")

# ── L13 — check_env_doc in CHECK plus a drifting edit still LANDS (regen runs before the checks) ──
rc, out, sha, head = _land(BASE_SPEC.format(extra="CHECK  tests/check_env_doc.py\nPOS    payload.txt|NEWCONTENT"), envdoc=True)
check("L13 a spec listing check_env_doc in CHECK passes the check stage on the drift the regeneration fixes",
      "check: tests/check_env_doc.py PASS" in out and "CHECK FAILED" not in out,
      "the check stage refused it" if "CHECK FAILED" in out else "check stage never ran")

# ── L14 — a generator that fails refuses the land by name; nothing is committed ──
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|NEWCONTENT"), envdoc="fail")
check("L14 a failing tests/gen_env_doc.py refuses the land by name, HEAD untouched",
      rc != 0 and "ENV DOC regeneration failed" in out and sha == head,
      f"rc={rc} {sha[:8]}->{head[:8]}")

# ── L15/L16 (v5.1 / DEP.2 mirror) — a POS/NEG text that begins with "-" ────
_dash = ("payload.txt", "--dash-led line\n")
rc, out, sha, head = _land(BASE_SPEC.format(extra="POS    payload.txt|--dash-led line"), payload=_dash)
check("L15 a POS whose text begins with '-' is matched as text (the content gate passes)",
      "content gate: pass" in out and "MISSING" not in out,
      "" if "content gate: pass" in out else "refused: " + " | ".join(l.strip() for l in out.splitlines() if "MISSING" in l)[:120])
rc, out, sha, head = _land(BASE_SPEC.format(extra="NEG    payload.txt|--dash-led line"), payload=_dash)
check("L16 a NEG whose text begins with '-' and IS present fails as STILL PRESENT, HEAD untouched",
      rc != 0 and "STILL PRESENT" in out and sha == head,
      f"rc={rc} still_present={'STILL PRESENT' in out} {sha[:8]}->{head[:8]}")

# ── L17 (v5.1 / HYG.14) — a CHECK's mkdtemp lands under a per-check TMPDIR that is removed ──
rc, out, sha, head = _land(BASE_SPEC.format(extra="CHECK  tests/check_tmpleak.py\nPOS    payload.txt|NEWCONTENT"),
                           tmpcheck=True)
_lp = _TMPLEAK.get("path", "")
check("L17 a CHECK's tempfile.mkdtemp() is NOT at /tmp's top level and is GONE after the land",
      "check: tests/check_tmpleak.py PASS" in out and bool(_lp)
      and os.path.dirname(_lp) != "/tmp" and not _TMPLEAK.get("survived", True),
      f"path={_lp!r} survived={_TMPLEAK.get('survived')}")

# ── L18-L20 (v5.2 / LAND.11) — a CHECK that reads stdin cannot skip the CHECKs after it ──
_SK = BASE_SPEC.format(extra="CHECK  tests/check_eat.py\nCHECK  tests/check_after.py\nPOS    payload.txt|NEWCONTENT")
_src = open(os.path.join(_root, "tools", "land.sh"), encoding="utf-8").read()
_old_loop = (_src.replace("read -r -u 3 line", "read -r line", 1)
                 .replace("done 3< <(grep -E '^CHECK[[:space:]]'", "done < <(grep -E '^CHECK[[:space:]]'", 1)
                 .replace('"$LAND_PY" "$chk" </dev/null )', '"$LAND_PY" "$chk" )', 1))
_reverted = _old_loop.replace('if [ "$nchk" != "$ndecl" ]; then', "if false; then", 1)
_mut_ok = _old_loop != _src and _reverted != _old_loop and "read -r -u 3 line" not in _old_loop
rc, out, sha, head = _land(_SK, stdincheck=True)
check("L18 a first CHECK that drains stdin does not skip the second: it runs and the land says 2 of 2 ran",
      _AFTER.get("ran") and "check: tests/check_after.py PASS" in out and "2 of 2 declared CHECK(s) ran" in out,
      f"rc={rc} after_ran={_AFTER.get('ran')}")
rc, out, sha, head = _land(_SK, stdincheck=True, lander_text=_reverted)
check("L19 the fixture bites: under the v5.3 loop (no guard) the second CHECK never runs",
      _mut_ok and not _AFTER.get("ran"), f"mutation applied={_mut_ok} after_ran={_AFTER.get('ran')} rc={rc}")
rc, out, sha, head = _land(_SK, stdincheck=True, lander_text=_old_loop)
check("L20 a lost CHECK is REFUSED by the count guard (CHECK COUNT MISMATCH), HEAD untouched",
      _mut_ok and rc != 0 and "CHECK COUNT MISMATCH" in out and sha == head,
      f"mutation applied={_mut_ok} rc={rc} {sha[:8]}->{head[:8]}")

# ── L21-L30 (v5.3 / LAND.14) — THE THREE DELETION SHAPES, AN INHERITED GIT_INDEX_FILE, A RUN FROM A CHECKOUT ────────
# CTL-0004's harness, inside this gate. 🔴 CONTAINMENT: the lander under test is a COPY in which every "/tmp/" is
# rewritten to <fake>/tmp/ (refused if any bare /tmp/ survives in code), HOME is <fake>/home, TMPDIR is <fake>/tmp and
# git's global config is a fake file, so even the v5.5 lander's `rm -rf /tmp` can reach only the fake tree. A canary
# file sits in the fake /tmp and another in the fake HOME; the repo and its bare origin are dummies under the fake root.
_HZ_SPEC = "REPO .landgate_a .landgate_b\nBASE @SHA@\nREV rTEST\nDESC a gate fixture, never landed\nPOS payload.txt|NEW\n"


def _hz(scen, lander_text=None):
    src = lander_text if lander_text is not None else open(os.path.join(_root, "tools", "land.sh"), encoding="utf-8").read()
    fake = os.path.realpath(tempfile.mkdtemp(prefix="landhz-"))
    ftmp, home = os.path.join(fake, "tmp"), os.path.join(fake, "home")
    os.makedirs(ftmp)
    os.makedirs(home)
    lt = src.replace("/tmp/", ftmp + "/")
    code = "\n".join(l for l in lt.splitlines() if not l.lstrip().startswith("#")).replace(ftmp + "/", "")
    if "/tmp/" in code:
        shutil.rmtree(fake, ignore_errors=True)
        return {"contained": False}
    gcfg = os.path.join(fake, "gitconfig")
    open(gcfg, "w").write("[user]\n\tname = gate\n\temail = gate@local\n[init]\n\tdefaultBranch = master\n")
    env = {k: v for k, v in os.environ.items()
           if k not in ("LAND_ARCHIVE", "LAND_STAGE", "LAND_REEXEC", "VERTIGO_UNATTENDED") and not k.startswith("GIT_")}
    env.update(HOME=home, TMPDIR=ftmp, GIT_CONFIG_GLOBAL=gcfg, GIT_CONFIG_NOSYSTEM="1")

    def g(cwd, *a):
        subprocess.run(["git", *a], cwd=cwd, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bare, repo = os.path.join(fake, "origin.git"), os.path.join(home, "repo")
    g(fake, "init", "-q", "--bare", bare)
    g(fake, "clone", "-q", bare, repo)
    for m in (".landgate_a", ".landgate_b"):
        open(os.path.join(repo, m), "w").write("marker\n")
    os.makedirs(os.path.join(repo, "docs"))
    os.makedirs(os.path.join(repo, "tools"))
    open(os.path.join(repo, "docs", "GENESIS.md"), "w").write("# ledger\n")
    open(os.path.join(repo, "tools", "check_land_discipline.py"), "w").write("import sys\nsys.exit(0)\n")
    open(os.path.join(repo, "tracked.txt"), "w").write("OLD\n")
    g(repo, "add", "-A")
    g(repo, "commit", "-qm", "base")
    g(repo, "push", "-q", "origin", "HEAD:refs/heads/master")
    g(repo, "branch", "-q", "--set-upstream-to=origin/master")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, env=env, capture_output=True, text=True).stdout.strip()

    def mkhalf(d):
        os.makedirs(os.path.join(d, "half"), exist_ok=True)
        open(os.path.join(d, "half", "payload.txt"), "w").write("NEW\n")
        open(os.path.join(d, "half", "land.spec"), "w").write(_HZ_SPEC.replace("@SHA@", sha))
        open(os.path.join(d, "land.sh"), "w").write(lt)
    open(os.path.join(ftmp, "CANARY"), "w").write("keep\n")
    open(os.path.join(home, "CANARY"), "w").write("keep\n")
    st, e2, cwd = None, dict(env), fake
    if scen in ("A", "F2", "G", "B"):
        st = tempfile.mkdtemp(prefix="land.", dir=ftmp)
        mkhalf(st)
    if scen in ("B", "C", "G"):                        # the lander run from inside the checkout it updates
        open(os.path.join(repo, "tools", "land.sh"), "w").write(lt)
        cmd = ["bash", os.path.join(repo, "tools", "land.sh"), "half"]
        if scen == "C":
            mkhalf(ftmp)
            os.remove(os.path.join(ftmp, "land.sh"))
        if scen == "B":
            cwd = st
        if scen == "G":
            os.remove(os.path.join(st, "land.sh"))
            e2["LAND_STAGE"] = st
    elif scen == "D":                                   # an archive extracted straight into /tmp
        mkhalf(ftmp)
        cmd = ["bash", os.path.join(ftmp, "land.sh"), "half"]
    elif scen == "E":                                   # an archive extracted into $HOME
        mkhalf(home)
        cmd = ["bash", os.path.join(home, "land.sh"), "half"]
    else:                                               # A / F2: deploy.sh's shape, /tmp/land.XXXXXX + its root land.sh
        cmd = ["bash", os.path.join(st, "land.sh"), "half"]
        if scen == "F2":
            e2["GIT_INDEX_FILE"] = os.path.join(fake, "stray.index")
    r = subprocess.run(cmd, cwd=cwd, env=e2, capture_output=True, text=True, timeout=180)
    pushed = subprocess.run(["git", "ls-tree", "-r", "--name-only", "master"], cwd=bare, env=env,
                            capture_output=True, text=True).stdout.split()
    moved = subprocess.run(["git", "rev-parse", "master"], cwd=bare, env=env, capture_output=True,
                           text=True).stdout.strip() != sha
    res = {"contained": True, "rc": r.returncode, "out": r.stdout + r.stderr, "moved": moved, "pushed": pushed,
           "tmp_canary": os.path.exists(os.path.join(ftmp, "CANARY")),
           "home_canary": os.path.exists(os.path.join(home, "CANARY")),
           "stage_gone": (st is not None and not os.path.exists(st))}
    shutil.rmtree(fake, ignore_errors=True)
    return res


def _safe(x):
    return x.get("contained") and x["tmp_canary"] and x["home_canary"]


_FULL = {".landgate_a", ".landgate_b", "docs/GENESIS.md", "tools/check_land_discipline.py", "tracked.txt", "payload.txt"}
_src56 = open(os.path.join(_root, "tools", "land.sh"), encoding="utf-8").read()
hz = {s: _hz(s) for s in ("A", "B", "C", "D", "E", "F2", "G")}
check("L21 the deploy.sh shape (/tmp/land.X, its root land.sh) lands, pushes, and removes ONLY its own staging",
      _safe(hz["A"]) and hz["A"]["rc"] == 0 and hz["A"]["moved"] and hz["A"]["stage_gone"], str({k: v for k, v in hz["A"].items() if k != "out"}))
check("L22 a lander run from INSIDE a checkout is REFUSED by name before anything runs; origin untouched",
      _safe(hz["B"]) and hz["B"]["rc"] != 0 and "inside a git checkout" in hz["B"]["out"] and not hz["B"]["moved"],
      hz["B"].get("out", "")[-200:])
check("L23 C: run from a checkout with a <tmp>/half/land.spec present - refused, the /tmp canary survives, nothing pushed",
      _safe(hz["C"]) and hz["C"]["rc"] != 0 and not hz["C"]["moved"], str({k: v for k, v in hz["C"].items() if k != "out"}))
check("L24 D: an archive extracted straight into /tmp ($TMPDIR) lands, and /tmp is NOT removed ('staging left at')",
      _safe(hz["D"]) and hz["D"]["rc"] == 0 and hz["D"]["moved"] and "staging left at" in hz["D"]["out"],
      str({k: v for k, v in hz["D"].items() if k != "out"}))
check("L25 E: an archive extracted into $HOME lands, and $HOME is NOT removed ('staging left at')",
      _safe(hz["E"]) and hz["E"]["rc"] == 0 and hz["E"]["moved"] and "staging left at" in hz["E"]["out"],
      str({k: v for k, v in hz["E"].items() if k != "out"}))
check("L26 F2: an inherited GIT_INDEX_FILE (a git hook exports it) no longer pushes a gutted tree: every tracked file stays",
      _safe(hz["F2"]) and hz["F2"]["rc"] == 0 and _FULL <= set(hz["F2"]["pushed"]), f"pushed={hz['F2'].get('pushed')}")
check("L27 G: LAND_STAGE is honoured - the lander run from a checkout with LAND_STAGE=/tmp/land.X (deploy.sh's fallback) "
      "lands from the stage and removes only it",
      _safe(hz["G"]) and hz["G"]["rc"] == 0 and hz["G"]["moved"] and hz["G"]["stage_gone"], hz["G"].get("out", "")[-200:])
# the revert mutants: each LAND.14 step undone in turn, and the case it guards must go red (the fixture bites)
_RX = _src56.find('if git -C "$STAGE" rev-parse --is-inside-work-tree')
_RE = _src56.find("\nfi\n", _RX) + 4 if _RX >= 0 else -1
_m_reexec = (_src56[:_RX] + 'if [ "${LAND_REEXEC:-}" != "1" ] && [ -d "$STAGE/../.git" ]; then\n'
             '  cp "${BASH_SOURCE[0]}" /tmp/.land_running.sh 2>/dev/null || true\n'
             '  LAND_REEXEC=1 exec bash /tmp/.land_running.sh "$@"\nfi\n' + _src56[_RE:]) if _RX >= 0 else ""
_m_stage = _src56.replace('STAGE="${LAND_STAGE:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"',
                          'STAGE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"', 1)
_m_guard = _src56.replace('if _stage_removable "$STAGE"; then', "if true; then", 1)
_m_unset = _src56.replace("unset $(git rev-parse --local-env-vars 2>/dev/null) 2>/dev/null || true", ":", 1)
_mc = _hz("C", _m_reexec) if _m_reexec else {}
check("L28 mutant (the re-exec restored, no checkout refusal): C re-execs to STAGE=<tmp> and LANDS from it - the refusal "
      "is what stops it (only the cleanup guard then saves <tmp>)",
      bool(_m_reexec) and _mc.get("contained") and _mc["rc"] == 0 and _mc["moved"], str({k: v for k, v in _mc.items() if k != "out"}))
_mg = _hz("G", _m_stage) if _m_stage != _src56 else {}
_md, _me = (_hz("D", _m_guard), _hz("E", _m_guard)) if _m_guard != _src56 else ({}, {})
check("L29 mutants: LAND_STAGE ignored -> G refused (no land); the cleanup guard removed -> D deletes /tmp, E deletes $HOME",
      _m_stage != _src56 and _mg.get("contained") and not _mg["moved"]
      and _m_guard != _src56 and _md.get("contained") and not _md["tmp_canary"] and _me.get("contained") and not _me["home_canary"],
      f"G={ {k: v for k, v in _mg.items() if k != 'out'} } D={_md.get('tmp_canary')} E={_me.get('home_canary')}")
_mf = _hz("F2", _m_unset) if _m_unset != _src56 else {}
check("L30 mutant (git's local environment not cleared): F2 pushes a tree missing the tracked files",
      _m_unset != _src56 and _mf.get("contained") and not (_FULL <= set(_mf["pushed"])), f"pushed={_mf.get('pushed')}")

print()
if FAILED:
    print(f"  RED — {len(FAILED)} of {len(RAN)} failed: " + ", ".join(FAILED))
    sys.exit(1)
print(f"  GREEN — {len(RAN)} checks")
