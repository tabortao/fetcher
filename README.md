# Fetcher - 网页文章爬取工具

将网页文章转换为Markdown格式并下载图片到本地。

## 功能特性

- ✅ 支持通用网页抓取（微信公众号、博客、新闻网站等）
- ✅ 自动提取标题、作者、发布时间
- ✅ HTML内容转换为Markdown格式
- ✅ 下载文章中的所有图片到本地
- ✅ 图片命名格式：`时间戳_序号.扩展名`（如：`202603101421_001.jpg`）
- ✅ 支持多种图片格式（jpg/png/gif/webp/svg/bmp）
- ✅ 支持表格、代码块、引用等Markdown元素
- ✅ 文件名默认包含日期前缀（如：`20260310_文章标题.md`）

## 安装

### 使用 uv（推荐）

[uv](https://docs.astral.sh/uv/) 是一个极速的 Python 包管理器。

```bash
# 创建虚拟环境
uv venv

# 安装依赖
uv pip install -r requirements.txt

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

## 知乎文章抓取配置（可选）

如果要抓取知乎专栏文章，需要配置Cookie：

1. 复制配置文件模板：
```bash
cp .env.example .env
```

2. 获取知乎Cookie：
   - 登录知乎网站 https://www.zhihu.com
   - 按 F12 打开开发者工具
   - 切换到 Network 标签
   - 刷新页面，点击任意请求
   - 在 Headers 中找到 Cookie 字段，复制完整内容

3. 编辑 `.env` 文件，填入Cookie：
```
ZHIHU_COOKIE=你的知乎Cookie内容
```

## 小红书笔记抓取配置（可选）

如果要抓取小红书笔记，需要配置Cookie：

1. 获取小红书Cookie：
   - 登录小红书网站 https://www.xiaohongshu.com
   - 按 F12 打开开发者工具
   - 切换到 Network 标签
   - 刷新页面，点击任意请求
   - 在 Headers 中找到 Cookie 字段，复制完整内容

2. 编辑 `.env` 文件，填入Cookie：
```
XIAOHONGSHU_COOKIE=你的小红书Cookie内容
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

| 参数 | 说明 |
|------|------|
| `url` | 要抓取的文章URL（必填） |
| `-t, --title-only` | 仅获取文章标题，不下载内容 |
| `--no-date-prefix` | 文件名不包含日期前缀（默认包含，如：20260310_文章标题.md） |
| `-o, --output` | Markdown文件输出目录（默认为脚本所在目录的output文件夹） |
| `-i, --images` | 图片保存目录（默认为输出目录下的images文件夹） |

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

## 文件结构

```
fetcher/
├── fetcher.py          # 主程序
├── requirements.txt    # 依赖列表
├── README.md          # 说明文档
└── output/            # 输出目录（默认）
    ├── 20260310_文章标题.md    # 生成的Markdown文件（带日期前缀）
    └── images/        # 图片目录
        ├── 202603101421_001.jpg
        ├── 202603101421_002.png
        └── ...
```

## 支持的网站

- ✅ 微信公众号文章
- ✅ 各类博客平台（掘金、CSDN、博客园等）
- ✅ 新闻网站（腾讯新闻、新浪新闻、网易新闻、搜狐新闻等）
- ✅ GitHub 项目页面
- ✅ 知乎专栏（需要Cookie）
- ✅ 小红书笔记（需要Cookie）
- ✅ 其他通用网页

## 抓取策略

Fetcher 采用双模式抓取策略：

1. **主模式（HTTP请求）**：快速、轻量，适用于大多数静态网页
2. **备用模式（Playwright）**：当主模式失败时自动启用，模拟真实浏览器，支持：
   - JavaScript动态渲染的页面
   - 需要登录验证的网站（配合Cookie）
   - 有反爬虫机制的网站

## 注意事项

1. 请遵守网站的robots.txt协议和使用条款
2. 部分网站可能有反爬虫机制，建议适当控制抓取频率
3. 图片下载失败时会跳过并继续处理其他内容
4. 对于知乎和小红书，需要在 `.env` 文件中配置有效的Cookie
