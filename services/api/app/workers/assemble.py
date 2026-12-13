"""CPU assembly of Studio-approved H264 clips in user-selected order."""
import json
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import time
from uuid import UUID, uuid4

from app import export_store

LOG = logging.getLogger("studio.export")
MAX_EXPORT = 192 * 1024 * 1024


def assemble(root: Path, export_id: UUID, clips: list[UUID], ratio: str,
             soundtrack_id: UUID | None = None, start_ms: int = 0, volume_percent: int = 100):
    duration = 5 * len(clips)
    if not 0 <= start_ms < duration * 1000 or not 0 <= volume_percent <= 100:
        raise ValueError("Invalid soundtrack timing or volume")
    exports = root / "exports"
    exports.mkdir(mode=0o700, exist_ok=True)
    output = exports / f"{export_id}.mp4"
    expected = (1280, 720) if ratio == "16:9" else (720, 1280)
    with TemporaryDirectory(prefix=".cut-", dir=exports) as directory:
        temp = Path(directory)
        lines = ["ffconcat version 1.0"]
        byte_count = 0
        for i, clip_id in enumerate(clips):
            source = root / "renders" / f"{clip_id}.mp4"
            byte_count += source.stat().st_size
            if byte_count >= MAX_EXPORT - 1024 * 1024:
                raise ValueError("Export is too large")
            filename = f"clip-{i}.mp4"
            os.link(source, temp / filename)
            lines.append(f"file {filename}")
        manifest = temp / "cut.ffconcat"
        manifest.write_text("\n".join(lines) + "\n", encoding="ascii")
        final = temp / "cut.mp4"
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "1",
               "-protocol_whitelist", "file,pipe", "-i", str(manifest)]
        if soundtrack_id:
            audio = root / "soundtracks" / f"{soundtrack_id}.wav"
            cmd += ["-protocol_whitelist", "file,pipe", "-f", "wav", "-i", str(audio)]
        cmd += ["-map", "0:v:0", "-c:v", "copy"]
        if soundtrack_id:
            cmd += ["-map", "1:a:0", "-af",
                    f"aresample=48000,volume={volume_percent / 100:.2f},adelay={start_ms}:all=1,apad",
                    "-c:a", "aac", "-b:a", "160k", "-t", str(duration)]
        cmd += ["-movflags", "+faststart", "-fs", str(MAX_EXPORT), str(final)]
        subprocess.run(cmd, check=True, timeout=300, stdout=subprocess.DEVNULL)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=width,height,codec_name,codec_type,duration",
             "-of", "json", str(final)],
            check=True, timeout=30, text=True, capture_output=True,
        )
        info = json.loads(probe.stdout)
        video = [stream for stream in info["streams"] if stream["codec_type"] == "video"]
        audio = [stream for stream in info["streams"] if stream["codec_type"] == "audio"]
        seconds = float(info["format"]["duration"])
        if (abs(seconds-duration) > .1 or len(video) != 1 or video[0]["codec_name"] != "h264"
                or (video[0]["width"], video[0]["height"]) != expected or final.stat().st_size > MAX_EXPORT):
            raise ValueError("Output duration or format did not match the requested cut")
        if soundtrack_id:
            if len(audio) != 1 or audio[0]["codec_name"] != "aac" or abs(float(audio[0]["duration"])-duration) > .1:
                raise ValueError("Output did not contain a full-length AAC track")
        elif audio:
            raise ValueError("Silent cut contained an unexpected audio track")
        os.link(final, output)
    return output


def main():
    if os.getenv("ENABLE_CPU_EXPORT") != "true":
        raise RuntimeError("CPU export is disabled")
    root = Path(os.environ["PRIVATE_MEDIA_ROOT"]).resolve(strict=True)
    worker_id = uuid4()
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            job = export_store.claim(worker_id)
        except Exception:
            LOG.warning("Export queue unavailable")
            time.sleep(5)
            continue
        if not job:
            time.sleep(3)
            continue
        try:
            result = assemble(root, job["id"], job["clip_ids"], job["aspect_ratio"],
                              job["soundtrack_id"], job["audio_start_ms"], job["audio_volume_percent"])
        except Exception as exc:
            LOG.error("Export %s did not complete (%s)", job["id"], type(exc).__name__)
            try:
                export_store.finish(worker_id, job["id"], "Unable to assemble these clips.")
            except Exception:
                LOG.warning("Failed export could not be recorded; lease will expire")
            continue
        try:
            if not export_store.finish(worker_id, job["id"]):
                result.unlink(missing_ok=True)
        except Exception:
            LOG.warning("Export completion could not be recorded; private output is not published")


if __name__ == "__main__":
    main()
