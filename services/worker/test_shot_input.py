import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from assemble import assemble, probe, verify_video_length

from shot_input import extract_last_frame, plan_visual_inputs, prepare_reference, visual_prompt


class ShotInputTests(unittest.TestCase):
    def test_text_keeps_action_and_camera_without_speech(self):
        shot = {"action": "Ebuka walks left.\nHe stops at the door.", "camera": "Wide, then hold.", "dialogue": "Do not duplicate me."}
        self.assertEqual(visual_prompt(shot), shot["action"] + "\nCamera: " + shot["camera"])

    def test_image_locks_named_reference(self):
        ref = {"kind": "character", "name": "Ebuka", "locked": True, "description": "Same clean-shaven face."}
        prompt = visual_prompt({"action": "He stays beside the chair."}, reference=ref)
        self.assertIn("character): Ebuka", prompt)
        self.assertIn("Same clean-shaven face.", prompt)

    def test_continuation_has_no_camera_placeholder(self):
        prompt = visual_prompt({"action": "The walk continues."}, continuation=True)
        self.assertIn("final frame", prompt)
        self.assertNotIn("Camera:", prompt)

    def test_weather_and_positions_are_forwarded_but_not_dialogue(self):
        prompt = visual_prompt({"action": "Ebuka walks", "start_state": "By the bench",
                                "end_state": "At the door", "dialogue": "Exact speech"},
                               weather="Light rain on the veranda")
        self.assertIn("Light rain on the veranda", prompt)
        self.assertIn("By the bench", prompt)
        self.assertIn("At the door", prompt)
        self.assertNotIn("Exact speech", prompt)

    def test_visual_prompt_contains_timing_but_not_spoken_words(self):
        timed = "0-2 | Walk.\n2-4 | Stop."
        result = visual_prompt({"action":"Continue walking","timed_direction":timed,"dialogue":"No be so."})
        self.assertIn(timed, result)
        self.assertNotIn("No be so.", result)

    def test_keeps_previous_frame_and_intentional_angle_distinct(self):
        scenes = [{"shots": [{}, {"visual_anchor": "previous_frame"}, {"visual_anchor": "independent"}]},
                  {"shots": [{"reference_ids": ["hospital"]}, {}]}]
        self.assertEqual(plan_visual_inputs(scenes, image_enabled=True, continuity_enabled=True),
                         ["text", "previous_frame", "text", "reference", "previous_frame"])

    def test_preflights_reference_conflicts_and_unavailable_continuity(self):
        for shots, enabled, error in [
            ([{"visual_anchor": "previous_frame"}], True, "earlier shot"),
            ([{}, {"visual_anchor": "previous_frame", "reference_ids": ["other"]}], True, "would replace"),
            ([{}, {"visual_anchor": "previous_frame"}], False, "unavailable"),
            ([{}, {"reference_ids": ["car", "route"]}], True, "multiple visual references"),
        ]:
            with self.subTest(shots=shots):
                with self.assertRaisesRegex(ValueError, error):
                    plan_visual_inputs([{"shots": shots}], image_enabled=True, continuity_enabled=enabled)

    def test_reference_does_not_stretch_or_crop(self):
        source = Image.new("RGB", (20, 40), "white")
        prepared = prepare_reference(source, width=80, height=40)
        self.assertEqual(prepared.size, (80, 40))
        self.assertEqual(prepared.getbbox(), (30, 0, 50, 40))

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
    def test_extracts_actual_last_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "clip.mp4"
            out = root / "last.png"
            colors = ["red"] * 23 + ["blue"]
            for i, color in enumerate(colors):
                Image.new("RGB", (32, 32), color).save(root / f"frame-{i:02d}.png")
            subprocess.run(["ffmpeg", "-v", "error", "-framerate", "24", "-i",
                            str(root / "frame-%02d.png"), "-pix_fmt", "yuv420p", str(video)],
                           check=True)
            extract_last_frame(video, out)
            with Image.open(out) as image:
                r, g, b = image.convert("RGB").getpixel((16, 16))
                self.assertGreater(b, 200)
                self.assertLess(r, 30)


    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
    def test_assembled_mp4_keeps_exact_picture_length_across_cuts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clips = [root / "first.mp4", root / "second.mp4"]
            for clip, color in zip(clips, ["red", "blue"]):
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                f"color=c={color}:s=32x32:r=24:d=1", "-pix_fmt", "yuv420p",
                                str(clip)], check=True)
            final = assemble(clips, [1, 1], "16:9", root / "final.mp4")
            video = verify_video_length(probe(final), 2)
            self.assertEqual(int(video["nb_frames"]), 48)
            end_frame = root / "end.png"
            extract_last_frame(final, end_frame)
            with Image.open(end_frame) as frame:
                r, _, b = frame.convert("RGB").getpixel((640, 360))
                self.assertGreater(b, 200)
                self.assertLess(r, 30)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
    def test_audio_cannot_mask_a_short_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "short.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=c=red:s=32x32:r=24:d=0.5", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=1", "-pix_fmt", "yuv420p", str(clip)],
                           check=True)
            self.assertGreaterEqual(float(probe(clip)["format"]["duration"]), 1)
            final = root / "final.mp4"
            with self.assertRaisesRegex(ValueError, "Shot 1: Video frames or duration"):
                assemble([clip], [1], "16:9", final)
            self.assertFalse(final.exists())


if __name__ == "__main__":
    unittest.main()
