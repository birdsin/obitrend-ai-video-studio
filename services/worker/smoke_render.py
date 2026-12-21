"""Explicit operator test; requires local model weights and a CUDA GPU."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, help="Approved image; runs image-to-video instead of text-to-video")
    parser.add_argument("--prompt", default="Photorealistic wide cinematic view of Lagos skyline at sunrise, steady camera")
    parser.add_argument("--output", type=Path, help="Keep a copy of the MP4 after validation; must not already exist")
    args = parser.parse_args()
    if args.image and not args.image.is_file():
        parser.error("--image must be an existing file")
    if args.output and args.output.exists():
        parser.error("--output must not already exist")
    if args.image and args.prompt == parser.get_default("prompt"):
        parser.error("Supply a motion prompt appropriate to the reference image")
    root = Path(__file__).resolve().parent
    mode = "image-to-video" if args.image else "text-to-video"
    flag = "--image-only" if args.image else "--text-only"
    subprocess.run([sys.executable, str(root / "preflight.py"), flag], check=True)
    with tempfile.TemporaryDirectory(prefix="studio-gpu-test-") as directory:
        output = Path(directory) / "test.mp4"
        started = time.monotonic()
        cmd = [sys.executable, str(root / "render.py"),
               "--model", os.environ["WAN_I2V_MODEL" if args.image else "WAN_T2V_MODEL"],
               "--prompt", args.prompt, "--seconds", "5", "--seed", "42", "--output", str(output)]
        if args.image:
            cmd.extend(["--image", str(args.image.resolve())])
        subprocess.run(cmd, check=True, timeout=3600)
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error",
            "-show_streams", "-show_format", "-of", "json", str(output)]))
        video = next(s for s in probe["streams"] if s["codec_type"] == "video")
        if (video["width"], video["height"]) != (832, 480):
            raise RuntimeError("Unexpected output dimensions")
        if not 5 <= float(probe["format"]["duration"]) <= 5.2:
            raise RuntimeError("Unexpected output duration")
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(output),
            "-f", "null", "-"], check=True, timeout=120)
        if args.output:
            with args.output.open("xb") as destination, output.open("rb") as source:
                from shutil import copyfileobj
                copyfileobj(source, destination)
        print(json.dumps({"status": "passed", "mode": mode, "seconds": round(time.monotonic()-started, 2),
            "bytes": output.stat().st_size, "duration": probe["format"]["duration"]}))
if __name__ == "__main__":
    main()
