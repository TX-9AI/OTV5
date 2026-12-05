#!/usr/bin/env python3
"""
tests/check_feed_node_rest.py  v5.0
v5.0  2026-12-04  OTV5 r176 (FEED.16) — new. A FAILED dxLink NODE RESTS ITS FULL 5 MIN, A FRESH NODE BEATS A STALE LIST
      IN RTH, A NODE WHOSE CERTIFICATE IS NOT dxFeed's IS DROPPED FOR THE DAY (INCIDENT BLIND_20261203; REC-20261203-7,
      -8). 2026-12-03 09:37:34 ET node 129.153.134.53 (control's assignment for NFLX, LIVE, and SPX) dropped its
      sockets and answered every upgrade 502; the boxes then alternated 129.153.134.53 (502, every 5 min) and the seed
      node 52.6.43.252 (TLS: certificate not valid for the host, every 50-70 s) until 15:45, while DNS answered the two
      live nodes 23.20.208.187 and 54.92.131.205 at every dial.

  N1  REC-7: a node whose only entry is a rest ("failed") survives choose() for its 5 minutes (the 14-day forget loop
      skips it) and is forgotten after; a SEED node that failed rests 5 min like a book node (not re-picked at once)
  N2  REC-8: cert_bad(ip) drops the node for the ET day - not usable after its 5 min, not dialled as control's
      assignment, kept in the book all day, usable again the next ET day
  N3  REC-8: in RTH the order is assignment, last good node, then the FRESH nodes (a DNS answer of this dial, or seen /
      ok / reachable within NODE_RECENT_S on this box or in the fleet list) by crc32, then the stale ones; with every
      node fresh the choice is r70's spread exactly; pre-open the probe spread is unchanged
  N4  _dial_failure: the 12-03 TLS error text (ConnectError "[SSL: CERTIFICATE_VERIFY_FAILED] .. Hostname mismatch")
      -> cert, also inside an ExceptionGroup / as a cause; ConnectError / ConnectTimeout -> connect; a 502 upgrade,
      WebSocketNetworkError, a session-limit refusal, an auth error -> None; never raises
  N5  12-03 REPLAYED THROUGH THE REAL run() (fake socket world, the pinned clock advanced by every sleep and dial):
      NFLX and SPX at 09:37:34 ET with their real books (the 13 nodes their S3 books held, last stamps 11-19..12-03),
      the OLD seed (129.153.134.53, 184.195.238.144, 52.6.43.252), control's assignment 129.153.134.53, DNS answering
      23.20.208.187 + 54.92.131.205; 129.153.134.53 answers 502, 52.6.43.252 fails TLS (certificate), every other
      dead node times out, the two live nodes connect. Each box reaches a live node within 60 s (MEASURED below), and
      never dials 52.6.43.252
  N6  the 09:41 RESTART_FEED replayed: a new feed process on the same on-disk book connects on its first dial (the
      live node it last connected on; 129.153.134.53 still resting, 52.6.43.252 still dropped)
  N7  DNS dead too (resolver answers nothing) and every node stale (the live nodes not stamped for 2 days): the walk
      over the 15 known nodes reaches a live node in < 3 min; 52.6.43.252 is dialled at most once (CERT_MISMATCH, then
      dropped for the day), each timed-out node once (rests 5 min); the switches after a certificate or connect
      failure wait 1-5 s (node_switch_wait), not the 3 -> 60 s ladder
  N8  ZERO TRADING CHANGE (AST): the functions FEED.16 adds or changes (_dial_failure; NodeBook._recent, _resting,
      _cert_bad_today, cert_bad, usable, choose; CandleFeed.run's error branch) name nothing from execution/,
      strategy/, orders or the broker, and data/candle_feed.py imports no trading module
Born red on r173 (967d4ed) at N1 N2 N3 N4 N5 N6 N7 (N8 needs the new functions). NOT RUN (exit 2) when the imports cannot
load (a bare python3 without the feed's SDK).
Run:  python3 tests/check_feed_node_rest.py
"""
import ast
import asyncio
import contextlib
import json
import logging
import os
import sys
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OT_INSTRUMENT", "NFLX")
_TMP = tempfile.mkdtemp(prefix="feed_node_rest_")
os.environ["OT_FEED_DB"] = os.path.join(_TMP, "feed_store.db")
os.environ["OT_FEED_MAINT_FLAG"] = os.path.join(_TMP, "NO_MAINT")
os.environ["OT_FEED_MODE"] = "service"
ET = ZoneInfo("America/New_York")
FAILED = []

N129, N526, N184 = "129.153.134.53", "52.6.43.252", "184.195.238.144"
LIVE = ("23.20.208.187", "54.92.131.205")
HOST = "tasty-openapi-dxlink-md-ws.dxfeed.com"
TLS_TEXT = ("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid "
            "for '%s'. (_ssl.c:1032)" % HOST)
OLD_SEED = {"about": "the seed as of r173 (observed 2026-11-03)", "observed": "2026-11-03",
            "nodes": {N129: {}, N184: {}, N526: {}}}


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("PASS" if ok else "FAIL", name, ("  — " + detail) if detail and not ok else ""))
    if not ok:
        FAILED.append(name.split()[0])


def et_epoch(h, m, s=0, day=(2026, 12, 3)):
    return datetime(*day, h, m, s, tzinfo=ET).timestamp()


# The fleet's node stamps at 09:37:34 ET 12-03 (ET "MM-DD HH:MM"): every box's S3 book (fleet/dxlink_nodes/, read
# 2026-12-03 evening, merged per node as warehouse/s3_push.py merges them), the session's later stamps cut at 09:37.
# With the r173 seed this is the box's candidate set exactly: NFLX's crc32 over the 15 un-rested nodes is 52.6.43.252
# (its log: "spread by symbol hash over 15 node(s)" -> 52.6.43.252) and SPX's is 3.232.198.39, then 52.6.43.252 over 14
# (its log: 15 -> 3.232.198.39 twice, then 14 -> 52.6.43.252).
STAMPS_1203 = {
    "129.153.134.53": {"ok": "12-03 09:30", "reachable": "12-03 09:16", "seen": "12-03 09:16"},
    "23.20.208.187": {"reachable": "12-03 09:16", "seen": "12-03 09:16"},
    "54.92.131.205": {"reachable": "12-03 09:16", "seen": "12-03 09:16"},
    "184.196.57.77": {"ok": "11-24 16:08", "reachable": "11-24 09:15", "seen": "11-24 17:15"},
    "23.21.158.11": {"ok": "11-24 16:08", "reachable": "11-24 09:15", "seen": "11-24 16:08"},
    "23.23.216.14": {"ok": "11-23 17:15", "reachable": "11-23 09:15", "seen": "11-23 17:15"},
    "3.213.240.105": {"ok": "11-24 17:15", "reachable": "11-24 09:15", "seen": "11-24 17:15"},
    "3.217.135.214": {"ok": "11-21 03:00", "reachable": "11-21 03:00", "seen": "11-20 21:11"},
    "3.219.99.0": {"ok": "11-23 18:38", "reachable": "11-23 09:16", "seen": "11-23 16:45"},
    "3.230.132.100": {"ok": "11-23 16:42", "reachable": "11-23 09:15", "seen": "11-23 18:38"},
    "3.232.198.39": {"ok": "11-21 03:00", "reachable": "11-21 03:00", "seen": "11-21 03:00"},
    "3.82.133.140": {"ok": "11-16 17:12", "reachable": "11-17 09:15", "seen": "11-16 17:12"},
    "52.204.166.190": {"ok": "11-20 20:33", "reachable": "11-20 09:15", "seen": "11-20 21:11"},
    "52.45.160.52": {"ok": "11-21 03:00", "reachable": "11-21 03:00", "seen": "11-20 21:11"},
    "54.80.96.20": {"ok": "11-21 03:00", "reachable": "11-21 03:00", "seen": "11-21 03:00"},
}


def _stamp(s):
    md, hm = s.split()
    return datetime(2026, int(md[:2]), int(md[3:]), int(hm[:2]), int(hm[3:]), tzinfo=ET).timestamp()


def _book_1203(sym):
    """The box's book and the fleet list at 09:37:34 ET 12-03 (STAMPS_1203); 129.153.134.53 the last good node."""
    nodes = {ip: {k: _stamp(v) for k, v in d.items()} for ip, d in STAMPS_1203.items()}
    return {"nodes": nodes, "last_ok": N129}


class _Rec(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.lines = []

    def emit(self, record):
        try:
            self.lines.append(record.getMessage())
        except Exception:                                                  # noqa: BLE001
            pass


def replay(cf, sym, dns, seed_path, book_path, book=None, start=None, max_sleeps=80, stale_live=False,
           assign_node=N129):
    """The REAL CandleFeed.run() against a fake dxLink world whose outcome is decided by the dialled IP.
    -> (dials [(t, ip, outcome)], sleeps, lines, connected_ip, connected_at, clock)."""
    import anyio
    from httpx2 import ConnectError, ConnectTimeout
    from httpx2.websockets import WebSocketNetworkError, WebSocketUpgradeError
    t0 = start or et_epoch(9, 37, 34)
    clock = {"t": t0}
    dials, sleeps = [], []
    state = {"connected": None, "at": None}
    UNAUTH = {"type": "AUTH_STATE", "channel": 0, "state": "UNAUTHORIZED"}
    AUTHED = {"type": "AUTH_STATE", "channel": 0, "state": "AUTHORIZED"}

    class Session:
        client_kwargs = {}
        minted = 0

        async def _get(self, url):
            Session.minted += 1
            return {"dxlink-url": "wss://%s/realtime" % HOST, "token": "T-%d" % Session.minted}

    class WS:
        def __init__(self):
            self.script, self.inject = [UNAUTH, AUTHED, "DELAY", WebSocketNetworkError()], []

        async def send_json(self, m):
            if m.get("type") == "CHANNEL_REQUEST":
                self.inject.append({"type": "CHANNEL_OPENED", "channel": m["channel"]})

        async def receive_json(self):
            await anyio.sleep(0)
            while True:
                if self.inject:
                    return self.inject.pop(0)
                if not self.script:
                    await anyio.sleep_forever()
                if self.script[0] == "DELAY":
                    self.script.pop(0)
                    await anyio.sleep(0.3)
                    continue
                break
            item = self.script.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item

        async def close(self):
            pass

    class Client:
        def __init__(self, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        @contextlib.asynccontextmanager
        async def websocket(self, url, keepalive_ping_interval_seconds=None, headers=None, extensions=None):
            ip = url.split("//", 1)[1].split("/", 1)[0].split(":")[0]
            if ip == N129:
                clock["t"] += 0.5
                dials.append((clock["t"], ip, "502"))

                class _R:
                    status_code = 502
                raise WebSocketUpgradeError(_R())
            if ip == N526:
                clock["t"] += 0.05
                dials.append((clock["t"], ip, "tls"))
                raise ConnectError(TLS_TEXT)
            if ip not in LIVE:
                clock["t"] += 5.0                               # the client's connect timeout
                dials.append((clock["t"], ip, "timeout"))
                raise ConnectTimeout("timed out")
            clock["t"] += 0.3
            dials.append((clock["t"], ip, "ok"))
            yield WS()

    class _AsyncioProxy:
        def __getattr__(self, name):
            return getattr(asyncio, name)

        @staticmethod
        async def sleep(s, *a, **k):
            sleeps.append(float(s))
            clock["t"] += float(s)
            if state["connected"] or len(sleeps) >= max_sleeps:
                raise asyncio.CancelledError()
            await asyncio.sleep(0)

    rec = _Rec()
    lg = logging.getLogger()
    lg.addHandler(rec)
    old_level = lg.level
    lg.setLevel(logging.INFO)
    saved = (cf.AsyncClient, cf.get_session, cf.asyncio, cf._QUOTE_TOKENS, cf._OPEN_WS["ws"], cf._NODES, cf._preopen)
    try:
        session = Session()
        cf.AsyncClient = Client
        cf.get_session = lambda: session
        cf.asyncio = _AsyncioProxy()
        cf._QUOTE_TOKENS = cf.QuoteTokenCache(clock=lambda: clock["t"])
        cf._OPEN_WS["ws"] = None

        async def _dns(host, port):
            return list(dns)
        apath = os.path.join(_TMP, "assign_%s.json" % sym)
        with open(apath, "w") as fh:
            json.dump({"date": "2026-12-03", "symbol": sym, "node": assign_node, "written_at": et_epoch(9, 16, 30),
                       "by": "dtp dxlink_assign v1.2"}, fh)
        if book is None:
            b = _book_1203(sym)
            if stale_live:
                for ip in LIVE:
                    b["nodes"][ip] = {k: v - 2 * 86400 for k, v in b["nodes"][ip].items()}
            with open(book_path, "w") as fh:
                json.dump(b, fh)
        fleet_path = os.path.join(_TMP, "fleet_%s.json" % sym)
        if book is None:
            fb = _book_1203(sym)["nodes"]
            if stale_live:
                for ip in LIVE:
                    fb[ip] = {k: v - 2 * 86400 for k, v in fb[ip].items()}
            with open(fleet_path, "w") as fh:
                json.dump({"nodes": fb}, fh)
        cf._NODES = cf.NodeBook(path=book_path, clock=lambda: clock["t"], resolver=_dns, fleet_path=fleet_path,
                                seed_path=seed_path, assign_path=apath, symbol=sym, today=lambda: "2026-12-03")

        async def _probe(ip, host, port, **kw):
            return 101 if ip in LIVE else None
        cf._NODES.prober = _probe
        cf._preopen = lambda *a, **k: False
        saved_sym = cf.INSTRUMENT
        cf.INSTRUMENT = sym

        def _hook(msg):
            pass
        orig_ok = cf.NodeBook.ok

        def _ok(self, ip):
            if state["connected"] is None and ip:
                state["connected"], state["at"] = ip, clock["t"]
            return orig_ok(self, ip)
        cf.NodeBook.ok = _ok
        try:
            feed = cf.CandleFeed(cf.FeedStore(os.environ["OT_FEED_DB"]))
            try:
                asyncio.run(feed.run())
            except (asyncio.CancelledError, BaseExceptionGroup) as e:
                if not isinstance(e, asyncio.CancelledError):
                    raise
        finally:
            cf.NodeBook.ok = orig_ok
            cf.INSTRUMENT = saved_sym
    finally:
        (cf.AsyncClient, cf.get_session, cf.asyncio, cf._QUOTE_TOKENS, cf._OPEN_WS["ws"], cf._NODES,
         cf._preopen) = saved
        lg.removeHandler(rec)
        lg.setLevel(old_level)
    return dials, sleeps, rec.lines, state["connected"], state["at"], clock["t"]


def main():
    print("check_feed_node_rest")
    try:
        import data.candle_feed as cf
        from httpx2 import ConnectError, ConnectTimeout
        from httpx2.websockets import WebSocketNetworkError, WebSocketUpgradeError
    except Exception as exc:                                               # noqa: BLE001
        print("NOT RUN: imports failed (%s: %s)" % (type(exc).__name__, exc))
        return 2
    have = all(hasattr(cf, n) for n in ("_dial_failure", "NODE_RECENT_S")) and hasattr(cf.NodeBook, "cert_bad")
    seed_old = os.path.join(_TMP, "seed_old.json")
    with open(seed_old, "w") as fh:
        json.dump(OLD_SEED, fh)
    nofleet = os.path.join(_TMP, "no_fleet.json")
    noassign = os.path.join(_TMP, "no_assign.json")
    day = {"d": "2026-12-03"}

    def mk(path, clock, dns=(), seed=None, fleet=None):
        async def _dns(h, p):
            return list(dns)
        return cf.NodeBook(path=os.path.join(_TMP, path), clock=lambda: clock["t"], resolver=_dns,
                           fleet_path=fleet or nofleet, seed_path=seed or os.path.join(_TMP, "no_seed.json"),
                           assign_path=noassign, symbol="NFLX", today=lambda: day["d"])

    T = et_epoch(10, 0)

    # ── N1 ──────────────────────────────────────────────────────────────────
    c = {"t": T}
    b = mk("n1.json", c, dns=["10.0.0.1"], seed=seed_old)
    b._load()["nodes"]["10.0.0.9"] = {"failed": T - 10}                    # a rest and nothing else
    asyncio.run(b.choose(HOST, 443, "NFLX"))
    kept = "10.0.0.9" in b._load()["nodes"]
    b.failed(N526)                                                         # a SEED node fails
    asyncio.run(b.choose(HOST, 443, "NFLX"))
    seed_rests = N526 in b._load()["nodes"] and N526 not in b.usable()
    c["t"] = T + 5 * 60 + 1
    asyncio.run(b.choose(HOST, 443, "NFLX"))
    gone_after = "10.0.0.9" not in b._load()["nodes"] and N526 in b.usable()
    check("N1 a node whose only entry is its rest survives choose() for its 5 min and is forgotten after; a seed node "
          "that failed rests 5 min (not re-picked at once)", kept and seed_rests and gone_after,
          "kept=%s seed_rests=%s gone_after=%s" % (kept, seed_rests, gone_after))

    # ── N2 ──────────────────────────────────────────────────────────────────
    ok2, d2 = False, "no NodeBook.cert_bad"
    if have:
        c = {"t": T}
        day["d"] = "2026-12-03"
        b = mk("n2.json", c, dns=list(LIVE), seed=seed_old)
        b.cert_bad(N526)
        c["t"] = T + 3600
        u1 = N526 in b.usable()
        asyncio.run(b.choose(HOST, 443, "NFLX"))
        kept = N526 in b._load()["nodes"]
        ap = os.path.join(_TMP, "assign_n2.json")
        with open(ap, "w") as fh:
            json.dump({"date": "2026-12-03", "symbol": "NFLX", "node": N526, "written_at": T, "by": "t"}, fh)
        b._assign_path = ap
        ip_asg, why_asg = asyncio.run(b.choose(HOST, 443, "NFLX"))
        day["d"] = "2026-12-04"
        c["t"] = T + 86400
        u2 = N526 in b.usable()
        day["d"] = "2026-12-03"
        ok2 = (not u1) and kept and ip_asg != N526 and u2
        d2 = "usable_after_1h=%s kept=%s assigned_pick=%s next_day_usable=%s" % (u1, kept, ip_asg, u2)
    check("N2 a certificate mismatch drops the node for the ET day: not usable after its 5 min, not dialled as the "
          "assignment, kept in the book, usable again the next day", ok2, d2)

    # ── N3 ──────────────────────────────────────────────────────────────────
    c = {"t": T}
    stale = {ip: {"seen": T - 9 * 86400, "reachable": T - 9 * 86400} for ip in ("10.1.0.%d" % i for i in range(1, 14))}
    picks = {}
    for sym in ("SPX", "QQQ", "GOOGL", "AMZN", "TSLA", "NFLX", "UNH", "CVX", "SOFI"):
        b = mk("n3_%s.json" % sym, c, dns=["10.9.0.1", "10.9.0.2"])
        b._load()["nodes"].update({k: dict(v) for k, v in stale.items()})
        picks[sym] = asyncio.run(b.choose(HOST, 443, sym))
    fresh_only = all(p[0] in ("10.9.0.1", "10.9.0.2") for p in picks.values())
    both = {p[0] for p in picks.values()} == {"10.9.0.1", "10.9.0.2"}
    b = mk("n3_last.json", c, dns=["10.9.0.1"])
    b._load()["nodes"].update({k: dict(v) for k, v in stale.items()})
    b._data["last_ok"] = "10.1.0.5"
    last_pick = asyncio.run(b.choose(HOST, 443, "NFLX"))[0]
    fl = os.path.join(_TMP, "fleet_n3.json")
    with open(fl, "w") as fh:
        json.dump({"nodes": {"10.1.0.7": {"ok": T - 3600}}}, fh)
    b = mk("n3_fleet.json", c, dns=[], fleet=fl)
    b._load()["nodes"].update({k: dict(v) for k, v in stale.items()})
    fleet_pick = asyncio.run(b.choose(HOST, 443, "NFLX"))[0]
    allfresh = {}
    for sym in ("SPX", "QQQ", "GOOGL", "AMZN", "TSLA", "NFLX"):
        b = mk("n3_all_%s.json" % sym, c, dns=["10.9.0.1"])
        b._load()["nodes"].update({ip: {"seen": T} for ip in ("10.9.0.1", "10.9.0.2", "10.9.0.3")})
        allfresh[sym] = asyncio.run(b.choose(HOST, 443, sym))[0]
    r70 = {s: cf.NodeBook._by_hash(["10.9.0.1", "10.9.0.2", "10.9.0.3"], s) for s in allfresh}
    pre = mk("n3_pre.json", c, dns=["10.9.0.1"])
    pre._load()["nodes"].update({k: dict(v) for k, v in stale.items()})

    async def _pr(ip, host, port, **kw):
        return 101 if ip in ("10.1.0.3", "10.1.0.4") else None
    pre.prober = _pr
    pre_pick = asyncio.run(pre.choose(HOST, 443, "NFLX", preopen=True))
    ok3 = (have and fresh_only and both and last_pick == "10.1.0.5" and fleet_pick == "10.1.0.7"
           and allfresh == r70 and pre_pick[0] in ("10.1.0.3", "10.1.0.4") and "pre-open" in pre_pick[1])
    check("N3 in RTH: last good node first, then the fresh nodes (this dial's DNS answers, or a stamp within 24 h in "
          "the fleet list) by crc32 ahead of 13 stale ones; all fresh = r70's spread; pre-open probe spread unchanged",
          ok3, "fresh_only=%s both=%s last=%s fleet=%s r70=%s pre=%s" % (fresh_only, both, last_pick, fleet_pick,
                                                                         allfresh == r70, pre_pick))

    # ── N4 ──────────────────────────────────────────────────────────────────
    ok4, d4 = False, "no _dial_failure"
    if have:
        class _R:
            status_code = 502
        e_tls = ConnectError(TLS_TEXT)
        e_cause = RuntimeError("wrap")
        e_cause.__cause__ = ConnectError(TLS_TEXT)
        cases = [
            (e_tls, "cert"), (BaseExceptionGroup("g", [ConnectError(TLS_TEXT)]), "cert"), (e_cause, "cert"),
            (ConnectError("[Errno 111] Connection refused"), "connect"), (ConnectTimeout("timed out"), "connect"),
            (BaseExceptionGroup("g", [ConnectTimeout("x")]), "connect"),
            (WebSocketUpgradeError(_R()), None), (WebSocketNetworkError(), None),
            (RuntimeError("The number of user sessions has exceeded the configured limit"), None),
            (RuntimeError("UNAUTHORIZED"), None), (None, None),
        ]
        got = [(type(e).__name__, cf._dial_failure(e), want) for e, want in cases]
        ok4 = all(g == w for _, g, w in got)
        d4 = "wrong: %s" % [x for x in got if x[1] != x[2]]
    check("N4 _dial_failure: the 12-03 TLS text -> cert (bare, in a group, as a cause); connect errors -> connect; a "
          "502, a dropped socket, a refusal, an auth error -> None", ok4, d4)

    # ── N5 / N6: 12-03 replayed through the real run() ──────────────────────
    res = {}
    for sym in ("NFLX", "SPX"):
        bp = os.path.join(_TMP, "book_%s.json" % sym)
        res[sym] = replay(cf, sym, list(LIVE), seed_old, bp)
    t_drop = et_epoch(9, 37, 34)
    lines5 = []
    ok5 = True
    for sym, (dials, sleeps, lines, conn, at, _t) in res.items():
        took = (at - t_drop) if at else None
        lines5.append("%s: %s -> connected %s after %s s; dials %s" % (
            sym, "dial" if dials else "-", conn, "%.1f" % took if took is not None else "never",
            [(round(t - t_drop, 1), ip, o) for t, ip, o in dials][:8]))
        ok5 = ok5 and conn in LIVE and took is not None and took <= 60.0 and all(ip != N526 for _, ip, _o in dials)
    check("N5 12-03 replayed (real run()): NFLX and SPX reach a live node within 60 s of the 09:37:34 drop and never dial "
          "52.6.43.252", ok5, " | ".join(lines5))
    for ln in lines5:
        print("        " + ln)

    res6 = {}
    ok6 = True
    for sym in ("NFLX", "SPX"):
        bp = os.path.join(_TMP, "book_%s.json" % sym)
        dials, sleeps, lines, conn, at, _t = replay(cf, sym, list(LIVE), seed_old, bp, book="keep",
                                                    start=et_epoch(9, 41, 34))
        res6[sym] = [(ip, o) for _, ip, o in dials]
        ok6 = ok6 and len(dials) == 1 and dials[0][1] == res[sym][3] and dials[0][2] == "ok"
    check("N6 the 09:41 restart replayed: a new feed process on the same book connects on its first dial (the live node "
          "it last used)", ok6, "dials=%s" % res6)

    # ── N7: DNS dead and every node stale - the walk ────────────────────────
    ok7, lines7 = True, []
    for sym in ("NFLX", "SPX"):
        bp = os.path.join(_TMP, "book7_%s.json" % sym)
        dials, sleeps, lines, conn, at, _t = replay(cf, sym, [], seed_old, bp, stale_live=True, max_sleeps=60)
        took = (at - t_drop) if at else None
        n526 = sum(1 for _, ip, _o in dials if ip == N526)
        per = {}
        for _, ip, o in dials:
            per[ip] = per.get(ip, 0) + 1
        fast = [s for s in sleeps[:len(dials) - 1]]
        cm = [x for x in lines if x.startswith("CERT_MISMATCH:")]
        lines7.append("%s: connected %s after %s s, %d dials (52.6.43.252 x%d, max per node %d), waits %s" % (
            sym, conn, "%.0f" % took if took is not None else "never", len(dials), n526, max(per.values() or [0]),
            [round(s, 1) for s in fast]))
        ok7 = (ok7 and conn in LIVE and took is not None and took < 180 and n526 <= 1
               and max(per.values()) == 1 and all(1.0 <= s <= 5.0 for s in fast) and len(cm) == n526)
    check("N7 DNS dead and every node stale: the walk over the known nodes reaches a live node in < 3 min, each dead "
          "node dialled once, 52.6.43.252 at most once (CERT_MISMATCH), every switch 1-5 s", ok7, " | ".join(lines7))
    for ln in lines7:
        print("        " + ln)

    # ── N8 ──────────────────────────────────────────────────────────────────
    src = open(os.path.join(ROOT, "data", "candle_feed.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    targets = {"_dial_failure", "_recent", "_resting", "_cert_bad_today", "cert_bad", "usable", "choose"}
    found, bad = set(), []
    banned = ("execution", "strategy", "order", "broker", "place", "submit", "position", "entry_engine")
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in targets:
            found.add(n.name)
            for x in ast.walk(n):
                nm = x.id if isinstance(x, ast.Name) else x.attr if isinstance(x, ast.Attribute) else None
                if nm and any(b in nm.lower() for b in banned):
                    bad.append((n.name, nm))
    imports = []
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            imports += [m for m in mods if m.split(".")[0] in ("execution", "strategy", "strategies")]
    run_fn = next((n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "run"), None)
    run_src = ast.unparse(run_fn) if run_fn else ""
    branch_ok = "_dial_failure(e)" in run_src and "_NODES.cert_bad(" in run_src and "CERT_MISMATCH" in run_src
    ok8 = found == targets and not bad and not imports and branch_ok
    check("N8 zero trading change: the FEED.16 functions name nothing from execution / strategy / orders / the broker; "
          "the feed imports no trading module; run()'s new branch only rests / drops the node and picks the wait",
          ok8, "found=%s bad=%s imports=%s branch=%s" % (sorted(found), bad, imports, branch_ok))

    print("\n%s" % ("ALL PASS" if not FAILED else "FAILED: " + ", ".join(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
