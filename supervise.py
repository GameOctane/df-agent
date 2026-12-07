#!/usr/bin/env python3
"""Play fort after fort, for unattended running.

Usage: ./supervise.py [--years N]
A fort ends when it falls, gets stuck or reaches N years; then the next one starts, with the
notebook's lessons. If a run crashes, wait (longer each time) and start a new fort.
Games run at normal speed. A crashed fort is not restored from a save yet.
"""
import argparse
import pathlib
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent


def delay(failures):
    """Seconds to wait before the next fort."""
    return 10 if failures == 0 else min(60 * 2 ** (failures - 1), 1800)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=float, default=3)
    ap.add_argument("--command", nargs="+", help="run this instead of a fort (for testing)")
    ap.add_argument("--forts", type=int, default=0, help="stop after this many (0: never)")
    args = ap.parse_args()
    command = args.command or [str(ROOT / "run.py"), "learner", "--years", str(args.years), "--normal-speed"]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # so cleanup below still runs

    failures = played = 0
    try:
        while True:
            code = subprocess.run(command, cwd=ROOT).returncode
            played += 1
            failures = 0 if code == 0 else failures + 1
            if args.forts and played >= args.forts:
                break
            print(f"fort {played} ended (exit {code}); next in {delay(failures)} s", flush=True)
            time.sleep(delay(failures))
    finally:
        if not args.command:
            subprocess.run([str(ROOT / "df.sh"), "stop"], check=False)


if __name__ == "__main__":
    main()
