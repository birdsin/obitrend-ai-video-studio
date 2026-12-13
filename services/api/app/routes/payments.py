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

@router.get("/wallet")
def wallet(owner: UUID = Depends(current_owner)):
    with connect() as conn:
        return conn.execute("""SELECT
            coalesce(sum(g.granted_seconds),0) AS granted_seconds,
            coalesce(sum(g.remaining_seconds),0) AS available_seconds,
            coalesce(sum(coalesce(d.reserved,0)),0) AS reserved_seconds,
            coalesce(sum(coalesce(d.consumed,0)),0) AS consumed_seconds
            FROM studio_generation_grants g
            JOIN studio_payment_records p ON p.id=g.payment_id
            LEFT JOIN LATERAL (
                SELECT sum(b.reserved_seconds-b.released_seconds) FILTER (WHERE j.status IN ('queued','running')) AS reserved,
                       sum(b.reserved_seconds-b.released_seconds) FILTER (WHERE j.status='succeeded') AS consumed
                FROM studio_generation_debits b JOIN generation_jobs j ON j.id=b.job_id
                WHERE b.payment_id=g.payment_id
            ) d ON true
            WHERE p.owner_id=%s AND p.status='verified'""", (owner,)).fetchone()

import os
from fastapi import HTTPException
from pydantic import BaseModel, Field
from app.payment_initialization import initialize_payment
from app.payment_verification import verify_pending_payment

class CheckoutRequest(BaseModel):
    email: str = Field(min_length=3,max_length=254)

@router.post("/checkout")
def checkout(body: CheckoutRequest, owner: UUID = Depends(current_owner)):
    if os.getenv("STUDIO_PAYMENT_INITIALIZATION_ENABLED") != "true":
        raise HTTPException(503,"Checkout unavailable")
    try:
        return initialize_payment(owner,body.email)
    except ValueError:
        raise HTTPException(400,"Checkout request invalid")
    except Exception:
        raise HTTPException(502,"Checkout could not be confirmed")

@router.post("/{payment_id}/verify")
def verify(payment_id: UUID, owner: UUID = Depends(current_owner)):
    if os.getenv("STUDIO_PAYMENT_VERIFICATION_ENABLED") != "true":
        raise HTTPException(503,"Verification unavailable")
    try:
        payment=verify_pending_payment(owner,payment_id)
        return {"id":payment["id"],"status":payment["status"]}
    except ValueError:
        raise HTTPException(409,"Payment not confirmed")
    except Exception:
        raise HTTPException(502,"Verification temporarily unavailable")


import hashlib
import hmac
import json
from fastapi import Request
from starlette.concurrency import run_in_threadpool

@router.post("/webhook/paystack")
async def paystack_webhook(request: Request):
    if os.getenv("STUDIO_PAYMENT_VERIFICATION_ENABLED") != "true":
        raise HTTPException(503,"Verification unavailable")
    secret = os.getenv("STUDIO_PAYSTACK_SECRET_KEY")
    if not secret:
        raise HTTPException(503,"Verification unavailable")
    body = bytearray()
    async for chunk in request.stream():
        if len(body)+len(chunk)>1048576:
            raise HTTPException(413,"Payload too large")
        body.extend(chunk)
    expected = hmac.new(secret.encode(),body,hashlib.sha512).hexdigest()
    signature = request.headers.get("x-paystack-signature","")
    if not hmac.compare_digest(expected.encode(),signature.encode()):
        raise HTTPException(401,"Invalid signature")
    try:
        event = json.loads(body)
        if not isinstance(event,dict):
            raise ValueError()
        if event.get("event") != "charge.success":
            return {"received":True}
        reference = event["data"]["reference"]
        if not isinstance(reference,str) or not 1<=len(reference)<=200:
            raise ValueError()
    except (ValueError,KeyError,TypeError):
        raise HTTPException(400,"Invalid event")
    def confirm():
        with connect() as conn:
            payment = conn.execute("""SELECT id,owner_id FROM studio_payment_records
                WHERE provider='paystack' AND provider_reference=%s""",(reference,)).fetchone()
        if payment:
            verify_pending_payment(payment["owner_id"],payment["id"])
    try:
        await run_in_threadpool(confirm)
    except Exception:
        raise HTTPException(503,"Confirmation temporarily unavailable")
    return {"received":True}
