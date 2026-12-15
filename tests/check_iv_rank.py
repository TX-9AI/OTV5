#!/usr/bin/env python3
"""
tests/check_iv_rank.py  v5.0
v5.0  2026-12-15  OTV5 r200 (IVR.1) — new. RECORD ONLY: chain_iv_rank IS TASTYTRADE'S REAL IV RANK OR NULL, NEVER THE
      0.0 DEFAULT (utils/iv_rank v5.0, main v5.55 _chain_iv_rank / _iv_rank_pass, data/options_chain v5.6;
      REC-20261127-4: since r119 every trade recorded chain_iv_rank 0.0).

  I1  parse: the box symbol's "implied-volatility-index-rank" 0.415327979 -> 41.5328 (x 100); missing, "", None, "x",
      "nan", "inf", -0.1, 1.5, True, another symbol only, a garbage response -> None
  I2  fetch_once caches a real rank with today's ET day and logs one "[iv-rank] <SYM> 41.5 ..." line; a failed GET (raises)
      or a response without a rank leaves None and NEVER overwrites a good value with a fake one; never raises
  I3  current(): the cached rank today within MAX_AGE_S; None when older than MAX_AGE_S, from another ET day, or nothing
      fetched yet
  I4  pass_() never blocks the tick: with a GET that sleeps 1.5 s it returns in < 0.3 s (one daemon thread); a second
      pass_ while it runs starts nothing; when fresh it starts nothing; it never raises
  I5  main._chain_iv_rank: the cached rank when there is one; else a chain's real rank (0 < x <= 100); the 0.0 default,
      None, NaN, -1, 150 and a bool -> None. OptionsChain().iv_rank is None (not 0.0)
  I6  main._capture_entry_contract writes chain_iv_rank = the cached rank, and NULL (None) when nothing is cached and the
      chain carries the old 0.0 (the r119 defect); the other payload values are unchanged
  I7  wiring: main calls _iv_rank_pass() right after _overnight_record_pass() in the pre-open branch and after the RTH
      tick's orders; utils/iv_rank imports no order path (no place_order / entry_engine / exit_engine)
Born red on r199 (no utils/iv_rank; chain_iv_rank 0.0 at I6).
Run:  python3 tests/check_iv_rank.py
"""
import os
import sys
import tempfile
import time
from types import SimpleNamespace as NS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
_TD = tempfile.mkdtemp(prefix="check_iv_rank_")
for _k, _v in (("OT_TRADES_DB", "t.db"), ("OT_DERIVED_DB", "d.db"), ("OT_LOG_FILE", "bot.log"), ("OT_FEED_DB", "f.db"),
               ("OT_SIGNAL_JOURNAL_DIR", "sj"), ("OT_COUNTERFACTUAL_DIR", "cf"), ("OT_PLAN_STATES_FILE", "ps.json"),
               ("OT_HEARTBEAT_FILE", "hb")):
    os.environ[_k] = os.path.join(_TD, _v)
os.environ["OT_INSTRUMENT"] = "TSLA"
os.environ.setdefault("OT_PAPER_TRADING", "1")
FAILED, RAN = [], []


def check(name, ok, detail=""):
    RAN.append(name.split()[0])
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  — {detail}"))
    if not ok:
        FAILED.append(name.split()[0])


try:
    from utils import iv_rank as IV
except Exception as exc:                                        # noqa: BLE001
    print(f"RED - utils/iv_rank does not import ({type(exc).__name__}: {exc})")
    print("  FAIL  I1-I7 (r199: no utils/iv_rank)")
    sys.exit(1)


def resp(sym="TSLA", **fields):
    it = {"symbol": sym, "implied-volatility-index": "0.52"}
    it.update(fields)
    return {"items": [it]}


RANK = "implied-volatility-index-rank"

# I1
good = IV.parse(resp(**{RANK: "0.415327979", RANK + "-source": "tos"}), "TSLA")
bads = {"missing": resp(), "empty": resp(**{RANK: ""}), "none": resp(**{RANK: None}), "x": resp(**{RANK: "x"}),
        "nan": resp(**{RANK: "nan"}), "inf": resp(**{RANK: "inf"}), "neg": resp(**{RANK: "-0.1"}),
        "over": resp(**{RANK: "1.5"}), "bool": resp(**{RANK: True}), "other sym": resp("NVDA", **{RANK: "0.3"}),
        "garbage": "x", "none resp": None, "items garbage": {"items": [None, 3]}}
got = {k: IV.parse(v, "TSLA") for k, v in bads.items()}
check("I1 parse: 0.415327979 -> 41.5328; every absent / hostile rank -> None",
      good == 41.5328 and all(v is None for v in got.values()), f"good={good} bad={ {k: v for k, v in got.items() if v is not None} }")

# I2
IV.reset()
logs = []
IV.logger.info = lambda msg, *a: logs.append(msg % a if a else msg)
v1 = IV.fetch_once("TSLA", getter=lambda s: resp(**{RANK: "0.415327979", RANK + "-source": "tos"}))
c1 = IV.current()
v2 = IV.fetch_once("TSLA", getter=lambda s: (_ for _ in ()).throw(RuntimeError("429")))
v3 = IV.fetch_once("TSLA", getter=lambda s: resp())
c2 = IV.current()
check("I2 fetch_once caches 41.5328 for today and logs '[iv-rank] TSLA 41.5 ...'; a failed or rank-less read returns "
      "None and keeps the good value; never raises",
      v1 == 41.5328 and c1 == 41.5328 and v2 is None and v3 is None and c2 == 41.5328
      and any(m.startswith("[iv-rank] TSLA 41.5 ") for m in logs), f"v={v1},{v2},{v3} c={c1},{c2} logs={logs}")

# I3
now = time.time()
c_old = IV.current(now + IV.MAX_AGE_S + 5)
IV._STATE["day"] = "2000-01-01"
c_day = IV.current(now)
IV.reset()
c_none = IV.current(now)
check("I3 current(): None when older than MAX_AGE_S, from another ET day, or nothing fetched", c_old is None
      and c_day is None and c_none is None, f"{c_old} {c_day} {c_none}")

# I4
IV.reset()
_orig_get = IV._get
IV._get = lambda s: (time.sleep(1.5), resp(**{RANK: "0.2"}))[1]
t0 = time.monotonic()
s1 = IV.pass_()
dt = time.monotonic() - t0
s2 = IV.pass_()
time.sleep(2.0)
c4 = IV.current()
s3 = IV.pass_()
IV._get = _orig_get
check("I4 pass_ never blocks (a 1.5 s GET returns in < 0.3 s), one refresh at a time, none when fresh",
      s1 is True and dt < 0.3 and s2 is False and c4 == 20.0 and s3 is False, f"s={s1},{s2},{s3} dt={dt:.3f} c={c4}")

# I5 / I6 / I7 need main
try:
    import main as M
    from data.options_chain import OptionsChain
except Exception as exc:                                        # noqa: BLE001
    print(f"NOT RUN - main: {type(exc).__name__}: {exc}")
    sys.exit(2)
IV.reset()
ch_vals = {"0.0": 0.0, "None": None, "nan": float("nan"), "-1": -1.0, "150": 150.0, "bool": True}
got5 = {k: M._chain_iv_rank(NS(iv_rank=v)) for k, v in ch_vals.items()}
real = M._chain_iv_rank(NS(iv_rank=37.5))
IV._STATE.update(value=41.5, at=time.time(), day=IV._et_day(time.time()))
cached = M._chain_iv_rank(NS(iv_rank=0.0))
IV.reset()
check("I5 _chain_iv_rank: the cached rank first; a chain's real rank; 0.0 / None / NaN / -1 / 150 / bool -> None; "
      "OptionsChain().iv_rank is None",
      all(v is None for v in got5.values()) and real == 37.5 and cached == 41.5 and OptionsChain().iv_rank is None,
      f"{got5} real={real} cached={cached} default={OptionsChain().iv_rank!r}")


class TL:
    def __init__(self):
        self.payloads = []

    def set_entry_contract(self, tid, payload):
        self.payloads.append(dict(payload))
        return True


con = NS(symbol="TSLA  261218C00400000", delta=0.45, gamma=0.02, theta=-0.1, iv=0.5, bid=1.2, ask=1.3)
chain = NS(calls=[con], puts=[], iv_rank=0.0, spot_price=400.0)
rec = {"trade_id": "t1", "option_symbol": con.symbol}
tl = TL()
IV.reset()
ok_a = M._capture_entry_contract({"chain": chain}, rec, tl=tl)
IV._STATE.update(value=41.5328, at=time.time(), day=IV._et_day(time.time()))
ok_b = M._capture_entry_contract({"chain": chain}, rec, tl=tl)
IV.reset()
pa, pb = (tl.payloads + [{}, {}])[:2]
check("I6 _capture_entry_contract: chain_iv_rank NULL (None) on the old 0.0 chain with nothing cached, the cached rank "
      "when there is one; the other values unchanged",
      ok_a and ok_b and pa.get("chain_iv_rank", "missing") is None and pb.get("chain_iv_rank") == 41.5328
      and pa.get("entry_delta") == 0.45 and pa.get("entry_bid") == 1.2 and pb.get("entry_iv") == 0.5,
      f"a={pa} b={pb}")

src = open(os.path.join(ROOT, "main.py")).read()
pre = "_overnight_record_pass()                        # r197 (OVN.1): record only, pre-open, once a day\n"
rth = "_overnight_record_pass()                            # r197 (OVN.1): a late box's record, after the orders\n"
ok_pre = pre in src and src[src.find(pre) + len(pre):].lstrip().startswith("_iv_rank_pass()")
ok_rth = rth in src and src[src.find(rth) + len(rth):].lstrip().startswith("_iv_rank_pass()")
ivsrc = open(os.path.join(ROOT, "utils", "iv_rank.py")).read()
check("I7 wiring: _iv_rank_pass() follows _overnight_record_pass() pre-open and after the RTH orders; utils/iv_rank "
      "imports no order path",
      ok_pre and ok_rth and not any(t in ivsrc for t in ("place_order", "entry_engine", "exit_engine", "get_account")),
      f"pre={ok_pre} rth={ok_rth}")

print(f"\n{'GREEN' if not FAILED else 'RED'} — {len(RAN)} checks, {len(FAILED)} failed")
if FAILED:
    print("  failed: " + ", ".join(FAILED))
sys.exit(1 if FAILED else 0)
