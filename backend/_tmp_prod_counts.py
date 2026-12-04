import re
from pathlib import Path

import psycopg

text = Path(
    r"C:\Users\HP\.cursor\projects\c-Users-HP-OneDrive-Documents-AdmissionTeam\terminals\223545.txt"
).read_text(encoding="utf-8", errors="replace")
match = re.search(r"postgresql://\S+", text)
if not match:
    raise SystemExit("tunnel url missing")

targets = {
    "railway": match.group(0),
    "local": "postgresql://postgres:postgres123@127.0.0.1:5432/admissionteam",
}

sqls = [
    ("schools", "SELECT COUNT(*) FROM schools"),
    ("colleges", "SELECT COUNT(*) FROM colleges"),
    ("verified_schools", "SELECT COUNT(*) FROM schools WHERE status IS TRUE AND verification_status = 'VERIFIED'"),
    ("verified_colleges", "SELECT COUNT(*) FROM colleges WHERE status IS TRUE AND verification_status = 'VERIFIED'"),
    ("school_sources", "SELECT COUNT(*) FROM school_fact_sources"),
    ("users", "SELECT COUNT(*) FROM users"),
]

for name, url in targets.items():
    print("==", name)
    try:
        connection = psycopg.connect(url, connect_timeout=15)
    except Exception as exc:
        print("connect", type(exc).__name__)
        continue
    cursor = connection.cursor()
    for label, sql in sqls:
        try:
            cursor.execute(sql)
            print(label, cursor.fetchone()[0])
        except Exception as exc:
            connection.rollback()
            print(label, type(exc).__name__)
    connection.close()
