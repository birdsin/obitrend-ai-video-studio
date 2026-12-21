"""Deterministic visual inputs for both Studio generation modes."""
import subprocess

from PIL import Image, ImageOps


def plan_visual_inputs(scenes, *, image_enabled, continuity_enabled):
    """Resolve the single available visual anchor, before any shot renders."""
    result = []
    for scene_number, scene in enumerate(scenes, 1):
        for shot_number, shot in enumerate(scene["shots"], 1):
            label = f"Scene {scene_number}, shot {shot_number}: "
            refs = shot.get("reference_ids", [])
            anchor = shot.get("visual_anchor", "auto")
            if anchor not in {"auto", "previous_frame", "independent"}:
                raise ValueError(label + "Unknown visual anchor")
            if len(refs) > 1:
                raise ValueError(label + "This renderer cannot use multiple visual references")
            if anchor == "previous_frame":
                if shot_number == 1:
                    raise ValueError(label + "A previous-frame continuation needs an earlier shot in the same scene")
                if refs:
                    raise ValueError(label + "A reference image would replace the required previous ending frame")
                if not continuity_enabled or not image_enabled:
                    raise ValueError(label + "Previous-frame image rendering is unavailable")
                result.append("previous_frame")
            elif refs:
                if not image_enabled:
                    raise ValueError(label + "Reference image rendering is unavailable")
                result.append("reference")
            elif anchor == "auto" and shot_number > 1 and continuity_enabled:
                if not image_enabled:
                    raise ValueError(label + "Previous-frame image rendering is unavailable")
                result.append("previous_frame")
            else:
                result.append("text")
    return result


def visual_prompt(shot, reference=None, continuation=False, weather="", location=None):
    action = shot["action"].strip()
    if not action:
        raise ValueError("Shot action must contain visible instructions")
    parts = [action]
    camera = shot.get("camera", "").strip()
    if camera:
        parts.append("Camera: " + camera)
    if location is not None:
        parts.append("Scene location: " + location["name"])
        if location["description"].strip():
            parts.append(location["description"].strip())
    if weather.strip():
        parts.append("Scene weather (keep consistent): " + weather.strip())
    for key, label in (("start_state", "Starting position and route"), ("end_state", "Ending position")):
        state = shot.get(key, "").strip()
        if state:
            parts.append(label + ": " + state)
    if shot.get("timed_direction", "").strip():
        parts.append("Follow these actions in shot-relative seconds, in order; do not skip or replay any:")
        parts.append(shot["timed_direction"].strip())
    if reference is not None:
        name = reference["name"]
        kind = reference["kind"]
        parts.append(f"Image reference ({kind}): {name}. Keep the subject and composition consistent with the supplied image.")
        if reference["locked"]:
            description = reference["description"].strip()
            if description:
                parts.append(description)
            parts.append("Preserve the approved face, wardrobe, props and location where visible. Do not introduce duplicate characters.")
    elif continuation:
        parts.append("Start from the supplied final frame of the previous shot. Continue the action without replaying it or resetting positions.")
    return "\n".join(parts)


def prepare_reference(image, width=832, height=480):
    """Keep the entire composition; never stretch or crop a reference face."""
    return ImageOps.pad(
        ImageOps.exif_transpose(image).convert("RGB"),
        (width, height),
        method=Image.Resampling.LANCZOS,
        color=(0, 0, 0),
    )


def extract_last_frame(video, image):
    """Decode the tail and select its last frame, not the frame at the seek point."""
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.8", "-i", str(video),
         "-map", "0:v:0", "-vf", "reverse", "-frames:v", "1", str(image)],
        check=True, timeout=30,
    )
    if not image.is_file() or image.stat().st_size == 0:
        raise RuntimeError("Continuity frame extraction failed")
