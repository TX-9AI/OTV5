#!/usr/bin/env python3
"""
tests/check_cap_page_outcome.py  v5.0
v5.0  2026-12-29  OTV5 r239 (PAGE.3; REC-20261228-4; alert text only) — NEW. THE HARD CAP PAGE SAYS WHAT THE BOT DID.
      12-28 QQQ (the Runaway exit, ~09:44 ET): "HARD CAP - order 540396173 works 2, room 0, record remainder 5 — NOT
      replaced; cancelled and re-posted within the cap", while the order had already filled 5 of 5 at 2.03 (the
      remainder filled between the poll and the positions read, so room read 0; the cancel then failed on a filled
      order and nothing was re-posted).

  OFFLINE: the real ExitEngine's live poll loop (_confirm_and_book_live_exit -> _replace_close) against
  tests/check_exit_replace's broker (the SDK's replace_order, the real Cancel Requested sequence) on check_mark_rapid's
  fake clock. No network, no credentials.
  P1  THE 12-28 REPLAY: a PUT close of 5 with 5 held; 3 fill on the order, and the last 2 fill between the order read and
      the positions read of the r214 replace pre-check (room 0) -> exactly ONE close-cap page, naming the order, "works
      2, room 0, record remainder 5 — NOT replaced" and "the order had already FILLED 5 of 5 at 0.31 — nothing
      cancelled, nothing re-posted"; never "re-posted within the cap"; one order placed (no re-post), booked 5 at 0.31,
      flat, never short
  P2  THE PAGE WAITS FOR THE OUTCOME: in P1 the page is sent after the cancel was tried (the delete is in the broker's
      event list before the page), never at the refusal
  P3  A REAL CANCEL + RE-POST KEEPS ITS WORDS: check_exit_replace XR4d's scenario (a close of 1 appears beside ours: 2
      working, 2 held) -> ours is cancelled, confirmed dead and the re-post works 1; the first close-cap page says
      "cancelled and re-posted within the cap" with the same head ("works 2, room 1, record remainder 2 — NOT replaced")
  P4  A CANCEL THAT FAILS ON A WORKING ORDER: the broker refuses the cancel and the order still works -> the close-cap
      page says "the cancel failed — nothing re-posted; the same order resumes next tick" (never "re-posted within the
      cap"); the deadline page is unchanged; nothing else is placed
  P5  ORDERS UNCHANGED: P1's broker sequence is place, delete (no replace, no second place); P3's is place, delete,
      place (1); P4's is place, delete (refused), and nothing more this pass - exactly what r238 sends
  P6  TEXT ONLY: the close-cap kind is unchanged (once per trade); _cap_outcome makes no broker call (its source holds
      no account / session call); no config / env / configure.sh key
Red on r238 (6aef322): P1 P2 P4 (the page is sent at the refusal with "cancelled and re-posted within the cap") and P6
(no _cap_outcome). P3 P5 hold there by construction (the words kept, the orders unchanged).
Run:  python3 tests/check_cap_page_outcome.py   (needs the venv's tastytrade)
"""
import inspect
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
FAILED = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {str(detail)[:900]}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    import check_exit_replace as XR                            # the RB broker + live_pass on check_mark_rapid's harness
except SystemExit:
    print("NOT RUN - tests/check_exit_replace could not import its harness")
    sys.exit(2)
H, XE = XR.H, XR.XE
OCC = XR.OCC


class RaceBroker(XR.RB):
    """RB whose positions read, once armed, first fills what is left of the working close (the 12-28 race: the
    remainder fills between the poll's order read and the cap's positions read)."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.race_armed = False
        self.page_at = []

    async def get_positions(self, session, **kw):
        if self.race_armed:
            self.race_armed = False
            for oid in list(self.working()):
                self.fill(oid, 0.31)
        return await super().get_positions(session, **kw)


def pages():
    return [(k, m) for k, m in H.PAGES if k == "close-cap"]


def kinds(b):
    return [k for k, _t, _o in b.events]


def p1_p2():
    H._setup(H.EXIT_ET)
    b = RaceBroker()
    b.hold(OCC, 5, 0.40)
    rec = H.record(contracts=5)
    H.PAGES.clear()
    x = H.live_exit()
    seen = {"n": None}

    def page(tid, kind, msg):
        H.PAGES.append((kind, msg))
        if kind == "close-cap" and seen["n"] is None:
            seen["n"] = list(kinds(b))
    x._alert_live_exit_once = page

    def part(br):
        w = br.working()
        if w:
            br.fill(w[0], 0.31, qty=3)
            br.race_armed = True                                # the last 2 fill at the next positions read
    res = XR.live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32)], events=[(1.0, part)], x=x)
    pg = pages()
    txt = pg[0][1] if pg else ""
    oid = b.accepted[0] if b.accepted else "?"
    check("P1 THE 12-28 REPLAY: ONE close-cap page - the head (order, works 2, room 0, record remainder 5, NOT replaced) "
          "and 'the order had already FILLED 5 of 5 at 0.31 — nothing cancelled, nothing re-posted'; never 're-posted "
          "within the cap'; one order placed, booked 5 at 0.31, flat",
          len(pg) == 1 and f"order {oid} works 2, room 0, record remainder 5 — NOT replaced" in txt
          and "the order had already FILLED 5 of 5 at 0.31 — nothing cancelled, nothing re-posted" in txt
          and "re-posted within the cap" not in txt and b.n["place"] == 1 and res[-1].confirmed
          and abs(float(res[-1].fill_price) - 0.31) < 1e-9 and b.position(OCC) == 0,
          f"pages {pg} place {b.n['place']} res {res[-1]} pos {b.position(OCC)}")
    check("P2 THE PAGE WAITS FOR THE OUTCOME: the cancel (delete) was tried before the close-cap page was sent",
          seen["n"] is not None and "delete" in seen["n"], f"events at the page {seen['n']} all {kinds(b)}")
    return kinds(b)


def p3():
    H._setup(H.EXIT_ET)
    XR.STATS["on"] = False                                      # this scenario adds a close of its own (XR4d)
    try:
        b = XR.RB()
        b.hold(OCC, 2, 0.40)
        rec = H.record(contracts=2)
        H.PAGES.clear()
        XR.live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.0, 0.27, 0.29)],
                     events=[(1.0, lambda br: br.ext_close(OCC, 1))])
    finally:
        XR.STATS["on"] = True
    pg = pages()
    txt = pg[0][1] if pg else ""
    first = b.accepted[0] if b.accepted else "?"
    mine = [o for o in b.accepted if o != (b.accepted[1] if len(b.accepted) > 1 else None)]
    qty = [int(b.order(o).legs[0].quantity) for o in mine]
    check("P3 A REAL CANCEL + RE-POST KEEPS ITS WORDS: the FIRST close-cap page (the kind pages once per trade; the "
          "harness records every call) is 'order <first> works 2, room 1, record remainder 2 — NOT replaced; cancelled "
          "and re-posted within the cap'; the re-post works 1",
          len(pg) >= 1 and txt.endswith(f"order {first} works 2, room 1, record remainder 2 — NOT replaced; cancelled "
                                        f"and re-posted within the cap") and qty[:1] == [2]
          and all(q == 1 for q in qty[1:]) and len(qty) >= 2, f"pages {pg} qty {qty}")
    return [(k, o) for k, _t, o in b.events], first


def p4():
    H._setup(H.EXIT_ET)
    XR.STATS["on"] = False
    try:
        b = XR.RB()
        b.hold(OCC, 2, 0.40)
        rec = H.record(contracts=2)
        H.PAGES.clear()

        def other(br):
            br.ext_close(OCC, 1)
            br.cancel_mode = "raise"                            # the broker refuses the cancel; the order works on
        res = XR.live_pass(b, rec, "runaway_fizzle: x", [(0, 0.30, 0.32), (1.0, 0.27, 0.29)],
                           events=[(1.0, other)])
    finally:
        XR.STATS["on"] = True
    pg = pages()
    txt = pg[0][1] if pg else ""
    dl = [m for k, m in H.PAGES if k == "deadline"]
    check("P4 A CANCEL THAT FAILS ON A WORKING ORDER: the close-cap page says 'the cancel failed — nothing re-posted; "
          "the same order resumes next tick', never 're-posted within the cap'; the deadline page is unchanged",
          len(pg) == 1 and "NOT replaced; the cancel failed — nothing re-posted; the same order resumes next tick" in txt
          and "re-posted within the cap" not in txt and len(dl) == 1 and "cancel failed" in dl[0]
          and "resuming same order next tick" in dl[0] and not res[-1].confirmed,
          f"pages {H.PAGES} res {res[-1]}")
    return kinds(b), b


def main():
    print("check_cap_page_outcome")
    try:
        k1 = p1_p2()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("P1 raised", False, exc)
        k1 = None
    try:
        e3, first = p3()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("P3 raised", False, exc)
        e3, first = None, None
    try:
        k4, b4 = p4()
    except Exception as exc:                                    # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("P4 raised", False, exc)
        k4, b4 = None, None
    k3 = [k for k, _o in (e3 or [])]
    # P3: our first order is deleted and the re-post placed; the ext_close goes through the base place_order (no event)
    check("P5 ORDERS UNCHANGED: P1 = place, delete (no replace, no second place); P3 = place, delete, place ...; P4 = "
          "place, delete (refused), nothing more",
          k1 == ["place", "delete"] and k3[:3] == ["place", "delete", "place"] and "replace" not in k3[:3]
          and (e3 or [None, None])[1] == ("delete", first) and k4 == ["place", "delete"]
          and b4 is not None and b4.n["place"] == 1, f"P1 {k1} P3 {e3} P4 {k4}")
    src = inspect.getsource(XE.ExitEngine._cap_outcome) if hasattr(XE.ExitEngine, "_cap_outcome") else ""
    cfg = open(os.path.join(ROOT, "config.py")).read()
    conf = open(os.path.join(ROOT, "configure.sh")).read() if os.path.exists(os.path.join(ROOT, "configure.sh")) else ""
    xe = open(os.path.join(ROOT, "execution", "exit_engine.py")).read()
    check("P6 TEXT ONLY: _cap_outcome pages kind close-cap through _alert_live_exit_once and calls no broker; no "
          "CAP_PAGE knob in config / configure.sh / env",
          bool(src) and '"close-cap"' in src and "_alert_live_exit_once" in src
          and not re.search(r"account\.|session\b|get_order|delete_order|place_order", src)
          and not re.search(r"CAP_PAGE|CAP_OUTCOME", cfg + conf)
          and not re.search(r"(environ|getenv)[^\n]*CAP_", xe), "source / knob")
    if FAILED:
        print(f"RED — {len(FAILED)} failed: {FAILED}")
        return 1
    print("GREEN — the HARD CAP page says what the bot did")
    return 0


if __name__ == "__main__":
    sys.exit(main())
