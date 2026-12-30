"""Build a Python 3.10+ zipapp, including only tracked runtime assets."""

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipapp import create_archive

root = Path(__file__).resolve().parents[1]
with TemporaryDirectory() as stage:
    folder = Path(stage) / "gpu_sentinel"
    folder.mkdir()
    for name in ["*.py", "panel.html", "languages.txt", "history.js"]:
        for source in (root / "gpu_sentinel").glob(name):
            shutil.copy2(source, folder / source.name)
    shutil.copy2(root / "LICENSE", Path(stage) / "LICENSE")
    (Path(stage) / "__main__.py").write_text(
        "import sys\nfrom gpu_sentinel.__main__ import main\n"
        'sys.exit(main(sys.argv[1:] or ["dashboard"]))\n',
        encoding="utf-8",
    )
    create_archive(
        stage, target=sys.argv[1], interpreter="/usr/bin/env python3", compressed=True
    )
