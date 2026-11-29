"""Shared helpers for all source adapters.

Every adapter returns a list of jobs in the unified schema consumed by
run_all.py and the single-page frontend.
"""
from __future__ import annotations

import gzip
import http.cookiejar
import json
import random
import re
import shutil
import ssl
import subprocess
import threading
import time
import zlib
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import (
    HTTPCookieProcessor,
    HTTPSHandler,
    Request,
    build_opener,
)

try:
    from curl_cffi import requests as curl_requests
except Exception:  # optional dependency; only the CF-protected adapters need it
    curl_requests = None

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
]

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENTS[0],
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate",
    "Cache-Control": "no-cache",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


class SourceError(Exception):
    """A source returned an unusable response."""


class BlockedError(SourceError):
    """The source refused the request (bot protection, 403, rate limit)."""


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def strip_html(value):
    if not value:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(str(value))
    except Exception:
        return clean(unescape(str(value)))
    return clean(" ".join(parser.parts))


def clean(value):
    if value is None:
        return ""
    value = unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def split_bullets(value):
    """Turn a JD blob into short bullet-like lines."""
    if not value:
        return []
    text = strip_html(value)
    text = re.sub(r"\[[^\]]{1,30}\]", "\n", text)
    parts = re.split(r"[\n\r•·▪◦ㆍ]|(?<=[.!?])\s{2,}", text)
    out = []
    for part in parts:
        item = clean(part).strip(" -–—:|")
        if len(item) >= 4:
            out.append(item[:300])
    return out[:8]


def parse_date(value):
    """Normalize common date representations to YYYY-MM-DD."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return epoch_date(value)
    text = str(value).strip()
    if text.isdigit():
        return epoch_date(int(text))
    match = re.search(r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})", text)
    if match:
        y, m, d = (int(x) for x in match.groups())
        try:
            return datetime(y, m, d).date().isoformat()
        except ValueError:
            return None
    return None


def epoch_date(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number > 10_000_000_000:
        number /= 1000.0
    try:
        return datetime.fromtimestamp(number, tz=timezone.utc).date().isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def map_industry(text):
    hay = (text or "").lower()
    rules = [
        ("logistics", ["물류", "해운", "무역", "운송", "포워딩", "logistics", "shipping", "freight", "customs", "物流", "海运", "贸易"]),
        ("tech", ["it", "소프트웨어", "개발", "테크", "인터넷", "이커머스", "e-commerce", "ecommerce", "software", "engineer", "데이터", "ai", "platform", "앱", "웹", "互联网", "电商", "技术"]),
        ("fmcg", ["화장품", "뷰티", "소비재", "유통", "리테일", "retail", "beauty", "cosmetic", "fmcg", "consumer", "패션", "快消", "美妆", "零售"]),
        ("auto", ["자동차", "모빌리티", "automotive", "mobility", "car", "vehicle", "汽车", "出行"]),
        ("semi", ["반도체", "하드웨어", "semiconductor", "hardware", "electronics", "전자", "반도", "芯片", "半导体"]),
        ("pharma", ["바이오", "제약", "헬스", "의료", "pharma", "biotech", "medical", "health", "医药", "生物"]),
        ("finance", ["금융", "은행", "투자", "회계", "finance", "banking", "accounting", "investment", "증권", "金融", "银行"]),
        ("food", ["식품", "식음료", "f&b", "food", "beverage", "제과", "食品", "饮料"]),
        ("consulting", ["컨설팅", "전략", "consulting", "strategy", "advisory", "咨询"]),
    ]
    for industry, words in rules:
        if any(word in hay for word in words):
            return industry
    return "other"


def map_function(text):
    hay = (text or "").lower()
    rules = [
        ("supply", ["공급망", "물류", "구매", "소싱", "scm", "supply chain", "logistics", "procurement", "sourcing", "供应链", "物流", "采购"]),
        ("marketing", ["마케팅", "브랜드", "홍보", "콘텐츠", "sns", "marketing", "brand", "pr", "social", "市场", "营销", "品牌"]),
        ("tech", ["개발", "엔지니어", "소프트웨어", "데이터", "알고리즘", "developer", "engineer", "software", "data", "ai", "backend", "frontend", "技术", "开发"]),
        ("design", ["디자인", "ux", "ui", "design", "设计"]),
        ("finance", ["재무", "회계", "금융", "투자", "finance", "accounting", "investment", "财务", "金融"]),
        ("hr", ["인사", "채용", "법무", "hr", "recruit", "legal", "人力", "法务"]),
        ("sales", ["영업", "세일즈", "글로벌 비즈니스", "해외영업", "bd", "business development", "sales", "销售", "业务拓展"]),
        ("pm", ["기획", "pm", "전략", "컨설팅", "project", "strategy", "planning", "consult", "项目", "战略"]),
    ]
    for function, words in rules:
        if any(word in hay for word in words):
            return function
    return "other"


def map_lang(text):
    hay = (text or "").lower()
    if re.search(r"topik\s*[56]|topik\s*5|고급 한국어", hay):
        return "ko5"
    if re.search(r"english|영어|global|글로벌|foreign|외국인|bilingual|中英|英语", hay):
        return "en"
    return "ko3"


def map_visa(text, default="L3"):
    hay = (text or "").upper()
    if re.search(r"D-?2", hay):
        return "L1"
    if re.search(r"D-?10|E-?7", hay):
        return "L2"
    if re.search(r"FOREIGN|외국인|GLOBAL TALENT|VISA|비자", hay):
        return "L2"
    return default


def map_period(text):
    hay = (text or "").lower()
    if re.search(r"summer|여름|6월|7월|8월|暑期|하계", hay):
        return "summer"
    if re.search(r"winter|겨울|12월|1월|2월|寒假|동계", hay):
        return "winter"
    return "anytime"


def map_intern_type(text, default="experience"):
    hay = (text or "").lower()
    if re.search(r"채용연계|전환|정규직 전환|conversion|convert|转正", hay):
        return "convert"
    if re.search(r"체험|exploratory|体验", hay):
        return "experience"
    return default


def make_job(
    source,
    source_name,
    title,
    company,
    location,
    market="KR",
    industry="other",
    function_role="other",
    period_category="anytime",
    intern_type_category="experience",
    visa_category="L3",
    lang_category="ko3",
    apply_url="",
    career_home_url="",
    jd_snapshot=None,
    posted_at=None,
    deadline=None,
):
    snapshot = jd_snapshot or {}
    return {
        "source": source,
        "sourceName": source_name,
        "title": clean(title)[:250] or "Untitled role",
        "company": clean(company)[:150] or "Unknown company",
        "location": clean(location)[:200] or "Korea",
        "market": market or "KR",
        "industry": industry or "other",
        "functionRole": function_role or "other",
        "periodCategory": period_category or "anytime",
        "internTypeCategory": intern_type_category or "experience",
        "visaCategory": visa_category or "L3",
        "langCategory": lang_category or "ko3",
        "applyUrl": apply_url or "",
        "careerHomeUrl": career_home_url or "",
        "jdSnapshot": {
            "intro": clean(snapshot.get("intro", ""))[:4000],
            "responsibilities": [clean(x)[:300] for x in (snapshot.get("responsibilities") or [])][:10],
            "requirments": [clean(x)[:300] for x in (snapshot.get("requirments") or snapshot.get("requirements") or [])][:10],
            "preferred": [clean(x)[:300] for x in (snapshot.get("preferred") or [])][:10],
            "hiringNotice": snapshot.get("hiringNotice") or {},
        },
        "postedAt": parse_date(posted_at),
        "deadline": parse_date(deadline),
        "isDemo": False,
    }


class PoliteClient:
    """Sequential HTTP client with per-host spacing and browser-like headers."""
    def __init__(self, min_interval=1.1, jitter=0.5, timeout=20, retries=1):
        self.min_interval = min_interval
        self.jitter = jitter
        self.timeout = timeout
        self.retries = retries
        self._last = {}
        self._lock = threading.Lock()
        self._context = ssl.create_default_context()
        self._jar = http.cookiejar.CookieJar()
        self._opener = build_opener(
            HTTPCookieProcessor(self._jar),
            HTTPSHandler(context=self._context),
        )
        self._agent_index = 0

    def _headers(self, extra=None):
        headers = dict(DEFAULT_HEADERS)
        with self._lock:
            headers["User-Agent"] = USER_AGENTS[self._agent_index % len(USER_AGENTS)]
            self._agent_index += 1
        if extra:
            headers.update({k: v for k, v in extra.items() if v})
        return headers

    def _wait(self, host):
        with self._lock:
            last = self._last.get(host, 0.0)
        delay = max(0.0, last + self.min_interval - time.time())
        time.sleep(delay + random.uniform(0, self.jitter))

    def _read(self, request, host, timeout):
        attempts = 0
        while True:
            try:
                with self._opener.open(request, timeout=timeout or self.timeout) as response:
                    raw = response.read()
                    encoding = response.headers.get("Content-Encoding", "").lower()
                    if encoding == "gzip":
                        raw = gzip.decompress(raw)
                    elif encoding == "deflate":
                        raw = zlib.decompress(raw)
                    charset = response.headers.get_content_charset() or "utf-8"
                    return raw, charset
            except HTTPError as exc:
                if exc.code in (401, 403, 429, 503):
                    raise BlockedError(f"HTTP {exc.code} from {host}") from exc
                if exc.code >= 500 and attempts < self.retries:
                    attempts += 1
                    time.sleep(2.0)
                    continue
                raise SourceError(f"HTTP {exc.code} from {host}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                if attempts < self.retries:
                    attempts += 1
                    time.sleep(2.0)
                    continue
                raise SourceError(f"network error for {host}: {exc}") from exc
            finally:
                with self._lock:
                    self._last[host] = time.time()

    @staticmethod
    def _decode(raw, charset):
        try:
            return raw.decode(charset, errors="replace")
        except LookupError:
            return raw.decode("utf-8", errors="replace")

    def _request_headers(self, headers, referer):
        extra = dict(headers or {})
        if referer:
            extra.setdefault("Referer", referer)
        return self._headers(extra)

    def get(self, url, headers=None, referer=None, timeout=None):
        host = urlparse(url).netloc
        self._wait(host)
        request = Request(url, headers=self._request_headers(headers, referer))
        raw, charset = self._read(request, host, timeout)
        return self._decode(raw, charset)

    def get_bytes(self, url, headers=None, referer=None, timeout=None):
        host = urlparse(url).netloc
        self._wait(host)
        request = Request(url, headers=self._request_headers(headers, referer))
        raw, _ = self._read(request, host, timeout)
        return raw

    def post_json(self, url, payload, headers=None, referer=None, timeout=None):
        host = urlparse(url).netloc
        self._wait(host)
        extra = {
            "Content-Type": "application/json;charset=UTF-8",
            "Accept": "application/json, text/plain, */*",
        }
        extra.update(headers or {})
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(
            url,
            data=body,
            headers=self._request_headers(extra, referer),
            method="POST",
        )
        raw, charset = self._read(request, host, timeout)
        text = self._decode(raw, charset)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise SourceError(f"invalid JSON from {host}") from exc

    def cookie(self, name):
        for cookie in self._jar:
            if cookie.name == name:
                return cookie.value
        return ""

    def get_json(self, url, headers=None, referer=None):
        text = self.get(url, headers=headers, referer=referer)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise SourceError(f"invalid JSON from {urlparse(url).netloc}") from exc

    def curl_get(self, url, referer=None, timeout=None):
        """Fallback for hosts that reject Python TLS but allow curl."""
        curl = shutil.which("curl")
        if not curl:
            raise BlockedError("curl fallback unavailable")
        host = urlparse(url).netloc
        self._wait(host)
        cmd = [
            curl, "-sL", "--compressed",
            "--max-time", str(timeout or self.timeout),
            "-A", USER_AGENTS[0],
            "-H", "Accept: text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "-H", "Accept-Language: ko-KR,ko;q=0.9,en;q=0.8",
        ]
        if referer:
            cmd += ["-H", f"Referer: {referer}"]
        cmd.append(url)
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=(timeout or self.timeout) + 8)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise SourceError(f"curl fallback failed for {host}: {exc}") from exc
        text = proc.stdout.decode("utf-8", errors="replace")
        if proc.returncode != 0 and not text:
            raise SourceError(f"curl exit {proc.returncode} for {host}")
        return text


BROWSER_HEADERS = {
    "User-Agent": USER_AGENTS[0],
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "sec-ch-ua": '"Chromium";v="126", "Google Chrome";v="126", "Not-A.Brand";v="99"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "Cache-Control": "max-age=0",
}


class BrowserSession:
    """curl_cffi client with a real Chrome TLS/HTTP2 fingerprint.

    Used for Cloudflare-protected sources. Retries use exponential backoff.
    """

    def __init__(self, impersonate="chrome", timeout=30, min_interval=1.2, locale="ko-KR"):
        if curl_requests is None:
            raise SourceError("curl_cffi is required for this source")
        self.session = curl_requests.Session(impersonate=impersonate)
        self.timeout = timeout
        self.min_interval = min_interval
        self.locale = locale
        self._last = {}
        self._lock = threading.Lock()

    def _wait(self, host):
        with self._lock:
            last = self._last.get(host, 0.0)
        delay = max(0.0, last + self.min_interval - time.time())
        time.sleep(delay + random.uniform(0, 0.4))

    def _browser_headers(self, headers=None, referer=None):
        merged = dict(BROWSER_HEADERS)
        if self.locale.startswith("ko"):
            merged["Accept-Language"] = "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7"
        elif self.locale.startswith("zh"):
            merged["Accept-Language"] = "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"
        else:
            merged["Accept-Language"] = "en-US,en;q=0.9"
        if referer:
            merged["Referer"] = referer
        if headers:
            merged.update(headers)
        return merged

    def cookie(self, name):
        try:
            return self.session.cookies.get(name) or ""
        except Exception:
            return ""

    def get_bytes(self, url, headers=None, referer=None, retries=1):
        host = urlparse(url).netloc
        merged = self._browser_headers(headers, referer)
        last_error = None
        for attempt in range(retries + 1):
            self._wait(host)
            with self._lock:
                self._last[host] = time.time()
            try:
                response = self.session.get(
                    url,
                    headers=merged,
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                last_error = exc
            else:
                if response.status_code in (403, 429, 503):
                    last_error = BlockedError(f"HTTP {response.status_code} from {host}")
                elif response.status_code >= 400:
                    raise SourceError(f"HTTP {response.status_code} from {host}")
                else:
                    return response.content
            if attempt < retries:
                time.sleep(2)
        if isinstance(last_error, BlockedError):
            raise last_error
        raise SourceError(f"network error for {host}: {last_error}")

    def get(self, url, headers=None, retries=2, backoff=(2, 5), referer=None):
        host = urlparse(url).netloc
        merged = self._browser_headers(headers, referer)

        last_error = None
        for attempt in range(retries + 1):
            self._wait(host)
            with self._lock:
                self._last[host] = time.time()
            try:
                response = self.session.get(
                    url,
                    headers=merged,
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                last_error = exc
            else:
                if response.status_code in (403, 429, 503):
                    last_error = BlockedError(f"HTTP {response.status_code} from {host}")
                elif response.status_code >= 400:
                    raise SourceError(f"HTTP {response.status_code} from {host}")
                else:
                    return response.text
            if attempt < retries:
                wait = backoff[min(attempt, len(backoff) - 1)]
                time.sleep(wait)
            with self._lock:
                self._last[host] = time.time()

        if isinstance(last_error, BlockedError):
            raise last_error
        raise SourceError(f"network error for {host}: {last_error}")

    def post_json(self, url, payload, headers=None, referer=None, retries=1, backoff=(2, 4)):
        host = urlparse(url).netloc
        merged = self._browser_headers(headers, referer)
        merged.setdefault("Content-Type", "application/json;charset=UTF-8")
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        last_error = None
        for attempt in range(retries + 1):
            self._wait(host)
            with self._lock:
                self._last[host] = time.time()
            try:
                response = self.session.post(
                    url,
                    data=body,
                    headers=merged,
                    timeout=self.timeout,
                    allow_redirects=True,
                )
            except Exception as exc:
                last_error = exc
            else:
                if response.status_code in (403, 429, 503):
                    last_error = BlockedError(f"HTTP {response.status_code} from {host}")
                elif response.status_code >= 400:
                    raise SourceError(f"HTTP {response.status_code} from {host}")
                else:
                    try:
                        return response.json()
                    except Exception as exc:
                        raise SourceError(f"invalid JSON from {host}") from exc
            if attempt < retries:
                time.sleep(backoff[min(attempt, len(backoff) - 1)])
        if isinstance(last_error, BlockedError):
            raise last_error
        raise SourceError(f"network error for {host}: {last_error}")


def truncate(text, limit=600):
    text = clean(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
