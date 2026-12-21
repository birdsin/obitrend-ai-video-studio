import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from assemble import probe, verify_video_length
from music_mix import orchestrate

def apply(video, music, output, seconds):
    verify_video_length(probe(video), seconds)
    if output.exists():
        raise ValueError("Soundtrack output must be a new file")
    with TemporaryDirectory(prefix="soundtrack-", dir=output.parent) as tempdir:
        root = Path(tempdir)
        voice, mix, candidate = (root / name for name in ("voice.wav", "mix.wav", "movie.mp4"))
        subprocess.run(["ffmpeg","-nostdin","-y","-i",str(video),"-vn","-ac","2","-ar","48000",str(voice)],check=True,timeout=1800)
        orchestrate(music,voice,mix,seconds)
        subprocess.run(["ffmpeg","-nostdin","-n","-i",str(video),"-i",str(mix),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-t",str(seconds),"-movflags","+faststart",str(candidate)],check=True,timeout=1800)
        info = probe(candidate)
        verify_video_length(info, seconds)
        if not any(s["codec_type"] == "audio" for s in info["streams"]) or abs(float(info["format"]["duration"]) - seconds) > 0.1:
            raise ValueError("Soundtrack export does not match the planned runtime")
        candidate.replace(output)


if __name__=="__main__":
    apply(*map(Path,sys.argv[1:4]),float(sys.argv[4]))
