from uuid import UUID
from fastapi import APIRouter, Depends
from app.auth import current_owner
from app.project_store import connect

router = APIRouter(prefix="/payments", tags=["studio payments"])

@router.get("/history")
def history(owner: UUID = Depends(current_owner)):
    with connect() as conn:
        return conn.execute("""SELECT id, provider, amount_kobo, currency, status, created_at, verified_at
            FROM studio_payment_records WHERE owner_id=%s
            ORDER BY created_at DESC, id DESC LIMIT 100""", (owner,)).fetchall()

@router.get("/summary")
def summary(owner: UUID = Depends(current_owner)):
    with connect() as conn:
        return conn.execute("""SELECT
            coalesce(sum(amount_kobo) FILTER (WHERE status='verified'),0) AS verified_kobo,
            coalesce(sum(amount_kobo) FILTER (WHERE status='refunded'),0) AS refunded_kobo,
            count(*) FILTER (WHERE status='pending') AS pending_count,
            count(*) FILTER (WHERE status='verified') AS verified_count
            FROM studio_payment_records WHERE owner_id=%s""", (owner,)).fetchone()
