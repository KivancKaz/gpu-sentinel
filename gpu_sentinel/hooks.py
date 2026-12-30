"""Optional, bounded, latest-state notifications for the watch command."""

import http.client
import json
import math
import os
import re
import sys
import threading
import time
from urllib.parse import urlsplit


def _targets():
    def get(key):
        return os.getenv("GPU_SENTINEL_" + key, "").strip()

    token, chat = get("TELEGRAM_TOKEN"), get("TELEGRAM_CHAT_ID")
    if token or chat:
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not chat:
            raise ValueError("Check Telegram token and chat ID")
        yield "telegram", "https://api.telegram.org/bot" + token + "/sendMessage", chat
    discord = get("DISCORD_WEBHOOK")
    if discord:
        if not re.fullmatch(
            r"https://discord\.com/api/(?:v[0-9]+/)?webhooks/[0-9]+/[\w.-]+",
            discord,
            re.ASCII,
        ):
            raise ValueError("Expected a Discord HTTPS webhook URL")
        yield "discord", discord, ""
    url, key = get("WEBHOOK"), get("WEBHOOK_TOKEN")
    if url or key:
        try:
            parts = urlsplit(url)
            valid = (
                parts.scheme == "https"
                and parts.hostname
                and not parts.fragment
                and parts.username is None
                and parts.port != 0
                and "\\" not in url
                and all(32 < ord(c) < 127 for c in url + key)
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Check HTTPS webhook and optional bearer token")
        yield "webhook", url, key


def _post(url, body, bearer):
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    conn = http.client.HTTPSConnection(parts.hostname, parts.port, timeout=3)
    headers = {"Content-Type": "application/json", "User-Agent": "GPU-Sentinel/1"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    try:
        conn.request("POST", path, json.dumps(body, allow_nan=False).encode(), headers)
        with conn.getresponse() as response:
            if not 200 <= response.status < 300:
                raise OSError("Delivery rejected")
    finally:
        conn.close()


def _event(record):
    # Explicit allowlist keeps process names, error strings and paths local.
    state = record.get("state")
    if state not in ("starting", "unknown", "ready", "busy", "stopped"):
        state = "unknown"
    gpu, stamp = record.get("gpu"), record.get("timestamp")
    if (
        type(gpu) is not int
        or gpu < 0
        or type(stamp) not in (int, float)
        or not math.isfinite(stamp)
    ):
        return None
    allowed = state == "ready" and record.get("allowed") is True
    return dict(
        gpu=gpu,
        state=state,
        action="resume" if allowed else "pause",
        thermal="temperature" in (record.get("reasons") or []),
        timestamp=stamp,
        expires_at=stamp + 8 if allowed else None,
    )


class _Channel:
    def __init__(self, kind, url, credential):
        self.kind = kind
        self.url = url
        self.credential = credential
        self.condition = threading.Condition()
        self.pending = self.previous = None
        self.last = 0.0
        self.closed = False
        self.worker = threading.Thread(
            target=self._run, daemon=True, name="sentinel-" + kind
        )
        self.worker.start()

    def submit(self, event):
        if self.kind != "webhook" and event["state"] == "starting":
            return
        key = event["gpu"], event["state"], event["action"], event["thermal"]
        with self.condition:
            now = time.monotonic()
            renew = (
                self.kind == "webhook"
                and event["action"] == "resume"
                and now - self.last >= 4
            )
            if self.closed or (key == self.previous and not renew):
                return
            self.previous, self.last = key, now
            self.pending = event
            self.condition.notify()

    def _run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.pending is not None)
                if self.pending is None:
                    return
                event, self.pending = self.pending, None
            try:
                expiry = event["expires_at"]
                if expiry is not None and not 0 <= time.time() - event["timestamp"] < 8:
                    continue
                if self.kind == "webhook":
                    _post(self.url, event, self.credential)
                else:
                    text = "GPU Sentinel · GPU {gpu} · {state} · {action}".format(
                        **event
                    )
                    if event["thermal"]:
                        text += " · temperature limit"
                    if self.kind == "telegram":
                        body = {"chat_id": self.credential, "text": text}
                    else:
                        body = {"content": text, "allowed_mentions": {"parse": []}}
                    _post(self.url, body, "")
            except Exception:
                # Never print exceptions that could include a URL or a credential.
                print("GPU Sentinel delivery failed: " + self.kind, file=sys.stderr)

    def stop(self):
        with self.condition:
            self.closed = True
            if self.pending and self.pending["action"] == "resume":
                self.pending = None
            self.condition.notify()


class Hooks:
    """A watcher owns one instance. Only configured destinations start threads."""

    def __init__(self):
        targets = list(_targets())
        self.channels = [_Channel(*target) for target in targets]

    def publish(self, record):
        if self.channels:
            event = _event(record)
            if event is not None:
                for channel in self.channels:
                    channel.submit(event)

    def close(self):
        for channel in self.channels:
            channel.stop()
        deadline = time.monotonic() + 3.5
        for channel in self.channels:
            channel.worker.join(max(0, deadline - time.monotonic()))
