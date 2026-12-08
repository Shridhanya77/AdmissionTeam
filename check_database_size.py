
import getpass
import psycopg

url = getpass.getpass("Enter Render External Database URL: ")

if not url.startswith(("postgres://", "postgresql://")):
    raise ValueError("Invalid PostgreSQL connection URL")

if "sslmode=" not in url:
    url += ("&" if "?" in url else "?") + "sslmode=require"

with psycopg.connect(url, connect_timeout=20) as conn:
    with conn.cursor() as cursor:

        # Overall database size
        cursor.execute("""
            SELECT
                current_database(),
                pg_size_pretty(
                    pg_database_size(current_database())
                ),
                pg_database_size(current_database());
        """)

        name, pretty_size, bytes_size = cursor.fetchone()

        print("\n========== DATABASE SIZE ==========")
        print("Database:", name)
        print("Size:", pretty_size)
        print("Size in MB:", round(bytes_size / (1024 * 1024), 2))
        print("Size in GB:", round(bytes_size / (1024 ** 3), 3))

        # Largest tables
        cursor.execute("""
            SELECT
                schemaname || '.' || relname AS table_name,
                pg_size_pretty(pg_total_relation_size(relid)),
                pg_total_relation_size(relid),
                n_live_tup,
                n_dead_tup
            FROM pg_stat_user_tables
            ORDER BY pg_total_relation_size(relid) DESC
            LIMIT 20;
        """)

        print("\n========== TOP 20 LARGEST TABLES ==========")

        for row in cursor.fetchall():
            print(row)

print("\nInspection completed. No database records were modified.")
