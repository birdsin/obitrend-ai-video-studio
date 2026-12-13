"""Read the real lengths of completed clips owned by one project."""

from uuid import UUID

MAX_CUT_SECONDS = 300
MAX_CUT_CLIPS = 60


def clip_lengths(conn, owner, project, ratio, ids):
    unique = list({UUID(str(id_)) for id_ in ids})
    if not unique:
        return {}
    rows = conn.execute(
        """SELECT id, duration_seconds FROM render_jobs
           WHERE id=ANY(%s) AND project_id=%s AND owner_id=%s
           AND status='completed' AND aspect_ratio=%s""",
        (unique, project, owner, ratio),
    ).fetchall()
    return {str(row["id"]): row["duration_seconds"] for row in rows}
