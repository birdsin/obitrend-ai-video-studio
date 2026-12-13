"""Run with DATABASE_URL and psycopg installed; back up existing data first."""
import hashlib
import os
from pathlib import Path
import psycopg

def migrate():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(724619031)")
        conn.execute("""CREATE TABLE IF NOT EXISTS studio_schema_migrations (
            filename text PRIMARY KEY, checksum text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT now())""")
        for path in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            row = conn.execute("SELECT checksum FROM studio_schema_migrations WHERE filename=%s", (path.name,)).fetchone()
            if row:
                if row[0] != digest:
                    raise RuntimeError("Applied migration changed: " + path.name)
                continue
            sql = raw.decode().strip()
            if not sql.startswith("BEGIN;") or not sql.endswith("COMMIT;"):
                raise RuntimeError("Expected transaction wrapper: " + path.name)
            with conn.transaction():
                conn.execute(sql[len("BEGIN;"):-len("COMMIT;")])
                conn.execute("INSERT INTO studio_schema_migrations(filename,checksum) VALUES (%s,%s)", (path.name,digest))
            print("Applied", path.name)
        for table in ("projects","media_assets","project_references","screenplays","generation_jobs"):
            if not conn.execute("SELECT to_regclass(%s)", ("public."+table,)).fetchone()[0]:
                raise RuntimeError("Missing required table: "+table)
        print("Migration ledger and required tables verified.")

if __name__ == "__main__":
    migrate()
