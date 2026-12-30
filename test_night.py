import unittest
from datetime import datetime
from unittest.mock import patch

from gpu_sentinel import Policy, QuietHours, check
from gpu_sentinel.scheduler import settings


class NightTests(unittest.TestCase):
    def test_cross_midnight(self):
        quiet = QuietHours("23:00", "07:00", 90, 45)
        for hour, result in [(23, True), (6, True), (7, False), (22, False)]:
            self.assertEqual(quiet.active(datetime(2026, 1, 1, hour)), result)

    def test_daytime(self):
        quiet = QuietHours("10:15", "12:30", 50, 20)
        self.assertFalse(quiet.active(datetime(2026, 1, 1, 10, 14)))
        self.assertTrue(quiet.active(datetime(2026, 1, 1, 10, 15)))

    def test_invalid(self):
        for bad in ["11:00", "24:00", "0:00", False]:
            with self.assertRaises(ValueError):
                QuietHours(bad, "11:00", 50, 45)

    def test_quiet(self):
        policy, _ = settings("settings.night.json")
        with (
            patch.object(QuietHours, "active", return_value=True),
            patch("gpu_sentinel.processes", return_value={"desktop"}),
        ):
            with patch("gpu_sentinel.capture", return_value="2,9000,16384,50,99,55"):
                self.assertEqual(check(policy)["reasons"], ["quiet_power", "quiet_fan"])
            with patch("gpu_sentinel.capture", return_value="2,9000,16384,50,88,N/A"):
                self.assertEqual(check(policy)["state"], "unknown")

    def test_no_quiet(self):
        with (
            patch("gpu_sentinel.capture", return_value="2,9000,16384,50"),
            patch("gpu_sentinel.processes", return_value={"desktop"}),
        ):
            self.assertEqual(check(Policy())["state"], "ready")
