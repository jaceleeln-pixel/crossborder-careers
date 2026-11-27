# 任务：把本项目部署到 GitHub Actions 云端（每 3 天自动巡检）

> 使用方式：把本文件放到项目根目录 `C:\Users\jiawen.li\crossborder-careers\`
> 然后在 Claude Code 中输入：`Read PROMPT_DEPLOY.md and execute every step.`
> 本任务**不涉及飞书推送**，只需 GitHub Actions + GitHub Pages。

---

## GOAL

Prepare this project for fully automated cloud deployment on GitHub Actions.
Requirements: no Feishu integration, no paid servers, zero cost.
After deployment, GitHub Actions must wake up every 3 days, harvest fresh jobs,
re-tag them, compute the diff, and commit the updated data back to the repo so
that GitHub Pages always serves the latest portal.

---

## STEP 1 — requirements.txt

Create `requirements.txt` at the repository root containing exactly:

```
requests
beautifulsoup4
curl_cffi
```

If `harvester/` already has its own requirements file, keep it in sync.

---

## STEP 2 — GitHub Actions workflow

Create `.github/workflows/monitor.yml` with the following behaviour:

- **Triggers**
  - `schedule` with cron `0 1 */3 * *` (01:00 UTC, roughly every third day)
  - `workflow_dispatch` (so I can trigger it manually from the GitHub UI)
- **Runner**: `ubuntu-latest`
- **Permissions**: `contents: write` (required to push data back)
- **Python**: 3.11 via `actions/setup-python@v5`
- **Steps, in order**
  1. `actions/checkout@v4` with `fetch-depth: 0`
  2. Set up Python 3.11 with pip cache
  3. `pip install -r requirements.txt`
  4. `python harvester/run_all.py`
  5. `python harvester/tagger.py`
  6. `python harvester/diff_tracker.py`
  7. Commit and push `jobs_data.json` and `harvester/history.json` back to the
     current branch, using the built-in `GITHUB_TOKEN`.
     - `git config user.name "github-actions[bot]"`
     - `git config user.email "41898282+github-actions[bot]@users.noreply.github.com"`
     - commit message: `chore: auto harvest <YYYY-MM-DD>`
     - if there is nothing to commit, exit cleanly without failing the job

**Important**: every step after `pip install` must use `continue-on-error: false`,
but the commit step must not fail when there is no diff.

**Also important**: GitHub disables scheduled workflows after 60 days of repository
inactivity. Because this workflow commits data every run, the repository stays
active automatically. Add a short comment in the YAML explaining this.

---

## STEP 3 — data location

- Ensure `jobs_data.json` is written to the **repository root**, next to
  `index.html`, so GitHub Pages can serve it with a relative fetch.
- `index.html` must fetch `./jobs_data.json` (relative path), never an absolute
  `localhost` URL or an absolute filesystem path.
- Keep `harvester/history.json` inside `harvester/` and commit it as well, so the
  diff tracker survives between runs.

---

## STEP 4 — .gitignore

Create `.gitignore` at the root excluding at minimum:

```
__pycache__/
*.pyc
.venv/
venv/
node_modules/
.DS_Store
*.png
*.jpg
preview-*.html
tmp-*
harvester/latest_new_jobs.json
```

Note: do **not** ignore `jobs_data.json` or `harvester/history.json`, they must
be committed.

---

## STEP 5 — README.md

Create `README.md` written in Chinese, containing:

1. 项目简介：面向在韩留学生（D-2/D-10）的中韩求职与实习监控门户。
2. 本地运行方式：`python -m http.server 8080`，浏览器打开 `http://localhost:8080`
3. 手动跑一次采集：`python harvester/run_all.py`
4. **云端部署三步走**（写成可直接照做的编号步骤）：
   - 第一步：在 github.com 新建仓库，名字 `crossborder-careers`，可见性选 **Public**
   - 第二步：在本机 PowerShell 执行（把 `<你的用户名>` 换成实际 GitHub 用户名）
     ```
     git remote add origin https://github.com/<你的用户名>/crossborder-careers.git
     git branch -M main
     git push -u origin main
     ```
   - 第三步：进入仓库 **Settings → Pages**，Source 选择 `Deploy from a branch`，
     分支选 `main`，目录选 `/ (root)`，保存后等待约 1 分钟
   - 完成后访问地址为 `https://<你的用户名>.github.io/crossborder-careers/`
5. 定时任务说明：每 3 天 01:00 UTC 自动运行，可在仓库 **Actions** 标签页手动触发
   （`Run workflow`），也可查看每次运行日志。
6. 已知限制：GitHub Actions 运行在美国机房 IP，JobKorea 可能因地域限制仍被封锁，
   其余数据源正常。

---

## STEP 6 — local git initialisation

- Run `git init` if the repository is not initialised yet.
- Stage all files and create the first commit with message
  `feat: initial cloud-ready job monitor portal`.
- Do **not** add a remote automatically (I will add it myself after creating the
  GitHub repo).

---

## STEP 7 — final report

When everything is done, print a short report containing:

1. 生成的文件清单（路径）
2. `monitor.yml` 的关键配置摘要（cron、权限、步骤）
3. 我需要手动执行的命令（完整的 git push 三条命令，带占位符说明）
4. 任何你注意到的风险或需要我确认的点

---

## 执行约束

- 全程使用 Python 3.11 兼容写法。
- 不要引入任何需要付费的服务或密钥。
- 不要修改已有的 `index.html` 业务逻辑，除非是为了让它正确以相对路径
  `./jobs_data.json` 拉取数据。
- 不要删除现有的 `harvester/` 模块，只补充与部署相关的文件。
