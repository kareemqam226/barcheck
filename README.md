# barcheck

Integrity checks for intraday futures bars, before a backtest gets to trust them.

Python 3.10, standard library only.

## Why

Every backtest assumes its data is clean. Mine was not, twice: a session boundary
that looked fine on a chart but was an hour off after a clock change, and a
downloaded pull with a whole day missing. Neither showed up in the equity curve,
which is the point: bad data does not announce itself, it just makes the results
wrong in a quiet way.

So before the strategy work, a checker that answers one question: are the holes
in this dataset real (the market was shut) or bugs (dropped bars, a bad timezone,
a double-loaded day)?

## What it checks

| Check | What it catches |
| --- | --- |
| duplicates | the same timestamp loaded twice |
| out of order | a merge that scrambled the sequence |
| zero volume | thin or empty bars |
| gaps inside the session | dropped bars while the market was open |
| gaps outside the session | holidays and the daily maintenance break, reported separately so they do not drown the real ones |
| RTH bar count per day | short sessions, early closes, truncated downloads |
| session open time | a dataset built on a fixed UTC offset shows up as a session that opens at 08:30 or 10:30 New York instead of 09:30 |

Times are read as UTC and judged in `America/New_York`, so the daily maintenance
break, the Friday close and the Sunday open are all handled in exchange time
rather than in whatever offset the file was written with.

## Run it

```bash
python3 fetch_bars.py NQ=F 30d data/nq_5m.csv
python3 barcheck.py data/nq_5m.csv
python3 analyze.py data/nq_5m.csv
python3 -m unittest discover -s . -p "test_*.py"
```

## What it found on 30 days of NQ, 5-minute bars

6,637 bars, 25 sessions, 0 duplicates, 0 out-of-order bars, 22 zero-volume bars
(0.3%). The checker flagged 26 gaps inside the session, 467 missing bars.

`analyze.py` sorts those 26 into patterns:

| Pattern | Gaps | Missing bars |
| --- | --- | --- |
| Full session missing (Thanksgiving) | 1 | 390 |
| Partial session (27 Nov early close) | 1 | 49 |
| One bar missing at midnight ET, every night | 18 | 18 |
| Friday close to Sunday open | 4 | 8 |
| No pattern | 2 | 2 |

439 of the 467 missing bars are the exchange being closed. The interesting part
is the rest: a bar missing at midnight New York time on 18 separate nights, and
none of them in the same check on gold. That is not something you notice by
looking at a chart.

## Limitations, stated plainly

- No exchange holiday calendar. A holiday is flagged as data loss, which is why
  the classifier exists. It guesses from the size of the gap, not from a calendar.
- The session model is CME index futures: Sunday 18:00 to Friday 17:00 New York,
  with a 17:00-18:00 break. Other products need their own hours.
- It checks shape, not correctness: a wrong price is still a well-formed bar.
- Yahoo's intraday endpoint is delayed and occasionally drops prints, which is
  why it is a test dataset here and not a feed.

## Next

Feed it a real Databento pull, and add the holiday calendar so "closed" and
"missing" stop being the same flag.
