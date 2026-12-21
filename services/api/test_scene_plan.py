import unittest
from uuid import uuid4
from pydantic import ValidationError
from app.scene_plan import Screenplay

class ScreenplayTests(unittest.TestCase):
    def document(self):
        return dict(project_id=uuid4(), title="Test film", target_duration_seconds=15, aspect_ratio="16:9", scenes=[dict(title="Opening", shots=[dict(duration_seconds=12, action="Arrival"), dict(duration_seconds=3, action="Reaction")])])

    def test_exact_runtime(self):
        self.assertEqual(Screenplay.model_validate(self.document()).target_duration_seconds, 15)

    def test_long_movie_targets_are_exact(self):
        for seconds in (1200, 1740, 1800):
            with self.subTest(seconds=seconds):
                doc = self.document()
                doc["target_duration_seconds"] = seconds
                shots = [{"duration_seconds": 5, "action": "Continue the scene"} for _ in range(seconds // 5)]
                doc["scenes"] = [{"title": f"Scene {i // 20 + 1}", "shots": shots[i:i+20]} for i in range(0, len(shots), 20)]
                self.assertEqual(Screenplay.model_validate(doc).target_duration_seconds, seconds)
                doc["scenes"][-1]["shots"][-1]["duration_seconds"] = 4
                with self.assertRaises(ValidationError):
                    Screenplay.model_validate(doc)

    def test_previous_frame_requires_a_prior_shot_and_no_replacement(self):
        doc = self.document()
        a, b = doc["scenes"][0]["shots"]
        b.update(visual_anchor="previous_frame", start_state="At the first bend",
                 end_state="At the approved entrance")
        parsed = Screenplay.model_validate(doc)
        self.assertEqual(parsed.scenes[0].shots[0].visual_anchor, "auto")
        self.assertEqual(parsed.scenes[0].shots[1].visual_anchor, "previous_frame")
        b["reference_ids"] = [uuid4()]
        with self.assertRaisesRegex(ValidationError, "cannot be replaced"):
            Screenplay.model_validate(doc)
        b["reference_ids"] = []
        b["start_state"] = ""
        with self.assertRaisesRegex(ValidationError, "starting route"):
            Screenplay.model_validate(doc)
        b["start_state"] = "At the first bend"
        doc["scenes"][0]["shots"] = [b, a]
        with self.assertRaisesRegex(ValidationError, "first shot"):
            Screenplay.model_validate(doc)

    def test_dialogue_cue_preserves_words_and_speaker_and_rejects_bad_timing(self):
        doc = self.document()
        shot = doc["scenes"][0]["shots"][0]
        speaker = uuid4()
        words = "  No be so.\nI go wait.  "
        shot.update(dialogue=words, speaker_id=speaker, dialogue_start_seconds=8.25)
        result = Screenplay.model_validate(doc).scenes[0].shots[0]
        self.assertEqual((result.dialogue, result.speaker_id, result.dialogue_start_seconds),
                         (words, speaker, 8.25))
        for invalid in (-0.01, 12, float("inf")):
            shot["dialogue_start_seconds"] = invalid
            with self.subTest(offset=invalid), self.assertRaises(ValidationError):
                Screenplay.model_validate(doc)
        shot.update(dialogue_start_seconds=8.25, speaker_id=None)
        with self.assertRaisesRegex(ValidationError, "named speaker"):
            Screenplay.model_validate(doc)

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
