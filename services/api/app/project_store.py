"""Persistence layer. Owner IDs must come from verified authentication."""
import os
from uuid import UUID, uuid4
import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row

def connect():
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    return psycopg.connect(url, row_factory=dict_row)

def create_project(owner_id: UUID, title: str, studio: str, duration: int, ratio: str, prompt: str = ""):
    with connect() as conn:
        return conn.execute(
            """INSERT INTO projects (id, owner_id, title, studio, target_duration_seconds, aspect_ratio, prompt)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (uuid4(), owner_id, title, studio, duration, ratio, prompt),
        ).fetchone()

def list_projects(owner_id: UUID, limit: int = 50):
    with connect() as conn:
        return conn.execute(
            "SELECT id, title, studio, target_duration_seconds, aspect_ratio, created_at FROM projects WHERE owner_id=%s ORDER BY created_at DESC, id LIMIT %s",
            (owner_id, max(1, min(limit, 100))),
        ).fetchall()

def get_project(owner_id: UUID, project_id: UUID):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM projects WHERE owner_id=%s AND id=%s",
            (owner_id, project_id),
        ).fetchone()

def list_references(owner_id: UUID, project_id: UUID):
    with connect() as conn:
        return conn.execute(
            """SELECT id, asset_id, kind, name, description, locked FROM project_references
               WHERE project_id=%s AND owner_id=%s ORDER BY kind, name, id""",
            (project_id, owner_id),
        ).fetchall()

def create_reference(owner_id: UUID, project_id: UUID, ref):
    with connect() as conn:
        # Serialize additions for this project so the reference cap holds under concurrency.
        project = conn.execute(
            "SELECT id FROM projects WHERE id=%s AND owner_id=%s FOR UPDATE",
            (project_id, owner_id),
        ).fetchone()
        if project is None:
            return None
        count = conn.execute(
            "SELECT count(*) AS n FROM project_references WHERE project_id=%s AND owner_id=%s",
            (project_id, owner_id),
        ).fetchone()["n"]
        if count >= 200:
            raise ValueError("Reference library is full (200 images)")
        asset = conn.execute(
            "SELECT id FROM media_assets WHERE id=%s AND project_id=%s AND owner_id=%s",
            (ref.asset_id, project_id, owner_id),
        ).fetchone()
        if not asset:
            raise ValueError("Reference image is not in this project")
        row = conn.execute(
            """INSERT INTO project_references (id, project_id, owner_id, asset_id, kind, name, description, locked)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (project_id, asset_id) DO NOTHING
               RETURNING id, asset_id, kind, name, description, locked""",
            (uuid4(), project_id, owner_id, ref.asset_id, ref.kind, ref.name, ref.description, ref.locked),
        ).fetchone()
        if row is None:
            raise ValueError("Reference already registered")
        return row

def save_screenplay(owner_id: UUID, project_id: UUID, screenplay):
    with connect() as conn:
        project = conn.execute(
            """SELECT target_duration_seconds, aspect_ratio FROM projects
               WHERE id=%s AND owner_id=%s FOR UPDATE""",
            (project_id, owner_id),
        ).fetchone()
        if not project:
            return False
        if project_id != screenplay.project_id:
            raise ValueError("Screenplay must belong to this project")
        if (project["target_duration_seconds"], project["aspect_ratio"]) != (
            screenplay.target_duration_seconds, screenplay.aspect_ratio
        ):
            raise ValueError("Screenplay runtime and format must match the project")
        refs = {
            r["id"]: r["kind"] for r in conn.execute(
                """SELECT id, kind FROM project_references
                   WHERE project_id=%s AND owner_id=%s""",
                (project_id, owner_id),
            ).fetchall()
        }
        for scene in screenplay.scenes:
            if scene.location_id is not None and refs.get(scene.location_id) != "location":
                raise ValueError("A scene location must reference a location in this project")
            for shot in scene.shots:
                if any(ref_id not in refs for ref_id in shot.reference_ids):
                    raise ValueError("Shot references must belong to this project")
        clip_ids = {shot.clip_id for scene in screenplay.scenes for shot in scene.shots if shot.clip_id}
        if clip_ids:
            matching = conn.execute(
                """SELECT id FROM render_jobs WHERE id=ANY(%s) AND project_id=%s AND owner_id=%s
                   AND status='completed' AND aspect_ratio=%s""",
                (list(clip_ids), project_id, owner_id, screenplay.aspect_ratio),
            ).fetchall()
            if {row["id"] for row in matching} != clip_ids:
                raise ValueError("Shot previews must be completed clips from this project")
        conn.execute(
            "UPDATE projects SET screenplay=%s WHERE id=%s AND owner_id=%s",
            (Jsonb(screenplay.model_dump(mode="json")), project_id, owner_id),
        )
        return True
