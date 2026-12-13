"""Canonical companion audio for imported clips and CPU cuts."""

from pathlib import Path
from uuid import UUID
import wave

RATE = 48_000
CHANNELS = 2
SAMPLE_BYTES = 2
FRAME_BYTES = CHANNELS * SAMPLE_BYTES
SILENT_SECOND = b"\0" * (RATE * FRAME_BYTES)


def read_segment(path: Path, seconds: int) -> bytes:
    expected = RATE * seconds
    if seconds not in (5, 10) or path.stat().st_size > expected * FRAME_BYTES + 1024:
        raise ValueError("Audio segment exceeds the expected size")
    with wave.open(str(path), "rb") as track:
        if (track.getnchannels(), track.getsampwidth(), track.getframerate(), track.getnframes()) != (
            CHANNELS, SAMPLE_BYTES, RATE, expected
        ):
            raise ValueError("Audio segment does not match the clip")
        pcm = track.readframes(expected)
    if len(pcm) != expected * FRAME_BYTES:
        raise ValueError("Audio segment is incomplete")
    return pcm


def build_track(root: Path, destination: Path, clips, segments, duration: int):
    if len(segments) > len(clips):
        raise ValueError("Too many source audio segments")
    allowed = set(clips)
    position = 0
    with wave.open(str(destination), "wb") as joined:
        joined.setparams((CHANNELS, SAMPLE_BYTES, RATE, 0, "NONE", "not compressed"))
        for segment in segments:
            clip = UUID(segment["clip_id"])
            offset, seconds = segment["start_seconds"], segment["duration_seconds"]
            if (clip not in allowed or type(offset) is not int or type(seconds) is not int
                    or seconds not in (5, 10) or offset % 5 or not position <= offset <= duration - seconds):
                raise ValueError("Invalid source audio segment")
            for _ in range(offset - position):
                joined.writeframesraw(SILENT_SECOND)
            joined.writeframesraw(read_segment(root / "renders" / f"{clip}.wav", seconds))
            position = offset + seconds
        for _ in range(duration - position):
            joined.writeframesraw(SILENT_SECOND)
