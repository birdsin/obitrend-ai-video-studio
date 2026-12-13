from uuid import UUID
from typing import Literal
from app.auth import current_owner
from app.clip_timing import MAX_CUT_CLIPS, MAX_CUT_SECONDS, clip_lengths
from app.scene_plan import Screenplay
from app.subtitles import SubtitleTimeline, render_srt
from app.reference_manifest import ContinuityManifest, Reference
from app import project_store
from dataclasses import asdict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from app.film_planner import plan_shots

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    studio: Literal["african_cinema", "animation", "international", "football", "commercial", "image_to_video"] = "african_cinema"
    prompt: str = Field(default="", max_length=12000)
    target_duration_seconds: int = Field(default=60, ge=5, le=7200)
    aspect_ratio: Literal["16:9", "9:16", "1:1", "4:5"] = "16:9"

class PlanRequest(BaseModel):
    duration_seconds: int = Field(ge=5, le=7200)
    shot_seconds: int = Field(default=12, ge=1, le=60)

@router.post("/plan")
def create_plan(payload: PlanRequest):
    shots = plan_shots(payload.duration_seconds, payload.shot_seconds)
    return {"duration_seconds": payload.duration_seconds, "shots": [asdict(s) for s in shots]}

@router.post("")
def create_project(payload: ProjectCreate, owner: UUID = Depends(current_owner)):
    return project_store.create_project(owner, payload.title, payload.studio, payload.target_duration_seconds, payload.aspect_ratio, payload.prompt)

@router.get("")
def list_projects(owner: UUID = Depends(current_owner)):
    return project_store.list_projects(owner)

@router.get("/{project_id}")
def get_project(project_id: UUID, owner: UUID = Depends(current_owner)):
    project = project_store.get_project(owner, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return project


@router.post("/screenplay/validate")
def validate_screenplay(payload: Screenplay):
    return {"valid": True, "scene_count": len(payload.scenes), "shot_count": sum(len(scene.shots) for scene in payload.scenes), "duration_seconds": payload.target_duration_seconds}

@router.post("/references/validate")
def validate_references(payload: ContinuityManifest):
    return {"valid": True, "reference_count": len(payload.references)}


@router.get("/{project_id}/references")
def list_references(project_id: UUID, owner: UUID = Depends(current_owner)):
    if not project_store.get_project(owner, project_id):
        raise HTTPException(404, "Project not found")
    return project_store.list_references(owner, project_id)


@router.post("/{project_id}/references", status_code=201)
def register_reference(project_id: UUID, payload: Reference, owner: UUID = Depends(current_owner)):
    try:
        reference = project_store.create_reference(owner, project_id, payload)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if reference is None:
        raise HTTPException(404, "Project not found")
    return reference


@router.put("/{project_id}/screenplay")
def save_screenplay(project_id: UUID, payload: Screenplay, owner: UUID = Depends(current_owner)):
    try:
        saved = project_store.save_screenplay(owner, project_id, payload)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if not saved:
        raise HTTPException(404, "Project not found")
    return {"saved": True}


def saved_preview(owner, project, screenplay):
    shots = [shot for scene in screenplay["scenes"] for shot in scene["shots"]]
    selected = [shot["clip_id"] for shot in shots if shot.get("clip_id")]
    with project_store.connect() as conn:
        lengths = clip_lengths(conn, owner, project["id"], project["aspect_ratio"], selected)
    available = [id_ for id_ in selected if id_ in lengths]
    return {
        "clip_ids": available,
        "clip_lengths": lengths,
        "missing_shots": len(shots) - len(available),
        "planned_seconds": screenplay["target_duration_seconds"],
        "preview_seconds": sum(lengths[id_] for id_ in available),
    }


@router.get("/{project_id}/preview-order")
def preview_order(project_id: UUID, owner: UUID = Depends(current_owner)):
    project = project_store.get_project(owner, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    screenplay = project.get("screenplay")
    if not screenplay:
        raise HTTPException(409, "Save a screenplay before loading its preview order")
    return saved_preview(owner, project, screenplay)


@router.get("/{project_id}/subtitles.srt", response_class=Response)
def download_subtitles(
    project_id: UUID, timeline: SubtitleTimeline = "screenplay", owner: UUID = Depends(current_owner)
):
    project = project_store.get_project(owner, project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    screenplay = project.get("screenplay")
    if not screenplay:
        raise HTTPException(409, "Save a screenplay before exporting subtitles")
    lengths = None
    if timeline == "preview":
        preview = saved_preview(owner, project, screenplay)
        if not preview["clip_ids"]:
            raise HTTPException(409, "Assign and save preview clips before exporting preview subtitles")
        if len(preview["clip_ids"]) > MAX_CUT_CLIPS or preview["preview_seconds"] > MAX_CUT_SECONDS:
            raise HTTPException(409, f"Preview subtitles support up to {MAX_CUT_CLIPS} clips and {MAX_CUT_SECONDS} seconds")
        lengths = preview["clip_lengths"]
    content = render_srt(screenplay, timeline, lengths)
    if not content:
        raise HTTPException(409, "No saved dialogue on this timeline")
    return Response(content, media_type="text/plain; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="obitrend-{project_id}-{timeline}.srt"',
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })
