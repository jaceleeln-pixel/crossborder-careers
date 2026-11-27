# CrossBorder Careers · 中韩跨境求职雷达

面向在韩外国留学生（D-2 / D-10 签证）的中韩求职与实习监控门户。项目通过多源采集、签证与语言规则打标、增量 diff 和 GitHub Actions 云端巡检，持续更新韩国本地岗位、中国海归岗位与远程机会。

## 本地运行

```bash
python -m http.server 8080
```

浏览器打开：<http://localhost:8080>

## 手动跑一次采集

```bash
python harvester/run_all.py
```

完整链路还包括打标与增量记录：

```bash
python harvester/tagger.py
python harvester/diff_tracker.py
```

## 云端部署三步走

### 第一步：创建 GitHub 仓库

在 [github.com](https://github.com) 新建仓库，名称填写 `crossborder-careers`，可见性选择 **Public**（免费 GitHub Pages 与 Actions 均可使用）。不要勾选初始化 README，保持空仓库。

### 第二步：在本机 PowerShell 推送代码

把 `<你的用户名>` 替换为实际 GitHub 用户名：

```powershell
git remote add origin https://github.com/<你的用户名>/crossborder-careers.git
git branch -M main
git push -u origin main
```

### 第三步：开启 GitHub Pages

进入仓库 **Settings → Pages**：

- Source 选择 `Deploy from a branch`
- 分支选择 `main`
- 目录选择 `/ (root)`
- 点击 Save，等待约 1 分钟

部署完成后访问：

```text
https://<你的用户名>.github.io/crossborder-careers/
```

## 定时任务

GitHub Actions 工作流位于 `.github/workflows/monitor.yml`：

- 每 3 天 01:00 UTC 自动运行（cron：`0 1 */3 * *`）
- 可在仓库 **Actions** 标签页手动触发（`Run workflow`）
- 每次运行会执行采集、打标、diff，并把 `jobs_data.json`、`harvester/history.json`、`harvester/monitor_status.json` 提交回当前分支
- 自动提交可避免仓库连续 60 天无活动导致定时任务被 GitHub 停用

## 已知限制

GitHub Actions 运行在美国机房 IP，JobKorea 可能因地域或网络限制仍被封锁；其余数据源正常。若某个数据源返回 403 或超时，采集器会记录为 BLOCKED/EMPTY，不会中断其他来源。
