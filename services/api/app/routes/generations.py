from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/generations", tags=["generations"])

class GenerationRequest(BaseModel):
    project_id: str
    prompt: str = Field(min_length=1, max_length=12000)
    duration_seconds: int = Field(default=5, ge=1, le=60)
    aspect_ratio: str = "16:9"
    resolution: str = "720p"
    model_id: str | None = None

@router.post("")
def create_generation(payload: GenerationRequest):
    # Intentionally does not fake a render. A licensed, self-hosted GPU worker
    # must be registered and healthy before this endpoint enqueues real work.
    raise HTTPException(
        status_code=503,
        detail="No self-hosted generation worker is configured yet. No credits were charged."
    )

@router.get("/{job_id}")
def get_generation(job_id: str):
    return {"id": job_id, "status": "not_found_or_not_connected"}
