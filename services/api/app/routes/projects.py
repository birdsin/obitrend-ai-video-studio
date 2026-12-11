from uuid import uuid4
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    studio: str = "african_cinema"
    target_duration_seconds: int = Field(default=60, ge=5, le=7200)
    aspect_ratio: str = "16:9"

@router.post("")
def create_project(payload: ProjectCreate):
    # Foundation placeholder: persist to PostgreSQL in the database milestone.
    return {"id": str(uuid4()), "status": "draft", **payload.model_dump()}
