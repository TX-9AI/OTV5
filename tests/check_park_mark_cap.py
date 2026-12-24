#!/usr/bin/env python3
"""
tests/check_park_mark_cap.py  v5.0
v5.0  2026-12-24  OTV5 r218 (PARK.8; REC-20261222-4) — new. A PARK ENTRY NEVER POSTS ABOVE THE MARK. The operator,
      2026-10-30: "we ladder in from aggressive to mark & never worse than mark". 12-22 QQQ's paper PARK (667P) posted
      BUY 7 @ 1.48 on a 1.44 / 1.45 quote through r188's lead limit (r185 TIGHT: ask 1.45 + q90 0.029): over the ask
      and over the 1.445 mark. DRIVEN THROUGH THE REAL PATHS (EntryEngine._place_single_leg -> _oneshot_entry, live
      against tests/broker_harness via check_mark_rapid's harness and fake clock; paper through execution/paper_fill).
  K1  lead_entry.mark_cap: a buy over the postable mark comes down to snap_fill(mid, "buy") (up to the tick, never
      above the ask: r177's mark rung); a buy at / under it is unchanged; a sell under it comes up to snap_fill(mid,
      "sell"); an unusable quote or no limit is returned unchanged; MARK_CAP_STRATEGIES == ("PARK",)
  K2  THE 12-22 REPLAY: the logged book (1.44 / 1.45, delta -0.57, dU 0, v +0.007/s, QQQ) - lead_limit still prices
      1.48 (r188 unchanged), mark_cap brings it to 1.45, never above the mark 1.445 rounded up to the tick
  K3  LIVE, a PARK fire on a tight quote (3.40 / 3.42, r185 TIGHT prices over the ask): exactly ONE LIMIT order, at the
      postable mark 3.41 (<= the mark 3.41, never the ask); the post line says "PARK MARK CAP"
  K4  PAPER, the same fire posts the same ONE price 3.41; a wide quote (3.40 / 3.50, map-led) posts <= the mark too
  K5  Runaway is unchanged: the same tight quote on a RunawayContinuation fire posts lead_limit's price exactly (over
      the mark), and its line carries no MARK CAP
  K6  the one shot stays one shot: the capped PARK order rests, is never re-priced while the fire keeps asking, and
      after its cancel the fire is SPENT (no re-post)
  K7  pins: entry_engine applies mark_cap only for MARK_CAP_STRATEGIES, after the limit-is-None refusal and before the
      post; no config / env / configure.sh key
Red on r217 (a5d77a1): K1 (no mark_cap), K2, K3, K4, K6, K7. No broker is reached.
Run:  python3 tests/check_park_mark_cap.py   (needs the venv's tastytrade)
"""
import os
import re
import sys
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import tempfile                                                 # noqa: E402
_TD = tempfile.mkdtemp(prefix="check_park_mark_cap.")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_FEED_DB", "f.db"), ("OT_COUNTERFACTUAL_DIR", "cf"),
               ("OT_LOG_FILE", "bot.log"), ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "BOT_HEARTBEAT"), ("OT_ALERT_SPOOL", "alert_spool.jsonl")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "SOFI"
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_mark_rapid as H                                # the harness: clock, market, broker
    from execution import lead_entry as LE
except SystemExit:
    print("NOT RUN - tests/check_mark_rapid could not import its harness")
    sys.exit(2)
EE, STREAM, CLOCK = H.EE, H.STREAM, H.CLOCK
_LINES = []


class _Cap:
    def write(self, s):
        _LINES.append(s)

    def flush(self):
        pass


def _hook_log():
    import logging
    h = logging.StreamHandler(_Cap())
    h.setLevel(logging.INFO)
    logging.getLogger("execution.entry_engine").addHandler(h)
    logging.getLogger("execution.entry_engine").setLevel(logging.INFO)


PARK_ET = H.ENTRY_ET.replace(hour=11, minute=1, second=5)    # inside PARK's entry window (09:49 is outside it)


def setup():
    H._setup(PARK_ET)
    H.CLOCK.base = PARK_ET.timestamp()
    EE._RESTING.clear()
    EE._SPENT.clear()
    del _LINES[:]


def book(**kw):
    d = dict(sym=STREAM, bid=3.40, ask=3.50, q_rx=1000.0, delta=0.0, gamma=0.0, known=1000.0, u=None, u_rx=None,
             u_at_q=None, v=0.0)
    d.update(kw)
    return NS(**d)


def fire(paper, bid, ask, strategy="PARK"):
    b = H.CountingBroker()
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, bid, ask)])
        r = EE.EntryEngine(paper_trading=paper)._place_single_leg(H.signal(H.contract(bid, ask), strategy), 1)
    return b, r


def k1():
    a = LE.mark_cap(book(bid=3.40, ask=3.42), 3.45, "SOFI", "buy")
    b = LE.mark_cap(book(bid=3.40, ask=3.42), 3.40, "SOFI", "buy")
    c = LE.mark_cap(book(bid=1.44, ask=1.45), 1.48, "QQQ", "buy")
    d = LE.mark_cap(book(bid=3.40, ask=3.42), 3.38, "SOFI", "sell")
    e = LE.mark_cap(book(bid=0.0, ask=-1.0), 3.45, "SOFI", "buy")
    f = LE.mark_cap(book(), None, "SOFI", "buy")
    g = LE.mark_cap(book(bid=3.40, ask=3.50), 3.47, "SOFI", "buy")
    check("K1a a buy over the postable mark comes down to it (3.40 / 3.42 mark 3.41: 3.45 -> 3.41)",
          a == (3.41, True, 3.41), f"{a}")
    check("K1b a buy at / under the mark is unchanged (3.40 stays 3.40, capped False)", b == (3.40, False, 3.41), f"{b}")
    check("K1c a half-tick mark rounds UP to the tick, never above the ask (1.44 / 1.45: 1.48 -> 1.45)",
          c == (1.45, True, 1.45), f"{c}")
    check("K1d a sell under the mark comes UP to it (3.38 -> 3.41)", d == (3.41, True, 3.41), f"{d}")
    check("K1e an unusable quote / no limit is returned unchanged", e == (3.45, False, None) and f == (None, False, None),
          f"{e} {f}")
    check("K1f a wide quote: 3.47 on 3.40 / 3.50 -> the mark 3.45", g == (3.45, True, 3.45), f"{g}")
    check("K1g MARK_CAP_STRATEGIES == ('PARK',)", getattr(LE, "MARK_CAP_STRATEGIES", None) == ("PARK",))


def k2():
    now = PARK_ET.timestamp()
    bk = book(sym=".QQQ261222P667", bid=1.44, ask=1.45, q_rx=now - 0.17, known=now - 0.05, delta=-0.57, gamma=0.0,
              u=667.10, u_rx=now, u_at_q=667.10, v=0.007)
    lim, why, cls = LE.lead_limit(bk, now, "QQQ")
    cap = LE.mark_cap(bk, lim, "QQQ", "buy")
    check("K2a 12-22 QQQ 667P 11:01:05: lead_limit still prices 1.48 on 1.44 / 1.45 (r185 TIGHT; r188 unchanged)",
          lim == 1.48 and cls == "POST" and "TIGHT" in why, f"{lim} {cls} {why}")
    check("K2b ... and the PARK mark cap posts 1.45 (the 1.445 mark up to the tick, never over the ask)",
          cap[0] == 1.45 and cap[1] and cap[0] <= bk.ask, f"{cap}")


def k3():
    setup()
    b, r = fire(False, 3.40, 3.42)
    want_led = LE.lead_limit(book(bid=3.40, ask=3.42), CLOCK.time(), "SOFI")[0]
    line = " ".join(x for x in _LINES if "BUY 1 order" in x)
    check("K3a the tight quote's led price is over the mark (the fixture bites: lead_limit > 3.41)",
          want_led is not None and want_led > 3.41, f"{want_led}")
    check("K3b LIVE PARK: exactly ONE LIMIT order, at the postable mark 3.41", r == (None, "", 0)
          and H.posts(b) == [3.41] and b.types == ["Limit"] and len(b.working()) == 1, f"{r} {H.posts(b)} {b.types}")
    check("K3c the post line says PARK MARK CAP", "PARK MARK CAP 3.41" in line, line[-300:])


def k4():
    setup()
    fire(True, 3.40, 3.42)
    pr = [round(x.limit, 4) for x in EE._RESTING.values()]
    check("K4a PAPER PARK posts the same ONE price 3.41", pr == [3.41], f"{pr}")
    setup()
    fire(True, 3.40, 3.50)
    pr = [round(x.limit, 4) for x in EE._RESTING.values()]
    check("K4b PAPER PARK on a wide quote (3.40 / 3.50) posts <= the mark 3.45", len(pr) == 1 and pr[0] <= 3.45, f"{pr}")


def k5():
    setup()
    b, r = fire(False, 3.40, 3.42, "RunawayContinuation")
    want = LE.lead_limit(book(bid=3.40, ask=3.42), CLOCK.time(), "SOFI")[0]
    line = " ".join(x for x in _LINES if "BUY 1 order" in x)
    check("K5 Runaway unchanged: lead_limit's price exactly, over the mark, no MARK CAP",
          H.posts(b) == [want] and want > 3.41 and "MARK CAP" not in line, f"{H.posts(b)} want {want} {line[-200:]}")


def k6():
    setup()
    b = H.CountingBroker()
    sig = None
    with H.bind(b, EE):
        CLOCK.market = H.Market(b, [(0, 3.40, 3.42)])            # a static book: the capped 3.41 never fills
        sig = H.signal(H.contract(3.40, 3.42), "PARK")
        EE.EntryEngine(paper_trading=False)._place_single_leg(sig, 1)
    for _ in range(3):                                          # the plan keeps asking every 15 s tick (45 s)
        CLOCK.sleep(15.0)
        with H.bind(b, EE):
            EE.EntryEngine(paper_trading=False)._place_single_leg(sig, 1)
    rest45 = (list(H.posts(b)), b.n["delete"])
    CLOCK.sleep(15.0)                                           # 60 s: ONE_SHOT_GONE_TIMEOUT
    with H.bind(b, EE):
        EE.EntryEngine(paper_trading=False)._place_single_leg(sig, 1)
    why = list(EE._SPENT.values())[0]["why"] if EE._SPENT else ""
    CLOCK.sleep(15.0)
    with H.bind(b, EE):
        EE.EntryEngine(paper_trading=False)._place_single_leg(sig, 1)
    check("K6a the capped PARK order rests and is never re-priced while the fire keeps asking (one post 3.41, no cancel "
          "at 45 s)", rest45 == ([3.41], 0), f"{rest45}")
    check("K6b at 60 s it is cancelled ONE_SHOT_GONE_TIMEOUT, the fire SPENT, and a further ask posts nothing",
          why == "ONE_SHOT_GONE_TIMEOUT" and b.n["delete"] == 1 and H.posts(b) == [3.41], f"{why} {b.n} {H.posts(b)}")


def k7():
    src = open(os.path.join(ROOT, "execution", "entry_engine.py")).read()
    body = src[src.index("def _oneshot_entry("):src.index("def resting_block(")]
    i_none = body.find('logger.info("[oneshot] %s BUY not posted - %s", occ, lwhy)')
    i_cap = body.find("if pid[0] in _LE.MARK_CAP_STRATEGIES:")
    i_post = body.find("key = _lr.intent_key(")
    check("K7a mark_cap is applied in _oneshot_entry for MARK_CAP_STRATEGIES, after the None refusal, before the post",
          0 < i_none < i_cap < i_post and "_LE.mark_cap(book, limit, INSTRUMENT, \"buy\")" in body,
          f"{i_none} {i_cap} {i_post}")
    le = open(os.path.join(ROOT, "execution", "lead_entry.py")).read()
    ce = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    check("K7b no env / config / configure.sh key for the cap",
          not re.search(r"os\.environ[^\n]*MARK_CAP|getenv[^\n]*MARK_CAP", le + body) and "MARK_CAP" not in ce)


def run(fn):
    try:
        fn()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check(f"{fn.__name__.upper()} raised {type(exc).__name__}: {exc}", False)


def main():
    print("check_park_mark_cap")
    _hook_log()
    for fn in (k1, k2, k3, k4, k5, k6, k7):
        run(fn)
    print("=" * 60)
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {sorted(set(FAILED))}")
        return 1
    print("GREEN — a PARK one-shot never posts above the mark; Runaway and the one shot unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
