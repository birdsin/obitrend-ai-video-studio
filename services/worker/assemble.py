import subprocess
import json
from pathlib import Path
from fractions import Fraction

FORMATS = {"16:9": (1280,720), "9:16": (720,1280), "1:1": (720,720), "4:5": (720,900)}

def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)]))

def verify_video_length(info, seconds):
    video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), None)
    if video is None:
        raise ValueError("No video stream")
    try:
        frame_count = int(video["nb_frames"])
        video_seconds = int(video["duration_ts"]) * Fraction(video["time_base"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("Cannot verify video frame count or duration") from exc
    if frame_count != seconds * 24 or video_seconds != seconds:
        raise ValueError("Video frames or duration do not match the planned runtime")
    return video

def assemble(clips, durations, ratio, output):
    if not clips or len(clips)!=len(durations) or ratio not in FORMATS:
        raise ValueError("Invalid assembly plan")
    output=Path(output).resolve()
    w,h=FORMATS[ratio]
    normalized=[]
    for i,(clip,duration) in enumerate(zip(clips,durations)):
        if not isinstance(duration,int) or not 1<=duration<=60:
            raise ValueError("Invalid shot duration")
        info=probe(clip)
        if float(info["format"]["duration"]) < duration-0.05:
            raise ValueError("Rendered clip shorter than planned shot")
        dest=output.parent/f"normalized-{i:05d}.mp4"
        vf=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
        has_audio=any(s["codec_type"]=="audio" for s in info["streams"])
        inputs=["-i",str(clip)]
        if not has_audio:
            inputs+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        subprocess.run(["ffmpeg","-nostdin","-y",*inputs,"-map","0:v:0","-map","0:a:0" if has_audio else "1:a:0","-af","aresample=48000,apad","-ac","2","-c:a","aac","-b:a","192k","-vf",vf,"-t",str(duration),"-c:v","libx264","-pix_fmt","yuv420p",str(dest)],check=True)
        try:
            verify_video_length(probe(dest), duration)
        except ValueError as exc:
            raise ValueError(f"Shot {i+1}: {exc}") from exc
        normalized.append(dest)
    manifest=output.parent/"concat.txt"
    # Container durations can include AAC padding. Do not let it move picture cuts.
    manifest.write_text("".join(f"file '{p.name}'\nduration {duration}\n"
                                for p, duration in zip(normalized, durations)))
    subprocess.run(["ffmpeg","-nostdin","-y","-f","concat","-safe","1","-i",str(manifest),"-c","copy","-movflags","+faststart",str(output)],check=True)
    info=probe(output)
    try:
        video=verify_video_length(info, sum(durations))
    except ValueError as exc:
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Final movie validation failed: {exc}") from exc
    if not any(s["codec_type"]=="audio" for s in info["streams"]) or (video["width"],video["height"])!=(w,h) or abs(float(info["format"]["duration"])-sum(durations))>0.1:
        output.unlink(missing_ok=True)
        raise RuntimeError("Final movie validation failed")
    return output
