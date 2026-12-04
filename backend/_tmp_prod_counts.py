from pathlib import Path
import re
import psycopg

text = Path(
    r"C:\Users\HP\.cursor\projects\c-Users-HP-OneDrive-Documents-AdmissionTeam\terminals\223544.txt"
).read_text(encoding="utf-8", errors="replace")
match = re.search(r"postgresql://[^\s]+", text)
if not match:
    raise SystemExit("no url")
conn = psycopg.connect(match.group(0), connect_timeout=15)
cur = conn.cursor()

def count(sql: str):
    try:
        cur.execute(sql)
        return cur.fetchone()[0]
    except Exception as exc:
        conn.rollback()
        return type(exc).__name__

print("tables", count("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public'"))
print("schools", count("SELECT COUNT(*) FROM schools"))
print("colleges", count("SELECT COUNT(*) FROM colleges"))
print("verified_schools", count("SELECT COUNT(*) FROM schools WHERE status AND verification_status='VERIFIED'"))
print("verified_colleges", count("SELECT COUNT(*) FROM colleges WHERE status AND verification_status='VERIFIED'"))
print("users", count("SELECT COUNT(*) FROM users"))
conn.close()
