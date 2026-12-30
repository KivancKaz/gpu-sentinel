import io
import json
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from gpu_sentinel import check_admission, wait_ready
from gpu_sentinel.__main__ import main
from gpu_sentinel.scheduler import SCHEMA, write_signal


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "queue.sentinel.json"
        probe = patch("gpu_sentinel.check", return_value=dict(state="ready", gpu=0, reasons=[]))
        self.probe = probe.start()
        self.addCleanup(probe.stop)

    def publish(self, **changes):
        record = dict(schema=SCHEMA, gpu=0, timestamp=time.time(), state="ready",
                      allowed=True, remaining_s=0)
        write_signal(self.path, {**record, **changes})

    def test_invalid_never_runs(self):
        for changes in ({"gpu":1}, {"timestamp":time.time()-9}, {"state":"stopped"},
                        {"state":"unknown"}, {"timestamp":time.time()+30}):
            self.publish(**changes)
            with patch("subprocess.run") as launch, redirect_stderr(io.StringIO()):
                self.assertEqual(main(["run","--signal",str(self.path),"--samples","1","--","job"]),2)
                launch.assert_not_called()

    def test_missing_and_broken(self):
        for content in (None, "{", "null"):
            if content:
                self.path.write_text(content)
            self.assertFalse(wait_ready(samples=1, signal_path=self.path))

    def test_busy_and_grace_veto(self):
        for changes in ({"state":"busy"}, {"state":"starting"}, {"remaining_s":9},{"allowed":False}):
            self.publish(**changes)
            with redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(["status","--signal",str(self.path)]),1)
            self.assertEqual(json.loads(output.getvalue())["state"],"busy")

    def test_permit_does_not_override_local_busy(self):
        self.publish()
        self.probe.return_value = dict(state="busy",gpu=0,reasons=["process:cs2"])
        self.assertEqual(check_admission(signal_path=self.path)["state"],"busy")

    def test_revocation_before_launch(self):
        self.publish()
        self.assertFalse(wait_ready(signal_path=self.path, samples=1,
                         report=lambda _: self.publish(state="busy",allowed=False)))

    def test_wait_for_permit_then_start(self):
        self.publish(state="busy",allowed=False)
        with patch("time.sleep",side_effect=lambda _: self.publish()), patch(
            "subprocess.run") as run, redirect_stderr(io.StringIO()):
            run.return_value.returncode=0
            self.assertEqual(main(["run","--signal",str(self.path),"--samples","2","--","job"]),0)
            self.assertEqual(self.probe.call_count,3)
            run.assert_called_once_with(["job"],check=False)

    def test_long_gap_resets_even_without_grace(self):
        clock=[0]
        def advance(_):
            clock[0] += 30 if clock[0]==0 else 5
        with patch("time.sleep",side_effect=advance),patch("time.monotonic",side_effect=lambda:clock[0]):
            self.assertTrue(wait_ready(samples=2))
            self.assertEqual(self.probe.call_count,3)

    def test_version_matches_package_and_dashboard(self):
        from gpu_sentinel import __version__
        with self.assertRaises(SystemExit) as exit_code, redirect_stdout(io.StringIO()) as output:
            main(["--version"])
        self.assertEqual(exit_code.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), "GPU Sentinel " + __version__)
        self.assertIn(f'version = "{__version__}"', Path("pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn(f'<small>v{__version__}</small>', Path("gpu_sentinel/panel.html").read_text(encoding="utf-8"))

    def test_wait_respects_stop(self):
        self.publish(state="stopped", allowed=False)
        with redirect_stderr(io.StringIO()) as output:
            self.assertEqual(main(["wait", "--samples", "1", "--signal", str(self.path)]), 2)
        self.assertEqual(json.loads(output.getvalue())["reasons"], ["signal_stopped"])

    def test_signal_rejected_for_health(self):
        with self.assertRaises(SystemExit) as error, redirect_stderr(io.StringIO()):
            main(["health", "--signal", str(self.path)])
        self.assertEqual(error.exception.code, 2)
