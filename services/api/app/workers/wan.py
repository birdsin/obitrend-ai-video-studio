"""Optional private GPU worker. Run separately from Uvicorn on an approved CUDA server."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from uuid import uuid4
import json
import logging
import os
import shutil
import subprocess
import sys
import time

from app import render_store

LOG = logging.getLogger("studio.render")
MAX_OUTPUT = 64 * 1024 * 1024


@dataclass(frozen=True)
class Config:
    checkout: Path
    checkpoints: Path
    media_root: Path
    python: str
    ffmpeg: str
    ffprobe: str

    @classmethod
    def from_env(cls):
        checkout = Path(os.environ["WAN_REPO_DIR"]).resolve(strict=True)
        checkpoints = Path(os.environ["WAN_CHECKPOINT_DIR"]).resolve(strict=True)
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"]).resolve(strict=True)
        python = shutil.which(os.getenv("WAN_PYTHON") or sys.executable)
        ffmpeg = shutil.which("ffmpeg")
        ffprobe = shutil.which("ffprobe")
        if not (checkout / "generate.py").is_file() or not checkpoints.is_dir() or not root.is_dir():
            raise RuntimeError("Worker requires a Wan 2.2 checkout, local weights and private media directory")
        if not python or not ffmpeg or not ffprobe:
            raise RuntimeError("Worker requires Python, FFmpeg and ffprobe")
        subprocess.run(
            [python, "-c", "import torch; assert torch.cuda.is_available()"],
            check=True, timeout=30, stdout=subprocess.DEVNULL,
        )
        return cls(checkout, checkpoints, root, python, ffmpeg, ffprobe)


def infer_command(config: Config, job, raw: Path):
    portrait = job["aspect_ratio"] == "9:16"
    command = [
        config.python, str(config.checkout / "generate.py"),
        "--task", "ti2v-5B", "--ckpt_dir", str(config.checkpoints),
        "--size", "704*1280" if portrait else "1280*704",
        "--frame_num", "121", "--offload_model", "True", "--convert_model_dtype", "--t5_cpu",
        "--prompt=" + job["prompt"], "--save_file", str(raw),
    ]
    if job["image_asset_id"]:
        image = config.media_root / str(job["image_asset_id"])
        if not image.is_file():
            raise FileNotFoundError("Reference image is unavailable on the worker")
        command.extend(["--image", str(image)])
    return command


def verify_output(config: Config, output: Path, width: int, height: int):
    if not output.is_file() or not 0 < output.stat().st_size <= MAX_OUTPUT:
        raise ValueError("Rendered file size outside limits")
    probe = subprocess.run([
        config.ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
        "format=duration:stream=width,height,codec_name", "-of", "json", str(output),
    ], capture_output=True, text=True, check=True, timeout=30)
    info = json.loads(probe.stdout)
    stream = info["streams"][0]
    seconds = float(info["format"]["duration"])
    if not (4.95 <= seconds <= 5.05 and stream["codec_name"] == "h264"
            and (stream["width"], stream["height"]) == (width, height)):
        raise ValueError("Rendered video does not match the requested export")


def render(config: Config, job):
    directory = config.media_root / "renders"
    directory.mkdir(mode=0o700, exist_ok=True)
    destination = directory / f"{job['id']}.mp4"
    if destination.exists():
        raise FileExistsError("Render destination already exists")
    width, height = (720, 1280) if job["aspect_ratio"] == "9:16" else (1280, 720)
    with TemporaryDirectory(prefix=".render-", dir=directory) as temporary:
        temp = Path(temporary)
        raw, normalized = temp / "raw.mp4", temp / "ready.mp4"
        # The provider process needs local model files, not deployment credentials.
        keys = ("PATH", "HOME", "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES", "CUDA_HOME", "VIRTUAL_ENV")
        child_env = {k: os.environ[k] for k in keys if k in os.environ}
        child_env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUNBUFFERED="1")
        subprocess.run(infer_command(config, job, raw), cwd=config.checkout, env=child_env,
                       check=True, timeout=45*60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not raw.is_file() or raw.stat().st_size > 256 * 1024 * 1024:
            raise ValueError("Invalid model output")
        video_filter = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24")
        subprocess.run(
            [config.ffmpeg, "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file,pipe",
             "-i", str(raw), "-map", "0:v:0", "-an", "-t", "5", "-vf", video_filter,
             "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             "-fs", str(MAX_OUTPUT), str(normalized)],
            check=True, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        verify_output(config, normalized, width, height)
        # Atomically expose verified bytes only. The API also requires completed status.
        os.link(normalized, destination)
    return destination


def main():
    logging.basicConfig(level=logging.INFO)
    if os.getenv("ENABLE_SELF_HOSTED_RENDER", "").lower() != "true":
        raise RuntimeError("Self-hosted rendering is disabled")
    config = Config.from_env()
    worker_id = uuid4()
    stopped = Event()
    render_store.heartbeat(worker_id)

    def pulse():
        while not stopped.wait(20):
            try:
                render_store.heartbeat(worker_id)
            except Exception:
                LOG.warning("Render worker heartbeat failed")

    thread = Thread(target=pulse, daemon=True)
    thread.start()
    try:
        while True:
            try:
                job = render_store.claim(worker_id)
            except Exception:
                LOG.warning("Render queue unavailable")
                time.sleep(5)
                continue
            if not job:
                time.sleep(3)
                continue
            try:
                output = render(config, job)
            except Exception as error:
                LOG.error("Render %s failed (%s)", job["id"], type(error).__name__)
                try:
                    render_store.finish(worker_id, job["id"], "The worker could not complete this clip.")
                except Exception:
                    LOG.warning("Failed render could not be recorded; lease will expire")
                continue
            try:
                if not render_store.finish(worker_id, job["id"]):
                    output.unlink(missing_ok=True)
            except Exception:
                LOG.warning("Render completion could not be recorded; private output is not published")
    finally:
        stopped.set()
        thread.join(timeout=3)


if __name__ == "__main__":
    main()
