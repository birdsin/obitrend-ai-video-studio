"""Mix licensed local sound assets and dialogue into a timed stereo soundtrack."""
from dataclasses import dataclass
from pathlib import Path
import math
import subprocess

@dataclass(frozen=True)
class Cue:
    asset: str
    start: float
    duration: float
    gain_db: float = -12

def mix(root: Path, cues: list[Cue], seconds: float, output: Path):
    if not math.isfinite(seconds) or not 0 < seconds <= 7200 or len(cues)>128:
        raise ValueError("Invalid soundtrack length or cue count")
    root = root.resolve(strict=True)
    if output.exists():
        raise ValueError("Output must be a new file")
    cmd = ["ffmpeg","-nostdin","-n","-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
    filters = [f"[0:a]atrim=duration={seconds}[base]"]
    labels = ["[base]"]
    for i,c in enumerate(cues,1):
        if not all(math.isfinite(v) for v in (c.start,c.duration,c.gain_db)) or not (0<=c.start<seconds and 0<c.duration<=seconds-c.start and -60<=c.gain_db<=0):
            raise ValueError("Invalid sound cue")
        asset = (root/c.asset).resolve(strict=True)
        if not asset.is_relative_to(root) or not asset.is_file() or asset.suffix.lower() not in {".wav",".mp3",".flac",".ogg"}:
            raise ValueError("Invalid local audio asset")
        cmd += ["-i",str(asset)]
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={c.duration},asetpts=PTS-STARTPTS,volume={c.gain_db}dB,adelay={round(c.start*1000)}:all=1[c{i}]")
        labels.append(f"[c{i}]")
    filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=0.95[out]")
    try:
        subprocess.run(cmd+["-filter_complex",";".join(filters),"-map","[out]","-t",str(seconds),"-c:a","pcm_s16le","-f","wav",str(output)],check=True,timeout=1800)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return output
