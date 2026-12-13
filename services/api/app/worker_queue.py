from uuid import UUID
from app.project_store import connect

def claim():
    with connect() as conn:
        conn.execute("""UPDATE generation_jobs SET status=CASE WHEN cancel_requested THEN 'cancelled' WHEN attempts < 3 THEN 'queued' ELSE 'failed' END,
            lease_until=NULL, updated_at=now() WHERE status='running' AND lease_until < now()""")
        return conn.execute("""WITH candidate AS (
            SELECT id FROM generation_jobs WHERE status='queued' AND NOT cancel_requested
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1)
            UPDATE generation_jobs j SET status='running', attempts=attempts+1, completed_shots=0,
            lease_until=now()+interval '5 minutes', updated_at=now()
            FROM candidate WHERE j.id=candidate.id RETURNING j.*""").fetchone()

def heartbeat(job_id: UUID, attempt: int):
    with connect() as conn:
        row=conn.execute("""UPDATE generation_jobs SET lease_until=now()+interval '5 minutes', updated_at=now()
            WHERE id=%s AND attempts=%s AND status='running' AND lease_until>now()
            RETURNING cancel_requested""",(job_id,attempt)).fetchone()
        return row is not None and not row["cancel_requested"]

def finish_failed(job_id: UUID, attempt: int):
    with connect() as conn:
        conn.execute("""UPDATE generation_jobs SET status=CASE WHEN cancel_requested THEN 'cancelled' ELSE 'failed' END,
            lease_until=NULL, updated_at=now() WHERE id=%s AND attempts=%s AND status='running'""",(job_id,attempt))
