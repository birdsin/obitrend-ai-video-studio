import os
import unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.auth import current_owner
from app.project_store import connect

@unittest.skipUnless(os.getenv("RUN_STUDIO_INTEGRATION") == "true", "Requires isolated test database")
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        if not os.environ.get("DATABASE_URL", "").endswith("/studio_test"):
            self.fail("Integration tests require dedicated studio_test database")
        self.owner = uuid4()
        self.other = uuid4()
        self.client = TestClient(app)
        app.dependency_overrides[current_owner] = lambda: self.owner

    def tearDown(self):
        app.dependency_overrides.clear()
        if os.environ.get("DATABASE_URL", "").endswith("/studio_test"):
            with connect() as conn:
                conn.execute("DELETE FROM studio_generation_debits WHERE job_id IN (SELECT id FROM generation_jobs WHERE owner_id=%s)", (self.owner,))
                conn.execute("DELETE FROM studio_generation_grants WHERE payment_id IN (SELECT id FROM studio_payment_records WHERE owner_id=%s)", (self.owner,))
                conn.execute("DELETE FROM studio_payment_records WHERE owner_id=%s", (self.owner,))
                conn.execute("DELETE FROM projects WHERE owner_id=%s", (self.owner,))

    def test_project_ownership_and_queue_gate(self):
        response = self.client.post("/api/projects", json={"title":"Integration film","target_duration_seconds":12,"aspect_ratio":"16:9"})
        self.assertEqual(response.status_code, 200, response.text)
        project = response.json()["id"]
        url = "/api/projects/" + project
        self.assertEqual(self.client.get(url).status_code, 200)
        app.dependency_overrides[current_owner] = lambda: self.other
        self.assertEqual(self.client.get(url).status_code, 404)
        app.dependency_overrides[current_owner] = lambda: self.owner
        with patch.dict(os.environ, {"GENERATION_QUEUE_ENABLED":"false"}):
            self.assertEqual(self.client.post(url+"/jobs").status_code, 503)
        with patch.dict(os.environ, {"GENERATION_QUEUE_ENABLED":"true"}):
            self.assertEqual(self.client.post(url+"/jobs").status_code, 409)

    def test_missing_token_rejected(self):
        app.dependency_overrides.clear()
        with patch.dict(os.environ, {"AUTH_ISSUER":"https://example.invalid","AUTH_AUDIENCE":"studio","AUTH_JWKS_URL":"https://example.invalid/jwks"}):
            self.assertEqual(self.client.get("/api/projects").status_code, 401)

    def test_media_screenplay_job_and_playback(self):
        import tempfile
        import base64
        from pathlib import Path
        project = self.client.post("/api/projects", json={"title":"Test movie","target_duration_seconds":5}).json()["id"]
        url = "/api/projects/" + project
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aS1sAAAAASUVORK5CYII=")
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"PRIVATE_MEDIA_ROOT":root,"PRIVATE_RENDER_ROOT":root,"GENERATION_QUEUE_ENABLED":"true","PLAYBACK_SIGNING_SECRET":"test-only-"*4}):
            self.assertEqual(self.client.post(url+"/media", content=b"invalid").status_code, 415)
            uploaded = self.client.post(url+"/media", content=png)
            self.assertEqual(uploaded.status_code, 200, uploaded.text)
            media = url+"/media/"+uploaded.json()["id"]
            self.assertEqual(self.client.get(media).content, png)
            app.dependency_overrides[current_owner] = lambda: self.other
            self.assertEqual(self.client.get(media).status_code, 404)
            app.dependency_overrides[current_owner] = lambda: self.owner
            payload = {"expected_revision":0,"screenplay":{"project_id":project,"title":"Test movie","target_duration_seconds":5,"scenes":[{"title":"Opening","shots":[{"duration_seconds":5,"action":"A quiet street"}]}]}}
            self.assertEqual(self.client.put(url+"/screenplay",json=payload).status_code,200)
            self.assertEqual(self.client.put(url+"/screenplay",json=payload).status_code,409)
            self.assertEqual(self.client.get(url+"/screenplay").json()["revision"],1)
            job = self.client.post(url+"/jobs")
            self.assertEqual(job.status_code,202,job.text)
            job_id = job.json()["id"]
            jurl = url+"/jobs/"+job_id
            self.assertEqual(self.client.post(url+"/jobs").status_code,409)
            self.assertEqual(self.client.post(jurl+"/cancel").json()["status"],"cancelled")
            self.assertEqual(self.client.post(jurl+"/playback").status_code,404)
            job_id = self.client.post(url+"/jobs").json()["id"]
            jurl = url+"/jobs/"+job_id
            # Synthetic completed artifact: tests delivery authorization, not video encoding.
            with connect() as conn:
                conn.execute("UPDATE generation_jobs SET status='succeeded', attempts=1, completed_shots=total_shots WHERE id=%s",(job_id,))
            movie = Path(root)/job_id/"1"/"final.mp4"
            movie.parent.mkdir(parents=True)
            movie.write_bytes(b"synthetic movie fixture")
            ticket = self.client.post(jurl+"/playback").json()
            self.assertEqual(self.client.get(jurl+"/stream",params=ticket).content,movie.read_bytes())
            self.assertEqual(self.client.get(jurl+"/download").content,movie.read_bytes())
            self.assertEqual(self.client.get(jurl+"/stream",params={**ticket,"signature":"invalid"}).status_code,403)
            app.dependency_overrides[current_owner] = lambda: self.other
            self.assertEqual(self.client.get(jurl+"/download").status_code,404)
            self.assertEqual(self.client.post(jurl+"/playback").status_code,404)

    def test_wallet_reservation_and_recovery(self):
        from app.payment_verification import verify_pending_payment
        payment = uuid4()
        with connect() as conn:
            conn.execute("""INSERT INTO studio_payment_records
                (id,owner_id,provider,provider_reference,amount_kobo,approved_seconds,status,verified_at)
                VALUES (%s,%s,'paystack',%s,10000,10,'verified',now())""",(payment,self.owner,str(payment)))
        with patch.dict(os.environ, {"STUDIO_PAYMENT_VERIFICATION_ENABLED":"true","STUDIO_PAYSTACK_SECRET_KEY":"test-only","STUDIO_ENFORCE_GENERATION_CREDITS":"true","GENERATION_QUEUE_ENABLED":"true"}):
            verify_pending_payment(self.owner,payment)
            verify_pending_payment(self.owner,payment)
            wallet = "/api/payments/wallet"
            self.assertEqual(self.client.get(wallet).json()["available_seconds"],10)
            app.dependency_overrides[current_owner] = lambda: self.other
            self.assertEqual(self.client.get(wallet).json()["available_seconds"],0)
            self.assertEqual(self.client.get("/api/payments/history").json(),[])
            app.dependency_overrides[current_owner] = lambda: self.owner
            project = self.client.post("/api/projects",json={"title":"Wallet test","target_duration_seconds":5}).json()["id"]
            url = "/api/projects/"+project
            payload={"expected_revision":0,"screenplay":{"project_id":project,"title":"Wallet test","target_duration_seconds":5,"scenes":[{"title":"Opening","shots":[{"duration_seconds":5,"action":"Quiet street"}]}]}}
            self.assertEqual(self.client.put(url+"/screenplay",json=payload).status_code,200)
            job=self.client.post(url+"/jobs")
            self.assertEqual(job.status_code,202,job.text)
            self.assertEqual(self.client.get(wallet).json()["reserved_seconds"],5)
            self.assertEqual(self.client.post(url+"/jobs/"+job.json()["id"]+"/cancel").status_code,200)
            self.assertEqual(self.client.get(wallet).json()["available_seconds"],10)
            for _ in range(2):
                job=self.client.post(url+"/jobs")
                self.assertEqual(job.status_code,202,job.text)
                with connect() as conn:
                    conn.execute("UPDATE generation_jobs SET status='succeeded' WHERE id=%s",(job.json()["id"],))
            self.assertEqual(self.client.get(wallet).json()["consumed_seconds"],10)
            self.assertEqual(self.client.post(url+"/jobs").status_code,402)
