# 支持的网站列表

Fetcher 是一个通用的网页文章爬取工具，理论上支持大多数网页。以下是经过测试验证的网站：

## ✅ 完美支持的网站

### 微信公众号
- **示例**: `https://mp.weixin.qq.com/s/xxxxx`
- **提取内容**: 标题、作者、发布时间、正文、图片；普通图文与"图片轮播"消息均支持（轮播图取自内嵌 `picture_page_info_list`）
- **测试文章**:
  - 腾讯版 OpenClaw 来了！无需部署，安装即用！（34张图片）
  - OpenClaw 用了一周，才明白 Skill 才是关键！（1张图片）

### GitHub
- **示例**: `https://github.com/user/repo`
- **提取内容**: 仓库标题、README内容、图片
- **测试文章**:
  - frankiejun/wxpush - 微信消息推送服务（1张图片）

### 腾讯新闻
- **示例**: `https://news.qq.com/rain/a/xxxxx`
- **提取内容**: 标题、作者、发布时间、正文、图片
- **测试文章**:
  - 以正确政绩观推动实现"十五五"良好开局（2张 webp 图片）

### AI工具集网站
- **示例**: `https://ai-bot.cn/sites/xxxxx`
- **提取内容**: 标题、发布时间、正文、图片
- **测试文章**:
  - WorkBuddy – 腾讯云推出的AI原生桌面智能体工作台（26张图片，含 png/svg/jpg）

### 掘金
- **示例**: `https://juejin.cn/post/xxxxx`
- **提取内容**: 标题、发布时间、正文、图片
- **测试文章**:
  - 再见 Openclaw，桌面端 Agent 起飞了！（28张 webp 图片）

### CSDN
- **示例**: `https://blog.csdn.net/xxx/article/details/xxxxx`
- **提取内容**: 标题、正文、图片
- **测试文章**:
  - 曝Windows 12将于今年发布？（7张图片，含 gif/png/jpg）

### 新浪新闻
- **示例**: `https://news.sina.com.cn/w/xxxxx.shtml`
- **提取内容**: 标题、发布时间、正文、图片
- **测试文章**:
  - 爆料！白宫讨论派兵夺取伊朗"石油岛"（31张图片）

### 网易新闻
- **示例**: `https://www.163.com/dy/article/xxxxx.html`
- **提取内容**: 标题、作者、发布时间、正文
- **测试文章**:
  - 是否刺杀伊朗新领袖？特朗普突然"共情"了

### 搜狐新闻
- **示例**: `https://www.sohu.com/a/xxxxx`
- **提取内容**: 标题、正文、图片
- **测试文章**:
  - 济南一女子卡里收到网恋男友转的10万元（18张 jpg 图片）

## 🔶 部分支持的网站

### 博客园
- **示例**: `https://www.cnblogs.com/xxx/p/xxxxx`
- **支持情况**: 基本支持
- **注意事项**: 标题可能提取到作者名，实际标题在正文中
- **测试文章**:
  - Jmeter中如何使用Bean Shell脚本（二）（5张 png 图片）

## ⚠️ 支持有限的网站

以下网站使用了前端动态渲染技术（SPA）或有访问限制：

### 知乎专栏（需登录）
- **示例**: `https://zhuanlan.zhihu.com/p/xxxxx`
- **状态**: 需要登录态
- **说明**: 先用 `uv run python fetcher.py --login https://www.zhihu.com` 在 Edge 登录一次即可（也可在 `.env` 配置 `ZHIHU_COOKIE` 兜底）
- **测试文章**:
  - 玩 OpenClaw 不花一分钱？替你扒光全球 10 大免费 Token 供应商（14张图片）

### 简书
- **示例**: `https://www.jianshu.com/p/xxxxx`
- **状态**: 访问受限
- **说明**: 返回"无权访问该页面"，可能有反爬虫机制或需要登录

### SegmentFault
- **示例**: `https://segmentfault.com/q/xxxxx` 或 `https://segmentfault.com/a/xxxxx`
- **状态**: 动态渲染
- **说明**: 使用 JavaScript 动态加载内容，无法获取

### 今日头条
- **示例**: `https://www.toutiao.com/article/xxxxx`
- **状态**: 动态渲染
- **说明**: 单页应用，内容通过 JavaScript 动态加载

## 📊 支持情况统计

| 分类 | 数量 | 网站 |
|------|------|------|
| ✅ 完美支持 | 9个 | 微信公众号、GitHub、腾讯新闻、AI工具集、掘金、CSDN、新浪新闻、网易新闻、搜狐新闻 |
| 🔶 部分支持 | 2个 | 博客园、知乎专栏（需要Cookie） |
| ⚠️ 支持有限 | 3个 | 简书、SegmentFault、今日头条 |

## 🎯 内容提取策略

Fetcher 采用多层提取策略，确保最大兼容性：

### 标题提取（优先级从高到低）
1. Open Graph `<meta property="og:title">`
2. Twitter Card `<meta name="twitter:title">`
3. 微信公众号专有 `<h1 class="rich_media_title">`
4. 普通 `<h1>` 标签
5. 页面 `<title>` 标签

### 作者提取
1. 微信公众号专有 `<a id="js_name">`
2. Meta 标签 `<meta name="author">`

### 发布时间提取
1. 微信公众号专有 `<em id="publish_time">`
2. Meta 标签 `<meta property="article:published_time">`
3. `<time>` 标签

### 正文内容提取
1. 微信公众号专有 `<div id="js_content">`
2. `<article>` 标签
3. 常见类名选择器（content, article, post, entry）
4. `<main>` 标签
5. 页面 `<body>` 作为最后备选

## 📷 图片支持

支持下载以下格式的图片：
- JPG / JPEG
- PNG
- GIF
- WebP
- SVG
- BMP

图片命名格式：`时间戳_序号.扩展名`（如：`202603101421_001.jpg`）

## 🔧 动态渲染网站的解决方案

对于使用 JavaScript 动态渲染的网站，未来可考虑以下方案：

1. **使用浏览器自动化工具**
   - Selenium
   - Playwright
   - Puppeteer

2. **模拟浏览器请求**
   - 添加 Cookie 支持
   - 模拟完整的浏览器 Headers

3. **API 接口抓取**
   - 分析网站的 API 接口
   - 直接请求数据接口

## ⚠️ 注意事项

### 可能遇到的问题

1. **动态加载内容**: 使用 JavaScript 动态渲染的页面可能无法完整抓取
2. **登录限制**: 需要登录才能查看的内容无法抓取
3. **反爬虫机制**: 部分网站有严格的反爬措施，可能需要降低抓取频率
4. **内容区域识别**: 某些特殊布局的页面可能无法准确提取正文

### 建议

- 遵守网站的 `robots.txt` 协议
- 合理控制抓取频率，避免对服务器造成压力
- 仅用于个人学习和研究目的
- 尊重原创作者的版权

## 🧪 测试你的网站

如果你不确定某个网站是否支持，可以直接尝试：

```bash
# 先测试是否能获取标题
python fetcher.py <URL> --title-only

# 如果能获取标题，再尝试完整抓取
python fetcher.py <URL>
```

## 📝 反馈与贡献

如果你发现 Fetcher 对某个网站支持不好，或者有新的网站需要支持，欢迎：
1. 提交 Issue 描述问题
2. 提供 URL 示例
3. 说明期望提取的内容

---

**最后更新**: 2026-03-10  
**测试网站数量**: 14个  
**完美支持率**: 64%（9/14）  
**综合支持率**: 93%（13/14，含Playwright备用方案）
