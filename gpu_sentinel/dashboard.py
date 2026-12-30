"""Read-only personal dashboard served on a random loopback port."""

import argparse
import json
import math
import os
import re
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

from . import DEFAULT_BLOCK, processes
from . import hardware as hw
from .health import inspect_gpu


def demo(i):
    load = round(40 + 26 * math.sin(i / 4) + 12 * math.cos(i / 1.6))
    return dict(
        cpu=round(25 + 10 * math.sin(i / 2)),
        ram=[32, 18 + math.cos(i / 4)],
        cards=[
            dict(
                name="NVIDIA GeForce RTX 5080",
                index=0,
                driver="Demo",
                load=load,
                free=11800 - load * 47,
                total=16384,
                temp=round(42 + load * 0.35),
                power=round(60 + load * 2.9),
                fan=38,
            )
        ],
        blocked=[],
        demo=True,
    )


def monitor(state, simulate):
    from .analytics import Analytics

    stats = Analytics()
    previous = None
    i = 0
    while True:
        if simulate:
            data = demo(i)
        else:
            now = hw.optional(hw.ticks)
            mem = hw.optional(hw.memory)
            running = hw.optional(lambda: processes(os.name == "nt"))
            data = dict(
                cpu=hw.cpu_load(previous, now),
                ram=[n / hw.GIB for n in mem] if mem and mem[0] > 0 else None,
                cards=hw.optional(hw.cards, []),
                demo=False,
                blocked=None
                if running is None
                else [
                    n
                    for n in DEFAULT_BLOCK
                    if n in running or (not hw.WINDOWS and n[:15] in running)
                ],
            )
            previous = now
        data.update(seq=i, timestamp=time.time())
        data["stats"] = stats.update(data)
        state["sample"] = data
        i += 1
        time.sleep(2)


def identify(state, simulate):
    state["inventory"] = (
        [
            ("İşlemci", "AMD Ryzen 7 9700X · 8C"),
            ("Anakart", "ASUS PRIME B850M-K"),
            ("Bellek", "2 × 16 GiB DDR5"),
            ("Depolama", "NVMe SSD · 1 TB"),
            ("İşletim sistemi", "Windows 11"),
        ]
        if simulate
        else hw.inventory()
    )


THEMES = ("original", "dark-blue", "dark-white", "dark-yellow", "light-blue", "light-black", "light-yellow")


def server(state, signal_path=None, lang="tr", theme="original"):
    if theme not in THEMES:
        raise ValueError("Unsupported theme")
    token = secrets.token_urlsafe(28)
    html = files("gpu_sentinel").joinpath("panel.html").read_bytes()
    html = html.replace(b"/* HISTORY_JS */", files("gpu_sentinel").joinpath("history.js").read_bytes())

    languages = (
        files("gpu_sentinel").joinpath("languages.txt").read_text(encoding="utf8")
    )
    html = html.replace(b'"__LOCALES__"', json.dumps(languages).encode())
    if lang not in {row.split("|")[0] for row in languages.splitlines()}:
        raise ValueError("Unsupported language")
    html = html.replace(b'"__LANG__"', json.dumps(lang).encode())
    html = html.replace(b'"__THEME__"', json.dumps(theme).encode())
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            if self.path == "/":
                body, mime = html, "text/html"
            elif self.path == "/data" and self.headers.get("X-Sentinel") == token:
                snapshot = state.copy()
                if signal_path:
                    from .scheduler import read_signal

                    snapshot["queue"] = read_signal(signal_path)
                body, mime = (
                    json.dumps(snapshot, allow_nan=False).encode(),
                    "application/json",
                )
            elif self.headers.get("X-Sentinel") == token and (
                m := re.fullmatch(r"/health/([0-9]{1,4})/([0-9]{1,3})", self.path)
            ):
                index, threshold = map(int, m.groups())
                sample = state.get("sample")
                if not sample or not 1 <= threshold <= 100:
                    return self.send_error(400)
                if not lock.acquire(False):
                    return self.send_error(429)
                try:
                    record = inspect_gpu(index, threshold, sample)
                    body, mime = (
                        json.dumps(record, allow_nan=False).encode(),
                        "application/json",
                    )
                finally:
                    lock.release()
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; connect-src 'self'; "
                "script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                "frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    return http, f"http://127.0.0.1:{http.server_port}/#{token}"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--signal", help="Show read-only status of an existing local queue"
    )
    languages = files("gpu_sentinel").joinpath("languages.txt").read_text(encoding="utf-8")
    parser.add_argument("--lang", default="tr", choices=[row.split("|")[0] for row in languages.splitlines()])
    parser.add_argument("--theme", choices=THEMES, default="original", help="Initial dashboard color theme")
    args = parser.parse_args(argv)
    if args.signal and (args.demo or not args.signal.endswith(".sentinel.json")):
        parser.error("Use a *.sentinel.json path outside demo mode")
    state = dict(inventory=None, sample=None)
    if args.demo:
        start = time.time()
        state["examples"] = [
            dict(demo(t), timestamp=start + t * 2) for t in range(-59, 0)
        ]
    http, url = server(state, args.signal, args.lang, args.theme)
    for fn in (monitor, identify):
        threading.Thread(target=fn, args=(state, args.demo), daemon=True).start()
    print(url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()


if __name__ == "__main__":
    main()
