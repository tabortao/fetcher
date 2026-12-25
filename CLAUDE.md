# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Fetcher is a web article scraping tool that converts web articles to Markdown format with automatic image downloading. The tool supports multiple platforms including Zhihu, Xiaohongshu (Little Red Book), Toutiao, and generic websites.

## Key Commands

### Installation & Setup

```bash
# Install dependencies with uv (recommended)
uv sync

# Install Playwright browsers (needed for browser mode; the default Edge channel uses the local Edge install)
uv run playwright install chromium

# Login once for authenticated sites (opens Edge, saves login state in .browser-profile/)
uv run python fetcher.py --login

# Optional fallback: cookie strings in .env (only used when the browser profile has no cookies)
cp .env.example .env
# Edit .env to add ZHIHU_COOKIE and XIAOHONGSHU_COOKIE
```

### Basic Usage

```bash
# Fetch full article
uv run python fetcher.py https://example.com/article

# Get title only
uv run python fetcher.py https://example.com/article --title-only

# Custom output directory
uv run python fetcher.py https://example.com/article -o ./output -i ./images

# Disable date prefix in filename
uv run python fetcher.py https://example.com/article --no-date-prefix

# Login mode (no URL opens Zhihu + Xiaohongshu tabs)
uv run python fetcher.py --login
uv run python fetcher.py --login https://www.zhihu.com

# Use another Chromium-based browser / profile dir
uv run python fetcher.py --browser chrome --profile-dir ./.browser-profile
```

### Quick Manual Checks

```bash
uv run python -m py_compile fetcher.py
uv run python fetcher.py --help
uv run python -c "from fetcher import ArticleFetcher; f = ArticleFetcher(); print(f.get_browser_cookies('zhihu.com')[:2])"
```

## Architecture

### Core Components

1. **ArticleFetcher Class** (`fetcher.py`)
   - Main orchestrator for article fetching
   - Implements dual-mode strategy: HTTP requests (primary) + Playwright (fallback)
   - Zhihu and Xiaohongshu are Playwright-first: their HTTP endpoints return 403 / are anti-bot protected

2. **Browser Login State (persistent profile)**
   - `_launch_context(playwright, headless)` (`fetcher.py:120`): `chromium.launch_persistent_context(profile_dir, channel='msedge')`, reuses the local Edge install and the profile in `.browser-profile/`
   - `login(url=None)` (`fetcher.py:178`): opens a headed browser so the user can log in manually; state is kept in the profile dir
   - `get_browser_cookies(domain)` (`fetcher.py:132`) / `get_browser_cookie_header(domain)` (`fetcher.py:156`): read cookies from the persistent profile (launches a headless context, cached per domain)
   - `_headers_with_browser_cookies(url)` (`fetcher.py:161`): attaches matching cookies to plain `requests` calls
   - `_context_has_cookies(context, domain)` (`fetcher.py:173`): used inside Playwright flows to decide whether `.env` cookie fallback is needed
   - Defaults: `DEFAULT_BROWSER = 'edge'`, `DEFAULT_PROFILE_DIR = .browser-profile` (gitignored), env overrides `FETCHER_BROWSER` / `FETCHER_PROFILE_DIR`
   - Cookie priority: browser login state first, `.env` (`ZHIHU_COOKIE` / `XIAOHONGSHU_COOKIE`) only as fallback

3. **JS object parsing**
   - `loads_js_object(js_text)` (`fetcher.py:48`): parses JS object literals embedded in pages; normalizes `undefined` → `null`, `new Set(...)` → `[]`, `new Map(...)` → `{}` before `json.loads`
   - Used for Xiaohongshu `window.__INITIAL_STATE__` (contains `new Set([])` / `new Map([])`)

4. **Platform-Specific Fetch Methods**
   - Zhihu: `fetch_zhihu_article()` (`fetcher.py:211`) goes straight to `fetch_with_playwright(url, 'zhihu')` when Playwright is available (HTTP returns 403)
   - Zhihu parsing: `_extract_zhihu_article_data()` (`fetcher.py:1277`) handles
     1) new pages: `<script id="js-initialData">` → `initialState.entities.articles`
     2) old pages: `window.__INITIAL_STATE__` → `article`
     3) DOM fallback: `h1.Post-Title` + `div.Post-RichText`
     then `_parse_zhihu_from_html()` (`fetcher.py:1342`) downloads images and writes Markdown
   - Xiaohongshu: `fetch_xiaohongshu_note()` (`fetcher.py:850`) → `_fetch_xhs_with_playwright()` (`fetcher.py:944`)
     - waits `load` + `#detail-title`; detects `/404` redirect (missing/expired `xsec_token`) with a clear error
     - parses `__INITIAL_STATE__.note.noteDetailMap` in `_parse_xhs_note_data()` (`fetcher.py:994`)
     - `xsec_token` in the URL must be preserved (only share links work)
   - Toutiao: `fetch_toutiao_article()` uses Playwright
   - Title-only: `get_title()` (`fetcher.py:1575`) routes to `_get_zhihu_title()` (`fetcher.py:1639`, Playwright fallback `_get_zhihu_title_with_playwright()`), `_get_xiaohongshu_title()` (`fetcher.py:1721`), `_get_toutiao_title()`, or generic extraction

5. **Content Processing**
   - `parse_content_to_markdown()` (`fetcher.py:608`): HTML → Markdown; image URL priority `data-src` → `src` → `data-original` → `data-url`
   - `download_image()` (`fetcher.py:443`): single image download, records `image_map[url] = filename`
   - `extract_images_from_content()` (`fetcher.py:552`): batch image extraction (threaded)
   - Image download priority in platform parsers must match `parse_content_to_markdown()` so the local filename is found (Zhihu uses `data-src` → `src` → `data-actualsrc` → `data-original`)

6. **Generic Fetch** (`fetcher.py:1833`)
   - `requests` with browser cookies attached; on failure falls back to `fetch_with_playwright(url, 'general')`

### Output & Result Reporting

- Markdown files: `output/YYYYMMDD_标题.md` (date prefix optional), images in `output/images/YYYYMMDDHHMM_NNN.ext`
- YAML front matter: `title`, `author`, `date`, `url`
- `main()` prints `✓ 成功！文章已保存到: <path>` on success, `✗ 抓取失败: <reason>` on failure, and returns exit code 1 on failure
- Fetch result dict: `success`, `title`, `author`, `md_path`, `images_count`, `url` (or `error`)

## Key Files

- `fetcher.py`: main application (~2123 lines)
- `requirements.txt` / `pyproject.toml`: dependencies (requests, beautifulsoup4, python-dotenv, playwright)
- `.env.example`: fallback cookie template (commented out by default)
- `.browser-profile/`: browser login state (gitignored, never commit)
- `output/`: default output directory
- `docs/ChangeLog.md`: changelog

## Configuration

### Command Line Arguments
- `url`: target article URL (optional when `--login` is used)
- `-t, --title-only`: extract title only
- `-o, --output`: Markdown output directory
- `-i, --images`: image output directory
- `--no-date-prefix`: disable date prefix in filenames
- `--login [URL]`: open browser to log in once (no URL = Zhihu + Xiaohongshu tabs)
- `--browser edge|chrome|chromium`: browser channel (default edge)
- `--profile-dir`: persistent profile directory (default `.browser-profile`)

### Environment Variables
- `FETCHER_BROWSER`, `FETCHER_PROFILE_DIR`: override browser / profile dir
- `ZHIHU_COOKIE`, `XIAOHONGSHU_COOKIE`: fallback cookies when the browser profile has none

## Supported Platforms

### Perfect Support
- WeChat Articles
- GitHub Pages
- Blog platforms (Juejin, CSDN, CNBlogs)
- News sites (Tencent, Sina, NetEase, Sohu)

### Login Required (browser login via `--login`)
- **Zhihu**: Playwright-first; login state from `.browser-profile/`
- **Xiaohongshu**: Playwright-first; login state from `.browser-profile/`; share links must keep `xsec_token`

### Generic Support
- Most static web articles

## Development Patterns

### Adding New Platform Support
1. Add URL detection method (`is_platform_url()`)
2. Implement platform-specific fetch method
3. Add site-specific title extraction to `get_title()`
4. Update main `fetch()` method routing

### Error Handling
- HTTP failures trigger Playwright fallback
- Playwright errors return `{'success': False, 'error': ...}` and are printed by `main()`
- Never fail silently: `main()` always reports the error reason

### Performance Notes
- Threaded image downloading
- Session reuse for multiple requests
- Browser cookie reads launch a headless persistent context and are cached per domain per process

## Recent Changes (v2.3.0)

- Browser login state via Playwright persistent Edge profile (`--login`, `--browser`, `--profile-dir`); `.env` cookies are fallback only
- Zhihu: Playwright-first (HTTP 403), supports new `js-initialData` page structure + DOM fallback
- Xiaohongshu: tolerant JS object parsing (`loads_js_object`), clear error for missing `xsec_token`
- Image download order aligned with Markdown conversion
- Clear success path / failure reason output
