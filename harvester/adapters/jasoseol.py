"""Jasoseol adapter — hiring calendar.

The calendar UI calls an internal XHR endpoint behind Cloudflare; no public
JSON path is reachable from this network. Per project policy we fall back to
Saramin's deadline-bearing open-recruitment (공채) listings to preserve the
open/close-date view.
"""
from __future__ import annotations

import re

from . import base, saramin

SOURCE = "jasoseol"
SOURCE_NAME = "Jasoseol"
URLS = ["https://jasoseol.com/recruit", "https://jasoseol.com/calendar"]


def _parse(html):
    jobs = []
    seen = set()
    pattern = re.compile(r'<a[^>]+href="(/recruit/[A-Za-z0-9_-]+)"[^>]*>(.*?)</a>', re.S)
    for href, raw_title in pattern.findall(html):
        title = base.strip_html(raw_title)
        if len(title) < 3 or href in seen:
            continue
        seen.add(href)
        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=title,
                company="Jasoseol calendar listing",
                location="Korea",
                market="KR",
                industry=base.map_industry(title),
                function_role=base.map_function(title),
                period_category=base.map_period(title),
                intern_type_category=base.map_intern_type(title),
                visa_category="L3",
                lang_category=base.map_lang(title),
                apply_url=f"https://jasoseol.com{href}",
                career_home_url="https://jasoseol.com/recruit",
                jd_snapshot={
                    "intro": title,
                    "hiringNotice": {"period": "채용달력 원문 확인"},
                },
            )
        )
    return jobs


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=30, min_interval=1.3, locale="ko-KR")
    for url in URLS:
        try:
            html = client.get(url, referer="https://jasoseol.com/")
            jobs = _parse(html)
            if jobs:
                print(f"[jasoseol] parsed {len(jobs)} calendar anchors")
                return jobs
        except base.SourceError:
            continue

    # The live page is a client-rendered calendar behind bot protection.
    # Substitute Saramin's open-recruitment listings, which carry deadlines.
    try:
        jobs = saramin.fetch_query(
            "공채",
            source=SOURCE,
            source_name="Jasoseol (Saramin calendar)",
            require_intern=False,
            foreign=False,
            deadline_only=True,
        )
    except base.SourceError as exc:
        raise base.SourceError(f"Jasoseol calendar unavailable; Saramin fallback failed: {exc}") from exc

    print(f"[jasoseol] calendar endpoint blocked; Saramin calendar fallback kept {len(jobs)}")
    return jobs
