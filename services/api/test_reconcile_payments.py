import unittest
from unittest.mock import patch
from app.reconcile_payments import reconcile

class ReconciliationTests(unittest.TestCase):
    @patch.dict("os.environ", {"STUDIO_PAYMENT_VERIFICATION_ENABLED":"true"})
    @patch("app.reconcile_payments.connect")
    @patch("app.reconcile_payments.verify_pending_payment")
    def test_mixed_results(self, verify, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = [
            {"id":i,"owner_id":i+10} for i in range(3)]
        verify.side_effect = [{"status":"verified"}, ValueError("unconfirmed"), OSError("outage")]
        self.assertEqual(reconcile(3), {"checked":3,"verified":1,"unconfirmed":1,"errors":1})
        self.assertEqual(verify.call_count,3)
        self.assertEqual(conn.execute.call_args.args[1],(3,))

    @patch.dict("os.environ", {"STUDIO_PAYMENT_VERIFICATION_ENABLED":"true"})
    @patch("app.reconcile_payments.connect")
    def test_invalid_limits(self, connect):
        for limit in (0,101):
            with self.assertRaises(ValueError):
                reconcile(limit)
        connect.assert_not_called()

    @patch.dict("os.environ", {"STUDIO_PAYMENT_VERIFICATION_ENABLED":"false"})
    @patch("app.reconcile_payments.connect")
    def test_disabled(self, connect):
        with self.assertRaises(RuntimeError):
            reconcile()
        connect.assert_not_called()
