import requests, re, json, sys
url='https://www.collegesearch.in/engineering?page=1'
try:
    resp = requests.get(url, verify=False, timeout=15)
except Exception as e:
    print('Request error:', e)
    sys.exit(1)
if resp.status_code != 200:
    print('Error status', resp.status_code)
    sys.exit(1)
# Find first college link
m = re.search(r'href\s*=\s*"(/engineering/[^\"]+)"', resp.text)
if m:
    link = 'https://www.collegesearch.in' + m.group(1)
    print(json.dumps({'first_url': link}))
else:
    print(json.dumps({'first_url': None}))
