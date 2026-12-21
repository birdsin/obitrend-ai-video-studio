import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from dialogue_audio import render_dialogue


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
