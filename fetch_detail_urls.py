import json, sys
from playwright.sync_api import sync_playwright

category_url = 'https://www.collegesearch.in/engineering/colleges-bangalore'
limit = 5  # we will limit the number of detail URLs

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(category_url, wait_until='networkidle')
    # College cards appear as links containing '/engineering/' but not ending with the category name
    links = page.eval_on_selector_all('a[href*="/engineering/"]', 'els => els.map(e => e.href)')
    uniq = []
    for l in links:
        if '/engineering/' in l and not l.rstrip('/').endswith('colleges-bangalore') and l not in uniq:
            uniq.append(l)
        if len(uniq) >= limit:
            break
    result = {'college_detail_urls': uniq}
    print(json.dumps(result))
    browser.close()
