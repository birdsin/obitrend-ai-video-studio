from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator

class FilmShot(BaseModel):
    duration_seconds: int = Field(ge=1, le=60)
    action: str = Field(min_length=1, max_length=8000)
    dialogue: str = Field(default="", max_length=4000)
    speaker_id: UUID | None = None
    camera: str = Field(default="", max_length=1000)
    start_state: str = Field(default="", max_length=1000)
    end_state: str = Field(default="", max_length=1000)
    reference_ids: list[UUID] = Field(default_factory=list, max_length=50)

class Scene(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    weather: str = Field(default="", max_length=500)
    location_id: UUID | None = None
    shots: list[FilmShot] = Field(min_length=1, max_length=600)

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
