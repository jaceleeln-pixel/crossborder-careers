"""Wanted Korea adapter — internal v4 REST API."""
from __future__ import annotations

import re

from . import base

SOURCE = "wanted"
SOURCE_NAME = "Wanted Korea"
API = "https://www.wanted.co.kr/api/v4/jobs?country=kr&job_sort=job.latest_order&locations=seoul.all&years=-1&limit=50&offset={offset}"
DETAIL = "https://www.wanted.co.kr/api/v4/jobs/{job_id}"

_INTERN = re.compile(r"인턴|intern|实习|인턴십", re.I)
_ENTRY = re.compile(r"신입|주니어|junior|entry|graduate|0\s*년|경력무관", re.I)
_SENIOR = re.compile(r"시니어|senior|lead|리드|매니저|manager|director|head|5\s*년|7\s*년|10\s*년", re.I)


def _relevant(item):
    title = item.get("position") or ""
    annual = item.get("annual_from")
    if _INTERN.search(title):
        return True
    if _SENIOR.search(title):
        return False
    entry = isinstance(annual, int) and annual <= 2
    if _ENTRY.search(title):
        entry = True
    function = base.map_function(title)
    return entry and function != "other"


def _jd_from_detail(detail):
    detail = detail or {}
    return {
        "intro": base.truncate(detail.get("intro") or detail.get("main_tasks") or "", 1200),
        "responsibilities": base.split_bullets(detail.get("main_tasks")),
        "requirments": base.split_bullets(detail.get("requirements")),
        "preferred": base.split_bullets(detail.get("preferred_points")),
    }


def _build(item, client):
    job_id = item.get("id")
    company = (item.get("company") or {})
    address = item.get("address") or {}
    title = item.get("position") or ""
    company_name = company.get("name") or "Unknown company"
    location = address.get("full_location") or address.get("location") or "Seoul"
    industry_text = " ".join(
        [title, company.get("industry_name") or "", " ".join(
            tag.get("title", "") for tag in (item.get("category_tags") or []) if isinstance(tag, dict)
        )]
    )
    apply_url = f"https://www.wanted.co.kr/wd/{job_id}"
    career_url = f"https://www.wanted.co.kr/company/{company.get('id')}" if company.get("id") else "https://www.wanted.co.kr"

    detail = {}
    try:
        payload = client.get_json(
            DETAIL.format(job_id=job_id),
            headers={"Accept": "application/json"},
            referer=apply_url,
        )
        detail = (payload or {}).get("job") or {}
    except Exception:
        # A detail failure should not drop the listing.
        detail = {}

    snapshot = _jd_from_detail(detail.get("detail"))
    if not snapshot["intro"]:
        snapshot["intro"] = f"{title} — {company_name}. 상세 JD는 원문 공고에서 확인하세요."
    snapshot["hiringNotice"] = {
        "period": detail.get("due_time") or item.get("due_time") or "상시 채용",
        "location": location,
        "visa": "공고 원문의 비자 요건을 확인하세요",
    }

    return base.make_job(
        SOURCE,
        SOURCE_NAME,
        title=title,
        company=company_name,
        location=location,
        market="KR",
        industry=base.map_industry(industry_text),
        function_role=base.map_function(title),
        period_category=base.map_period(title),
        intern_type_category=base.map_intern_type(title, "convert" if _INTERN.search(title) else "experience"),
        visa_category=base.map_visa(title, "L3"),
        lang_category=base.map_lang(title),
        apply_url=apply_url,
        career_home_url=career_url,
        jd_snapshot=snapshot,
        posted_at=None,
        deadline=detail.get("due_time") or item.get("due_time"),
    )


def fetch():
    client = base.PoliteClient(min_interval=1.2)
    candidates = []
    seen_ids = set()

    for offset in (0, 50, 100):
        data = client.get_json(
            API.format(offset=offset),
            headers={"Accept": "application/json"},
            referer="https://www.wanted.co.kr/jobs",
        )
        items = (data or {}).get("data") or []
        for item in items:
            job_id = item.get("id")
            if not job_id or job_id in seen_ids or not _relevant(item):
                continue
            seen_ids.add(job_id)
            candidates.append(item)
        if len(items) < 50:
            break

    # Prefer explicit internships, then entry-level roles.
    candidates.sort(key=lambda it: 0 if _INTERN.search(it.get("position") or "") else 1)
    selected = candidates[:16]

    jobs = []
    for item in selected:
        try:
            jobs.append(_build(item, client))
        except Exception:
            continue
    print(f"[wanted] fetched {len(selected)} candidates, kept {len(jobs)}")
    return jobs
