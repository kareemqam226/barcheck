"""Download 5-minute bars from Yahoo's chart endpoint into a plain CSV.

    python3 fetch_bars.py NQ=F 30d data/nq_5m.csv

Output columns: ts (ISO 8601, UTC), open, high, low, close, volume.
No API key. Yahoo serves delayed intraday data; the point of this file is to
have a real dataset to check, not to be a price feed.
"""
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone


def fetch(symbol, span="30d", interval="5m"):
    query = urllib.parse.urlencode({"interval": interval, "range": span})
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    result = payload["chart"]["result"][0]
    stamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]
    rows = []
    for i, ts in enumerate(stamps):
        o, h, l, c, v = (quote[k][i] for k in ("open", "high", "low", "close", "volume"))
        if None in (o, h, l, c):
            continue
        rows.append((datetime.fromtimestamp(ts, timezone.utc), o, h, l, c, v or 0))
    return result["meta"], rows


def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "NQ=F"
    span = sys.argv[2] if len(sys.argv) > 2 else "30d"
    out = sys.argv[3] if len(sys.argv) > 3 else "data/bars_5m.csv"
    meta, rows = fetch(symbol, span)
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ts", "open", "high", "low", "close", "volume"])
        for ts, o, h, l, c, v in rows:
            w.writerow([ts.isoformat().replace("+00:00", "Z"), o, h, l, c, v])
    print(f"{out}: {len(rows)} bars, {meta.get('symbol')} {meta.get('dataGranularity')}, tz {meta.get('exchangeTimezoneName')}")


if __name__ == "__main__":
    main()
