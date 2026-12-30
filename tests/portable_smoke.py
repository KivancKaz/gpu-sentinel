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
        proc = subprocess.Popen(
            [sys.executable, *args, "dashboard", "--demo", "--no-browser"],
            cwd=root,
            env=env if len(args) == 2 else dict(os.environ, PYTHONPATH=""),
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            address = proc.stdout.readline().strip().split("#")[0]
            with urlopen(address, timeout=5) as response:
                html = response.read().decode("utf-8")
                assert "__LOCALES__" not in html and "GPU Sentinel" in html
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
