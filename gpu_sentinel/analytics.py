"""Session-only GPU state durations and a conservative VRAM retention hint."""

import math
from dataclasses import dataclass, field
from datetime import datetime

from . import Policy


def _classify(card, blocked, policy):
    if not card or not isinstance(blocked, list):
        return "unknown"
    values = [card.get(k) for k in ("load", "free", "total", "temp")]
    if any(type(n) not in (float, int) or not math.isfinite(n) for n in values):
        return "unknown"
    load, free, total, temp = values
    if not (0 <= load <= 100 and 0 <= free <= total and total > 0 and 0 <= temp <= 150):
        return "unknown"
    if blocked:
        return "blocked"
    if load > policy.max_load or free < policy.min_free or temp >= policy.max_temp:
        return "busy"
    return "idle"


@dataclass
class _Track:
    seconds: dict[str, float] = field(
        default_factory=lambda: dict(idle=0.0, busy=0.0, blocked=0.0, unknown=0.0)
    )
    state: str = "unknown"
    last_high: float | None = None
    low_since: float | None = None

    def retention(self, card, now, gap):
        if gap or self.state == "unknown":
            self.last_high = None
            self.low_since = None
        if self.state == "unknown":
            return False
        if card["load"] >= 50:
            self.last_high = now
            self.low_since = None
        elif card["free"] > card["total"] * 0.2:
            self.last_high = None
            self.low_since = None
        elif card["load"] > 10:
            self.low_since = None
        elif (
            self.last_high is not None
            and now - self.last_high <= 120
            and self.low_since is None
        ):
            self.low_since = now
        return self.low_since is not None and now - self.low_since >= 60


class Analytics:
    """Feed once per monitor sample. Never count synthetic chart history."""

    def __init__(self, policy: Policy = Policy()):
        self.policy = policy
        self._tracks: dict[int, _Track] = {}
        self._last: float | None = None
        self._date = None

    def update(self, sample: dict) -> dict:
        now = sample["timestamp"]
        local = datetime.fromtimestamp(now)
        day = local.date()
        cards = {card["index"]: card for card in sample["cards"]}
        if self._last is not None and now < self._last:
            # Don't double-count a wall-clock interval on a backward clock step.
            for track in self._tracks.values():
                track.state = "unknown"
                track.low_since = None
                track.last_high = None
            return self._snapshot()
        delta = now - self._last if self._last is not None else 0
        gap = delta > 10
        if day != self._date:
            start = local.replace(hour=0, minute=0, second=0, microsecond=0, fold=0)
            delta = min(delta, max(0, now - start.timestamp()))
            self._tracks = {
                i: _Track(state=self._tracks[i].state)
                for i in cards
                if i in self._tracks
            }
            self._date = day
        for i, track in self._tracks.items():
            track.seconds["unknown" if gap else track.state] += delta
        for i in cards:
            if i not in self._tracks:
                self._tracks[i] = _Track()
        flags = {}
        for i, track in self._tracks.items():
            card = cards.get(i)
            track.state = _classify(card, sample.get("blocked"), self.policy)
            flags[i] = track.retention(card, now, gap)
        self._last = now
        return self._snapshot(flags)

    def _snapshot(self, flags=None):
        return {
            str(i): dict(
                date=self._date.isoformat(),
                state=track.state,
                retention=bool(flags and flags.get(i)),
                **{k: round(v, 1) for k, v in track.seconds.items()},
            )
            for i, track in self._tracks.items()
        }
