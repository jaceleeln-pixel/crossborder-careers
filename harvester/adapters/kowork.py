"""KOWORK adapter — foreigner-only Korean job board.

KOWORK server-renders its postings into the RSC payload embedded in the home
page. We extract the posting objects from that payload instead of relying on
the (unstable) visual card markup.
"""
from __future__ import annotations

import json
import re

from . import base

SOURCE = "kowork"
SOURCE_NAME = "KOWORK"
URLS = [
    "https://kowork.kr/en",
    "https://kowork.kr/en?keyword=marketing",
    "https://kowork.kr/en?keyword=english%20teaching",
    "https://kowork.kr/en/part-time",
]


def _decode(raw):
    try:
        return json.loads('"' + raw + '"')
    except json.JSONDecodeError:
        return raw.replace('\\"', '"').replace("\\/", "/")


def _truthy(value):
    return str(value).lower() == "true"


def fetch():
    client = base.PoliteClient(min_interval=1.3)
    jobs = []
    seen = set()

    for url in URLS:
        try:
            html = client.get(url, referer="https://kowork.kr/")
        except base.SourceError:
            continue
        text = html.replace('\\"', '"')
        chunks = text.split('"postingId":')[1:]

        for chunk in chunks:
            id_match = re.match(r"\s*(\d+)", chunk)
            if not id_match:
                continue
            posting_id = id_match.group(1)
            if posting_id in seen:
                continue
            title_match = re.search(r'"title":"((?:[^"\\]|\\.)*)"', chunk)
            company_match = re.search(r'"companyName":"((?:[^"\\]|\\.)*)"', chunk)
            if not title_match or not company_match:
                continue
            seen.add(posting_id)

            title = base.clean(_decode(title_match.group(1)))
            company = base.clean(_decode(company_match.group(1)))
            if not title or len(title) < 3:
                continue

            deadline_match = re.search(r'"deadline":(\d{10,13})', chunk)
            always_match = re.search(r'"isAlwaysRecruiting":(true|false)', chunk)
            e7_match = re.search(r'"isE7VisaSupported":(true|false)', chunk)
            published_match = re.search(r'"publishedAt":(\d{10,13})', chunk)
            deadline = None if always_match and _truthy(always_match.group(1)) else (
                deadline_match.group(1) if deadline_match else None
            )
            posted = published_match.group(1) if published_match else None
            e7 = bool(e7_match and _truthy(e7_match.group(1)))

            english_ratio = sum(1 for ch in title if ch.isascii() and ch.isalpha()) / max(1, len(title))
            jobs.append(
                base.make_job(
                    SOURCE,
                    SOURCE_NAME,
                    title=title,
                    company=company,
                    location="Korea",
                    market="KR",
                    industry=base.map_industry(title),
                    function_role=base.map_function(title),
                    period_category=base.map_period(title),
                    intern_type_category=base.map_intern_type(title, "convert"),
                    visa_category="L2",
                    lang_category="en" if english_ratio > 0.5 else "ko3",
                    apply_url=f"https://kowork.kr/post/{posting_id}",
                    career_home_url="https://kowork.kr/en",
                    jd_snapshot={
                        "intro": f"{title} — {company}. KOWORK 외국인 전용 공고.",
                        "responsibilities": [],
                        "requirments": [],
                        "preferred": [],
                        "hiringNotice": {
                            "period": "채용 시 마감" if deadline is None else "",
                            "visa": "E-7 지원 가능" if e7 else "D-10 / E-7 협의",
                            "location": "Korea",
                        },
                    },
                    posted_at=posted,
                    deadline=deadline,
                )
            )
            if len(jobs) >= 24:
                break
        if len(jobs) >= 24:
            break

    print(f"[kowork] parsed {len(jobs)} foreigner-only postings")
    return jobs
