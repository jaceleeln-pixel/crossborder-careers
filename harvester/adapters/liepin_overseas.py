"""Liepin (猎聘) overseas-returnee / Korean-bilingual adapter.

Uses Liepin's public PC search API. The endpoint accepts anonymous traffic
but requires the session cookie plus a matching XSRF token, so the adapter
first loads the search page and reuses that cookie jar. Detail pages are
static HTML and carry the full JD.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from datetime import date, datetime, timedelta
from urllib.parse import quote

from . import base

SOURCE = "liepin_overseas"
SOURCE_NAME = "猎聘·海归专区"
HOME = "https://www.liepin.com"
SEARCH_PAGE = HOME + "/zhaopin/?key={kw}"
API = "https://api-c.liepin.com/api/com.liepin.searchfront4c.pc-search-job"
KEYWORDS = ["韩语", "韩国市场", "跨境电商", "海外市场", "海归"]
MAX_DETAIL_PAGES = 12
MAX_AGE_DAYS = 120

ROLE_HINTS = [
    "实习", "运营", "市场", "营销", "销售", "外贸", "跨境", "采购", "供应链",
    "物流", "本地化", "管培", "产品", "项目", "商务", "海外", "国际",
    "内容", "电商", "品牌", "人力", "韩国", "韩语", "朝鲜语", "bd",
]
BLOCK_TITLE = [
    "操作工", "普工", "技工", "工人", "车间", "生产", "加工", "组装",
    "质检", "司机", "保安", "厨师", "服务员", "工程师", "技术员", "研发",
    "质量", "品质", "设备", "机械", "电气", "售后", "维修", "注塑", "模具",
    "经理", "总监", "负责人", "主管", "专家", "首席", "资深", "高级",
    "学校", "学院", "幼儿园", "培训", "助教", "教师", "老师", "体育", "小学", "中学",
]
BLOCK_COMPANY = ["学校", "学院", "幼儿园", "培训中心", "教育科技"]
OK_EXPERIENCE = {"不限", "1年以下", "1-3年", "在校/应届", "应届生", "无经验", "经验不限"}
OK_EDUCATION = {"不限", "本科", "硕士", "博士", "统招本科", "本科及以上", "硕士及以上"}
OK_CITIES = {
    "北京", "上海", "深圳", "广州", "杭州", "成都", "南京", "苏州", "武汉",
    "西安", "厦门", "青岛", "天津", "重庆", "长沙", "合肥", "远程", "全国",
}


def _payload(keyword):
    seed = hashlib.md5(f"{keyword}-{time.time()}".encode("utf-8")).hexdigest()
    return {
        "data": {
            "mainSearchPcConditionForm": {
                "city": "410",
                "dq": "410",
                "pubTime": "",
                "currentPage": 0,
                "pageSize": 40,
                "key": keyword,
                "suggestTag": "",
                "workYearCode": "0",
                "compId": "",
                "compName": "",
                "compTag": "",
                "industry": "",
                "salary": "",
                "jobKind": "",
                "compScale": "",
                "compKind": "",
                "compStage": "",
                "eduLevel": "",
                "hrActiveTimeCode": "",
            },
            "passThroughForm": {
                "scene": "input",
                "skId": "",
                "fkId": "",
                "ckId": seed,
            },
        }
    }


def _salary_ok(salary):
    match = re.search(r"(\d+)\s*-\s*(\d+)\s*k", str(salary or "").lower())
    if match and int(match.group(1)) >= 25:
        return False
    return True


def _is_relevant(title, company, experience, education, location, salary):
    lowered = (title or "").lower()
    if any(word in lowered for word in BLOCK_TITLE):
        return False
    if any(word in (company or "") for word in BLOCK_COMPANY):
        return False
    if experience and experience not in OK_EXPERIENCE:
        return False
    if education and education not in OK_EDUCATION:
        return False
    city = (location or "").split("-")[0].strip()
    if city and city not in OK_CITIES:
        return False
    if not _salary_ok(salary):
        return False
    return any(word in lowered for word in ROLE_HINTS)


def _priority(candidate):
    title = candidate["title"]
    score = 0
    if "实习" in title:
        score += 5
    if any(word in title for word in ("运营", "市场", "营销", "跨境", "海外", "国际", "电商", "品牌", "供应链", "采购")):
        score += 3
    if "翻译" in title:
        score -= 3
    return score


def _posted_at(value):
    text = str(value or "")
    if len(text) >= 8 and text[:8].isdigit():
        try:
            return datetime.strptime(text[:8], "%Y%m%d").date().isoformat()
        except ValueError:
            return None
    return base.parse_date(text)


def _is_fresh(value):
    posted = _posted_at(value)
    if not posted:
        return True
    try:
        return date.fromisoformat(posted) >= date.today() - timedelta(days=MAX_AGE_DAYS)
    except ValueError:
        return True


def _search(client, keyword, referer, xsrf):
    headers = {
        "X-Client-Type": "web",
        "X-Fscp-Version": "1.1",
        "X-Fscp-Fe-Version": "6.0",
        "X-Requested-With": "XMLHttpRequest",
        "X-XSRF-TOKEN": xsrf,
        "X-Fscp-Trace-Id": uuid.uuid4().hex,
        "X-Client-Request-Id": uuid.uuid4().hex,
        "Origin": HOME,
        "X-Fscp-Std-Info": '{"client_id": "40108"}',
        "X-Fscp-Bi-Stat": json.dumps({"location": referer}, ensure_ascii=False),
    }
    response = client.post_json(API, _payload(keyword), headers=headers, referer=referer)
    if response.get("flag") != 1:
        raise base.SourceError(f"search rejected: {response.get('msg') or response.get('code')}")
    payload = (response.get("data") or {}).get("data") or {}
    return payload.get("jobCardList") or []


def _detail_jd(client, link, referer):
    html = client.get(link, referer=referer)
    match = re.search(
        r'data-selector="job-intro-content"[^>]*>(.*?)</dd>', html, re.S
    )
    if match:
        return base.strip_html(match.group(1))
    match = re.search(r'"description":"((?:[^"\\]|\\.)*)"', html)
    if match:
        try:
            return base.clean(json.loads(f'"{match.group(1)}"'))
        except json.JSONDecodeError:
            return base.clean(match.group(1))
    return ""


def _split_jd(text):
    parts = re.split(r"(?:任职要求|岗位要求|职位要求|任职资格)", text, maxsplit=1)
    intro = re.sub(r"^\s*(?:岗位职责|工作职责|职位描述)[:：]?\s*", "", parts[0])
    rest = parts[1] if len(parts) > 1 else ""
    preferred = ""
    for marker in ("加分项", "优先条件", "优先考虑", "优先录取"):
        if marker in rest:
            rest, preferred = rest.split(marker, 1)
            break
    return intro, rest, preferred


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=30, min_interval=1.4, locale="zh-CN")
    jobs = []
    seen = set()
    errors = []

    first_keyword = KEYWORDS[0]
    landing = SEARCH_PAGE.format(kw=quote(first_keyword))
    try:
        client.get(landing, referer=HOME + "/")
        xsrf = client.cookie("XSRF-TOKEN")
        if not xsrf:
            raise base.SourceError("missing XSRF cookie")
    except base.SourceError as exc:
        raise base.BlockedError(f"session bootstrap failed: {exc}") from exc

    candidates = []
    for keyword in KEYWORDS:
        referer = SEARCH_PAGE.format(kw=quote(keyword))
        try:
            cards = _search(client, keyword, referer, xsrf)
        except base.SourceError as exc:
            errors.append(f"{keyword}: {exc}")
            continue
        added = 0
        for card in cards:
            job = card.get("job") or {}
            comp = (card.get("comp") or {}).get("compName") or ""
            title = job.get("title") or ""
            experience = job.get("requireWorkYears") or ""
            if not title or not job.get("link"):
                continue
            education = job.get("requireEduLevel") or ""
            if not _is_relevant(
                title, comp, experience, education, job.get("dq") or "", job.get("salary") or ""
            ):
                continue
            if not _is_fresh(job.get("refreshTime")):
                continue
            job_id = job.get("jobId") or job.get("link")
            if job_id in seen:
                continue
            seen.add(job_id)
            candidates.append(
                {
                    "title": title,
                    "company": comp,
                    "location": job.get("dq") or "China",
                    "salary": job.get("salary") or "",
                    "education": job.get("requireEduLevel") or "",
                    "experience": experience,
                    "link": job.get("link"),
                    "refresh": job.get("refreshTime"),
                    "keyword": keyword,
                }
            )
            added += 1
        print(f"[liepin_overseas] {keyword}: {added} relevant listings")

    if not candidates and errors:
        raise base.BlockedError("; ".join(errors[:2])[:300])

    candidates.sort(key=_priority, reverse=True)

    for candidate in candidates[:MAX_DETAIL_PAGES]:
        referer = SEARCH_PAGE.format(kw=quote(candidate["keyword"]))
        jd = ""
        try:
            jd = _detail_jd(client, candidate["link"], referer)
        except base.SourceError:
            jd = ""
        intro, requirements, preferred = _split_jd(jd)
        if not intro:
            intro = (
                f"{candidate['company']} 招聘 {candidate['title']}，工作地点 "
                f"{candidate['location']}，薪资 {candidate['salary'] or '面议'}。"
            )
        notice = {}
        if candidate["salary"]:
            notice["salary"] = candidate["salary"]
        if candidate["education"]:
            notice["education"] = candidate["education"]
        if candidate["experience"]:
            notice["experience"] = candidate["experience"]
        notice["location"] = candidate["location"]
        notice["applyVia"] = "猎聘在线投递"
        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=candidate["title"],
                company=candidate["company"] or "猎聘企业",
                location=candidate["location"],
                market="china",
                industry=base.map_industry(f"{candidate['title']} {intro}"),
                function_role=base.map_function(f"{candidate['title']} {intro}"),
                period_category=base.map_period(f"{candidate['title']} {intro}"),
                intern_type_category=base.map_intern_type(f"{candidate['title']} {intro}"),
                visa_category="china_free",
                lang_category="zh_native",
                apply_url=candidate["link"],
                career_home_url=HOME,
                jd_snapshot={
                    "intro": intro,
                    "responsibilities": base.split_bullets(intro),
                    "requirments": base.split_bullets(requirements),
                    "preferred": base.split_bullets(preferred),
                    "hiringNotice": notice,
                },
                posted_at=candidate["refresh"],
                deadline=None,
            )
        )

    print(f"[liepin_overseas] {len(candidates)} relevant listings, kept {len(jobs)}")
    return jobs
