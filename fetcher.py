# -*- coding: utf-8 -*-
"""
文章抓取核心模块 - 支持通用网页抓取并转换为Markdown
"""

import requests
from bs4 import BeautifulSoup, NavigableString
import os
import re
import random
import time
import sys
import json
from datetime import datetime
from urllib.parse import urlparse, urljoin
from pathlib import Path
import mimetypes
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# 修复Windows终端编码问题
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

# 加载环境变量
load_dotenv()

# Playwright支持（可选）
try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
load_dotenv()

# 默认浏览器与持久化登录态配置目录
DEFAULT_BROWSER = 'edge'
DEFAULT_PROFILE_DIR = Path(__file__).parent / '.browser-profile'
BROWSER_CHANNELS = {
    'edge': 'msedge',
    'chrome': 'chrome',
    'chromium': None,
}


def loads_js_object(js_text):
    """解析内嵌在页面里的 JS 对象字面量（含 undefined / new Set([]) 等非标准 JSON 写法）"""
    s = js_text.strip()
    s = s.replace('undefined', 'null')
    s = re.sub(r'new\s+Set\s*\([^)]*\)', '[]', s)
    s = re.sub(r'new\s+Map\s*\([^)]*\)', '{}', s)
    return json.loads(s)


class ArticleFetcher:
    """通用网页文章抓取器"""
    
    def __init__(self, output_dir=None, images_dir=None, date_prefix=True, browser=None, profile_dir=None):
        """
        初始化抓取器
        
        Args:
            output_dir: Markdown文件输出目录，默认为脚本所在目录的output文件夹
            images_dir: 图片保存目录，默认为output_dir/images
            date_prefix: 文件名是否包含日期前缀，默认为True
            browser: 浏览器类型（edge/chrome/chromium），默认 edge
            profile_dir: 浏览器持久化配置目录，默认脚本所在目录的 .browser-profile
        """
        self.output_dir = Path(output_dir) if output_dir else Path(__file__).parent / 'output'
        self.images_dir = Path(images_dir) if images_dir else self.output_dir / 'images'
        # md 中图片链接相对 output_dir 的目录前缀（正斜杠），与实际保存目录保持一致
        try:
            self.images_prefix = self.images_dir.relative_to(self.output_dir).as_posix()
        except ValueError:
            self.images_prefix = self.images_dir.name
        self.date_prefix = date_prefix
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        
        # 确保目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.images_dir.mkdir(parents=True, exist_ok=True)
        
        # 图片计数器
        self.image_counter = 0
        # 图片映射表（原始URL -> 本地文件名）
        self.image_map = {}
        # 当前页面的基础URL
        self.base_url = None
        
        # 创建线程锁，确保线程安全
        self.lock = threading.Lock()
        
        # 创建requests会话对象，重用连接
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # 浏览器登录态（默认 Edge，持久化配置目录）
        self.browser = (browser or os.getenv('FETCHER_BROWSER') or DEFAULT_BROWSER).lower()
        env_profile = os.getenv('FETCHER_PROFILE_DIR')
        self.profile_dir = Path(profile_dir or env_profile) if (profile_dir or env_profile) else DEFAULT_PROFILE_DIR
        self._cookie_cache = {}

        # .env Cookie 作为兜底
        self.zhihu_cookie = os.getenv('ZHIHU_COOKIE', '')
        self.xiaohongshu_cookie = os.getenv('XIAOHONGSHU_COOKIE', '')
    
    def is_zhihu_url(self, url):
        """判断是否为知乎URL"""
        return 'zhihu.com' in url
    
    def is_xiaohongshu_url(self, url):
        """判断是否为小红书URL"""
        return 'xiaohongshu.com' in url or 'xhslink.com' in url

    def is_wechat_url(self, url):
        """判断是否为微信公众号URL"""
        return 'mp.weixin.qq.com' in url

    def is_toutiao_url(self, url):
        """判断是否为今日头条URL"""
        return 'toutiao.com' in url

    def _launch_context(self, playwright, headless=True):
        """启动使用本地 Edge（默认）的持久化浏览器上下文，自动复用登录态"""
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        channel = BROWSER_CHANNELS.get(self.browser, 'msedge')
        kwargs = {
            'headless': headless,
            'args': ['--disable-blink-features=AutomationControlled'],
        }
        if channel:
            kwargs['channel'] = channel
        return playwright.chromium.launch_persistent_context(str(self.profile_dir), **kwargs)

    def get_browser_cookies(self, domain):
        """从浏览器登录态读取指定域名的 Cookie 列表"""
        if not PLAYWRIGHT_AVAILABLE:
            return []
        if domain in self._cookie_cache:
            return self._cookie_cache[domain]
        if not self.profile_dir.exists():
            self._cookie_cache[domain] = []
            return []
        cookies = []
        try:
            with sync_playwright() as p:
                context = self._launch_context(p, headless=True)
                try:
                    all_cookies = context.cookies()
                finally:
                    context.close()
            d = domain.lstrip('.')
            cookies = [c for c in all_cookies if (c.get('domain') or '').lstrip('.').endswith(d)]
        except Exception as e:
            print(f"⚠️  读取 {self.browser} 浏览器 Cookie 失败: {e}")
        self._cookie_cache[domain] = cookies
        return cookies

    def get_browser_cookie_header(self, domain):
        """从浏览器登录态生成 Cookie 请求头字符串"""
        cookies = self.get_browser_cookies(domain)
        return '; '.join(f"{c['name']}={c['value']}" for c in cookies)

    def _headers_with_browser_cookies(self, url, base=None):
        """为请求头自动附加浏览器中该域名的登录态 Cookie"""
        headers = (base or self.headers).copy()
        host = urlparse(url).hostname or ''
        parts = host.split('.')
        domain = '.'.join(parts[-2:]) if len(parts) >= 2 else host
        cookie = self.get_browser_cookie_header(domain) if domain else ''
        if cookie:
            headers['Cookie'] = cookie
        return headers

    @staticmethod
    def _context_has_cookies(context, domain):
        """当前浏览器上下文是否已有该域名的 Cookie"""
        d = domain.lstrip('.')
        return any((c.get('domain') or '').lstrip('.').endswith(d) for c in context.cookies())

    def login(self, url=None):
        """打开有界面浏览器，用户手动登录后关闭窗口即保存登录态"""
        if not PLAYWRIGHT_AVAILABLE:
            print("✗ Playwright 未安装，无法使用浏览器登录模式")
            return 1
        if url:
            targets = [url]
        else:
            targets = ['https://www.zhihu.com/', 'https://www.xiaohongshu.com/']
        print(f"正在打开 {self.browser} 浏览器（配置目录: {self.profile_dir}）...")
        print("请在打开的浏览器里登录需要抓取的网站（已为你打开知乎、小红书标签页），登录完成后回到这里按回车保存。\n")
        try:
            with sync_playwright() as p:
                context = self._launch_context(p, headless=False)
                try:
                    for i, target in enumerate(targets):
                        page = context.pages[0] if (i == 0 and context.pages) else context.new_page()
                        try:
                            page.goto(target, wait_until='domcontentloaded', timeout=60000)
                        except Exception:
                            pass
                    try:
                        input("登录完成后按回车保存...")
                    except EOFError:
                        pass
                finally:
                    context.close()
        except Exception as e:
            print(f"✗ 打开浏览器失败: {e}")
            return 1
        print("✓ 登录态已保存")
        return 0
    
    def fetch_zhihu_article(self, url):
        """
        抓取知乎专栏文章
        
        Args:
            url: 知乎专栏文章URL
            
        Returns:
            dict: 抓取结果
        """
        print(f"正在抓取知乎文章: {url}\n")
        
        cookie = self.zhihu_cookie or self.get_browser_cookie_header('zhihu.com')
        if not cookie:
            print("⚠️  未检测到知乎登录态")
            print("提示：先运行 uv run python fetcher.py --login https://www.zhihu.com 登录一次")
            return {
                'success': False,
                'error': '未配置知乎Cookie（浏览器中也未登录）',
                'url': url
            }
        
        try:
            # 知乎对直接 HTTP 请求返回 403，直接使用 Playwright 浏览器模式
            if PLAYWRIGHT_AVAILABLE:
                return self.fetch_with_playwright(url, 'zhihu')

            # 无 Playwright 时退化为 HTTP 请求
            headers = self.headers.copy()
            headers['Cookie'] = cookie
            headers['Referer'] = 'https://www.zhihu.com'
            headers['x-requested-with'] = 'fetch'
            
            # 先尝试访问页面获取初始数据
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code != 200:
                print(f"✗ 请求失败: HTTP {response.status_code}")
                # 尝试Playwright备用方案
                return self.fetch_with_playwright(url, 'zhihu')
            
            # 从页面中提取初始状态数据
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找script标签中的初始数据
            initial_data = None
            for script in soup.find_all('script'):
                script_text = script.string or ''
                if 'window.__INITIAL_STATE__' in script_text:
                    # 提取JSON数据
                    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*?});', script_text, re.DOTALL)
                    if match:
                        try:
                            initial_data = json.loads(match.group(1))
                            break
                        except json.JSONDecodeError:
                            pass
            
            if not initial_data:
                # 尝试从meta标签获取
                title_meta = soup.find('meta', property='og:title')
                title = title_meta.get('content', '未知标题') if title_meta else '未知标题'
                
                # 查找文章内容
                article_div = soup.find('div', class_='Post-RichText') or soup.find('div', class_='RichText')
                
                if not article_div:
                    print("✗ 无法提取文章内容，Cookie可能已失效")
                    # 尝试Playwright备用方案
                    return self.fetch_with_playwright(url, 'zhihu')
                
                author = ''
                author_elem = soup.find('div', class_='AuthorInfo-name')
                if author_elem:
                    author = author_elem.get_text().strip()
            else:
                # 从初始数据中提取文章信息
                article_data = initial_data.get('article', {})
                title = article_data.get('title', '未知标题')
                author = article_data.get('author', {}).get('name', '')
                created = article_data.get('created', 0)
                
                # 获取文章内容HTML
                content_html = article_data.get('content', '')
                
                if content_html:
                    article_div = BeautifulSoup(content_html, 'html.parser')
                else:
                    # 尝试从页面中获取
                    article_div = soup.find('div', class_='Post-RichText') or soup.find('div', class_='RichText')
            
            print(f"标题: {title}")
            if author:
                print(f"作者: {author}")
            if 'created' in dir() and created:
                publish_time = datetime.fromtimestamp(created).strftime('%Y-%m-%d %H:%M:%S')
                print(f"发布时间: {publish_time}")
            else:
                publish_time = ''
                created = 0
            
            if not article_div:
                print("✗ 无法提取文章内容")
                # 尝试Playwright备用方案
                return self.fetch_with_playwright(url, 'zhihu')
            
            # 提取并下载图片
            images = article_div.find_all('img') if hasattr(article_div, 'find_all') else []
            print(f"\n找到 {len(images)} 张图片，开始下载...\n")
            
            for img in images:
                img_url = img.get('src') or img.get('data-original') or img.get('data-src') or img.get('data-actualsrc')
                if img_url:
                    # 处理知乎图片URL
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    if 'zhimg.com' in img_url:
                        # 确保获取原图
                        if '?' not in img_url:
                            img_url += '?source=1a25058c'
                    self.download_image(img_url)
            
            print(f"\n成功下载 {len(self.image_map)} 张图片\n")
            
            # 转换为Markdown
            markdown_content = self.parse_content_to_markdown(article_div)
            
            # 构建YAML front matter
            yaml_front_matter = "---\n"
            yaml_front_matter += f"title: \"{title}\"\n"
            if author:
                yaml_front_matter += f"author: \"{author}\"\n"
            if publish_time:
                yaml_front_matter += f"date: \"{publish_time}\"\n"
            yaml_front_matter += f"url: \"{url}\"\n"
            yaml_front_matter += "---\n\n"

            # 构建完整Markdown
            full_markdown = yaml_front_matter
            full_markdown += "\n" + markdown_content.strip()
            full_markdown += "\n\n---\n\n"
            full_markdown += f"**原文链接：** {url}\n"
            
            # 保存文件
            md_filename = self.generate_md_filename(title)
            md_filepath = self.output_dir / md_filename
            
            counter = 1
            while md_filepath.exists():
                # 处理文件名冲突
                base_name = md_filename[:-3]  # 移除.md
                md_filename = f"{base_name}_{counter}.md"
                md_filepath = self.output_dir / md_filename
                counter += 1
            
            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(full_markdown)
            
            print(f"\n✓ 文章已保存: {md_filepath}")
            print(f"✓ 图片已保存到: {self.images_dir}")
            
            return {
                'success': True,
                'title': title,
                'author': author,
                'publish_time': publish_time,
                'md_path': str(md_filepath),
                'images_dir': str(self.images_dir),
                'images_count': len(self.image_map),
                'url': url
            }
            
        except Exception as e:
            error_msg = f"抓取失败: {e}"
            print(f"\n✗ {error_msg}")
            # 尝试Playwright备用方案
            return self.fetch_with_playwright(url, 'zhihu')
    
    def get_image_extension(self, url, content_type=None):
        """
        根据URL或Content-Type获取图片扩展名
        
        Args:
            url: 图片URL
            content_type: HTTP响应的Content-Type
            
        Returns:
            str: 扩展名（包含点，如 .jpg）
        """
        # 常见图片扩展名映射
        ext_map = {
            'image/jpeg': '.jpg',
            'image/jpg': '.jpg',
            'image/png': '.png',
            'image/gif': '.gif',
            'image/webp': '.webp',
            'image/svg+xml': '.svg',
            'image/bmp': '.bmp',
        }
        
        # 优先使用Content-Type
        if content_type and content_type in ext_map:
            return ext_map[content_type]
        
        # 从URL中提取扩展名
        parsed = urlparse(url)
        path = parsed.path.lower()
        for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg', '.bmp']:
            if path.endswith(ext):
                return ext if ext != '.jpeg' else '.jpg'
        
        # 默认使用jpg
        return '.jpg'
    
    def generate_image_filename(self, url='', content_type=None):
        """
        生成图片文件名：时间戳_序号.扩展名
        
        Args:
            url: 图片URL（用于判断扩展名）
            content_type: HTTP响应的Content-Type
            
        Returns:
            str: 文件名
        """
        with self.lock:
            self.image_counter += 1
            counter = self.image_counter
        timestamp = datetime.now().strftime('%Y%m%d%H%M')
        ext = self.get_image_extension(url, content_type)
        return f"{timestamp}_{counter:03d}{ext}"
    
    def download_image(self, img_url):
        """
        下载图片到本地
        
        Args:
            img_url: 图片URL
            
        Returns:
            str: 本地文件名，失败返回 None
        """
        # 检查是否已下载
        if img_url in self.image_map:
            return self.image_map[img_url]
        
        # 处理相对URL
        if self.base_url and not img_url.startswith('http'):
            img_url = urljoin(self.base_url, img_url)
        
        # 处理data:image格式的base64图片
        if img_url.startswith('data:image'):
            return None
        
        try:
            filename = self.generate_image_filename(img_url)
            filepath = self.images_dir / filename
            
            # 构建更完整的headers，添加Referer
            headers = self.headers.copy()
            if self.base_url:
                headers['Referer'] = self.base_url
            headers['Accept'] = 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8'
            headers['Sec-Fetch-Dest'] = 'image'
            headers['Sec-Fetch-Mode'] = 'no-cors'
            headers['Sec-Fetch-Site'] = 'cross-site'
            
            # 下载图片（网络抖动 / DNS 临时失败时重试）
            response = None
            last_err = None
            for attempt in range(3):
                try:
                    response = self.session.get(img_url, headers=headers, timeout=30)
                    break
                except Exception as req_err:
                    last_err = req_err
                    if attempt < 2:
                        time.sleep(1.5)
            if response is None:
                raise last_err
            content_type = response.headers.get('Content-Type', '').split(';')[0].strip()
            
            # 根据实际Content-Type更新扩展名
            actual_ext = self.get_image_extension(img_url, content_type)
            if actual_ext != Path(filename).suffix:
                filename = Path(filename).stem + actual_ext
                filepath = self.images_dir / filename
            
            if response.status_code == 200:
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                # 保存映射 - 同时保存原始URL和不带查询参数的URL
                with self.lock:
                    # 保存不带查询参数的URL作为备用键
                    if '?' in img_url:
                        base_url = img_url.split('?')[0]
                        self.image_map[base_url] = filename
                    self.image_map[img_url] = filename
                print(f"  ✓ 下载图片 {self.image_counter}: {filename}")
                # 移除延迟，提高下载速度
                return filename
            else:
                print(f"  ✗ 下载失败: HTTP {response.status_code}")
                return None
                
        except Exception as e:
            print(f"  ✗ 下载图片失败: {e}")
            return None
    
    def sanitize_filename(self, filename):
        """
        清理文件名，移除非法字符
        
        Args:
            filename: 原始文件名
            
        Returns:
            str: 清理后的文件名
        """
        # 移除Windows文件名非法字符
        illegal_chars = r'[<>:"/\\|?*]'
        filename = re.sub(illegal_chars, '', filename)
        # 移除首尾空格和点
        filename = filename.strip('. ')
        # 限制长度
        if len(filename) > 100:
            filename = filename[:100]
        # 如果为空，使用默认名称
        if not filename:
            filename = f"文章_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        return filename
    
    def generate_md_filename(self, title):
        """
        生成Markdown文件名
        
        Args:
            title: 文章标题
            
        Returns:
            str: 文件名（包含.md扩展名）
        """
        safe_title = self.sanitize_filename(title)
        
        # 如果需要日期前缀
        if self.date_prefix:
            date_str = datetime.now().strftime('%Y%m%d')
            return f"{date_str}_{safe_title}.md"
        else:
            return f"{safe_title}.md"
    
    def extract_images_from_content(self, content_div):
        """
        从内容中提取并下载所有图片
        
        Args:
            content_div: BeautifulSoup 元素对象
            
        Returns:
            dict: 图片URL到本地文件名的映射
        """
        if not content_div:
            return {}
        
        # 查找所有图片
        all_images = content_div.find_all('img')
        print(f"\n找到 {len(all_images)} 张图片，开始下载...\n")
        
        # 收集所有有效的图片URL
        image_urls = []
        for img in all_images:
            # 尝试多个可能的图片属性
            img_url = (img.get('data-src') or img.get('src') or 
                      img.get('data-original') or img.get('data-url'))
            
            if img_url:
                # 处理data:image格式的base64图片
                if img_url.startswith('data:image'):
                    continue
                
                # 确保是有效的URL
                if img_url.startswith('//'):
                    img_url = 'https:' + img_url
                elif not img_url.startswith('http') and self.base_url:
                    img_url = urljoin(self.base_url, img_url)
                
                if img_url.startswith('http'):
                    image_urls.append(img_url)
        
        # 使用多线程并发下载图片
        max_workers = min(10, len(image_urls))  # 最多10个线程
        if image_urls:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 提交所有下载任务
                future_to_url = {executor.submit(self.download_image, url): url for url in image_urls}
                
                # 等待所有任务完成
                for future in as_completed(future_to_url):
                    url = future_to_url[future]
                    try:
                        future.result()
                    except Exception as e:
                        print(f"  ✗ 下载图片失败 ({url}): {e}")
        
        print(f"\n成功下载 {len(self.image_map)} 张图片\n")
        return self.image_map
    
    def parse_content_to_markdown(self, content_div, depth=0):
        """
        将HTML内容转换为Markdown格式（递归处理）
        
        Args:
            content_div: BeautifulSoup 元素对象
            depth: 当前递归深度
            
        Returns:
            str: Markdown格式的内容
        """
        if not content_div:
            return ""
        
        markdown_lines = []
        
        for element in content_div.children:
            if isinstance(element, NavigableString):
                text = str(element).strip()
                if text:
                    # 清理特殊空白字符
                    text = text.replace('\xa0', ' ').replace('\u3000', ' ')
                    markdown_lines.append(text)
                continue
            
            if element.name is None:
                continue
                
            # 段落
            if element.name == 'p':
                # 检查段落是否包含图片或其他需要递归处理的元素
                has_images = element.find('img') is not None
                has_figures = element.find('figure') is not None
                
                if has_images or has_figures:
                    # 包含图片的段落，递归处理
                    text = self.parse_content_to_markdown(element, depth + 1)
                    if text.strip():
                        markdown_lines.append(text)
                else:
                    # 不包含图片的段落，提取文本内容
                    text = element.get_text().strip()
                    # 清理特殊空白字符
                    text = text.replace('\xa0', ' ').replace('\u3000', ' ')
                    if text:
                        # 检查是否需要加粗（微信公众号可能用<b>或<strong>包裹整个段落）
                        if element.find('b') or element.find('strong'):
                            # 检查是否整个段落都被加粗
                            children_text = ''.join([child.get_text() if hasattr(child, 'get_text') else str(child) for child in element.children])
                            if children_text.strip() == text:
                                # 整个段落都被加粗
                                text = f"**{text}**"
                        markdown_lines.append('\n' + text + '\n')
            
            # 标题
            elif element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                text = element.get_text().strip()
                if text:
                    level = int(element.name[1])
                    markdown_lines.append(f"\n{'#' * level} {text}\n")
            
            # 图片
            elif element.name == 'img':
                img_url = (element.get('data-src') or element.get('src') or 
                          element.get('data-original') or element.get('data-url'))
                alt_text = element.get('alt', '图片')
                
                if img_url:
                    # 处理相对URL
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    elif not img_url.startswith('http') and self.base_url:
                        img_url = urljoin(self.base_url, img_url)
                    
                    if img_url in self.image_map:
                        local_file = self.image_map[img_url]
                        markdown_lines.append(f"\n![{alt_text}]({self.images_prefix}/{local_file})\n")
                    elif img_url.startswith('http'):
                        markdown_lines.append(f"\n![{alt_text}]({img_url})\n")
            
            # 链接
            elif element.name == 'a':
                text = element.get_text().strip()
                href = element.get('href', '')
                if href and not href.startswith('http') and self.base_url:
                    href = urljoin(self.base_url, href)
                if text and href:
                    markdown_lines.append(f"[{text}]({href})")
                elif text:
                    markdown_lines.append(text)
            
            # 引用块
            elif element.name == 'blockquote':
                text = self.parse_content_to_markdown(element, depth + 1).strip()
                if text:
                    lines = text.split('\n')
                    markdown_lines.append('\n')
                    for line in lines:
                        if line.strip():
                            markdown_lines.append(f"> {line.strip()}\n")
                    markdown_lines.append('\n')
            
            # 无序列表
            elif element.name == 'ul':
                items = element.find_all('li', recursive=False)
                for item in items:
                    text = self.parse_content_to_markdown(item, depth + 1).strip()
                    if text:
                        markdown_lines.append(f"- {text}\n")
                markdown_lines.append('\n')
            
            # 有序列表
            elif element.name == 'ol':
                items = element.find_all('li', recursive=False)
                for i, item in enumerate(items, 1):
                    text = self.parse_content_to_markdown(item, depth + 1).strip()
                    if text:
                        markdown_lines.append(f"{i}. {text}\n")
                markdown_lines.append('\n')
            
            # 代码块
            elif element.name == 'pre':
                code = element.find('code')
                if code:
                    text = code.get_text()
                    # 尝试获取语言
                    lang = ''
                    classes = code.get('class', [])
                    for cls in classes:
                        if cls.startswith('language-'):
                            lang = cls[9:]
                            break
                    markdown_lines.append(f"\n```{lang}\n{text}\n```\n")
                else:
                    text = element.get_text()
                    markdown_lines.append(f"\n```\n{text}\n```\n")
            
            # 行内代码
            elif element.name == 'code':
                # 如果父元素不是pre，则为行内代码
                if not element.find_parent('pre'):
                    text = element.get_text()
                    markdown_lines.append(f"`{text}`")
                else:
                    markdown_lines.append(element.get_text())
            
            # 强调
            elif element.name in ['strong', 'b']:
                text = element.get_text().strip()
                if text:
                    markdown_lines.append(f"**{text}**")
            
            # 斜体
            elif element.name in ['em', 'i']:
                text = element.get_text().strip()
                if text:
                    markdown_lines.append(f"*{text}*")
            
            # 删除线
            elif element.name in ['del', 's']:
                text = element.get_text().strip()
                if text:
                    markdown_lines.append(f"~~{text}~~")
            
            # 分隔线
            elif element.name == 'hr':
                markdown_lines.append("\n---\n")
            
            # 表格
            elif element.name == 'table':
                table_md = self.convert_table_to_markdown(element)
                if table_md:
                    markdown_lines.append('\n' + table_md + '\n')
            
            # 其他块级元素（div, section, article等）
            elif element.name in ['div', 'section', 'article', 'main', 'aside', 'span']:
                text = self.parse_content_to_markdown(element, depth + 1)
                if text.strip():
                    markdown_lines.append(text)
            
            # 图片容器（figure标签）
            elif element.name == 'figure':
                text = self.parse_content_to_markdown(element, depth + 1)
                if text.strip():
                    markdown_lines.append(text)
            
            # br标签
            elif element.name == 'br':
                markdown_lines.append('\n')
        
        return ''.join(markdown_lines)
    
    def convert_table_to_markdown(self, table):
        """
        将HTML表格转换为Markdown格式
        
        Args:
            table: BeautifulSoup表格元素
            
        Returns:
            str: Markdown格式的表格
        """
        rows = table.find_all('tr')
        if not rows:
            return ""
        
        md_rows = []
        header_done = False
        
        for i, row in enumerate(rows):
            cells = row.find_all(['th', 'td'])
            if not cells:
                continue
            
            cell_texts = [cell.get_text().strip().replace('|', '\\|') for cell in cells]
            md_row = '| ' + ' | '.join(cell_texts) + ' |'
            md_rows.append(md_row)
            
            # 第一行（表头）后添加分隔线
            if not header_done and (row.find('th') or i == 0):
                separator = '| ' + ' | '.join(['---'] * len(cells)) + ' |'
                md_rows.append(separator)
                header_done = True
        
        return '\n'.join(md_rows)
    
    def _extract_xhs_note_id(self, url):
        """从小红书URL中提取笔记ID"""
        # 支持 /explore/{note_id} 格式
        match = re.search(r'/explore/([a-zA-Z0-9]+)', url)
        if match:
            return match.group(1)
        # 支持 /discovery/item/{note_id} 格式
        match = re.search(r'/discovery/item/([a-zA-Z0-9]+)', url)
        if match:
            return match.group(1)
        # 支持 /a/{note_id} 格式（短链接重定向后）
        match = re.search(r'/a/([a-zA-Z0-9]+)', url)
        if match:
            return match.group(1)
        return None

    def fetch_xiaohongshu_note(self, url):
        """
        抓取小红书笔记
        
        Args:
            url: 小红书笔记URL
            
        Returns:
            dict: 抓取结果
        """
        print(f"正在抓取小红书笔记: {url}\n")
        
        cookie = self.xiaohongshu_cookie or self.get_browser_cookie_header('xiaohongshu.com')
        if not cookie:
            print("⚠️  未检测到小红书登录态")
            print("提示：先运行 uv run python fetcher.py --login https://www.xiaohongshu.com 登录一次")
            return {
                'success': False,
                'error': '未配置小红书Cookie（浏览器中也未登录）',
                'url': url
            }
        
        try:
            # 处理短链接重定向
            if 'xhslink.com' in url:
                print("检测到短链接，正在解析...")
                headers = self.headers.copy()
                headers['Cookie'] = cookie
                response = requests.get(url, headers=headers, allow_redirects=False, timeout=30)
                if response.status_code in [301, 302, 303, 307, 308]:
                    url = response.headers.get('Location', url)
                    print(f"重定向到: {url}")
            
            # 提取笔记ID用于日志
            note_id = self._extract_xhs_note_id(url)
            if note_id:
                print(f"笔记ID: {note_id}")
            
            # 小红书优先使用 Playwright（HTTP 请求方式因反爬机制已不可靠）
            # 保留原始URL（含 xsec_token 等参数），不进行标准化
            if PLAYWRIGHT_AVAILABLE:
                print("使用 Playwright 浏览器模式抓取...\n")
                return self._fetch_xhs_with_playwright(url, url)
            
            # Playwright 不可用时，尝试 HTTP 请求（通常不可用，但保留作为兜底）
            # HTTP 方式使用标准化 URL
            xhs_url = f"https://www.xiaohongshu.com/explore/{note_id}" if note_id else url
            print("Playwright 不可用，尝试 HTTP 请求模式...\n")
            return self._fetch_xhs_with_http(xhs_url, url)
            
        except Exception as e:
            error_msg = f"抓取失败: {e}"
            print(f"\n✗ {error_msg}")
            if PLAYWRIGHT_AVAILABLE:
                return self._fetch_xhs_with_playwright(url, url)
            return {'success': False, 'error': error_msg, 'url': url}
    
    def _fetch_xhs_with_http(self, xhs_url, original_url):
        """使用 HTTP 请求抓取小红书笔记（备用方案）"""
        headers = self.headers.copy()
        cookie = self.xiaohongshu_cookie or self.get_browser_cookie_header('xiaohongshu.com')
        if cookie:
            headers['Cookie'] = cookie
        headers['Referer'] = 'https://www.xiaohongshu.com'
        headers['Origin'] = 'https://www.xiaohongshu.com'
        headers['Accept'] = 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8'
        headers['Accept-Language'] = 'zh-CN,zh;q=0.9,en;q=0.8'
        headers['Cache-Control'] = 'no-cache'
        headers['Pragma'] = 'no-cache'
        headers['Sec-Ch-Ua'] = '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"'
        headers['Sec-Ch-Ua-Mobile'] = '?0'
        headers['Sec-Ch-Ua-Platform'] = '"Windows"'
        headers['Sec-Fetch-Dest'] = 'document'
        headers['Sec-Fetch-Mode'] = 'navigate'
        headers['Sec-Fetch-Site'] = 'same-origin'
        headers['Sec-Fetch-User'] = '?1'
        headers['Upgrade-Insecure-Requests'] = '1'
        
        response = requests.get(xhs_url, headers=headers, timeout=30)
        
        if response.status_code != 200:
            print(f"✗ 请求失败: HTTP {response.status_code}")
            return {'success': False, 'error': f'HTTP {response.status_code}', 'url': original_url}
        
        soup = BeautifulSoup(response.text, 'html.parser')
        page_title = soup.title.string if soup.title else ''
        
        if '不见了' in page_title or '登录' in page_title:
            print(f"⚠️  页面提示: {page_title}")
            print("可能原因：Cookie已失效或内容需要登录查看")
            return {'success': False, 'error': 'Cookie已失效或需要登录', 'url': original_url}
        
        return self._parse_xhs_note_data(response.text, original_url)
    
    def _fetch_xhs_with_playwright(self, xhs_url, original_url):
        """使用 Playwright 抓取小红书笔记"""
        if not PLAYWRIGHT_AVAILABLE:
            return {'success': False, 'error': 'Playwright未安装', 'url': original_url}
        
        try:
            with sync_playwright() as p:
                context = self._launch_context(p, headless=True)
                
                # 浏览器登录态优先，.env Cookie 作为兜底
                if not self._context_has_cookies(context, 'xiaohongshu.com') and self.xiaohongshu_cookie:
                    cookies = self._parse_cookie_string(self.xiaohongshu_cookie, '.xiaohongshu.com')
                    context.add_cookies(cookies)
                
                page = context.pages[0] if context.pages else context.new_page()
                
                # 访问页面，使用 load 事件（比 networkidle 更可靠，不会超时）
                try:
                    page.goto(xhs_url, wait_until='load', timeout=30000)
                except PlaywrightTimeoutError:
                    # load 超时也不要紧，页面可能已经渲染了
                    pass
                
                # 等待 SPA 渲染完成，尝试等待笔记内容出现
                try:
                    page.wait_for_selector('#detail-title', timeout=10000)
                except PlaywrightTimeoutError:
                    pass
                
                # 额外等待确保数据加载
                time.sleep(2)
                
                # 获取页面内容
                content = page.content()
                final_url = page.url
                page_title = page.title()
                
                context.close()
                
                # 被重定向到 404（常见原因：链接缺少 xsec_token，或笔记已删除/不可见）
                if '/404' in final_url or '不见了' in page_title:
                    print("✗ 笔记无法访问：链接可能缺少 xsec_token，或笔记已删除/不可见")
                    print("提示：请使用分享得到的完整链接（含 xsec_token 参数）")
                    return {'success': False, 'error': '笔记无法访问（缺少 xsec_token 或已删除）', 'url': original_url}
                
                return self._parse_xhs_note_data(content, original_url)
                
        except Exception as e:
            return {'success': False, 'error': f'Playwright错误: {e}', 'url': original_url}
    
    def _parse_xhs_note_data(self, html_content, url):
        """从小红书页面HTML中解析笔记数据"""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # 从页面中提取初始状态数据
            initial_data = None
            for script in soup.find_all('script'):
                script_text = script.string or ''
                if 'window.__INITIAL_STATE__' in script_text:
                    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.+?})\s*</script>', script_text, re.DOTALL)
                    if not match:
                        # 尝试更宽松的匹配
                        match = re.search(r'window\.__INITIAL_STATE__\s*=\s*(\{.+\})\s*$', script_text, re.DOTALL)
                    if match:
                        try:
                            initial_data = loads_js_object(match.group(1))
                            break
                        except json.JSONDecodeError:
                            continue
            
            if not initial_data:
                print("✗ 无法提取页面数据")
                return {'success': False, 'error': '无法提取页面数据', 'url': url}
            
            # 提取笔记数据
            note_detail_map = initial_data.get('note', {}).get('noteDetailMap', {})
            
            if not note_detail_map:
                print("✗ noteDetailMap 为空，Cookie可能已失效")
                return {'success': False, 'error': 'noteDetailMap为空，Cookie可能已失效', 'url': url}
            
            # 获取第一个有效的笔记
            note = None
            for key, value in note_detail_map.items():
                if key and key != 'null' and isinstance(value, dict) and 'note' in value:
                    note = value['note']
                    break
            
            if not note:
                print("✗ 笔记内容为空")
                return {'success': False, 'error': '笔记内容为空', 'url': url}
            
            # 提取基本信息
            title = note.get('title', '')
            desc = note.get('desc', '')
            nickname = note.get('user', {}).get('nickname', '')
            liked_count = note.get('likedCount', 0)
            collected_count = note.get('collectedCount', 0)
            comment_count = note.get('commentCount', 0)
            note_type = note.get('type', '')
            
            # 如果没有标题，使用描述的前30个字符
            if not title and desc:
                title = desc[:30] + '...' if len(desc) > 30 else desc
            
            print(f"标题: {title}")
            if nickname:
                print(f"作者: {nickname}")
            if liked_count:
                print(f"点赞: {liked_count}  |  收藏: {collected_count}  |  评论: {comment_count}")
            if note_type == 'video':
                print("类型: 视频笔记")
            
            # 提取图片
            image_list = note.get('imageList', [])
            if image_list:
                print(f"\n找到 {len(image_list)} 张图片，开始下载...\n")
                
                for img_info in image_list:
                    img_url = img_info.get('urlDefault') or img_info.get('url') or img_info.get('liveUrl')
                    if img_url:
                        if img_url.startswith('//'):
                            img_url = 'https:' + img_url
                        if '?' in img_url:
                            img_url = img_url.split('?')[0]
                        img_url += '?imageView2/2/w/1080/format/webp'
                        self.download_image(img_url)
                
                print(f"\n成功下载 {len(self.image_map)} 张图片\n")
            
            # 提取视频
            video_info = note.get('video', {})
            video_url = ''
            if video_info:
                media = video_info.get('media', {})
                stream = media.get('stream', {})
                video_url = stream.get('h264', [{}])[0].get('masterUrl', '') if stream.get('h264') else ''
                if not video_url:
                    video_url = video_info.get('url', '')
            
            # 构建YAML front matter
            yaml_front_matter = "---\n"
            yaml_front_matter += f"title: \"{title}\"\n"
            if nickname:
                yaml_front_matter += f"author: \"{nickname}\"\n"
            if liked_count:
                yaml_front_matter += f"likes: {liked_count}\n"
            if collected_count:
                yaml_front_matter += f"collected: {collected_count}\n"
            if comment_count:
                yaml_front_matter += f"comments: {comment_count}\n"
            yaml_front_matter += f"url: \"{url}\"\n"
            yaml_front_matter += "---\n\n"

            # 构建Markdown内容
            full_markdown = yaml_front_matter
            
            # 添加图片
            for img_info in image_list:
                img_url = img_info.get('urlDefault') or img_info.get('url') or img_info.get('liveUrl')
                if img_url:
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    if '?' in img_url:
                        img_url = img_url.split('?')[0]
                    img_url_with_param = img_url + '?imageView2/2/w/1080/format/webp'
                    
                    if img_url_with_param in self.image_map:
                        local_file = self.image_map[img_url_with_param]
                        full_markdown += f"![图片]({self.images_prefix}/{local_file})\n\n"
            
            # 添加视频链接
            if video_url:
                full_markdown += f"**视频链接：** {video_url}\n\n"
            
            # 添加描述（正文）
            if desc:
                full_markdown += "## 正文\n\n"
                full_markdown += desc + "\n\n"
            
            full_markdown += "---\n\n"
            full_markdown += f"**原文链接：** {url}\n"
            
            # 保存文件
            md_filename = self.generate_md_filename(title)
            md_filepath = self.output_dir / md_filename
            
            counter = 1
            while md_filepath.exists():
                base_name = md_filename[:-3]
                md_filename = f"{base_name}_{counter}.md"
                md_filepath = self.output_dir / md_filename
                counter += 1
            
            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(full_markdown)
            
            print(f"\n✓ 笔记已保存: {md_filepath}")
            print(f"✓ 图片已保存到: {self.images_dir}")
            
            return {
                'success': True,
                'title': title,
                'author': nickname,
                'liked_count': liked_count,
                'collected_count': collected_count,
                'comment_count': comment_count,
                'md_path': str(md_filepath),
                'images_dir': str(self.images_dir),
                'images_count': len(self.image_map),
                'url': url
            }
            
        except Exception as e:
            error_msg = f"解析笔记数据失败: {e}"
            print(f"\n✗ {error_msg}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': error_msg, 'url': url}
    
    def fetch_toutiao_article(self, url):
        """
        抓取今日头条文章
        
        Args:
            url: 今日头条文章URL
            
        Returns:
            dict: 抓取结果
        """
        print(f"正在抓取今日头条文章: {url}\n")
        
        # 直接使用Playwright备用方案，因为今日头条使用了大量JavaScript
        return self.fetch_with_playwright(url, 'toutiao')
    
    def fetch_with_playwright(self, url, site_type='general'):
        """
        使用Playwright模拟浏览器抓取（备用方案）
        
        Args:
            url: 文章URL
            site_type: 网站类型 ('zhihu', 'xiaohongshu', 'general')
            
        Returns:
            dict: 抓取结果
        """
        if not PLAYWRIGHT_AVAILABLE:
            print("⚠️  Playwright未安装，无法使用备用方案")
            print("安装方法: pip install playwright && playwright install chromium")
            return {
                'success': False,
                'error': 'Playwright未安装',
                'url': url
            }
        
        print(f"\n使用 Playwright 备用方案抓取...\n")
        
        try:
            with sync_playwright() as p:
                # 启动浏览器（持久化配置目录，自动复用本地登录态）
                context = self._launch_context(p, headless=True)
                
                # .env Cookie 作为兜底（浏览器登录态优先）
                if site_type == 'zhihu' and self.zhihu_cookie and not self._context_has_cookies(context, 'zhihu.com'):
                    cookies = self._parse_cookie_string(self.zhihu_cookie, '.zhihu.com')
                    context.add_cookies(cookies)
                elif site_type == 'xiaohongshu' and self.xiaohongshu_cookie and not self._context_has_cookies(context, 'xiaohongshu.com'):
                    cookies = self._parse_cookie_string(self.xiaohongshu_cookie, '.xiaohongshu.com')
                    context.add_cookies(cookies)
                
                page = context.pages[0] if context.pages else context.new_page()
                
                # 访问页面
                page.goto(url, wait_until='domcontentloaded', timeout=60000)
                
                # 等待内容加载
                if site_type == 'zhihu':
                    try:
                        page.wait_for_selector('script#js-initialData, div.Post-RichText', timeout=15000)
                    except PlaywrightTimeoutError:
                        pass
                    time.sleep(1)
                else:
                    try:
                        page.wait_for_load_state('networkidle', timeout=15000)
                    except PlaywrightTimeoutError:
                        pass
                    time.sleep(2)
                
                # 获取页面内容
                content = page.content()
                
                context.close()
                
                # 解析内容
                soup = BeautifulSoup(content, 'html.parser')
                
                if site_type == 'zhihu':
                    return self._parse_zhihu_from_html(soup, url)
                elif site_type == 'xiaohongshu':
                    return self._parse_xiaohongshu_from_html(soup, url)
                else:
                    return self._parse_general_from_html(soup, url)
                    
        except PlaywrightTimeoutError:
            return {
                'success': False,
                'error': 'Playwright超时',
                'url': url
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Playwright错误: {e}',
                'url': url
            }
    
    def _parse_cookie_string(self, cookie_string, domain):
        """解析Cookie字符串为Playwright格式"""
        cookies = []
        for item in cookie_string.split(';'):
            item = item.strip()
            if '=' in item:
                name, value = item.split('=', 1)
                cookies.append({
                    'name': name.strip(),
                    'value': value.strip(),
                    'domain': domain,
                    'path': '/'
                })
        return cookies
    
    def _extract_zhihu_article_data(self, soup, url):
        """
        从知乎页面提取文章数据，兼容多种页面结构
        返回 dict: {title, author, created, content_html}，失败返回 None
        """
        # 1) 新版知乎：<script id="js-initialData">
        script = soup.find('script', id='js-initialData')
        if script and script.string:
            try:
                data = json.loads(script.string)
                articles = data.get('initialState', {}).get('entities', {}).get('articles', {}) or {}
                if articles:
                    m = re.search(r'/p/(\d+)', url)
                    article = articles.get(m.group(1)) if m else None
                    if not article:
                        article = next(iter(articles.values()))
                    return {
                        'title': article.get('title', '') or '',
                        'author': (article.get('author') or {}).get('name', ''),
                        'created': article.get('created', 0),
                        'content_html': article.get('content', '') or '',
                    }
            except Exception:
                pass

        # 2) 旧版知乎：window.__INITIAL_STATE__
        for script in soup.find_all('script'):
            script_text = script.string or ''
            if 'window.__INITIAL_STATE__' in script_text:
                match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*?});', script_text, re.DOTALL)
                if match:
                    try:
                        initial_data = json.loads(match.group(1))
                        article_data = initial_data.get('article', {}) or {}
                        if article_data:
                            return {
                                'title': article_data.get('title', '') or '',
                                'author': article_data.get('author', {}).get('name', ''),
                                'created': article_data.get('created', 0),
                                'content_html': article_data.get('content', '') or '',
                            }
                    except Exception:
                        pass

        # 3) DOM 兜底
        h1 = soup.find('h1', class_='Post-Title') or soup.find('h1')
        title = h1.get_text().strip() if h1 else ''
        if not title:
            meta = soup.find('meta', property='og:title')
            if meta:
                title = meta.get('content', '') or ''
        content_div = soup.find('div', class_='Post-RichText') or soup.find('div', class_='RichText')
        if not content_div:
            return None
        author = ''
        author_elem = soup.find('div', class_='AuthorInfo-name')
        if author_elem:
            author = author_elem.get_text().strip()
        return {
            'title': title,
            'author': author,
            'created': 0,
            'content_html': str(content_div),
        }

    def _parse_zhihu_from_html(self, soup, url):
        """从HTML解析知乎文章"""
        try:
            article_data = self._extract_zhihu_article_data(soup, url)
            if not article_data:
                return {'success': False, 'error': '无法解析数据', 'url': url}

            title = article_data.get('title') or '未知标题'
            author = article_data.get('author', '')
            created = article_data.get('created', 0)
            content_html = article_data.get('content_html', '')

            if content_html:
                article_div = BeautifulSoup(content_html, 'html.parser')
            else:
                article_div = soup.find('div', class_='Post-RichText')

            if not article_div:
                return {'success': False, 'error': '无法提取内容', 'url': url}

            print(f"标题: {title}")
            if author:
                print(f"作者: {author}")

            # 提取图片（顺序需与 parse_content_to_markdown 保持一致，否则 Markdown 里匹配不到本地图片）
            images = article_div.find_all('img') if hasattr(article_div, 'find_all') else []
            print(f"\n找到 {len(images)} 张图片，开始下载...\n")
            for img in images:
                img_url = img.get('data-src') or img.get('src') or img.get('data-actualsrc') or img.get('data-original')
                if img_url and img_url.startswith('//'):
                    img_url = 'https:' + img_url
                if img_url:
                    self.download_image(img_url)

            # 转换Markdown
            markdown_content = self.parse_content_to_markdown(article_div)

            # 构建YAML front matter
            publish_time = datetime.fromtimestamp(created).strftime('%Y-%m-%d %H:%M:%S') if created else ''
            yaml_front_matter = "---\n"
            yaml_front_matter += f"title: \"{title}\"\n"
            if author:
                yaml_front_matter += f"author: \"{author}\"\n"
            if publish_time:
                yaml_front_matter += f"date: \"{publish_time}\"\n"
            yaml_front_matter += f"url: \"{url}\"\n"
            yaml_front_matter += "---\n\n"

            # 构建完整内容
            full_markdown = yaml_front_matter + "\n" + markdown_content.strip() + "\n\n---\n\n"
            full_markdown += f"**原文链接：** {url}\n"

            # 保存文件
            md_filename = self.generate_md_filename(title)
            md_filepath = self.output_dir / md_filename
            counter = 1
            while md_filepath.exists():
                md_filepath = self.output_dir / f"{Path(md_filename).stem}_{counter}.md"
                counter += 1

            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(full_markdown)

            print(f"\n✓ 文章已保存: {md_filepath}")

            return {
                'success': True,
                'title': title,
                'author': author,
                'md_path': str(md_filepath),
                'images_count': len(self.image_map),
                'url': url
            }

        except Exception as e:
            return {'success': False, 'error': str(e), 'url': url}
    
    def _parse_xiaohongshu_from_html(self, soup, url):
        """从HTML解析小红书笔记"""
        try:
            # 提取初始数据
            for script in soup.find_all('script'):
                script_text = script.string or ''
                if 'window.__INITIAL_STATE__' in script_text:
                    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.+})\s*$', script_text, re.DOTALL)
                    if match:
                        try:
                            initial_data = loads_js_object(match.group(1))
                            
                            note_detail_map = initial_data.get('note', {}).get('noteDetailMap', {})
                            note = None
                            for key, value in note_detail_map.items():
                                if key and key != 'null' and 'note' in value:
                                    note = value['note']
                                    break
                            
                            if note:
                                title = note.get('title', '')
                                desc = note.get('desc', '')
                                nickname = note.get('user', {}).get('nickname', '')
                                liked_count = note.get('likedCount', 0)
                                
                                if not title and desc:
                                    title = desc[:30] + '...' if len(desc) > 30 else desc
                                
                                print(f"标题: {title}")
                                if nickname:
                                    print(f"作者: {nickname}")
                                
                                # 提取图片
                                image_list = note.get('imageList', [])
                                print(f"\n找到 {len(image_list)} 张图片，开始下载...\n")
                                
                                for img_info in image_list:
                                    img_url = img_info.get('urlDefault') or img_info.get('url')
                                    if img_url:
                                        if img_url.startswith('//'):
                                            img_url = 'https:' + img_url
                                        if '?' in img_url:
                                            img_url = img_url.split('?')[0]
                                        img_url += '?imageView2/2/w/1080/format/webp'
                                        self.download_image(img_url)
                                
                                # 构建YAML front matter
                                yaml_front_matter = "---\n"
                                yaml_front_matter += f"title: \"{title}\"\n"
                                if nickname:
                                    yaml_front_matter += f"author: \"{nickname}\"\n"
                                if liked_count:
                                    yaml_front_matter += f"likes: \"{liked_count}\"\n"
                                yaml_front_matter += f"url: \"{url}\"\n"
                                yaml_front_matter += "---\n\n"

                                # 构建Markdown
                                full_markdown = yaml_front_matter
                                
                                for img_info in image_list:
                                    img_url = img_info.get('urlDefault') or img_info.get('url')
                                    if img_url:
                                        if img_url.startswith('//'):
                                            img_url = 'https:' + img_url
                                        if '?' in img_url:
                                            img_url = img_url.split('?')[0]
                                        img_url_with_param = img_url + '?imageView2/2/w/1080/format/webp'
                                        if img_url_with_param in self.image_map:
                                            full_markdown += f"![图片]({self.images_prefix}/{self.image_map[img_url_with_param]})\n\n"
                                
                                if desc:
                                    full_markdown += "## 正文\n\n" + desc + "\n\n"
                                
                                full_markdown += "---\n\n**原文链接：** " + url + "\n"
                                
                                # 保存文件
                                md_filename = self.generate_md_filename(title)
                                md_filepath = self.output_dir / md_filename
                                counter = 1
                                while md_filepath.exists():
                                    md_filepath = self.output_dir / f"{Path(md_filename).stem}_{counter}.md"
                                    counter += 1
                                
                                with open(md_filepath, 'w', encoding='utf-8') as f:
                                    f.write(full_markdown)
                                
                                print(f"\n✓ 笔记已保存: {md_filepath}")
                                
                                return {
                                    'success': True,
                                    'title': title,
                                    'author': nickname,
                                    'md_path': str(md_filepath),
                                    'images_count': len(self.image_map),
                                    'url': url
                                }
                        except:
                            pass
            
            return {'success': False, 'error': '无法解析数据', 'url': url}
            
        except Exception as e:
            return {'success': False, 'error': str(e), 'url': url}
    
    def _parse_general_from_html(self, soup, url):
        """从HTML解析通用网页"""
        # 使用现有的fetch逻辑
        title_tag = soup.find('h1')
        title = title_tag.get_text().strip() if title_tag else '未知标题'
        
        content_div = soup.find('article') or soup.find('main') or soup.find('body')
        if not content_div:
            return {'success': False, 'error': '无法提取内容', 'url': url}
        
        # 提取图片
        images = content_div.find_all('img')
        print(f"\n找到 {len(images)} 张图片，开始下载...\n")
        for img in images:
            img_url = img.get('src') or img.get('data-src')
            if img_url:
                if not img_url.startswith('http'):
                    img_url = urljoin(url, img_url)
                self.download_image(img_url)
        
        # 转换Markdown
        markdown_content = self.parse_content_to_markdown(content_div)
        
        # 构建YAML front matter
        yaml_front_matter = "---\n"
        yaml_front_matter += f"title: \"{title}\"\n"
        yaml_front_matter += f"url: \"{url}\"\n"
        yaml_front_matter += "---\n\n"

        full_markdown = yaml_front_matter + f"\n{markdown_content.strip()}\n\n---\n\n**原文链接：** {url}\n"
        
        # 保存文件
        md_filename = self.generate_md_filename(title)
        md_filepath = self.output_dir / md_filename
        counter = 1
        while md_filepath.exists():
            md_filepath = self.output_dir / f"{Path(md_filename).stem}_{counter}.md"
            counter += 1
        
        with open(md_filepath, 'w', encoding='utf-8') as f:
            f.write(full_markdown)
        
        print(f"\n✓ 文章已保存: {md_filepath}")
        
        return {
            'success': True,
            'title': title,
            'md_path': str(md_filepath),
            'images_count': len(self.image_map),
            'url': url
        }
    
    def get_title(self, url):
        """
        仅获取文章标题

        Args:
            url: 文章URL

        Returns:
            str: 文章标题，失败返回 None
        """
        try:
            # 检查是否为知乎链接，使用知乎专用逻辑
            if self.is_zhihu_url(url):
                return self._get_zhihu_title(url)

            # 检查是否为小红书链接
            if self.is_xiaohongshu_url(url):
                return self._get_xiaohongshu_title(url)

            # 检查是否为今日头条链接
            if self.is_toutiao_url(url):
                return self._get_toutiao_title(url)

            # 通用标题提取逻辑
            response = requests.get(url, headers=self._headers_with_browser_cookies(url), timeout=30)
            response.encoding = response.apparent_encoding or 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 尝试多种方式提取标题
            title = None
            # Open Graph标题
            og_title = soup.find('meta', property='og:title')
            if og_title:
                title = og_title.get('content')
            # Twitter标题
            if not title:
                twitter_title = soup.find('meta', attrs={'name': 'twitter:title'})
                if twitter_title:
                    title = twitter_title.get('content')
            # 微信公众号标题
            if not title:
                title_tag = soup.find('h1', class_='rich_media_title')
                if title_tag:
                    title = title_tag.get_text().strip()
            # 普通h1标签
            if not title:
                title_tag = soup.find('h1')
                if title_tag:
                    title = title_tag.get_text().strip()
            # 页面title标签
            if not title:
                title_tag = soup.find('title')
                if title_tag:
                    title = title_tag.get_text().strip()
                    # 清理常见后缀
                    title = re.split(r'[-_|]', title)[0].strip()

            return title

        except Exception as e:
            print(f"获取标题失败: {e}", file=sys.stderr)
            return None

    def _get_zhihu_title(self, url):
        """
        获取知乎文章标题（专用方法）

        Args:
            url: 知乎文章URL

        Returns:
            str: 文章标题，失败返回 None
        """
        try:
            # 设置知乎专用Headers
            headers = self.headers.copy()
            cookie = self.zhihu_cookie or self.get_browser_cookie_header('zhihu.com')
            if cookie:
                headers['Cookie'] = cookie
                headers['Referer'] = 'https://www.zhihu.com'
                headers['x-requested-with'] = 'fetch'

            # 访问页面
            response = requests.get(url, headers=headers, timeout=30)

            if response.status_code != 200:
                print(f"请求失败: HTTP {response.status_code}，尝试使用浏览器模式")
                return self._get_zhihu_title_with_playwright(url)

            soup = BeautifulSoup(response.text, 'html.parser')
            data = self._extract_zhihu_article_data(soup, url)
            if data and data.get('title'):
                return data['title']

            # 如果初始数据提取失败，尝试从meta标签获取
            title_meta = soup.find('meta', property='og:title')
            if title_meta:
                title = title_meta.get('content')
                if title:
                    return title

            # 尝试从页面标题中提取
            title_tag = soup.find('title')
            if title_tag:
                title_text = title_tag.get_text().strip()
                # 清理知乎标题格式
                if ' - 知乎' in title_text:
                    title = title_text.replace(' - 知乎', '')
                    return title.strip()

            return None

        except Exception as e:
            print(f"获取知乎标题失败: {e}", file=sys.stderr)
            return None

    def _get_zhihu_title_with_playwright(self, url):
        """使用 Playwright 浏览器模式获取知乎文章标题"""
        if not PLAYWRIGHT_AVAILABLE:
            return None
        try:
            with sync_playwright() as p:
                context = self._launch_context(p, headless=True)
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    page.goto(url, wait_until='domcontentloaded', timeout=60000)
                    try:
                        page.wait_for_selector('script#js-initialData, div.Post-RichText', timeout=15000)
                    except PlaywrightTimeoutError:
                        pass
                    time.sleep(1)
                    html = page.content()
                    title = page.title()
                finally:
                    context.close()
            soup = BeautifulSoup(html, 'html.parser')
            data = self._extract_zhihu_article_data(soup, url)
            if data and data.get('title'):
                return data['title']
            if title and ' - 知乎' in title:
                return title.replace(' - 知乎', '').strip()
            return title.strip() if title else None
        except Exception:
            return None

    def _get_xiaohongshu_title(self, url):
        """
        获取小红书笔记标题（专用方法）

        Args:
            url: 小红书笔记URL

        Returns:
            str: 笔记标题，失败返回 None
        """
        try:
            # 提取笔记ID并标准化URL（带 xsec_token 的链接必须保留原样）
            note_id = self._extract_xhs_note_id(url)
            if 'xsec_token=' in url:
                xhs_url = url
            else:
                xhs_url = f"https://www.xiaohongshu.com/explore/{note_id}" if note_id else url
            
            # 优先使用 Playwright（持久化登录态）
            if PLAYWRIGHT_AVAILABLE:
                try:
                    with sync_playwright() as p:
                        context = self._launch_context(p, headless=True)
                        if not self._context_has_cookies(context, 'xiaohongshu.com') and self.xiaohongshu_cookie:
                            cookies = self._parse_cookie_string(self.xiaohongshu_cookie, '.xiaohongshu.com')
                            context.add_cookies(cookies)
                        page = context.pages[0] if context.pages else context.new_page()
                        try:
                            page.goto(xhs_url, wait_until='load', timeout=30000)
                        except PlaywrightTimeoutError:
                            pass
                        try:
                            page.wait_for_selector('#detail-title', timeout=10000)
                        except PlaywrightTimeoutError:
                            pass
                        time.sleep(2)
                        title = page.title()
                        context.close()
                        if title and ' - 小红书' in title:
                            return title.replace(' - 小红书', '').strip()
                        if title and title != '小红书 - 你访问的页面不见了':
                            return title.strip()
                except Exception:
                    pass
            
            # 回退到 HTTP 请求
            headers = self.headers.copy()
            cookie = self.xiaohongshu_cookie or self.get_browser_cookie_header('xiaohongshu.com')
            if cookie:
                headers['Cookie'] = cookie
            response = requests.get(url, headers=headers, timeout=30)
            response.encoding = response.apparent_encoding or 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 尝试从meta标签获取标题
            title_meta = soup.find('meta', property='og:title')
            if title_meta:
                title = title_meta.get('content')
                if title:
                    if ' - 小红书' in title:
                        return title.replace(' - 小红书', '').strip()
                    return title

            # 尝试从页面标题获取
            title_tag = soup.find('title')
            if title_tag:
                title_text = title_tag.get_text().strip()
                if ' - 小红书' in title_text:
                    return title_text.replace(' - 小红书', '').strip()

            return None

        except Exception as e:
            print(f"获取小红书标题失败: {e}", file=sys.stderr)
            return None

    def _get_toutiao_title(self, url):
        """
        获取今日头条文章标题（专用方法）

        Args:
            url: 今日头条文章URL

        Returns:
            str: 文章标题，失败返回 None
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            response.encoding = response.apparent_encoding or 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 尝试从meta标签获取标题
            title_meta = soup.find('meta', property='og:title')
            if title_meta:
                title = title_meta.get('content')
                if title:
                    return title

            # 尝试从页面标题获取
            title_tag = soup.find('title')
            if title_tag:
                title_text = title_tag.get_text().strip()
                return title_text

            return None

        except Exception as e:
            print(f"获取今日头条标题失败: {e}", file=sys.stderr)
            return None

    def fetch_wechat_article(self, url):
        """
        抓取微信公众号文章（含图片轮播消息）。

        普通图文与"图片轮播"消息都用 Playwright 渲染：正文从 js_content 解析，
        整组幻灯片从 window.cgiDataNew.picture_page_info_list 读取并下载。
        """
        print(f"正在抓取微信公众号文章: {url}\n")
        self.base_url = url

        if not PLAYWRIGHT_AVAILABLE:
            return self.fetch_with_playwright(url, 'general')

        try:
            with sync_playwright() as p:
                context = self._launch_context(p, headless=True)
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    page.goto(url, wait_until='domcontentloaded', timeout=60000)
                    try:
                        page.wait_for_load_state('networkidle', timeout=15000)
                    except PlaywrightTimeoutError:
                        pass
                    page.wait_for_timeout(2000)
                    data = page.evaluate("() => window.cgiDataNew || {}") or {}
                    rendered = page.content()
                finally:
                    context.close()

            soup = BeautifulSoup(rendered, 'html.parser')

            title = data.get('title') or ''
            if not title:
                og_title = soup.find('meta', property='og:title')
                if og_title:
                    title = og_title.get('content') or ''
            title = title or '未知标题'
            author = data.get('nick_name') or data.get('author') or ''
            publish_time = data.get('create_time') or ''

            print(f"标题: {title}")
            if author:
                print(f"作者: {author}")
            if publish_time:
                print(f"发布时间: {publish_time}")

            # 普通图文正文
            content_div = soup.find('div', id='js_content')
            markdown_content = ''
            if content_div:
                for tag in content_div.find_all(['script', 'style', 'nav', 'footer', 'iframe', 'noscript']):
                    tag.decompose()
                # 去除标题（与 front matter 重复）、赞赏/工具栏/发布时间/广告等噪声节点
                for sel in ['h1.rich_media_title', '.footer_link_cards', '.rich_media_tool',
                            '.rich_media_meta_list', '.reward_dialog', '.wx_bottom_sponsor_ad_area',
                            '.rich_media_info']:
                    for tag in content_div.select(sel):
                        tag.decompose()
                self.extract_images_from_content(content_div)

                desc_p = content_div.find('p', id='js_image_desc')
                if desc_p:
                    for br in desc_p.find_all('br'):
                        br.replace_with('\n')
                    lines = [ln.strip() for ln in desc_p.get_text('\n').split('\n')]
                    lines = [ln for ln in lines if ln]
                    markdown_content = '\n\n'.join(lines)
                else:
                    markdown_content = self.parse_content_to_markdown(content_div)
                    # 去掉正文开头与标题重复的 H1
                    title_line = f"# {title}"
                    if markdown_content.startswith(title_line):
                        markdown_content = markdown_content[len(title_line):].strip()

            # 整组幻灯片（图片轮播消息）
            slides = data.get('picture_page_info_list') or []
            slide_md = []
            for idx, item in enumerate(slides, 1):
                if not isinstance(item, dict):
                    continue
                cdn_url = item.get('cdn_url') or ''
                if not cdn_url:
                    continue
                cdn_url = cdn_url.replace('&amp;', '&')
                if cdn_url.startswith('//'):
                    cdn_url = 'https:' + cdn_url
                filename = self.download_image(cdn_url)
                if filename:
                    slide_md.append(f"![幻灯片 {idx}]({self.images_prefix}/{filename})")

            if slide_md:
                print(f"\n成功下载 {len(self.image_map)} 张图片\n")

            # 正文为空时，用简介文字兜底
            if not markdown_content.strip():
                intro_html = data.get('content_noencode') or data.get('desc') or ''
                intro_text = BeautifulSoup(intro_html, 'html.parser').get_text('\n').strip()
                markdown_content = intro_text

            # 组装 Markdown
            yaml_front_matter = "---\n"
            yaml_front_matter += f'title: "{title}"\n'
            if author:
                yaml_front_matter += f'author: "{author}"\n'
            if publish_time:
                yaml_front_matter += f'date: "{publish_time}"\n'
            yaml_front_matter += f'url: "{url}"\n'
            yaml_front_matter += "---\n\n"

            full_markdown = yaml_front_matter + "\n" + markdown_content.strip()
            if slide_md:
                full_markdown += "\n\n" + "\n\n".join(slide_md)
            full_markdown += "\n\n---\n\n" + f"**原文链接：** {url}\n"

            md_filename = self.generate_md_filename(title)
            md_filepath = self.output_dir / md_filename
            counter = 1
            while md_filepath.exists():
                base_name = md_filename[:-3]
                md_filename = f"{base_name}_{counter}.md"
                md_filepath = self.output_dir / md_filename
                counter += 1

            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(full_markdown)

            print(f"\n✓ 文章已保存: {md_filepath}")
            print(f"✓ 图片已保存到: {self.images_dir}")

            return {
                'success': True,
                'title': title,
                'author': author,
                'publish_time': publish_time,
                'md_path': str(md_filepath),
                'images_dir': str(self.images_dir),
                'images_count': len(self.image_map),
                'url': url,
            }

        except Exception as e:
            print(f"\n✗ 抓取失败: {e}")
            return self.fetch_with_playwright(url, 'general')

    def fetch(self, url):
        """
        抓取文章并保存为Markdown
        
        Args:
            url: 文章URL
            
        Returns:
            dict: 抓取结果，包含标题、作者、保存路径等信息
        """
        # 检查是否为知乎链接
        if self.is_zhihu_url(url):
            return self.fetch_zhihu_article(url)
        
        # 检查是否为小红书链接
        if self.is_xiaohongshu_url(url):
            return self.fetch_xiaohongshu_note(url)

        # 检查是否为微信公众号链接
        if self.is_wechat_url(url):
            return self.fetch_wechat_article(url)

        # 检查是否为今日头条链接
        if self.is_toutiao_url(url):
            return self.fetch_toutiao_article(url)
        
        print(f"正在抓取文章: {url}\n")
        self.base_url = url
        
        try:
            # 获取文章内容（自动附加浏览器登录态）
            response = requests.get(url, headers=self._headers_with_browser_cookies(url), timeout=30)
            response.encoding = response.apparent_encoding or 'utf-8'
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 尝试多种方式提取标题
            title = None
            # Open Graph标题
            og_title = soup.find('meta', property='og:title')
            if og_title:
                title = og_title.get('content')
            # Twitter标题
            if not title:
                twitter_title = soup.find('meta', attrs={'name': 'twitter:title'})
                if twitter_title:
                    title = twitter_title.get('content')
            # 微信公众号标题
            if not title:
                title_tag = soup.find('h1', class_='rich_media_title')
                if title_tag:
                    title = title_tag.get_text().strip()
            # 普通h1标签
            if not title:
                title_tag = soup.find('h1')
                if title_tag:
                    title = title_tag.get_text().strip()
            # 页面title标签
            if not title:
                title_tag = soup.find('title')
                if title_tag:
                    title = title_tag.get_text().strip()
                    # 清理常见后缀
                    title = re.split(r'[-_|]', title)[0].strip()
            
            title = title or '未知标题'
            print(f"标题: {title}")
            
            # 尝试提取作者
            author = None
            # 微信公众号作者
            author_tag = soup.find('a', id='js_name')
            if author_tag:
                author = author_tag.get_text().strip()
            # meta author
            if not author:
                author_meta = soup.find('meta', attrs={'name': 'author'})
                if author_meta:
                    author = author_meta.get('content')
            if author:
                print(f"作者: {author}")
            
            # 尝试提取发布时间
            publish_time = None
            # 微信公众号时间
            time_tag = soup.find('em', id='publish_time')
            if time_tag:
                publish_time = time_tag.get_text().strip()
            # meta时间
            if not publish_time:
                time_meta = soup.find('meta', property='article:published_time')
                if time_meta:
                    publish_time = time_meta.get('content')
            # time标签
            if not publish_time:
                time_tag = soup.find('time')
                if time_tag:
                    publish_time = time_tag.get('datetime') or time_tag.get_text().strip()
            if publish_time:
                print(f"发布时间: {publish_time}")
            
            # 尝试多种方式提取正文内容
            content_div = None
            
            # 微信公众号内容
            content_div = soup.find('div', id='js_content')
            
            # 其他常见的内容容器
            if not content_div:
                content_selectors = [
                    'article',
                    '[class*="content"]',
                    '[class*="article"]',
                    '[class*="post"]',
                    '[class*="entry"]',
                    'main',
                    '#content',
                    '#article',
                    '#main',
                ]
                for selector in content_selectors:
                    content_div = soup.select_one(selector)
                    if content_div:
                        break
            
            # 最后尝试body
            if not content_div:
                content_div = soup.find('body')
            
            if not content_div:
                raise ValueError("无法提取文章内容")
            
            # 移除不需要的元素
            for tag in content_div.find_all(['script', 'style', 'nav', 'footer', 'iframe', 'noscript']):
                tag.decompose()
            
            # 下载所有图片
            self.extract_images_from_content(content_div)
            
            # 转换内容为Markdown
            markdown_content = self.parse_content_to_markdown(content_div)
            
            # 构建YAML front matter
            yaml_front_matter = "---\n"
            yaml_front_matter += f"title: \"{title}\"\n"
            if author:
                yaml_front_matter += f"author: \"{author}\"\n"
            if publish_time:
                yaml_front_matter += f"date: \"{publish_time}\"\n"
            yaml_front_matter += f"url: \"{url}\"\n"
            yaml_front_matter += "---\n\n"

            # 构建完整的Markdown文档
            full_markdown = yaml_front_matter
            full_markdown += "\n"
            full_markdown += markdown_content.strip()
            full_markdown += "\n\n---\n\n"
            full_markdown += f"**原文链接：** {url}\n"
            
            # 保存Markdown文件
            md_filename = self.generate_md_filename(title)
            md_filepath = self.output_dir / md_filename
            
            # 如果文件已存在，添加序号
            counter = 1
            while md_filepath.exists():
                base_name = md_filename[:-3]
                md_filename = f"{base_name}_{counter}.md"
                md_filepath = self.output_dir / md_filename
                counter += 1
            
            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(full_markdown)
            
            print(f"\n✓ 文章已保存: {md_filepath}")
            print(f"✓ 图片已保存到: {self.images_dir}")
            
            return {
                'success': True,
                'title': title,
                'author': author,
                'publish_time': publish_time,
                'md_path': str(md_filepath),
                'images_dir': str(self.images_dir),
                'images_count': len(self.image_map),
                'url': url
            }
            
        except Exception as e:
            error_msg = f"抓取失败: {e}"
            print(f"\n✗ {error_msg}")
            print("\n尝试使用 Playwright 备用方案...")
            return self.fetch_with_playwright(url, 'general')


def main():
    """命令行入口函数"""
    import argparse
    import time
    
    parser = argparse.ArgumentParser(
        description='网页文章爬取工具 - 将文章转换为Markdown并下载图片',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 基础用法（保存到脚本所在目录的output文件夹）
  python fetcher.py https://example.com/article
  
  # 只获取文章标题（不下载内容）
  python fetcher.py https://example.com/article --title-only
  
  # 文件名不包含日期前缀
  python fetcher.py https://example.com/article --no-date-prefix
  
  # 指定Markdown文件输出目录
  python fetcher.py https://example.com/article -o ./output
  
  # 指定图片保存目录
  python fetcher.py https://example.com/article -i ./images
  
  # 同时指定输出目录和图片目录
  python fetcher.py https://example.com/article -o ./output -i ./images

功能说明:
  - 自动识别网页类型，提取标题、作者、发布时间
  - 将HTML内容转换为Markdown格式
  - 下载文章中的所有图片到本地
  - 图片命名格式：时间戳_序号.扩展名（如：202603101421_001.jpg）
  - 支持多种图片格式（jpg/png/gif/webp/svg/bmp）
  - 文件名默认包含日期前缀（如：20260310_文章标题.md）
        '''
    )
    
    parser.add_argument('url', nargs='?', help='要抓取的文章URL')
    parser.add_argument('-o', '--output', help='Markdown文件输出目录（默认为脚本所在目录的output文件夹）')
    parser.add_argument('-i', '--images', help='图片保存目录（默认为输出目录下的images文件夹）')
    parser.add_argument('-t', '--title-only', action='store_true', help='仅获取文章标题，不下载内容')
    parser.add_argument('--no-date-prefix', action='store_true', help='文件名不包含日期前缀（默认包含日期前缀，如：20260310_文章标题.md）')
    parser.add_argument('--login', nargs='?', const='', metavar='URL', help='打开浏览器登录一次以保存登录态（默认打开知乎/小红书首页）')
    parser.add_argument('--browser', choices=['edge', 'chrome', 'chromium'], default=None, help='使用的浏览器（默认 edge）')
    parser.add_argument('--profile-dir', default=None, help='浏览器登录态配置目录（默认 .browser-profile）')
    parser.add_argument('-v', '--version', action='version', version='%(prog)s 2.4.0')
    
    args = parser.parse_args()
    
    # 记录开始时间
    start_time = time.time()
    
    # 创建抓取器实例
    date_prefix = not args.no_date_prefix  # 默认为True，除非指定--no-date-prefix
    fetcher = ArticleFetcher(
        output_dir=args.output, images_dir=args.images, date_prefix=date_prefix,
        browser=args.browser, profile_dir=args.profile_dir,
    )

    # 登录模式
    if args.login is not None:
        return fetcher.login(args.login or None)

    if not args.url:
        parser.error('需要提供要抓取的文章URL，或使用 --login 登录')
    
    # 仅获取标题
    if args.title_only:
        title = fetcher.get_title(args.url)
        if title:
            print(title)
        else:
            print("无法获取文章标题")
        # 计算耗时
        elapsed_time = time.time() - start_time
        print(f"\n耗时: {elapsed_time:.2f} 秒")
        return 0 if title else 1
    
    # 执行抓取
    result = fetcher.fetch(args.url)
    
    # 计算耗时
    elapsed_time = time.time() - start_time
    print(f"\n耗时: {elapsed_time:.2f} 秒")
    
    # 明确结果：成功给出存放路径，失败给出原因
    if result.get('success'):
        if result.get('md_path'):
            print(f"✓ 成功！文章已保存到: {result['md_path']}")
    else:
        print(f"✗ 抓取失败: {result.get('error', '未知错误')}")
    
    # 返回退出码
    return 0 if result.get('success') else 1


if __name__ == '__main__':
    import sys
    sys.exit(main())
