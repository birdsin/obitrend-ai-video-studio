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

    def test_preserves_exact_dialogue_weather_and_positions_across_scenes(self):
        doc = self.document()
        first, second = doc["scenes"][0]["shots"]
        first.update(dialogue="  No be so.\nI go wait.  ", speaker_id=uuid4(),
                     start_state="Beside the bench", end_state="At the doorway")
        doc["scenes"] = [dict(title="Exterior", weather="Light rain", shots=[first]),
                         dict(title="Interior", weather="Rain heard only", shots=[second])]
        saved = Screenplay.model_validate(doc).model_dump(mode="json")
        self.assertEqual(saved["scenes"][0]["shots"][0]["dialogue"], first["dialogue"])
        self.assertEqual(saved["scenes"][0]["shots"][0]["speaker_id"], str(first["speaker_id"]))
        self.assertEqual(saved["scenes"][0]["shots"][0]["end_state"], "At the doorway")
        self.assertEqual([s["weather"] for s in saved["scenes"]], ["Light rain", "Rain heard only"])

    def test_timed_direction_requires_contiguous_actions_and_named_language(self):
        from app.scene_plan import FilmShot
        shot = dict(duration_seconds=8, action="Walk to door",
                    timed_direction="0-3 | Walk.\n3-8 | Stop.", dialogue="No be so.",
                    speaker_id=uuid4(), speech_language="Nigerian Pidgin")
        self.assertEqual(FilmShot.model_validate(shot).dialogue, "No be so.")
        for patch in ({"speech_language": ""}, {"speaker_id": None},
                      {"timed_direction": "0-3 | Walk.\n4-8 | Stop."},
                      {"timed_direction": "0-4 | Walk.\n3-8 | Stop."},
                      {"timed_direction": "0-4 | Walk."}):
            with self.assertRaises(ValidationError):
                FilmShot.model_validate({**shot, **patch})
