"""SRT cues from a saved screenplay; never infer or translate dialogue."""
from typing import Literal

SubtitleTimeline = Literal["screenplay", "preview"]


def timestamp(seconds: int) -> str:
    hours, remaining = divmod(seconds, 3600)
    minutes, seconds = divmod(remaining, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},000"


def render_srt(screenplay: dict, timeline: SubtitleTimeline, clip_lengths: dict[str, int] | None = None) -> str:
    """Build one cue per speaking shot over its full estimated time range.

    Screenplay time includes all shots, including silent ones. Preview time
    includes only assigned clips, in saved shot order, using each available clip’s actual length.
    """
    elapsed = 0
    cues = []
    for scene in screenplay["scenes"]:
        for shot in scene["shots"]:
            length = (clip_lengths or {}).get(shot.get("clip_id")) if timeline == "preview" else shot["duration_seconds"]
            if not length:
                continue
            end = elapsed + length
            # A blank line terminates an SRT cue. Keep every nonblank spoken line
            # as written and normalize only line endings and blank separators.
            lines = [line for line in shot.get("dialogue", "").splitlines() if line.strip()]
            if lines:
                cue = [str(len(cues) + 1), f"{timestamp(elapsed)} --> {timestamp(end)}", *lines]
                cues.append("\n".join(cue))
            elapsed = end
    return "\n\n".join(cues) + ("\n" if cues else "")
