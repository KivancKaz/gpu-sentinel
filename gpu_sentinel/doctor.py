"""Offline installation checks. Emit only predefined fields and error codes."""
import argparse
import csv
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from . import __version__, hardware, health, processes
from .scheduler import settings


def diagnose(gpu=None, config=None, directory="."):
    errors = []
    report = {
        "version": __version__,
        "os": platform.system() if platform.system() in {"Windows", "Linux"} else "other",
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "driver": None,
        "gpu_index": gpu,
        "xml_sensors": None,
        "errors": errors,
    }
    try:
        policy, _ = settings(config)
        if gpu is None:
            gpu = policy.gpu
    except (OSError, ValueError, TypeError, OverflowError):
        errors.append("CONFIG_INVALID")
    if gpu is None:
        gpu = 0
    report["gpu_index"] = gpu
    try:
        with tempfile.TemporaryDirectory(dir=directory) as temp:
            probe = Path(temp) / "probe"
            probe.write_text("{}", encoding="utf-8")
            probe.replace(probe.with_suffix(".json"))
    except OSError:
        errors.append("SIGNAL_DIR_UNWRITABLE")
    try:
        processes(os.name == "nt")
    except (OSError, ValueError, subprocess.SubprocessError, csv.Error):
        errors.append("PROCESS_LIST_UNAVAILABLE")
    if not shutil.which("nvidia-smi"):
        errors.append("NVIDIA_SMI_MISSING")
    else:
        try:
            raw = hardware.query(["nvidia-smi", "-i", str(gpu), "-q", "-x"])
            readings = health.evaluate(health.parse(raw))
            driver = ET.fromstring(raw).findtext("driver_version", "").strip()
            if re.fullmatch(r"[0-9]{2,4}\.[0-9]{1,4}(?:\.[0-9]{1,4})?", driver):
                report["driver"] = driver
            report["xml_sensors"] = readings["available"]
            if readings["temp"] is None:
                errors.append("TEMP_UNAVAILABLE")
        except (ET.ParseError, OSError, ValueError, subprocess.SubprocessError):
            errors.append("GPU_XML_UNAVAILABLE")
        try:
            row = hardware.query(["nvidia-smi", "-i", str(gpu),
                "--query-gpu=utilization.gpu,memory.free,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits"])
            load, free, total, temp = map(int, row.strip().split(","))
            if not (0 <= load <= 100 and 0 <= free <= total and total > 0 and 0 <= temp <= 150):
                raise ValueError()
        except (OSError, ValueError, subprocess.SubprocessError):
            errors.append("GPU_CSV_UNAVAILABLE")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gpu-sentinel doctor")
    parser.add_argument("--gpu", type=int)
    parser.add_argument("--config")
    parser.add_argument("--directory", default=".", help="Directory for the signal write test")
    args = parser.parse_args(argv)
    if args.gpu is not None and args.gpu < 0:
        parser.error("GPU index must be nonnegative")
    report = diagnose(args.gpu, args.config, args.directory)
    print(json.dumps(report, indent=2))
    return 1 if report["errors"] else 0
