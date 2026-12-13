import os
from io import BytesIO
from uuid import UUID, uuid4
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from PIL import Image, UnidentifiedImageError
from app.auth import current_owner
from app.project_store import connect, get_project

router = APIRouter(prefix="/projects", tags=["media"])
MAX_BYTES = 10 * 1024 * 1024

@router.post("/{project_id}/media")
async def upload(project_id: UUID, request: Request, owner: UUID = Depends(current_owner)):
    if not await run_in_threadpool(get_project, owner, project_id):
        raise HTTPException(404, "Project not found")
    root = os.getenv("PRIVATE_MEDIA_ROOT")
    if not root:
        raise HTTPException(503, "Media storage not configured")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Image exceeds 10 MB")
        data.extend(chunk)
    return await run_in_threadpool(store_image, project_id, owner, root, data)


def store_image(project_id: UUID, owner: UUID, root: str, data: bytearray):
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "n_frames", 1) != 1:
                raise HTTPException(413, "Use a single image up to 16 megapixels")
            mime = Image.MIME[image.format]
            image.verify()
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as image:
            image.load()
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Image dimensions exceed the limit") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise HTTPException(415, "Use a valid PNG or JPEG image") from exc
    asset = uuid4()
    key = str(asset)
    path = Path(root) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with connect() as conn:
            if not conn.execute(
                "SELECT id FROM projects WHERE id=%s AND owner_id=%s FOR UPDATE",
                (project_id, owner),
            ).fetchone():
                raise HTTPException(404, "Project not found")
            quota = conn.execute(
                """SELECT count(*) AS files, coalesce(sum(size_bytes),0) AS bytes
                   FROM media_assets WHERE project_id=%s AND owner_id=%s""",
                (project_id, owner),
            ).fetchone()
            if quota["files"] >= 250 or quota["bytes"] + len(data) > 500 * 1024 * 1024:
                raise HTTPException(413, "Project media limit reached")
            with path.open("xb") as f:
                created = True
                f.write(data)
            conn.execute(
                """INSERT INTO media_assets (id, project_id, owner_id, object_key, mime_type, size_bytes)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (asset, project_id, owner, key, mime, len(data)),
            )
    except Exception:
        if created:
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
