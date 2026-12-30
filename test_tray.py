import unittest
from unittest.mock import patch

from gpu_sentinel import Policy
from gpu_sentinel.scheduler import Gate
from gpu_sentinel.tray_ui import describe, simulated, translations


class TrayTests(unittest.TestCase):
    def test_simulated_does_not_touch_hardware(self):
        with patch("gpu_sentinel.tray_ui.check", side_effect=AssertionError):
            self.assertEqual(simulated(Policy(max_load=0), 0)["state"], "busy")

    def test_preview_resets_and_recovers(self):
        gate = Gate(3)
        lang = translations()["en"]
        idle = simulated(Policy(max_load=100), 0)
        self.assertEqual(describe(idle, gate, 1, lang)[1], "Wait · 3 s")
        self.assertEqual(describe(idle, gate, 4, lang)[1], "Ready")
        self.assertEqual(describe({}, gate, 5, lang)[1], "Unavailable")
        self.assertEqual(describe(idle, gate, 6, lang)[1], "Wait · 3 s")
        self.assertEqual(describe(dict(idle, state="busy"), gate, 7, lang)[1], "Wait")
        self.assertEqual(describe(idle, gate, 8, lang)[1], "Wait · 3 s")

    def test_all_locales_have_status(self):
        languages = translations()
        self.assertEqual(len(languages), 50)
        for words in languages.values():
            self.assertTrue(describe({}, Gate(0), 0, words)[1])
