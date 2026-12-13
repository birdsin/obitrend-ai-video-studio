import unittest
from uuid import uuid4
from pydantic import ValidationError
from app.scene_plan import Screenplay

class ScreenplayTests(unittest.TestCase):
    def document(self):
        return dict(project_id=uuid4(), title="Test film", target_duration_seconds=15, aspect_ratio="16:9", scenes=[dict(title="Opening", shots=[dict(duration_seconds=12, action="Arrival"), dict(duration_seconds=3, action="Reaction")])])

    def test_exact_runtime(self):
        self.assertEqual(Screenplay.model_validate(self.document()).target_duration_seconds, 15)

    def test_runtime_mismatch(self):
        doc=self.document()
        doc["target_duration_seconds"]=16
        with self.assertRaises(ValidationError):
            Screenplay.model_validate(doc)

    def test_invalid_ratio(self):
        doc=self.document()
        doc["aspect_ratio"]="2:7"
        with self.assertRaises(ValidationError):
            Screenplay.model_validate(doc)

    def test_empty_action(self):
        doc=self.document()
        doc["scenes"][0]["shots"][0]["action"]=""
        with self.assertRaises(ValidationError):
            Screenplay.model_validate(doc)
