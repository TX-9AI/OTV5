#!/usr/bin/env python3
"""tests/check_purge_push_mark.py  v5.0
v5.0  2026-12-27  OTV5 r234 (RET.3; REC-20261129-5) — THE 16:05 PURGE NEVER DELETES CANDLES OR CHAIN SNAPSHOTS S3 HAS
      NOT CONFIRMED. Before r234 warehouse/retention_purge.purge() cut candles (RETENTION_DAYS) and the chain_snapshots
      date tree (TREE_DAYS) by age alone, so a push that failed for longer than a window destroyed the only copy.
      EXECUTED against a real feed store, a real candle_ledger.json ({SYM|interval: newest confirmed ts_epoch_ms},
      s3_push.push_candles) and a real chain_ledger.json ({path: {"n": confirmed lines}}, s3_push.push_file) in
      scratch dirs; the box's own symbol comes from OT_INSTRUMENT, as s3_push.own_symbol() reads it.

  P1  a lagging candle mark: own 1m rows older than the window but ABOVE the push mark are kept; rows at or below
      the mark that are past the window go
  P2  a healthy box (every mark current, every chain file confirmed) deletes exactly what the age-only purge deletes
      (same candles, same date directories)
  P3  an own symbol+interval with NO push mark on a box that pushes keeps all its rows, and the log names it
  P3b the candle ledger absent on a box that pushes: no candle is deleted, and the log names the ledger once
  P4  another family's candles (never pushed by design, the s3_push allow-list) stay age-only
  P5  a box that provably never pushes is age-only for candles and the chain tree, whatever its ledgers say
  P6  chain_snapshots: an old date directory whose files are all confirmed goes; one with a partly confirmed or an
      unconfirmed file is kept and named; one holding only another family's file goes; today's stays
  P6b the chain ledger absent on a box that pushes: no date directory is deleted, and the log names it
  P6c a ledger key written through a symlinked root still confirms its file (paths compared resolved)
  P7  dry run deletes nothing and counts exactly what apply then deletes (candles and tree)
  P8  nothing raises: corrupt ledgers and a corrupt gzip keep data and purge() returns its report
  P9  an unreadable own symbol (the pusher uploads nothing) keeps every unconfirmed candle, other families included
  P10 no env read and no configure.sh item in the new code (constants in the file only)

Run:  python3 tests/check_purge_push_mark.py
"""
import gzip
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILED, RAN = [], []
DAY = 86400.0
NOW = time.time()


def check(name, ok, detail=""):
    RAN.append(name)
    print(("  PASS " if ok else "  FAIL ") + name + ("" if ok else "  -- " + str(detail)))
    if not ok:
        FAILED.append(name.split()[0])


def load_rp(tmp, never=False, me="SPY"):
    os.environ["OT_WAREHOUSE_STATE"] = os.path.join(tmp, "state")
    os.environ["OT_INSTRUMENT"] = me
    os.makedirs(os.path.join(tmp, "state"), exist_ok=True)
    spec = importlib.util.spec_from_file_location("rp_mark", os.path.join(ROOT, "warehouse", "retention_purge.py"))
    rp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rp)
    rp.HERE = tmp
    rp.TRADES_DB = os.path.join(tmp, "absent_trades.db")
    rp.BUDGET_S = 0
    rp._LOGS = []
    rp._log = rp._LOGS.append
    rp._box_never_pushes = (lambda: (True, "test: never pushes")) if never else (lambda: (False, ""))
    return rp


# candles: (symbol, interval, age_days)
CANDLES = [("SPY", "1m", a) for a in (90, 75, 65, 50, 1)] + \
          [("SPY", "5m", a) for a in (45, 35, 10)] + \
          [("SPY", "15m", a) for a in (45, 35, 10)] + \
          [("QQQ", "1m", a) for a in (90, 75, 65, 1)]


def ts_ms(age):
    return int((NOW - age * DAY) * 1000)


def build_feed(tmp):
    db = os.path.join(tmp, "data", "feed_store.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE candles (symbol TEXT, interval TEXT, ts_epoch_ms INTEGER, close REAL)")
    c.executemany("INSERT INTO candles VALUES (?,?,?,1.0)", [(s, i, ts_ms(a)) for s, i, a in CANDLES])
    c.commit()
    c.close()
    return db


def candle_ages(db, sym, iv):
    c = sqlite3.connect(db)
    out = sorted(round((NOW * 1000 - r[0]) / 86400000.0) for r in
                 c.execute("SELECT ts_epoch_ms FROM candles WHERE symbol=? AND interval=?", (sym, iv)))
    c.close()
    return out


def all_candles(db):
    c = sqlite3.connect(db)
    out = sorted(c.execute("SELECT symbol, interval, ts_epoch_ms FROM candles"))
    c.close()
    return out


def write_gz(path, nlines, tail=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, "wb") as f:
        for i in range(nlines):
            f.write(json.dumps({"i": i}).encode() + b"\n")
        if tail:
            f.write(tail)


def build_tree(rp, tmp, layout):
    """layout: {days_back: {SYM: (lines, confirmed_n or None)}} -> (root, {path: {"n": ..}}, {days_back: name})."""
    root = os.path.join(tmp, "data", "chain_snapshots")
    led, names = {}, {}
    for back, files in layout.items():
        name = rp._et_cutoff(back)
        names[back] = name
        for sym, (lines, n) in files.items():
            p = os.path.join(root, name, sym + ".jsonl.gz")
            write_gz(p, lines)
            if n is not None:
                led[p] = {"n": n, "last_sha": "x", "last_key": "k", "confirmed_utc": "t"}
    os.makedirs(root, exist_ok=True)
    return root, led, names


def save(tmp, name, obj):
    with open(os.path.join(tmp, "state", name), "w", encoding="utf-8") as fh:
        if isinstance(obj, str):
            fh.write(obj)
        else:
            json.dump(obj, fh)


def run(rp, tmp, apply):
    return rp.purge(apply=apply, feed_db=os.path.join(tmp, "data", "feed_store.db"),
                    derived_db=os.path.join(tmp, "data", "absent_derived.db"))


def dirs(root):
    return sorted(n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n)))


TREE = {10: {"SPY": (3, 3)},                    # old, confirmed           -> goes
        9:  {"SPY": (3, 1)},                    # old, partly confirmed    -> kept
        8:  {"SPY": (2, None)},                 # old, never confirmed     -> kept
        7:  {"QQQ": (2, None)},                 # old, another family only -> goes
        0:  {"SPY": (2, 2)}}                    # today                    -> kept


def healthy_marks():
    return {"SPY|1m": ts_ms(1), "SPY|5m": ts_ms(10), "SPY|15m": ts_ms(10), "QQQ|1m": ts_ms(1)}


def main():
    # ── P1 P3 P4 P6 P7: a pushing box with a lagging 1m mark, no 15m mark, and a mixed chain tree ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp)
        db = build_feed(tmp)
        root, led, names = build_tree(rp, tmp, TREE)
        save(tmp, "chain_ledger.json", led)
        save(tmp, "candle_ledger.json", {"SPY|1m": ts_ms(75), "SPY|5m": ts_ms(10)})
        before = all_candles(db)
        dry = run(rp, tmp, apply=False)
        check("P7 dry run deletes nothing (candles, tree)",
              all_candles(db) == before and len(dirs(root)) == 5, (len(all_candles(db)), dirs(root)))
        rp._LOGS.clear()
        got = run(rp, tmp, apply=True)
        logs = "\n".join(rp._LOGS)
        check("P1 own 1m rows past 60 days but above the push mark kept; at/below the mark go",
              candle_ages(db, "SPY", "1m") == [1, 50, 65], candle_ages(db, "SPY", "1m"))
        check("P1b a current mark (5m) deletes by age as before",
              candle_ages(db, "SPY", "5m") == [10], candle_ages(db, "SPY", "5m"))
        check("P3 an own pair with no push mark (SPY|15m) keeps every row",
              candle_ages(db, "SPY", "15m") == [10, 35, 45], candle_ages(db, "SPY", "15m"))
        check("P3c ...and the log names it, once for the candles table",
              "SPY|15m" in logs and sum("candles" in ln and "SPY|15m" in ln for ln in rp._LOGS) == 1, logs)
        check("P4 another family's candles (QQQ on a SPY box) stay age-only",
              candle_ages(db, "QQQ", "1m") == [1], candle_ages(db, "QQQ", "1m"))
        left = dirs(root)
        check("P6 confirmed old dir goes; partly/un-confirmed old dirs kept; foreign-only old dir goes; today kept",
              left == sorted([names[9], names[8], names[0]]), (left, names))
        check("P6d ...and the kept date directories are named in one chain_snapshots line",
              sum("chain_snapshots" in ln and names[9] in ln and names[8] in ln for ln in rp._LOGS) == 1, logs)
        check("P7b the dry count equals what apply deleted",
              all(dry.get(k) == got.get(k) for k in ("candles/1m", "candles/5m", "candles/15m",
                                                     "tree/chain_snapshots")),
              {k: (dry.get(k), got.get(k)) for k in dry if k.startswith(("candles/", "tree/"))})

    # ── P2: healthy marks -> identical deletes to the age-only purge ──
    results = []
    for never in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            rp = load_rp(tmp, never=never)
            db = build_feed(tmp)
            healthy_tree = {10: {"SPY": (3, 3)}, 9: {"SPY": (4, 4)}, 7: {"QQQ": (2, None)}, 0: {"SPY": (2, 2)}}
            root, led, names = build_tree(rp, tmp, healthy_tree)
            save(tmp, "chain_ledger.json", led)
            save(tmp, "candle_ledger.json", healthy_marks())
            run(rp, tmp, apply=True)
            results.append((all_candles(db), [n for n in dirs(root)]))
    check("P2 healthy marks: same candles and same date directories deleted as age-only",
          results[0] == results[1] and len(results[0][1]) == 1, (len(results[0][0]), len(results[1][0]),
                                                                  results[0][1], results[1][1]))

    # ── P3b P6b: ledgers absent on a box that pushes ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp)
        db = build_feed(tmp)
        root, _led, names = build_tree(rp, tmp, TREE)
        before = all_candles(db)
        run(rp, tmp, apply=True)
        check("P3b candle ledger absent on a pushing box: no candle deleted",
              all_candles(db) == before, len(all_candles(db)))
        check("P3d ...and named once", sum("candle_ledger.json" in ln for ln in rp._LOGS) == 1, rp._LOGS)
        check("P6b chain ledger absent on a pushing box: no date directory deleted",
              len(dirs(root)) == 5, dirs(root))
        check("P6e ...and named once", sum("chain_ledger.json" in ln for ln in rp._LOGS) == 1, rp._LOGS)

    # ── P5: never-push box with stale ledgers -> age-only ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp, never=True)
        db = build_feed(tmp)
        root, _led, names = build_tree(rp, tmp, TREE)
        save(tmp, "candle_ledger.json", {"SPY|1m": ts_ms(200)})
        save(tmp, "chain_ledger.json", {})
        run(rp, tmp, apply=True)
        check("P5 never-push box: candles age-only",
              candle_ages(db, "SPY", "1m") == [1, 50] and candle_ages(db, "SPY", "15m") == [10]
              and candle_ages(db, "QQQ", "1m") == [1],
              (candle_ages(db, "SPY", "1m"), candle_ages(db, "SPY", "15m")))
        check("P5b never-push box: chain tree age-only", dirs(root) == [names[0]], dirs(root))

    # ── P6c: ledger keys written through a symlinked root ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp)
        build_feed(tmp)
        root, led, names = build_tree(rp, tmp, {10: {"SPY": (3, 3)}, 0: {"SPY": (1, 1)}})
        link = os.path.join(tmp, "alias")
        os.symlink(os.path.join(tmp, "data"), link)
        led2 = {p.replace(os.path.join(tmp, "data"), link): v for p, v in led.items()}
        save(tmp, "chain_ledger.json", led2)
        save(tmp, "candle_ledger.json", healthy_marks())
        run(rp, tmp, apply=True)
        check("P6c a key through a symlinked root confirms its file", dirs(root) == [names[0]], dirs(root))

    # ── P8: corrupt ledgers and a corrupt gzip ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp)
        db = build_feed(tmp)
        root, led, names = build_tree(rp, tmp, {10: {"SPY": (3, 3)}, 0: {"SPY": (1, 1)}})
        with open(os.path.join(root, names[10], "SPY.jsonl.gz"), "ab") as fh:
            fh.write(b"\x1f\x8b garbage")
        save(tmp, "candle_ledger.json", "{not json")
        save(tmp, "chain_ledger.json", "[1, 2")
        before = all_candles(db)
        try:
            rep = run(rp, tmp, apply=True)
            ok, why = isinstance(rep, dict), ""
        except Exception as exc:                                     # noqa: BLE001
            ok, why = False, repr(exc)
        check("P8 corrupt ledgers + corrupt gzip: purge() returns its report",
              ok, why)
        check("P8b ...and keeps the data", all_candles(db) == before and len(dirs(root)) == 2,
              (len(all_candles(db)), dirs(root)))
        rp2 = load_rp(tmp)
        save(tmp, "candle_ledger.json", healthy_marks())
        save(tmp, "chain_ledger.json", led)
        try:
            run(rp2, tmp, apply=True)
            ok2 = True
        except Exception as exc:                                     # noqa: BLE001
            ok2 = repr(exc)
        check("P8c a gzip with a torn tail counts its complete lines (3 confirmed -> deleted)",
              ok2 is True and dirs(root) == [names[0]], (ok2, dirs(root)))

    # ── P9: own symbol unreadable ──
    with tempfile.TemporaryDirectory() as tmp:
        rp = load_rp(tmp, me="")
        rp._push_scope = lambda: None
        db = build_feed(tmp)
        save(tmp, "candle_ledger.json", {"SPY|1m": ts_ms(1), "SPY|5m": ts_ms(10), "SPY|15m": ts_ms(10)})
        save(tmp, "chain_ledger.json", {})
        run(rp, tmp, apply=True)
        check("P9 own symbol unreadable: an unmarked pair of any family is kept (QQQ 1m)",
              candle_ages(db, "QQQ", "1m") == [1, 65, 75, 90] and candle_ages(db, "SPY", "1m") == [1, 50],
              (candle_ages(db, "QQQ", "1m"), candle_ages(db, "SPY", "1m")))

    # ── P10: constants only ──
    src = open(os.path.join(ROOT, "warehouse", "retention_purge.py"), encoding="utf-8").read()
    a = src.find("# ── r234 (RET.3)")
    blk = src[a:src.find("TREE_DAYS = {", a)] if a >= 0 else ""
    conf = open(os.path.join(ROOT, "configure.sh"), encoding="utf-8").read()
    check("P10 the RET.3 block exists, reads no env, and configure.sh names none of it",
          bool(blk) and "environ" not in blk and "CHAIN_LEDGER" not in conf and "RET.3" not in conf, len(blk))

    print()
    if FAILED:
        print(f"  RED -- {len(FAILED)} of {len(RAN)} failed: " + ", ".join(FAILED))
        sys.exit(1)
    print(f"  GREEN -- {len(RAN)} checks")


if __name__ == "__main__":
    main()
