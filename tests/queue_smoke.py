"""End-to-end watcher + dashboard test with a fake GPU probe, no driver needed."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

if os.name != "posix":
    sys.exit("This fixture uses a POSIX probe shim")

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    target = root / "test.sentinel.json"
    load = root / "load"
    load.write_text("0")
    fake = root / "nvidia-smi"
    fake.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys
load=Path(__file__).with_name('load').read_text()
if '-i' in sys.argv:
    print(load+',8000,16384,50')
else:
    print('0,Demo,000,'+load+',8000,16384,50,50,10')
""")
    fake.chmod(0o700)
    env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"])

    def spawn(*args):
        return subprocess.Popen(
            [sys.executable, "-m", "gpu_sentinel", *args, "--signal", str(target)],
            env=env,
            stdout=subprocess.PIPE,
            text=True,
        )

    watcher = spawn("watch", "--grace", "0")
    dashboard = spawn("dashboard", "--no-browser")
    try:
        url, key = dashboard.stdout.readline().strip().split("#")
        request = Request(url + "data", headers={"X-Sentinel": key})

        def wait_for(expected):
            end = time.monotonic() + 12
            while time.monotonic() < end:
                with urlopen(request, timeout=3) as res:
                    snapshot = json.load(res)
                if (snapshot.get("queue") or {}).get("state") == expected:
                    assert snapshot["queue"]["allowed"] is (expected == "ready")
                    print(expected)
                    return
                time.sleep(0.2)
            raise AssertionError(expected)

        def launch_once(expected):
            result = subprocess.run(
                [sys.executable, "-m", "gpu_sentinel", "run", "--samples", "1",
                 "--signal", str(target), "--", sys.executable, "-c", "print('launched')"],
                env=env, capture_output=True, text=True, timeout=8,
            )
            assert result.returncode == expected, result.stderr
            assert result.stdout.strip() == ("launched" if expected == 0 else "")

        wait_for("ready")
        launch_once(0)
        load.write_text("97")
        wait_for("busy")
        load.write_text("0")
        wait_for("ready")
        watcher.send_signal(signal.SIGINT)
        watcher.wait(timeout=4)
        wait_for("stopped")
        # The local probe is still idle, but the stopped watcher must veto the job.
        launch_once(2)
    finally:
        for child in (watcher, dashboard):
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=4)
