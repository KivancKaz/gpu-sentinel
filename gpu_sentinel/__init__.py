"""Read-only GPU checks and cooperative batch scheduling."""

import csv
import io
import math
import os
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime

__version__ = "0.10.0"

DEFAULT_BLOCK = (
    "cs2",
    "gta5",
    "gta5_enhanced",
    "valorant-win64-shipping",
    "fortniteclient-win64-shipping",
    "blender",
    "ffmpeg",
    "comfyui",
)


@dataclass(frozen=True)
class QuietHours:
    start: str
    end: str
    max_watts: int
    max_fan: int

    def __post_init__(self):
        for text in (self.start, self.end):
            if (
                not isinstance(text, str)
                or datetime.strptime(text, "%H:%M").strftime("%H:%M") != text
            ):
                raise ValueError("Use HH:MM for quiet hours")
        if (
            self.start == self.end
            or type(self.max_watts) is not int
            or type(self.max_fan) is not int
            or not (0 < self.max_watts <= 5000 and 0 <= self.max_fan <= 100)
        ):
            raise ValueError("Invalid quiet hours")

    def active(self, when=None):
        clock = (when or datetime.now()).strftime("%H:%M")
        if self.start < self.end:
            return self.start <= clock < self.end
        return clock >= self.start or clock < self.end


@dataclass(frozen=True)
class Policy:
    gpu: int = 0
    max_load: int = 15
    min_free: int = 4096
    max_temp: int = 70
    block: tuple = DEFAULT_BLOCK
    quiet: QuietHours | None = None

    def __post_init__(self):
        if any(
            type(n) is not int
            for n in (self.gpu, self.max_load, self.min_free, self.max_temp)
        ):
            raise ValueError("Expected integer thresholds")
        if not (
            self.gpu >= 0
            and 0 <= self.max_load <= 100
            and self.min_free >= 0
            and 0 < self.max_temp <= 100
        ):
            raise ValueError("Invalid GPU index or threshold")


def capture(args):
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=5,
        creationflags=0x08000000 if os.name == "nt" else 0,
        check=True,
    ).stdout


def normalize(name):
    return name.strip().casefold().removesuffix(".exe")


def processes(windows):
    if windows:
        rows = csv.reader(
            io.StringIO(capture(["tasklist", "/FO", "CSV", "/NH"])), strict=True
        )
        names = []
        for row in rows:
            if not row:
                continue
            if len(row) < 2 or not row[1].isdigit():
                raise ValueError("Invalid tasklist result")
            names.append(row[0])
    else:
        names = capture(["ps", "-e", "-o", "comm="]).splitlines()
    if not any(n.strip() for n in names):
        raise ValueError("Process list unavailable")
    return {normalize(os.path.basename(name)) for name in names}


def check(policy=Policy()):
    """Return an instantaneous decision. An unknown state always blocks work."""
    try:
        quiet = policy.quiet if policy.quiet and policy.quiet.active() else None
        extra = ",power.draw,fan.speed" if quiet else ""
        raw = capture(
            [
                "nvidia-smi",
                "-i",
                str(policy.gpu),
                "--query-gpu=utilization.gpu,memory.free,memory.total,temperature.gpu"
                + extra,
                "--format=csv,noheader,nounits",
            ]
        )
        fields = raw.strip().split(",")
        if len(fields) != (6 if quiet else 4):
            raise ValueError("Invalid GPU fields")
        load, free, total, temp = map(int, fields[:4])
        if not (
            0 <= load <= 100 and 0 <= free <= total and total > 0 and 0 <= temp <= 150
        ):
            raise ValueError("Invalid GPU telemetry")
        running = processes(os.name == "nt")
        reasons = []
        if load > policy.max_load:
            reasons.append("gpu_load")
        if free < policy.min_free:
            reasons.append("free_vram")
        if temp >= policy.max_temp:
            reasons.append("temperature")
        metrics = {}
        if quiet:
            watts, fan = map(float, fields[4:])
            if not (math.isfinite(watts) and watts >= 0 and 0 <= fan <= 100):
                raise ValueError("Invalid quiet hours data")
            metrics.update(watts=watts, fan_pct=fan)
            if watts > quiet.max_watts:
                reasons.append("quiet_power")
            if fan > quiet.max_fan:
                reasons.append("quiet_fan")
        for name in policy.block:
            key = normalize(name)
            if key in running or (os.name != "nt" and key[:15] in running):
                reasons.append("process:" + key)
        return dict(
            state="busy" if reasons else "ready",
            gpu=policy.gpu,
            load_pct=load,
            free_mib=free,
            total_mib=total,
            temp_c=temp,
            reasons=reasons,
            **metrics,
        )
    except (OSError, subprocess.SubprocessError, ValueError, csv.Error) as error:
        return dict(state="unknown", gpu=policy.gpu, reasons=[str(error)])


def check_admission(policy=Policy(), signal_path=None):
    """A watcher can veto local admission, never override local checks."""
    result = check(policy)
    if signal_path is None or result["state"] == "unknown":
        return result
    from .scheduler import read_signal

    record = read_signal(signal_path)
    if record is None:
        return dict(result, state="unknown", reasons=result["reasons"] + ["signal_unavailable"])
    if record["gpu"] != policy.gpu:
        return dict(result, state="unknown", reasons=result["reasons"] + ["signal_wrong_gpu"])
    state = record["state"]
    if state in ("unknown", "stopped"):
        return dict(result, state="unknown", reasons=result["reasons"] + ["signal_" + state])
    if not record["allowed"]:
        reason = "signal_wait" if state == "ready" else "signal_" + state
        return dict(result, state="busy", reasons=result["reasons"] + [reason],
                    remaining_s=record["remaining_s"])
    return result


def wait_ready(
    policy=Policy(), *, samples=3, interval=5, timeout=600, report=None, grace=0,
    signal_path=None
):
    """Require consecutive good readings. Return False on deadline or error."""
    if (
        type(samples) is not int
        or samples < 1
        or not all(math.isfinite(x) and x > 0 for x in (interval, timeout))
    ):
        raise ValueError("Expected positive samples, interval and timeout")
    if not math.isfinite(grace) or grace < 0:
        raise ValueError("Invalid grace")
    since = previous = None
    deadline = time.monotonic() + timeout
    streak = 0
    while time.monotonic() < deadline:
        result = check_admission(policy, signal_path)
        if report:
            report(result)
        if result["state"] == "unknown" or time.monotonic() >= deadline:
            return False
        streak = streak + 1 if result["state"] == "ready" else 0
        now = time.monotonic()
        if not streak:
            since = None
        elif since is None or now - previous > interval + 5:
            since = now
            streak = 1
        previous = now
        if since is not None and now - since >= grace and streak >= samples:
            if signal_path is not None:
                from .scheduler import permitted
                if not permitted(signal_path, policy.gpu):
                    if report:
                        report(dict(state="unknown", gpu=policy.gpu, reasons=["signal_changed"]))
                    return False
            return True
        time.sleep(max(0, min(interval, deadline - time.monotonic())))
    return False
