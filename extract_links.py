import requests, re, json, sys
from bs4 import BeautifulSoup

url='https://www.collegesearch.in/engineering?page=1'
resp=requests.get(url, verify=False, timeout=15)
if resp.status_code!=200:
    print('Error', resp.status_code)
    sys.exit(1)
html=resp.text
soup=BeautifulSoup(html, 'html.parser')
links=[]
for a in soup.find_all('a', href=True):
    href=a['href']
    if href.startswith('/engineering/') and not href.endswith('engineering'):
        full='https://www.collegesearch.in'+href
        if full not in links:
            links.append(full)
            if len(links)>=15:
                break
print(json.dumps({'college_urls': links[:15]}))
