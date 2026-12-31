import argparse
import json
import signal
import threading
import subprocess
import sys

from . import Policy, __version__, check_admission, wait_ready
from .health import inspect_gpu
from .scheduler import settings, watch


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["budget"]:
        from .budget import main as offline_budget
        return offline_budget(args[1:])
    if args[:1] == ["doctor"]:
        from .doctor import main as doctor
        return doctor(args[1:])
    if args[:1] == ["tray"]:
        from .tray_ui import main as tray

        return tray(args[1:])
    if args[:1] == ["dashboard"]:
        from .dashboard import main as dashboard

        return dashboard(args[1:])
    command = []
    if "--" in args:
        split = args.index("--")
        command, args = args[split + 1 :], args[:split]
    parser = argparse.ArgumentParser(prog="gpulook")
    parser.add_argument("--version", action="version", version=f"GPULook {__version__}")
    parser.add_argument(
        "action",
        choices=["budget", "profile", "status", "wait", "run", "dashboard", "health", "watch", "tray", "doctor"],
    )
    for name, default in [
        ("gpu", 0),
        ("max-load", 15),
        ("min-free", 4096),
        ("max-temp", 70),
        ("samples", 3),
        ("interval", 5),
        ("timeout", 600),
    ]:
        parser.add_argument(
            "--" + name,
            type=int,
            default=None
            if name in ("gpu", "max-load", "min-free", "max-temp")
            else default,
        )
    parser.add_argument("--block", action="append", default=[])
    parser.add_argument("--config")
    parser.add_argument("--output", help="Write profile JSON to a new file")
    parser.add_argument("--signal", help="Require a fresh watcher permit for status/wait/run, or write it with watch")
    parser.add_argument(
        "--hooks", action="store_true", help="Enable configured watch notifications"
    )
    parser.add_argument("--grace", type=int)
    config = parser.parse_args(args)
    if config.signal is not None and (not config.signal or config.action not in ("status","wait","run","watch")):
        parser.error("--signal needs a path and a supported action")
    if config.output is not None and config.action != "profile":
        parser.error("--output requires profile")
    if config.hooks and config.action != "watch":
        parser.error("--hooks requires watch")
    if bool(command) != (config.action == "run"):
        parser.error("Only run requires -- COMMAND [ARGS...]")
    try:
        base, grace = settings(config.config)
        if config.grace is not None:
            grace = config.grace
        elif not config.config and config.action != "watch":
            grace = 0
        if not 0 <= grace <= 86400:
            parser.error("Invalid grace")
        values = {
            key: getattr(config, key)
            if getattr(config, key) is not None
            else getattr(base, key)
            for key in ("gpu", "max_load", "min_free", "max_temp")
        }
        policy = Policy(
            **values, quiet=base.quiet, block=base.block + tuple(config.block)
        )
        if config.action == "profile":
            from .profile import profile

            result = profile(policy, config.samples, config.interval, grace)
            if config.output is None:
                print(json.dumps(result))
            else:
                with open(config.output, "x", encoding="utf-8") as stream:
                    json.dump(result, stream)
            return 2 if result["unknown"] == result["samples"] else 0
        if config.action == "watch":
            if not config.signal:
                parser.error("watch needs a dedicated --signal file")
            previous = {}
            if threading.current_thread() is threading.main_thread():
                for sig in (signal.SIGINT, signal.SIGTERM):
                    previous[sig] = signal.signal(sig, signal.default_int_handler)
            try:
                watch(policy, grace, config.signal, enable_hooks=config.hooks)
            except KeyboardInterrupt:
                return 0
            finally:
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
        if config.action == "health":
            result = inspect_gpu(policy.gpu, policy.max_temp)
            print(json.dumps(result))
            return {"ok": 0, "warning": 1, "unknown": 2}[result["status"]]
        if config.action == "status":
            result = check_admission(policy, config.signal)
            print(json.dumps(result))
            return {"ready": 0, "busy": 1, "unknown": 2}[result["state"]]

        def report(result):
            print(json.dumps(result), file=sys.stderr, flush=True)

        if not wait_ready(
            policy,
            samples=config.samples,
            interval=config.interval,
            timeout=config.timeout,
            report=report,
            grace=grace,
            signal_path=config.signal,
        ):
            return 2
        return subprocess.run(command, check=False).returncode if command else 0
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
