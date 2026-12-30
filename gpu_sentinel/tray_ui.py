"""Local, optional Qt status indicator. This process never signals or starts jobs."""

from __future__ import annotations

import argparse
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from importlib.resources import files
from pathlib import Path

from . import Policy, check
from .dashboard import demo
from .scheduler import Gate, settings


def translations() -> dict[str, list[str]]:
    lines = files("gpu_sentinel").joinpath("languages.txt").read_text(encoding="utf-8")
    return {row[0]: row for row in (line.split("|") for line in lines.splitlines())}


def simulated(policy: Policy, index: int) -> dict:
    card = demo(index)["cards"][0]
    busy = (
        card["load"] > policy.max_load
        or card["free"] < policy.min_free
        or card["temp"] >= policy.max_temp
    )
    return dict(
        state="busy" if busy else "ready",
        load_pct=card["load"],
        temp_c=card["temp"],
        free_mib=card["free"],
    )


def describe(
    result: dict, gate: Gate, now: float, words: list[str]
) -> tuple[str, str, str]:
    """Gate owns this preview's timer, independent of any queue or dashboard."""
    state = result.get("state", "unknown")
    allowed, left = gate.update(state, now)
    if state not in ("busy", "ready"):
        return "#a6afb9", words[8], "—"
    detail = (
        f"GPU {result['load_pct']}%    {result['temp_c']} °C    "
        f"VRAM ↓ {result['free_mib']} MiB"
    )
    if state == "busy":
        return "#ff836d", words[15], detail
    if not allowed:
        return "#ffca7f", f"{words[15]} · {math.ceil(left)} s", detail
    return "#c2f875", words[14], detail


def run(
    policy: Policy, grace: int, words: list[str], simulate: bool, hidden: bool
) -> int:
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
    from PySide6.QtWidgets import (
        QApplication,
        QLabel,
        QMenu,
        QSystemTrayIcon,
        QVBoxLayout,
        QWidget,
    )

    # Qt aborts the process if the desktop plugin cannot load its dependencies.
    if sys.platform.startswith("linux") and QApplication.instance() is None:
        from ctypes import CDLL

        from PySide6.QtCore import QLibraryInfo

        platform = os.environ.get("QT_QPA_PLATFORM", "").split(":")[0]
        if (
            not platform
            and os.environ.get("DISPLAY")
            and not os.environ.get("WAYLAND_DISPLAY")
        ):
            platform = "xcb"
        if platform in ("xcb", "wayland"):
            plugins = QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)
            CDLL(str(Path(plugins) / "platforms" / f"libq{platform}.so"))
    app = QApplication.instance() or QApplication(["GPU Sentinel"])
    app.setApplicationName("GPU Sentinel")
    if words[0] in ("ar", "he", "fa", "ur"):
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    supported = QSystemTrayIcon.isSystemTrayAvailable()
    app.setQuitOnLastWindowClosed(not supported)
    title = "GPU Sentinel · DEMO" if simulate else f"GPU Sentinel · GPU {policy.gpu}"
    panel = QWidget()
    panel.setWindowTitle(title)
    panel.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    panel.setStyleSheet("background:#171c21;color:#c5cfd9;font-size:14px")
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(18, 14, 18, 14)
    layout.setSpacing(8)
    layout.addWidget(QLabel(f"{title}  /  {words[16]}"))
    status, metrics = QLabel(), QLabel()
    metrics.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    layout.addWidget(status)
    layout.addWidget(metrics)
    layout.addWidget(QLabel(f"VRAM ↓  ·  {words[13]}"))
    panel.setMinimumWidth(305)
    tray = QSystemTrayIcon(panel)

    def show_panel():
        panel.showNormal()
        panel.raise_()
        panel.activateWindow()

    menu = QMenu()
    menu.addAction(title).triggered.connect(show_panel)
    menu.addSeparator()
    menu.addAction("×  GPU Sentinel").triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: (
            show_panel() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
        )
    )
    gate = Gate(grace)
    icons = {}

    def display(result, now):
        color, label, detail = describe(result, gate, now, words)
        if color not in icons:
            pixmap = QPixmap(32, 32)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#14171b"))
            painter.drawEllipse(0, 0, 32, 32)
            painter.setBrush(QColor(color))
            painter.drawEllipse(4, 4, 24, 24)
            painter.end()
            icons[color] = QIcon(pixmap)
        status.setStyleSheet(f"font-size:21px;font-weight:600;color:{color}")
        status.setText(label)
        metrics.setText(detail)
        panel.setWindowIcon(icons[color])
        tray.setIcon(icons[color])
        tray.setToolTip(f"{title} · {words[16]}\n{label}\n{detail}")

    display({}, time.monotonic())
    if supported:
        tray.show()
    if not (hidden and supported):
        panel.show()

    pool = ThreadPoolExecutor(max_workers=1)
    pending, started, index = None, -math.inf, 0

    def poll():
        nonlocal pending, started, index
        now = time.monotonic()
        if pending is not None:
            if pending.done():
                try:
                    result = pending.result()
                except Exception as error:
                    print(f"Probe failed: {type(error).__name__}", file=sys.stderr)
                    result = {}
                display(result if now - started < 5 else {}, now)
                pending = None
            elif now - started >= 5:
                display({}, now)
        if pending is None and now - started >= 2:
            started = now
            pending = (
                pool.submit(simulated, policy, index)
                if simulate
                else pool.submit(check, policy)
            )
            index += 1

    timer = QTimer(panel)
    timer.timeout.connect(poll)
    timer.start(200)
    poll()
    try:
        return app.exec()
    finally:
        timer.stop()
        tray.hide()
        panel.close()
        pool.shutdown(wait=False, cancel_futures=True)


def main(argv=None) -> int:
    languages = translations()
    parser = argparse.ArgumentParser(prog="gpu-sentinel tray")
    parser.add_argument("--config")
    parser.add_argument("--lang", default="tr", choices=languages)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument(
        "--hidden", action="store_true", help="Start in the system tray if available"
    )
    args = parser.parse_args(argv)
    if sys.platform.startswith("linux") and not any(
        os.environ.get(k) for k in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM")
    ):
        parser.error("A desktop session is required for the tray.")
    try:
        policy, grace = settings(args.config)
        return run(policy, grace, languages[args.lang], args.demo, args.hidden)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    except ImportError as error:
        parser.error(
            f'Install the optional tray extra with python -m pip install ".[tray]". {error}'
        )


if __name__ == "__main__":
    sys.exit(main())
