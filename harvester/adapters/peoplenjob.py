"""PeoplenJob adapter — MNC / foreign-company intern and entry listings."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from . import base

SOURCE = "peoplenjob"
SOURCE_NAME = "PeoplenJob"
LIST_URL = "https://www.peoplenjob.com/jobs?career_level=1"


def _first(pattern, text, flags=re.S):
    match = re.search(pattern, text, flags)
    return match.group(1) if match else ""


def fetch():
    client = base.PoliteClient(min_interval=1.2)
    html = client.get(LIST_URL, referer="https://www.peoplenjob.com/")
    chunks = html.split('<div class="jd-card"')[1:]
    jobs = []

    for chunk in chunks:
        title_match = re.search(
            r'<h5 class="jd-card-title">\s*<a href="([^"]+)"[^>]*>(.*?)</a>',
            chunk,
            re.S,
        )
        if not title_match:
            continue
        href, raw_title = title_match.groups()
        title = base.strip_html(raw_title)
        if not title:
            continue

        company = base.strip_html(_first(r'class="jd-card-company"[^>]*>(.*?)</a>', chunk))
        if not company:
            company = base.strip_html(_first(r'<h\d[^>]*class="[^"]*company[^"]*"[^>]*>(.*?)</h\d>', chunk))
        location = base.strip_html(_first(r'jd-card-meta-location-text[^>]*>(.*?)</span>', chunk)) or "Seoul, Korea"
        career = base.strip_html(_first(r'jd-card-meta-career-text[^>]*>(.*?)</span>', chunk))
        company_slug = _first(r'class="jd-card-company" href="/jobs\?company=([^"]+)"', chunk)
        if not company_slug:
            company_slug = _first(r'class="jd-card-company"[^>]*href="[^"]*company=([^"&]+)', chunk)

        apply_url = urljoin("https://www.peoplenjob.com", base.unescape(href))
        career_url = (
            f"https://www.peoplenjob.com/jobs?company={company_slug}"
            if company_slug
            else "https://www.peoplenjob.com/jobs"
        )
        snapshot = {
            "intro": f"{title} — {company} ({career or 'foreign company'}). 상세 JD는 원문 공고에서 확인하세요.",
            "responsibilities": [],
            "requirments": [],
            "preferred": [],
            "hiringNotice": {
                "period": "상시/채용 시 마감",
                "hours": career or "채용공고 원문 확인",
                "location": location,
            },
        }

        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=title,
                company=company or "Foreign company",
                location=location,
                market="KR",
                industry=base.map_industry(title),
                function_role=base.map_function(title),
                period_category=base.map_period(title),
                intern_type_category=base.map_intern_type(title),
                visa_category="L2",
                lang_category=base.map_lang(title + " global"),
                apply_url=apply_url,
                career_home_url=career_url,
                jd_snapshot=snapshot,
                posted_at=None,
                deadline=None,
            )
        )
        if len(jobs) >= 30:
            break

    print(f"[peoplenjob] parsed {len(jobs)} cards")
    return jobs
