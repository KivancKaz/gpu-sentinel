"""Explicit JSON settings and an opt-in, expiring signal for local queues."""

import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import DEFAULT_BLOCK, Policy, QuietHours, check, normalize

SCHEMA = "gpu-sentinel/1"


def settings(path=None):
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else {}
    if not isinstance(raw, dict) or set(raw) - {
        "gpu",
        "max_load",
        "min_free",
        "max_temp",
        "block",
        "allow",
        "grace_seconds",
        "quiet_hours",
    }:
        raise ValueError("Invalid settings keys")
    if "quiet_hours" in raw:
        night = raw.pop("quiet_hours")
        if not isinstance(night, dict) or set(night) != {
            "start",
            "end",
            "max_watts",
            "max_fan",
        }:
            raise ValueError("Invalid quiet_hours fields")
        raw["quiet"] = QuietHours(**night)
    grace = raw.pop("grace_seconds", 180)
    if type(grace) is not int or not 0 <= grace <= 86400:
        raise ValueError("Invalid grace_seconds")

    def names(key):
        items = raw.pop(key, [])
        if not isinstance(items, list) or not all(
            isinstance(v, str) and v.strip() for v in items
        ):
            raise ValueError("Expected a list of executable names")
        return {normalize(v) for v in items}

    block, allow = names("block"), names("allow")
    if block & allow:
        raise ValueError("Conflicting process rules")
    return Policy(
        block=tuple(sorted((set(DEFAULT_BLOCK) | block) - allow)), **raw
    ), grace


class Gate:
    def __init__(self, grace):
        self.grace = grace
        self.since = self.previous = None

    def update(self, state, now):
        if state != "ready":
            self.since = self.previous = None
            return False, self.grace
        if self.previous is None or not 0 <= now - self.previous <= 10:
            self.since = now
        self.previous = now
        left = max(0, self.grace - (now - self.since))
        return left == 0, left


def write_signal(path, data):
    target = Path(path)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=target.parent, delete=False
    ) as out:
        temp = Path(out.name)
        json.dump(data, out)
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def read_signal(path):
    """Return only validated fields that may be displayed by the local panel."""
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8"))
        gpu = record["gpu"]
        stamp = record["timestamp"]
        state = record["state"]
        remaining = record.get("remaining_s", 0)
        if not (
            record["schema"] == SCHEMA
            and type(gpu) is int
            and gpu >= 0
            and type(stamp) in (int, float)
            and 0 <= time.time() - stamp < 8
            and type(remaining) in (int, float)
            and 0 <= remaining <= 86400
            and state in ("starting", "stopped", "ready", "busy", "unknown")
        ):
            return None
        return dict(
            gpu=gpu,
            timestamp=stamp,
            state=state,
            remaining_s=remaining,
            allowed=record["allowed"] is True and state == "ready" and remaining == 0,
        )
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        return None


def permitted(path, gpu=0):
    record = read_signal(path)
    return bool(record and record["gpu"] == gpu and record["allowed"])


@contextmanager
def exclusive_writer(target):
    """Hold the same OS lock across atomic replacements of the signal file."""
    lock = Path(str(target) + ".lock")
    if lock.is_symlink():
        raise ValueError("Invalid signal lock")
    with lock.open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("Cannot obtain exclusive signal lock") from exc
        # Closing the file descriptor releases the lock even on abrupt exit.
        yield


def watch(policy, grace, path, *, enable_hooks=False):
    path = Path(path)
    if path.is_symlink() or not path.name.endswith(".sentinel.json"):
        raise ValueError("Use a dedicated *.sentinel.json path")
    with exclusive_writer(path):
        _watch_locked(policy, grace, path, enable_hooks)


def _watch_locked(policy, grace, path, enable_hooks):
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(old, dict) or old.get("schema") != SCHEMA:
            raise ValueError("Refusing to replace an unrelated file")
        stamp = old.get("timestamp")
        if type(stamp) not in (float, int):
            raise ValueError("Invalid signal timestamp")
        if old.get("state") != "stopped" and time.time() - stamp < 15:
            raise ValueError("Signal in use")
    hooks = None
    if enable_hooks:
        from .hooks import Hooks

        hooks = Hooks()
    gate = Gate(grace)
    previous = None

    def publish(state, allowed=False, remaining=grace, **extra):
        nonlocal previous
        record = dict(
            extra,
            schema=SCHEMA,
            gpu=policy.gpu,
            state=state,
            allowed=allowed,
            remaining_s=round(remaining, 1),
            timestamp=time.time(),
        )
        write_signal(path, record)
        if hooks:
            hooks.publish(record)
        if (state, allowed) != previous:
            print(json.dumps(record), flush=True)
            previous = state, allowed

    try:
        publish("starting")
        while True:
            start = time.monotonic()
            result = check(policy)
            now = time.monotonic()
            if now - start >= 5:
                result = dict(state="unknown", reasons=["slow_probe"])
            allowed, remaining = gate.update(result["state"], now)
            publish(allowed=allowed, remaining=remaining, **result)
            time.sleep(2)
    finally:
        try:
            publish("stopped")
        finally:
            if hooks:
                hooks.close()
