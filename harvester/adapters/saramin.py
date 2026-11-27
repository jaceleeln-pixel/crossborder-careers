"""Saramin adapter — intern search plus a deadline-oriented calendar query."""
from __future__ import annotations

import html as html_lib
import re
from datetime import date, timedelta
from urllib.parse import quote, urljoin

from . import base

SOURCE = "saramin"
SOURCE_NAME = "Saramin"
BASE = "https://www.saramin.co.kr"


def _company_url(chunk):
    href = re.search(r'href="([^"]*company-info[^"]*)"', chunk)
    return urljoin(BASE, html_lib.unescape(href.group(1))) if href else BASE


def _deadline(text):
    match = re.search(r"(\d{1,2})\s*/\s*(\d{1,2})", text or "")
    if not match:
        return None
    month, day = (int(x) for x in match.groups())
    today = date.today()
    for year in (today.year, today.year + 1):
        try:
            candidate = date(year, month, day)
        except ValueError:
            return None
        if candidate >= today - timedelta(days=30):
            return candidate.isoformat()
    return None


def _posted(text):
    match = re.search(r"(\d{2})\s*/\s*(\d{1,2})\s*/\s*(\d{1,2})", text or "")
    if not match:
        return None
    year, month, day = (int(x) for x in match.groups())
    return f"20{year:02d}-{month:02d}-{day:02d}"


def _parse(html, source=SOURCE, source_name=SOURCE_NAME, require_intern=True, deadline_only=False):
    jobs = []
    for chunk in html.split('<div class="item_recruit"')[1:]:
        title_link = re.search(
            r'class="job_tit">\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            chunk,
            re.S,
        )
        if not title_link:
            continue
        href, raw_title = title_link.groups()
        title = base.strip_html(raw_title)
        if not title:
            continue

        company_match = re.search(r'class="corp_name">\s*<a[^>]*>(.*?)</a>', chunk, re.S)
        company = base.strip_html(company_match.group(1)) if company_match else ""

        condition_match = re.search(r'<div class="job_condition">(.*?)</div>', chunk, re.S)
        condition = base.strip_html(condition_match.group(1)) if condition_match else ""
        location_match = re.search(r'<div class="job_condition">\s*<span>(.*?)</span>', chunk, re.S)
        location = base.strip_html(location_match.group(1)) if location_match else "Korea"

        deadline_match = re.search(r'<span class="date">(.*?)</span>', chunk, re.S)
        deadline_text = base.strip_html(deadline_match.group(1)) if deadline_match else ""
        deadline = _deadline(deadline_text)
        if deadline_only and not deadline:
            continue

        posted_match = re.search(r'<span class="job_day">(.*?)</span>', chunk, re.S)
        posted_text = base.strip_html(posted_match.group(1)) if posted_match else ""

        sector_match = re.search(r'<div class="job_sector">(.*?)</div>', chunk, re.S)
        sector = base.strip_html(sector_match.group(1)) if sector_match else ""
        sector = re.sub(r"수정일\s*\d{2}/\d{1,2}/\d{1,2}", "", sector)
        sector = re.sub(r"\s*외\s*$", "", sector).strip(" ,")

        is_intern = bool(re.search(r"인턴|intern|实习", title, re.I))
        if require_intern and not is_intern and "인턴" not in condition:
            continue

        apply_url = urljoin(BASE, html_lib.unescape(href))
        snapshot = {
            "intro": f"{title} — {company}" + (f" · {sector}" if sector else ""),
            "responsibilities": [],
            "requirments": [],
            "preferred": [],
            "hiringNotice": {
                "period": deadline_text or "채용 시 마감",
                "hours": condition or "채용공고 원문 확인",
                "location": location,
            },
        }

        jobs.append(
            base.make_job(
                source,
                source_name,
                title=title,
                company=company or "Unknown company",
                location=location,
                market="KR",
                industry=base.map_industry(title + " " + sector),
                function_role=base.map_function(title + " " + sector),
                period_category=base.map_period(title),
                intern_type_category="experience",
                visa_category=base.map_visa(title + " " + sector, "L3"),
                lang_category=base.map_lang(title + " " + sector),
                apply_url=apply_url,
                career_home_url=_company_url(chunk),
                jd_snapshot=snapshot,
                posted_at=_posted(posted_text),
                deadline=deadline,
            )
        )
        if len(jobs) >= 40:
            break
    return jobs


def fetch_query(keyword, source=SOURCE, source_name=SOURCE_NAME, require_intern=True, foreign=True, deadline_only=False):
    client = base.PoliteClient(min_interval=1.3)
    suffix = "&is_foreign=1" if foreign else ""
    mobile = f"https://m.saramin.co.kr/job-search?searchword={quote(keyword)}{suffix}"
    desktop = (
        f"{BASE}/zf_user/search/recruit?searchword={quote(keyword)}"
        f"&searchType=search{suffix}&recruitPageCount=40"
    )
    html = ""
    try:
        html = client.get(mobile, referer="https://m.saramin.co.kr/")
    except base.SourceError:
        html = ""
    jobs = _parse(html, source, source_name, require_intern, deadline_only) if html else []
    if not jobs:
        html = client.get(desktop, referer=BASE + "/")
        jobs = _parse(html, source, source_name, require_intern, deadline_only)
    return jobs[:30]


def fetch():
    jobs = fetch_query("인턴")
    print(f"[saramin] parsed {len(jobs)} intern cards")
    return jobs
