import json, sys
from playwright.sync_api import sync_playwright

list_url = 'https://www.collegesearch.in/engineering?page=1'

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(list_url, wait_until='networkidle')
    # Collect all hrefs containing '/engineering/'
    links = page.eval_on_selector_all('a[href*="/engineering/"]', "els => els.map(e => e.href)")
    # Deduplicate and filter out generic list page links
    uniq = []
    for l in links:
        if '/engineering/' in l and not l.rstrip('/').endswith('engineering') and l not in uniq:
            uniq.append(l)
    result = {'college_urls': uniq[:5]}
    print(json.dumps(result))
    browser.close()
