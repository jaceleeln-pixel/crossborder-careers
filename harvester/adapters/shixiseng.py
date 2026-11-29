"""Shixiseng (实习僧) adapter for the China track.

The public search page is server-rendered but masks some glyphs with a
private-use-area webfont. We download that font, read its cmap/glyph names,
and translate the PUA code points back to real characters. Each kept listing
is then opened so the JD snapshot comes from the detail page.
"""
from __future__ import annotations

import json
import re
import struct
import zlib
from urllib.parse import quote

from . import base

SOURCE = "shixiseng"
SOURCE_NAME = "实习僧"
HOME = "https://www.shixiseng.com"
SEARCH_URL = HOME + "/interns?keyword={kw}&page=1&type=intern"
FONT_URL = HOME + "/interns/iconfonts/file"
KEYWORDS = ["韩国", "韩语", "海外市场", "跨境出海", "跨境供应链"]
MAX_DETAIL_PAGES = 18
PUA = range(0xE000, 0xF8FF + 1)


class FontDecoder:
    """Translate 实习僧's PUA-obfuscated text using the live webfont."""

    def __init__(self, client):
        self.mapping = {}
        try:
            data = client.get_bytes(FONT_URL, referer=HOME + "/interns")
            self.mapping = _woff_pua_map(data)
        except (base.SourceError, struct.error, zlib.error):
            self.mapping = {}

    def decode(self, value):
        text = base.unescape(base.unescape(value or ""))
        out = []
        for char in text:
            code = ord(char)
            if code in self.mapping:
                out.append(self.mapping[code])
            elif code in PUA:
                continue
            else:
                out.append(char)
        return base.clean("".join(out))


def _woff_pua_map(data):
    if not data or data[:4] != b"wOFF":
        return {}
    num_tables = struct.unpack_from(">H", data, 12)[0]
    tables = {}
    for index in range(num_tables):
        offset = 44 + index * 20
        tag, table_offset, compressed, original = struct.unpack_from(">4sIII", data, offset)
        raw = data[table_offset : table_offset + compressed]
        if compressed < original:
            raw = zlib.decompress(raw)
        tables[tag.decode("ascii", errors="ignore")] = raw
    if "cmap" not in tables or "post" not in tables:
        return {}

    names = _post_glyph_names(tables["post"])
    cmap = tables["cmap"]
    subtables = struct.unpack_from(">H", cmap, 2)[0]
    mapping = {}
    for index in range(subtables):
        platform, encoding, offset = struct.unpack_from(">HHI", cmap, 4 + index * 8)
        if encoding != 3 and platform != 0:
            continue
        if struct.unpack_from(">H", cmap, offset)[0] != 4:
            continue
        for char_code, glyph_id in _cmap_format4(cmap, offset).items():
            if char_code not in PUA:
                continue
            name = names.get(glyph_id, "")
            match = re.fullmatch(r"uni([0-9A-Fa-f]{4,6})", name) or re.fullmatch(
                r"u([0-9A-Fa-f]{4,6})", name
            )
            if match:
                try:
                    mapping[char_code] = chr(int(match.group(1), 16))
                except ValueError:
                    continue
    return mapping


def _cmap_format4(cmap, offset):
    seg_count = struct.unpack_from(">H", cmap, offset + 6)[0] // 2
    ends_at = offset + 14
    starts_at = ends_at + seg_count * 2 + 2
    deltas_at = starts_at + seg_count * 2
    ranges_at = deltas_at + seg_count * 2
    result = {}
    for index in range(seg_count):
        end = struct.unpack_from(">H", cmap, ends_at + index * 2)[0]
        start = struct.unpack_from(">H", cmap, starts_at + index * 2)[0]
        delta = struct.unpack_from(">h", cmap, deltas_at + index * 2)[0]
        range_offset = struct.unpack_from(">H", cmap, ranges_at + index * 2)[0]
        for code in range(start, end + 1):
            if code == 0xFFFF:
                continue
            if range_offset == 0:
                glyph = (code + delta) & 0xFFFF
            else:
                glyph_at = ranges_at + index * 2 + range_offset + (code - start) * 2
                if glyph_at + 2 > len(cmap):
                    continue
                glyph = struct.unpack_from(">H", cmap, glyph_at)[0]
                if glyph:
                    glyph = (glyph + delta) & 0xFFFF
            if glyph:
                result[code] = glyph
    return result


def _post_glyph_names(post):
    if len(post) < 34 or struct.unpack_from(">I", post, 0)[0] != 0x00020000:
        return {}
    glyph_count = struct.unpack_from(">H", post, 32)[0]
    cursor = 34
    indices = struct.unpack_from(">" + "H" * glyph_count, post, cursor)
    cursor += glyph_count * 2
    extra = []
    while cursor < len(post):
        length = post[cursor]
        extra.append(post[cursor + 1 : cursor + 1 + length].decode("ascii", errors="ignore"))
        cursor += 1 + length
    names = {}
    for glyph_id, name_index in enumerate(indices):
        if name_index >= 258:
            offset = name_index - 258
            if offset < len(extra):
                names[glyph_id] = extra[offset]
    return names


def _first(pattern, text, default=""):
    match = re.search(pattern, text, re.S)
    return base.clean(match.group(1)) if match else default


def _cards(html):
    for block in html.split('data-intern-id="')[1:]:
        uuid = block.split('"', 1)[0]
        if not uuid.startswith("inn_"):
            continue
        chunk = block.split('data-intern-id="')[0]
        title = _first(r'<a href="https://www\.shixiseng\.com/intern/' + re.escape(uuid) + r'[^"]*"[^>]*title="([^"]*)"', chunk)
        yield {
            "uuid": uuid,
            "title": title,
            "salary": _first(r'<span class="day[^"]*"[^>]*>(.*?)</span>', chunk),
            "city": _first(r'<span class="city[^"]*"[^>]*>(.*?)</span>', chunk),
            "days": _first(r'<span class="font"[^>]*>([^<]*天/周)</span>', chunk),
            "months": _first(r'<span class="font"[^>]*>([^<]*个月)</span>', chunk),
            "company": _first(r'intern-detail__company.*?<a title="([^"]*)"', chunk),
            "industry": _first(r'intern-detail__company.*?<span class="ellipsis"[^>]*>([^<]+)</span>', chunk),
        }


def _detail(client, uuid, referer):
    url = f"{HOME}/intern/{uuid}"
    html = client.get(url, referer=referer)
    fields = {}
    for name in (
        "iname",
        "info",
        "salary_desc",
        "city",
        "cname",
        "degree",
        "day",
        "month",
        "endtime",
        "refresh",
        "address",
        "is_part_job",
    ):
        match = re.search(r"\." + name + r'=("(?:[^"\\]|\\.)*")', html)
        if not match:
            continue
        try:
            fields[name] = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
    for name in ("day", "month"):
        match = re.search(r"\." + name + r"=(\d+)", html)
        if match:
            fields[name] = match.group(1)
    return fields


def _split_jd(info):
    intro = re.split(r"(?:职位要求|任职要求|岗位要求|任职资格)", info, maxsplit=1)[0]
    requirement = re.split(r"(?:职位要求|任职要求|岗位要求|任职资格)", info, maxsplit=1)
    requirements = requirement[1] if len(requirement) > 1 else ""
    preferred = ""
    for marker in ("加分项", "优先条件", "优先考虑"):
        if marker in requirements:
            requirements, preferred = requirements.split(marker, 1)
            break
    return intro, requirements, preferred


def fetch():
    client = base.BrowserSession(impersonate="chrome", timeout=30, min_interval=1.2, locale="zh-CN")
    decoder = FontDecoder(client)
    candidates = []
    seen = set()
    errors = []

    for keyword in KEYWORDS:
        url = SEARCH_URL.format(kw=quote(keyword))
        try:
            html = client.get(url, referer=HOME + "/interns")
        except base.SourceError as exc:
            errors.append(f"{keyword}: {exc}")
            continue
        count = 0
        for card in _cards(html):
            if card["uuid"] in seen:
                continue
            seen.add(card["uuid"])
            card["decodedTitle"] = decoder.decode(card["title"])
            card["decodedSalary"] = decoder.decode(card["salary"])
            card["decodedDays"] = decoder.decode(card["days"])
            card["decodedMonths"] = decoder.decode(card["months"])
            card["keyword"] = keyword
            candidates.append(card)
            count += 1
        print(f"[shixiseng] {keyword}: {count} new listings")

    if not candidates and errors:
        raise base.BlockedError("; ".join(errors[:2])[:300])

    jobs = []
    for card in candidates[:MAX_DETAIL_PAGES]:
        referer = SEARCH_URL.format(kw=quote(card["keyword"]))
        detail = {}
        try:
            detail = _detail(client, card["uuid"], referer)
        except base.SourceError:
            detail = {}
        title = decoder.decode(detail.get("iname") or card["decodedTitle"])
        company = decoder.decode(detail.get("cname") or card["company"]) or "实习僧企业"
        city = decoder.decode(detail.get("city") or card["city"]) or "China"
        salary = decoder.decode(detail.get("salary_desc") or card["decodedSalary"])
        days = decoder.decode(str(detail.get("day") or "")) or card["decodedDays"]
        months = decoder.decode(str(detail.get("month") or "")) or card["decodedMonths"]
        degree = decoder.decode(str(detail.get("degree") or ""))
        info = detail.get("info") or ""
        intro, requirements, preferred = _split_jd(info)
        posted = detail.get("refresh") or ""
        if not intro:
            intro = (
                f"{company} 在 {city} 招聘 {title}。实习薪资 {salary or '面议'}，"
                f"每周 {days or '面议'}，周期 {months or '面议'}。"
            )
        notice = {}
        if salary:
            notice["stipend"] = salary
        if months:
            notice["duration"] = months if "个月" in months else f"{months}个月"
        if days:
            notice["daysPerWeek"] = days if "天" in days else f"{days}天/周"
        if degree:
            notice["degree"] = degree
        if city:
            notice["location"] = city
        notice["applyVia"] = "实习僧在线投递"
        jobs.append(
            base.make_job(
                SOURCE,
                SOURCE_NAME,
                title=title or "实习僧岗位",
                company=company,
                location=city,
                market="china",
                industry=base.map_industry(f"{title} {company} {card['industry']} {intro}"),
                function_role=base.map_function(f"{title} {intro}"),
                period_category=base.map_period(f"{title} {intro}"),
                intern_type_category=base.map_intern_type(f"{title} {intro}"),
                visa_category="china_free",
                lang_category="zh_native",
                apply_url=f"{HOME}/intern/{card['uuid']}",
                career_home_url=HOME,
                jd_snapshot={
                    "intro": intro,
                    "responsibilities": base.split_bullets(intro),
                    "requirments": base.split_bullets(requirements),
                    "preferred": base.split_bullets(preferred),
                    "hiringNotice": notice,
                },
                posted_at=posted,
                deadline=None,
            )
        )

    print(f"[shixiseng] {len(candidates)} unique listings, kept {len(jobs)}")
    return jobs
