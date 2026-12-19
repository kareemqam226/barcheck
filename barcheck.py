"""Integrity checks for intraday futures bars.

    python3 barcheck.py data/nq_5m.csv --interval 5

Answers the question a backtest never asks: is this dataset clean, and are the
holes in it real (holidays, half sessions) or bugs (dropped bars, a bad
timezone, a double-loaded day)?

Checks: duplicate timestamps, ordering, empty bars, gaps inside the session,
short RTH sessions, and whether the session actually opens at 09:30 New York
time (which is how a fixed-UTC-offset dataset gives itself away).

Standard library only. Times are read as UTC and judged in America/New_York.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
RTH_OPEN = (9, 30)
RTH_CLOSE = (16, 0)


def load(path):
    bars = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            ts = datetime.fromisoformat(row["ts"].replace("Z", "+00:00")).astimezone(timezone.utc)
            bars.append({"ts": ts, "close": float(row["close"]), "volume": float(row.get("volume") or 0)})
    return bars


def ny(ts):
    return ts.astimezone(NY)


def is_open(ts):
    """Is the CME index-futures session open at this instant? (Globex hours.)"""
    t = ny(ts)
    wd, hm = t.weekday(), (t.hour, t.minute)
    if wd == 5:
        return False
    if wd == 4 and hm >= (17, 0):
        return False
    if wd == 6:
        return hm >= (18, 0)
    return not ((17, 0) <= hm < (18, 0))


def in_rth(ts):
    t = ny(ts)
    if t.weekday() >= 5:
        return False
    return RTH_OPEN <= (t.hour, t.minute) < RTH_CLOSE


def find_gaps(bars, interval_min):
    step = timedelta(minutes=interval_min)
    expected, unexpected = [], []
    for prev, cur in zip(bars, bars[1:]):
        delta = cur["ts"] - prev["ts"]
        if delta <= step:
            continue
        missed = 0
        probe = prev["ts"] + step
        while probe < cur["ts"]:
            if is_open(probe):
                missed += 1
            probe += step
        if missed:
            unexpected.append({"from": prev["ts"], "to": cur["ts"], "missing": missed})
        else:
            expected.append({"from": prev["ts"], "to": cur["ts"]})
    return expected, unexpected


def rth_days(bars):
    per_day = defaultdict(int)
    first_bar = {}
    for b in bars:
        if not in_rth(b["ts"]):
            continue
        t = ny(b["ts"])
        day = t.date().isoformat()
        per_day[day] += 1
        first_bar.setdefault(day, (t.hour, t.minute))
    return per_day, first_bar


def report(path, interval_min=5):
    bars = load(path)
    if not bars:
        return {"path": path, "bars": 0, "error": "empty file"}

    stamps = [b["ts"] for b in bars]
    dupes = [ts for ts, n in Counter(stamps).items() if n > 1]
    out_of_order = sum(1 for a, b in zip(stamps, bars[1:]) if b["ts"] <= a)
    empty = sum(1 for b in bars if b["volume"] == 0)

    expected_gaps, unexpected_gaps = find_gaps(bars, interval_min)
    per_day, first_bar = rth_days(bars)
    expected_rth = (RTH_CLOSE[0] * 60 + RTH_CLOSE[1] - RTH_OPEN[0] * 60 - RTH_OPEN[1]) // interval_min
    short_days = {d: n for d, n in sorted(per_day.items()) if n < expected_rth}
    late_opens = {d: f"{h:02d}:{m:02d}" for d, (h, m) in first_bar.items() if (h, m) != RTH_OPEN}

    return {
        "path": path,
        "bars": len(bars),
        "first": stamps[0].isoformat(),
        "last": stamps[-1].isoformat(),
        "trading_days": len(per_day),
        "duplicates": len(dupes),
        "out_of_order": out_of_order,
        "zero_volume_bars": empty,
        "zero_volume_pct": round(100 * empty / len(bars), 1),
        "expected_gaps": len(expected_gaps),
        "unexpected_gaps": len(unexpected_gaps),
        "unexpected_gap_missing_bars": sum(g["missing"] for g in unexpected_gaps),
        "largest_unexpected_gap": max(unexpected_gaps, key=lambda g: g["missing"]) if unexpected_gaps else None,
        "rth_bars_expected_per_day": expected_rth,
        "short_sessions": short_days,
        "session_opens_not_at_0930": late_opens,
        "rth_bars_total": sum(per_day.values()),
        "expected_rth_bars_total": expected_rth * len(per_day),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--interval", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    out = [report(p, args.interval) for p in args.files]
    if args.json:
        print(json.dumps(out, indent=2, default=str))
        return
    for r in out:
        print(f"\n{r['path']}")
        print(f"  bars              {r['bars']:,}   {r['first']} .. {r['last']}")
        print(f"  trading days      {r['trading_days']}")
        print(f"  duplicates        {r['duplicates']}")
        print(f"  out of order      {r['out_of_order']}")
        print(f"  zero volume       {r['zero_volume_bars']:,} ({r['zero_volume_pct']}%)")
        print(f"  gaps (closed)     {r['expected_gaps']} expected, market shut in between")
        print(f"  gaps (open)       {r['unexpected_gaps']} unexpected, {r['unexpected_gap_missing_bars']} missing bars")
        if r["largest_unexpected_gap"]:
            g = r["largest_unexpected_gap"]
            print(f"    largest         {g['missing']} bars, {g['from']} -> {g['to']}")
        print(f"  RTH bars          {r['rth_bars_total']:,} of {r['expected_rth_bars_total']:,} expected "
              f"({r['rth_bars_expected_per_day']}/day)")
        print(f"  short sessions    {len(r['short_sessions'])}: {', '.join(list(r['short_sessions'])[:8]) or 'none'}")
        print(f"  opens not 09:30   {len(r['session_opens_not_at_0930'])}: {r['session_opens_not_at_0930'] or 'none'}")


if __name__ == "__main__":
    main()
