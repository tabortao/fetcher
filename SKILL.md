# Fetcher - 网页文章爬取工具技能说明

## 技能简介

Fetcher 是一个将网页文章转换为 Markdown 格式并自动下载图片的工具。适用于内容采集、离线阅读、知识管理等场景。

## 快速开始

### 环境安装

```bash
# 创建虚拟环境
uv venv

# 安装依赖
uv pip install -r requirements.txt

# 安装浏览器驱动（可选，用于Playwright备用方案）
uv run playwright install chromium
```

### 基础使用

```bash
# 抓取文章
uv run python fetcher.py <URL>

# 仅获取标题
uv run python fetcher.py <URL> --title-only

# 文件名不包含日期前缀（默认包含，如：20260310_文章标题.md）
uv run python fetcher.py <URL> --no-date-prefix

# 指定输出目录
uv run python fetcher.py <URL> -o ./output -i ./images
```

## 核心功能

1. **智能内容提取**：自动识别并提取标题、作者、发布时间
2. **格式转换**：将 HTML 转换为标准 Markdown 格式
3. **图片下载**：自动下载所有图片，命名格式为 `时间戳_序号.扩展名`
4. **双模式抓取**：
   - 主模式：HTTP 请求（快速、轻量）
   - 备用模式：Playwright 浏览器自动化（支持动态页面、需登录网站）
5. **特殊网站支持**：微信公众号、知乎（需Cookie）、小红书（需Cookie）、GitHub等

## 参数说明

| 参数 | 说明 |
|------|------|
| `url` | 要抓取的文章URL（必填） |
| `-t, --title-only` | 仅获取文章标题，不下载内容 |
| `--no-date-prefix` | 文件名不包含日期前缀 |
| `-o, --output` | Markdown文件输出目录 |
| `-i, --images` | 图片保存目录 |

## Cookie 配置

对于知乎、小红书等需要登录的网站：

1. 复制配置模板：
```bash
cp .env.example .env
```

2. 获取Cookie：
   - 登录目标网站
   - F12 打开开发者工具 → Network → 刷新页面 → 点击任意请求 → Headers → 复制 Cookie

3. 编辑 `.env` 文件：
```
ZHIHU_COOKIE=你的知乎Cookie
XIAOHONGSHU_COOKIE=你的小红书Cookie
```

## 输出结构

```
output/
├── 20260310_文章标题.md    # Markdown文件（默认带日期前缀）
└── images/                 # 图片目录
    ├── 202603101421_001.jpg
    └── ...
```

## 支持的网站

- ✅ 微信公众号
- ✅ 博客平台（掘金、CSDN、博客园等）
- ✅ 新闻网站（腾讯、新浪、网易、搜狐等）
- ✅ GitHub
- ✅ 知乎（需Cookie）
- ✅ 小红书（需Cookie）
- ✅ 其他通用网页

## 使用技巧

1. **默认带日期前缀**：便于按时间归档管理
2. **使用 --no-date-prefix**：如果不需要日期前缀，添加此参数
3. **Playwright 自动启用**：HTTP 方式失败时自动启用浏览器自动化
4. **合理控制频率**：避免触发反爬虫机制

## 注意事项

- 遵守网站 robots.txt 协议
- 仅用于个人学习和研究
- 尊重原创作者版权
- 合理控制抓取频率

## 常见问题

**Q: 内容不完整怎么办？**
A: 已优化微信公众号文章抓取逻辑，如仍有问题可尝试使用 Playwright 备用方案。

**Q: 知乎/小红书无法访问？**
A: 需要配置 Cookie，参考上文"Cookie 配置"章节。

**Q: 动态内容无法获取？**
A: Playwright 备用方案会自动启用，确保已安装浏览器驱动。

## 项目文件

- `fetcher.py` - 主程序
- `requirements.txt` - 依赖列表
- `README.md` - 用户文档
- `SKILL.md` - AI 技能说明（本文件）
- `.env.example` - Cookie 配置模板
