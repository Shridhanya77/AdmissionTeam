import requests, json, sys
url='https://www.collegesearch.in/engineering/colleges-delhi-ncr'
try:
    resp = requests.get(url, verify=False, timeout=20)
except Exception as e:
    print(json.dumps({'error':'request_failed','msg':str(e)}))
    sys.exit(1)
if resp.status_code != 200:
    print(json.dumps({'error':'status','code':resp.status_code}))
    sys.exit(1)
print(json.dumps({'snippet': resp.text[:2000]}))
