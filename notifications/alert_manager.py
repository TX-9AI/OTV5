"""
notifications/alert_manager.py  v5.9
v5.9  2026-12-27  OTV5 r228 (BAL.1; REC-20261226-1) — NEW send_balance_mismatch_alert(instrument, phase, reasons, money,
      crypto, detail): utils/balance_continuity's RED verdict (START at a live start, EOD after the close): money moved
      in the account (a withdrawal / transfer / ACH / journal / wire, or crypto), a transaction it cannot class, or the
      cash balance / booked P&L does not reconcile with the broker's transactions. Code RCU (alert_route CRITICAL_CODES:
      sent direct AND written for control, the r220 path) and the words "BALANCE RECONCILE MISMATCH" (CRITICAL_RE on the
      box and in control's triage). Carries dollar amounts, counts and reason words only - never an account number, a
      credential or a transaction's description. Every other send_* is unchanged.
v5.8  2026-12-24  OTV5 r220 (ALRT.3; REC-20261223-7) — NEW send_broker_read_failed_alert(instrument, fails, since_et,
      error) and send_broker_read_restored_alert(instrument, fails, failing_for_s). 12-23: every box logged "Intraday
      reconcile: broker read failed ... invalid_grant" from 11:10 to 12:53 ET and nothing paged. The failure page uses
      code RCU (alert_route CRITICAL_CODES: sent direct AND written for control) and reads "BROKER READ FAILING"; main
      sends it once per episode on a LIVE box only. The recovery line is code MSG (routine, routed). Alert only; every
      other send_* is unchanged.
v5.7  2026-12-04  OTV5 r176 (FEED.16; INCIDENT BLIND_20261203) — send_blind_alert(..., reraise=None): main._blind_reraise
      passes 1, 2, .. for a page sent INTO an open blind episode (the > 120 s page of a LIVE box, then every 15 min in
      RTH); the page reads "STILL BLIND <N> min" after the blind seconds and meta carries "reraise": N. reraise None:
      the page is byte for byte as before. The words "BOT IS BLIND" stay, so control classes it as before (BLIND /
      BLIND_LIVE). Alert only. Gate tests/check_blind_live_critical.py B2, B5.
v5.6  2026-12-01  OTV5 r171 (ROUTE.3) — send_adopted_alert(..., paper=None) passes meta mode LIVE / PAPER (paper None =
      config.PAPER_TRADING, the box's own mode; the broker reconcile that adopts runs on a live box only), so an
      adoption on a LIVE box is critical in notifications/alert_route v5.2 (sent direct AND written for control) and
      control's alert_triage v1.1 reads the same mode. The page's words are unchanged. Gate tests/check_alert_direct.py
      A3.
v5.5  2026-11-11  OTV5 r107 (RETIRE.5 follow-up) — send_entry_alert loses its butterfly line: no butterfly can be entered since r103 (the generic fly entry is removed). Every live entry page reads as before.
v5.4  2026-11-04  OTV5 r74 (BLIND.1) — ONE PAGE PER BLIND EPISODE. send_blind_alert(..., managing=None): when the bot
      is in a blind episode (main._blind_tick: it stays up and manages from REST marks) the caller passes the open
      count and the BOT IS BLIND page carries "bot STAYS UP, managing N open position(s) from TastyTrade REST marks;
      no new entries until the bars return" (meta "managing"). The separate "FEED BLIND ... STAYS UP" page r74 first
      built is gone. managing=None: the page is unchanged. Operator 2026-11-04: "Yes" (fold it into BOT IS BLIND).
v5.3  2026-11-02  (PAGE.2) — ON A MANAGED BOX CONTROL DELIVERS THE ALERT. _send(msg, code, ref, meta=None) hands the
      unescaped text to notifications/alert_route.route(), which on a managed box writes the full alert as an
      `[alert] {json}` line for control's router and sends it from the box only when it is critical (always, and
      control dedups) or control's ack file is stale (fallback); a routed alert control does not ack in 30 s is sent
      from the box. Not managed: unchanged (the box sends, nothing else). The escape, the ALERT line, the [page] line
      after it and the return value stay; managed + routed returns True (accepted by control). send_blind_alert,
      send_sight_restored_alert, send_startup_alert and send_shutdown_alert pass meta (cause, open count, paper,
      a one-line brief) so control can group them. Gate tests/check_alert_route.py; check_alert_page P1-P9 unchanged.
v5.2  2026-10-26  (PAGE.1) — THE BOT PAGES CONTROL WITH ONE SHORT LINE IN bot.log. _send(msg, code="MSG", ref="")
      keeps everything it did (escape, Telegram, the ALERT line, the return value) and then, on a managed box, writes
      `[page] <CODE> [ref]` through notifications/pager.py (logger notifications.pager). Each send_* passes its code
      (UP DN ENT EXT SUM HCF BLD SEE RCU EXR SLC ADP ORF PHN RCV; ref = the trade id's first 8 chars where there is
      one); every other `_send` caller in the tree is unchanged and pages MSG. PAGE_CODES is the fixed table; an
      unknown code is written as MSG. The page never raises and never changes what _send returns.
      Gate tests/check_alert_page.py P1-P9.
v5.1  2026-10-25  (ALRT.1) — send_circuit_breaker_alert IS DELETED. A no-op that only logged ("not sent to Telegram"),
      kept "so existing callers don't break" — and it had ZERO callers in this tree and in day_trader_pro (measured
      2026-09-29 and again 2026-10-25); the catastrophic cap pages through risk/risk_manager.py's own _send. Dead code
      that read as a live alert. The module singleton and get_alert_manager() below it are untouched (r67's scar).
      Gate tests/check_alert_dead_method.py D1-D3.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
v4.5  2026-09-27  OTV4TEST r165 (EXP.1) — send_exercise_footprint_alert: shares in the account
      are what an exercise or assignment leaves. Pages ONCE per episode (a key per symbol and
      share count) - it is a real emergency, WA 17, not a routine line.
v4.4  2026-09-20  OTV4TEST r68 (BOX.11) — THE BOOT ALERT SAYS WHETHER AN AGENT
      SESSION IS UP. Operator: "on a reboot, I get a telegram notification of
      the new ip address. Can I get added to that 'Claude is up' ... and 'Agent
      not available' if it fails." It sits beside the IP because both answer
      one question — can he get onto this box and start working now. THREE
      states, not two: `up (<mode>)`, `NOT AVAILABLE (<reason>)`, or `status
      unknown` when the stamp is absent or stale, because a missing field and a
      failed lookup must not look alike (§0.5, r22's own rule for the IP).
      Read from `utils/agent_status`; NEVER waits and never blocks the alert
      (§29). No new message and no second credential store (§18a).

v4.3  2026-09-13  OTV4TEST r22 — THE BOOT ALERT CARRIES THE BOX'S PUBLIC IP.
      Operator: the public IP changes on every stop/start, so getting onto a
      misbehaving box meant the AWS console and its two-factor login first —
      "a big goat rope when I need on there immediately". `send_startup_alert`
      now appends `IP <address>`, or `IP unavailable (<reason>)` — a named
      absence, never a silently missing field. Sourced from
      checkip.amazonaws.com, verified to equal the console's Public IPv4 for
      this instance; parsed as an IP rather than trusted as text; bounded at
      3 s so it cannot hold the boot. IMDS was not used because it cannot be
      exercised from this box's assistant session, and an untestable path does
      not ship. check_startup_alert A1-A5.
v4.2  2026-09-06  r292 / DEV.10 — `send_blind_alert`'s DRILL CALLER IS GONE.
      `tests/blind_alert_selftest.py` never existed in otv4: the devtools item
      shelling it answered "can't open file" on all fifteen boxes and STILL
      reported 15/15, because of its own `; true` — which its own banner had
      warned about ("the tally cannot see the drill's exit code").
      🔑 THE ITEM WAS CUT RATHER THAN THE SCRIPT REBUILT. This alert has FIRED
      FOR REAL — QQQ, seized on a full disk — which is better evidence than any
      rehearsal: real conditions, real path, real delivery. A drill proves a
      path BEFORE you need it; this one was proven BY needing it.
      ⚠️ `drill=True` IS KEPT. It costs nothing, and if a drill is ever built it
      must take the REAL path, which means calling this rather than a parallel
      script.
v4.1  2026-08-25  r65 EXORCISM: every mention of the retired classification
      system removed - identifiers, comments, docstrings, schema. The word
      does not appear in this tree. Full accounting: REMOVAL_LOG (delivery).

Alert routing and de-duplication.

v4.0  2026-08-19  Ported from options_trader_v3 at the OTV4 split.

INHERITED DOCTRINE
MEASUREMENTS AND CONSTRAINTS CARRIED FROM v3 - NOT A CHANGELOG.
Dated release framing and trivia are stripped; what remains is the
reasoning behind the thresholds, the design guarantees, and the
defects that recur when forgotten. WORKING_AGREEMENT 32 requires
this block be read before the file is edited.

notifications/alert_manager.py — Telegram alerts for options_trader.
v3.0 — original release (Twilio SMS)
replaced Twilio SMS with Telegram
stripped down to exactly 4 essential alerts:
        bot started, bot stopped, trade entered, trade closed (win/loss).
        (circuit breaker is implied by no further entry alerts —
        operator can check status.py for the reason if curious).
added send_daily_summary(): a deliberate end-of-day P&L
        rollup sent at ~15:50 ET BEFORE the control server's shutdown sweep.
        Fee-adjusted net is the headline number. This is the 5th alert, and
        it is intentional (once/day, not spam). It is a pure formatter: the
        caller (the EOD task) computes the summary dict from the trade DB.
restart & flatten self-identification: send_startup_alert()
        carries restart_type ('fresh boot' vs 'service restart'); new
        send_recovery_alert() (a live position resumed, with box symbol and a
        CARRIED-overnight flag for a weekly held across sessions),
        send_orphan_cleared_alert() (expired ghosts swept, starting flat), and
        send_hard_close_failure_alert() (position still open past 15:45 —
        retrying to 16:00, needs a manual check). Replaces the old symbol-less
        raw _send in main.py.
broker-reconcile alerts: send_adopted_alert() (a position
        discovered open at the broker with no DB plan, now adopted+managed; a
        lone short raises it to a loud anomaly), send_phantom_closed_alert()
        (DB rows the broker no longer shows, closed), and
        send_reconcile_unavailable_alert() (broker read failed/empty — fell back
        to DB-only recovery, closed nothing).
HTML-ESCAPE EVERY OUTGOING MESSAGE. v1.9 made the drill
        honest, and it immediately caught a real one: the DRILL recovery notice
        reached Telegram on all 29 boxes while the DRILL blind alert failed on
        all 29. Same _send, same credentials, same box — the only difference was
        CONTENT. TelegramSender posts with parse_mode="HTML", so an unescaped
        `<` in the payload makes Telegram reject the whole message with a 400.
        The drill's synthetic `newest_bar=<drill>` was the trigger.
        THIS IS A PRODUCTION BUG, NOT A DRILL ARTIFACT. The blind alert
        interpolates forensic fields from record_blindness AND live position
        descriptions from trades.db — any `<`, `>` or `&` in either kills it.
        Worse, main.py's own fallback string was
        "<position read FAILED — check manually>", so a DB failure DURING a blind
        alert produced an unsendable alert: the page dies exactly when two things
        have gone wrong at once, which is when it matters most.
        Escaping is applied in _send so EVERY alert is covered, not just the two
        I happened to be looking at. Verified first that nothing in
        notifications/ uses intentional HTML markup (<b>, <code>, <a href>), so
        this changes no existing message's appearance.
_send() RETURNS WHETHER IT ACTUALLY SENT. It never did, and
        TelegramSender.send() has returned a bool since v3.0 — _send simply threw
        it away. That discarded boolean is why the blind-alert DRILL reported
        "sent" on 29 boxes while nothing left the machine: credentials live in the
        systemd unit as Environment= lines, a manual SSH run inherits none of
        them, telegram_configured() is False, send() returns False and logs at
        DEBUG, and every layer above was blind to it.
        Now _send returns the bool and send_blind_alert / send_sight_restored_alert
        propagate it, so a caller CAN check. Purely additive — every existing
        caller ignores the return and behaves exactly as before. The information
        was present at each layer and dropped at each; this stops dropping it.
send_blind_alert() / send_sight_restored_alert(): the
        operator's requirement is that ANY condition blinding the bot — the feed
        going down, stale data, a dead heartbeat, or anything else — pages
        IMMEDIATELY and logs the exact conditions that caused it. Defined on the
        SYMPTOM rather than an enumerated cause list, because a cause list only
        ever covers the failures already thought of.
        The hole it closes: `_feed_alive()` proves the PRODUCER is running, not
        that the BARS are current, so a feed writing 15-minute-stale bars passed
        every check while every engine consumed delayed data (market_data v3.3).
        Complements — does not duplicate — the existing bot/service-down
        notification: that one fires when the bot STOPS, this one fires when the
        bot KEEPS RUNNING on data it cannot trust. Process alive, service green,
        trading blind was the uncovered middle.
        With OPEN POSITIONS on a live-cash box the alert says to go to TastyTrade
        and manage them by hand. Fires in PAPER too, tagged [PAPER] and without
        that instruction — an alarm that has never fired is one nobody knows
        works, and this exercises the path daily before go-live.
        Telegram carries a compact "look now" summary; the forensic detail goes
        to the log, captured at the FIRST blind tick rather than when the latch
        trips, because by alert time the conditions have often already changed.
        RTH-ONLY by construction: the tick loop only evaluates blindness inside
        the session, so an expected outage (maintenance wake, a box deliberately
        stopped, pre-open) never reaches this channel. The operator's framing is
        that Telegram is an EMERGENCY SERVICES channel — nothing routine goes
        there, or it stops being read. Detection and the record stay on outside
        RTH; only the paging and the log level are gated.
        drill=True prefixes an unmistakable DRILL marker.
        ⚠️ ITS CALLER IS GONE (r310). `tests/blind_alert_selftest.py` never
        existed in otv4 — the devtools item shelling it answered "can't open
        file" on every box and still reported 15/15, because of its own
        `; true`. The item was CUT rather than the script rebuilt: this alert
        has FIRED FOR REAL, on QQQ, when it seized up from a full disk, which
        is better evidence than a rehearsal. `drill=True` is kept because it
        costs nothing and the next drill — if there is one — must take the real
        path, which means calling this.
        failing to import degraded all 15 boxes to the v1.3 classifier for a
        full session and announced it only as a WARNING in each box's log —
        nobody saw it until the logs were read by hand. Trading was unaffected,
        but every conviction value logged that day came from a different engine
        than the one the epoch ladder calibrates against. A silent engine swap
        is a data-integrity event, so it now pages.
send_short_leg_closed_alert(): loud alarm when an intraday
        broker check finds a SHORT leg auto-closed by the broker while the long
        remains — protection removed, now managing the long on its own.
repo-wide v3.0 bump: Yahoo-Finance purge & data stream
        mapping optimization (all market data now flows from the single
        shared TastyTrade candle feed — see data/candle_feed.py). No logic
        change in this file.
"""

import html
import ipaddress
import logging
import urllib.request
from typing import Optional
from utils.time_utils import fmt_et_short
from config import INSTRUMENT
from notifications.pager import PAGE_CODES, page as _page     # v5.2 (PAGE.1)
from notifications.alert_route import route as _route          # v5.3 (PAGE.2)

logger = logging.getLogger(__name__)

# ── OTV4TEST r22 — THE BOX'S PUBLIC IP, ON THE BOOT ALERT ───────────────────
# Operator, 2026-09-13: the boot alert is how he learns a box is up, and the
# public IP CHANGES ON EVERY STOP/START — so reaching the box meant fighting the
# AWS console and its two-factor login first, at exactly the moment he needs to
# be on the box NOW. The IP rides the alert so Termius can connect straight away.
# 🔑 WHY checkip.amazonaws.com AND NOT THE INSTANCE METADATA SERVICE: IMDS is
# the more authoritative source, but it could not be exercised from this box's
# assistant session (the tool's permission layer refuses it), and a path that
# cannot be tested here does not ship here. checkip is AWS-operated, plain text,
# and was VERIFIED on 2026-09-13 to return exactly the Public IPv4 the EC2
# console shows for i-0b071815bfb8e2d6a — i.e. the box egresses from its own
# address, not a NAT, so this is the address that actually accepts SSH.
# ⚠️ IT DEPENDS ON THE SAME EGRESS THE ALERT ITSELF NEEDS. If this lookup cannot
# reach AWS, Telegram almost certainly cannot be reached either — so the lookup
# adds no new way for the boot alert to go missing.
PUBLIC_IP_URL = "https://checkip.amazonaws.com"
PUBLIC_IP_TIMEOUT_S = 3.0


def public_ip(timeout: Optional[float] = None, url: Optional[str] = None):
    """(ip, None) on success, (None, reason) on failure. NEVER raises.

    ⚠️ THE ANSWER IS PARSED AS AN IP ADDRESS, NOT TRUSTED AS TEXT. A captive
    portal, a proxy error page or a truncated read would otherwise be pasted
    straight into the alert — and a wrong address that LOOKS like an answer is
    worse than one that says it is missing.
    ⚠️ BOUNDED. It runs inline on the startup path, so it gives up after
    PUBLIC_IP_TIMEOUT_S rather than holding the bot's boot.
    """
    try:
        with urllib.request.urlopen(url or PUBLIC_IP_URL,
                                    timeout=timeout or PUBLIC_IP_TIMEOUT_S) as r:
            raw = r.read(64).decode("ascii", "replace").strip()
        return str(ipaddress.ip_address(raw)), None
    except ValueError:
        return None, "reply was not an IP address"
    except Exception as e:                                      # noqa: BLE001
        return None, type(e).__name__


class AlertManager:
    def __init__(self):
        try:
            from notifications.telegram_sender import TelegramSender
            self._tg      = TelegramSender()
            self._enabled = True
        except Exception as e:
            logger.warning(f"Telegram not available: {e}")
            self._tg      = None
            self._enabled = False

    def _send(self, msg: str, code: str = "MSG", ref: str = "", meta: Optional[dict] = None) -> bool:
        """True iff Telegram ACCEPTED the message for delivery (TG.1: the sender queues and retries; a final failure is logged by the courier as DROPPED).

        v1.9: TelegramSender.send() has always returned a bool; this discarded
        it, so no caller could ever distinguish "sent" from "silently disabled".
        Returning it changes nothing for existing callers and makes the drill
        able to fail honestly.
        """
        # v1.10 — escape BEFORE sending. TelegramSender uses parse_mode="HTML",
        # so a single unescaped `<` from a position description, a file path, or
        # a forensic field rejects the entire message with a 400. Applied here
        # rather than at each call site so no future alert can forget it.
        raw = str(msg)
        msg = html.escape(raw, quote=False)

        def _direct() -> bool:
            if self._enabled and self._tg:
                try:
                    return bool(self._tg.send(msg))
                except Exception as e:
                    logger.error(f"Telegram send failed: {e}")
            return False

        # v5.3 (PAGE.2) — who delivers: the box (standalone, critical, control down) or control's router. route()
        # never raises; the except is belt and braces so a router fault can only ever mean "send it from here".
        try:
            _via_box, sent = _route(code, ref, raw, _direct, meta)
        except Exception:                                       # noqa: BLE001
            sent = _direct()
        logger.info(f"ALERT: {msg}")
        # v5.2 (PAGE.1) — control's page, AFTER the send and the ALERT line. Managed boxes only; never raises, and
        # `sent` is returned untouched whatever the page does.
        try:
            _page(code, ref)
        except Exception:                                       # noqa: BLE001
            pass
        return sent

    # ── 1. Bot started ──────────────────────────────────────────────────────

    def send_startup_alert(self, paper: bool, instrument: str,
                            risk_usd: float,
                            restart_type: str = ""):
        mode = "PAPER" if paper else "LIVE"
        rt   = f" | {restart_type}" if restart_type else ""
        # r22 — the address to SSH to, or a NAMED absence. Never silently
        # omitted: "no IP field" and "lookup failed" must not look alike (§0.5).
        ip, why = public_ip()
        if ip is None:
            logger.warning("startup alert: public IP unavailable (%s)", why)
        ipf  = f" | IP {ip}" if ip else f" | IP unavailable ({why})"
        # r68 / BOX.11 — IS AN AGENT SESSION UP? The operator asked for this on
        # THIS message, beside the IP, because both answer the same question:
        # can he get onto this box and start working right now.
        # ⚠️ THREE STATES, NOT TWO, AND THE THIRD IS THE HONEST ONE. "up" and
        # "NOT AVAILABLE" are claims; when the stamp is missing or stale the
        # alert says UNKNOWN rather than guessing either way — r22's own rule
        # for the IP field one line above, that a missing field and a failed
        # lookup must not look alike (§0.5).
        # ⚠️ IT NEVER WAITS. §29 — nothing on this box may be load-bearing for
        # trading — so this reads whatever is on disk at send time and blocks
        # on nothing. The raiser is ORDERED before the bot so the stamp is
        # normally there; if it is not, the alert still goes out on time.
        agent = None
        try:
            from utils.agent_status import read as _agent_read
            agent = _agent_read()
        except Exception as exc:                                # noqa: BLE001
            logger.warning("startup alert: agent status unreadable (%s)", exc)
        agentf = f" | Claude {agent}" if agent else " | Claude status unknown"
        self._send(
            f"\U0001F680 OptionsBot [{mode}] STARTED | "
            f"{instrument}{rt}{ipf}{agentf} | "
            f"{fmt_et_short()}",
            code="UP", meta={"brief": (f"{ip}" if ip else "IP ?") + (f", Claude {agent}" if agent else ""),
                             "cause": mode + rt},
        )

    # ── 1b. Open position resumed after a restart ───────────────────────────

    def send_recovery_alert(self, instrument: str, position_desc: str,
                            contracts: int, entry_premium: float,
                            total_cost: float, strategy: str,
                            restart_type: str = "", carried: bool = False):
        """A LIVE (unexpired) position was found in the DB on startup and is
        being resumed. Self-identifies the box (instrument) and the restart type.
        `carried=True` means it survived from a PRIOR session (a weekly held
        overnight, or a position that leaked past the 15:45 flatten) — surfaced
        louder because it must be looked at, not just noted."""
        rt   = f" after {restart_type}" if restart_type else ""
        head = ("\u26A0\uFE0F OptionsBot CARRIED POSITION (from prior session)"
                if carried else "\u26A0\uFE0F OptionsBot RESUMED POSITION")
        self._send(
            f"{head} | {instrument} | "
            f"{position_desc} \u00d7{contracts} @ ${entry_premium:.2f} "
            f"(${total_cost:.2f} at risk) | {strategy}{rt} | now managing | "
            f"{fmt_et_short()}",
            code="RCV",
        )

    # ── 1c. Expired orphans auto-cleared on startup ─────────────────────────

    def send_orphan_cleared_alert(self, instrument: str, descs: list,
                                  restart_type: str = ""):
        """Expired open rows (their expiry date had passed) were auto-closed on
        startup. Distinct from a recovery — nothing live is being managed; the
        bot is starting flat. P&L on these is unrecorded (settlement unknown)."""
        n      = len(descs)
        joined = ", ".join(descs) if descs else "-"
        rt     = f" after {restart_type}" if restart_type else ""
        self._send(
            f"\U0001F9F9 OptionsBot cleared {n} expired orphan(s) | {instrument} | "
            f"{joined} | expiry had passed — auto-closed{rt} | starting flat | "
            f"{fmt_et_short()}",
            code="ORF",
        )

    # ── 1d. Hard-close (15:45) could not flatten a position ─────────────────

    def send_hard_close_failure_alert(self, instrument: str, trade_ids: list):
        """A position is STILL OPEN past the 15:45 hard cutoff and the forced
        close is not completing. The bot keeps retrying every tick until 16:00,
        but this needs a manual check before the EOD stop, or it becomes an
        overnight orphan."""
        ids = ", ".join(str(t)[:8] for t in trade_ids) if trade_ids else "-"
        self._send(
            f"\U0001F6A8 HARD CLOSE INCOMPLETE | {instrument} | "
            f"{len(trade_ids)} position(s) still OPEN past 15:45 — retrying to "
            f"16:00 | {ids} | MANUAL CHECK before the box is stopped | "
            f"{fmt_et_short()}",
            code="HCF", ref=str(trade_ids[0]) if trade_ids else "",
        )

    # ── 1e. Broker reconciliation (LIVE) ────────────────────────────────────

    def send_adopted_alert(self, instrument: str, position_desc: str,
                           contracts: int, entry_premium: float,
                           is_short: bool = False, anomaly: bool = False,
                           restart_type: str = "", paper: Optional[bool] = None):
        """A position was found open at the broker with no DB plan and has been
        adopted + is now managed on its own merit. A lone short (anomaly=True) is
        raised to a loud 🚨 — per the account's margin reality it should be
        near-impossible, so it warrants eyes."""
        rt   = f" after {restart_type}" if restart_type else ""
        side = "SHORT" if is_short else "long"
        # v5.6 (ROUTE.3): the box's mode rides along, so a LIVE adoption is critical here and on control alike
        if paper is None:
            try:
                from config import PAPER_TRADING as _pt
                paper = bool(_pt)
            except Exception:                                   # noqa: BLE001
                paper = None
        _meta = {"mode": "PAPER" if paper else "LIVE"} if paper is not None else None
        if anomaly:
            self._send(
                f"\U0001F6A8 ADOPTED LONE SHORT (anomaly) | {instrument} | "
                f"{position_desc} \u00d7{contracts} @ ${entry_premium:.2f} | "
                f"no defining long found — managing on its own merit{rt} | "
                f"CHECK margin/broker | {fmt_et_short()}",
                code="ADP", meta=_meta,
            )
        else:
            self._send(
                f"\U0001F91D OptionsBot ADOPTED POSITION ({side}) | {instrument} | "
                f"{position_desc} \u00d7{contracts} @ ${entry_premium:.2f} | "
                f"no DB plan — now managing{rt} | {fmt_et_short()}",
                code="ADP", meta=_meta,
            )

    def send_phantom_closed_alert(self, instrument: str, trade_ids: list):
        """DB rows the broker no longer shows open, closed (broker wins on
        existence). Informational — we stopped managing positions that aren't
        actually there."""
        # v3.6: entries may be plain trade_ids (truncate) or recovery
        # descriptions like "abcd1234 pnl=$-42.00@0.55" (show whole).
        ids = ", ".join(str(t) if " " in str(t) else str(t)[:8]
                        for t in trade_ids) if trade_ids else "-"
        self._send(
            f"\U0001F9F9 Closed {len(trade_ids)} phantom(s) | {instrument} | "
            f"{ids} | in DB but not at broker | {fmt_et_short()}",
            code="PHN",
        )

    def send_exercise_footprint_alert(self, instrument: str, equity: list, notional: float = 0.0):
        """r165 (EXP.1): shares in the account = an exercise or assignment happened."""
        desc = ", ".join(f"{e.get('direction','?')} {e.get('quantity')} {e.get('symbol')}" for e in equity)
        self._send(
            f"\U0001F6A8 SHARES IN THE ACCOUNT | {instrument} | {desc}"
            + (f" | ~${notional:,.0f} notional" if notional else "")
            + " | an option was exercised or assigned - flatten before the next open | "
            + f"{fmt_et_short()}",
            code="EXR",
        )

    def send_reconcile_unavailable_alert(self, instrument: str, reason: str = ""):
        """The broker position read failed or came back empty while the DB shows
        live rows. We fell back to DB-only recovery and closed NOTHING — never
        treat a bad read as 'broker is flat'."""
        why = f" ({reason})" if reason else ""
        self._send(
            f"\u26A0\uFE0F Broker reconcile unavailable{why} | {instrument} | "
            f"DB-only recovery, no positions closed | verify manually | "
            f"{fmt_et_short()}",
            code="RCU",
        )

    def send_broker_read_failed_alert(self, instrument: str, fails: int, since_et: str = "", error: str = "") -> bool:
        """r220 (ALRT.3) - a LIVE box's 10-minute broker read has failed `fails` times in a row (main sends it ONCE per
        episode). CRITICAL by its code (RCU): the bot cannot read the broker's positions, so a broker-side close or an
        unrecorded fill goes unseen until the read returns."""
        err = " ".join(str(error or "").split())[:160]
        return self._send(
            f"\U0001F534 BROKER READ FAILING | {instrument} | LIVE | the 10-minute broker read failed {int(fails)} times "
            f"in a row{(' since ' + since_et) if since_et else ''} | last error: {err or '?'} | the bot cannot see the "
            f"broker's positions - check the TastyTrade session / login | {fmt_et_short()}",
            code="RCU", meta={"cause": "broker_read_failed", "fails": int(fails), "paper": False, "error": err})

    def send_broker_read_restored_alert(self, instrument: str, fails: int, failing_for_s: float = 0.0) -> bool:
        """r220 (ALRT.3) - the broker read is clean again after a paged episode. Routine (MSG), once per episode."""
        return self._send(
            f"\u2705 Broker read restored | {instrument} | LIVE | clean again after {int(fails)} failed reads "
            f"({float(failing_for_s or 0) / 60.0:.0f} min) | {fmt_et_short()}",
            code="MSG", meta={"cause": "broker_read_restored", "fails": int(fails), "paper": False,
                              "failing_for_s": round(float(failing_for_s or 0), 1)})

    def send_balance_mismatch_alert(self, instrument: str, phase: str, reasons, money: int = 0, crypto: int = 0,
                                    detail: str = "") -> bool:
        """r228 (BAL.1) - the account's cash did not move by trading alone (utils/balance_continuity RED; once per phase
        per day). CRITICAL by its code (RCU) and by its words. No account number, credential or description."""
        why = ", ".join(str(r) for r in (reasons or ())) or "?"
        moved = int(money or 0) + int(crypto or 0)
        head = ("MONEY MOVED: %d money movement(s), %d crypto transaction(s) | GO TO TASTYTRADE NOW | " % (
            int(money or 0), int(crypto or 0))) if moved else ""
        return self._send(
            f"\U0001F534 BALANCE RECONCILE MISMATCH | {instrument} | LIVE | {phase} | {head}reasons: {why} | "
            f"{' '.join(str(detail or '').split())[:600]} | {fmt_et_short()}",
            code="RCU", meta={"cause": "balance_continuity", "phase": str(phase), "reasons": list(reasons or ()),
                              "money": int(money or 0), "crypto": int(crypto or 0), "paper": False})

    def send_blind_alert(self, instrument: str, snapshot: dict,
                         open_positions: Optional[list] = None,
                         paper: bool = True, blind_for_s: float = 0.0,
                         drill: bool = False, managing: Optional[int] = None,
                         reraise: Optional[int] = None) -> bool:
        """The bot cannot see. Page immediately and log what caused it.

        `snapshot` is market_data.last_blindness() — the record written at the
        MOMENT of failure, not reconstructed here, so the reported values are the
        ones that actually obtained when sight was lost.

        Telegram gets a short actionable line; the full field dump goes to the
        log, because a phone alert that needs scrolling is one that gets skimmed
        during exactly the minutes it matters.
        """
        cause = snapshot.get("cause", "UNKNOWN")
        tf = snapshot.get("timeframe", "?")
        fields = snapshot.get("fields", {})
        n_open = len(open_positions or [])

        # forensics first — this lands even if Telegram is down
        logger.error("BLIND ALERT | %s | cause=%s tf=%s blind_for=%.0fs "
                     "open_positions=%d paper=%s | %s",
                     instrument, cause, tf, blind_for_s, n_open, paper,
                     " ".join(f"{k}={v}" for k, v in fields.items()))
        for p in (open_positions or []):
            logger.error("BLIND ALERT | open position: %s", p)

        # A drill on an emergency-services channel must be UNMISTAKABLY a
        # drill, or the test is itself a false alarm and costs the channel its
        # credibility. Same code path as the real thing — that is the point of
        # exercising it — with the prefix as the only difference.
        tag = "\U0001F9EA DRILL — NOT REAL — " if drill else ""
        tag += "[PAPER] " if paper else ""
        why = f"{cause} on {tf}"
        detail = " ".join(f"{k}={v}" for k, v in list(fields.items())[:3])
        msg = (f"\U0001F534 {tag}BOT IS BLIND | {instrument} | {why} | "
               f"blind {blind_for_s:.0f}s | {detail} | ")
        if reraise is not None:
            # r176 (FEED.16): a page sent into an open episode (main._blind_reraise) says so
            msg += f"STILL BLIND {float(blind_for_s or 0) / 60.0:.0f} min (re-raise {int(reraise)}) | "
        if managing is not None:
            # r74 (BLIND.1): the bot is in a blind episode and STAYS UP - its own "stays up" note is folded in here
            # so a blind episode is ONE page (operator 2026-11-04 "Yes": fewer messages)
            msg += (f"bot STAYS UP, managing {int(managing)} open position(s) from TastyTrade REST marks; "
                    f"no new entries until the bars return | ")
        if n_open and not paper:
            # the only line in this file that asks for manual intervention
            descs = "; ".join(str(p) for p in open_positions[:3])
            msg += (f"\u26A0\uFE0F {n_open} OPEN POSITION(S): {descs} | "
                    f"GO TO TASTYTRADE NOW AND MANAGE THEM | ")
        elif n_open:
            msg += f"{n_open} open (paper) | "
        else:
            msg += "no open positions | "
        msg += fmt_et_short()
        return self._send(msg, code="BLD", meta={"cause": why, "open": n_open, "paper": bool(paper),
                                                 "drill": bool(drill), "detail": detail,
                                                 "blind_for_s": round(float(blind_for_s or 0), 1),
                                                 "managing": None if managing is None else int(managing),
                                                 "reraise": None if reraise is None else int(reraise)})

    def send_sight_restored_alert(self, instrument: str, blind_for_s: float,
                                  cause: str = "", drill: bool = False) -> bool:
        """Sight is back. Sent once per outage so a silent recovery never leaves
        the operator believing the box is still blind."""
        why = f" (was {cause})" if cause else ""
        pre = "\U0001F9EA DRILL — NOT REAL — " if drill else ""
        return self._send(
            f"\u2705 {pre}Sight restored{why} | {instrument} | "
            f"was blind {blind_for_s:.0f}s | {fmt_et_short()}",
            code="SEE", meta={"cause": cause, "drill": bool(drill),
                              "blind_for_s": round(float(blind_for_s or 0), 1)},
        )

    def send_short_leg_closed_alert(self, instrument: str,
                                    closed_desc: str, surviving: str):
        """An intraday broker check found a SHORT leg auto-closed by the broker
        while the long remains — the defined-risk structure is broken and the
        protection is gone. Loud on purpose."""
        self._send(
            f"\U0001F6A8 SHORT LEG CLOSED BY BROKER | {instrument} | "
            f"{closed_desc} | short gone, now holding: {surviving} | "
            f"protection removed — managing the long on its own | {fmt_et_short()}",
            code="SLC",
        )

    # ── 2. Bot stopped ──────────────────────────────────────────────────────

    def send_shutdown_alert(self, instrument: str, reason: str = ""):
        reason_str = f" | {reason}" if reason else ""
        self._send(
            f"\U0001F534 OptionsBot STOPPED | "
            f"{instrument}{reason_str} | "
            f"{fmt_et_short()}",
            code="DN", meta={"cause": reason or ""},
        )

    # ── 3. Trade entered ─────────────────────────────────────────────────────

    def send_entry_alert(self, record: dict):
        mode   = "PAPER" if record.get("paper_trade") else "LIVE"
        ticker = record.get("symbol", INSTRUMENT)
        self._send(
            f"\U0001F4C8 [{mode}] {ticker} {record.get('option_side','').upper()} "
            f"{record.get('strike','')} "
            f"\u00d7{record.get('contracts',0)} "
            f"@ ${record.get('entry_premium',0):.2f} "
            f"total=${record.get('total_cost',0):.0f} | "
            f"{fmt_et_short()}",
            code="ENT", ref=str(record.get("trade_id") or ""),
        )

    # ── 4. Trade closed — win/loss ───────────────────────────────────────────

    def send_exit_alert(self, trade_id: str, setup_type: str,
                         exit_premium: float, entry_premium: float,
                         pnl_usd: float, contracts: int, reason: str):
        sign = "+" if pnl_usd >= 0 else ""
        icon = "\u2705" if pnl_usd >= 0 else "\u274C"
        self._send(
            f"{icon} {INSTRUMENT} CLOSED {setup_type[:20]} | "
            f"pnl={sign}${pnl_usd:.2f} | "
            f"{fmt_et_short()}",
            code="EXT", ref=str(trade_id or ""),
        )

    # ── 5. End-of-day P&L summary (sent before shutdown sweep) ───────────────

    def send_daily_summary(self, summary: dict):
        """
        One deliberate EOD rollup. Called by the 15:50 ET EOD task AFTER
        positions are closed and orphans rechecked, BEFORE the control server
        stops the box.

        Expected `summary` keys (all optional; safe defaults applied):
            instrument : str   (defaults to config.INSTRUMENT)
            paper      : bool
            n_trades   : int
            wins       : int
            losses     : int
            gross_pnl  : float   (before fees)
            fees       : float   (total fees paid, positive number)
            net_pnl    : float   (gross minus fees — the headline)
            best       : float   (best single-trade net pnl)
            worst      : float   (worst single-trade net pnl)
            orphans    : int     (open/orphaned positions found at EOD; 0 = clean)
            note       : str     (optional freeform, e.g. 'circuit breaker hit')
        """
        instrument = summary.get("instrument", INSTRUMENT)
        mode       = "PAPER" if summary.get("paper", True) else "LIVE"
        n          = int(summary.get("n_trades", 0))
        wins       = int(summary.get("wins", 0))
        losses     = int(summary.get("losses", 0))
        gross      = float(summary.get("gross_pnl", 0.0))
        fees       = float(summary.get("fees", 0.0))
        net        = float(summary.get("net_pnl", gross - fees))
        orphans    = int(summary.get("orphans", 0))
        note       = summary.get("note", "")

        icon = "\u2705" if net >= 0 else "\u274C"
        net_s   = f"{'+' if net >= 0 else '-'}${abs(net):.2f}"
        gross_s = f"{'+' if gross >= 0 else '-'}${abs(gross):.2f}"

        lines = [
            f"\U0001F4CA {instrument} DAILY P&L [{mode}] {icon}",
            f"Trades: {n}  ({wins}W / {losses}L)",
            f"Net: {net_s}   (gross {gross_s}, fees -${abs(fees):.2f})",
        ]

        if n > 0 and ("best" in summary or "worst" in summary):
            best  = float(summary.get("best", 0.0))
            worst = float(summary.get("worst", 0.0))
            lines.append(f"Best {best:+.2f} · Worst {worst:+.2f}")

        # Orphan status is a safety signal — always surface it explicitly.
        if orphans > 0:
            lines.append(f"\u26A0\uFE0F {orphans} orphaned position(s) found — CHECK before restart!")
        else:
            lines.append("Orphans: none \u2713")

        if note:
            lines.append(f"_{note}_")

        lines.append(fmt_et_short())
        self._send("\n".join(lines), code="SUM")


# ── 🔴 r67 (2026-08-25) — RESTORED. ITS ABSENCE CRASH-LOOPED THE ENTIRE FLEET.
# `get_alert_manager()` declares `global _alert_manager` and reads it before
# assignment, so without this line the FIRST call raises
#     NameError: name '_alert_manager' is not defined
# and `main()` calls it during startup, before the tick loop. Every box died
# 1.0s after boot and systemd restarted it forever: AVGO showed NRestarts=23,
# ActiveState=activating, SubState=auto-restart.
#
# ⚠️ THE OUTAGE PRESENTED AS "ACTIVATING", WHICH READS LIKE A SLOW START.
# It was auto-restart — a crash loop wearing the costume of a boot. The
# operator spotted it from two screenshots eight minutes apart showing the
# same state; nothing else reported it.
#
# ⚠️ HOW IT WENT: collateral from the r65 exorcism, which deleted two alert
# methods from this file. A module-level singleton declaration sitting next to
# deleted code is exactly what a sweep removes without noticing — and NO CHECK
# CAUGHT IT, because `import alert_manager` succeeds fine. The NameError only
# exists at CALL time. `tests/check_singletons.py` now executes every
# get_*() accessor for this reason.
_alert_manager: "AlertManager | None" = None


def get_alert_manager() -> AlertManager:
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager
