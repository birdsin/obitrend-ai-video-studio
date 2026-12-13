import hashlib
import hmac
import json
import unittest
from unittest.mock import patch, MagicMock
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

class WebhookTests(unittest.TestCase):
    def test_webhook(self):
        client = TestClient(app)
        url = "/api/payments/webhook/paystack"
        secret = "test-only-secret"
        body = json.dumps({"event":"charge.success","data":{"reference":"studio-test"}}).encode()
        signature = hmac.new(secret.encode(),body,hashlib.sha512).hexdigest()
        headers = {"x-paystack-signature":signature}
        with patch.dict("os.environ",{"STUDIO_PAYMENT_VERIFICATION_ENABLED":"true","STUDIO_PAYSTACK_SECRET_KEY":secret}), patch("app.routes.payments.connect") as connect, patch("app.routes.payments.verify_pending_payment") as verify:
            owner, payment = uuid4(), uuid4()
            conn = MagicMock()
            connect.return_value.__enter__.return_value = conn
            conn.execute.return_value.fetchone.return_value = {"id":payment,"owner_id":owner}
            self.assertEqual(client.post(url,content=body).status_code,401)
            self.assertEqual(client.post(url,content=body+b" ",headers=headers).status_code,401)
            verify.assert_not_called()
            for _ in range(2):
                self.assertEqual(client.post(url,content=body,headers=headers).status_code,200)
            self.assertEqual(verify.call_count,2)
            verify.assert_called_with(owner,payment)
            conn.execute.return_value.fetchone.return_value = None
            self.assertEqual(client.post(url,content=body,headers=headers).status_code,200)
            self.assertEqual(verify.call_count,2)
            self.assertEqual(client.post(url,content=b"x"*1048577).status_code,413)
        with patch.dict("os.environ",{"STUDIO_PAYMENT_VERIFICATION_ENABLED":"false"}):
            self.assertEqual(client.post(url,content=body,headers=headers).status_code,503)
