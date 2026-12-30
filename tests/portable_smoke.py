"""Run from project root after building the wheel and zipapp."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

wheel, archive = [Path(value).resolve() for value in sys.argv[1:]]
with TemporaryDirectory() as root:
    dest = Path(root) / "Çağrı Işık" / "GPU Sentinel"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-index",
            "--no-deps",
            "--target",
            str(dest),
            str(wheel),
        ],
        check=True,
    )
    settings = Path(root) / "ayar Şubat.json"
    settings.write_text(
        json.dumps({"block": ["örnek.exe"]}, ensure_ascii=False), encoding="utf-8-sig"
    )
    env = dict(os.environ, PYTHONPATH=str(dest))
    test = """from gpu_sentinel.scheduler import settings
from gpu_sentinel.tray_ui import translations
import sys
assert len(translations()) == 50
assert 'örnek' in settings(sys.argv[1])[0].block"""
    subprocess.run(
        [sys.executable, "-c", test, str(settings)], env=env, cwd=root, check=True
    )
    for args in [["-m", "gpu_sentinel"], [str(archive)]]:
        runtime = env if len(args) == 2 else dict(os.environ, PYTHONPATH="")
        version = subprocess.check_output(
            [sys.executable, *args, "--version"], env=runtime, cwd=root, text=True
        )
        assert version.strip() == "GPU Sentinel " + wheel.name.split("-")[1]
        test_signal = Path(root) / "blocked.sentinel.json"
        import time
        test_signal.write_text(json.dumps(dict(schema="gpu-sentinel/1", gpu=0,
            timestamp=time.time(), state="stopped", allowed=False)), encoding="utf-8")
        if os.name == "posix":
            # Supply a healthy fake GPU so the signal alone must prevent launch.
            probe = Path(root) / "nvidia-smi"
            probe.write_text("#!/bin/sh\necho '0,8192,16384,40'\n")
            probe.chmod(0o700)
            check = subprocess.run(
                [sys.executable, *args, "run", "--signal", str(test_signal),
                 "--samples", "1", "--", sys.executable, "-c", "print('unexpected')"],
                cwd=root, env=dict(runtime, PATH=root + os.pathsep + runtime["PATH"]),
                capture_output=True, text=True, timeout=10,
            )
            assert check.returncode == 2 and not check.stdout, check
            assert "signal_stopped" in json.loads(check.stderr)["reasons"], check
        proc = subprocess.Popen(
            [sys.executable, *args, "dashboard", "--demo", "--no-browser"],
            cwd=root,
            env=runtime,
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            address = proc.stdout.readline().strip().split("#")[0]
            with urlopen(address, timeout=5) as response:
                html = response.read().decode("utf-8")
                assert "__LOCALES__" not in html and "GPU Sentinel" in html
                assert "function chart()" in html
        finally:
            proc.terminate()
            proc.wait(timeout=5)
    env.update(
        PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", LC_ALL="C", PYTHONPATH=str(archive)
    )
    subprocess.run(
        [
            sys.executable,
            "-c",
            "from gpu_sentinel.tray_ui import translations;assert len(translations())==50",
        ],
        cwd=root,
        env=env,
        check=True,
    )
    print("PASS wheel, Unicode path, UTF-8 BOM, zipapp and ASCII locale")
