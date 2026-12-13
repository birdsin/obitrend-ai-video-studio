import json
import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from app.payment_verification import verify_pending_payment

class PaymentVerificationTests(unittest.TestCase):
    def test_provider_response_validation(self):
        owner, payment_id = uuid4(), uuid4()
        payment = {"id":payment_id,"status":"pending","provider_reference":"studio-test","currency":"NGN","amount_kobo":10000,"approved_seconds":60}
        valid = {"status":"success","reference":"studio-test","currency":"NGN","amount":10000}
        for change in ({"amount":1},{"currency":"USD"},{"reference":"wrong"},{"status":"failed"},{"amount":True},{}):
            with self.subTest(change=change):
                conn = MagicMock()
                conn.execute.return_value.fetchone.return_value = payment
                response = MagicMock()
                response.__enter__.return_value.read.return_value = json.dumps({"status":True,"data":{**valid,**change}}).encode()
                with patch.dict(os.environ,{"STUDIO_PAYMENT_VERIFICATION_ENABLED":"true","STUDIO_PAYSTACK_SECRET_KEY":"test-only"}), patch("app.payment_verification.connect") as connect, patch("app.payment_verification.urlopen",return_value=response):
                    connect.return_value.__enter__.return_value = conn
                    if change:
                        with self.assertRaises(ValueError):
                            verify_pending_payment(owner,payment_id)
                        self.assertEqual(conn.execute.call_count,1)
                    else:
                        verified = {**payment,"status":"verified"}
                        conn.execute.return_value.fetchone.side_effect = [payment,verified]
                        self.assertEqual(verify_pending_payment(owner,payment_id)["status"],"verified")
                        self.assertEqual(conn.execute.call_count,3)

    def test_disabled_verification(self):
        with patch.dict(os.environ,{"STUDIO_PAYMENT_VERIFICATION_ENABLED":"false"}), patch("app.payment_verification.urlopen") as request:
            with self.assertRaises(RuntimeError):
                verify_pending_payment(uuid4(),uuid4())
            request.assert_not_called()
