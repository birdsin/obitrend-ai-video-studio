import os
import json
from uuid import uuid4
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from app.project_store import connect

def initialize_payment(owner_id, email):
    if os.getenv("STUDIO_PAYMENT_INITIALIZATION_ENABLED") != "true":
        raise RuntimeError("Payment initialization disabled")
    amount = int(os.environ["STUDIO_CHECKOUT_AMOUNT_KOBO"])
    seconds = int(os.environ["STUDIO_CHECKOUT_GENERATION_SECONDS"])
    if not 1 <= seconds <= 10000000:
        raise ValueError("Invalid server entitlement")
    if not 100 <= amount <= 100000000:
        raise ValueError("Invalid server price")
    if not isinstance(email, str) or len(email)>254 or email.count("@")!=1:
        raise ValueError("Valid email required")
    secret = os.environ["STUDIO_PAYSTACK_SECRET_KEY"]
    payment_id = uuid4()
    reference = "studio-" + payment_id.hex
    with connect() as conn:
        conn.execute("""INSERT INTO studio_payment_records
            (id,owner_id,provider,provider_reference,amount_kobo,approved_seconds)
            VALUES (%s,%s,'paystack',%s,%s,%s)""", (payment_id,owner_id,reference,amount,seconds))
    payload = json.dumps({"email":email,"amount":amount,"currency":"NGN","reference":reference}).encode()
    req = Request("https://api.paystack.co/transaction/initialize", data=payload,
        headers={"Authorization":"Bearer "+secret,"Content-Type":"application/json"}, method="POST")
    with urlopen(req,timeout=15) as response:
        result = json.loads(response.read(1048577))
    data = result.get("data") or {}
    url = data.get("authorization_url","")
    parsed = urlparse(url)
    if result.get("status") is not True or data.get("reference") != reference or parsed.scheme != "https" or parsed.netloc != "checkout.paystack.com":
        raise RuntimeError("Checkout initialization not confirmed")
    return {"payment_id":str(payment_id),"authorization_url":url,"amount_kobo":amount}
