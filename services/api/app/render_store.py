"""Owner-scoped render jobs and an atomic, single-claim PostgreSQL queue."""
from uuid import UUID, uuid4

from app.project_store import connect

MODEL_ID = "wan2.2-ti2v-5b"
JOB_FIELDS = """id, project_id, model_id, duration_seconds, aspect_ratio,
                status, error, created_at, started_at, finished_at, has_source_audio"""


class RenderError(Exception):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code


def heartbeat(worker_id: UUID):
    with connect() as conn:
        conn.execute("DELETE FROM render_workers WHERE last_seen < now() - interval '1 day'")
        conn.execute(
            """INSERT INTO render_workers (id, model_id) VALUES (%s,%s)
               ON CONFLICT (id) DO UPDATE SET last_seen=now()""",
            (worker_id, MODEL_ID),
        )


def ready(conn):
    return bool(conn.execute(
        """SELECT 1 FROM render_workers WHERE model_id=%s
           AND last_seen > now() - interval '2 minutes' LIMIT 1""",
        (MODEL_ID,),
    ).fetchone())


def expire_abandoned(conn):
    # No automatic retries: model execution consumes real GPU time.
    conn.execute(
        """UPDATE render_jobs SET status='failed', finished_at=now(),
           error='The render did not finish. Start a new render to retry.'
           WHERE (status='running' AND started_at < now() - interval '60 minutes')
              OR (status='queued' AND created_at < now() - interval '24 hours')"""
    )


def enqueue(owner_id: UUID, payload, request_id: UUID, enabled: bool):
    with connect() as conn:
        # Global short-lived intake lock covers the shared capacity check.
        conn.execute("SELECT pg_advisory_xact_lock(7362460151)")
        # Serialize per-owner intake, including across their different projects.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (str(owner_id),))
        row = conn.execute(
            f"""SELECT {JOB_FIELDS}, prompt, image_asset_id FROM render_jobs
                WHERE owner_id=%s AND request_id=%s""",
            (owner_id, request_id),
        ).fetchone()
        if row:
            if (row["project_id"], row["prompt"], row["aspect_ratio"], row["image_asset_id"]) != (
                payload.project_id, payload.prompt, payload.aspect_ratio, payload.image_asset_id
            ):
                raise RenderError(409, "This request ID already belongs to a different render")
            return {k: v for k, v in row.items() if k not in {"prompt", "image_asset_id"}}
        project = conn.execute(
            "SELECT aspect_ratio FROM projects WHERE id=%s AND owner_id=%s",
            (payload.project_id, owner_id),
        ).fetchone()
        if not project:
            raise RenderError(404, "Project not found")
        if project["aspect_ratio"] != payload.aspect_ratio:
            raise RenderError(422, "Render format must match the project")
        if payload.image_asset_id and not conn.execute(
            "SELECT id FROM media_assets WHERE id=%s AND project_id=%s AND owner_id=%s",
            (payload.image_asset_id, payload.project_id, owner_id),
        ).fetchone():
            raise RenderError(422, "Image is not in this project")
        if not enabled or not ready(conn):
            raise RenderError(503, "No self-hosted render worker is online. No render was queued.")
        expire_abandoned(conn)
        total = conn.execute(
            "SELECT count(*) AS n FROM render_jobs WHERE status IN ('queued','running')"
        ).fetchone()["n"]
        if total >= 12:
            raise RenderError(429, "The render queue is full. Try again after a clip finishes")
        daily = conn.execute(
            """SELECT count(*) AS n FROM render_jobs
               WHERE owner_id=%s AND model_id=%s AND created_at > now() - interval '24 hours'""",
            (owner_id, MODEL_ID),
        ).fetchone()["n"]
        if daily >= 30:
            raise RenderError(429, "Daily render limit reached")
        active = conn.execute(
            "SELECT count(*) AS n FROM render_jobs WHERE owner_id=%s AND status IN ('queued','running')",
            (owner_id,),
        ).fetchone()["n"]
        if active >= 3:
            raise RenderError(429, "Wait for an active render to finish before starting another")
        return conn.execute(
            f"""INSERT INTO render_jobs
                (id, project_id, owner_id, model_id, prompt, image_asset_id, aspect_ratio, duration_seconds, request_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING {JOB_FIELDS}""",
            (uuid4(), payload.project_id, owner_id, MODEL_ID, payload.prompt,
             payload.image_asset_id, payload.aspect_ratio, payload.duration_seconds, request_id),
        ).fetchone()


def claim(worker_id: UUID):
    with connect() as conn:
        expire_abandoned(conn)
        return conn.execute(
            """WITH picked AS (
                SELECT id FROM render_jobs WHERE status='queued' AND model_id=%s
                ORDER BY created_at,id LIMIT 1 FOR UPDATE SKIP LOCKED
               )
               UPDATE render_jobs j SET status='running', worker_id=%s, started_at=now()
               FROM picked WHERE j.id=picked.id RETURNING j.*""",
            (MODEL_ID, worker_id),
        ).fetchone()


def finish(worker_id: UUID, job_id: UUID, error: str | None = None):
    with connect() as conn:
        return conn.execute(
            """UPDATE render_jobs SET status=%s, error=%s, finished_at=now()
               WHERE id=%s AND worker_id=%s AND status='running'""",
            ("failed" if error else "completed", error, job_id, worker_id),
        ).rowcount == 1


def get_job(owner_id: UUID, job_id: UUID):
    with connect() as conn:
        expire_abandoned(conn)
        return conn.execute(
            f"SELECT {JOB_FIELDS} FROM render_jobs WHERE id=%s AND owner_id=%s",
            (job_id, owner_id),
        ).fetchone()


def list_jobs(owner_id: UUID, project_id: UUID):
    with connect() as conn:
        expire_abandoned(conn)
        return conn.execute(
            f"""SELECT {JOB_FIELDS} FROM render_jobs WHERE project_id=%s AND owner_id=%s
                ORDER BY created_at DESC,id LIMIT 120""",
            (project_id, owner_id),
        ).fetchall()
