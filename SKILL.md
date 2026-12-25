---
name: fetcher
description: 抓取网页文章并转换为 Markdown、自动下载图片。当用户给出文章 URL 要求抓取/保存/转 Markdown，或提到抓取知乎专栏、小红书笔记、微信公众号文章时使用。
---

# Fetcher - 网页文章转 Markdown

项目目录：`D:\Code\Python\fetcher`（Git Bash: `/d/Code/Python/fetcher`），以下命令都在该目录下执行。

## 快速开始

```bash
uv sync                                   # 安装依赖（统一用 uv run 执行）
uv run python fetcher.py --login          # 登录一次（Edge 打开知乎+小红书标签页）
uv run python fetcher.py <URL>            # 抓取文章
```

## 常用命令

```bash
uv run python fetcher.py <URL>                      # 抓取文章到 output/
uv run python fetcher.py <URL> --title-only         # 仅获取标题
uv run python fetcher.py <URL> --no-date-prefix     # 文件名不带日期前缀
uv run python fetcher.py <URL> -o ./out -i ./imgs   # 指定输出/图片目录
uv run python fetcher.py --login [URL]              # 浏览器登录一次，保存登录态
uv run python fetcher.py --browser chrome           # 切换浏览器（默认 edge）
uv run python fetcher.py --profile-dir <dir>        # 指定登录态目录（默认 .browser-profile/）
```

## ArcMD 剪藏归档（约定）

收到「剪藏 + 链接」时，按下面命令归档到 ArcMD 剪藏空间；年、月按当天日期动态建目录（如 2027 年 1 月 → `2027\01\`）：

```bash
uv run python fetcher.py <URL> -o "D:\ArcMD\剪藏\YYYY\MM" -i "D:\ArcMD\剪藏\YYYY\MM\assets"
```

- Markdown 存当月目录，图片统一存当月 `assets\`，md 内图片链接前缀为 `assets/`。
- 链接前缀跟随 `-i` 指定的图片目录（取相对 `-o` 输出目录的目录名）；不传 `-i` 时默认 `images/`，不会出现图片存到一处、md 链接指向另一处的错位。
- 剪藏内容不写入 Personal 日记、不进 Diary.db.md。

## 登录态（默认 Edge）

- 需要登录的网站（知乎、小红书）先用 `--login` 在浏览器里登录一次，登录态保存在 `.browser-profile/`
- 之后抓取自动带上登录态；`.env` 的 `ZHIHU_COOKIE` / `XIAOHONGSHU_COOKIE` 仅作兜底
- 小红书链接必须用分享的完整链接，保留 `xsec_token` 参数
- 知乎、小红书默认走 Playwright 浏览器模式（HTTP 会被 403 / 反爬拦截）

## 输出

```
output/
├── 20261225_文章标题.md    # 默认带日期前缀
└── images/                # 图片目录（默认；用 -i 可改到 assets 等目录）
    └── 202612251421_001.jpg
```

md 内图片链接前缀与图片目录一致：默认 `images/`，`-i` 指定 `assets` 时写 `assets/`。

成功时输出 `✓ 成功！文章已保存到: <路径>`，失败时输出 `✗ 抓取失败: <原因>` 并返回非 0 退出码。

## 支持网站

微信公众号（普通图文 + 图片轮播消息，浏览器渲染读取内嵌轮播图）、GitHub、掘金、CSDN、博客园、新闻网站、知乎（需登录）、小红书（需登录，带 xsec_token）、今日头条、其他通用网页。

## 常见问题

- **未检测到登录态** → 先跑 `uv run python fetcher.py --login`
- **小红书"笔记无法访问"** → 链接缺 `xsec_token` 或笔记已删除
- **失败原因** → 看输出最后一行 `✗ 抓取失败: ...`

## 项目文件

- `fetcher.py` - 主程序
- `README.md` - 用户文档
- `CLAUDE.md` - 开发指引
- `docs/ChangeLog.md` - 变更日志
