"""Read-only audit of BoardingEdu and AdmissionTeam PostgreSQL databases."""
import os
from pathlib import Path

import psycopg

PASSWORD = None
for env_path in (
    Path(r"C:\Users\HP\OneDrive\Documents\AdmissionTeam\backend\.env"),
    Path(r"C:\Users\HP\OneDrive\Documents\BoardingEdu\backend\.env"),
):
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("DB_PASSWORD=") and line.split("=", 1)[1].strip():
            PASSWORD = line.split("=", 1)[1].strip()
            break
    if PASSWORD:
        break

conn = psycopg.connect(host="localhost", port=5432, user="postgres", password=PASSWORD, dbname="postgres")
conn.autocommit = True
cur = conn.cursor()
cur.execute("SELECT datname FROM pg_database WHERE datistemplate = false ORDER BY 1")
print("DATABASES")
for (name,) in cur.fetchall():
    print(name)
conn.close()

CANDIDATES = [
    "boardingedu",
    "boardingedu_production_copy",
    "admissionteam_db",
    "admissionteam",
]


def audit(dbname):
    print("\n====", dbname)
    try:
        c = psycopg.connect(host="localhost", port=5432, user="postgres", password=PASSWORD, dbname=dbname)
    except Exception as exc:
        print("CONNECT_FAIL", type(exc).__name__)
        return
    cur = c.cursor()
    cur.execute(
        """
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_name IN (
          'schools','school_types','school_photos','boards','countries','states','cities',
          'locations','school_facilities','school_grades','facilities','grades'
        )
        ORDER BY 1
        """
    )
    tables = [r[0] for r in cur.fetchall()]
    print("tables", tables)
    if "school_types" in tables:
        cur.execute(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema='public' AND table_name ILIKE '%school_type%'
            ORDER BY 1
            """
        )
        print("type_tables", [r[0] for r in cur.fetchall()])
        cur.execute("SELECT type_code, type_name, slug FROM school_types ORDER BY type_code")
        print("TYPES")
        for row in cur.fetchall():
            print(row)
    if "schools" in tables:
        cur.execute("SELECT COUNT(*) FROM schools")
        print("school_count", cur.fetchone()[0])
        cols = []
        cur.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_name='schools' ORDER BY ordinal_position
            """
        )
        print("school_columns", [r[0] for r in cur.fetchall()])
        if "institution_category" in [c for c in []]:
            pass
        cur.execute(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_name='schools' AND column_name='institution_category'
            """
        )
        if cur.fetchone():
            cur.execute("SELECT COALESCE(institution_category,'(null)'), COUNT(*) FROM schools GROUP BY 1 ORDER BY 2 DESC")
            print("categories")
            for row in cur.fetchall():
                print(row)
        cur.execute("SELECT verification_status, status, COUNT(*) FROM schools GROUP BY 1,2 ORDER BY 3 DESC")
        print("verification")
        for row in cur.fetchall():
            print(row)
        cur.execute(
            """
            SELECT COUNT(*) FILTER (WHERE school_image_url <> '') AS covers,
                   COUNT(*) FILTER (WHERE school_logo_url <> '') AS logos
            FROM schools
            """
        )
        print("image_fields", cur.fetchone())
    if "school_photos" in tables:
        cur.execute("SELECT COUNT(*), COUNT(DISTINCT school_id) FROM school_photos")
        print("photos", cur.fetchone())
    c.close()


for name in CANDIDATES:
    audit(name)
