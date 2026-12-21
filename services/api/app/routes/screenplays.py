from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb
from app.auth import current_owner
from app.project_store import connect
from app.scene_plan import Screenplay

router = APIRouter(prefix="/projects", tags=["screenplays"])

class SaveRequest(BaseModel):
    screenplay: Screenplay
    expected_revision: int = Field(ge=0)

@router.put("/{project_id}/screenplay")
def save(project_id: UUID, payload: SaveRequest, owner: UUID = Depends(current_owner)):
    doc = payload.screenplay
    if doc.project_id != project_id:
        raise HTTPException(422, "Project mismatch")
    with connect() as conn:
        project = conn.execute("SELECT * FROM projects WHERE id=%s AND owner_id=%s FOR UPDATE", (project_id, owner)).fetchone()
        if not project:
            raise HTTPException(404, "Project not found")
        if doc.target_duration_seconds != project["target_duration_seconds"] or doc.aspect_ratio != project["aspect_ratio"]:
            raise HTTPException(422, "Screenplay format or duration differs from project")
        refs = {r for scene in doc.scenes for shot in scene.shots for r in shot.reference_ids}
        allowed = {r["asset_id"] for r in conn.execute("SELECT asset_id FROM project_references WHERE project_id=%s AND owner_id=%s", (project_id, owner)).fetchall()}
        if not refs.issubset(allowed):
            raise HTTPException(422, "Unknown project reference")
        scene_locations = {scene.location_id for scene in doc.scenes if scene.location_id}
        if scene_locations:
            allowed_locations = {r["asset_id"] for r in conn.execute(
                """SELECT asset_id FROM project_references
                   WHERE project_id=%s AND owner_id=%s AND kind='location'""",
                (project_id, owner),
            ).fetchall()}
            if not scene_locations.issubset(allowed_locations):
                raise HTTPException(422, "Unknown project location reference")
        speakers = {shot.speaker_id for scene in doc.scenes for shot in scene.shots if shot.speaker_id}
        characters = {r["id"] for r in conn.execute("SELECT id FROM project_references WHERE project_id=%s AND owner_id=%s AND kind='character'", (project_id, owner)).fetchall()}
        if not speakers.issubset(characters):
            raise HTTPException(422, "Unknown project character speaker")
        old = conn.execute("SELECT revision FROM screenplays WHERE project_id=%s AND owner_id=%s", (project_id, owner)).fetchone()
        revision = old["revision"] if old else 0
        if revision != payload.expected_revision:
            raise HTTPException(409, "Screenplay changed; reload before saving")
        row = conn.execute("""INSERT INTO screenplays (project_id, owner_id, document, revision)
            VALUES (%s,%s,%s,%s) ON CONFLICT (project_id) DO UPDATE SET
            document=EXCLUDED.document, revision=EXCLUDED.revision, updated_at=now()
            RETURNING revision, updated_at""", (project_id, owner, Jsonb(doc.model_dump(mode="json")), revision+1)).fetchone()
        return row

@router.get("/{project_id}/screenplay")
def load(project_id: UUID, owner: UUID = Depends(current_owner)):
    with connect() as conn:
        row = conn.execute("SELECT document, revision, updated_at FROM screenplays WHERE project_id=%s AND owner_id=%s", (project_id, owner)).fetchone()
    if not row:
        raise HTTPException(404, "Screenplay not found")
    return row
