import os, json, time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv()
cookie = os.getenv('XIAOHONGSHU_COOKIE', '')

cookies_list = []
for item in cookie.split(';'):
    item = item.strip()
    if '=' in item:
        name, value = item.split('=', 1)
        cookies_list.append({
            'name': name.strip(),
            'value': value.strip(),
            'domain': '.xiaohongshu.com',
            'path': '/'
        })

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    context.add_cookies(cookies_list)
    page = context.new_page()
    
    # First visit homepage to establish session
    page.goto('https://www.xiaohongshu.com', wait_until='load', timeout=30000)
    time.sleep(2)
    
    # Try to fetch note detail via page.evaluate
    note_id = '6a1e728a000000003502eeab'
    result = page.evaluate("""
        async () => {
            try {
                const response = await fetch('https://edith.xiaohongshu.com/api/sns/web/v1/feed', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json;charset=UTF-8',
                    },
                    body: JSON.stringify({
                        source_note_id: '""" + note_id + """',
                        image_formats: ['jpg', 'webp', 'avif'],
                        extra: { need_body_topic: 1 }
                    })
                });
                const data = await response.json();
                return JSON.stringify({status: response.status, data: data});
            } catch(e) {
                return JSON.stringify({error: e.message});
            }
        }
    """)
    print('Fetch result:', result[:500])
    
    browser.close()