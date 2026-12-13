"""Operator-only reconciliation; run python -m app.reconcile_payments."""
import argparse
import os
from app.project_store import connect
from app.payment_verification import verify_pending_payment

def reconcile(limit=50):
    if os.getenv("STUDIO_PAYMENT_VERIFICATION_ENABLED") != "true":
        raise RuntimeError("Payment verification disabled")
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100")
    with connect() as conn:
        rows = conn.execute("""SELECT id,owner_id FROM studio_payment_records
            WHERE provider='paystack' AND status='pending'
            AND created_at < now()-interval '5 minutes'
            ORDER BY created_at DESC,id LIMIT %s""",(limit,)).fetchall()
    counts = {"checked":0,"verified":0,"unconfirmed":0,"errors":0}
    for row in rows:
        counts["checked"] += 1
        try:
            result = verify_pending_payment(row["owner_id"],row["id"])
            if result["status"] == "verified":
                counts["verified"] += 1
            else:
                counts["unconfirmed"] += 1
        except ValueError:
            counts["unconfirmed"] += 1
        except Exception:
            counts["errors"] += 1
    return counts

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=50)
    args = parser.parse_args()
    result = reconcile(args.limit)
    print(result)
    raise SystemExit(1 if result["errors"] else 0)
