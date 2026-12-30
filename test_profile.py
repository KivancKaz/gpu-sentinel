import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from gpu_sentinel import Policy
from gpu_sentinel.__main__ import main
from gpu_sentinel.profile import profile


class ProfileTests(unittest.TestCase):
    def test_private_histogram_and_resets(self):
        ready = dict(state="ready", free_mib=8191, gpu=8)
        readings = [ready, ready, dict(state="busy", reasons=["process:private"]),
                    ready, dict(state="unknown", reasons=["private path"]), ready, ready]
        with patch("gpu_sentinel.profile.check", side_effect=readings), \
             patch("gpu_sentinel.profile.time.sleep"), \
             patch("gpu_sentinel.profile.time.monotonic", side_effect=range(7)):
            result = profile(Policy(), 7, 1, 1)
        self.assertEqual(result, dict(schema="queueglide.v1", samples=7, unknown=1,
                                      blocked=1, warming=3, bins=[(7936, 2)]))

    def test_unavailable(self):
        with patch("gpu_sentinel.profile.check", return_value={"state": "unknown"}), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["profile", "--samples", "1"]), 2)
        self.assertEqual(json.loads(output.getvalue())["unknown"], 1)

    def test_bounds(self):
        for n, step in [(0, 1), (3601, 1), (1, 0), (1, 10)]:
            with self.assertRaises(ValueError):
                profile(Policy(), n, step, 0)

    def test_export_never_overwrites(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder, \
             patch("gpu_sentinel.profile.check", return_value=dict(state="ready",free_mib=8447)):
            path = Path(folder) / "profile.json"
            args = ["profile", "--samples", "1", "--output", str(path)]
            self.assertEqual(main(args), 0)
            self.assertEqual(json.loads(path.read_text())["bins"], [[8192, 1]])
            path.write_text("keep")
            from contextlib import redirect_stderr
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(path.read_text(), "keep")
