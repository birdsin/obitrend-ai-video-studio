import os
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app import cut_draft_store, export_store
from app.auth import current_owner
from app.clip_timing import MAX_CUT_CLIPS, MAX_CUT_SECONDS
from app.project_store import get_project
from app.render_store import RenderError

router = APIRouter(prefix="/exports", tags=["exports"])


class AudioLayer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    soundtrack_id: UUID
    kind: Literal["music", "dialogue", "effect"] = "music"
    start_ms: int = Field(ge=0, lt=MAX_CUT_SECONDS * 1000, strict=True)
    volume_percent: int = Field(ge=0, le=100, strict=True)


class ExportRequest(BaseModel):
    project_id: UUID
    clip_ids: list[UUID] = Field(min_length=1, max_length=MAX_CUT_CLIPS)
    soundtrack_id: UUID | None = None
    audio_start_ms: int = Field(default=0, ge=0, lt=MAX_CUT_SECONDS * 1000, strict=True)
    audio_volume_percent: int = Field(default=100, ge=0, le=100, strict=True)
    audio_layers: list[AudioLayer] = Field(default_factory=list, max_length=4)


class CutDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=0, lt=2147483647, strict=True)
    clip_ids: list[UUID] = Field(max_length=MAX_CUT_CLIPS)
    audio_layers: list[AudioLayer] = Field(default_factory=list, max_length=4)


@router.get("/draft")
def get_cut_draft(project_id: UUID, owner: UUID = Depends(current_owner)):
    try:
        return cut_draft_store.get(owner, project_id)
    except RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@router.put("/draft")
def save_cut_draft(project_id: UUID, payload: CutDraftRequest, owner: UUID = Depends(current_owner)):
    try:
        return cut_draft_store.save(owner, project_id, payload.revision, payload.clip_ids,
                                    [layer.model_dump(mode="json") for layer in payload.audio_layers])
    except RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@router.post("", status_code=202)
def start_export(payload: ExportRequest, owner: UUID = Depends(current_owner)):
    if os.getenv("ENABLE_CPU_EXPORT", "") != "true":
        raise HTTPException(503, "The CPU export worker is not enabled")
    try:
        return export_store.enqueue(owner, payload.project_id, payload.clip_ids,
                                    payload.soundtrack_id, payload.audio_start_ms, payload.audio_volume_percent,
                                    [layer.model_dump(mode="json") for layer in payload.audio_layers])
    except RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@router.get("")
def exports(project_id: UUID, owner: UUID = Depends(current_owner)):
    if not get_project(owner, project_id):
        raise HTTPException(404, "Project not found")
    return export_store.list_exports(owner, project_id)


@router.get("/{export_id}/download")
def download(export_id: UUID, owner: UUID = Depends(current_owner)):
    job = export_store.get(owner, export_id)
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not job or job["status"] != "completed" or not root:
        raise HTTPException(404, "Completed export not found")
    path = Path(root) / "exports" / f"{export_id}.mp4"
    if not path.is_file():
        raise HTTPException(404, "Completed export not found")
    return FileResponse(path, filename=f"obitrend-cut-{export_id}.mp4", media_type="video/mp4",
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
