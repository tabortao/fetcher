# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Fetcher is a powerful web article scraping tool that converts web articles to Markdown format with automatic image downloading. The tool supports multiple platforms including Zhihu, Xiaohongshu (Little Red Book), Toutiao, and generic websites.

## Key Commands

### Installation & Setup
```bash
# Install dependencies with uv (recommended)
uv sync
uv run playwright install chromium

# Or with pip
pip install -r requirements.txt
playwright install chromium

# Configure cookies for authenticated sites
cp .env.example .env
# Edit .env to add ZHIHU_COOKIE and XIAOHONGSHU_COOKIE
```

### Basic Usage
```bash
# Fetch full article
python fetcher.py https://example.com/article

# Get title only
python fetcher.py https://example.com/article --title-only

# Custom output directory
python fetcher.py https://example.com/article -o ./output -i ./images

# Disable date prefix in filename
python fetcher.py https://example.com/article --no-date-prefix
```

### Testing
```bash
# Run specific test files
python test/test_api.py
python test/test_zhihu.py
python test/test_xhs.py

# Test individual functionality
python -c "from fetcher import ArticleFetcher; f = ArticleFetcher(); print(f.get_title('https://zhuanlan.zhihu.com/p/2032012443468158422'))"
```

## Architecture

### Core Components

1. **ArticleFetcher Class** (`fetcher.py:19-1573`)
   - Main orchestrator for article fetching
   - Implements dual-mode strategy: HTTP requests (primary) + Playwright (fallback)
   - Handles site-specific logic for Zhihu, Xiaohongshu, and Toutiao

2. **Site Detection Methods** (`fetcher.py:82-92`)
   - `is_zhihu_url()`, `is_xiaohongshu_url()`, `is_toutiao_url()`
   - URL pattern matching for platform-specific handling

3. **Platform-Specific Fetch Methods**
   - `fetch_zhihu_article()` (`fetcher.py:94-250`): Extracts data from `window.__INITIAL_STATE__` JavaScript object
   - `fetch_xiaohongshu_note()` (`fetcher.py:252-400`): Uses GraphQL API endpoints
   - `fetch_toutiao_article()` (`fetcher.py:402-550`): Handles Toutiao's dynamic content

4. **Content Processing**
   - `parse_content_to_markdown()` (`fetcher.py:1100-1250`): HTML to Markdown conversion
   - `download_images()` (`fetcher.py:1000-1100`): Parallel image downloading with threading
   - `get_title()` (`fetcher.py:1257-1306`): Multi-strategy title extraction

5. **Playwright Fallback** (`fetcher.py:600-800`)
   - Automatic activation when HTTP requests fail
   - Browser automation for JavaScript-heavy sites

### Title Extraction Strategy

The `get_title()` method implements a hierarchical approach:
1. **Site-specific methods** for Zhihu, Xiaohongshu, Toutiao
2. **Meta tag extraction** (Open Graph, Twitter Card)
3. **HTML element parsing** (h1 tags, title tags)
4. **Content cleanup** (removing platform suffixes)

### Data Flow

```
URL Input
    ↓
Site Detection
    ↓
Platform-Specific Fetch or Generic Fetch
    ↓
Content Extraction & Parsing
    ↓
Markdown Conversion
    ↓
Image Downloading (Parallel)
    ↓
File Output (with date prefix)
```

## Key Files

- `fetcher.py`: Main application (1573 lines)
- `requirements.txt`: Dependencies (requests, beautifulsoup4, python-dotenv, playwright)
- `pyproject.toml`: Project configuration and metadata
- `.env.example`: Cookie configuration template
- `test/`: Test suite for different platforms
- `output/`: Default output directory for Markdown files

## Configuration

### Environment Variables (`.env`)
```
ZHIHU_COOKIE=your_zhihu_cookie_here
XIAOHONGSHU_COOKIE=your_xiaohongshu_cookie_here
```

### Command Line Arguments
- `url`: Target article URL (required)
- `-t, --title-only`: Extract title only
- `-o, --output`: Markdown output directory
- `-i, --images`: Image output directory
- `--no-date-prefix`: Disable date prefix in filenames

## Supported Platforms

### Perfect Support
- WeChat Articles
- GitHub Pages
- Blog platforms (Juejin, CSDN, CNBlogs)
- News sites (Tencent, Sina, NetEase, Sohu)

### Authentication Required
- **Zhihu**: Requires `ZHIHU_COOKIE` for full access
- **Xiaohongshu**: Requires `XIAOHONGSHU_COOKIE`

### Generic Support
- Most static web articles
- Custom HTML structures via fallback parsing

## Development Patterns

### Adding New Platform Support
1. Add URL detection method (`is_platform_url()`)
2. Implement platform-specific fetch method
3. Add site-specific title extraction to `get_title()`
4. Update main `fetch()` method routing

### Error Handling
- HTTP failures trigger Playwright fallback
- Graceful degradation for missing elements
- Comprehensive logging for debugging

### Performance Optimizations
- Threaded image downloading
- Session reuse for multiple requests
- Efficient HTML parsing with BeautifulSoup

## Recent Changes (v2.1.0)

- Added date prefix functionality (`--no-date-prefix`)