from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException
from app.auth import current_owner
from app.project_store import connect
from app.reference_manifest import Reference

router = APIRouter(prefix="/projects", tags=["references"])

@router.post("/{project_id}/references", status_code=201)
def add_reference(project_id: UUID, payload: Reference, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute(
            """INSERT INTO project_references
               (id, project_id, owner_id, asset_id, kind, name, description, locked)
               SELECT %s, project_id, owner_id, id, %s, %s, %s, %s
               FROM media_assets WHERE id=%s AND project_id=%s AND owner_id=%s
               ON CONFLICT (project_id, asset_id) DO NOTHING RETURNING *""",
            (uuid4(), payload.kind, payload.name, payload.description, payload.locked,
             payload.asset_id, project_id, owner),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "Asset unavailable or already registered")
        return row

@router.get("/{project_id}/references")
def list_references(project_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        return conn.execute(
            """SELECT id, asset_id, kind, name, description, locked
               FROM project_references WHERE project_id=%s AND owner_id=%s
               ORDER BY kind, name, id LIMIT 200""", (project_id, owner)
        ).fetchall()
