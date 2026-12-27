"""
utils/balance_continuity.py  v5.0
v5.0  2026-12-27  OTV5 r228 (BAL.1; REC-20261226-1; the operator's yes 2026-12-26) — new. A LIVE BOX PROVES THE ACCOUNT'S
      CASH MOVED ONLY BY TRADING. The operator's concern is the account's funds being used to buy crypto and moved off
      the exchange, not an unauthorized trade. Live boxes only (config.PAPER_TRADING False: QQQ and SPX in cash mode);
      a paper box never calls this module. Always on: no env key, no config key, no configure.sh item.
        CLOSE  (pass_, the first observing pass at or after the day's bell + CLOSE_DELAY_S, 16:01 ET / 13:01 on a half
               day, before the 16:05 conductor; once a day - an UNREAD close is asked again at the next passes,
               CLOSE_TRIES reads a day at most): the broker's net liquidating value and cash balance
               (Account.get_balances, the read buying_power already makes) and the account's transactions since the
               day's reference (Account.get_history) -> the EOD verdict; the close is stored as the next start's prior.
        START  (start_check, main() after the startup reconcile, every live start - the 09:15 wake and any restart):
               today's balance against the stored prior close, and every transaction since it -> the START verdict.
      THE RULES (each transaction is classed from its type / sub-type / instrument type, never its free text alone):
        crypto          an instrument type, type or sub-type naming crypto, a "/USD" symbol -> RED (reason crypto)
        money movement  a Money Movement that is not interest / a dividend / a fee, or any type or sub-type naming a
                        withdrawal, deposit, transfer, ACH, journal, wire, disbursement, check or ACAT -> RED
                        (reason money_movement)
        trade           Trade / Receive Deliver (any underlying: other boxes and hand trades share the account) - explains
        interest / fee  explains
        anything else   RED (reason unrecognised)
        START cash gap  cash now - prior close cash - the net value of every transaction executed since the prior close;
                        |gap| > START_TOL_USD ($0.01, the operator's rule: equal to the cent once booked interest and fees
                        are counted) -> RED (cash_gap). Interest or fees dated on/after the prior close's day but stamped
                        before its time are added once before the gap is called (a late-posted credit).
        EOD cash gap    the day's cash change - the net value of every transaction since the day's reference (the
                        day's first START, else the prior close) -> RED (cash_gap) beyond tol.
        EOD P&L gap     this box's booked P&L (closed today, live rows: actual fills, gross) - the gross value of this
                        box's own trades at the broker (its instrument family); the fees are the broker's (value -
                        net value), so "cash change = booked P&L - fees + everything else the list explains". Beyond tol
                        -> RED (pnl_gap). Skipped (said) while this box holds an open position.
        tol             EOD_TOL_BASE_USD $1.00 + EOD_TOL_PER_CONTRACT_USD $0.01 x the option contracts traded in the
                        window: the broker carries each fee to the cent, but a regulatory / clearing fee is a fractional-
                        cent estimate (is_estimated_fee) rounded per fill and re-posted at its final amount, at most a cent
                        a contract; the $1 floor covers the rounding of a day's average fill prices.
      VERDICTS: GREEN / RED / NOPRIOR (START with no stored prior close: the first live day - the money-movement scan
      still runs over the last LOOKBACK_DAYS) / UNREAD (a broker read failed: logged with the exception's class name
      only, NOT a mismatch, nothing paged - main's r220 ALRT.3 pages a failing broker read). One line each:
        [balance-continuity] START verdict=GREEN reasons=- | cash $.. nlv $.. | ...
      RED pages once per phase per day in a process (a restart checks again and may page again):
      notifications/alert_manager.send_balance_mismatch_alert (code RCU, critical: sent direct AND written for control -
      the r220 path). Nothing here ever logs or pages an account number, a credential, a token or a transaction's
      description: dollar amounts, counts, reason words and a verdict only.
      State: balance_continuity.json beside the derived store (follows OT_DERIVED_DB; never pushed to S3). No RTH call:
      two broker reads at start and two at the close. Gate tests/check_balance_continuity.py.
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Optional

logger = logging.getLogger(__name__)

FILE = "balance_continuity.json"
TAG = "[balance-continuity]"
START_TOL_USD = 0.01
EOD_TOL_BASE_USD = 1.00
EOD_TOL_PER_CONTRACT_USD = 0.01
CLOSE_DELAY_S = 60              # after the bell: the last fills and their fees post
CLOSE_GIVE_UP = (20, 0)         # no close read after 20:00 ET (the box is down by then)
LOOKBACK_DAYS = 4               # NOPRIOR: scan a weekend and a holiday back for money movement
VERDICTS = ("GREEN", "RED", "NOPRIOR", "UNREAD")
REASONS = ("money_movement", "crypto", "unrecognised", "cash_gap", "pnl_gap")

_BENIGN = re.compile(r"interest|dividend|\bfee|fees\b|rebate", re.I)
_MONEY = re.compile(r"withdraw|deposit|transfer|\bach\b|journal|wire|disburse|\bcheck\b|acat", re.I)
_CRYPTO = re.compile(r"crypto", re.I)
_TRADE_TYPES = ("trade", "receive deliver")

CLOSE_TRIES = 3                 # an UNREAD close is asked again at the next passes, at most this many reads a day
_STATE: Dict[str, object] = {"paged": set(), "eod_day": None, "tries": 0}


def path() -> str:
    from utils.paths import derived_db_path
    return os.path.join(os.path.dirname(derived_db_path()), FILE)


def reset() -> None:
    """Tests: forget this process's state (a restart)."""
    _STATE.update(paged=set(), eod_day=None, tries=0)


def load() -> dict:
    try:
        with open(path(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except Exception:                                           # noqa: BLE001
        return {}


def _save(d: dict) -> None:
    p = path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, sort_keys=True)
    os.replace(tmp, p)


def _f(v) -> float:
    try:
        return float(v or 0)
    except Exception:                                           # noqa: BLE001
        return 0.0


def _s(v) -> str:
    return str(getattr(v, "value", v) or "")


def _utc(v) -> Optional[datetime]:
    if v is None or v == "":
        return None
    try:
        x = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return (x if x.tzinfo else x.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    except Exception:                                           # noqa: BLE001
        return None


def _usd(x: float) -> str:
    return ("-" if x < 0 else "") + "$%s" % format(abs(x), ",.2f")


def _sgn(x: float) -> str:
    return ("+" if x >= 0 else "-") + "$%s" % format(abs(x), ",.2f")


def _family(instrument: str) -> set:
    from data.tasty_client import _underlying_family
    return _underlying_family(instrument)


def classify(t, family: set) -> str:
    """One transaction -> crypto | money | trade_own | trade_other | benign | unrecognised."""
    typ, sub, ins = _s(getattr(t, "transaction_type", "")), _s(getattr(t, "transaction_sub_type", "")), \
        _s(getattr(t, "instrument_type", ""))
    sym = _s(getattr(t, "symbol", ""))
    if _CRYPTO.search(ins) or _CRYPTO.search(typ) or _CRYPTO.search(sub) or sym.upper().endswith("/USD"):
        return "crypto"
    if _MONEY.search(typ) or _MONEY.search(sub):
        return "money"
    if typ.lower() == "money movement":
        return "benign" if _BENIGN.search(sub) else "money"
    if typ.lower() in _TRADE_TYPES:
        root = _s(getattr(t, "underlying_symbol", "")).upper()
        if not root:
            s = sym.lstrip(".")
            root = s[:-15].strip().upper() if len(s) > 15 else s.strip().upper()
        return "trade_own" if root and root in family else "trade_other"
    if _BENIGN.search(typ) or _BENIGN.search(sub):
        return "benign"
    return "unrecognised"


def _contracts(t) -> float:
    return abs(_f(getattr(t, "quantity", 0))) if "option" in _s(getattr(t, "instrument_type", "")).lower() else 0.0


def summarize(txns, family: set) -> dict:
    s = {"n": 0, "net": 0.0, "own_value": 0.0, "own_net": 0.0, "own_contracts": 0.0, "other_net": 0.0,
         "benign_net": 0.0, "contracts": 0.0, "money": 0, "crypto": 0, "unrecognised": 0, "flagged_net": 0.0}
    for t in txns:
        k = classify(t, family)
        net = _f(getattr(t, "net_value", 0))
        s["n"] += 1
        s["net"] += net
        s["contracts"] += _contracts(t)
        if k == "trade_own":
            s["own_value"] += _f(getattr(t, "value", 0))
            s["own_net"] += net
            s["own_contracts"] += _contracts(t)
        elif k == "trade_other":
            s["other_net"] += net
        elif k == "benign":
            s["benign_net"] += net
        else:
            s[k if k in ("money", "crypto") else "unrecognised"] += 1
            s["flagged_net"] += net
    return s


def _read_balance(account, session):
    from data.tasty_client import sdk_result
    bal = sdk_result(account.get_balances(session))
    cash, nlv = getattr(bal, "cash_balance", None), getattr(bal, "net_liquidating_value", None)
    if cash is None:
        raise ValueError("no cash_balance")
    return float(cash), (float(nlv) if nlv is not None else None)


def _read_txns(account, session, start_date):
    from data.tasty_client import sdk_result
    return list(sdk_result(account.get_history(session, start_date=start_date, page_offset=None)) or [])


def _broker(account, session):
    if account is None or session is None:
        from data.tasty_client import get_account, get_session
        session = session or get_session()
        account = account or get_account()
    return account, session


def _et(dt: datetime):
    from utils.time_utils import ET
    return dt.astimezone(ET)


def _reasons(s: dict, gaps: Dict[str, float]) -> list:
    r = []
    if s["money"]:
        r.append("money_movement")
    if s["crypto"]:
        r.append("crypto")
    if s["unrecognised"]:
        r.append("unrecognised")
    r += [k for k, over in gaps.items() if over]
    return r


def _page(phase: str, instrument: str, day: str, reasons: list, s: dict, detail: str, pager) -> bool:
    key = (phase, day)
    if key in _STATE["paged"]:
        logger.warning("%s %s: RED again - already paged this %s today", TAG, phase, phase)
        return False
    _STATE["paged"].add(key)
    try:
        if pager is None:
            from notifications.alert_manager import get_alert_manager
            pager = get_alert_manager().send_balance_mismatch_alert
        pager(instrument, phase, reasons, int(s.get("money", 0)), int(s.get("crypto", 0)), detail)
        return True
    except Exception as exc:                                    # noqa: BLE001
        logger.error("%s %s: the CRITICAL page could not be sent (%s)", TAG, phase, type(exc).__name__)
        return False


def _line(phase: str, verdict: str, reasons: list, body: str) -> str:
    return "%s %s verdict=%s reasons=%s | %s" % (TAG, phase, verdict, ",".join(reasons) or "-", body)


def _unread(phase: str, exc: Exception) -> dict:
    # the exception's CLASS only: a broker error's text can carry the account number in its URL
    ln = _line(phase, "UNREAD", [], "broker read failed (%s) - not a mismatch; the broker-read page (r220) "
               "covers a failing session" % type(exc).__name__)
    logger.warning(ln)
    return {"verdict": "UNREAD", "reasons": [], "line": ln}


def start_check(instrument: str, now: Optional[datetime] = None, account=None, session=None, pager=None) -> dict:
    """START: today's cash against the stored prior close, and every transaction since it. Never raises."""
    try:
        from utils.time_utils import now_et
        now = now or now_et()
        day = _et(now).strftime("%Y-%m-%d")
        st = load()
        prior = st.get("close") if isinstance(st.get("close"), dict) else None
        if prior and str(prior.get("day", "")) >= day:          # a close stored today is not a prior close
            prior = st.get("prev_close") if isinstance(st.get("prev_close"), dict) else None
        try:
            account, session = _broker(account, session)
            cash, nlv = _read_balance(account, session)
            p_ts = _utc(prior.get("ts")) if prior else None
            since = (_et(p_ts).date() if p_ts else (_et(now) - timedelta(days=LOOKBACK_DAYS)).date())
            raw = _read_txns(account, session, since)
        except Exception as exc:                                # noqa: BLE001
            return _unread("START", exc)
        fam = _family(instrument)
        if prior and p_ts:
            after = [t for t in raw if (_utc(getattr(t, "executed_at", None)) or p_ts) > p_ts]
            s = summarize(after, fam)
            gap = round(cash - _f(prior.get("cash")) - s["net"], 2)          # to the cent
            late = ""
            if abs(gap) > START_TOL_USD:
                seen = {id(t) for t in after}
                extra = [t for t in raw if id(t) not in seen and classify(t, fam) == "benign"
                         and str(getattr(t, "transaction_date", "") or "") >= _et(p_ts).date().isoformat()]
                if extra:
                    s2 = summarize(after + extra, fam)
                    gap2 = round(cash - _f(prior.get("cash")) - s2["net"], 2)
                    if abs(gap2) <= START_TOL_USD:
                        s, gap, late = s2, gap2, " (incl. %d late-dated interest/fee item(s))" % len(extra)
            reasons = _reasons(s, {"cash_gap": abs(gap) > START_TOL_USD})
            verdict = "RED" if reasons else "GREEN"
            body = ("cash %s (prior close %s at %s ET) nlv %s | change %s = transactions %s (trades %s, interest/fees "
                    "%s, %d transaction(s)%s; money movement %d, crypto %d, unrecognised %d) | gap %s (tol %s)" % (
                        _usd(cash), _usd(_f(prior.get("cash"))), _et(p_ts).strftime("%Y-%m-%d %H:%M"),
                        _usd(nlv) if nlv is not None else "?", _sgn(cash - _f(prior.get("cash"))), _sgn(s["net"]),
                        _sgn(s["own_net"] + s["other_net"]), _sgn(s["benign_net"]), s["n"], late, s["money"],
                        s["crypto"], s["unrecognised"], _sgn(gap), _usd(START_TOL_USD)))
        else:
            s = summarize(raw, fam)
            reasons = _reasons(s, {})
            verdict = "RED" if reasons else "NOPRIOR"
            body = ("cash %s nlv %s | no stored prior close (the first live start) - the cash test starts at the next "
                    "close; transactions since %s: %d (money movement %d, crypto %d, unrecognised %d)" % (
                        _usd(cash), _usd(nlv) if nlv is not None else "?", since.isoformat(), s["n"], s["money"],
                        s["crypto"], s["unrecognised"]))
        ln = _line("START", verdict, reasons, body)
        (logger.error if verdict == "RED" else logger.info)(ln)
        if not (isinstance(st.get("start"), dict) and st["start"].get("day") == day):
            st["start"] = {"day": day, "ts": now.astimezone(timezone.utc).isoformat(), "cash": round(cash, 2),
                           "nlv": round(nlv, 2) if nlv is not None else None}
        st["last_start"] = {"day": day, "verdict": verdict, "reasons": reasons}
        _save(st)
        if verdict == "RED":
            _page("START", instrument, day, reasons, s, body, pager)
        return {"verdict": verdict, "reasons": reasons, "line": ln, "summary": s}
    except Exception as exc:                                    # noqa: BLE001
        logger.error("%s START: the check failed (%s) - no verdict", TAG, type(exc).__name__)
        return {"verdict": None, "reasons": [], "line": ""}


def _booked_today():
    """(booked gross P&L of today's closed LIVE rows, open live rows) from the trade store."""
    from database.trade_logger import get_trade_logger
    tl = get_trade_logger()
    return float(sum(_f(r["pnl_usd"]) for r in tl._closed_today_rows())), len(tl.get_open_trades_live())


def eod_check(instrument: str, now: Optional[datetime] = None, account=None, session=None, pager=None,
              booked_fn: Optional[Callable] = None) -> dict:
    """EOD: the day's cash change against every transaction since the day's reference, and this box's booked P&L
    against its own trades at the broker. Stores the close. Never raises."""
    try:
        from utils.time_utils import now_et
        now = now or now_et()
        day = _et(now).strftime("%Y-%m-%d")
        st = load()
        ref = st.get("start") if isinstance(st.get("start"), dict) and st["start"].get("day") == day else None
        if ref is None and isinstance(st.get("close"), dict) and str(st["close"].get("day", "")) < day:
            ref = st["close"]
        try:
            account, session = _broker(account, session)
            cash, nlv = _read_balance(account, session)
            r_ts = _utc(ref.get("ts")) if ref else None
            raw = _read_txns(account, session, _et(r_ts).date() if r_ts else _et(now).date())
        except Exception as exc:                                # noqa: BLE001
            return _unread("EOD", exc)
        fam = _family(instrument)
        booked, n_open = (booked_fn or _booked_today)()
        if r_ts is not None:
            s = summarize([t for t in raw if (_utc(getattr(t, "executed_at", None)) or r_ts) > r_ts], fam)
            change = cash - _f(ref.get("cash"))
            tol = round(EOD_TOL_BASE_USD + EOD_TOL_PER_CONTRACT_USD * s["contracts"], 2)
            cash_gap = round(change - s["net"], 2)
            own_fees = s["own_value"] - s["own_net"]
            pnl_gap = round(booked - s["own_value"], 2) if not n_open else 0.0
            ptol = round(EOD_TOL_BASE_USD + EOD_TOL_PER_CONTRACT_USD * s["own_contracts"], 2)
            reasons = _reasons(s, {"cash_gap": abs(cash_gap) > tol, "pnl_gap": abs(pnl_gap) > ptol})
            verdict = "RED" if reasons else "GREEN"
            pnl = ("booked P&L %s - fees %s = %s vs this box's broker trades %s net (gap %s, tol %s)" % (
                _sgn(booked), _usd(own_fees), _sgn(booked - own_fees), _sgn(s["own_net"]), _sgn(pnl_gap), _usd(ptol))
                if not n_open else "P&L test skipped: %d open position(s) on this box" % n_open)
            body = ("cash %s nlv %s | day change %s since %s ET = transactions %s (this box %s, other trades %s, "
                    "interest/fees %s, %d transaction(s); money movement %d, crypto %d, unrecognised %d) | cash gap "
                    "%s (tol %s) | %s" % (
                        _usd(cash), _usd(nlv) if nlv is not None else "?", _sgn(change),
                        _et(r_ts).strftime("%Y-%m-%d %H:%M"), _sgn(s["net"]), _sgn(s["own_net"]), _sgn(s["other_net"]),
                        _sgn(s["benign_net"]), s["n"], s["money"], s["crypto"], s["unrecognised"], _sgn(cash_gap),
                        _usd(tol), pnl))
        else:
            s = summarize(raw, fam)
            reasons = _reasons(s, {})
            verdict = "RED" if reasons else "NOPRIOR"
            body = ("cash %s nlv %s | no reference today (no START, no prior close) - this close becomes the next "
                    "start's prior; transactions today: %d (money movement %d, crypto %d, unrecognised %d)" % (
                        _usd(cash), _usd(nlv) if nlv is not None else "?", s["n"], s["money"], s["crypto"],
                        s["unrecognised"]))
        ln = _line("EOD", verdict, reasons, body)
        (logger.error if verdict == "RED" else logger.info)(ln)
        if isinstance(st.get("close"), dict) and str(st["close"].get("day", "")) < day:
            st["prev_close"] = st["close"]
        st["close"] = {"day": day, "ts": now.astimezone(timezone.utc).isoformat(), "cash": round(cash, 2),
                       "nlv": round(nlv, 2) if nlv is not None else None}
        st["eod_day"] = day
        st["last_eod"] = {"day": day, "verdict": verdict, "reasons": reasons}
        _save(st)
        if verdict == "RED":
            _page("EOD", instrument, day, reasons, s, body, pager)
        return {"verdict": verdict, "reasons": reasons, "line": ln, "summary": s}
    except Exception as exc:                                    # noqa: BLE001
        logger.error("%s EOD: the check failed (%s) - no verdict", TAG, type(exc).__name__)
        return {"verdict": None, "reasons": [], "line": ""}


def close_due(now: datetime) -> bool:
    """A trading day, at/after its bell + CLOSE_DELAY_S, before CLOSE_GIVE_UP."""
    from utils import market_calendar
    from utils.time_utils import ET
    e = _et(now)
    if not market_calendar.is_trading_day(e.date()):
        return False
    bell = ET.localize(datetime.combine(e.date(), market_calendar.close_time(e.date())))
    return e >= bell + timedelta(seconds=CLOSE_DELAY_S) and (e.hour, e.minute) < CLOSE_GIVE_UP


def pass_(instrument: str, paper: bool, now: Optional[datetime] = None, **kw) -> Optional[dict]:
    """main's observing pass: the close read, once a day, LIVE only. Never raises."""
    try:
        if paper:
            return None
        from utils.time_utils import now_et
        now = now or now_et()
        if not close_due(now):
            return None
        day = _et(now).strftime("%Y-%m-%d")
        if _STATE.get("eod_day") != day:
            _STATE.update(eod_day=day, tries=0)
        if _STATE["tries"] >= CLOSE_TRIES or load().get("eod_day") == day:
            return None
        _STATE["tries"] = int(_STATE["tries"]) + 1
        return eod_check(instrument, now=now, **kw)
    except Exception as exc:                                    # noqa: BLE001
        logger.debug("%s pass skipped: %s", TAG, type(exc).__name__)
        return None
