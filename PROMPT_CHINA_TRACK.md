# Task: Build the China Track (中国区求职、海归校招与远程实习采集)

> Usage: Place this file in `C:\Users\jiawen.li\crossborder-careers\`
> In Claude Code, run: `Read PROMPT_CHINA_TRACK.md and execute every step.`

---

## 1. Goal

Expand the project's data pipeline to include the **China Track** for Chinese international students in Korea who want to:
1. Do remote internships from Korea during semesters (学期中在首尔远程实习);
2. Find winter/summer internships in China (寒暑假回国实习);
3. Participate in campus recruiting (海归校招) for graduates in 2026–2028.

Target platforms: **实习僧 (Shixiseng)**, **猎聘海归专区 (Liepin Overseas)**, and **出海跨境大厂 (SHEIN, ByteDance, Temu, Anker, etc.)**.

---

## 2. Step-by-Step Implementation

### Step 2.1 — Shixiseng Adapter (`harvester/adapters/shixiseng.py`)
- Target: Search Shixiseng mobile/public API (or web search fallback) for keywords:
  `韩国`, `韩语`, `海外市场`, `跨境出海`, `跨境供应链`.
- Extract: Job title, company name, city (Beijing, Shanghai, Shenzhen, Guangzhou, or 远程 Remote), daily stipend, duration, deep link (`https://www.shixiseng.com/intern/...`), and full JD text snapshot.
- Tag fields: `market: "china"`, `visaCategory: "china_free"`, `isDemo: false`.

### Step 2.2 — Liepin Overseas / Cross-Border Adapter (`harvester/adapters/liepin_overseas.py`)
- Target: Liepin campus / overseas returnee jobs targeting Korean bilinguals and cross-border business roles.
- Use mobile/web requests with polite headers and rate-limiting.
- Extract: Company, role, location, salary range, graduation year eligibility (e.g., 2026-2027 海外应届), deep link, and full JD snapshot.

### Step 2.3 — Curated High-Value MNC/Cross-Border Pipeline (`harvester/adapters/china_crossborder.py`)
- Target top global/cross-border companies hiring Korean-speaking talents or global PM/SCM interns:
  - SHEIN (Korea market expansion / supply chain)
  - ByteDance / TikTok (Global operations / Korean content)
  - Anker Innovations (Overseas brand marketing & logistics)
  - P&G China / L'Oreal China (Campus summer management trainee programs for overseas graduates)
- Parse or provide live active job requisitions with direct application deep links.

### Step 2.4 — Update Tagger (`harvester/tagger.py`)
- Enhance tagging rules for China Track:
  - Set `visaCategory = "china_free"` (免工作签证要求 / 中国籍直投).
  - Detect `remote_friendly = true` when title or JD mentions `远程`, `居家`, `Remote`.
  - Infer `gradWindow`: identify graduation year requirements (e.g. "面向 2026/2027 届海外留学生").
  - Set `langCategory = "zh_native"` or `korean_fluent` based on bilingual requirements.
  - Calculate `matchScore` favoring students with Korean study background and cross-border skills.

### Step 2.5 — Update Registry & Pipeline (`harvester/run_all.py`)
- Register the new adapters (`shixiseng`, `liepin_overseas`, `china_crossborder`) in `run_all.py`.
- Ensure robust per-adapter `try/except` handling so temporary network issues don't block the rest.
- Update `harvester/diff_tracker.py` to track new additions across both Korea and China markets.

### Step 2.6 — Frontend Polish (`index.html`)
- Verify that clicking the `🇨🇳 中国海归专区` filter cleanly displays all China jobs.
- Display distinctive badges on China jobs:
  - `🇨🇳 国内免签直接投`
  - `💻 支持首尔远程实习` (when remote is available)
  - `🎓 海外应届生认定标准` (showing eligible graduation dates)
- Ensure deep links to Shixiseng, Liepin, and official portals open directly in new tabs.

---

## 3. Verification & Execution

1. Run the updated pipeline:
   `python harvester/run_all.py`
2. Run tagger and diff tracker:
   `python harvester/tagger.py`
   `python harvester/diff_tracker.py`
3. Verify that `jobs_data.json` now contains both Korea and China postings.
4. Verify on `http://localhost:8080` that filtering by `🇨🇳 中国海归专区` displays the newly added China internships and returnee roles with correct tags.
5. Commit the updated code and new data locally with git commit message:
   `feat: add China track adapters (Shixiseng, Liepin, Cross-Border) and remote tagging`
6. Push to GitHub (`git push origin main`) so GitHub Pages updates automatically.
