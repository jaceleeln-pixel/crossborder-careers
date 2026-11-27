"""RocketPunch adapter — Cloudflare-protected; uses curl_cffi Chrome impersonation."""
from __future__ import annotations

import json
import re
from urllib.parse import urljoin

from . import base

SOURCE = "rocketpunch"
SOURCE_NAME = "RocketPunch"
LIST_URL = "https://www.rocketpunch.com/jobs"
SITEMAP_URL = "https://image.rocketpunch.com/sitemap/jobs-0.xml.gz"
DETAIL_URL = "https://www.rocketpunch.com/jobs/{job_id}"


def _decode(raw):
    try:
        return json.loads('"' + raw + '"')
    except json.JSONDecodeError:
        return raw.replace('\\"', '"').replace("\\/", "/")


def _listing(html):
    text = html.replace('\\"', '"')
    pattern = re.compile(
        r'\{"jobId":(\d+),"companyLogoUrl":(?:null|"[^"]*"),"companyName":"((?:[^"\\]|\\.)*)",'
        r'"companyPermalink":"((?:[^"\\]|\\.)*)","title":"((?:[^"\\]|\\.)*)",'
        r'"description":"((?:[^"\\]|\\.)*)"'
    )
    items = []
    seen = set()
    for job_id, company, permalink, title, description in pattern.findall(text):
        if job_id in seen:
            continue
        seen.add(job_id)
        items.append(
            {
                "jobId": job_id,
                "companyName": _decode(company),
                "companyPermalink": _decode(permalink),
                "title": _decode(title),
                "description": _decode(description),
            }
        )
    return items


def _json_ld(html):
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    if not match:
        return {}
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return {}
    candidates = data if isinstance(data, list) else [data]
    for item in candidates:
        if isinstance(item, dict) and item.get("@type") == "JobPosting":
            return item
    return {}


def _location(ld):
    address = ((ld.get("jobLocation") or {}).get("address") or {})
    if isinstance(address, list):
        address = address[0] if address else {}
    parts = [
        address.get("addressLocality"),
        address.get("addressRegion"),
        address.get("streetAddress"),
    ]
    return ", ".join(part for part in parts if part) or "Korea"


def _build(item, ld, detail_url):
    description = ld.get("description") or item.get("description") or ""
    bullets = base.split_bullets(description)
    title = ld.get("title") or item.get("title") or ""
    company = ((ld.get("hiringOrganization") or {}).get("name")) or item.get("companyName") or "RocketPunch company"
    location = _location(ld)
    company_url = ((ld.get("hiringOrganization") or {}).get("sameAs")) or (
        f"https://www.rocketpunch.com/companies/{item.get('companyPermalink')}" if item.get("companyPermalink") else LIST_URL
    )
    haystack = f"{title} {description}"

    return base.make_job(
        SOURCE,
        SOURCE_NAME,
        title=title,
        company=company,
        location=location,
        market="KR",
        industry=base.map_industry(haystack),
        function_role=base.map_function(haystack),
        period_category=base.map_period(title),
        intern_type_category=base.map_intern_type(haystack, "convert"),
        visa_category=base.map_visa(haystack, "L3"),
        lang_category=base.map_lang(haystack),
        apply_url=detail_url,
        career_home_url=company_url,
        jd_snapshot={
            "intro": description or f"{title} — {company}",
            "responsibilities": bullets,
            "requirments": [],
            "preferred": [],
            "hiringNotice": {
                "period": ld.get("validThrough") or "상시 채용",
                "hours": ld.get("employmentType") or "",
                "location": location,
            },
        },
        posted_at=ld.get("datePosted"),
        deadline=ld.get("validThrough"),
    )


def _fallback_sitemap(client):
    text = client.get(SITEMAP_URL, referer="https://www.rocketpunch.com/", retries=1)
    ids = re.findall(r"rocketpunch\.com/jobs/(\d+)", text)
    if not ids:
        ids = re.findall(r"<loc>[^<]*?/jobs/(\d+)[^<]*</loc>", text)
    return list(dict.fromkeys(ids))[:20]


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=30, min_interval=1.2)
    items = []
    try:
        html = client.get(LIST_URL, referer="https://www.rocketpunch.com/")
        items = _listing(html)
    except base.SourceError as exc:
        print(f"[rocketpunch] listing failed ({exc}); trying sitemap")

    ids = [item["jobId"] for item in items]
    if not ids:
        ids = _fallback_sitemap(client)
        items = [{"jobId": job_id} for job_id in ids]

    jobs = []
    for item in items[:20]:
        job_id = item["jobId"]
        detail_url = DETAIL_URL.format(job_id=job_id)
        ld = {}
        try:
            detail_html = client.get(detail_url, referer=LIST_URL)
            ld = _json_ld(detail_html)
        except base.SourceError:
            ld = {}
        try:
            jobs.append(_build(item, ld, detail_url))
        except Exception:
            continue

    print(f"[rocketpunch] parsed {len(jobs)} jobs via {'sitemap' if not items or 'title' not in items[0] else 'listing'}")
    return jobs
