"""Deterministic visual inputs for both Studio generation modes."""
import subprocess

from PIL import Image, ImageOps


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
