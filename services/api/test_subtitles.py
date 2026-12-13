import unittest

from app.subtitles import render_srt, timestamp


class SubtitleTests(unittest.TestCase):
    def test_screenplay_preserves_dialogue_and_silent_time(self):
        screenplay = {"scenes": [{"shots": [
            {"duration_seconds": 12},
            {"duration_seconds": 7, "dialogue": "Abeg, wait for me.\r\n\r\nI dey come o!"},
        ]}, {"shots": [
            {"duration_seconds": 5, "dialogue": "Na here we dey, abi?"},
        ]}]}
        self.assertEqual(render_srt(screenplay, "screenplay"), (
            "1\n00:00:12,000 --> 00:00:19,000\nAbeg, wait for me.\nI dey come o!\n\n"
            "2\n00:00:19,000 --> 00:00:24,000\nNa here we dey, abi?\n"
        ))

    def test_preview_uses_actual_assigned_clip_lengths(self):
        screenplay = {"scenes": [{"shots": [
            {"duration_seconds": 12, "clip_id":"a", "dialogue": "   "},
            {"duration_seconds": 17, "dialogue": "Unassigned dialogue"},
            {"duration_seconds": 6, "clip_id":"b", "dialogue": "I don reach."},
        ]}]}
        self.assertEqual(render_srt(screenplay, "preview", {"a": 10, "b": 5}),
                         "1\n00:00:10,000 --> 00:00:15,000\nI don reach.\n")

    def test_boundary_and_empty_dialogue(self):
        self.assertEqual(timestamp(3600), "01:00:00,000")
        self.assertEqual(timestamp(7200), "02:00:00,000")
        self.assertEqual(render_srt({"scenes":[{"shots":[{"duration_seconds":5,"dialogue":"\n "}]}]},
                                    "screenplay"), "")


if __name__ == "__main__":
    unittest.main()
