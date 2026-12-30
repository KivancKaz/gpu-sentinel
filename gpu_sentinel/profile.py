"""A bounded, order-free VRAM histogram for offline workload replay."""

import time
from collections import Counter

from . import check
from .scheduler import Gate


def profile(policy, samples, interval, grace):
    if not 1 <= samples <= 3600 or not 1 <= interval <= 9:
        raise ValueError("Use 1–3600 samples and a 1–9 second interval")
    gate = Gate(grace)
    counts = Counter()
    unknown = blocked = warming = 0
    for i in range(samples):
        if i:
            time.sleep(interval)
        reading = check(policy)
        state = reading["state"]
        allowed, _ = gate.update(state, time.monotonic())
        if state == "unknown":
            unknown += 1
        elif state == "busy":
            blocked += 1
        elif not allowed:
            warming += 1
        else:
            # Round down to avoid overstating available memory.
            counts[reading["free_mib"] // 256 * 256] += 1
    return dict(
        schema="queueglide.v1", samples=samples, unknown=unknown,
        blocked=blocked, warming=warming, bins=sorted(counts.items())
    )
