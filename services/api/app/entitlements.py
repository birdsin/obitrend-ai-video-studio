"""Allocate a server-approved entitlement once per verified payment."""
from app.project_store import connect

def grant_verified_payment(owner_id, payment_id, approved_seconds):
    if type(approved_seconds) is not int or not 1 <= approved_seconds <= 10000000:
        raise ValueError("Invalid server-approved entitlement")
    with connect() as conn:
        payment = conn.execute("""SELECT id FROM studio_payment_records
            WHERE id=%s AND owner_id=%s AND status='verified' FOR UPDATE""",
            (payment_id, owner_id)).fetchone()
        if not payment:
            raise ValueError("Verified payment required")
        conn.execute("""INSERT INTO studio_generation_grants
            (payment_id, granted_seconds, remaining_seconds) VALUES (%s,%s,%s)
            ON CONFLICT (payment_id) DO NOTHING""",
            (payment_id, approved_seconds, approved_seconds))
        return conn.execute("""SELECT payment_id, granted_seconds, remaining_seconds
            FROM studio_generation_grants WHERE payment_id=%s""", (payment_id,)).fetchone()
