"""On-demand, read-only NVIDIA sensor report. Never launch a workload."""

import math
import re
import time
import xml.etree.ElementTree as ET

from . import hardware as hw


def number(text):
    found = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:C|W|%)?\s*", text or "")
    if found and math.isfinite(value := float(found[1])):
        return value


def parse(raw):
    root = ET.fromstring(raw)
    gpu = root if root.tag == "gpu" else root.find("gpu")
    if gpu is None:
        raise ValueError("No GPU record")

    def first(*paths):
        for path in paths:
            value = number(gpu.findtext(path))
            if value is not None:
                return value

    flags = [
        node.text.strip().lower()
        for node in gpu.iter()
        if node.tag.endswith("_thermal_slowdown") and node.text
    ]
    known = [f for f in flags if f in ("active", "not active", "yes", "no")]
    return dict(
        name=gpu.findtext("product_name"),
        temp=first("temperature/gpu_temp"),
        memory=first("temperature/memory_temp"),
        memory_limit=first("temperature/memory_max_operating_temp"),
        limit=first(
            "temperature/gpu_max_operating_temp", "temperature/gpu_temp_slow_threshold"
        ),
        power=first(
            "gpu_power_readings/instant_power_draw",
            "gpu_power_readings/power_draw",
            "power_readings/power_draw",
        ),
        fan=first("fan_speed"),
        ecc=first(
            "ecc_errors/volatile/uncorrectable/total",
            "ecc_errors/volatile/uncorrected/total",
        ),
        throttle=any(f in ("active", "yes") for f in known) if known else None,
    )


def evaluate(values, threshold=70):
    warnings = []
    temp = values.get("temp")
    if temp is not None and not 0 <= temp <= 150:
        temp = None
    limit = min(threshold, values.get("limit") or threshold)
    if temp is not None and temp >= limit:
        warnings.append("temp")
    if (
        values.get("memory") is not None
        and values.get("memory_limit")
        and values["memory"] >= values["memory_limit"]
    ):
        warnings.append("memory")
    if values.get("throttle"):
        warnings.append("throttle")
    if values.get("ecc"):
        warnings.append("ecc")
    fields = ("temp", "memory", "power", "fan", "throttle", "ecc")
    readings = dict(values, temp=temp)
    available = sum(readings.get(key) is not None for key in fields)
    return dict(
        readings,
        threshold=limit,
        warnings=warnings,
        available=available,
        total_fields=len(fields),
        status="warning" if warnings else "unknown" if temp is None else "ok",
    )


def inspect_gpu(index, threshold, sample=None):
    stamp = time.time()
    values = {}
    if sample and sample["demo"]:
        stamp = sample.get("timestamp", stamp)
        if index == 0:
            values = dict(sample["cards"][0], memory=64, throttle=False, limit=88)
    else:
        try:
            values = parse(hw.query(["nvidia-smi", "-i", str(index), "-q", "-x"]))
        except (ET.ParseError, ValueError, OSError, hw.subprocess.SubprocessError):
            values = next(
                (g for g in hw.optional(hw.cards, []) if g["index"] == index), {}
            )
    return dict(
        evaluate(values, threshold),
        timestamp=stamp,
        gpu=index,
        demo=bool(sample and sample["demo"]),
    )
