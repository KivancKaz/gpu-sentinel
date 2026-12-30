# Contributing to GPU Sentinel

Start with a reproducible case. New sensor parsers should include fixtures for a valid reading, zero, an unavailable field and malformed input. Use synthetic data and fake receivers. Keep real hardware identifiers, private URLs and API keys out of fixtures and issues.

Run these commands from the project root using Python 3.10 or newer.

    python -m unittest
    python tests/queue_smoke.py
    python tests/browser_smoke.py

The queue smoke test uses a POSIX shim. Browser tests require Playwright and Chromium. Set CHROMIUM to a local browser executable if needed. Live dashboard tests read local sensor information, while demo mode uses synthetic values.

To test redistribution, build a Python zipapp and wheel.

    python tools/portable.py GPU-Sentinel.pyz
    python -m pip wheel --no-deps -w dist .
    python tests/portable_smoke.py dist/gpu_sentinel_local-0.5.1-py3-none-any.whl GPU-Sentinel.pyz

Include the operating system family, version, steps to reproduce and expected behavior. You may add reviewed doctor output. Do not post unredacted sensor dumps, dashboard links or webhook settings.
