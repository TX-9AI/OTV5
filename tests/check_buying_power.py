#!/usr/bin/env python3
"""tests/check_buying_power.py  v5.3
v5.3  2026-12-04  OTV5 r178 (MARK.2) — the LADDER is pinned for this check (execution/mark_order.PLAN_MODULE = {}): its Runaway / PARK records now post rapid mark orders by their plan files (PRICING = "mark"); the mechanics pinned here are the ladder plans' and every assertion is unchanged. The mark path: tests/check_mark_rapid.py.
v5.2  2026-11-11  OTV5 r107 (RETIRE.5 follow-up) — P3 RE-POINTED (WA 38.4): _place_butterfly is removed with the generic fly entry, so P3 pins it gone; P2, P4-P6 unchanged.
v5.1  2026-11-08  OTV5 r76 (RETIRE.1) — P5 RE-POINTED (WA 38.4): the ORB standing offer (_place_standing_offer) is removed with the ORB trade, so P5 pins
      it gone; P2-P4 and P6 (single leg, fly, credit vertical, paper) unchanged.
v5.0  2026-10-25  OTV5 r7 (SPLIT.1) — HEADER RESET AT THE LINEAGE SPLIT. Every entry below this line is the predecessor's history (cited by its own prefix); from here each change to this file counts v5.1, v5.2, ...
F5 — A LIVE ENTRY IS NOT POSTED IF THE ACCOUNT CANNOT PAY FOR IT.

v1.0  2026-10-05  r473. Found by OTV4TEST's live-readiness audit (F5): no live
      entry path read buying power. Operator ruling: live orders only.

OFFLINE: a fake async account whose get_balances returns a set
derivative_buying_power (or raises); no network. Drives the REAL entry paths.

  P1  buying_power.affordable: enough -> ok; short -> refused with both figures;
      get_balances raising -> refused (fails closed); one page per episode,
      re-armed by a good read
  P2  the REAL _place_single_leg: buying power below limit x n x 100 -> NOTHING
      placed; ample -> placed (control)
  P3  r107: the generic butterfly entry is removed - nothing left to guard
  P4  the REAL main._post_credit_vertical: needs (width - credit) x n x 100;
      short -> nothing placed; ample -> placed (control)
  P5  r76: the ORB standing offer is removed with the ORB trade - nothing left to guard
  P6  UNCHANGED: paper never reads balances

Run:  python3 tests/check_buying_power.py   (needs the venv's tastytrade)
"""
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# r178 (MARK.2): this check pins the LADDER-plan mechanics; Runaway / PARK now post rapid mark orders by their plan files
# (tests/check_mark_rapid.py). An empty PLAN_MODULE prices every strategy by the ladder, as before r178.
import execution.mark_order as _MO178
_MO178.PLAN_MODULE = {}
PROBLEMS = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        PROBLEMS.append(name)


class _Acct:
    def __init__(self, bp):
        self.bp, self.placed, self.balance_reads = bp, [], 0

    async def get_balances(self, session, currency="USD"):
        self.balance_reads += 1
        if isinstance(self.bp, Exception):
            raise self.bp
        return types.SimpleNamespace(derivative_buying_power=self.bp)

    async def place_order(self, session, order, dry_run=False):
        self.placed.append(float(order.price))
        return types.SimpleNamespace(errors=None, order=types.SimpleNamespace(id=f"O{len(self.placed)}"))

    async def get_order(self, session, oid):
        return types.SimpleNamespace(id=oid, status=types.SimpleNamespace(name="CANCELLED"))

    async def delete_order(self, session, oid):
        return None


def _c(sym, bid, ask, strike=0.0):
    return types.SimpleNamespace(symbol=sym, bid=bid, ask=ask, mark=(bid + ask) / 2.0, strike=strike)


def main():
    print("check_buying_power")
    try:
        import config
        config.LOG_FILE = os.path.join(tempfile.mkdtemp(prefix="check_bp_"), "bot.log")
        import tastytrade  # noqa: F401
    except ImportError as exc:
        print(f"NOT RUN — this interpreter cannot import the trading stack ({exc}); run under the venv")
        return 2
    try:
        from execution import buying_power as BP
    except ImportError as exc:
        for t in ("P1", "P2", "P3", "P4", "P5", "P6"):
            check(t, False, f"execution.buying_power missing ({exc})")
        print(f"\nRED — {len(PROBLEMS)} failed: {', '.join(PROBLEMS)}")
        return 1
    import execution.entry_engine as EE
    from execution import ladder_registry as LR
    from execution import order_guard as G
    pages = []
    BP._page.__globals__["_PAGED"].clear()
    real_page = BP._page

    def rec_page(kind, text):
        before = len(BP._PAGED)
        real_page(kind, text)
        if len(BP._PAGED) > before:
            pages.append(kind)
    BP._page = rec_page
    import notifications.alert_manager as AM
    AM.get_alert_manager = lambda: types.SimpleNamespace(_send=lambda t: None)

    # P1
    ok1, w1 = BP.affordable(500, None, _Acct(1000), "probe")
    ok2, w2 = BP.affordable(1500, None, _Acct(1000), "probe")
    BP.affordable(1500, None, _Acct(1000), "probe")              # same episode: no 2nd page
    ok3, w3 = BP.affordable(10, None, _Acct(RuntimeError("down")), "probe")
    BP.affordable(500, None, _Acct(1000), "probe")               # good read re-arms
    BP.affordable(1500, None, _Acct(1000), "probe")              # new episode: pages again
    check("P1 enough ok; short refused with both figures; unreadable refused; one page per episode",
          ok1 and not ok2 and "1,500" in w2 and "1,000" in w2 and not ok3
          and pages == ["short", "unreadable", "short"],
          f"ok={ok1,ok2,ok3} w2={w2!r} pages={pages}")

    sv = (EE.get_session, EE.get_account, EE.confirm_order_fill)
    dead = lambda *a, **k: types.SimpleNamespace(filled=False, net_price=None, quantity=0,
                                                 working_order_id=None, detail="dead", order_id="")
    try:
        EE.get_session, EE.confirm_order_fill = (lambda: object()), dead
        eng = EE.EntryEngine.__new__(EE.EntryEngine)
        eng.paper_trading = False

        def single(bp):
            LR.reset_all(); G.reset(); BP.reset()
            a = _Acct(bp); EE.get_account = lambda: a
            sig = types.SimpleNamespace(strategy="RunawayContinuation", strategy_name="RunawayContinuation",
                                        entry_premium=1.00, contract=_c("QQQ   261005C00710000", 0.90, 1.10))
            eng._place_single_leg(sig, 10)          # ~1.00 x 10 x 100 = ~$1,000
            return a
        a_short, a_ok = single(500.0), single(50_000.0)
        check("P2 single leg: $500 buying power for a ~$1,000 entry -> nothing placed; ample -> placed",
              a_short.placed == [] and a_short.balance_reads == 1 and len(a_ok.placed) >= 1,
              f"short placed={a_short.placed} reads={a_short.balance_reads}; ample placed={a_ok.placed}")

        check("P3 r107: the generic butterfly entry is removed (no _place_butterfly to guard)",
              not hasattr(EE.EntryEngine, "_place_butterfly"))

        check("P5 the ORB standing offer is removed with the ORB trade (r76): no _place_standing_offer to guard",
              not hasattr(EE.EntryEngine, "_place_standing_offer"))

        pa = _Acct(50_000.0); EE.get_account = lambda: pa
        engp = EE.EntryEngine.__new__(EE.EntryEngine); engp.paper_trading = True
        try:
            engp._place_single_leg(types.SimpleNamespace(
                strategy="RunawayContinuation", strategy_name="RunawayContinuation",
                entry_premium=1.00, contract=_c("QQQ   261005C00710000", 0.90, 1.10)), 1)
        except Exception:                                           # noqa: BLE001
            pass
        check("P6 paper never reads balances", pa.balance_reads == 0, f"reads={pa.balance_reads}")
    except Exception as exc:                                        # noqa: BLE001
        check("P2-P6 entry paths run", False, f"{type(exc).__name__}: {exc}")
    finally:
        EE.get_session, EE.get_account, EE.confirm_order_fill = sv

    # P4 — credit vertical through main
    try:
        import main as M
        import data.tasty_client as tc
        import execution.order_confirm as OC
        realc = (tc.get_session, tc.get_account, OC.confirm_order_fill)

        def vert(bp):
            LR.reset_all(); G.reset(); BP.reset()
            a = _Acct(bp)
            tc.get_session, tc.get_account = (lambda: object()), (lambda: a)
            OC.confirm_order_fill = dead
            sc = _c("QQQ   261005P00700000", 0.50, 0.60, 700.0)
            lc = _c("QQQ   261005P00695000", 0.20, 0.30, 695.0)
            M._post_credit_vertical(sc, lc, 2, "QQQ|open|credit_vertical", "credit_vertical",
                                    mark_fallback=0.30)   # (5 - ~0.30) x 2 x 100 = ~$940
            return a
        try:
            v_short, v_ok = vert(500.0), vert(50_000.0)
            check("P4 credit vertical: $500 for ~$940 of width less credit -> nothing placed; ample -> placed",
                  v_short.placed == [] and v_short.balance_reads == 1 and len(v_ok.placed) >= 1,
                  f"short placed={v_short.placed} reads={v_short.balance_reads}; ample placed={v_ok.placed}")
        finally:
            tc.get_session, tc.get_account, OC.confirm_order_fill = realc
    except Exception as exc:                                        # noqa: BLE001
        check("P4 credit-vertical path runs", False, f"{type(exc).__name__}: {exc}")

    print()
    if PROBLEMS:
        print(f"RED — {len(PROBLEMS)} failed: {', '.join(p.split()[0] for p in PROBLEMS)}")
        return 1
    print("GREEN — every check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
