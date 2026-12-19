"""Classify the gaps barcheck finds, so a report says "explained" or "look here".

A checker without an exchange calendar flags every holiday as data loss. This
groups the flags into patterns instead: full sessions missing, partial sessions,
the weekend open convention, and the odd single bar.

    python3 analyze.py data/nq_5m.csv
"""
import json
import sys
from collections import Counter

import barcheck as bc


def classify(gap):
    f, t = bc.ny(gap["from"]), bc.ny(gap["to"])
    if gap["missing"] >= 200:
        return "full session(s) missing (holiday?)"
    if gap["missing"] >= 10:
        return "partial session missing (early close?)"
    if f.weekday() == 4 and (f.hour, f.minute) >= (16, 55):
        return "weekend gap (Friday close to Sunday open)"
    if (f.hour, f.minute) == (23, 55) and (t.hour, t.minute) == (0, 5):
        return "bar missing at midnight ET"
    return "single or few bars, no pattern"


def summarise(path, interval=5):
    bars = bc.load(path)
    expected, unexpected = bc.find_gaps(bars, interval)
    buckets = Counter()
    bars_in = Counter()
    for g in unexpected:
        k = classify(g)
        buckets[k] += 1
        bars_in[k] += g["missing"]
    return {
        "file": path,
        "bars": len(bars),
        "unexpected_gap_count": len(unexpected),
        "missing_bars": sum(g["missing"] for g in unexpected),
        "patterns": [
            {"pattern": k, "gaps": buckets[k], "missing_bars": bars_in[k]}
            for k in sorted(buckets, key=lambda k: -bars_in[k])
        ],
    }


if __name__ == "__main__":
    out = [summarise(p) for p in sys.argv[1:]]
    print(json.dumps(out, indent=2))
