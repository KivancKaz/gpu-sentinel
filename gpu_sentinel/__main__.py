import argparse
import json
import subprocess
import sys
from . import DEFAULT_BLOCK, Policy, check, wait_ready


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["dashboard"]:
        from .dashboard import main as dashboard
        return dashboard(args[1:])
    command = []
    if "--" in args:
        split = args.index("--")
        command, args = args[split + 1:], args[:split]
    parser = argparse.ArgumentParser(prog="gpu-sentinel")
    parser.add_argument("action", choices=["status", "wait", "run", "dashboard"])
    for name, default in [("gpu", 0), ("max-load", 15), ("min-free", 4096),
                          ("max-temp", 70), ("samples", 3), ("interval", 5),
                          ("timeout", 600)]:
        parser.add_argument("--" + name, type=int, default=default)
    parser.add_argument("--block", action="append", default=[])
    config = parser.parse_args(args)
    if bool(command) != (config.action == "run"):
        parser.error("Only run requires -- COMMAND [ARGS...]")
    try:
        policy = Policy(config.gpu, config.max_load, config.min_free,
                        config.max_temp, DEFAULT_BLOCK + tuple(config.block))
        if config.action == "status":
            result = check(policy)
            print(json.dumps(result))
            return {"ready": 0, "busy": 1, "unknown": 2}[result["state"]]
        def report(result):
            print(json.dumps(result), file=sys.stderr, flush=True)
        if not wait_ready(policy, samples=config.samples, interval=config.interval,
                          timeout=config.timeout, report=report):
            return 2
        return subprocess.run(command).returncode if command else 0
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
