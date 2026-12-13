"""Offline soundtrack orchestration using licensed music and speech stems."""
import math
import subprocess
from pathlib import Path

def orchestrate(music: Path, dialogue: Path, output: Path, seconds: float):
    if not math.isfinite(seconds) or not 0 < seconds <= 7200:
        raise ValueError("Invalid soundtrack duration")
    if output.exists() or output.resolve() in (music.resolve(),dialogue.resolve()):
        raise ValueError("Output must be a new file")
    if not music.is_file() or not dialogue.is_file():
        raise ValueError("Missing audio stem")
    fade = min(2.0, seconds / 4)
    graph = (
        f"[0:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={seconds},asetpts=PTS-STARTPTS,volume=0.25,afade=t=in:d={fade},afade=t=out:st={seconds-fade}:d={fade}[music];"
        f"[1:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={seconds},asetpts=PTS-STARTPTS,asplit=2[voice][key];"
        "[music][key]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=500[ducked];"
        "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]"
    )
    try:
        subprocess.run(["ffmpeg","-nostdin","-n","-stream_loop","-1","-i",str(music),"-i",str(dialogue),
            "-filter_complex",graph,"-map","[out]","-t",str(seconds),"-c:a","pcm_s16le","-f","wav",str(output)],check=True,timeout=1800)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return output
