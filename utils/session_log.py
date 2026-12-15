"""
utils/session_log.py  v5.0
v5.0  2026-12-15  OTV5 r200 (LOG.2; log only; REC-20261214-6, the operator 2026-12-14 "Do whichever version of each of
      those you recommend that best maximize our P&L.") — new. bot.log ROLLS AT A SESSION BOUNDARY, NOT MID-SESSION.
      WHY TSLA'S bot.log ROTATED MID-SESSION (2026-10-26 13:39 UTC = 09:39 ET; the review pull read bot.log only and
      missed 09:00-09:39 ET): main attached a plain RotatingFileHandler(maxBytes = LOG_ROTATION_MB 50 MB, backupCount 5).
      A box writes ~1.3-2 MB a session (the 12-11 / 12-14 journal copies: 1.9-2.3 MB with the journal's prefix) and
      nearly all of it in the session, and the file is never rolled at a day boundary, so it crosses 50 MB every few
      weeks at whatever instant the 50th MB lands - inside a session almost every time, on any box (TSLA's was the one
      the review caught). Nothing else rotates bot.log (no logrotate rule; tools/agent_watch only follows the rename).
      NOW: SessionRotatingFileHandler (a RotatingFileHandler) rolls over on the FIRST record of a new ET day when the
      file is already >= maxBytes, so a session's lines stay in one file; within a day it rolls only past HARD_FACTOR x
      maxBytes (a runaway DEBUG day), the old guard kept as a backstop. The file's day is seeded from its mtime, so a
      restart mid-session never rolls (same day), and the 09:15 wake after a big file rolls before the session's first
      line. backupCount and the names (bot.log.1 ... .5) are unchanged. emit / format / every line are unchanged; the
      roll check never raises (an error falls back to "do not roll").
"""
from __future__ import annotations

import logging
import logging.handlers
import os
import time
from datetime import datetime
from typing import Optional

HARD_FACTOR = 4            # within one ET day roll only past 4 x maxBytes (200 MB at 50): a runaway-volume backstop


def et_day(ts: float) -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(float(ts), ZoneInfo("America/New_York")).date().isoformat()
    except Exception:                                           # noqa: BLE001
        return ""


class SessionRotatingFileHandler(logging.handlers.RotatingFileHandler):
    """RotatingFileHandler that rolls at the first record of a new ET day (file >= maxBytes), and inside a day only past
    HARD_FACTOR x maxBytes."""

    def __init__(self, filename, mode="a", maxBytes=0, backupCount=0, encoding=None, delay=False, **kw):
        super().__init__(filename, mode=mode, maxBytes=maxBytes, backupCount=backupCount, encoding=encoding,
                         delay=delay, **kw)
        self._day: Optional[str] = None
        try:
            if os.path.exists(self.baseFilename) and os.path.getsize(self.baseFilename) > 0:
                self._day = et_day(os.path.getmtime(self.baseFilename))
        except Exception:                                       # noqa: BLE001
            self._day = None

    def _size(self) -> int:
        try:
            if self.stream is not None:
                self.stream.seek(0, 2)
                return int(self.stream.tell())
            return int(os.path.getsize(self.baseFilename)) if os.path.exists(self.baseFilename) else 0
        except Exception:                                       # noqa: BLE001
            return 0

    def shouldRollover(self, record) -> bool:                   # noqa: N802 (the stdlib's name)
        try:
            if self.maxBytes <= 0:
                return False
            if os.path.exists(self.baseFilename) and not os.path.isfile(self.baseFilename):
                return False                                    # the stdlib's guard (/dev/null and the like)
            day = et_day(getattr(record, "created", None) or time.time())
            size = self._size()
            new_day = bool(day) and day != self._day
            if new_day:
                self._day = day
                return size >= self.maxBytes
            return size >= self.maxBytes * HARD_FACTOR
        except Exception:                                       # noqa: BLE001
            return False
