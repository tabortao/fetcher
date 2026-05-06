# Fetcher - 网页文章爬取工具

Fetcher 是一个功能强大的网页文章爬取工具，能够将任意网页文章转换为 Markdown 格式，并自动下载所有图片到本地。该工具特别适用于内容采集、离线阅读、知识管理等场景。

## 功能特性

### 智能内容提取

- ✅ 自动识别并提取文章标题、作者、发布时间
- ✅ 多层次标题提取策略（Open Graph、Twitter Card、H1、Title标签等）
- ✅ 智能识别正文内容区域（支持多种HTML结构）
- ✅ 完整保留文章结构和格式

### 格式转换

- ✅ 将 HTML 内容转换为标准 Markdown 格式
- ✅ 支持标题、段落、列表、引用、代码块等元素
- ✅ 支持表格、链接、图片等复杂结构
- ✅ 支持加粗、斜体、删除线等文本样式

### 图片处理

- ✅ 自动识别并下载文章中的所有图片
- ✅ 支持多种图片格式：jpg/png/gif/webp/svg/bmp
- ✅ 智能图片命名：时间戳\_序号.扩展名（如：202603101421\_001.jpg）
- ✅ 自动检测图片格式（基于 URL 和 Content-Type）
- ✅ 图片保存到独立的 images 目录

### 双模式抓取策略

- ✅ **主模式（HTTP请求）**：快速、轻量，适用于大多数静态网页
- ✅ **备用模式（Playwright）**：当主模式失败时自动启用，模拟真实浏览器
  - 支持 JavaScript 动态渲染的页面
  - 支持需要登录验证的网站（配合Cookie）
  - 支持有反爬虫机制的网站

### 文件命名

- ✅ 默认文件名包含日期前缀（如：`20260310_文章标题.md`）
- ✅ 可选参数 `--no-date-prefix` 不包含日期前缀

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

# 安装Playwright浏览器（推荐，用于备用方案）
uv run playwright install chromium
```

### 使用 pip

```bash
# 创建虚拟环境
python -m venv .venv

# 激活虚拟环境
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装Playwright浏览器（推荐，用于备用方案）
playwright install chromium
```

## 使用方法

### 基础用法

```bash
# 抓取文章，保存到脚本所在目录的output文件夹
python fetcher.py https://example.com/article

# 仅获取文章标题（不下载内容）
python fetcher.py https://example.com/article --title-only

# 文件名不包含日期前缀（默认包含，如：20260310_文章标题.md）
python fetcher.py https://example.com/article --no-date-prefix 
```

### 指定输出目录

```bash
# 指定Markdown文件输出目录
python fetcher.py https://example.com/article -o ./my_output

# 指定图片保存目录
python fetcher.py https://example.com/article -i ./my_images

# 同时指定输出目录和图片目录
python fetcher.py https://example.com/article -o ./my_output -i ./my_images
```

### 参数说明

| 参数                 | 说明                                   |
| ------------------ | ------------------------------------ |
| `url`              | 要抓取的文章URL（必填）                        |
| `-t, --title-only` | 仅获取文章标题，不下载内容                        |
| `--no-date-prefix` | 文件名不包含日期前缀（默认包含，如：20260310\_文章标题.md） |
| `-o, --output`     | Markdown文件输出目录（默认为脚本所在目录的output文件夹）  |
| `-i, --images`     | 图片保存目录（默认为输出目录下的images文件夹）           |

## Cookie 配置（可选）

对于需要登录的网站（知乎、小红书），需要配置Cookie：

### 知乎文章抓取配置

1. 复制配置文件模板：

```bash
cp .env.example .env
```

1. 获取知乎Cookie：
   - 登录知乎网站 <https://www.zhihu.com>
   - 按 F12 打开开发者工具
   - 切换到 Network 标签
   - 刷新页面，点击任意请求
   - 在 Headers 中找到 Cookie 字段，复制完整内容
2. 编辑 `.env` 文件，填入Cookie：

```
ZHIHU_COOKIE=你的知乎Cookie内容
```

### 小红书笔记抓取配置

1. 获取小红书Cookie：
   - 登录小红书网站 <https://www.xiaohongshu.com>
   - 按 F12 打开开发者工具
   - 切换到 Network 标签
   - 刷新页面，点击任意请求
   - 在 Headers 中找到 Cookie 字段，复制完整内容
2. 编辑 `.env` 文件，填入Cookie：

```
XIAOHONGSHU_COOKIE=你的小红书Cookie内容
```

## 输出示例

```
正在抓取文章: https://mp.weixin.qq.com/s/xxxxx

标题: 示例文章标题
作者: 公众号名称
发布时间: 2026年3月10日

找到 5 张图片，开始下载...

  ✓ 下载图片 1: 202603101421_001.jpg
  ✓ 下载图片 2: 202603101421_002.jpg
  ✓ 下载图片 3: 202603101421_003.jpg
  ✓ 下载图片 4: 202603101421_004.jpg
  ✓ 下载图片 5: 202603101421_005.jpg

成功下载 5 张图片

✓ 文章已保存: C:\path\to\output\20260310_示例文章标题.md
✓ 图片已保存到: C:\path\to\output\images
```

## 输出结构

```
output/
├── 20260310_文章标题.md    # 生成的Markdown文件（默认带日期前缀）
└── images/                 # 图片目录
    ├── 202603101421_001.jpg
    ├── 202603101421_002.png
    └── ...
```

## Markdown 文件格式

生成的 Markdown 文件包含：

```markdown
# 文章标题

**作者：** 作者名称

**发布时间：** 2026-03-10

---

文章正文内容...

![图片说明](images/202603101421_001.jpg)

更多内容...

---

**原文链接：** https://example.com/article
```

## 支持的网站

### 完美支持

- ✅ 微信公众号文章
- ✅ GitHub 项目页面
- ✅ 各类博客平台（掘金、CSDN、博客园等）
- ✅ 新闻网站（腾讯新闻、新浪新闻、网易新闻、搜狐新闻、今日头条等）

### 需要Cookie配置

- ✅ 知乎专栏
- ✅ 小红书笔记

### 通用支持

- ✅ 其他大多数网页文章

## 内容提取策略

### 标题提取优先级

1. Open Graph `<meta property="og:title">`
2. Twitter Card `<meta name="twitter:title">`
3. 微信公众号专有 `<h1 class="rich_media_title">`
4. 普通 `<h1>` 标签
5. 页面 `<title>` 标签

### 正文内容提取优先级

1. 微信公众号专有 `<div id="js_content">`
2. `<article>` 标签
3. 常见类名选择器（content, article, post, entry）
4. `<main>` 标签
5. 页面 `<body>` 作为最后备选

## 使用场景

### 内容采集

- 批量采集博客文章
- 收集技术文档
- 整理新闻资讯

### 离线阅读

- 保存网页文章到本地
- 创建个人知识库
- 归档重要文章

### 内容迁移

- 从其他平台迁移到 Markdown 博客
- 格式转换和内容整理
- 图片本地化处理

### 数据分析

- 提取文章内容进行分析
- 收集训练数据
- 内容挖掘和研究

## 注意事项

### 使用限制

1. 部分网站可能有严格的反爬虫机制
2. 需要登录的内容必须配置 Cookie
3. JavaScript 动态加载的内容需要 Playwright 支持
4. 某些特殊布局可能无法准确提取正文

### 合规使用

1. ⚠️ 请遵守网站的 robots.txt 协议和使用条款
2. ⚠️ 合理控制抓取频率，避免对服务器造成压力
3. ⚠️ 仅用于个人学习和研究目的
4. ⚠️ 尊重原创作者的版权
5. ⚠️ 不要用于商业用途或非法目的

## 故障排查

### 内容不完整

- **原因**：HTML 结构特殊，正文区域识别错误
- **解决**：工具已优化微信公众号文章抓取，如仍有问题可检查输出日志

### 图片下载失败

- **原因**：图片 URL 需要特殊处理或已失效
- **解决**：检查图片 URL 格式，可能需要添加特殊参数

### 知乎/小红书无法访问

- **原因**：Cookie 未配置或已失效
- **解决**：重新获取 Cookie 并更新 `.env` 文件

### Playwright 未生效

- **原因**：浏览器驱动未安装
- **解决**：运行 `playwright install chromium` 或 `uv run playwright install chromium`

### 动态内容无法获取

- **原因**：主模式 HTTP 请求失败
- **解决**：自动启用 Playwright 备用方案（需先安装浏览器驱动）

## 技术架构

### 核心模块

- **ArticleFetcher 类**：主抓取器类
  - `fetch(url)` - 主抓取方法
  - `get_title(url)` - 仅获取标题
  - `fetch_zhihu_article(url)` - 知乎专用方法
  - `fetch_xiaohongshu_note(url)` - 小红书专用方法
  - `fetch_with_playwright(url, site_type)` - Playwright 备用方案
  - `parse_content_to_markdown(content_div)` - HTML 转 Markdown

### 依赖库

```
requests>=2.28.0           # HTTP 请求
beautifulsoup4>=4.11.0     # HTML 解析
python-dotenv>=1.0.0       # 环境变量管理
playwright>=1.40.0         # 浏览器自动化（可选）
```

## 项目文件

```
fetcher/
├── fetcher.py          # 主程序
├── requirements.txt    # 依赖列表
├── README.md          # 说明文档（本文件）
├── SUPPORTED_SITES.md # 支持网站列表
├── SKILL.md           # AI技能说明
└── .env.example       # Cookie配置模板
```

## 版本历史

- **v2.1.0** (2026-03-11)
  - 添加文件名日期前缀功能（`--no-date-prefix` 参数）
  - 修复微信公众号文章内容不完整的问题
  - 优化 `<p>` 标签的 Markdown 转换逻辑
  - 改进段落加粗检测
- **v2.0.0** (2026-03-10)
  - 添加 Playwright 自动备用方案
  - 支持知乎和小红书（需 Cookie）
  - 添加 `--title-only` 参数
- **v1.0.0** (2026-03-10)
  - 初始版本
  - 支持通用网页抓取
  - 支持 Markdown 转换和图片下载

