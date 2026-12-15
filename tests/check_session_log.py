#!/usr/bin/env python3
"""
tests/check_session_log.py  v5.0
v5.0  2026-12-15  OTV5 r200 (LOG.2) — new. LOG ONLY: bot.log ROLLS AT A SESSION BOUNDARY, NOT MID-SESSION
      (utils/session_log v5.0, main v5.55 _setup_logging; REC-20261214-6: TSLA 2026-10-26 rolled at 09:39 ET because a
      plain RotatingFileHandler(50 MB) rolls whenever the 50th MB lands, i.e. inside a session).

  S1  REPRODUCES THE DEFECT ON THE OLD HANDLER: a plain RotatingFileHandler at the same maxBytes rolls on a record of the
      SAME ET day once the file reaches it (the mid-session split)
  S2  SessionRotatingFileHandler: past maxBytes during one ET day (below HARD_FACTOR x maxBytes) -> no roll; every line of
      the day is in bot.log
  S3  the first record of a NEW ET day with the file >= maxBytes -> rolls before it (bot.log.1 holds the old day, bot.log
      starts with the new day's first line); a new day below maxBytes -> no roll
  S4  a restart mid-day (a new handler on a big file whose mtime is today) does not roll; a start on a later day does
  S5  backstop: within one day the file rolls past HARD_FACTOR x maxBytes; backupCount is honoured (bot.log.1 .. .N)
  S6  main._setup_logging attaches a SessionRotatingFileHandler on config.LOG_FILE with maxBytes LOG_ROTATION_MB MB and
      backupCount 5 (the names and sizes as before); shouldRollover never raises (a broken stream -> False)
Born red on r199 (no utils/session_log; main attaches a plain RotatingFileHandler).
Run:  python3 tests/check_session_log.py
"""
import logging
import logging.handlers
import os
import sys
import tempfile
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_session_log_")
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    from utils import session_log as SL
except Exception as exc:                                        # noqa: BLE001
    print(f"RED - utils/session_log does not import ({type(exc).__name__}: {exc})")
    print("  FAIL  S2-S6 (r199: a plain RotatingFileHandler rolls mid-session)")
    sys.exit(1)

from zoneinfo import ZoneInfo                                   # noqa: E402

ET = ZoneInfo("America/New_York")
MAXB = 2000
LINE = "x" * 90


def ts(day, hh, mm):
    return datetime(2026, 12, day, hh, mm, tzinfo=ET).timestamp()


def rec(t, msg=LINE):
    r = logging.LogRecord("t", logging.INFO, __file__, 1, msg, None, None)
    r.created = t
    return r


def fresh(name, cls, backups=3):
    d = tempfile.mkdtemp(dir=_TD, prefix=name)
    p = os.path.join(d, "bot.log")
    h = cls(p, maxBytes=MAXB, backupCount=backups)
    h.setFormatter(logging.Formatter("%(message)s"))
    return p, h


def files(p):
    d = os.path.dirname(p)
    return sorted(f for f in os.listdir(d) if f.startswith("bot.log"))


def read(p):
    with open(p) as fh:
        return fh.read()


# S1 - the old handler splits a day
p, h = fresh("s1_", logging.handlers.RotatingFileHandler)
for i in range(60):
    h.emit(rec(ts(14, 9, 30) + i * 60))
h.close()
check("S1 the plain RotatingFileHandler (r199) rolls INSIDE one ET day once the file reaches maxBytes (the 10-26 split)",
      "bot.log.1" in files(p), f"{files(p)}")

# S2 - no roll inside a day
p, h = fresh("s2_", SL.SessionRotatingFileHandler)
h.emit(rec(ts(14, 9, 15), "first-of-day"))
for i in range(60):
    h.emit(rec(ts(14, 9, 30) + i * 60))
h.close()
txt = read(p)
check("S2 past maxBytes within one ET day (below the hard cap): no roll, every line in bot.log",
      files(p) == ["bot.log"] and txt.startswith("first-of-day") and txt.count(LINE) == 60 and os.path.getsize(p) > MAXB,
      f"{files(p)} size={os.path.getsize(p)}")

# S3 - roll at the first record of a new day (file big); none when small
h = SL.SessionRotatingFileHandler(p, maxBytes=MAXB, backupCount=3)
h.setFormatter(logging.Formatter("%(message)s"))
h._day = "2026-12-14"
h.emit(rec(ts(15, 9, 15), "day2-first"))
h.close()
ok3a = files(p) == ["bot.log", "bot.log.1"] and read(p).startswith("day2-first") and "first-of-day" in read(p + ".1")
p2, h2 = fresh("s3b_", SL.SessionRotatingFileHandler)
h2.emit(rec(ts(14, 15, 0), "small"))
h2.emit(rec(ts(15, 9, 15), "small-next-day"))
h2.close()
check("S3 a new ET day's first record rolls a file >= maxBytes (bot.log.1 = the old day); below maxBytes no roll",
      ok3a and files(p2) == ["bot.log"], f"{files(p)} / {files(p2)}")

# S4 - restart mid-day vs a later day
p4, h4 = fresh("s4_", SL.SessionRotatingFileHandler)
now = time.time()
for i in range(40):
    h4.emit(rec(now - 30 + i * 0.1))
h4.close()
h5 = SL.SessionRotatingFileHandler(p4, maxBytes=MAXB, backupCount=3)
h5.setFormatter(logging.Formatter("%(message)s"))
h5.emit(rec(now, "after-restart"))
h5.close()
same_day = files(p4) == ["bot.log"]
os.utime(p4, (now - 3 * 86400, now - 3 * 86400))
h6 = SL.SessionRotatingFileHandler(p4, maxBytes=MAXB, backupCount=3)
h6.setFormatter(logging.Formatter("%(message)s"))
h6.emit(rec(now, "next-wake"))
h6.close()
check("S4 a restart mid-day on a big file does not roll; a start on a later day does (before its first line)",
      same_day and files(p4) == ["bot.log", "bot.log.1"] and read(p4).startswith("next-wake"),
      f"same_day={same_day} {files(p4)}")

# S5 - the hard cap backstop and backupCount
p6, h7 = fresh("s5_", SL.SessionRotatingFileHandler, backups=2)
for i in range(int(MAXB * SL.HARD_FACTOR * 3 / (len(LINE) + 1)) + 5):
    h7.emit(rec(ts(14, 10, 0) + i))
h7.close()
check(f"S5 within one day the file rolls past HARD_FACTOR ({SL.HARD_FACTOR}) x maxBytes; backupCount 2 honoured",
      files(p6) == ["bot.log", "bot.log.1", "bot.log.2"]
      and all(os.path.getsize(os.path.join(os.path.dirname(p6), f)) <= MAXB * SL.HARD_FACTOR + 200 for f in files(p6)),
      f"{files(p6)}")

# S6 - main wiring + never raises
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "main_bot.log"),
               ("OT_FEED_DB", "f.db"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_PLAN_STATES_FILE", "ps.json"), ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ.setdefault("OT_INSTRUMENT", "QQQ")
raised = []
try:
    import config
    import main  # noqa: F401  (attaches the handlers at import)
    hs = [h for h in logging.getLogger().handlers if getattr(h, "baseFilename", "")]
    ours = [h for h in hs if isinstance(h, SL.SessionRotatingFileHandler)
            and os.path.abspath(h.baseFilename) == os.path.abspath(config.LOG_FILE)]
    ok6 = (len(ours) == 1 and ours[0].maxBytes == config.LOG_ROTATION_MB * 1024 * 1024 and ours[0].backupCount == 5)
except Exception as exc:                                        # noqa: BLE001
    ok6, hs = False, repr(exc)
try:
    hb = SL.SessionRotatingFileHandler(os.path.join(_TD, "broken.log"), maxBytes=10, backupCount=1)
    hb.stream = object()                                        # no seek / tell
    r_ok = hb.shouldRollover(rec(time.time())) is False
    hb.stream = None
except Exception as exc:                                        # noqa: BLE001
    raised.append(repr(exc))
    r_ok = False
check("S6 main attaches ONE SessionRotatingFileHandler on config.LOG_FILE (LOG_ROTATION_MB MB, backupCount 5); "
      "shouldRollover never raises", ok6 and r_ok and not raised, f"handlers={hs} r_ok={r_ok} raised={raised}")

print(f"\n{'GREEN' if not FAILED else 'RED'} — {len(RAN)} checks, {len(FAILED)} failed")
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
