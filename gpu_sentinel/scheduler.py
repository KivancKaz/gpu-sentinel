"""Explicit JSON settings and an opt-in, expiring signal for local queues."""
import json
import os
import tempfile
import time
from pathlib import Path
from . import DEFAULT_BLOCK, Policy, check, normalize

SCHEMA = 'gpu-sentinel/1'


def settings(path=None):
    raw = json.loads(Path(path).read_text(encoding='utf-8-sig')) if path else {}
    if not isinstance(raw, dict) or set(raw) - {'gpu','max_load','min_free','max_temp',
                                                'block','allow','grace_seconds'}:
        raise ValueError('Invalid settings keys')
    grace = raw.pop('grace_seconds', 180)
    if type(grace) is not int or not 0 <= grace <= 86400:
        raise ValueError('Invalid grace_seconds')
    def names(key):
        items = raw.pop(key, [])
        if not isinstance(items, list) or not all(isinstance(v, str) and v.strip() for v in items):
            raise ValueError('Expected a list of executable names')
        return {normalize(v) for v in items}
    block, allow = names('block'), names('allow')
    if block & allow:
        raise ValueError('Conflicting process rules')
    return Policy(block=tuple(sorted((set(DEFAULT_BLOCK) | block) - allow)), **raw), grace


class Gate:
    def __init__(self, grace):
        self.grace = grace
        self.since = self.previous = None

    def update(self, state, now):
        if state != 'ready':
            self.since = self.previous = None
            return False, self.grace
        if self.previous is None or not 0 <= now-self.previous <= 10:
            self.since = now
        self.previous = now
        left = max(0, self.grace-(now-self.since))
        return left == 0, left


def write_signal(path, data):
    target = Path(path)
    with tempfile.NamedTemporaryFile(mode='w', dir=target.parent, delete=False) as out:
        temp = Path(out.name)
        json.dump(data, out)
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def permitted(path, gpu=0):
    try:
        signal = json.loads(Path(path).read_text())
        return (signal['schema'] == SCHEMA and signal['gpu'] == gpu and signal['allowed'] is True
                and signal['state'] == 'ready' and 0 <= time.time()-signal['timestamp'] < 8)
    except (OSError, ValueError, TypeError, KeyError):
        return False


def watch(policy, grace, path):
    path = Path(path)
    if path.is_symlink() or not path.name.endswith('.sentinel.json'):
        raise ValueError('Use a dedicated *.sentinel.json path')
    if path.exists():
        old = json.loads(path.read_text())
        if not isinstance(old, dict) or old.get('schema') != SCHEMA:
            raise ValueError('Refusing to replace an unrelated file')
        if old.get('state') != 'stopped' and time.time()-old.get('timestamp', 0) < 15:
            raise ValueError('Signal in use')
    gate = Gate(grace)
    previous = None
    def publish(state, allowed=False, remaining=grace, **extra):
        nonlocal previous
        record = dict(extra, schema=SCHEMA, gpu=policy.gpu, state=state, allowed=allowed,
                      remaining_s=round(remaining, 1), timestamp=time.time())
        write_signal(path, record)
        if (state, allowed) != previous:
            print(json.dumps(record), flush=True)
            previous = state, allowed
    publish('starting')
    try:
        while True:
            start = time.monotonic()
            result = check(policy)
            now = time.monotonic()
            if now-start >= 5:
                result = dict(state='unknown', reasons=['slow_probe'])
            allowed, remaining = gate.update(result['state'], now)
            publish(allowed=allowed, remaining=remaining, **result)
            time.sleep(2)
    finally:
        publish('stopped')
