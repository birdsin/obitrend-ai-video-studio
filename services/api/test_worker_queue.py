import unittest
from unittest.mock import patch, MagicMock
from app import worker_queue

class QueueRecoveryTests(unittest.TestCase):
    @patch("app.worker_queue.connect")
    def test_claim_recovery_policy(self, connect):
        conn = connect.return_value.__enter__.return_value
        worker_queue.claim()
        recovery, claim = conn.execute.call_args_list
        self.assertIn("WHEN attempts < 3 THEN 'queued'", recovery.args[0])
        self.assertIn("WHEN cancel_requested THEN 'cancelled'", recovery.args[0])
        self.assertIn("lease_until < now()", recovery.args[0])
        self.assertIn("FOR UPDATE SKIP LOCKED", claim.args[0])
        self.assertIn("completed_shots=0", claim.args[0])

    @patch("app.worker_queue.connect")
    def test_lost_lease(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value = None
        self.assertFalse(worker_queue.heartbeat("job", 1))

    @patch("app.worker_queue.connect")
    def test_cancelled_lease(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value = {"cancel_requested": True}
        self.assertFalse(worker_queue.heartbeat("job", 1))

    @patch("app.worker_queue.connect")
    def test_active_lease(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchone.return_value = {"cancel_requested": False}
        self.assertTrue(worker_queue.heartbeat("job", 1))
