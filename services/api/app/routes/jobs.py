import os
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException
from app.auth import current_owner
from app.project_store import connect

router = APIRouter(prefix="/projects", tags=["generation jobs"])

@router.post("/{project_id}/jobs", status_code=202)
def enqueue(project_id: UUID, owner: UUID = Depends(current_owner)):
    if os.getenv("GENERATION_QUEUE_ENABLED") != "true":
        raise HTTPException(503, "Generation workers are not configured")
    with connect() as conn:
        # Serialize admission across API replicas; released at transaction end.
        conn.execute("SELECT pg_advisory_xact_lock(72841062)")
        project = conn.execute("SELECT id FROM projects WHERE id=%s AND owner_id=%s FOR UPDATE", (project_id, owner)).fetchone()
        if not project:
            raise HTTPException(404, "Project not found")
        script = conn.execute("SELECT document, revision FROM screenplays WHERE project_id=%s AND owner_id=%s", (project_id, owner)).fetchone()
        if not script:
            raise HTTPException(409, "Save a screenplay first")
        count = sum(len(scene["shots"]) for scene in script["document"]["scenes"])
        if conn.execute("SELECT id FROM generation_jobs WHERE project_id=%s AND status IN ('queued','running')", (project_id,)).fetchone():
            raise HTTPException(409, "A generation job is already active")
        try:
            global_limit = int(os.getenv("MAX_ACTIVE_GENERATION_JOBS", "20"))
            owner_limit = int(os.getenv("MAX_OWNER_GENERATION_JOBS", "2"))
            if not 1 <= owner_limit <= global_limit <= 1000:
                raise ValueError("Invalid queue limits")
        except ValueError:
            raise HTTPException(503, "Generation capacity is not configured correctly")
        active = conn.execute("""SELECT count(*) AS total,
            count(*) FILTER (WHERE owner_id=%s) AS owned
            FROM generation_jobs WHERE status IN ('queued','running')""", (owner,)).fetchone()
        if active["total"] >= global_limit or active["owned"] >= owner_limit:
            raise HTTPException(429, "Generation queue capacity reached", headers={"Retry-After": "60"})
        row = conn.execute("""INSERT INTO generation_jobs
            (id, project_id, owner_id, screenplay_revision, snapshot, total_shots)
            SELECT %s, project_id, owner_id, revision, document, %s FROM screenplays
            WHERE project_id=%s AND owner_id=%s
            ON CONFLICT DO NOTHING RETURNING id, status, total_shots""",
            (uuid4(), count, project_id, owner)).fetchone()
        if not row:
            raise HTTPException(409, "A generation job is already active")
        if os.getenv("STUDIO_ENFORCE_GENERATION_CREDITS") == "true":
            required = sum(shot["duration_seconds"] for scene in script["document"]["scenes"] for shot in scene["shots"])
            grants = conn.execute("""SELECT g.payment_id,g.remaining_seconds
                FROM studio_generation_grants g JOIN studio_payment_records p ON p.id=g.payment_id
                WHERE p.owner_id=%s AND p.status='verified' AND g.remaining_seconds>0
                ORDER BY g.created_at,g.payment_id FOR UPDATE OF p,g""", (owner,)).fetchall()
            if sum(g["remaining_seconds"] for g in grants) < required:
                raise HTTPException(402, "Insufficient generation seconds")
            for grant in grants:
                if required == 0:
                    break
                debit = min(required, grant["remaining_seconds"])
                conn.execute("UPDATE studio_generation_grants SET remaining_seconds=remaining_seconds-%s WHERE payment_id=%s", (debit,grant["payment_id"]))
                conn.execute("""INSERT INTO studio_generation_debits (job_id,payment_id,reserved_seconds)
                    VALUES (%s,%s,%s)""", (row["id"],grant["payment_id"],debit))
                required -= debit
        return row

@router.get("/{project_id}/jobs/{job_id}")
def status(project_id: UUID, job_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("""SELECT id, status, total_shots, completed_shots, cancel_requested, updated_at
            FROM generation_jobs WHERE id=%s AND project_id=%s AND owner_id=%s""", (job_id, project_id, owner)).fetchone()
    if not row:
        raise HTTPException(404, "Job not found")
    return row

@router.post("/{project_id}/jobs/{job_id}/cancel")
def cancel(project_id: UUID, job_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("""UPDATE generation_jobs SET cancel_requested=true,
            status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END, updated_at=now()
            WHERE id=%s AND project_id=%s AND owner_id=%s AND status IN ('queued','running')
            RETURNING id, status, cancel_requested""", (job_id, project_id, owner)).fetchone()
    if not row:
        raise HTTPException(404, "Active job not found")
    return row


from pathlib import Path
from fastapi.responses import FileResponse

@router.get("/{project_id}/jobs/{job_id}/download")
def download_movie(project_id: UUID, job_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("SELECT attempts FROM generation_jobs WHERE id=%s AND project_id=%s AND owner_id=%s AND status='succeeded'", (job_id, project_id, owner)).fetchone()
    root = os.getenv("PRIVATE_RENDER_ROOT")
    if not row or not root:
        raise HTTPException(404, "Completed movie not found")
    path = Path(root) / str(job_id) / str(row["attempts"]) / "final.mp4"
    if not path.is_file():
        raise HTTPException(404, "Movie file unavailable")
    return FileResponse(path, media_type="video/mp4", filename="obitrend-movie.mp4", headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})

@router.get("/{project_id}/jobs")
def history(project_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        return conn.execute("""SELECT id, status, total_shots, completed_shots, cancel_requested, updated_at
            FROM generation_jobs WHERE project_id=%s AND owner_id=%s
            ORDER BY updated_at DESC, id DESC LIMIT 50""", (project_id, owner)).fetchall()

import hashlib
import hmac
import time
from fastapi import Query

def playback_signature(job_id, project_id, expires):
    secret = os.getenv("PLAYBACK_SIGNING_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, "Playback signing not configured")
    return hmac.new(secret.encode(), f"{project_id}:{job_id}:{expires}".encode(), hashlib.sha256).hexdigest()

@router.post("/{project_id}/jobs/{job_id}/playback")
def playback_ticket(project_id: UUID, job_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("SELECT id FROM generation_jobs WHERE id=%s AND project_id=%s AND owner_id=%s AND status='succeeded'", (job_id, project_id, owner)).fetchone()
    if not row:
        raise HTTPException(404, "Completed movie not found")
    expires = int(time.time()) + 900
    return {"expires": expires, "signature": playback_signature(job_id, project_id, expires)}

@router.get("/{project_id}/jobs/{job_id}/stream")
def stream_movie(project_id: UUID, job_id: UUID, expires: int, signature: str = Query(max_length=64), download: bool = False):
    now = int(time.time())
    if expires < now or expires > now + 900 or not hmac.compare_digest(signature, playback_signature(job_id, project_id, expires)):
        raise HTTPException(403, "Playback ticket invalid or expired")
    with connect() as conn:
        row = conn.execute("SELECT attempts FROM generation_jobs WHERE id=%s AND project_id=%s AND status='succeeded'", (job_id, project_id)).fetchone()
    root = os.getenv("PRIVATE_RENDER_ROOT")
    if not row or not root:
        raise HTTPException(404, "Movie unavailable")
    path = Path(root) / str(job_id) / str(row["attempts"]) / "final.mp4"
    if not path.is_file():
        raise HTTPException(404, "Movie unavailable")
    return FileResponse(path, media_type="video/mp4", filename="obitrend-movie.mp4", content_disposition_type="attachment" if download else "inline", headers={"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff"})


@router.get("/{project_id}/usage")
def project_usage(project_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        if not conn.execute("SELECT id FROM projects WHERE id=%s AND owner_id=%s", (project_id, owner)).fetchone():
            raise HTTPException(404, "Project not found")
        usage = conn.execute("""SELECT count(*) AS submitted_jobs,
            count(*) FILTER (WHERE status='succeeded') AS completed_jobs,
            count(*) FILTER (WHERE status='failed') AS failed_jobs,
            count(*) FILTER (WHERE status='cancelled') AS cancelled_jobs,
            count(*) FILTER (WHERE status IN ('queued','running')) AS active_jobs,
            coalesce(sum(total_shots),0) AS requested_shots,
            coalesce(sum(completed_shots),0) AS recorded_completed_shots,
            (SELECT coalesce(sum(u.elapsed_ms),0) FROM render_usage u JOIN generation_jobs j ON j.id=u.job_id WHERE j.project_id=%s AND j.owner_id=%s) AS render_elapsed_ms,
            (SELECT count(*) FROM render_usage u JOIN generation_jobs j ON j.id=u.job_id WHERE j.project_id=%s AND j.owner_id=%s) AS render_attempts
            FROM generation_jobs WHERE project_id=%s AND owner_id=%s""",
            (project_id, owner, project_id, owner, project_id, owner)).fetchone()

    from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
    rate = os.getenv("RENDER_HOURLY_COST_NGN", "")
    usage["estimated_compute_cost_ngn"] = None
    if rate:
        try:
            hourly = Decimal(rate)
            if not hourly.is_finite() or not 0 <= hourly <= 100000000:
                raise ValueError("Invalid rate")
            usage["estimated_compute_cost_ngn"] = str((Decimal(usage["render_elapsed_ms"]) * hourly / Decimal(3600000)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        except (InvalidOperation, ValueError):
            raise HTTPException(503, "Rendering cost configuration invalid")
    return usage
