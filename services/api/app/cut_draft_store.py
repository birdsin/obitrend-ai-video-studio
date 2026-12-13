"""One private cut draft per project, with optimistic concurrency."""

from psycopg.types.json import Jsonb

from app.clip_timing import clip_lengths
from app.export_store import validate_media
from app.project_store import connect
from app.render_store import RenderError

FIELDS = "revision, clip_ids, audio_layers, updated_at"


def project(conn, owner, project_id, lock=False):
    row = conn.execute(
        "SELECT aspect_ratio FROM projects WHERE id=%s AND owner_id=%s"
        + (" FOR UPDATE" if lock else ""), (project_id, owner),
    ).fetchone()
    if not row:
        raise RenderError(404, "Project not found")
    return row["aspect_ratio"]


def read(conn, owner, project_id):
    return conn.execute(
        f"SELECT {FIELDS} FROM cut_drafts WHERE project_id=%s AND owner_id=%s", (project_id, owner),
    ).fetchone()


def get(owner, project_id):
    with connect() as conn:
        ratio = project(conn, owner, project_id)
        row = read(conn, owner, project_id)
        if not row:
            return {"revision": 0, "clip_ids": [], "audio_layers": [], "updated_at": None, "warning": None, "clip_lengths": {}}
        warning = None
        try:
            validate_media(conn, owner, project_id, ratio, row["clip_ids"], row["audio_layers"])
        except RenderError as exc:
            warning = f"Some saved edits need attention before saving or exporting: {exc}"
        return {**row, "warning": warning, "clip_lengths": clip_lengths(conn, owner, project_id, ratio, row["clip_ids"])}


def save(owner, project_id, revision, clips, layers):
    with connect() as conn:
        ratio = project(conn, owner, project_id, lock=True)
        current = read(conn, owner, project_id)
        if revision != (current["revision"] if current else 0):
            raise RenderError(409, "A saved cut already exists or changed elsewhere. Load it before saving over it.")
        validate_media(conn, owner, project_id, ratio, clips, layers)
        row = conn.execute(
            f"""INSERT INTO cut_drafts (project_id, owner_id, clip_ids, audio_layers)
                VALUES (%s,%s,%s,%s)
                ON CONFLICT (project_id,owner_id) DO UPDATE SET
                    clip_ids=EXCLUDED.clip_ids, audio_layers=EXCLUDED.audio_layers,
                    revision=cut_drafts.revision+1, updated_at=now()
                RETURNING {FIELDS}""",
            (project_id, owner, clips, Jsonb(layers)),
        ).fetchone()
        return {**row, "warning": None, "clip_lengths": clip_lengths(conn, owner, project_id, ratio, clips)}
