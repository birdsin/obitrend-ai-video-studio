from pathlib import Path
import subprocess
from speech import synthesize

def render_dialogue(video: Path, text: str, model: Path, output: Path, seconds: int, offset: float = 0):
    if not 1 <= seconds <= 60 or not 0 <= offset < seconds:
        raise ValueError("Invalid dialogue timing")
    if video.resolve() == output.resolve():
        raise ValueError("Output must differ from source")
    wav = output.with_suffix(".dialogue.wav")
    try:
        length = synthesize(text, model, wav)
        if length + offset > seconds:
            raise ValueError("Dialogue exceeds shot duration; shorten dialogue or extend shot")
        delay = round(offset * 1000)
        subprocess.run(["ffmpeg","-nostdin","-y","-i",str(video),"-i",str(wav),
            "-map","0:v:0","-map","1:a:0","-af",f"adelay={delay}:all=1,apad",
            "-c:v","copy","-c:a","aac","-ar","48000","-t",str(seconds),
            "-movflags","+faststart",str(output)],check=True)
    finally:
        wav.unlink(missing_ok=True)
    return output
