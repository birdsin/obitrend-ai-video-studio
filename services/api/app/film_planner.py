"""Pure shot planning; no external model calls."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Shot:
    number: int
    start_seconds: int
    duration_seconds: int

def plan_shots(duration_seconds: int, shot_seconds: int = 12) -> list[Shot]:
    if not 5 <= duration_seconds <= 7200:
        raise ValueError("Project duration must be 5–7200 seconds")
    if not 1 <= shot_seconds <= 60:
        raise ValueError("Shot duration must be 1–60 seconds")
    return [
        Shot(i + 1, start, min(shot_seconds, duration_seconds - start))
        for i, start in enumerate(range(0, duration_seconds, shot_seconds))
    ]
