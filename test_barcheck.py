import csv
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import barcheck


def write_csv(rows):
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8")
    w = csv.writer(fh)
    w.writerow(["ts", "open", "high", "low", "close", "volume"])
    for ts in rows:
        w.writerow([ts.isoformat().replace("+00:00", "Z"), 100, 101, 99, 100.5, 10])
    fh.close()
    return fh.name


def utc(y, m, d, hh, mm):
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


class TestBarcheck(unittest.TestCase):
    """December: New York is UTC-5, so 09:30 ET is 14:30Z."""

    def setUp(self):
        self.paths = []

    def tearDown(self):
        for p in self.paths:
            os.unlink(p)

    def report(self, rows):
        p = write_csv(rows)
        self.paths.append(p)
        return barcheck.report(p, 5)

    def test_clean_session_has_no_flags(self):
        rows = [utc(2026, 12, 1, 14, 30 + i) for i in range(0, 15, 5)]
        r = self.report(rows)
        self.assertEqual(r["duplicates"], 0)
        self.assertEqual(r["unexpected_gaps"], 0)
        self.assertEqual(r["rth_bars_total"], 3)

    def test_duplicate_timestamp_detected(self):
        rows = [utc(2026, 12, 1, 14, 30), utc(2026, 12, 1, 14, 30), utc(2026, 12, 1, 14, 40)]
        r = self.report(rows)
        self.assertEqual(r["duplicates"], 1)

    def test_out_of_order_detected(self):
        rows = [utc(2026, 12, 1, 14, 40), utc(2026, 12, 1, 14, 30), utc(2026, 12, 1, 14, 50)]
        r = self.report(rows)
        self.assertGreaterEqual(r["out_of_order"], 1)

    def test_missing_bar_inside_session_flagged(self):
        rows = [utc(2026, 12, 1, 14, 30), utc(2026, 12, 1, 14, 35), utc(2026, 12, 1, 14, 45)]
        r = self.report(rows)
        self.assertEqual(r["unexpected_gaps"], 1)
        self.assertEqual(r["unexpected_gap_missing_bars"], 1)

    def test_weekend_gap_is_expected(self):
        # Friday 16:55 ET = 21:55Z, Sunday 18:05 ET = 23:05Z
        rows = [utc(2026, 12, 4, 21, 55), utc(2026, 12, 6, 23, 0)]  # Sunday 18:00 ET open
        r = self.report(rows)
        self.assertEqual(r["unexpected_gaps"], 0)
        self.assertEqual(r["expected_gaps"], 1)

    def test_late_open_detected(self):
        rows = [utc(2026, 12, 1, 15, 30), utc(2026, 12, 1, 15, 35)]  # 10:30 ET, not 09:30
        r = self.report(rows)
        self.assertIn("2026-12-01", r["session_opens_not_at_0930"])

    def test_short_session_listed(self):
        rows = [utc(2026, 12, 1, 14, 30 + i) for i in range(0, 10, 5)]  # 2 of 78 bars
        r = self.report(rows)
        self.assertEqual(r["short_sessions"], {"2026-12-01": 2})

    def test_holiday_is_flagged_not_excused(self):
        # A whole Thursday missing: the tool flags it, it has no exchange calendar.
        rows = [utc(2026, 12, 2, 14, 30), utc(2026, 12, 4, 14, 30)]
        r = self.report(rows)
        self.assertEqual(r["unexpected_gaps"], 1)
        self.assertGreater(r["unexpected_gap_missing_bars"], 100)


if __name__ == "__main__":
    unittest.main()
