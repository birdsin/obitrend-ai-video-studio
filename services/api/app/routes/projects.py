from uuid import uuid4
from dataclasses import asdict
from fastapi import APIRouter
from pydantic import BaseModel, Field
from app.film_planner import plan_shots

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    studio: str = "african_cinema"
    target_duration_seconds: int = Field(default=60, ge=5, le=7200)
    aspect_ratio: str = "16:9"

class PlanRequest(BaseModel):
    duration_seconds: int = Field(ge=5, le=7200)
    shot_seconds: int = Field(default=12, ge=1, le=60)

@router.post("/plan")
def create_plan(payload: PlanRequest):
    shots = plan_shots(payload.duration_seconds, payload.shot_seconds)
    return {"duration_seconds": payload.duration_seconds, "shots": [asdict(s) for s in shots]}

@router.post("")
def create_project(payload: ProjectCreate):
    return {"id": str(uuid4()), "status": "draft", **payload.model_dump()}

from app.scene_plan import Screenplay
from app.reference_manifest import ContinuityManifest

@router.post("/screenplay/validate")
def validate_screenplay(payload: Screenplay):
    return {"valid": True, "scene_count": len(payload.scenes), "shot_count": sum(len(scene.shots) for scene in payload.scenes), "duration_seconds": payload.target_duration_seconds}

@router.post("/references/validate")
def validate_references(payload: ContinuityManifest):
    return {"valid": True, "reference_count": len(payload.references)}
