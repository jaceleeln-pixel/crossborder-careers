#!/usr/bin/env python3
"""Run every source adapter, dedupe, and write jobs_data.json.

Usage:
    python harvester/run_all.py
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from adapters import (  # noqa: E402
    base,
    china_crossborder,
    jasoseol,
    jobkorea,
    kowork,
    liepin_overseas,
    peoplenjob,
    rocketpunch,
    saramin,
    serp_dork,
    shixiseng,
    superookie,
    wanted,
)
import tagger  # noqa: E402

REGISTRY = [
    ("wanted", "Wanted Korea", wanted),
    ("peoplenjob", "PeoplenJob", peoplenjob),
    ("jobkorea", "JobKorea", jobkorea),
    ("saramin", "Saramin", saramin),
    ("superookie", "Superookie", superookie),
    ("jasoseol", "Jasoseol", jasoseol),
    ("rocketpunch", "RocketPunch", rocketpunch),
    ("kowork", "KOWORK", kowork),
    ("serp_dork", "SERP Dork", serp_dork),
    ("shixiseng", "实习僧", shixiseng),
    ("liepin_overseas", "猎聘·海归专区", liepin_overseas),
    ("china_crossborder", "跨境名企直通", china_crossborder),
]

REQUIRED_KEYS = {
    "source",
    "sourceName",
    "title",
    "company",
    "location",
    "market",
    "industry",
    "functionRole",
    "periodCategory",
    "internTypeCategory",
    "visaCategory",
    "langCategory",
    "applyUrl",
    "careerHomeUrl",
    "jdSnapshot",
    "postedAt",
    "deadline",
    "isDemo",
}


def dedupe_key(job):
    raw = "|".join(
        [
            str(job.get("company", "")).strip().lower(),
            str(job.get("title", "")).strip().lower(),
            str(job.get("location", "")).strip().lower(),
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def validate(job):
    if not isinstance(job, dict):
        return False
    if not job.get("title") or not job.get("company"):
        return False
    for key in REQUIRED_KEYS:
        job.setdefault(key, None)
    job["isDemo"] = False
    snapshot = job.get("jdSnapshot") or {}
    snapshot.setdefault("intro", "")
    snapshot.setdefault("responsibilities", [])
    snapshot.setdefault("requirments", [])
    snapshot.setdefault("preferred", [])
    snapshot.setdefault("hiringNotice", {})
    job["jdSnapshot"] = snapshot
    return True


def status_label(status):
    return {
        "OK": "OK",
        "EMPTY": "EMPTY",
        "BLOCKED": "BLOCKED",
        "FAILED": "FAILED",
    }.get(status, status)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    started = time.time()
    report = []
    all_jobs = []
    seen = set()
    raw_total = 0
    duplicates = 0

    print("CrossBorder Careers · Phase 2 harvester")
    print(f"Adapters: {len(REGISTRY)} | polite per-host delay 1.2–1.7s\n")

    for source, source_name, module in REGISTRY:
        print(f"→ {source_name} ({source})")
        source_start = time.time()
        jobs = []
        status = "OK"
        note = ""
        try:
            jobs = module.fetch() or []
            if not jobs:
                status = "EMPTY"
                note = "no listings returned"
        except base.BlockedError as exc:
            status = "BLOCKED"
            note = str(exc)[:160]
        except base.SourceError as exc:
            status = "FAILED"
            note = str(exc)[:160]
        except Exception as exc:  # never let one adapter abort the run
            status = "FAILED"
            note = f"{type(exc).__name__}: {exc}"[:160]
        elapsed = time.time() - source_start
        raw_total += len(jobs)

        kept = 0
        for job in jobs:
            if not validate(job):
                continue
            key = dedupe_key(job)
            if key in seen:
                duplicates += 1
                continue
            seen.add(key)
            all_jobs.append(job)
            kept += 1

        report.append(
            {
                "source": source,
                "sourceName": source_name,
                "status": status,
                "raw": len(jobs),
                "kept": kept,
                "seconds": round(elapsed, 1),
                "note": note,
            }
        )
        print(f"  {status_label(status):8s} raw={len(jobs):<3d} kept={kept:<3d} {elapsed:5.1f}s {note}\n")

    all_jobs.sort(
        key=lambda job: (
            job.get("postedAt") or "",
            job.get("deadline") or "9999-12-31",
        ),
        reverse=True,
    )

    all_jobs = tagger.enrich_jobs(all_jobs)

    output_path = PROJECT_ROOT / "jobs_data.json"
    report_path = HERE / "harvest_report.json"
    output_path.write_text(json.dumps(all_jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    report_path.write_text(
        json.dumps(
            {
                "generatedAt": base.now_iso(),
                "totalJobs": len(all_jobs),
                "duplicatesRemoved": duplicates,
                "sources": report,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("=" * 86)
    print(f"{'SOURCE':<14}{'STATUS':<10}{'RAW':>5}{'KEPT':>6}{'TIME':>8}  NOTE")
    print("=" * 86)
    for row in report:
        print(
            f"{row['source']:<14}{row['status']:<10}{row['raw']:>5}{row['kept']:>6}"
            f"{row['seconds']:>7.1f}s  {row['note']}"
        )
    print("=" * 86)
    print(f"Raw listings: {raw_total} | duplicates removed: {duplicates} | unique jobs: {len(all_jobs)}")
    tagger.print_breakdown(all_jobs)
    print(f"Wrote: {output_path}")
    print(f"Report: {report_path}")
    print(f"Elapsed: {time.time() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
