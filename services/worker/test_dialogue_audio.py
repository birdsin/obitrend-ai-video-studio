import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from dialogue_audio import render_dialogue
from assemble import probe, verify_video_length
from final_soundtrack import apply as apply_soundtrack


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
class DialogueAudioTests(unittest.TestCase):
    def test_cue_keeps_silence_before_line_and_rejects_overrun(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "input.mp4", root / "output.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=size=32x32:rate=24:duration=3", str(source)], check=True)

            def sample_voice(text, model, wav):
                self.assertEqual(text, "  I go wait.\n")
                with wave.open(str(wav), "wb") as audio:
                    audio.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                    cycle = b"".join((9000 if i < 24 else -9000).to_bytes(2, "little", signed=True)
                                     for i in range(48))
                    audio.writeframes(cycle * 400)
                return 0.4

            with patch("dialogue_audio.synthesize", side_effect=sample_voice):
                render_dialogue(source, "  I go wait.\n", root / "local.onnx", output, 3, offset=1.5)
                with self.assertRaisesRegex(ValueError, "exceeds shot duration"):
                    render_dialogue(source, "  I go wait.\n", root / "local.onnx", root / "bad.mp4", 3, offset=2.8)
            raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output),
                                           "-map", "0:a:0", "-ac", "1", "-f", "s16le", "-"])
            def peak(start, end):
                return max(abs(int.from_bytes(raw[i:i + 2], "little", signed=True))
                           for i in range(round(start * 96000), round(end * 96000), 2))
            self.assertLess(peak(0.25, 1.25), 50)
            self.assertGreater(peak(1.6, 1.8), 3000)
            self.assertLess(peak(2.1, 2.5), 50)
            self.assertFalse((root / "bad.mp4").exists())

@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg unavailable")
class FinalSoundtrackTests(unittest.TestCase):
    def test_soundtrack_preserves_all_picture_frames_and_rejects_short_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, music, output = (root / name for name in ("source.mp4", "music.wav", "out.mp4"))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=c=blue:s=32x32:r=24:d=2", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=2", "-pix_fmt", "yuv420p", str(source)], check=True)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=frequency=880:duration=0.5", str(music)], check=True)
            apply_soundtrack(source, music, output, 2)
            self.assertEqual(int(verify_video_length(probe(output), 2)["nb_frames"]), 48)
            self.assertTrue(any(s["codec_type"] == "audio" for s in probe(output)["streams"]))
            real_probe = probe
            def simulate_bad_mux(path):
                info = real_probe(path)
                if path != source:
                    next(s for s in info["streams"] if s["codec_type"] == "video")["nb_frames"] = "47"
                return info
            bad = root / "bad.mp4"
            with patch("final_soundtrack.probe", side_effect=simulate_bad_mux):
                with self.assertRaisesRegex(ValueError, "Video frames or duration"):
                    apply_soundtrack(source, music, bad, 2)
            self.assertFalse(bad.exists())
            self.assertTrue(source.exists())
