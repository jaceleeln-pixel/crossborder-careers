"""JobKorea adapter — mobile H5 search plus the KOTRA foreign-invested theme.

Uses a Chrome-impersonating session with Korean locale headers, 30s timeouts
and exponential backoff. Both www and m hosts are attempted because the two
sometimes resolve differently.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, quote

from . import base

SOURCE = "jobkorea"
SOURCE_NAME = "JobKorea"
WWW = "https://www.jobkorea.co.kr"
MOBILE = "https://m.jobkorea.co.kr"
URLS = [
    f"{WWW}/Search/?stext={quote('인턴')}",
    f"{MOBILE}/Search/?stext={quote('인턴')}",
    f"{WWW}/Theme/Kotra",
    f"{MOBILE}/Theme/Kotra",
]


def _parse(html, referer_host):
    jobs = []
    seen = set()
    pattern = re.compile(
        r'<a[^>]+href="([^"]*(?:GI_Read|Recruit/\d+)[^"]*)"[^>]*>(.*?)</a>',
        re.S,
    )
    for href, raw_title in pattern.findall(html):
        title = base.strip_html(raw_title)
        if len(title) < 3 or href in seen:
            continue
        seen.add(href)
        pos = html.find(href)
        snippet = html[max(0, pos - 1200): pos + 1200]
        company = base.strip_html(
            re.search(
                r'class="[^"]*(?:company|corp|name)[^"]*"[^>]*>(.*?)</(?:a|span|div|strong)>',
                snippet,
                re.S,
            ).group(1)
            if re.search(
                r'class="[^"]*(?:company|corp|name)[^"]*"[^>]*>(.*?)</(?:a|span|div|strong)>',
                snippet,
                re.S,
            )
            else ""
        )
        location = base.strip_html(
            re.search(r'class="[^"]*(?:location|area)[^"]*"[^>]*>(.*?)</(?:span|div)>', snippet, re.S).group(1)
            if re.search(r'class="[^"]*(?:location|area)[^"]*"[^>]*>(.*?)</(?:span|div)>', snippet, re.S)
            else "Korea"
        )
        apply_url = urljoin(referer_host, base.unescape(href))
        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=title,
                company=company or "JobKorea listing",
                location=location or "Korea",
                market="KR",
                industry=base.map_industry(title),
                function_role=base.map_function(title),
                period_category=base.map_period(title),
                intern_type_category=base.map_intern_type(title),
                visa_category=base.map_visa(title, "L3"),
                lang_category=base.map_lang(title),
                apply_url=apply_url,
                career_home_url=WWW,
                jd_snapshot={
                    "intro": title,
                    "hiringNotice": {"period": "공고 원문 확인"},
                },
            )
        )
        if len(jobs) >= 25:
            break
    return jobs


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=30, min_interval=1.5, locale="ko-KR")
    errors = []
    for url in URLS:
        try:
            html = client.get(url, referer=WWW + "/", retries=1, backoff=(2, 5))
            jobs = _parse(html, WWW if "www." in url else MOBILE)
            if jobs:
                print(f"[jobkorea] parsed {len(jobs)} cards from {url}")
                return jobs
            errors.append(f"{url}: no cards")
        except base.SourceError as exc:
            errors.append(f"{url}: {exc}")
    raise base.BlockedError("; ".join(errors[:2])[:300])
