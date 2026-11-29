#!/usr/bin/env python3
"""Keyword-rule enrichment for harvested job records.

The tagger runs with no external NLP dependency. All Korean keyword lists are
defined here so the rules are self-contained and reviewable.

Categories produced:
  visaCategory / visaCatgory: d2_full | d2_intl | d10_e7 | china_free | blocked
  langCategory: english | topik4 | topik56 | zh_native | korean_fluent | unknown
  periodCategory: summer | winter | in-semester | six-month | full-time
  internTypeCategory: experiential | conversation-track
  functionRole: marketing | supply | sales | tech | pm | finance | design | hr | other
  matchScore: 0-100 (visa 30 + language 30 + function 25 + background 15)
  remoteFriendly: bool (远程 / 居家 / Remote / 원격 / 재택)
  gradWindow: e.g. "2026–2028届" inferred from graduation-year copy
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JOBS_PATH = PROJECT_ROOT / "jobs_data.json"

WEIGHTS = {"visa": 30, "language": 30, "function": 25, "background": 15}

# ---------------------------------------------------------------------------
# Visa rules
# ---------------------------------------------------------------------------
VISA_D2 = ["d-2", "d2", "디-2", "디투", "d2 비자", "d-2 비자"]
VISA_D10 = ["d-10", "d10", "디-10", "디텐", "d10 비자"]
VISA_E7 = ["e-7", "e7", "이세븐", "이-7", "e7 비자", "e-7 비자"]

FOREIGN_STUDENT = [
    "외국인 유학생", "외국인유학생", "유학생 인턴", "유학생인턴",
    "외국인 인턴", "외국인인턴", "재한 외국인", "재한외국인",
    "글로벌 인재", "글로벌인재", "해외 인재", "해외인재",
    "외국인 채용", "외국인 지원 가능", "외국인 지원 우대",
    "foreign student", "international student", "global talent",
]

WORK_PERMIT = [
    "시간제취업 허가", "시간제 취업허가", "시간제 취업 허가", "시간제취업허가",
    "방학 중 시간제취업", "학기 중 시간제취업", "아르바이트 허가",
    "체류 허가", "취업 허가", "시간제 근로", "주 25시간", "주25시간",
    "part-time work permit", "work permit", "시간제",
]

VISA_SPONSOR = [
    "비자 스폰서", "비자 스폰서십", "비자 지원", "비자 발급", "비자 후원",
    "취업비자 지원", "취업 비자", "e-7 스폰서", "e-7 스폰서십",
    "비자 서포트", "visa sponsorship", "visa support", "sponsor visa",
    "e-7 sponsorship",
]

CHINA_SIGNAL = [
    "중국어", "중국 시장", "중화권", "중국 유학생", "중국인", "중국어 가능",
    "중국어 우대", "중국어 능통", "중국어 모국어", "중국 출신", "중국 교환",
    "중국어 통역", "중국어 번역", "중화권 경험", "중국 시장 이해",
    "중국어 마케팅", "중국", "차이나", "대만", "홍콩",
    "chinese", "mandarin", "china market", "china", "native chinese",
    "中文", "汉语", "普通话", "中国", "中国市场", "中国留学生", "华人",
    "中文优先", "中文流利", "中文母语", "中文市场", "hsk",
]

FOREIGN_COMPANY = [
    "외국계", "외국인투자", "외국인 투자", "foreign-invested", "foreign invested",
    "multinational", "mnc", "global company", "글로벌 기업", "글로벌기업",
    "cross-border", "cross border", "해외 기업", "해외기업", "overseas company",
    "foreign company", "글로벌 비즈니스", "international company",
    "중국 시장", "중화권", "해외 사업", "글로벌 사업",
    "글로벌", "global", "해외", "overseas", "international", "외국", "foreign",
]
VACATION_SIGNAL = [
    "방학", "여름방학", "겨울방학", "vacation", "summer break", "winter break",
    "여름", "하계", "겨울", "동계", "summer", "winter",
]
PART_TIME_SIGNAL = [
    "시간제", "파트타임", "part-time", "part time", "주 25시간", "주25시간",
    "아르바이트", "단시간", "단기 근로",
]

INTERN_TITLE = [
    "인턴", "intern", "internship", "인턴십", "체험형", "채용연계형",
    "채용 연계형", "实习", "实习生",
]
INTERN_BODY = [
    "인턴 모집", "인턴 채용", "인턴십 모집", "체험형 인턴", "채용연계형 인턴",
    "채용 연계형 인턴", "internship program", "intern position",
    "summer internship", "winter internship",
]
CONTRACT_TERMS = [
    "계약직", "contract", "fixed-term", "fixed term", "temporary", "기간제",
    "1년 계약", "6개월 계약", "파견", "freelance", "프리랜서", "단기 계약",
]
FULLTIME_TERMS = [
    "정규직", "full-time", "full time", "permanent", "regular", "공채",
    "신입", "경력", "정규", "채용",
]
FULLTIME_BODY = [
    "정규직", "full-time", "full time", "permanent", "공채", "신입사원", "경력직",
]

RED_FLAGS = [
    # 완료/필한 병역
    "병역필", "병역 필", "병역필자", "군필", "군 필", "군필자",
    "병역을 필한", "병역 이행", "병역의무 이행", "병역의무를 이행",
    "병역 마친", "병역 완료", "병역의무 완료", "군 복무 완료", "군복무 완료",
    "전역자", "군 복무 필",
    # 내국인/한국인 제한
    "내국인만", "내국인 만", "내국인지원", "내국인 지원", "내국인 채용",
    "국내인만", "국내인 만", "한국인만", "한국인 만",
    "한국 국적자만", "한국 국적만", "한국국적자만",
    "대한민국 국적자만", "대한민국 국적만", "대한민국 국민만",
    "대한민국 국민에 한함", "국적 대한민국", "국적: 대한민국",
    "외국인 지원 불가", "외국인 채용 불가", "외국인 지원 제외",
    # English / Chinese equivalents
    "korean nationals only", "koreans only", "domestic applicants only",
    "must be korean", "korean citizenship required",
    "completed military service", "military service required",
    "仅限韩国国籍", "仅限韩国人", "限韩国人", "仅限本国人", "服兵役", "兵役完成",
]

# ---------------------------------------------------------------------------
# Language rules
# ---------------------------------------------------------------------------
LANG_ENGLISH = [
    "영어", "영문", "비즈니스 영어", "영어 가능", "영어 커뮤니케이션",
    "영어 인터뷰", "영어 사용", "영어로 업무", "영문 이력서", "영어 이력서",
    "글로벌", "외국계", "다국적", "토익", "오픽", "영어 원어민",
    "english", "english required", "english fluency", "fluent english",
    "native english", "business english", "english working language",
    "english resume", "toeic", "opic", "global team", "multinational", "mnc",
]
LANG_TOPIK4 = [
    "topik 4", "topik4", "토픽 4", "토픽4", "토픽 4급", "topik 4급",
    "한국어능력시험 4급", "한국어 4급", "한국어 중급", "topik level 4",
    "한국어 가능", "한국어 우대", "한국어 의사소통", "한국어 소통",
    "한국어 사용", "한국어 필수", "한국어 능력", "한국어 상급",
    "한국어 커뮤니케이션", "korean speaking", "korean language",
    "korean required", "korean communication",
]
LANG_TOPIK56 = [
    "topik 5", "topik 6", "topik5", "topik6", "토픽 5", "토픽 6",
    "토픽5", "토픽6", "토픽 5급", "토픽 6급", "topik 5급", "topik 6급",
    "한국어능력시험 5급", "한국어능력시험 6급", "한국어 5급", "한국어 6급",
    "고급 한국어", "한국어 능통", "한국어 원어민", "원어민 수준 한국어",
    "비즈니스 한국어", "한국어 커뮤니케이션", "topik 5 or above",
    "korean fluency", "fluent korean", "native korean",
]
LANG_CHINESE = [
    "중국어 모국어", "중국어 원어민", "중국 출신", "중국 유학", "중국 교환",
    "중국어 통역", "중국어 번역", "중화권 경험", "중국 시장 이해",
    "중국어 마케팅", "중국어 능통", "중국어 우대", "중국어 가능",
    "chinese native", "native mandarin", "mandarin speaking", "chinese fluency",
    "china market", "chinese language", "中文母语", "中文流利", "中文优先",
    "中文市场", "普通话", "华人", "hsk",
]
LANG_KOREAN_FLUENT = [
    "韩语", "韩国语", "朝鲜语", "韩语流利", "韩语熟练", "韩语母语",
    "母语韩语", "韩语优先", "韩语可作为工作语言", "中韩双语", "韩中双语",
    "korean fluent", "fluent korean", "korean native", "korean bilingual",
    "bilingual korean", "한국어 능통", "한국어 우수", "중한 이중언어",
]
REMOTE_SIGNAL = [
    "远程", "远程办公", "远程实习", "居家办公", "线上实习", "可远程",
    "支持远程", "远程协作", "remote", "work from home", "wfh",
    "원격", "재택", "원격 근무",
]
KOREA_STUDY_SIGNAL = [
    "在韩", "韩国留学", "韩国留学生", "韩国在读", "在韩中国留学生",
    "韩国高校", "韩国大学", "韩国生活", "韩国经历", "韩国交换",
    "한국 유학", "재한", "유학생", "한국 체류", "d-2", "d-10",
    "study in korea", "studying in korea", "korea-based",
]
CROSSBORDER_SIGNAL = [
    "跨境", "出海", "海外市场", "全球化", "国际业务", "海外业务",
    "中韩", "韩中", "跨文化", "本地化", "全球运营",
    "cross-border", "cross border", "global expansion", "global operations",
    "overseas market", "international business", "localization",
]
GRAD_YEAR = re.compile(r"20(2[4-9]|3[0-5])\s*届")
GRAD_YEAR_SHORT = re.compile(r"(?<![0-9])(2[4-9]|3[0-5])\s*届")
GRAD_RANGE = re.compile(r"20(2[4-9]|3[0-5])\s*[-–—~至]\s*20(2[4-9]|3[0-5])")
OVERSEAS_GRAD_SIGNAL = [
    "海外应届", "海外留学生", "海外院校", "留学生", "海归", "归国",
    "海外毕业生", "overseas graduate", "returnee", "international student",
]

# ---------------------------------------------------------------------------
# Function rules
# ---------------------------------------------------------------------------
FUNCTION_KEYWORDS = {
    "marketing": [
        "marketing", "brand", "branding", "public relations", " pr ", "communications",
        "content", "social media", "sns", "campaign", "growth", "crm",
        "digital marketing", "performance marketing", "influencer", "seo", "sem",
        "copywriting", "community",
        "마케팅", "브랜드", "브랜딩", "홍보", "커뮤니케이션", "콘텐츠",
        "소셜", "캠페인", "그로스", "디지털 마케팅", "퍼포먼스 마케팅",
        "인플루언서", "카피", "커뮤니티",
        "市场", "营销", "品牌", "公关", "内容", "社媒", "新媒体", "推广",
    ],
    "supply": [
        "supply chain", "scm", "logistics", "procurement", "sourcing", "purchasing",
        "demand planning", "inventory", "warehouse", "fulfillment", "customs",
        "import", "export", "freight", "shipping", "distribution", "transportation",
        "공급망", "물류", "구매", "소싱", "수요예측", "재고", "창고",
        "풀필먼트", "통관", "수입", "수출", "화물", "해운", "유통", "배송",
        "供应链", "物流", "采购", "仓储", "库存", "关务", "进出口", "货运",
        "配送", "外贸",
    ],
    "sales": [
        "sales", "business development", " bd ", "account manager", "partnership",
        "overseas sales", "global sales", "retail", "store manager", "channel",
        "key account", "customer success", "commerce manager",
        "영업", "세일즈", "비즈니스 개발", "사업개발", "해외영업", "글로벌 영업",
        "제휴", "파트너십", "리테일", "매장", "채널", "키어카운트",
        "销售", "商务拓展", "业务拓展", "渠道", "大客户", "海外销售", "门店",
    ],
    "tech": [
        "engineer", "developer", "software", "backend", "frontend", "full stack",
        "data scientist", "data engineer", "machine learning", "artificial intelligence",
        " ai ", " ml ", "devops", "qa", "test engineer", "security", " it ",
        "platform", "mobile", "ios", "android", "cloud", "database", "dba",
        "개발", "엔지니어", "소프트웨어", "백엔드", "프론트엔드", "풀스택",
        "데이터 사이언티스트", "데이터 엔지니어", "머신러닝", "인공지능",
        "테스트", "보안", "플랫폼", "모바일", "안드로이드", "클라우드",
        "데이터베이스", "서버",
        "开发", "工程师", "软件", "后端", "前端", "全栈", "数据科学",
        "数据工程", "机器学习", "人工智能", "算法", "测试", "安全", "平台",
        "移动端", "云",
    ],
    "pm": [
        "project manager", "product manager", "program manager", "strategy",
        "strategic planning", "consulting", "pmo", "business planning",
        "operations planning", "chief of staff",
        "프로젝트 매니저", "프로덕트 매니저", "기획", "전략", "경영기획",
        "사업기획", "컨설팅", "운영기획",
        "项目经理", "产品经理", "战略", "策划", "咨询", "项目管理", "经营企划",
    ],
    "finance": [
        "finance", "financial", "accounting", "accountant", "treasury", "tax",
        "audit", "investment", "investor relations", " fp&a", "controller", "banking",
        "재무", "회계", "자금", "세무", "감사", "투자", "투자자관계", "재경",
        "결산", "은행",
        "财务", "会计", "资金", "税务", "审计", "投资", "投资者关系", "银行", "金融",
    ],
    "design": [
        "design", "designer", " ux", " ui", "graphic", "visual", "motion",
        "brand design", "product design", "illustration", "localization",
        "디자인", "디자이너", "그래픽", "시각", "모션", "브랜드 디자인",
        "제품 디자인", "일러스트", "로컬라이제이션",
        "设计", "设计师", "视觉", "交互", "动效", "品牌设计", "产品设计",
        "插画", "本地化",
    ],
    "hr": [
        "human resources", " hr ", "people team", "talent acquisition", "recruiter",
        "recruiting", "recruitment", "legal", "compliance", "labor relations",
        "general affairs", "administrative",
        "인사팀", "인사 담당", "인사관리", "인사기획", "인적자원", "피플팀",
        "인재팀", "채용 담당", "채용 전문", "채용기획", "채용 운영",
        "리크루터", "리크루팅", "법무", "컴플라이언스", "노무", "총무", "행정",
        "人力资源", "人力", "招聘专员", "招聘经理", "法务", "合规", "劳动", "行政",
    ],
}

PERIOD_SUMMER = [
    "여름", "하계", "여름방학", "summer", "6월", "7월", "8월", "暑期", "夏",
]
PERIOD_WINTER = [
    "겨울", "동계", "겨울방학", "winter", "12월", "1월", "2월", "寒假", "冬",
]
PERIOD_IN_SEMESTER = [
    "학기 중", "학기중", "재학 중", "재학중", "in-semester", "during semester",
    "주 25시간", "주25시간", "시간제", "part-time during semester", "semester",
]
PERIOD_SIX_MONTH = [
    "6개월", "육개월", "6 month", "six-month", "six month", "반년", "6개월 과정",
]
PERIOD_FULL_TIME = [
    "전일제", "풀타임", "full-time", "full time", "fulltime", "주 40시간",
    "주40시간", "40시간", "정규직",
]

CONVERSION = [
    "채용연계형", "채용 연계형", "채용연계", "전환형", "정규직 전환",
    "전환 가능", "채용 전환", "conversion", "convertible", "return offer",
]
EXPERIENTIAL = [
    "체험형", "체험", "exploratory", "experience", "인턴십", "internship",
    "단기 인턴", "summer intern", "winter intern",
]


def _has(text, words):
    compact = re.sub(r"\s+", "", text)
    for word in words:
        needle = word.lower()
        if needle in text or re.sub(r"\s+", "", needle) in compact:
            return True
    return False


def _hits(text, words):
    compact = re.sub(r"\s+", "", text)
    return sum(1 for word in words if word.lower() in text or re.sub(r"\s+", "", word.lower()) in compact)


def corpus(job):
    snapshot = job.get("jdSnapshot") or {}
    parts = [
        job.get("title", ""),
        job.get("company", ""),
        job.get("location", ""),
        job.get("sourceName", ""),
        job.get("market", ""),
        job.get("industry", ""),
        snapshot.get("intro", ""),
        " ".join(snapshot.get("responsibilities") or []),
        " ".join(snapshot.get("requirments") or []),
        " ".join(snapshot.get("preferred") or []),
        " ".join(str(value) for value in (snapshot.get("hiringNotice") or {}).values()),
    ]
    return " ".join(str(part) for part in parts if part).lower()


def _first_match(text, words):
    compact = re.sub(r"\s+", "", text)
    for word in words:
        needle = word.lower()
        if needle in text or re.sub(r"\s+", "", needle) in compact:
            return word
    return ""


def infer_job_type(text, title):
    title_text = title.lower()
    if _has(title_text, INTERN_TITLE) or _has(text, INTERN_BODY):
        return "intern"
    if _has(title_text, CONTRACT_TERMS) or _has(text, CONTRACT_TERMS):
        return "contract"
    if _has(title_text, FULLTIME_TERMS) or _has(text, FULLTIME_BODY):
        return "full-time"
    return "unknown"


def _is_china_market(job):
    market = (job.get("market") or "").strip().upper()
    return market in {"CN", "CHINA"}


def infer_visa(text, job, job_type, period):
    market = (job.get("market") or "").upper()
    source = (job.get("source") or "").lower()

    red = _first_match(text, RED_FLAGS)
    if red:
        return {
            "visaCategory": "blocked",
            "visaTier": "blocked",
            "visaConfidence": "high",
            "visaMatchedKeyword": red,
        }

    # China-track postings need no Korean work visa, so they outrank any
    # incidental D-2/E-7 wording in the JD.
    if _is_china_market(job):
        return {
            "visaCategory": "china_free",
            "visaTier": "explicit",
            "visaConfidence": "high",
            "visaMatchedKeyword": "market=CN (no Korean work visa)",
        }

    d2 = _first_match(text, VISA_D2)
    d10 = _first_match(text, VISA_D10)
    e7 = _first_match(text, VISA_E7)
    foreign_student = _first_match(text, FOREIGN_STUDENT)
    permit = _first_match(text, WORK_PERMIT)
    sponsor = _first_match(text, VISA_SPONSOR)
    china = _first_match(text, CHINA_SIGNAL)

    # Explicit tier: the posting literally names a visa or foreign-student route.
    if d2:
        full_time = bool(
            permit
            or _has(text, ["방학", "전일제", "full-time", "주 40시간", "주40시간", "시간제"])
        )
        keyword = d2 + (f" + {permit}" if permit else "")
        return {
            "visaCategory": "d2_full" if full_time else "d2_intl",
            "visaTier": "explicit",
            "visaConfidence": "high",
            "visaMatchedKeyword": keyword,
        }
    if foreign_student:
        return {
            "visaCategory": "d2_intl",
            "visaTier": "explicit",
            "visaConfidence": "high",
            "visaMatchedKeyword": foreign_student,
        }
    if d10 or e7 or sponsor:
        keyword = sponsor or d10 or e7
        return {
            "visaCategory": "d10_e7",
            "visaTier": "explicit",
            "visaConfidence": "high",
            "visaMatchedKeyword": keyword,
        }

    # Inferred tier: an internship in Korea during vacation / part-time at a
    # foreign-invested or cross-border employer, with no hard-block flag.
    is_korea = market == "KR" or _has(text, ["korea", "서울", "한국", "seoul"])
    vacation_or_part_time = (
        period in {"summer", "winter", "in-semester"}
        or _has(text, VACATION_SIGNAL)
        or _has(text, PART_TIME_SIGNAL)
        or bool(permit)
    )
    foreign_or_cross_border = (
        _has(text, FOREIGN_COMPANY)
        or source in {"peoplenjob", "kowork"}
        or market == "CN"
    )
    if job_type == "intern" and is_korea and vacation_or_part_time and foreign_or_cross_border:
        return {
            "visaCategory": "likely_d2",
            "visaTier": "inferred",
            "visaConfidence": "medium",
            "visaMatchedKeyword": "internship + vacation/part-time + foreign/cross-border",
        }
    if job_type == "intern" and is_korea and foreign_or_cross_border:
        return {
            "visaCategory": "likely_d2",
            "visaTier": "inferred",
            "visaConfidence": "low",
            "visaMatchedKeyword": "internship + foreign/cross-border; season not explicit",
        }

    if china or market == "CN":
        keyword = china or "market=CN"
        return {
            "visaCategory": "china_free",
            "visaTier": "explicit" if china else "fallback",
            "visaConfidence": "medium" if china else "low",
            "visaMatchedKeyword": keyword,
        }

    if job_type == "intern" and is_korea and vacation_or_part_time:
        return {
            "visaCategory": "unknown",
            "visaTier": "inferred",
            "visaConfidence": "low",
            "visaMatchedKeyword": "internship + vacation/part-time; no foreign signal",
        }

    return {
        "visaCategory": "unknown",
        "visaTier": "none",
        "visaConfidence": "low",
        "visaMatchedKeyword": "",
    }


def infer_lang(text, job):
    market = (job.get("market") or "").upper()
    source = (job.get("source") or "").lower()
    if _is_china_market(job):
        if _has(text, LANG_KOREAN_FLUENT):
            return "korean_fluent"
        return "zh_native"
    if _has(text, LANG_TOPIK56):
        return "topik56"
    if _has(text, LANG_TOPIK4):
        return "topik4"
    if _has(text, LANG_CHINESE):
        return "zh_native"
    if _has(text, LANG_ENGLISH):
        return "english"
    if market == "CN":
        return "zh_native"
    if source in {"kowork", "peoplenjob"}:
        return "english"
    if source in {"wanted", "saramin", "jobkorea", "superookie", "rocketpunch", "jasoseol"}:
        return "topik4"
    return "unknown"


def infer_function(text, title):
    title_text = title.lower()
    best = "other"
    best_score = 0
    for role, words in FUNCTION_KEYWORDS.items():
        score = _hits(text, words) + 2 * _hits(title_text, words)
        if score > best_score:
            best = role
            best_score = score
    return best


def infer_period(text):
    if _has(text, PERIOD_SUMMER):
        return "summer"
    if _has(text, PERIOD_WINTER):
        return "winter"
    if _has(text, PERIOD_IN_SEMESTER):
        return "in-semester"
    if _has(text, PERIOD_SIX_MONTH):
        return "six-month"
    if _has(text, PERIOD_FULL_TIME):
        return "full-time"
    return "full-time"


def infer_intern_type(text, job_type):
    if job_type != "intern":
        return "not_applicable"
    if _has(text, CONVERSION):
        return "conversation-track"
    if _has(text, EXPERIENTIAL):
        return "experiential"
    if _has(text, ["인턴", "intern", "internship"]):
        return "experiential"
    return "conversation-track"


def infer_remote(text, job):
    return bool(job.get("remoteFriendly")) or _has(text, REMOTE_SIGNAL)


def infer_grad_window(text, job):
    existing = job.get("gradWindow")
    years = set()
    match = GRAD_RANGE.search(text)
    if match:
        years = {2000 + int(match.group(1)), 2000 + int(match.group(2))}
    else:
        years = {2000 + int(item.group(1)) for item in GRAD_YEAR.finditer(text)}
        years |= {2000 + int(item.group(1)) for item in GRAD_YEAR_SHORT.finditer(text)}
    if not years:
        return existing or None
    first, last = min(years), max(years)
    return f"{first}–{last}届" if first != last else f"{first}届"


def score_job(job, text, visa, lang):
    visa_points = {
        "d2_full": 30, "d2_intl": 28, "likely_d2": 24, "d10_e7": 27,
        "china_free": 30, "unknown": 8, "blocked": 0,
    }[visa]
    lang_points = {
        "topik56": 30, "korean_fluent": 30, "english": 28, "zh_native": 27,
        "topik4": 24, "unknown": 15,
    }[lang]
    function_points = 25 if job.get("functionRole") != "other" else 8
    snapshot = job.get("jdSnapshot") or {}
    depth = (
        len(snapshot.get("responsibilities") or [])
        + len(snapshot.get("requirments") or [])
        + len(snapshot.get("preferred") or [])
    )

    if _is_china_market(job):
        # China track scores Korean-study + cross-border fit on top of JD depth.
        depth_points = 9 if depth >= 8 else 7 if depth >= 4 else 5 if depth >= 1 else 3
        fit_points = 0
        if job.get("remoteFriendly"):
            fit_points += 2
        if job.get("gradWindow"):
            fit_points += 1
        if _has(text, KOREA_STUDY_SIGNAL) or _has(text, CROSSBORDER_SIGNAL):
            fit_points += 3
        background_points = min(15, depth_points + fit_points)
    elif depth >= 8:
        background_points = 15
    elif depth >= 4:
        background_points = 12
    elif depth >= 1:
        background_points = 8
    else:
        background_points = 4

    total = visa_points + lang_points + function_points + background_points
    if visa == "blocked":
        total = 0
    return {
        "matchScore": max(0, min(100, total)),
        "matchBreakdown": {
            "visa": visa_points,
            "language": lang_points,
            "function": function_points,
            "background": background_points,
        },
    }


def enrich_job(job):
    text = corpus(job)
    title = job.get("title") or ""
    job_type = infer_job_type(text, title)
    period = infer_period(text)
    visa_info = infer_visa(text, job, job_type, period)
    visa = visa_info["visaCategory"]
    lang = infer_lang(text, job)
    function = infer_function(text, title)
    intern_type = infer_intern_type(text, job_type)
    remote_friendly = infer_remote(text, job)
    grad_window = infer_grad_window(text, job)
    overseas_grad = bool(job.get("overseasGrad")) or _has(text, OVERSEAS_GRAD_SIGNAL)

    job["jobType"] = job_type
    job["remoteFriendly"] = remote_friendly
    job["gradWindow"] = grad_window
    job["overseasGrad"] = overseas_grad
    job["visaCategory"] = visa
    job["visaCatgory"] = visa  # legacy spelling requested by the spec
    job["visaTier"] = visa_info["visaTier"]
    job["visaConfidence"] = visa_info["visaConfidence"]
    job["confidence"] = visa_info["visaConfidence"]
    job["visaMatchedKeyword"] = visa_info["visaMatchedKeyword"]
    job["langCategory"] = lang
    job["functionRole"] = function
    job["periodCategory"] = period
    job["internTypeCategory"] = intern_type
    job.update(score_job(job, text, visa, lang))
    return job


def enrich_jobs(jobs):
    for job in jobs:
        enrich_job(job)
    return jobs


def print_breakdown(jobs):
    visa = Counter(job.get("visaCategory", "unknown") for job in jobs)
    lang = Counter(job.get("langCategory", "unknown") for job in jobs)
    visa_order = ["d2_full", "d2_intl", "likely_d2", "d10_e7", "china_free", "unknown", "blocked"]
    print("\nTAG BREAKDOWN")
    print("-" * 78)
    print("visaCategory")
    for key in visa_order:
        print(f"  {key:<14}{visa.get(key, 0):>5}")
    print("langCategory")
    for key in ["english", "topik4", "topik56", "zh_native", "korean_fluent", "unknown"]:
        print(f"  {key:<14}{lang.get(key, 0):>5}")

    market = Counter("CN" if _is_china_market(job) else "KR" for job in jobs)
    remote = sum(1 for job in jobs if job.get("remoteFriendly"))
    grad = sum(1 for job in jobs if job.get("gradWindow"))
    print("market")
    print(f"  {'KR':<14}{market.get('KR', 0):>5}")
    print(f"  {'CN':<14}{market.get('CN', 0):>5}")
    print(f"  {'remote':<14}{remote:>5}")
    print(f"  {'gradWindow':<14}{grad:>5}")

    print("\nVISA SAMPLES (up to 5 per category)")
    for key in visa_order:
        rows = [job for job in jobs if job.get("visaCategory") == key][:5]
        print(f"[{key}] {visa.get(key, 0)} records")
        if not rows:
            print("    (no samples)")
            continue
        for job in rows:
            company = (job.get("company") or "")[:34]
            title = (job.get("title") or "")[:64]
            keyword = job.get("visaMatchedKeyword") or "-"
            confidence = job.get("visaConfidence") or "-"
            print(f"    {company} | {title} | {keyword} | {confidence}")
    print("-" * 78)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    if not JOBS_PATH.exists():
        print(f"jobs_data.json not found at {JOBS_PATH}", file=sys.stderr)
        return 1
    jobs = json.loads(JOBS_PATH.read_text(encoding="utf-8"))
    enrich_jobs(jobs)
    JOBS_PATH.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")
    print_breakdown(jobs)
    print(f"Updated {len(jobs)} records -> {JOBS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
