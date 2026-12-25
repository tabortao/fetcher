# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.4.0] - 2026-12-25

### Added
- **微信公众号专用抓取**：支持普通图文与“图片轮播”消息（轮播图按顺序下载归档），抓取时去除标题重复、赞赏/工具栏/广告等噪声
- 新增 `-i` 图片目录自定义时的 Markdown 链接前缀同步：图片存到哪，md 里就写哪（如 `assets/`）
- 支持归档到 ArcMD 剪藏（按年月目录 + 当月 `assets/` 存图）

### Fixed
- 图片下载遇到网络抖动/DNS 临时失败时自动重试（最多 3 次）
- 修复自定义图片目录时 Markdown 内图片链接与实际保存路径错位的问题

## [2.3.0] - 2026-12-25

### Added
- **浏览器登录态**：新增 `--login` 命令，用本机 Edge 登录一次即可抓取需要登录的网站（知乎、小红书），登录态保存在 `.browser-profile/`
- 新增 `--browser`（edge / chrome / chromium）和 `--profile-dir` 参数
- 知乎、小红书、通用网页抓取自动复用浏览器登录态；`.env` 中的 Cookie 配置降级为兜底

### Fixed
- 修复知乎文章抓取失败的问题（页面结构更新后无法解析）
- 修复小红书笔记抓取失败的问题（页面数据格式解析失败）
- 修复小红书缺少 `xsec_token` 链接时错误提示不明确的问题
- 修复抓取失败时没有输出失败原因的问题
- 成功时明确输出文章保存路径

## [2.2.1] - 2026-06-30

### Changed
- **README overhaul**: Rewrote README with badges (Python, Requests, BeautifulSoup, Playwright, License, Changelog), emoji section icons, centered hero banner, improved structure matching [AuraConvert](https://github.com/tabortao/AuraConvert/blob/main/README.zh-CN.md) style

## [2.2.0] - 2026-06-30

### Changed
- **Xiaohongshu fetching overhaul**: Switched to Playwright as the primary method for fetching Xiaohongshu notes, since HTTP requests with cookies are no longer reliable due to anti-bot measures
- **URL handling**: Added support for `discovery/item/{note_id}` URL format (shared links with `xsec_token`), automatically extracting the note ID
- **Playwright wait strategy**: Changed from `networkidle` to `load` event to avoid timeout issues with Xiaohongshu's redirect flow

### Added
- `_extract_xhs_note_id()` method to extract note IDs from various Xiaohongshu URL formats (`/explore/`, `/discovery/item/`, `/a/`)
- `_fetch_xhs_with_playwright()` dedicated Playwright-based fetching for Xiaohongshu
- `_fetch_xhs_with_http()` fallback HTTP-based fetching (kept for environments without Playwright)
- `_parse_xhs_note_data()` unified parsing method for extracted `__INITIAL_STATE__` data
- Video URL extraction support for video notes
- Additional metadata fields in output: `collected`, `comments` counts

### Fixed
- Xiaohongshu shared links (`discovery/item/` with `xsec_token`) now work correctly
- Page title detection for `--title-only` mode now uses Playwright for Xiaohongshu