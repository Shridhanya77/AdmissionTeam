import json, sys
from playwright.sync_api import sync_playwright

url = 'https://www.collegesearch.in/engineering/colleges-delhi-ncr'

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(url, wait_until='networkidle')
    html = page.content()
    # Trim to first 2000 characters for brevity
    snippet = html[:2000]
    print(json.dumps({'snippet': snippet}))
    browser.close()
