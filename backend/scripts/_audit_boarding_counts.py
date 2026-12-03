"""Deeper read-only counts for the BoardingEdu production copy."""
from pathlib import Path
import psycopg

PASSWORD = None
for line in Path(r"C:\Users\HP\OneDrive\Documents\BoardingEdu\backend\.env").read_text(encoding="utf-8", errors="replace").splitlines():
    if line.startswith("DB_PASSWORD=") and line.split("=", 1)[1].strip():
        PASSWORD = line.split("=", 1)[1].strip()
        break

def connect(dbname):
    return psycopg.connect(host="localhost", port=5432, user="postgres", password=PASSWORD, dbname=dbname)

src = connect("boardingedu_production_copy")
cur = src.cursor()
print("M2M columns")
cur.execute("""
SELECT column_name FROM information_schema.columns
WHERE table_name='schools_school_types' ORDER BY ordinal_position
""")
print([r[0] for r in cur.fetchall()])

cur.execute("""
SELECT t.type_code, COUNT(DISTINCT m.school_id)
FROM school_types t
JOIN schools_school_types m ON m.schooltype_id = t.school_type_id
GROUP BY 1 ORDER BY 1
""")
print("type counts")
for row in cur.fetchall():
    print(row)

cur.execute("""
WITH typed AS (
  SELECT m.school_id,
         bool_or(t.type_code='BOARDING') AS boarding,
         bool_or(t.type_code='DAY-BOARDING') AS day_boarding,
         bool_or(t.type_code='DAY') AS day_only_flag
  FROM schools_school_types m
  JOIN school_types t ON t.school_type_id = m.schooltype_id
  GROUP BY m.school_id
)
SELECT
  COUNT(*) FILTER (WHERE boarding AND NOT day_boarding) AS boarding_only,
  COUNT(*) FILTER (WHERE day_boarding AND NOT boarding) AS day_boarding_only,
  COUNT(*) FILTER (WHERE boarding AND day_boarding) AS both,
  COUNT(*) FILTER (WHERE day_only_flag AND NOT boarding AND NOT day_boarding) AS day_only,
  COUNT(*) AS typed_schools
FROM typed
""")
print("eligibility", cur.fetchone())

cur.execute("""
SELECT COUNT(*) FROM schools s
WHERE NOT EXISTS (SELECT 1 FROM schools_school_types m WHERE m.school_id = s.school_id)
""")
print("untyped", cur.fetchone()[0])

cur.execute("""
SELECT COUNT(*) FROM schools
WHERE school_name IS NULL OR btrim(school_name)='' OR address IS NULL OR btrim(address)=''
   OR state_id IS NULL OR city_id IS NULL OR country_id IS NULL
""")
print("incomplete identity/location", cur.fetchone()[0])

cur.execute("""
SELECT lower(school_name), state_id, city_id, COUNT(*)
FROM schools GROUP BY 1,2,3 HAVING COUNT(*)>1 ORDER BY COUNT(*) DESC LIMIT 15
""")
print("name+geo dupes")
for row in cur.fetchall():
    print(row[0][:60], row[3])

cur.execute("SELECT COUNT(*) FROM (SELECT lower(school_name), state_id, city_id FROM schools GROUP BY 1,2,3 HAVING COUNT(*)>1) d")
print("dupe groups", cur.fetchone()[0])

cur.execute("""
SELECT substring(school_image_url from 'https?://([^/]+)') AS host, COUNT(*)
FROM schools WHERE school_image_url <> '' GROUP BY 1 ORDER BY 2 DESC LIMIT 12
""")
print("cover hosts")
for row in cur.fetchall():
    print(row)

cur.execute("""
SELECT substring(photo_url from 'https?://([^/]+)') AS host, COUNT(*)
FROM school_photos GROUP BY 1 ORDER BY 2 DESC LIMIT 12
""")
print("photo hosts")
for row in cur.fetchall():
    print(row)

cur.execute("""
SELECT substring(school_logo_url from 'https?://([^/]+)') AS host, COUNT(*)
FROM schools WHERE school_logo_url <> '' GROUP BY 1 ORDER BY 2 DESC LIMIT 12
""")
print("logo hosts")
for row in cur.fetchall():
    print(row)

cur.execute("SELECT COUNT(*) FROM school_photos WHERE photo_url ILIKE '%watermark%' OR caption ILIKE '%watermark%'")
print("watermark-labelled photos", cur.fetchone()[0])

for table in ("fee_structures", "fee_items", "academic_years", "boarding_school_profiles"):
    cur.execute("SELECT to_regclass(%s)", (table,))
    print("table", table, cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM fee_structures")
print("fee_structures", cur.fetchone()[0])
cur.execute("SELECT COUNT(DISTINCT school_id) FROM fee_structures")
print("schools with fees", cur.fetchone()[0])

cur.execute("SELECT country_name, COUNT(*) FROM countries c JOIN schools s ON s.country_id=c.country_id GROUP BY 1")
print("countries")
for row in cur.fetchall():
    print(row)

print("states", end=" ")
cur.execute("SELECT COUNT(DISTINCT state_id) FROM schools")
print(cur.fetchone()[0])
cur.execute("SELECT COUNT(DISTINCT city_id) FROM schools")
print("cities", cur.fetchone()[0])

cur.execute("""
SELECT school_image_url FROM schools WHERE school_image_url <> '' LIMIT 3
""")
print("sample covers")
for row in cur.fetchall():
    print(row[0][:180])

cur.execute("SELECT photo_url, caption, category FROM school_photos LIMIT 3")
print("sample photos")
for row in cur.fetchall():
    print(row[0][:160], "|", row[1], "|", row[2])

src.close()

tgt = connect("admissionteam_db")
tcur = tgt.cursor()
tcur.execute("SELECT type_code, type_name FROM school_types ORDER BY 1")
print("TARGET TYPES", tcur.fetchall())
tcur.execute("SELECT school_code, school_name, institution_category, verification_status FROM schools")
print("TARGET SCHOOLS")
for row in tcur.fetchall():
    print(row)
tcur.execute("SELECT COUNT(*) FROM countries")
print("target countries", tcur.fetchone()[0])
tcur.execute("SELECT COUNT(*) FROM states")
print("target states", tcur.fetchone()[0])
tcur.execute("SELECT COUNT(*) FROM cities")
print("target cities", tcur.fetchone()[0])
tcur.execute("SELECT country_code, country_name FROM countries")
print("target country rows", tcur.fetchall())
tgt.close()
