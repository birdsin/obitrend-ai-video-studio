"""Persistence layer. Owner IDs must come from verified authentication."""
import os
from uuid import UUID, uuid4
import psycopg
from psycopg.rows import dict_row

def connect():
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    return psycopg.connect(url, row_factory=dict_row)

def create_project(owner_id: UUID, title: str, studio: str, duration: int, ratio: str):
    with connect() as conn:
        return conn.execute(
            """INSERT INTO projects (id, owner_id, title, studio, target_duration_seconds, aspect_ratio)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
            (uuid4(), owner_id, title, studio, duration, ratio),
        ).fetchone()

def list_projects(owner_id: UUID, limit: int = 50):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM projects WHERE owner_id=%s ORDER BY created_at DESC, id LIMIT %s",
            (owner_id, max(1, min(limit, 100))),
        ).fetchall()

def get_project(owner_id: UUID, project_id: UUID):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM projects WHERE owner_id=%s AND id=%s",
            (owner_id, project_id),
        ).fetchone()
