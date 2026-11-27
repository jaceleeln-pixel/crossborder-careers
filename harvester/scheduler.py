#!/usr/bin/env python3
"""Run the harvest + diff pipeline every 72 hours (3 days).

Usage:
  python harvester/scheduler.py                # daemon loop, runs immediately then every 72h
  python harvester/scheduler.py --once         # single cycle for Task Scheduler
  python harvester/scheduler.py --interval-hours 24
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
LOG_PATH = HERE / "scheduler.log"
INTERVAL_HOURS = 72


def timestamp():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def log(message):
    line = f"[{timestamp()}] {message}"
    print(line, flush=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def run_once():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    for script in ("run_all.py", "diff_tracker.py"):
        path = HERE / script
        log(f"starting {script}")
        result = subprocess.run(
            [sys.executable, str(path)],
            cwd=str(PROJECT_ROOT),
            env=env,
        )
        if result.returncode != 0:
            log(f"{script} exited with code {result.returncode}")
            return False
        log(f"finished {script}")
    return True


def main():
    parser = argparse.ArgumentParser(description="CrossBorder Careers harvest scheduler")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    parser.add_argument("--interval-hours", type=float, default=INTERVAL_HOURS)
    args = parser.parse_args()

    if args.once:
        return 0 if run_once() else 1

    interval = max(1.0, args.interval_hours)
    log(f"scheduler started; interval={interval:g}h")
    try:
        while True:
            run_once()
            next_run = datetime.now(timezone.utc) + timedelta(hours=interval)
            log(f"sleeping until {next_run.replace(microsecond=0).isoformat()}")
            time.sleep(interval * 3600)
    except KeyboardInterrupt:
        log("scheduler stopped by user")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
