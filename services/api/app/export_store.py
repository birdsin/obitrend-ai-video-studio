"""CPU-only final-cut queue. No model or external service is contacted."""
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from app.clip_timing import MAX_CUT_SECONDS, completed_clips
from app.project_store import connect
from app.render_store import RenderError

FIELDS = """id, project_id, status, error, aspect_ratio, soundtrack_id,
            audio_start_ms, audio_volume_percent, audio_layers,
            duration_seconds, jsonb_array_length(source_audio_segments) > 0 AS has_source_audio, created_at"""


def expire(conn):
    conn.execute("""UPDATE video_exports SET status='failed', finished_at=now(),
          error='The export timed out. You can queue a new export.'
          WHERE (status='running' AND started_at < now() - interval '20 minutes')
             OR (status='queued' AND created_at < now() - interval '24 hours')""")


def validate_media(conn, owner, project_id, aspect_ratio, clips, layers, soundtrack_id=None):
    available = completed_clips(conn, owner, project_id, aspect_ratio, clips)
    if len(available) != len(set(clips)):
        raise RenderError(422, "Choose only completed clips from this project")
    duration, segments = 0, []
    for id_ in clips:
        row = available[str(id_)]
        length = row["duration_seconds"]
        if row["has_source_audio"]:
            segments.append({"clip_id": str(id_), "start_seconds": duration, "duration_seconds": length})
        duration += length
    if duration > MAX_CUT_SECONDS:
        raise RenderError(422, f"A cut can be at most {MAX_CUT_SECONDS} seconds")
    if len(layers) > 4 or any(not 0 <= layer["start_ms"] < duration * 1000 for layer in layers):
        raise RenderError(422, "Use up to four audio layers and start each before the cut ends")
    track_ids = {UUID(layer["soundtrack_id"]) for layer in layers}
    if soundtrack_id:
        track_ids.add(soundtrack_id)
    if track_ids:
        owned = conn.execute(
            "SELECT id FROM soundtracks WHERE id=ANY(%s) AND project_id=%s AND owner_id=%s",
            (list(track_ids), project_id, owner),
        ).fetchall()
        if {track["id"] for track in owned} != track_ids:
            raise RenderError(422, "Choose audio from this project")
    return duration, segments


def enqueue(owner: UUID, project_id: UUID, clips: list[UUID], soundtrack_id: UUID | None = None,
            start_ms: int = 0, volume_percent: int = 100, audio_layers: list[dict] | None = None):
    layers = audio_layers or []
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(7362460152)")
        project = conn.execute(
            "SELECT aspect_ratio FROM projects WHERE id=%s AND owner_id=%s", (project_id, owner),
        ).fetchone()
        if not project:
            raise RenderError(404, "Project not found")
        if not soundtrack_id and (start_ms != 0 or volume_percent != 100):
            raise RenderError(422, "Select a soundtrack before setting its timing or volume")
        if layers and soundtrack_id:
            raise RenderError(422, "Use a single soundtrack or audio layers, not both")
        duration, segments = validate_media(conn, owner, project_id, project["aspect_ratio"], clips, layers, soundtrack_id)
        if not 0 <= start_ms < duration * 1000 or not 0 <= volume_percent <= 100:
            raise RenderError(422, "Start the soundtrack before the cut ends and use 0–100% volume")
        expire(conn)
        existing = conn.execute(
            f"""SELECT {FIELDS} FROM video_exports
                WHERE owner_id=%s AND project_id=%s AND clip_ids=%s AND status IN ('queued','running')
                  AND soundtrack_id IS NOT DISTINCT FROM %s::uuid
                  AND audio_start_ms=%s AND audio_volume_percent=%s AND audio_layers=%s
                  AND source_audio_segments=%s
                ORDER BY created_at DESC LIMIT 1""",
            (owner, project_id, clips, soundtrack_id, start_ms, volume_percent, Jsonb(layers), Jsonb(segments)),
        ).fetchone()
        if existing:
            return existing
        pending = conn.execute(
            "SELECT count(*) AS n FROM video_exports WHERE status IN ('queued','running')",
        ).fetchone()["n"]
        if pending >= 12:
            raise RenderError(429, "The export queue is full")
        count = conn.execute(
            """SELECT count(*) AS n FROM video_exports
               WHERE owner_id=%s AND created_at > now() - interval '24 hours'""",
            (owner,),
        ).fetchone()["n"]
        if count >= 20:
            raise RenderError(429, "Daily export limit reached")
        return conn.execute(
            f"""INSERT INTO video_exports
                (id,project_id,owner_id,clip_ids,aspect_ratio,soundtrack_id,audio_start_ms,audio_volume_percent,audio_layers,duration_seconds,source_audio_segments)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING {FIELDS}""",
            (uuid4(),project_id,owner,clips,project["aspect_ratio"],soundtrack_id,start_ms,volume_percent,Jsonb(layers),duration,Jsonb(segments)),
        ).fetchone()


def list_exports(owner: UUID, project_id: UUID):
    with connect() as conn:
        expire(conn)
        return conn.execute(
            f"""SELECT {FIELDS} FROM video_exports WHERE owner_id=%s AND project_id=%s
                ORDER BY created_at DESC,id LIMIT 20""", (owner, project_id),
        ).fetchall()


def get(owner: UUID, export_id: UUID):
    with connect() as conn:
        expire(conn)
        return conn.execute(
            f"SELECT {FIELDS} FROM video_exports WHERE id=%s AND owner_id=%s", (export_id, owner),
        ).fetchone()


def claim(worker_id: UUID):
    with connect() as conn:
        expire(conn)
        return conn.execute(
            """WITH next AS (
               SELECT id FROM video_exports WHERE status='queued' ORDER BY created_at,id
               LIMIT 1 FOR UPDATE SKIP LOCKED
               )
               UPDATE video_exports e SET status='running', started_at=now(), worker_id=%s
               FROM next WHERE e.id=next.id RETURNING e.*""",
            (worker_id,),
        ).fetchone()


def finish(worker_id: UUID, export_id: UUID, error: str | None = None):
    with connect() as conn:
        return conn.execute(
            """UPDATE video_exports SET status=%s, error=%s, finished_at=now()
               WHERE id=%s AND worker_id=%s AND status='running'""",
            ("failed" if error else "completed", error, export_id, worker_id),
        ).rowcount == 1
