"""Curated cross-border / China-MNC pipeline.

Official career portals for these employers are JavaScript apps behind
varying anti-bot layers. Rather than ship a brittle scraper per vendor, this
adapter keeps a small, reviewed catalog of open global programs and links
straight to the employer's own requisition search. Each entry is marked
``isCurated`` so the provenance is explicit; listings from Shixiseng and
Liepin supply the live inventory.
"""
from __future__ import annotations

from . import base

SOURCE = "china_crossborder"
SOURCE_NAME = "跨境名企直通"

CURATED = [
    {
        "title": "Global Operations Intern — Korea Market",
        "company": "SHEIN",
        "location": "Guangzhou / Remote",
        "industry": "tech",
        "function": "sales",
        "period": "anytime",
        "intern_type": "convert",
        "url": "https://careers.shein.com/",
        "home": "https://careers.shein.com/",
        "intro": (
            "SHEIN 全球运营团队负责韩国站的选品、内容与履约协同，支持中韩跨境供应链。"
            "面向 2026–2028 届海外留学生，韩语+中文双语优先，可远程协作。"
        ),
        "responsibilities": [
            "跟进韩国站商品选品、价格带与上新节奏",
            "协同达人/社媒内容投放与本地化素材",
            "对接广州/肇庆供应链团队，跟踪履约与库存",
        ],
        "requirements": [
            "本科及以上在读，2026–2028 届毕业",
            "中文母语或流利，韩语可作为工作语言",
            "每周可投入 20 小时以上，支持远程",
        ],
        "preferred": ["电商/快消实习经历", "熟悉韩国社媒与消费趋势"],
        "remote": True,
        "grad": "2026–2028届",
    },
    {
        "title": "Global Business Operations — Korea Content Strategy",
        "company": "ByteDance / TikTok",
        "location": "Beijing / Shanghai",
        "industry": "tech",
        "function": "marketing",
        "period": "summer",
        "intern_type": "convert",
        "url": "https://jobs.bytedance.com/experienced/position?keywords=Korea",
        "home": "https://jobs.bytedance.com/",
        "intro": (
            "TikTok 全球内容与运营团队面向韩国市场的内容策略、创作者生态与本地化项目。"
            "2026–2028 届海外毕业生可投，要求中韩双语，部分岗位支持远程。"
        ),
        "responsibilities": [
            "分析韩国内容趋势与创作者生态",
            "支持本地化内容运营与大促项目",
            "与跨区域团队协同推进增长实验",
        ],
        "requirements": [
            "2026–2028 届本科及以上毕业生",
            "韩语流利，中文或英文可作为工作语言",
            "对内容平台与韩国市场有强兴趣",
        ],
        "preferred": ["内容运营/增长实习经历", "数据敏感度"],
        "remote": True,
        "grad": "2026–2028届",
    },
    {
        "title": "跨境运营 / 买手（韩国市场方向）",
        "company": "Temu (PDD Holdings)",
        "location": "Shanghai / Guangzhou",
        "industry": "tech",
        "function": "supply",
        "period": "anytime",
        "intern_type": "convert",
        "url": "https://careers.pddglobalhr.com/",
        "home": "https://careers.pddglobalhr.com/",
        "intro": (
            "Temu 韩国站跨境运营与买手团队负责商品供给、价格策略与本地化运营。"
            "面向 2026–2028 届海外留学生，韩语能力优先，实习表现优秀可转正。"
        ),
        "responsibilities": [
            "开发与维护韩国市场供应商及商品供给",
            "分析价格带、竞品与爆品趋势",
            "协同履约、客服与投放团队落地",
        ],
        "requirements": [
            "本科及以上在读，2026–2028 届毕业",
            "韩语熟练，中文流利",
            "可连续实习 3 个月以上",
        ],
        "preferred": ["供应链/电商实习经历", "韩语 TOPIK 5 级以上"],
        "remote": False,
        "grad": "2026–2028届",
    },
    {
        "title": "暑期管理培训生（海外毕业生专场）",
        "company": "P&G China",
        "location": "Guangzhou",
        "industry": "fmcg",
        "function": "marketing",
        "period": "summer",
        "intern_type": "convert",
        "url": "https://www.pgcareers.com/global/en/search-results?keywords=Korea",
        "home": "https://www.pgcareers.com/",
        "intro": (
            "宝洁中国暑期管理培训生项目面向 2026–2028 届海内外毕业生，"
            "覆盖品牌管理、供应链与销售等方向。韩语能力可在韩国市场相关项目中加分。"
        ),
        "responsibilities": [
            "参与品牌/渠道/供应链真实业务项目",
            "完成数据分析和跨部门协作任务",
            "参与终期答辩与转正评估",
        ],
        "requirements": [
            "2026–2028 届本科及以上毕业生",
            "中英文工作能力，韩语为加分项",
            "暑期可全职实习 8–10 周",
        ],
        "preferred": ["快消/咨询实习经历", "学生组织或商赛领导经历"],
        "remote": False,
        "grad": "2026–2028届",
    },
    {
        "title": "Management Trainee / Summer Internship — Korea Desk",
        "company": "L'Oréal China",
        "location": "Shanghai",
        "industry": "fmcg",
        "function": "marketing",
        "period": "summer",
        "intern_type": "convert",
        "url": "https://careers.loreal.com/en_US/jobs/SearchJobs/Korea",
        "home": "https://careers.loreal.com/",
        "intro": (
            "欧莱雅中国管理培训生与暑期实习项目覆盖市场、电商与供应链方向，"
            "面向 2026–2028 届海外毕业生；韩国市场与韩语能力是差异化优势。"
        ),
        "responsibilities": [
            "参与品牌营销或电商运营项目",
            "分析消费者与竞品数据",
            "支持新品上市与内容投放",
        ],
        "requirements": [
            "2026–2028 届本科及以上毕业生",
            "中英文流利，韩语优先",
            "对美妆与消费品行业有热情",
        ],
        "preferred": ["美妆/零售实习经历", "韩语 TOPIK 5 级以上"],
        "remote": False,
        "grad": "2026–2028届",
    },
    {
        "title": "国际化内容运营（韩国）",
        "company": "Xiaohongshu",
        "location": "Shanghai",
        "industry": "tech",
        "function": "marketing",
        "period": "anytime",
        "intern_type": "convert",
        "url": "https://job.xiaohongshu.com/social/position?keyword=%E6%B5%B7%E5%A4%96",
        "home": "https://job.xiaohongshu.com/",
        "intro": (
            "小红书国际化团队负责韩国等海外市场的内容生态与创作者运营。"
            "面向 2026–2028 届海外留学生，中韩双语优先，支持部分远程协作。"
        ),
        "responsibilities": [
            "挖掘与维护韩国创作者与内容趋势",
            "支持本地化活动与社区运营",
            "分析内容数据并迭代运营策略",
        ],
        "requirements": [
            "2026–2028 届本科及以上毕业生",
            "韩语流利，中文母语或流利",
            "熟悉小红书与韩国社媒生态",
        ],
        "preferred": ["社区/内容运营实习经历", "韩语母语级"],
        "remote": True,
        "grad": "2026–2028届",
    },
    {
        "title": "海外市场运营（韩语）",
        "company": "Alibaba International",
        "location": "Hangzhou",
        "industry": "tech",
        "function": "sales",
        "period": "anytime",
        "intern_type": "convert",
        "url": "https://talent.alibaba.com/off-campus/position-list?lang=zh",
        "home": "https://talent.alibaba.com/",
        "intro": (
            "阿里国际数字商业集团（AliExpress/Lazada 等）招聘韩语海外市场运营，"
            "负责韩国商家与消费者运营，面向 2026–2028 届海外毕业生。"
        ),
        "responsibilities": [
            "运营韩国市场商家与商品供给",
            "策划本地化营销活动",
            "分析市场数据并推动增长",
        ],
        "requirements": [
            "2026–2028 届本科及以上毕业生",
            "韩语流利，中文流利",
            "可接受杭州办公",
        ],
        "preferred": ["跨境电商实习经历", "数据分析能力"],
        "remote": False,
        "grad": "2026–2028届",
    },
]


def fetch():
    jobs = []
    for item in CURATED:
        notice = {
            "program": "官方招聘通道",
            "location": item["location"],
            "gradWindow": item["grad"],
            "applyVia": "企业官方招聘页",
        }
        if item["remote"]:
            notice["remote"] = "支持远程协作"
        job = base.make_job(
            SOURCE,
            SOURCE_NAME,
            title=item["title"],
            company=item["company"],
            location=item["location"],
            market="china",
            industry=item["industry"],
            function_role=item["function"],
            period_category=item["period"],
            intern_type_category=item["intern_type"],
            visa_category="china_free",
            lang_category="zh_native",
            apply_url=item["url"],
            career_home_url=item["home"],
            jd_snapshot={
                "intro": item["intro"],
                "responsibilities": item["responsibilities"],
                "requirments": item["requirements"],
                "preferred": item["preferred"],
                "hiringNotice": notice,
            },
            posted_at=None,
            deadline=None,
        )
        job["isCurated"] = True
        job["remoteFriendly"] = item["remote"]
        job["gradWindow"] = item["grad"]
        jobs.append(job)
    print(f"[china_crossborder] {len(jobs)} curated official programs")
    return jobs
