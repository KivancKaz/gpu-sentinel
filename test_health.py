import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from gpu_sentinel import Policy, health, scheduler, wait_ready
from gpu_sentinel.dashboard import demo


class HealthTests(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(health.evaluate({})["status"], "unknown")

    def test_xml(self):
        values = health.parse("""<nvidia_smi_log><gpu>
        <temperature><gpu_temp>57 C</gpu_temp><memory_temp>N/A</memory_temp></temperature>
        <fan_speed>0 %</fan_speed>
        <gpu_power_readings><instant_power_draw>48.50 W</instant_power_draw></gpu_power_readings>
        <clocks_event_reasons><clocks_event_reason_hw_thermal_slowdown>Not Active</clocks_event_reason_hw_thermal_slowdown></clocks_event_reasons>
        </gpu></nvidia_smi_log>""")
        self.assertIsNone(values["memory"])
        self.assertEqual(values["fan"], 0)
        self.assertEqual(values["power"], 48.5)
        self.assertIs(values["throttle"], False)
        self.assertEqual(health.evaluate(values)["status"], "ok")

    def test_threshold(self):
        self.assertEqual(health.evaluate(dict(temp=70))["warnings"], ["temp"])
        self.assertEqual(health.evaluate(dict(temp=65, limit=64))["warnings"], ["temp"])

    def test_errors(self):
        self.assertEqual(
            health.evaluate(
                dict(temp=55, memory=95, memory_limit=93, throttle=True, ecc=1)
            )["warnings"],
            ["memory", "throttle", "ecc"],
        )

    def test_demo_never_probes(self):
        with patch.object(health.hw, "query", side_effect=AssertionError):
            self.assertTrue(health.inspect_gpu(0, 40, demo(0))["demo"])

    def test_invalid_xml_fallback(self):
        with patch.object(health.hw, "query", return_value="broken"):
            self.assertEqual(health.inspect_gpu(0, 70)["status"], "unknown")

    def test_translations(self):
        lines = (
            Path("gpu_sentinel/languages.txt").read_text(encoding="utf8").splitlines()
        )
        self.assertEqual(len(lines), 50)
        self.assertEqual(len({x.split("|")[0] for x in lines}), 50)
        for line in lines:
            self.assertEqual(len(line.split("|")), 27)
            self.assertTrue(all(line.split("|")))


class GateTests(unittest.TestCase):
    def test_grace(self):
        gate = scheduler.Gate(180)
        for i in range(180):
            self.assertFalse(gate.update("ready", i)[0])
        self.assertTrue(gate.update("ready", 180)[0])
        self.assertFalse(gate.update("busy", 181)[0])
        self.assertEqual(gate.update("ready", 182), (False, 180))

    def test_sleep_gap(self):
        gate = scheduler.Gate(20)
        gate.update("ready", 0)
        self.assertFalse(gate.update("ready", 30)[0])
        self.assertFalse(gate.update("unknown", 32)[0])

    def test_cli_grace(self):
        with (
            patch("gpu_sentinel.check", return_value={"state": "ready"}) as probe,
            patch("time.sleep"),
            patch("time.monotonic", side_effect=[0, 0, 0, 0, 0, 5, 5, 5, 5]),
        ):
            self.assertTrue(wait_ready(grace=5, samples=1))
            self.assertEqual(probe.call_count, 2)

    def test_signal_expiry(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "test.sentinel.json"
            self.assertFalse(scheduler.permitted(p))
            signal = dict(
                schema=scheduler.SCHEMA,
                gpu=0,
                state="ready",
                allowed=True,
                timestamp=time.time(),
            )
            scheduler.write_signal(p, signal)
            self.assertTrue(scheduler.permitted(p))
            self.assertFalse(scheduler.permitted(p, 1))
            signal["timestamp"] -= 9
            scheduler.write_signal(p, signal)
            self.assertFalse(scheduler.permitted(p))

    def test_preserve(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "test.sentinel.json"
            p.write_text("{}")
            with self.assertRaises(ValueError):
                scheduler.watch(Policy(), 0, p)
            self.assertEqual(p.read_text(), "{}")

    def test_stop(self):
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(scheduler, "check", side_effect=KeyboardInterrupt),
            patch("builtins.print"),
        ):
            p = Path(root) / "test.sentinel.json"
            with self.assertRaises(KeyboardInterrupt):
                scheduler.watch(Policy(), 0, p)
            self.assertFalse(scheduler.permitted(p))
            self.assertEqual(json.loads(p.read_text())["state"], "stopped")

    def test_rules(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root) / "rules.json"
            p.write_text('{"allow":["FFmpeg.exe"],"block":["test.exe"]}')
            policy, grace = scheduler.settings(p)
            self.assertNotIn("ffmpeg", policy.block)
            self.assertIn("test", policy.block)
            self.assertEqual(grace, 180)
            p.write_text('{"allow":["test"],"block":["test.exe"]}')
            with self.assertRaises(ValueError):
                scheduler.settings(p)
