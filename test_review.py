import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from gpu_sentinel import Policy
from gpu_sentinel import scheduler as s


class ReviewTests(unittest.TestCase):
    def test_one_writer(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "gpu.sentinel.json"
            with s.exclusive_writer(p):
                s.write_signal(p, {"state": "busy"})
                with self.assertRaisesRegex(ValueError, "exclusive"):
                    s.watch(Policy(), 0, p)
                self.assertIn("busy", p.read_text())
            with s.exclusive_writer(p):
                pass

    def test_stalled_receiver(self):
        started, release = threading.Event(), threading.Event()

        def delayed(*args):
            started.set()
            release.wait(12)

        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "test.sentinel.json"
            count = 0

            def step(_):
                nonlocal count
                self.assertTrue(started.wait(2))
                count += 1
                self.assertTrue(s.permitted(p))
                if count == 6:
                    release.set()
                    raise KeyboardInterrupt()
                threading.Event().wait(2)

            with (
                patch.dict(
                    os.environ,
                    {"GPU_SENTINEL_WEBHOOK": "https://example.invalid/test"},
                    clear=True,
                ),
                patch("gpu_sentinel.hooks._post", side_effect=delayed),
                patch.object(s, "check", return_value=dict(state="ready", reasons=[])),
                patch("gpu_sentinel.scheduler.time.sleep", side_effect=step),
                patch("builtins.print"),
            ):
                try:
                    with self.assertRaises(KeyboardInterrupt):
                        s.watch(Policy(), 0, p, enable_hooks=True)
                finally:
                    release.set()
                self.assertEqual(count, 6)
                self.assertFalse(s.permitted(p))

    def test_available_zero_and_false(self):
        from gpu_sentinel.health import evaluate

        result = evaluate({"temp": 40, "fan": 0, "throttle": False, "memory": None})
        self.assertEqual((result["available"], result["total_fields"]), (3, 6))

    def test_stale_demo(self):
        from gpu_sentinel.dashboard import demo
        from gpu_sentinel.health import inspect_gpu

        data = demo(1)
        data["timestamp"] = 1000
        self.assertEqual(inspect_gpu(0, 70, data)["timestamp"], 1000)

    def test_bad_signal(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "x.sentinel.json"
            for change in [
                {"gpu": False},
                {"timestamp": time.time() + 100},
                {"remaining_s": 1},
                {"allowed": "true"},
                {"state": "busy"},
                {"schema": "unknown"},
            ]:
                record = dict(
                    schema=s.SCHEMA,
                    gpu=0,
                    state="ready",
                    allowed=True,
                    timestamp=time.time(),
                )
                record.update(change)
                s.write_signal(file, record)
                self.assertFalse(s.permitted(file))

    def test_redacted_panel_signal(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "x.sentinel.json"
            s.write_signal(
                file,
                dict(
                    schema=s.SCHEMA,
                    gpu=0,
                    state="ready",
                    allowed=True,
                    timestamp=time.time(),
                    reasons=["private-process"],
                ),
            )
            self.assertNotIn("reasons", s.read_signal(file))
            self.assertTrue(s.read_signal(file)["allowed"])
