"""tests/check_mode_switch_open_row.py  v5.0
v5.0  2026-12-27  OTV5 r235 (CFG.6, REC-20261128-22) — NEW. configure.sh item 3 (Paper / Live) moved trades.db to a
      trades_<mode>_<stamp>.db archive on every switch, even while the bot ran: an OPEN row moved there was never closed
      and missing from every report, because nothing reads the archive. configure.sh v5.12 refuses the switch while
      trades.db holds a status='open' row (any mode) or cannot be read, and changes nothing; a closed-only or absent
      trades.db switches as before. BORN RED on r228 (e8296fd).

change_mode's real body runs under a harness (configure.sh cannot be sourced - it ends in the interactive menu): its
functions are extracted, BOT_DIR and UNIT_FILE point into a tempdir, sudo runs the command locally against the scratch
unit file and systemctl is a stub that only records its call. Nothing touches systemd or a real trades.db.

  M1  PAPER -> LIVE with an open row: refused, the count named, trades.db byte-identical, no archive, unit unchanged,
      no daemon-reload
  M2  LIVE -> PAPER with an open (live) row: refused the same way (any mode)
  M3  closed rows only: the switch proceeds as before (unit flipped, daemon-reload, trades.db archived as
      trades_paper_*.db)
  M4  a trades.db that cannot be read (corrupt bytes): refused, nothing changed
  M5  the bot's python ($BOT_PY) missing: refused as unreadable, nothing changed
  M6  no trades.db (fresh box): the switch proceeds as before
  M7  the archive comment is corrected (no "finishes its session writing into the archive"; it says nothing reads
      the archive and the switch refuses on an open row)
  M8  change_mode asks mode_switch_blocked before any prompt, set_env, reload_daemon or archive_trades_db
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGURE = os.path.join(ROOT, "configure.sh")
PY = sys.executable
FAILED, RAN = [], []

UNIT = """[Unit]
Description=bot
[Service]
Environment=OT_INSTRUMENT=QQQ
Environment=OT_PAPER_TRADING={mode}
ExecStartPre=/bin/true
ExecStart=/bin/true
"""


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    RAN.append(name)
    if not ok:
        FAILED.append(name)


def _functions_only(src: str) -> str:
    out, keep = [], False
    for line in src.splitlines():
        if re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*\(\)\s*\{", line):
            keep = True
        if keep:
            out.append(line)
        if keep and line == "}":
            keep = False
    return "\n".join(out)


def _make_db(path, statuses):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE trades (trade_id TEXT PRIMARY KEY, symbol TEXT, status TEXT DEFAULT 'open')")
    for i, st in enumerate(statuses):
        c.execute("INSERT INTO trades (trade_id, symbol, status) VALUES (?,?,?)", (f"t{i}", "QQQ", st))
    c.commit()
    c.close()


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.exists(path) else None


def _run(mode, db, answer, bot_py=PY):
    """mode = current OT_PAPER_TRADING ('True'|'False'); db = None | list of statuses | 'corrupt'."""
    src = open(CONFIGURE).read()
    with tempfile.TemporaryDirectory() as tmp:
        bot = os.path.join(tmp, "bot")
        os.makedirs(bot)
        unit = os.path.join(tmp, "optionsbot.service")
        open(unit, "w").write(UNIT.format(mode=mode))
        dbp = os.path.join(bot, "trades.db")
        if db == "corrupt":
            open(dbp, "wb").write(b"this is not a sqlite database at all" * 64)
        elif db is not None:
            _make_db(dbp, db)
        funcs = os.path.join(tmp, "funcs.sh")
        open(funcs, "w").write(_functions_only(src))
        log = os.path.join(tmp, "log")
        before = {"unit": _sha(unit), "db": _sha(dbp), "files": sorted(os.listdir(bot))}
        harness = f"""
RESET=""; BOLD=""; GREEN=""; YELLOW=""; CYAN=""; RED=""
SERVICE_NAME=optionsbot
BOT_DIR="{bot}"
UNIT_FILE="{unit}"
BOT_PY="{bot_py}"
source "{funcs}"
sudo() {{ "$@"; }}
systemctl() {{ echo "systemctl $*" >> "{log}"; }}
change_mode
"""
        r = subprocess.run(["bash", "-c", harness], input=answer + "\n", capture_output=True, text=True,
                           timeout=60)
        after = {"unit": _sha(unit), "db": _sha(dbp), "files": sorted(os.listdir(bot))}
        unit_text = open(unit).read()
        calls = open(log).read().splitlines() if os.path.exists(log) else []
        return r, before, after, unit_text, calls


def _refused(res, want_count=None):
    r, before, after, unit_text, calls = res
    out = r.stdout
    ok = ("Mode NOT changed" in out and before == after and not calls
          and "Switched to" not in out)
    if want_count is not None:
        ok = ok and f"holds {want_count} open trade" in out
    return ok, f"out={out.strip()[-160:]!r} calls={calls} files={after['files']}"


# M1 - PAPER -> LIVE with an open row
res = _run("True", ["closed", "open", "closed"], "LIVE")
ok, det = _refused(res, want_count=1)
check("M1 PAPER -> LIVE with 1 open row: refused, count named, trades.db + unit untouched, no reload", ok, det)

# M2 - LIVE -> PAPER with open live rows
res = _run("False", ["open", "open"], "y")
ok, det = _refused(res, want_count=2)
check("M2 LIVE -> PAPER with 2 open rows: refused the same way", ok, det)

# M3 - closed only: proceeds as before
r, before, after, unit_text, calls = _run("True", ["closed", "closed"], "LIVE")
arch = [f for f in after["files"] if re.match(r"trades_paper_\d{8}_\d{6}\.db$", f)]
check("M3 closed rows only: switched to LIVE, daemon-reload, trades.db archived as trades_paper_*.db",
      "Environment=OT_PAPER_TRADING=False" in unit_text and "systemctl daemon-reload" in calls
      and "trades.db" not in after["files"] and len(arch) == 1 and "Mode NOT changed" not in r.stdout,
      f"files={after['files']} calls={calls} err={r.stderr[-160:]!r}")

# M4 - corrupt DB
res = _run("True", "corrupt", "LIVE")
ok, det = _refused(res)
check("M4 trades.db that cannot be read (corrupt): refused, nothing changed",
      ok and "cannot be read" in res[0].stdout, det)

# M5 - bot python missing
res = _run("True", ["closed"], "LIVE", bot_py="/nonexistent/venv/bin/python")
ok, det = _refused(res)
check("M5 $BOT_PY missing: refused as unreadable, nothing changed", ok and "cannot be read" in res[0].stdout, det)

# M6 - no trades.db
r, before, after, unit_text, calls = _run("True", None, "LIVE")
check("M6 no trades.db (fresh box): switched to LIVE as before",
      "Environment=OT_PAPER_TRADING=False" in unit_text and "systemctl daemon-reload" in calls
      and "No trades.db to archive" in r.stdout and "Mode NOT changed" not in r.stdout,
      f"out={r.stdout.strip()[-160:]!r} calls={calls}")

# M7 - the comment
_src = open(CONFIGURE).read()
_blk = _src[:_src.find("archive_trades_db() {")]
_blk = _blk[_blk.rfind("# v2.0 (audit defect Q)"):]
check("M7 archive comment corrected: no 'finishes its session writing into the archive'; says nothing reads it",
      "finishes its session writing into the archive" not in _src
      and "NOTHING READS THE ARCHIVE" in _blk and "status='open'" in _blk, _blk[:120].replace("\n", " "))

# M8 - order inside change_mode
_m = re.search(r"^change_mode\(\) \{\n(.*?)^\}", _src, re.M | re.S)
_body = _m.group(1) if _m else ""
_g = _body.find("mode_switch_blocked")
_first = min([i for i in (_body.find(k) for k in ("ask_yn", "read -p", "set_env", "reload_daemon",
                                                   "archive_trades_db")) if i >= 0] or [-1])
check("M8 change_mode asks mode_switch_blocked before any prompt, write, reload or archive",
      _g >= 0 and _first >= 0 and _g < _first, f"guard@{_g} first@{_first}")

print(f"\n{len(RAN) - len(FAILED)}/{len(RAN)} PASS")
sys.exit(1 if FAILED else 0)
