"""Resolve explicit character voice assignments from a trusted local registry."""
import json
from pathlib import Path
from uuid import UUID

def resolve_voice(registry: Path, root: Path, project_id: str, character_id: str) -> Path:
    project_id = str(UUID(str(project_id)))
    character_id = str(UUID(str(character_id)))
    data = json.loads(registry.read_text(encoding="utf-8"))
    assignment = data.get(project_id, {}).get(character_id)
    if not isinstance(assignment, str) or not assignment:
        raise ValueError("Character has no assigned voice")
    root = root.resolve(strict=True)
    model = (root / assignment).resolve(strict=True)
    if not model.is_relative_to(root) or model.suffix != ".onnx" or not model.is_file():
        raise ValueError("Invalid voice model")
    config = Path(str(model) + ".json").resolve(strict=True)
    if not config.is_relative_to(root) or not config.is_file():
        raise ValueError("Invalid voice configuration")
    return model
