"""Explicit operator test; requires local model weights and a CUDA GPU."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

def main():
    root = Path(__file__).resolve().parent
    subprocess.run([sys.executable, str(root / "preflight.py"), "--text-only"], check=True)
    with tempfile.TemporaryDirectory(prefix="studio-gpu-test-") as directory:
        output = Path(directory) / "test.mp4"
        started = time.monotonic()
        subprocess.run([sys.executable, str(root / "render.py"),
            "--model", os.environ["WAN_T2V_MODEL"],
            "--prompt", "Photorealistic wide cinematic view of Lagos skyline at sunrise, steady camera",
            "--seconds", "5", "--seed", "42", "--output", str(output)], check=True, timeout=3600)
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error",
            "-show_streams", "-show_format", "-of", "json", str(output)]))
        video = next(s for s in probe["streams"] if s["codec_type"] == "video")
        if (video["width"], video["height"]) != (832, 480):
            raise RuntimeError("Unexpected output dimensions")
        if not 5 <= float(probe["format"]["duration"]) <= 5.2:
            raise RuntimeError("Unexpected output duration")
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output),
            "-f", "null", "-"], check=True, timeout=120)
        print(json.dumps({"status": "passed", "seconds": round(time.monotonic()-started, 2),
            "bytes": output.stat().st_size, "duration": probe["format"]["duration"]}))
if __name__ == "__main__":
    main()
