import io
import subprocess
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

import gpu_sentinel as s
from gpu_sentinel.__main__ import main


class SentinelTests(unittest.TestCase):
    def read(self, data="15,4096,16384,69", apps="desktop"):
        with (
            patch.object(s, "capture", side_effect=[data, apps]),
            patch.object(s.os, "name", "posix"),
        ):
            return s.check()

    def test_idle_boundary(self):
        self.assertEqual(self.read()["state"], "ready")

    def test_busy_reasons(self):
        result = self.read("16,4095,16384,70", "desktop\nCS2.EXE")
        self.assertEqual(
            result["reasons"], ["gpu_load", "free_vram", "temperature", "process:cs2"]
        )

    def test_windows(self):
        with patch.object(s, "capture", return_value='"CS2.EXE","45","Console"'):
            self.assertIn("cs2", s.processes(True))

    def test_bad_data(self):
        for data in ["N/A", "", "0,20,10,30", "1,2,3,4\n1,2,3,4"]:
            self.assertEqual(self.read(data)["state"], "unknown")

    def test_no_processes(self):
        self.assertEqual(self.read(apps="")["state"], "unknown")

    def test_driver_missing(self):
        self.assertEqual(self.read(FileNotFoundError())["state"], "unknown")

    def test_probe_timeout(self):
        self.assertEqual(
            self.read(subprocess.TimeoutExpired("ps", 5))["state"], "unknown"
        )

    def test_streak(self):
        states = ["ready", "busy", "ready", "ready"]
        with (
            patch.object(
                s, "check", side_effect=[dict(state=x) for x in states]
            ) as probe,
            patch("time.sleep"),
        ):
            self.assertTrue(s.wait_ready(samples=2))
            self.assertEqual(probe.call_count, 4)

    def test_deadline(self):
        with (
            patch("time.monotonic", side_effect=[0, 1, 11]),
            patch.object(s, "check", return_value=dict(state="ready")),
        ):
            self.assertFalse(s.wait_ready(samples=1, timeout=10))

    def test_block_launch(self):
        with (
            patch.object(s, "check", return_value=dict(state="unknown")),
            patch("subprocess.run") as run,
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(main(["run", "--", "demo"]), 2)
            run.assert_not_called()

    def test_launch_once(self):
        with (
            patch.object(s, "check", return_value=dict(state="ready")),
            patch("subprocess.run") as run,
            redirect_stderr(io.StringIO()),
        ):
            run.return_value.returncode = 7
            self.assertEqual(main(["run", "--samples", "1", "--", "demo", "a b"]), 7)
            run.assert_called_once_with(["demo", "a b"], check=False)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            s.Policy(max_load=101)
        with self.assertRaises(ValueError):
            s.wait_ready(samples=0)
