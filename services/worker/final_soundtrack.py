import sys
import subprocess
from pathlib import Path
from music_mix import orchestrate

def apply(video, music, output, seconds):
    voice = output.with_suffix(".voice.wav")
    mix = output.with_suffix(".mix.wav")
    try:
        subprocess.run(["ffmpeg","-nostdin","-y","-i",str(video),"-vn","-ac","2","-ar","48000",str(voice)],check=True,timeout=1800)
        orchestrate(music,voice,mix,seconds)
        subprocess.run(["ffmpeg","-nostdin","-n","-i",str(video),"-i",str(mix),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-t",str(seconds),"-movflags","+faststart",str(output)],check=True,timeout=1800)
    finally:
        voice.unlink(missing_ok=True)
        mix.unlink(missing_ok=True)

if __name__=="__main__":
    apply(*map(Path,sys.argv[1:4]),float(sys.argv[4]))
