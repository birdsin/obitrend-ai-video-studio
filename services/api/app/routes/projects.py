from uuid import UUID
from typing import Literal
from app.auth import current_owner
from app import project_store
from dataclasses import asdict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.film_planner import plan_shots

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    studio: str = "african_cinema"
    target_duration_seconds: int = Field(default=60, ge=5, le=7200)
    aspect_ratio: Literal["16:9", "9:16", "1:1", "4:5"] = "16:9"

class PlanRequest(BaseModel):
    duration_seconds: int = Field(ge=5, le=7200)
    shot_seconds: int = Field(default=12, ge=1, le=60)

@router.post("/plan")
def create_plan(payload: PlanRequest):
    shots = plan_shots(payload.duration_seconds, payload.shot_seconds)
    return {"duration_seconds": payload.duration_seconds, "shots": [asdict(s) for s in shots]}

@router.post("")
def create_project(payload: ProjectCreate, owner: UUID = Depends(current_owner)):
    return project_store.create_project(owner, payload.title, payload.studio, payload.target_duration_seconds, payload.aspect_ratio)

@router.get("")
def list_projects(owner: UUID = Depends(current_owner)):
    return project_store.list_projects(owner)

@router.get("/{project_id}")
def get_project(project_id: UUID, owner: UUID = Depends(current_owner)):
    project = project_store.get_project(owner, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return project

from app.scene_plan import Screenplay
from app.reference_manifest import ContinuityManifest

@router.post("/screenplay/validate")
def validate_screenplay(payload: Screenplay):
    return {"valid": True, "scene_count": len(payload.scenes), "shot_count": sum(len(scene.shots) for scene in payload.scenes), "duration_seconds": payload.target_duration_seconds}

@router.post("/references/validate")
def validate_references(payload: ContinuityManifest):
    return {"valid": True, "reference_count": len(payload.references)}
