"""Superookie adapter — public JSON API discovered from the jobs page."""
from __future__ import annotations

import re

from . import base

SOURCE = "superookie"
SOURCE_NAME = "Superookie"
PAGE = "https://www.superookie.com/jobs"
API = "https://www.superookie.com/api/jobs/search?access_token={token}&page={page}"


def _token(html):
    for pattern in (
        r"access_token'\]\s*=\s*'([^']+)'",
        r'"access_token"\s*:\s*"([^"]+)"',
        r"access_token=([A-Za-z0-9._-]{20,})",
    ):
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    return ""


def _text(value):
    if isinstance(value, dict):
        return value.get("name") or value.get("title") or ""
    return value or ""


def fetch():
    client = base.PoliteClient(min_interval=1.2)
    used_curl = False
    try:
        page_html = client.get(PAGE, referer="https://www.superookie.com/")
    except base.SourceError:
        page_html = client.curl_get(PAGE, referer="https://www.superookie.com/")
        used_curl = True
    token = _token(page_html)
    if not token:
        raise base.BlockedError("Superookie access token not found (page challenge)")

    jobs = []
    for page in range(1, 7):
        api_url = API.format(token=token, page=page)
        try:
            payload = client.get_json(
                api_url,
                headers={"Accept": "application/json"},
                referer=PAGE,
            )
        except base.SourceError:
            try:
                payload = base.json.loads(client.curl_get(api_url, referer=PAGE))
                used_curl = True
            except (ValueError, base.SourceError) as exc:
                if page == 1:
                    raise base.BlockedError(f"Superookie API blocked: {exc}") from exc
                break
        items = payload.get("data") or []
        if not items:
            break
        for item in items:
            title = base.strip_html(item.get("job_title_decoded") or item.get("job_title") or "")
            team = base.strip_html(item.get("team_decoded") or item.get("team") or "")
            company = base.strip_html(item.get("company_name_decoded") or item.get("company_name") or "")
            if not title or title.startswith("(") or len(title) <= 4:
                title = team or title
            haystack = f"{title} {team} {item.get('job_level') or ''}"
            if not re.search(r"인턴|intern|实习", haystack, re.I):
                continue

            job_id = item.get("_id") or ""
            apply_url = item.get("apply_link") or f"https://www.superookie.com/jobs/{job_id}"
            company_obj = item.get("company") or {}
            company_site = (
                company_obj.get("website")
                or company_obj.get("homepage")
                or company_obj.get("url")
                or ""
            )
            career_url = company_site or f"https://www.superookie.com/jobs/{job_id}"
            city = _text(item.get("city")) or "Seoul, Korea"
            intro = base.truncate(base.strip_html(item.get("custom_field") or ""), 800)
            if not intro:
                intro = f"{title} — {team or company}"

            jobs.append(
                base.make_job(
                    SOURCE,
                    SOURCE_NAME,
                    title=title,
                    company=company or "Superookie employer",
                    location=city,
                    market="KR",
                    industry=base.map_industry(f"{title} {team}"),
                    function_role=base.map_function(f"{title} {team}"),
                    period_category=base.map_period(title),
                    intern_type_category="experience",
                    visa_category="L2",
                    lang_category=base.map_lang(f"{title} {team}"),
                    apply_url=apply_url,
                    career_home_url=career_url,
                    jd_snapshot={
                        "intro": intro,
                        "responsibilities": [],
                        "requirments": [],
                        "preferred": [],
                        "hiringNotice": {
                            "period": "채용 시 마감" if str(item.get("is_until_recruit")) == "1" else (item.get("start_at") or ""),
                            "hours": _text(item.get("job_level")) or "인턴",
                            "location": city,
                        },
                    },
                    posted_at=item.get("published_at"),
                    deadline=None,
                )
            )
            if len(jobs) >= 24:
                break
        if len(jobs) >= 24:
            break

    print(f"[superookie] token ok ({'curl' if used_curl else 'urllib'}), kept {len(jobs)} intern roles")
    return jobs
