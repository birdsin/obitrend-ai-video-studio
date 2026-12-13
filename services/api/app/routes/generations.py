import os
import tempfile
from threading import BoundedSemaphore
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from anyio import fail_after
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, StringConstraints
from app.auth import current_owner
from app.project_store import get_project
from app import clip_import, render_store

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


import_slots = BoundedSemaphore(2)


@router.post("/import", status_code=201)
async def import_generation(
    project_id: UUID, request: Request,
    trim_start_ms: Annotated[int, Query(ge=0, le=clip_import.MAX_START_MS)] = 0,
    duration_seconds: Literal["5", "10"] = "5",
    keep_source_audio: bool = False,
    owner: UUID = Depends(current_owner),
):
    project = await run_in_threadpool(get_project, owner, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    if project["aspect_ratio"] not in {"16:9", "9:16"}:
        raise HTTPException(422, "MP4 import needs a 16:9 or 9:16 project")
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if os.getenv("ENABLE_MP4_IMPORT", "").lower() != "true" or not root:
        raise HTTPException(503, "MP4 import is not enabled on this server")
    if not import_slots.acquire(blocking=False):
        raise HTTPException(429, "MP4 imports are busy. Try again shortly")
    try:
        upload_dir = Path(root) / "renders"
        upload_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".import-", dir=upload_dir) as staging:
            source = Path(staging) / "source.mp4"
            size = 0
            with source.open("wb") as upload, fail_after(90):
                async for part in request.stream():
                    size += len(part)
                    if size > clip_import.MAX_BYTES:
                        raise HTTPException(413, "Choose an MP4 up to 20 MiB")
                    await run_in_threadpool(upload.write, part)
            return await run_in_threadpool(
                clip_import.save, source, upload_dir, owner, project_id, project["aspect_ratio"], trim_start_ms,
                int(duration_seconds), keep_source_audio,
            )
    except TimeoutError as exc:
        raise HTTPException(408, "The upload took too long. Try again with a smaller MP4") from exc
    except render_store.RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc
    finally:
        import_slots.release()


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


@router.get("/{job_id}/source-audio")
def get_source_audio(job_id: UUID, owner: UUID = Depends(current_owner)):
    job = render_store.get_job(owner, job_id)
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not job or job["status"] != "completed" or not job["has_source_audio"] or not root:
        raise HTTPException(404, "Retained audio not found")
    path = Path(root) / "renders" / f"{job_id}.wav"
    if not path.is_file():
        raise HTTPException(404, "Retained audio not found")
    return FileResponse(path, media_type="audio/wav",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
