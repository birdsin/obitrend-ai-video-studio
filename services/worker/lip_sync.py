"""Adapter for an operator-installed, licensed offline lip-sync backend.
Backend contract: executable --video INPUT --audio WAV --output MP4.
"""
import json
import os
import subprocess
from pathlib import Path

def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],timeout=30))

def synchronize(video: Path, audio: Path, output: Path):
    if os.getenv("ENABLE_LIP_SYNC") != "true":
        raise RuntimeError("Lip-sync is disabled")
    backend = Path(os.environ["LIP_SYNC_EXECUTABLE"])
    if not backend.is_absolute() or not backend.is_file() or not os.access(backend,os.X_OK):
        raise RuntimeError("Configured executable unavailable")
    if output.resolve() in (video.resolve(),audio.resolve()) or output.exists():
        raise ValueError("Output must be a new file")
    source = probe(video)
    try:
        subprocess.run([str(backend),"--video",str(video),"--audio",str(audio),"--output",str(output)],check=True,timeout=1800)
        result = probe(output)
        a = next(s for s in source["streams"] if s["codec_type"]=="video")
        b = next(s for s in result["streams"] if s["codec_type"]=="video")
        if (a["width"],a["height"]) != (b["width"],b["height"]):
            raise RuntimeError("Lip-sync changed video dimensions")
        if abs(float(source["format"]["duration"])-float(result["format"]["duration"])) > 0.1:
            raise RuntimeError("Lip-sync changed shot duration")
        if not any(s["codec_type"]=="audio" for s in result["streams"]):
            raise RuntimeError("Missing synchronized audio")
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return output
