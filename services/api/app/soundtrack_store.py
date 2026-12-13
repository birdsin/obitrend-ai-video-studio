"""Owner-scoped storage for bounded, canonical PCM WAV files."""
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
import wave
from struct import error as ParseError

from app.project_store import connect
from app.render_store import RenderError

MAX_BYTES = 8 * 1024 * 1024
MAX_SECONDS = 60
FIELDS = "id, name, duration_ms, size_bytes"


def canonical_wav(data: bytes) -> tuple[bytes, int]:
    if not data or len(data) > MAX_BYTES:
        raise RenderError(413, "Choose a WAV file up to 8 MB")
    try:
        with wave.open(BytesIO(data), "rb") as source:
            channels, rate, nframes = source.getnchannels(), source.getframerate(), source.getnframes()
            if (source.getcomptype() != "NONE" or source.getsampwidth() != 2
                    or channels not in (1, 2) or rate not in (16000, 22050, 24000, 32000, 44100, 48000)):
                raise RenderError(415, "Use a 16-bit PCM WAV with one or two channels")
            if not rate // 100 <= nframes <= rate * MAX_SECONDS:
                raise RenderError(413, "The soundtrack must be between 0.01 and 60 seconds")
            pcm = source.readframes(nframes)
            if len(pcm) != nframes * channels * 2:
                raise RenderError(415, "WAV file is incomplete")
        output = BytesIO()
        with wave.open(output, "wb") as clean:
            clean.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
            clean.writeframes(pcm)
        cleaned = output.getvalue()
    except (wave.Error, EOFError, OSError, ValueError, OverflowError, ParseError) as exc:
        raise RenderError(415, "Choose a valid 16-bit PCM WAV") from exc
    if len(cleaned) > MAX_BYTES:
        raise RenderError(413, "Choose a WAV file up to 8 MB")
    return cleaned, (nframes * 1000 + rate - 1) // rate


def store(project_id: UUID, owner_id: UUID, name: str, data: bytes, root: Path):
    clean, duration_ms = canonical_wav(data)
    directory = root / "soundtracks"
    directory.mkdir(mode=0o700, exist_ok=True, parents=True)
    soundtrack_id = uuid4()
    path = directory / f"{soundtrack_id}.wav"
    created = False
    try:
        with connect() as conn:
            if not conn.execute(
                "SELECT id FROM projects WHERE id=%s AND owner_id=%s FOR UPDATE",
                (project_id, owner_id),
            ).fetchone():
                raise RenderError(404, "Project not found")
            quota = conn.execute(
                "SELECT count(*) AS n FROM soundtracks WHERE project_id=%s AND owner_id=%s",
                (project_id, owner_id),
            ).fetchone()["n"]
            if quota >= 10:
                raise RenderError(413, "This project already has 10 soundtracks")
            with path.open("xb") as output:
                created = True
                output.write(clean)
            return conn.execute(
                f"""INSERT INTO soundtracks (id,project_id,owner_id,name,duration_ms,size_bytes)
                    VALUES (%s,%s,%s,%s,%s,%s) RETURNING {FIELDS}""",
                (soundtrack_id, project_id, owner_id, name, duration_ms, len(clean)),
            ).fetchone()
    except Exception:
        if created:
            path.unlink(missing_ok=True)
        raise


def list_soundtracks(project_id: UUID, owner_id: UUID):
    with connect() as conn:
        return conn.execute(
            f"""SELECT {FIELDS} FROM soundtracks WHERE project_id=%s AND owner_id=%s
                ORDER BY created_at DESC,id""",
            (project_id, owner_id),
        ).fetchall()


def get_soundtrack(project_id: UUID, owner_id: UUID, soundtrack_id: UUID):
    with connect() as conn:
        return conn.execute(
            f"SELECT {FIELDS} FROM soundtracks WHERE project_id=%s AND owner_id=%s AND id=%s",
            (project_id, owner_id, soundtrack_id),
        ).fetchone()
