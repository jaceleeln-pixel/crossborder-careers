"""SERP dorking adapter — DuckDuckGo HTML and Bing HTML.

Only detail links on the four requested job domains are accepted. Each result
is then opened so the JD/title/company can be enriched beyond the snippet.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date, timedelta
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

from . import base

SOURCE = "serp_dork"
SOURCE_NAME = "SERP Dork"

DOMAINS = {
    "linkedin.com": ("LinkedIn Jobs", "KR", "Korea"),
    "liepin.com": ("Liepin", "CN", "China"),
    "51job.com": ("51job", "CN", "China"),
    "yingjiesheng.com": ("Yingjiesheng", "CN", "China"),
}
KEYWORDS = {
    "linkedin.com": "intern Korea",
    "liepin.com": "实习 韩国",
    "51job.com": "实习 韩语",
    "yingjiesheng.com": "韩语 实习",
}


def _allowed(url):
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    for domain, meta in DOMAINS.items():
        if not host.endswith(domain):
            continue
        if domain == "linkedin.com":
            if "/jobs/view/" not in path and not re.search(r"/jobs/\d+", path):
                return None
        elif domain == "liepin.com":
            if not re.search(r"/job/|/job\d+|/a/", path):
                return None
        elif domain == "51job.com":
            if "jobs.51job.com" not in host and not re.search(r"/job/|/jobs?/\d+", path):
                return None
        elif domain == "yingjiesheng.com":
            if not re.search(r"/job[-/]\d|/job/\d", path):
                return None
        return domain, meta
    return None


def _decode_bing(url):
    parsed = urlparse(url)
    if "bing.com" not in parsed.netloc or "/ck/a" not in parsed.path:
        return url
    values = parse_qs(parsed.query).get("u", [])
    if not values or not values[0].startswith("a1"):
        return url
    payload = values[0][2:]
    payload += "=" * (-len(payload) % 4)
    try:
        return base64.urlsafe_b64decode(payload).decode("utf-8", errors="replace")
    except Exception:
        return url


def _ddg_links(html):
    found = []
    for href, _ in re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
        href = base.unescape(href)
        if "uddg=" in href:
            values = parse_qs(urlparse(href).query).get("uddg", [])
            if values:
                href = unquote(values[0])
        found.append(href)
    return found


def _bing_links(html):
    found = []
    for href, title in re.findall(r'<h2><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, re.S):
        found.append((_decode_bing(base.unescape(href)), base.strip_html(title)))
    return found


def _json_ld(html):
    for match in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        candidates = data if isinstance(data, list) else [data]
        for item in candidates:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                return item
    return {}


def _detail(html):
    ld = _json_ld(html)
    description = ld.get("description") or ""
    if not description:
        meta = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', html, re.I)
        description = meta.group(1) if meta else ""
    title = ld.get("title") or ""
    if not title:
        og = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', html, re.I)
        title = og.group(1) if og else ""
    company = ((ld.get("hiringOrganization") or {}).get("name")) or ""
    location = ""
    address = ((ld.get("jobLocation") or {}).get("address") or {})
    if isinstance(address, dict):
        location = ", ".join(
            part for part in [address.get("addressLocality"), address.get("addressRegion")] if part
        )
    return {
        "title": base.clean(title),
        "company": base.clean(company),
        "location": base.clean(location),
        "description": base.clean(description),
        "posted_at": ld.get("datePosted"),
        "deadline": ld.get("validThrough"),
    }


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=25, min_interval=1.5, locale="en-US")
    since = (date.today() - timedelta(days=7)).isoformat()
    jobs = []
    seen = set()
    engine_success = 0
    errors = []

    candidates = []
    for domain, (brand, market, location) in DOMAINS.items():
        query = f"site:{domain} {KEYWORDS[domain]} after:{since}"
        engines = [
            ("DuckDuckGo", f"https://html.duckduckgo.com/html/?q={quote_plus(query)}&kl=us-en&df=w", _ddg_links),
            (
                "Bing",
                f"https://www.bing.com/search?q={quote_plus(query)}&count=20&setlang=en-US&cc=US&ensearch=1",
                lambda html: [link for link, _ in _bing_links(html)],
            ),
        ]
        for engine, url, parser in engines:
            try:
                html = client.get(url, retries=1, backoff=(2, 4))
                if "bots use DuckDuckGo" in html or "challenge to confirm" in html:
                    raise base.BlockedError("captcha challenge")
                engine_success += 1
                titles = {link: title for link, title in _bing_links(html)} if engine == "Bing" else {}
            except base.SourceError as exc:
                errors.append(f"{engine}:{domain}: {exc}")
                continue
            for link in parser(html):
                allowed = _allowed(link)
                if not allowed or link in seen:
                    continue
                seen.add(link)
                candidates.append(
                    {
                        "url": link,
                        "domain": allowed[0],
                        "brand": allowed[1][0],
                        "market": allowed[1][1],
                        "location": allowed[1][2],
                        "title": titles.get(link, f"{allowed[1][0]} job listing"),
                        "engine": engine,
                    }
                )

    for candidate in candidates[:10]:
        detail = {}
        try:
            detail_html = client.get(candidate["url"], retries=0)
            detail = _detail(detail_html)
        except base.SourceError:
            detail = {}

        title = detail.get("title") or candidate["title"]
        description = detail.get("description") or f"{candidate['engine']} dork result for {candidate['domain']}"
        location = detail.get("location") or candidate["location"]
        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=title,
                company=detail.get("company") or candidate["brand"],
                location=location,
                market=candidate["market"],
                industry=base.map_industry(title + " " + description),
                function_role=base.map_function(title + " " + description),
                period_category=base.map_period(title),
                intern_type_category=base.map_intern_type(title + " " + description),
                visa_category=base.map_visa(title + " " + description, "L3"),
                lang_category=base.map_lang(title + " " + description),
                apply_url=candidate["url"],
                career_home_url=f"https://{candidate['domain']}",
                jd_snapshot={
                    "intro": description,
                    "responsibilities": base.split_bullets(description),
                    "requirments": [],
                    "preferred": [],
                    "hiringNotice": {
                        "period": detail.get("deadline") or f"최근 7일 ({since} 이후)",
                        "location": location,
                    },
                },
                posted_at=detail.get("posted_at"),
                deadline=detail.get("deadline"),
            )
        )

    if engine_success == 0 and errors:
        raise base.BlockedError("; ".join(errors[:2])[:300])
    print(f"[serp_dork] {engine_success} engine responses, {len(candidates)} links, kept {len(jobs)}")
    return jobs
