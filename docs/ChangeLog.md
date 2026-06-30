# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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