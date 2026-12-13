import os
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints
from app.auth import current_owner
from app.project_store import get_project
from app import render_store

router = APIRouter(prefix="/generations", tags=["generations"])


class GenerationRequest(BaseModel):
    project_id: UUID
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
    duration_seconds: Literal[5] = 5
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    model_id: Literal["wan2.2-ti2v-5b"] = "wan2.2-ti2v-5b"
    image_asset_id: UUID | None = None


@router.post("", status_code=202)
def create_generation(
    payload: GenerationRequest,
    request_id: UUID = Header(alias="Idempotency-Key"),
    owner: UUID = Depends(current_owner),
):
    try:
        enabled = os.getenv("ENABLE_SELF_HOSTED_RENDER", "").lower() == "true"
        return render_store.enqueue(owner, payload, request_id, enabled)
    except render_store.RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@router.get("")
def list_generations(project_id: UUID, owner: UUID = Depends(current_owner)):
    if not get_project(owner, project_id):
        raise HTTPException(404, "Project not found")
    return render_store.list_jobs(owner, project_id)


@router.get("/{job_id}")
def get_generation(job_id: UUID, owner: UUID = Depends(current_owner)):
    job = render_store.get_job(owner, job_id)
    if not job:
        raise HTTPException(404, "Render not found")
    return job


@router.get("/{job_id}/download")
def download_generation(job_id: UUID, owner: UUID = Depends(current_owner)):
    job = render_store.get_job(owner, job_id)
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not job or job["status"] != "completed" or not root:
        raise HTTPException(404, "Completed render not found")
    path = Path(root) / "renders" / f"{job_id}.mp4"
    if not path.is_file():
        raise HTTPException(404, "Completed render not found")
    return FileResponse(path, filename=f"obitrend-{job_id}.mp4", media_type="video/mp4",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
