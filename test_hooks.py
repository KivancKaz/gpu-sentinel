import io
import os
import threading
import time
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

from gpu_sentinel import hooks


def sample(state="ready", allowed=True):
    return dict(
        gpu=0,
        state=state,
        allowed=allowed,
        timestamp=time.time(),
        reasons=["private-name.exe"],
    )


class HookTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_disabled_by_default(self):
        h = hooks.Hooks()
        self.assertEqual(h.channels, [])
        h.publish(sample())
        h.close()

    def test_rejects_invalid_settings(self):
        for url in [
            "http://host/hook",
            "https://user:password@host",
            "https://[bad",
            "https://host:99999",
            "https://host/\r\nkey",
        ]:
            with (
                patch.dict(os.environ, GPU_SENTINEL_WEBHOOK=url),
                self.assertRaises(ValueError),
            ):
                hooks.Hooks()
        with (
            patch.dict(os.environ, GPU_SENTINEL_TELEGRAM_TOKEN="secret"),
            self.assertRaises(ValueError),
        ):
            hooks.Hooks()

    def test_no_redirect(self):
        with patch("gpu_sentinel.hooks.http.client.HTTPSConnection") as connect:
            conn = connect.return_value
            conn.getresponse.return_value.__enter__.return_value.status = 307
            with self.assertRaises(OSError):
                hooks._post("https://example.org/a?x=1", {"state": "ready"}, "token")
            connect.assert_called_once_with("example.org", None, timeout=3)
            conn.request.assert_called_once()
            conn.close.assert_called_once()

    @patch("gpu_sentinel.hooks._post")
    def test_chat_dedup_and_redaction(self, post):
        os.environ.update(
            GPU_SENTINEL_TELEGRAM_TOKEN="123:tok",
            GPU_SENTINEL_TELEGRAM_CHAT_ID="-123",
            GPU_SENTINEL_DISCORD_WEBHOOK="https://discord.com/api/webhooks/12/abc",
        )
        h = hooks.Hooks()
        for _ in range(20):
            h.publish(sample("busy", False))
        h.close()
        bodies = [c.args[1] for c in post.call_args_list]
        self.assertEqual(len(bodies), 2)
        self.assertNotIn("private-name", str(bodies))
        self.assertIn("pause", str(bodies))
        self.assertIn("allowed_mentions", str(bodies))
        self.assertIn("chat_id", str(bodies))

    def test_nonblocking_latest_and_shutdown(self):
        os.environ["GPU_SENTINEL_WEBHOOK"] = "https://example.org/jobs"
        started, release = threading.Event(), threading.Event()

        def send(*args):
            started.set()
            release.wait(2)

        with patch.object(hooks, "_post", side_effect=send) as post:
            h = hooks.Hooks()
            h.publish(sample())
            self.assertTrue(started.wait(1))
            for i in range(50):
                h.publish(sample("busy", False))
                h.publish(sample())
            h.publish(sample("stopped", False))
            release.set()
            h.close()
            self.assertEqual(
                [c.args[1]["action"] for c in post.call_args_list], ["resume", "pause"]
            )
            self.assertEqual(post.call_args.args[1]["state"], "stopped")

    def test_renew(self):
        os.environ["GPU_SENTINEL_WEBHOOK"] = "https://example.org/queue"
        delivered = threading.Event()
        with patch.object(
            hooks, "_post", side_effect=lambda *_: delivered.set()
        ) as post:
            h = hooks.Hooks()
            try:
                h.publish(sample())
                self.assertTrue(delivered.wait(1))
                delivered.clear()
                h.publish(sample())
                self.assertEqual(post.call_count, 1)
                h.channels[0].last -= 5
                h.publish(sample())
                self.assertTrue(delivered.wait(1))
                self.assertEqual(post.call_count, 2)
            finally:
                h.close()

    def test_lease(self):
        e = hooks._event(sample())
        self.assertEqual(e["expires_at"], e["timestamp"] + 8)
        self.assertEqual(hooks._event(sample("unknown"))["action"], "pause")
        self.assertEqual(hooks._event(sample("ready", False))["action"], "pause")

    def test_failure_is_sanitized(self):
        os.environ["GPU_SENTINEL_WEBHOOK"] = "https://example.org/secret"
        with (
            patch.object(hooks, "_post", side_effect=OSError("secret")),
            redirect_stderr(io.StringIO()) as err,
        ):
            h = hooks.Hooks()
            h.publish(sample("unknown", False))
            h.close()
            self.assertNotIn("secret", err.getvalue())
            self.assertIn("failed", err.getvalue())
