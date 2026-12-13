import os
from uuid import UUID, uuid4
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from app.auth import current_owner
from app.project_store import connect, get_project

router = APIRouter(prefix="/projects", tags=["media"])
MAX_BYTES = 10 * 1024 * 1024

@router.post("/{project_id}/media")
async def upload(project_id: UUID, request: Request, owner: UUID = Depends(current_owner)):
    if not get_project(owner, project_id):
        raise HTTPException(404, "Project not found")
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not root:
        raise HTTPException(503, "Media storage not configured")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Image exceeds 10 MB")
        data.extend(chunk)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    else:
        raise HTTPException(415, "Only PNG and JPEG references supported")
    asset = uuid4()
    key = str(asset)
    path = Path(root) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as f:
            f.write(data)
        with connect() as conn:
            conn.execute("INSERT INTO media_assets (id, project_id, owner_id, object_key, mime_type, size_bytes) VALUES (%s,%s,%s,%s,%s,%s)", (asset, project_id, owner, key, mime, len(data)))
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {"id": asset, "mime_type": mime, "size_bytes": len(data)}

@router.get("/{project_id}/media/{asset_id}")
def download(project_id: UUID, asset_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("SELECT mime_type FROM media_assets WHERE id=%s AND project_id=%s AND owner_id=%s", (asset_id, project_id, owner)).fetchone()
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not row or not root or not (Path(root) / str(asset_id)).is_file():
        raise HTTPException(404, "Media not found")
    return FileResponse(Path(root) / str(asset_id), media_type=row["mime_type"], headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
