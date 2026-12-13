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
