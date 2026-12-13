import os
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app import soundtrack_store
from app.auth import current_owner
from app.project_store import get_project
from app.render_store import RenderError

router = APIRouter(prefix="/projects", tags=["soundtracks"])


@router.get("/{project_id}/soundtracks")
def list_soundtracks(project_id: UUID, owner: UUID = Depends(current_owner)):
    if not get_project(owner, project_id):
        raise HTTPException(404, "Project not found")
    return soundtrack_store.list_soundtracks(project_id, owner)


@router.post("/{project_id}/soundtracks", status_code=201)
async def upload_soundtrack(
    project_id: UUID, request: Request, name: Annotated[str, Query(max_length=120)],
    owner: UUID = Depends(current_owner),
):
    name = name.strip()
    if not name:
        raise HTTPException(422, "Give the soundtrack a name")
    if not await run_in_threadpool(get_project, owner, project_id):
        raise HTTPException(404, "Project not found")
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not root:
        raise HTTPException(503, "Private media storage is not configured")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > soundtrack_store.MAX_BYTES:
            raise HTTPException(413, "Choose a WAV file up to 8 MB")
        data.extend(chunk)
    try:
        return await run_in_threadpool(soundtrack_store.store, project_id, owner, name, bytes(data), Path(root))
    except RenderError as exc:
        raise HTTPException(exc.code, str(exc)) from exc


@router.get("/{project_id}/soundtracks/{soundtrack_id}")
def download_soundtrack(project_id: UUID, soundtrack_id: UUID, owner: UUID = Depends(current_owner)):
    track = soundtrack_store.get_soundtrack(project_id, owner, soundtrack_id)
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not track or not root:
        raise HTTPException(404, "Soundtrack not found")
    path = Path(root) / "soundtracks" / f"{soundtrack_id}.wav"
    if not path.is_file():
        raise HTTPException(404, "Soundtrack not found")
    return FileResponse(path, media_type="audio/wav", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })
