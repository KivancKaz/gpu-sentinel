"""Replay a recorded availability histogram without probing hardware."""
import argparse
import json
from pathlib import Path


def budget(profile, target, reserve=0, workloads=()):
    if not isinstance(profile, dict) or profile.get("schema") != "gpulook.v1":
        raise ValueError("Expected a GPULook v1 profile")
    if type(target) is not int or not 1 <= target <= 100:
        raise ValueError("Target must be an integer from 1 to 100")
    if type(reserve) is not int or reserve < 0:
        raise ValueError("Reserve must be a nonnegative integer")
    samples = profile.get("samples")
    unavailable = [profile.get(k) for k in ("blocked", "warming", "unknown")]
    if type(samples) is not int or not 1 <= samples <= 3600 or any(
            type(v) is not int or v < 0 for v in unavailable):
        raise ValueError("Invalid sample counts")
    bins = profile.get("bins")
    if not isinstance(bins, list):
        raise ValueError("Missing histogram")
    previous, ready = -1, 0
    for pair in bins:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Invalid histogram row")
        memory, count = pair
        if (type(memory) is not int or memory <= previous or memory > 10_000_000 or memory % 256
                or type(count) is not int or count <= 0):
            raise ValueError("Expected increasing 256 MiB buckets and positive counts")
        ready += count
        previous = memory
    if ready + sum(unavailable) != samples:
        raise ValueError("Histogram does not balance")
    needed = (samples * target + 99) // 100
    covered = 0
    maximum = None
    for memory, count in reversed(bins):
        if memory <= reserve:
            break
        covered += count
        if covered >= needed:
            maximum = memory - reserve
            break
    result = dict(samples=samples, target_percent=target, required=needed, ready=ready,
                reserve_mib=reserve, max_workload_mib=maximum, covered=covered,
                shortfall=max(0, needed-covered))
    if workloads:
        if len(workloads) > 64 or any(type(x) is not int or not 1 <= x <= 10_000_000 for x in workloads):
            raise ValueError("Use up to 64 positive workloads of at most 10000000 MiB")
        result["workloads"] = []
        for mib in dict.fromkeys(workloads):
            fits = sum(count for memory, count in bins if memory >= mib + reserve)
            result["workloads"].append(dict(mib=mib, fits=fits, meets_target=fits >= needed,
                                             insufficient=ready-fits, unavailable=samples-ready,
                                             shortfall=max(0, needed-fits)))
    return result


def main(argv):
    p = argparse.ArgumentParser(prog="gpulook budget", description=__doc__)
    p.add_argument("profile", type=Path)
    p.add_argument("--target", type=int, default=80)
    p.add_argument("--reserve", type=int, default=512)
    p.add_argument("--workload", action="append", type=int, default=[], metavar="MIB",
                   help="Check a specific memory requirement (repeatable)")
    args = p.parse_args(argv)
    try:
        with args.profile.open("rb") as stream:
            raw = stream.read(131073)
        if len(raw) > 131072:
            raise ValueError("Profile exceeds 128 KiB")
        result = budget(json.loads(raw.decode("utf-8-sig")), args.target, args.reserve, args.workload)
    except (ValueError, OSError, RecursionError) as exc:
        p.error(str(exc))
    print(json.dumps(result))
    return int(result["max_workload_mib"] is None or
               any(not item["meets_target"] for item in result.get("workloads", [])))
