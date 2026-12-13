"""Bounded CPU import into the existing private, five-second clip library."""

from fractions import Fraction
import json
from pathlib import Path
import subprocess
from uuid import UUID, uuid4

from app.project_store import connect
from app.render_store import JOB_FIELDS, RenderError

MODEL_ID = "imported-mp4"
MAX_BYTES = 20 * 1024 * 1024
MAX_START_MS = 25_000
DEFAULT_CLIP_SECONDS = 5
IMPORT_LENGTHS = (5, 10)
DIMENSIONS = {"16:9": (1280, 720), "9:16": (720, 1280)}


def media_command(command, timeout, capture=False):
    try:
        return subprocess.run(command, check=True, timeout=timeout, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).stdout
    except FileNotFoundError as exc:
        raise RenderError(503, "The server needs FFmpeg and ffprobe for MP4 import") from exc
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise RenderError(422, "Could not read this MP4 within the import limits") from exc


def probe(path: Path):
    payload = media_command([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-max_alloc", "67108864", "-threads", "1", "-f", "mov",
        "-enable_drefs", "0", "-use_absolute_path", "0",
        "-select_streams", "V:0", "-show_entries",
        "format=duration:stream=index,codec_name,width,height,avg_frame_rate,duration,nb_frames",
        "-of", "json", str(path),
    ], 5, capture=True)
    try:
        report = json.loads(payload)
        return report["streams"][0], Fraction(report["format"]["duration"])
    except (IndexError, KeyError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(422, "Choose an MP4 with one readable H.264 video track") from exc


def normalize(source: Path, destination: Path, ratio: str, trim_start_ms: int = 0,
              duration_seconds: int = DEFAULT_CLIP_SECONDS):
    if duration_seconds not in IMPORT_LENGTHS:
        raise RenderError(422, "Choose a five- or ten-second clip")
    if not 0 <= trim_start_ms <= MAX_START_MS:
        raise RenderError(422, "Choose a start between 0 and 25 seconds")
    with source.open("rb") as handle:
        header = handle.read(12)
    if header[4:8] != b"ftyp" or header[8:12] == b"qt  ":
        raise RenderError(422, "Choose an H.264 MP4 file, not another video format")
    track, duration = probe(source)
    try:
        fps = Fraction(track["avg_frame_rate"])
        track_duration = Fraction(track["duration"])
    except (KeyError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(422, "The MP4 needs a readable frame rate and duration") from exc
    if (track["codec_name"] != "h264" or not 5 <= duration <= 30
            or not 5 <= track_duration <= 30 or not 0 < fps <= 60
            or not 2 <= track["width"] <= 1920 or not 2 <= track["height"] <= 1920
            or track["width"] * track["height"] > 1920 * 1080):
        raise RenderError(422, "Choose a 5–30 second H.264 MP4, up to 1080p at 60 fps")
    if Fraction(trim_start_ms, 1000) + duration_seconds > min(duration, track_duration):
        raise RenderError(422, f"Choose a trim start with at least {duration_seconds} seconds of video left")
    seek = f"{trim_start_ms // 1000}.{trim_start_ms % 1000:03d}"
    width, height = DIMENSIONS[ratio]
    filters = (f"setsar=1,scale={width}:{height}:force_original_aspect_ratio=decrease:"
               f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24")
    media_command([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-max_alloc", "67108864",
        "-protocol_whitelist", "file", "-threads", "2", "-filter_threads", "1",
        "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0", "-ss", seek, "-i", str(source),
        "-map", f"0:{track['index']}", "-map_metadata", "-1", "-map_chapters", "-1",
        "-an", "-sn", "-dn", "-vf", filters, "-t", str(duration_seconds), "-frames:v", str(duration_seconds * 24),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-threads", "2",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-fs", str(MAX_BYTES),
        "-f", "mp4", str(destination),
    ], 30)
    output, seconds = probe(destination)
    if ((output["width"], output["height"], output.get("nb_frames"), output["codec_name"]) !=
            (width, height, str(duration_seconds * 24), "h264") or seconds != duration_seconds):
        raise RenderError(422, "The selected range could not be extracted cleanly")


def save(source: Path, directory: Path, owner: UUID, project_id: UUID, ratio: str, trim_start_ms: int = 0,
              duration_seconds: int = DEFAULT_CLIP_SECONDS):
    job_id = uuid4()
    destination = directory / f"{job_id}.mp4"
    encoded = source.with_name("normalized.mp4")
    published = False
    try:
        with connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 1))", (str(owner),))
            project = conn.execute(
                "SELECT aspect_ratio FROM projects WHERE id=%s AND owner_id=%s FOR SHARE",
                (project_id, owner),
            ).fetchone()
            if not project:
                raise RenderError(404, "Project not found")
            if project["aspect_ratio"] != ratio:
                raise RenderError(409, "The project format changed. Try importing again")
            daily = conn.execute(
                """SELECT count(*) AS n FROM render_jobs WHERE owner_id=%s AND model_id=%s
                   AND created_at > now() - interval '24 hours'""", (owner, MODEL_ID),
            ).fetchone()["n"]
            if daily >= 24:
                raise RenderError(429, "Daily MP4 import limit reached")
            normalize(source, encoded, ratio, trim_start_ms, duration_seconds)
            row = conn.execute(
                f"""INSERT INTO render_jobs (id, project_id, owner_id, model_id, prompt,
                      aspect_ratio, duration_seconds, request_id, status, finished_at)
                    VALUES (%s,%s,%s,%s,'Imported MP4',%s,%s,%s,'completed',now())
                    RETURNING {JOB_FIELDS}""",
                (job_id, project_id, owner, MODEL_ID, ratio, duration_seconds, uuid4()),
            ).fetchone()
            encoded.replace(destination)
            published = True
        return row
    except Exception:
        if published:
            destination.unlink(missing_ok=True)
        raise
