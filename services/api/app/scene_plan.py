import re
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator

class FilmShot(BaseModel):
    duration_seconds: int = Field(ge=1, le=60)
    action: str = Field(min_length=1, max_length=8000)
    dialogue: str = Field(default="", max_length=4000)
    dialogue_start_seconds: float = Field(default=0, ge=0, allow_inf_nan=False)
    speaker_id: UUID | None = None
    camera: str = Field(default="", max_length=1000)
    start_state: str = Field(default="", max_length=1000)
    end_state: str = Field(default="", max_length=1000)
    reference_ids: list[UUID] = Field(default_factory=list, max_length=50)

    visual_anchor: Literal["auto", "previous_frame", "independent"] = "auto"
    timed_direction: str = Field(default="", max_length=6000)
    speech_language: str = Field(default="", max_length=120)

    @model_validator(mode="after")
    def validate_direction(self):
        if self.dialogue_start_seconds:
            if not self.dialogue.strip() or not self.speaker_id:
                raise ValueError("A dialogue cue needs exact words and a named speaker")
            if self.dialogue_start_seconds >= self.duration_seconds:
                raise ValueError("Dialogue must start before the end of the shot")
        if self.visual_anchor == "previous_frame":
            if self.reference_ids:
                raise ValueError("Previous-frame continuity cannot be replaced by a shot image")
            if not self.start_state.strip() or not self.end_state.strip():
                raise ValueError("Mark the starting route and destination for a continuation")
        if self.timed_direction.strip():
            cursor = 0
            for line in self.timed_direction.strip().splitlines():
                match = re.fullmatch(r"\s*(\d{1,2})\s*-\s*(\d{1,2})\s*\|\s*(\S.*)", line)
                if not match:
                    raise ValueError("Use start-end | action on each timing line")
                start, end = map(int, match.group(1, 2))
                if start != cursor or not start < end <= self.duration_seconds:
                    raise ValueError("Timed action must be ordered with no gaps or overlaps")
                cursor = end
            if cursor != self.duration_seconds:
                raise ValueError("Timed action must reach the end of the shot")
        if self.dialogue.strip() and (self.timed_direction.strip() or self.speech_language.strip()):
            if not self.speaker_id or not self.speech_language.strip():
                raise ValueError("Directed dialogue needs a named speaker and explicit language")
        return self

class Scene(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    weather: str = Field(default="", max_length=500)
    location_id: UUID | None = None
    shots: list[FilmShot] = Field(min_length=1, max_length=600)

    @model_validator(mode="after")
    def check_scene_start(self):
        if self.shots[0].visual_anchor == "previous_frame":
            raise ValueError("A scene's first shot cannot continue a previous frame")
        return self

class Screenplay(BaseModel):
    project_id: UUID
    title: str = Field(min_length=1, max_length=160)
    language: str = Field(default="Nigerian English and Pidgin", max_length=120)
    aspect_ratio: Literal["16:9", "9:16", "1:1", "4:5"] = "16:9"
    target_duration_seconds: int = Field(ge=5, le=7200)
    scenes: list[Scene] = Field(min_length=1, max_length=600)

    @model_validator(mode="after")
    def check_runtime(self):
        if sum(s.duration_seconds for scene in self.scenes for s in scene.shots) != self.target_duration_seconds:
            raise ValueError("Shot durations must match the target runtime")
        return self
