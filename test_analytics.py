import json
import unittest
from datetime import datetime

from gpu_sentinel.analytics import Analytics


def gpu(i=0, load=4, free=8000):
    return dict(index=i, load=load, free=free, total=16000, temp=45)


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.stats = Analytics()
        self.base = datetime(2026, 6, 10, 12).timestamp()

    def feed(self, t, *cards, blocked=()):
        return self.stats.update(
            dict(
                timestamp=self.base + t,
                cards=cards,
                blocked=None if blocked is None else list(blocked),
            )
        )

    def test_distinct_cards_and_states(self):
        initial = self.feed(0, gpu(), gpu(1, 50))
        self.feed(2, gpu(), gpu(1), blocked=["foo"])
        self.feed(6, gpu(), blocked=None)
        end = self.feed(9, gpu(), gpu(1))
        self.assertEqual(initial["0"]["idle"], 0)
        self.assertEqual(end["0"]["idle"], 2)
        self.assertEqual(end["1"]["busy"], 2)
        for row in end.values():
            self.assertEqual(row["blocked"], 4)
            self.assertEqual(row["unknown"], 3)
        json.dumps(end, allow_nan=False)

    def test_gap_and_missing_card(self):
        self.feed(0, gpu())
        row = self.feed(11)["0"]
        self.assertEqual(row["unknown"], 11)
        self.assertEqual(row["state"], "unknown")
        end = self.feed(15, gpu(), gpu(1))
        self.assertEqual(end["0"]["unknown"], 15)
        self.assertEqual(end["1"]["unknown"], 0)

    def test_retention_after_load_and_reset(self):
        self.feed(0, gpu(load=80))
        for sec in range(2, 62, 2):
            self.assertFalse(self.feed(sec, gpu(free=2500))["0"]["retention"])
        self.assertTrue(self.feed(62, gpu(free=2500))["0"]["retention"])
        self.assertFalse(self.feed(64, gpu())["0"]["retention"])

    def test_no_retention_without_continuity(self):
        self.feed(0, gpu(load=70))
        self.feed(1, gpu(free=200))
        for sec in range(20, 100, 2):
            self.assertFalse(self.feed(sec, gpu(free=200))["0"]["retention"])

    def test_date_change(self):
        self.base = datetime(2026, 6, 10, 23, 59, 56).timestamp()
        self.feed(0, gpu())
        row = self.feed(6, gpu())["0"]
        self.assertEqual(row["date"], "2026-06-11")
        self.assertEqual(row["idle"], 2)

    def test_clock_reset(self):
        self.feed(0, gpu())
        self.feed(4, gpu())
        self.assertEqual(self.feed(1, gpu())["0"]["state"], "unknown")
        row = self.feed(5, gpu())["0"]
        self.assertEqual(row["idle"], 4)
        self.assertEqual(row["unknown"], 1)

    def test_invalid(self):
        for value in (None, float("nan"), -1, 101):
            self.assertEqual(self.feed(1, gpu(load=value))["0"]["state"], "unknown")
