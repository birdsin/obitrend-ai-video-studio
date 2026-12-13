import os
import json
from urllib.request import Request, urlopen
from urllib.parse import quote
from app.project_store import connect

def allocate(conn, payment):
    seconds = payment["approved_seconds"]
    if not seconds or seconds < 1:
        raise ValueError("Missing approved checkout entitlement")
    conn.execute("""INSERT INTO studio_generation_grants
        (payment_id, granted_seconds, remaining_seconds) VALUES (%s,%s,%s)
        ON CONFLICT (payment_id) DO NOTHING""", (payment["id"], seconds, seconds))
    return payment

def verify_pending_payment(owner_id, payment_id):
    if os.getenv("STUDIO_PAYMENT_VERIFICATION_ENABLED") != "true":
        raise RuntimeError("Payment verification disabled")
    secret = os.environ["STUDIO_PAYSTACK_SECRET_KEY"]
    with connect() as conn:
        payment = conn.execute("""SELECT * FROM studio_payment_records
            WHERE id=%s AND owner_id=%s AND provider='paystack'""",
            (payment_id, owner_id)).fetchone()
    if not payment:
        raise ValueError("Payment not found")
    if payment["status"] == "verified":
        with connect() as conn:
            locked = conn.execute("SELECT * FROM studio_payment_records WHERE id=%s AND owner_id=%s AND status='verified' FOR UPDATE", (payment_id, owner_id)).fetchone()
            if not locked:
                raise ValueError("Payment state changed")
            return allocate(conn, locked)
    if payment["status"] != "pending":
        raise ValueError("Payment is not pending")
    reference = payment["provider_reference"]
    req = Request("https://api.paystack.co/transaction/verify/" + quote(reference, safe=""),
                  headers={"Authorization": "Bearer " + secret, "Accept": "application/json"})
    with urlopen(req, timeout=15) as response:
        result = json.loads(response.read(1048577))
    data = result.get("data") or {}
    if (result.get("status") is not True or data.get("status") != "success"
        or data.get("reference") != reference or data.get("currency") != payment["currency"]
        or type(data.get("amount")) is not int or data["amount"] != payment["amount_kobo"]):
        raise ValueError("Payment verification mismatch")
    with connect() as conn:
        row = conn.execute("""UPDATE studio_payment_records SET status='verified', verified_at=now()
            WHERE id=%s AND owner_id=%s AND status='pending'
            RETURNING *""", (payment_id, owner_id)).fetchone()
        if row:
            return allocate(conn, row)
        row = conn.execute("""SELECT * FROM studio_payment_records
            WHERE id=%s AND owner_id=%s AND status='verified'""", (payment_id, owner_id)).fetchone()
        if not row:
            raise ValueError("Payment state changed")
        return allocate(conn, row)
