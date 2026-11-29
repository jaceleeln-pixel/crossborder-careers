#!/usr/bin/env python3
"""Incremental diff tracker for harvested jobs.

Maintains harvester/history.json keyed by SHA-1 of company+title+location.
Each run writes:
  harvester/latest_new_jobs.json          brand-new jobs
  harvester/latest_deadline_updates.json  jobs whose deadline changed
  harvester/monitor_status.json           timestamp/counts for the radar banner
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
JOBS_PATH = PROJECT_ROOT / "jobs_data.json"
HISTORY_PATH = HERE / "history.json"
NEW_JOBS_PATH = HERE / "latest_new_jobs.json"
DEADLINE_PATH = HERE / "latest_deadline_updates.json"
STATUS_PATH = HERE / "monitor_status.json"
INTERVAL_HOURS = 72


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def market_of(job):
    market = str(job.get("market") or "").strip().upper()
    return "CN" if market in {"CN", "CHINA"} else "KR"


def job_key(job):
    raw = "|".join(
        [
            str(job.get("company", "")).strip().lower(),
            str(job.get("title", "")).strip().lower(),
            str(job.get("location", "")).strip().lower(),
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}")


def main():
    parser = argparse.ArgumentParser(description="Diff jobs_data.json against history.json")
    parser.add_argument("--jobs", type=Path, default=JOBS_PATH)
    parser.add_argument("--history", type=Path, default=HISTORY_PATH)
    parser.add_argument("--dry-run", action="store_true", help="print the diff without writing files")
    args = parser.parse_args()

    if not args.jobs.exists():
        print(f"jobs file not found: {args.jobs}", file=sys.stderr)
        return 1
    jobs = json.loads(args.jobs.read_text(encoding="utf-8"))
    if not isinstance(jobs, list):
        print("jobs file must contain a JSON array", file=sys.stderr)
        return 1

    history = load_json(args.history, {})
    previous = history.get("jobs") or {}
    scan_time = now_iso()
    next_scan = (
        datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=INTERVAL_HOURS)
    ).isoformat().replace("+00:00", "Z")

    new_jobs = []
    deadline_updates = []
    seen_keys = set()

    for job in jobs:
        key = job_key(job)
        seen_keys.add(key)
        entry = previous.get(key)
        deadline = job.get("deadline")

        if not entry:
            new_jobs.append(job)
            previous[key] = {
                "company": job.get("company"),
                "title": job.get("title"),
                "location": job.get("location"),
                "source": job.get("source"),
                "market": market_of(job),
                "deadline": deadline,
                "firstSeen": scan_time,
                "lastSeen": scan_time,
            }
            continue

        old_deadline = entry.get("deadline")
        if (old_deadline or None) != (deadline or None):
            updated = dict(job)
            updated["previousDeadline"] = old_deadline
            deadline_updates.append(updated)

        entry.update(
            {
                "company": job.get("company"),
                "title": job.get("title"),
                "location": job.get("location"),
                "source": job.get("source"),
                "market": market_of(job),
                "deadline": deadline,
                "lastSeen": scan_time,
            }
        )
        entry.setdefault("firstSeen", scan_time)

    history.update(
        {
            "version": 1,
            "lastScan": scan_time,
            "nextScan": next_scan,
            "intervalHours": INTERVAL_HOURS,
            "jobs": previous,
        }
    )

    new_by_market = {"KR": 0, "CN": 0}
    current_by_market = {"KR": 0, "CN": 0}
    for job in new_jobs:
        new_by_market[market_of(job)] += 1
    for job in jobs:
        current_by_market[market_of(job)] += 1

    status = {
        "lastScan": scan_time,
        "nextScan": next_scan,
        "intervalHours": INTERVAL_HOURS,
        "newCount": len(new_jobs),
        "newByMarket": new_by_market,
        "currentByMarket": current_by_market,
        "updatedDeadlineCount": len(deadline_updates),
        "totalJobs": len(jobs),
        "seenJobs": len(previous),
        "latestNewJobs": "harvester/latest_new_jobs.json",
        "latestDeadlineUpdates": "harvester/latest_deadline_updates.json",
    }

    mode = "DRY RUN" if args.dry_run else "WRITE"
    print(
        f"[diff_tracker] {mode}: {len(new_jobs)} new "
        f"(KR {new_by_market['KR']} / CN {new_by_market['CN']}), "
        f"{len(deadline_updates)} deadline updates, {len(jobs)} current jobs "
        f"(KR {current_by_market['KR']} / CN {current_by_market['CN']}), "
        f"{len(previous)} seen total"
    )

    if args.dry_run:
        return 0

    args.history.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    NEW_JOBS_PATH.write_text(json.dumps(new_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    DEADLINE_PATH.write_text(
        json.dumps(deadline_updates, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    STATUS_PATH.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[diff_tracker] wrote {NEW_JOBS_PATH}, {DEADLINE_PATH}, {STATUS_PATH}")
    print(f"[diff_tracker] next scan: {next_scan}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
