"""
notifications/alert_route.py  v5.4
v5.4  2026-12-27  OTV5 r229 (ROUTE.4; REC-20261129-8, the OTV5 half; cash protection) — THE THREE ORDER-GUARD RED PAGES
      ARE CRITICAL. execution/order_guard's "ORDER GUARD — ...: order O FILLED after an error and is NOT in the DB",
      "ORDER GUARD [X] — leftover working order(s) O FILLED before the cancel" and "ORDER GUARD [X] — restart could
      not clear its working orders (...)" each name a broker position or order the box does not hold in its DB, and
      were routed as routine (held in control's paced queue). CRITICAL_RE now carries, word for word
      dtp r629's three (each anchored on the page's "ORDER GUARD" head): "ORDER GUARD .. FILLED after an error",
      "ORDER GUARD .. leftover working order(s) .. FILLED before the cancel" (the order ids sit between; anchored on
      "FILLED before the cancel" so the informational "restart found N leftover working order(s) and cancelled them
      ... part-filled" page stays routine) and "ORDER GUARD .. restart could not clear its working orders"; each goes
      direct AND is written via=direct for control (dedup by id). dtp alert_triage / alert_router CRIT_RE take the
      same three (the dtp half; tests/check_alert_direct A11 holds exact parity). Alert routing only.
v5.3  2026-12-04  OTV5 r176 (FEED.16; INCIDENT BLIND_20261203; REC-20261203-9, the box half) — A LIVE BOX BLIND FOR MORE
      THAN 120 s IN RTH IS AN EMERGENCY, EVEN WITH NO POSITION. 2026-12-03 NFLX (LIVE) was blind 09:37-15:45; its one
      BOT IS BLIND page (blind 45s, no open positions) was routed to control as info and nothing escalated. is_critical:
      code BLD whose meta says the box is LIVE (paper false - _paper_meta, the rule dtp alert_triage paper_box()
      applies), not a drill, blind_for_s > BLIND_LIVE_CRIT_S (120 s) and in RTH (utils.time_utils.is_rth on the box's
      clock) -> critical: sent direct AND written via=direct for control. The episode's first page (blind 45 s) is
      unchanged (routed); main._blind_reraise sends the > 120 s page and re-raises an open episode every
      BLIND_RERAISE_EVERY_S (15 min) in RTH (supersedes REC-20261203-3's n_open > 0 version: a BLIND with open live
      positions was and stays critical by its words "GO TO TASTYTRADE NOW"). dtp alert_triage (r598 BLIND.2) classes
      the same record BLIND_LIVE (critical). Alert only. Gate tests/check_blind_live_critical.py B1, B6.
v5.2  2026-12-01  OTV5 r171 (ROUTE.3) — EMERGENCIES REACH THE OPERATOR FROM THE BOX EVEN WHEN CONTROL IS DOWN. The
      operator, 2026-12-01: "The routine ones should come from you & the emergency ones should come to us both at the
      same so if anything happens to you (AWS problem, etc) I won't be left in the dark". Record / alert only: no
      order, price, timing or broker call changes anywhere.
      (1) CRITICAL_RE carries dtp alert_triage v1.1 / alert_router v0.4.1 (ROUTE.2)'s three cash-critical phrases
      WORD FOR WORD ("BOOKING FAILED AFTER A LIVE FILL", "ORDER GUARD .. still unresolved after", "UNRECORDED
      POSITION at the broker"; gate C6 compares them with control's source), plus the lost close the broker no longer
      holds ("no longer holds .. NO new close", exit_engine's lost-gone "Check the broker" page), the exit
      engine's 90 s net ("STILL NOT FILLED after") and this module's control-down notice ("control not acking").
      An ADOPTED position (code ADP) is critical unless its meta says the box is paper (mode PAPER, else paper true):
      the rule of dtp alert_triage v1.1 paper_box(), so both sides agree; alert_manager.send_adopted_alert passes the
      mode. Each goes direct AND is written via=direct for control (dedup by id), as every critical since v5.0.
      (2) THE CONTROL HEARTBEAT. control_watch_tick(): on a managed box, when control's ack file has been stale for
      CONTROL_DOWN_PAGE_S (180 s) of RTH (utils.time_utils.is_rth; counted from the later of the ack file's mtime and
      the first RTH tick of this process's RTH stretch, so a pre-open or a fresh restart never pages at once), the box pages ONE
      direct "control not acking for N s - alerts now direct" per outage; after it, ONE "control acking again" once
      the ack file has stayed fresh for CONTROL_UP_CONFIRM_S (60 s; a flap inside that window is the same outage).
      The recovery line goes through route() like any routine alert (control is up, so control sends it and folds
      the fleet's identical lines into one). EACH BOX PAGES ONCE PER OUTAGE: when control is down the boxes share
      nothing (no control, no shared file), so "only the first box" cannot be decided robustly - the box that would
      speak may be the one that is down - and the cost is one identical line per managed box per outage.
      start_control_watch() runs it on a daemon thread (CONTROL_WATCH_TICK_S); main.py starts it after the startup
      alert. It reads only the ack file the box already reads: no new service, no network call. Never raises.
      Gate tests/check_alert_direct.py A1-A3, A8-A11 (tests/check_alert_route.py R1-R10 unchanged).
v5.1  2026-11-08  (ROUTE.1) — note_direct(): an alert a box sends OUTSIDE the AlertManager (the disk guard) also writes
      its `[alert]` line, via=direct, so control sees it and triages it (dtp alert_triage, by event type) while the
      box still delivers it itself at once. The operator, 2026-11-08: "The telegram alerts should be flowing to
      control—that's your 'notification' when something happens." Unmanaged box: nothing written. Never raises.
v5.0  2026-11-02  (PAGE.2) — new. A MANAGED BOX HANDS ITS ALERTS TO CONTROL; CONTROL SENDS ONE PACED, GROUPED TELEGRAM
      QUEUE FOR THE FLEET. 2026-11-02 09:30 and 14:19 ET a dxFeed node failure made 3, then 8+, boxes each send its own
      "BOT IS BLIND" inside a minute; the operator: "we need that message routing slash queue triage more than ever".
      On a managed box (notifications/pager.is_managed(): capture.choice reads "managed") every AlertManager alert is
      written as ONE full line in bot.log through the pager logger:
          `<stamp> [INFO ] notifications.pager: [alert] {"id": .., "code": .., "sym": .., "via": .., "crit": .., ...}`
      (JSON, ASCII only, the text NOT HTML-escaped), which control's pager stream (day_trader_pro pager.py v0.2.0)
      reads and day_trader_pro alert_router.py groups, prioritises and paces into Telegram.
      THE BOX DECIDES WHO SENDS, PER ALERT (route()):
        - not managed                     -> the box sends; no [alert] line (unchanged from v5.2 alert_manager)
        - critical (CRITICAL_CODES, CRITICAL_RE: emergency, halt / catastrophic cap, kill switch, disk, the broker
          codes, a BLIND with live open positions)   -> the box sends direct AND writes via=direct; control records it
          and never re-sends it (dedup by id)
        - control healthy                 -> via=control; the box does NOT send; control acks it
        - control unhealthy               -> the box sends direct, via=direct
      CONTROL IS HEALTHY iff its ack file (CONTROL_ACK beside the capture choice file, written only by control's
      alert-router stream: each line control writes on the ssh channel's stdin replaces it) was modified within
      CONTROL_STALE_S by the box's own clock. A routed alert not named in the ack file within ACK_DEADLINE_S is sent
      direct by the watcher thread and a `[alerted] <id>` line tells control it was (control drops its queued copy).
      At process exit every still-unacked alert gets ACK_EXIT_WAIT_S, then is sent direct.
      ⚠️ route() NEVER RAISES and never blocks on the network: any fault in this module answers "send direct", so a
      broken router costs a duplicate, never an alert.
      ⚠️ NO NEW KNOB. The switch is the existing managed capture choice; the ack file path follows
      OT_CAPTURE_CHOICE_FILE's directory (already read by notifications/pager.py). Gate tests/check_alert_route.py.
"""

import atexit
import json
import logging
import os
import re
import threading
import time

from notifications import pager as _pager

logger = logging.getLogger("notifications.pager")     # the SAME logger as [page]: control's grep reads one name
logger.setLevel(logging.INFO)
_log = logging.getLogger(__name__)

CONTROL_STALE_S = 45.0        # control's stream writes its ack file every ~10 s; 45 s without one = control is down
ACK_DEADLINE_S = 30.0         # a routed alert control has not acked in 30 s is sent by the box itself
ACK_EXIT_WAIT_S = 3.0         # at exit, unacked alerts get this long before the box sends them
WATCH_TICK_S = 1.0

# Codes that are always the box's own job to deliver (control dedups its copy).
#   HCF hard close incomplete · EXR shares in the account · SLC short leg closed by the broker · RCU broker reconcile
#   unavailable
CRITICAL_CODES = frozenset({"HCF", "EXR", "SLC", "RCU"})
# ...and any alert whose words name an emergency, a halt, the kill switch, the disk or the broker.
CRITICAL_RE = re.compile(r"EMERGENCY|CATASTROPHIC|HALT|KILL[ _-]?SWITCH|DISK|RECONCILE MISMATCH|could not be "
                         r"cancelled|LONE SHORT|GO TO TASTYTRADE NOW|"
                         # v5.2 (ROUTE.3): dtp alert_triage v1.1 / alert_router v0.4.1's three, word for word
                         r"BOOKING FAILED AFTER A LIVE FILL|ORDER GUARD\b[^\n]*\bstill unresolved after|"
                         r"UNRECORDED POSITION at the broker|"
                         # v5.2 (ROUTE.3): the box's own - the lost-gone close, the 90 s net, control down
                         r"no longer holds\b[^\n]*\bNO new close|STILL NOT FILLED after|control not acking|"
                         # v5.4 (r229, ROUTE.4): execution/order_guard's three red pages (REC-20261129-8)
                         r"ORDER GUARD\b[^\n]*\bFILLED after an error|"
                         r"ORDER GUARD\b[^\n]*\bleftover working order\(s\)[^\n]*\bFILLED before the cancel|"
                         r"ORDER GUARD\b[^\n]*\brestart could not clear its working orders",
                         re.IGNORECASE)
# v5.2 (ROUTE.3): ADP (an adopted position) is critical unless the record says the box is paper (dtp paper_box).
CRITICAL_UNLESS_PAPER = frozenset({"ADP"})
# v5.3 (r176, FEED.16): a BOT IS BLIND page (BLD) from a LIVE box blind longer than this, in RTH, is critical.
BLIND_LIVE_CRIT_S = 120.0

# v5.2 (ROUTE.3): the control heartbeat
CONTROL_DOWN_PAGE_S = 180.0   # RTH seconds of a stale ack file before the box says so (once per outage)
CONTROL_UP_CONFIRM_S = 60.0   # the ack file fresh this long = control is back (one line); a flap inside = same outage
CONTROL_WATCH_TICK_S = 5.0

_state = {"src": None, "n": 0}
_lock = threading.Lock()
_pending = {}                 # id -> (deadline, text, sender, code)
_watch = {"thread": None, "atexit": False}
_ctl = {"rth_since": None, "paged": False, "up_since": None, "thread": None}


def ack_path() -> str:
    choice = _pager._choice_file()
    return os.path.join(os.path.dirname(choice) or ".", "control_ack")


def _src() -> str:
    """This process's id prefix: pid + start time, so a restarted bot's ids never collide with the old one's."""
    if _state["src"] is None:
        _state["src"] = "%x%04x" % (os.getpid(), int(time.time()) % 65536)
    return _state["src"]


def _next_id() -> str:
    with _lock:
        _state["n"] += 1
        return "%s.%d" % (_src(), _state["n"])


def _paper_meta(meta) -> bool:
    """v5.2: dtp alert_triage v1.1 paper_box(): True only when the record says paper (mode PAPER, else paper true)."""
    meta = meta or {}
    mode = meta.get("mode")
    if isinstance(mode, str) and mode.strip():
        return mode.strip().upper() == "PAPER"
    return meta.get("paper") is True


def blind_live_critical(code: str, meta: dict = None, now: float = None) -> bool:
    """v5.3 (r176, FEED.16): a BLD page from a LIVE box (meta paper not true), not a drill, blind for more than
    BLIND_LIVE_CRIT_S, in RTH. A missing or unreadable blind_for_s is not past the threshold. Never raises."""
    try:
        meta = meta or {}
        if str(code or "").upper() != "BLD" or _paper_meta(meta) or meta.get("drill") is True:
            return False
        if float(meta.get("blind_for_s") or 0.0) <= float(BLIND_LIVE_CRIT_S):
            return False
        return _rth(time.time() if now is None else now)
    except Exception:                                           # noqa: BLE001
        return False


def is_critical(code: str, text: str, meta: dict = None) -> bool:
    try:
        c = str(code or "").upper()
        if c in CRITICAL_CODES or CRITICAL_RE.search(str(text or "")):
            return True
        if blind_live_critical(c, meta):                                     # v5.3 (r176, FEED.16)
            return True
        return c in CRITICAL_UNLESS_PAPER and not _paper_meta(meta)         # v5.2 (ROUTE.3)
    except Exception:                                           # noqa: BLE001
        return True


def control_healthy(now: float = None) -> bool:
    """True iff control's ack file was refreshed within CONTROL_STALE_S (the box's own clock)."""
    try:
        age = (time.time() if now is None else now) - os.stat(ack_path()).st_mtime
        return -5.0 <= age <= float(CONTROL_STALE_S)
    except Exception:                                           # noqa: BLE001
        return False


def acked_ids() -> set:
    """The ids control's last ack line names. Format: `HB <epoch> <src>:<n>,<n>,... <src>:<n>...`."""
    try:
        with open(ack_path(), encoding="ascii", errors="replace") as fh:
            parts = fh.read(16384).split()
    except Exception:                                           # noqa: BLE001
        return set()
    out = set()
    if not parts or parts[0] != "HB":
        return out
    for tok in parts[2:]:
        src, _, ns = tok.partition(":")
        for n in ns.split(","):
            if n.isdigit():
                out.add("%s.%s" % (src, n))
    return out


def _instrument() -> str:
    try:
        from config import INSTRUMENT
        return os.environ.get("OT_INSTRUMENT") or INSTRUMENT
    except Exception:                                           # noqa: BLE001
        return os.environ.get("OT_INSTRUMENT", "?")


def _write(rec: dict) -> None:
    logger.info("[alert] " + json.dumps(rec, ensure_ascii=True, separators=(",", ":"), default=str))


def route(code: str, ref: str, text: str, send_direct, meta: dict = None):
    """Decide who delivers one alert. -> (sent_direct, accepted)

    `text` is the alert as the operator reads it (unescaped); `send_direct()` is the box's own Telegram send and
    returns its bool. accepted is True when control took it (via=control) or the direct send was accepted.
    NEVER raises: any fault here sends direct."""
    try:
        if not _pager.is_managed():
            return True, bool(send_direct())
        code = str(code or "MSG").upper()
        crit = is_critical(code, text, meta)
        healthy = control_healthy()
        via = "direct" if (crit or not healthy) else "control"
        aid = _next_id()
        rec = {"id": aid, "code": code, "ref": str(ref or "")[:8], "sym": _instrument(), "via": via,
               "crit": bool(crit), "ts": round(time.time(), 3), "text": str(text)[:3800]}
        for k, v in (meta or {}).items():
            if k not in rec and v is not None:
                rec[k] = v
        if via == "direct":
            ok = bool(send_direct())
            _write(rec)
            return True, ok
        with _lock:
            _pending[aid] = (time.time() + float(ACK_DEADLINE_S), text, send_direct, code)
        _write(rec)
        _ensure_watch()
        return False, True
    except Exception as e:                                      # noqa: BLE001
        _log.error("alert route failed (%s); sending direct", type(e).__name__)
        try:
            return True, bool(send_direct())
        except Exception:                                       # noqa: BLE001
            return True, False


def note_direct(code: str, text: str, meta: dict = None) -> bool:
    """Tell control about an alert this box already sent itself (outside route()). -> True if the line was written.
    via=direct, so control records and triages it and never re-sends it. NEVER raises."""
    try:
        if not _pager.is_managed():
            return False
        rec = {"id": _next_id(), "code": str(code or "MSG").upper(), "ref": "", "sym": _instrument(), "via": "direct",
               "crit": True, "ts": round(time.time(), 3), "text": str(text)[:3800]}
        for k, v in (meta or {}).items():
            if k not in rec and v is not None:
                rec[k] = v
        _write(rec)
        return True
    except Exception:                                           # noqa: BLE001
        return False


def check_pending(now: float = None, force: bool = False) -> list:
    """Send direct every routed alert past its deadline (or all unacked, `force`). -> the ids sent. Never raises."""
    sent = []
    try:
        now = time.time() if now is None else now
        with _lock:
            if not _pending:
                return sent
            items = list(_pending.items())
        acked = acked_ids()
        for aid, (deadline, _text, send_direct, _code) in items:
            if aid in acked:
                with _lock:
                    _pending.pop(aid, None)
                continue
            if force or now >= deadline:
                with _lock:
                    if _pending.pop(aid, None) is None:
                        continue
                try:
                    send_direct()
                except Exception:                               # noqa: BLE001
                    pass
                logger.info("[alerted] %s" % aid)
                _log.warning("alert %s not acked by control in %.0fs; sent direct", aid, ACK_DEADLINE_S)
                sent.append(aid)
    except Exception:                                           # noqa: BLE001
        pass
    return sent


def pending() -> int:
    with _lock:
        return len(_pending)


def flush_at_exit(wait_s: float = None) -> list:
    """Give control ACK_EXIT_WAIT_S to ack what is pending, then send the rest direct."""
    end = time.time() + (ACK_EXIT_WAIT_S if wait_s is None else wait_s)
    while pending() and time.time() < end:
        check_pending()
        time.sleep(0.2)
    sent = check_pending(force=True)
    if sent:
        try:                       # the courier may have started only now, after its own atexit slot
            from notifications import telegram_sender
            telegram_sender.flush()
        except Exception:                                       # noqa: BLE001
            pass
    return sent


def _watch_loop():
    while True:
        time.sleep(WATCH_TICK_S)
        check_pending()


def _ensure_watch():
    with _lock:
        th = _watch["thread"]
        if th is None or not th.is_alive():
            th = threading.Thread(target=_watch_loop, name="alert-route-watch", daemon=True)
            _watch["thread"] = th
            th.start()
        if not _watch["atexit"]:
            # registered after the Telegram courier's own atexit drain, so it runs BEFORE it (LIFO) and the direct
            # sends it makes are drained by the courier
            atexit.register(flush_at_exit)
            _watch["atexit"] = True


# ── v5.2 (ROUTE.3) — the control heartbeat ────────────────────────────────────────────────────────────────────────
def _ack_mtime():
    try:
        return os.stat(ack_path()).st_mtime
    except Exception:                                           # noqa: BLE001
        return None


def _rth(now: float) -> bool:
    try:
        from datetime import datetime
        from utils.time_utils import ET, is_rth
        return bool(is_rth(datetime.fromtimestamp(now, ET)))
    except Exception:                                           # noqa: BLE001
        return False


def _ctl_send(text: str) -> None:
    from notifications.alert_manager import get_alert_manager
    get_alert_manager()._send(text, code="MSG", meta={"ctl": "heartbeat"})


def control_watch_tick(now: float = None, send=None, rth=None):
    """One look at control's ack file. -> "down" / "up" when it paged this tick, else None. Never raises.

    managed only; `send(text)` delivers (default AlertManager._send: the down line is critical by its words, so it goes
    direct; the up line is routed like any routine alert); `rth(now)` defaults to utils.time_utils.is_rth."""
    try:
        if not _pager.is_managed():
            return None
        now = time.time() if now is None else float(now)
        send = _ctl_send if send is None else send
        rth = _rth if rth is None else rth
        if rth(now):
            if _ctl["rth_since"] is None:                       # the first RTH tick of this stretch (open / restart)
                _ctl["rth_since"] = now
        else:
            _ctl["rth_since"] = None
        if control_healthy(now):
            if not _ctl["paged"]:
                _ctl["up_since"] = None
                return None
            if _ctl["up_since"] is None:
                _ctl["up_since"] = now
            if now - _ctl["up_since"] < float(CONTROL_UP_CONFIRM_S):
                return None
            _ctl["paged"], _ctl["up_since"] = False, None
            send("\u2705 %s: control acking again - routine alerts come from control again" % _instrument())
            _log.warning("control is acking alerts again")
            return "up"
        _ctl["up_since"] = None                                 # a flap back down before the confirm: same outage
        if _ctl["paged"] or _ctl["rth_since"] is None:
            return None
        mt = _ack_mtime()
        stale = now - max(mt if mt is not None else 0.0, _ctl["rth_since"])
        if stale < float(CONTROL_DOWN_PAGE_S):
            return None
        _ctl["paged"] = True
        age = ("%.0f s" % (now - mt)) if mt is not None else ("%.0f s (no ack file)" % stale)
        send("\U0001F6A8 %s: control not acking for %s - alerts now direct from this box (routine ones too) until "
             "control returns" % (_instrument(), age))
        _log.warning("control not acking for %s; alerts go direct", age)
        return "down"
    except Exception as e:                                      # noqa: BLE001
        try:
            _log.warning("control watch tick failed (%s)", type(e).__name__)
        except Exception:                                       # noqa: BLE001
            pass
        return None


def _control_watch_loop():
    while True:
        time.sleep(CONTROL_WATCH_TICK_S)
        control_watch_tick()


def start_control_watch() -> bool:
    """Start the control heartbeat thread once, on a managed box only. -> True if it runs. Never raises."""
    try:
        if not _pager.is_managed():
            return False
        with _lock:
            th = _ctl["thread"]
            if th is None or not th.is_alive():
                th = threading.Thread(target=_control_watch_loop, name="alert-route-control-watch", daemon=True)
                _ctl["thread"] = th
                th.start()
        return True
    except Exception:                                           # noqa: BLE001
        return False
