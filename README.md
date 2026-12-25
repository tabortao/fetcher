# Fetcher

<h1 align="center">Fetcher</h1>
<p align="center">
  网页文章爬取工具，一键转 Markdown

  智能内容提取 · HTML 转 Markdown · 图片自动下载 · 双模式抓取
</p>
<p align="center">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square&logo=python" alt="Python">
  <img src="https://img.shields.io/badge/requests-2.28%2B-222222?style=flat-square" alt="Requests">
  <img src="https://img.shields.io/badge/BeautifulSoup-4.11%2B-109989?style=flat-square" alt="BeautifulSoup">
  <img src="https://img.shields.io/badge/Playwright-可选-4EAA25?style=flat-square&logo=playwright" alt="Playwright">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License">
  <a href="docs/ChangeLog.md"><img src="https://img.shields.io/badge/changelog-keep%20a%20changelog-2ea44f?style=flat-square" alt="Changelog"></a>
</p>

## 概述

Fetcher 是一个功能强大的网页文章爬取工具，能够将任意网页文章转换为 Markdown 格式，并自动下载所有图片到本地。支持知乎、小红书等需要登录的平台（默认复用本机 Edge 登录态），特别适用于内容采集、离线阅读、知识管理等场景。

## 功能特性

### 🎯 智能内容提取

- 自动识别并提取文章标题、作者、发布时间
- 多层次标题提取策略（Open Graph、Twitter Card、H1、Title 等）
- 智能识别正文内容区域（支持多种 HTML 结构）
- 完整保留文章结构和格式

### 📝 格式转换

- 将 HTML 内容转换为标准 Markdown 格式
- 支持标题、段落、列表、引用、代码块等元素
- 支持表格、链接、图片等复杂结构
- 支持加粗、斜体、删除线等文本样式

### 🖼️ 图片处理

- 自动识别并下载文章中的所有图片
- 支持多种图片格式：jpg / png / gif / webp / svg / bmp
- 智能图片命名：时间戳\_序号.扩展名（如 `202603101421_001.jpg`）
- 自动检测图片格式（基于 URL 和 Content-Type）
- 多线程并发下载
- 图片保存到独立目录（默认 `images/`，可用 `-i` 指定）；Markdown 内图片链接前缀与该目录保持一致

### 🔀 双模式抓取策略

- **主模式（HTTP 请求）**：快速、轻量，适用于大多数静态网页
- **浏览器模式（Playwright + 本地 Edge）**：复用本机 Edge 登录态（持久化配置目录 `.browser-profile/`）
  - 支持 JavaScript 动态渲染的页面
  - 支持需要登录验证的网站（知乎、小红书默认走浏览器模式）
  - 支持有反爬虫机制的网站

### 📁 文件命名

- 默认文件名包含日期前缀（如 `20260310_文章标题.md`）
- 可选参数 `--no-date-prefix` 不包含日期前缀

## 安装

### 使用 uv（推荐）

[uv](https://docs.astral.sh/uv/) 是一个极速的 Python 包管理器。

```bash
# 创建虚拟环境
uv venv

# 安装依赖（方式一：使用 requirements.txt）
uv pip install -r requirements.txt

# 安装依赖（方式二：使用 uv sync，推荐）
uv sync

# 安装 Playwright 浏览器（默认使用本机 Edge，一般无需额外安装；如需 chromium 渠道再执行）
uv run playwright install chromium
```

### 使用 pip

```bash
# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器（推荐，用于备用方案）
playwright install chromium
```

## 使用方法

### 基础用法

```bash
# 抓取文章，保存到 output 目录
python fetcher.py https://example.com/article

# 使用 uv 运行（推荐）
uv run python fetcher.py https://example.com/article

# 抓取小红书笔记
uv run python fetcher.py "https://www.xiaohongshu.com/discovery/item/xxxxxxxxxxxx"

# 仅获取文章标题（不下载内容）
python fetcher.py https://example.com/article --title-only

# 文件名不包含日期前缀
python fetcher.py https://example.com/article --no-date-prefix
```

### 指定输出目录

```bash
# 指定 Markdown 文件输出目录
python fetcher.py https://example.com/article -o ./my_output

# 指定图片保存目录
python fetcher.py https://example.com/article -i ./my_images

# 同时指定输出目录和图片目录
python fetcher.py https://example.com/article -o ./my_output -i ./my_images
```

> md 内图片链接前缀跟随 `-i` 指定的图片目录（取相对 `-o` 输出目录的目录名）：默认 `images/`，`-i ./my_images` 时写 `my_images/`，二者不会错位。

### 归档到 ArcMD 剪藏

按年月目录归档，图片入当月 `assets\`（年、月按当天日期动态建目录，如 2027 年 1 月 → `2027\01\`）：

```bash
uv run python fetcher.py https://example.com/article -o "D:\ArcMD\剪藏\YYYY\MM" -i "D:\ArcMD\剪藏\YYYY\MM\assets"
```

- Markdown 存当月目录，图片存当月 `assets\`，md 链接前缀为 `assets/`。
- 剪藏内容不写入 Personal 日记、不进 Diary.db.md。

### 参数说明

| 参数 | 说明 |
|------|------|
| `url` | 要抓取的文章 URL（必填） |
| `-t, --title-only` | 仅获取文章标题，不下载内容 |
| `--no-date-prefix` | 文件名不包含日期前缀 |
| `-o, --output` | Markdown 文件输出目录（默认为 `output/`） |
| `-i, --images` | 图片保存目录（默认 `output/images/`）；md 链接前缀与该目录一致 |
| `--login [URL]` | 打开浏览器登录一次，保存登录态 |
| `--browser` | 浏览器类型：edge / chrome / chromium（默认 edge） |
| `--profile-dir` | 浏览器登录态配置目录（默认 `.browser-profile/`） |

## 登录态配置（浏览器登录，推荐）

需要登录才能访问的网站，直接复用本机浏览器登录态，默认使用 Microsoft Edge：

```bash
# 打开 Edge 登录一次（会同时打开知乎、小红书标签页），登录态保存在 .browser-profile/ 目录
uv run python fetcher.py --login

# 之后直接抓取，自动带上登录态
uv run python fetcher.py https://zhuanlan.zhihu.com/p/xxxx
```

- 登录态保存在 `.browser-profile/`（已加入 `.gitignore`），不要提交到版本库
- 只登录指定网站：`uv run python fetcher.py --login https://www.zhihu.com`
- 可选参数：`--browser chrome|chromium|edge`（默认 edge）、`--profile-dir` 指定配置目录
- 打开登录窗口后，可在浏览器里登录多个网站，按回车即保存

## Cookie 配置（可选兜底）

浏览器登录态没有命中时，才会回退到 `.env` 中的 Cookie：

```bash
cp .env.example .env
```

- `ZHIHU_COOKIE`：知乎 Cookie
- `XIAOHONGSHU_COOKIE`：小红书 Cookie

> 💡 **小红书抓取说明**：由于小红书反爬机制升级，HTTP 直接请求已不可靠。Fetcher 会自动使用 Playwright 浏览器模式渲染页面，需先执行 `uv run playwright install chromium`。分享链接中的 `xsec_token` 参数必须保留。

## 支持的网站

### ✅ 完美支持

- **微信公众号** 文章（普通图文与"图片轮播"消息均支持；轮播图从页面内嵌数据 `picture_page_info_list` 读取并按顺序归档）
- **GitHub** 项目页面
- 各类博客平台（掘金、CSDN、博客园等）
- 新闻网站（腾讯、新浪、网易、搜狐、今日头条等）

### 🔐 需登录态

- **知乎** 专栏文章
- **小红书** 笔记（分享链接、探索链接均支持）

### 🌐 通用支持

- 其他大多数静态网页文章

## 输出示例

```
正在抓取小红书笔记: https://www.xiaohongshu.com/discovery/item/xxxxxx

笔记ID: xxxxxx
使用 Playwright 浏览器模式抓取...

标题: 示例笔记标题
作者: 作者昵称

找到 8 张图片，开始下载...

  ✓ 下载图片 1: 202606301855_001.webp
  ✓ 下载图片 2: 202606301855_002.webp
  ...

成功下载 8 张图片

✓ 笔记已保存: output/20260630_示例笔记标题.md
✓ 图片已保存到: output/images
```

## 输出结构

```
output/
├── 20260630_文章标题.md    # Markdown 文件（默认带日期前缀）
└── images/                 # 图片目录（默认；可用 -i 改为 assets 等目录）
    ├── 202606301421_001.jpg
    ├── 202606301421_002.png
    └── ...
```

### Markdown 文件格式

生成的 Markdown 文件包含 YAML front matter：

```markdown
---
title: "文章标题"
author: "作者名称"
url: "https://example.com/article"
---

![图片说明](images/202606301421_001.jpg)

> 图片链接前缀为图片目录名（默认 `images/`；`-i` 指定 `assets` 时为 `assets/`），与实际图片保存目录一致。

文章正文内容...

---

**原文链接：** https://example.com/article
```

## 使用 uv 运行

本项目使用 `uv` 管理依赖，推荐统一用 `uv run` 执行命令：

```bash
uv sync                          # 安装依赖
uv run python fetcher.py <URL>   # 运行抓取
uv run python fetcher.py --login # 登录一次
```

## 技术架构

### 核心模块

| 方法 | 描述 |
|------|------|
| `fetch(url)` | 主抓取方法，自动路由 |
| `get_title(url)` | 仅获取标题 |
| `login(url)` | 打开浏览器登录一次，保存登录态 |
| `get_browser_cookies(domain)` | 从浏览器登录态读取 Cookie |
| `_launch_context()` | 启动持久化 Edge 浏览器上下文 |
| `fetch_zhihu_article(url)` | 知乎专用抓取（浏览器模式） |
| `fetch_wechat_article(url)` | 微信公众号专用抓取（浏览器渲染，含图片轮播消息） |
| `_extract_zhihu_article_data()` | 知乎页面数据提取（兼容新版 `js-initialData`） |
| `fetch_xiaohongshu_note(url)` | 小红书专用抓取 |
| `_fetch_xhs_with_playwright()` | 小红书 Playwright 模式 |
| `_fetch_xhs_with_http()` | 小红书 HTTP 备用模式 |
| `_extract_xhs_note_id()` | 小红书 URL 解析 |
| `_parse_xhs_note_data()` | 小红书数据解析 |
| `loads_js_object()` | 解析页面内嵌 JS 对象（容错 `undefined` / `new Set` / `new Map`） |
| `parse_content_to_markdown()` | HTML → Markdown |

### 依赖库

```
requests>=2.28.0           # HTTP 请求
beautifulsoup4>=4.11.0     # HTML 解析
python-dotenv>=1.0.0       # 环境变量管理
playwright>=1.40.0         # 浏览器自动化（浏览器模式 / 登录态）
```

## 项目结构

```
fetcher/
├── fetcher.py           # 主程序
├── requirements.txt     # 依赖列表
├── pyproject.toml       # 项目配置
├── .env.example         # Cookie 兜底配置模板
├── README.md            # 说明文档（本文件）
├── CLAUDE.md            # AI 开发指引
├── SKILL.md             # 技能说明
├── SUPPORTED_SITES.md   # 支持网站清单
├── docs/                # 文档
│   └── ChangeLog.md
├── .browser-profile/    # 浏览器登录态（自动生成，已 gitignore）
└── output/              # 输出目录（已 gitignore）
```

## 常见问题

### 知乎 / 小红书抓取失败

- **现象**：`未检测到知乎登录态`、`笔记无法访问（缺少 xsec_token 或已删除）`
- **解决**：
  1. 先运行 `uv run python fetcher.py --login` 登录一次（会打开知乎、小红书标签页）
  2. 小红书链接必须用分享得到的完整链接，保留 `xsec_token` 参数
  3. 登录态保存在 `.browser-profile/`，如失效可重新 `--login`

### 内容不完整

- **原因**：HTML 结构特殊，正文区域识别失败
- **解决**：工具已针对主流平台优化，如仍有问题可检查输出日志

### 浏览器启动失败

- **原因**：未找到 Edge，或 `.browser-profile/` 被其他进程占用
- **解决**：确认已安装 Microsoft Edge；用 `--browser chrome|chromium` 切换浏览器；确认没有另一个 fetcher 进程在运行

### 动态内容无法获取

- **原因**：主模式 HTTP 请求失败
- **解决**：自动启用 Playwright 浏览器模式

## 文档

| 文档 | 描述 |
|------|------|
| [docs/ChangeLog.md](docs/ChangeLog.md) | 变更日志 |

## 合规使用

- ⚠️ 请遵守网站的 robots.txt 协议和使用条款
- ⚠️ 合理控制抓取频率，避免对服务器造成压力
- ⚠️ 仅用于个人学习和研究目的
- ⚠️ 尊重原创作者的版权
- ⚠️ 不要用于商业用途或非法目的

## 许可证

MIT License
