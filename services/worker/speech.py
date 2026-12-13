"""Render speech using locally installed Piper and licensed local voice weights."""
import argparse
import subprocess
from pathlib import Path
import wave

def synthesize(text: str, model: Path, output: Path):
    if not text.strip() or len(text)>4000:
        raise ValueError("Dialogue must contain 1–4000 characters")
    if not model.is_file() or not Path(str(model)+".json").is_file():
        raise RuntimeError("Local voice model and configuration required")
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["piper","--model",str(model),"--output_file",str(output)],
                   input=text, text=True, check=True, timeout=180)
    with wave.open(str(output),"rb") as audio:
        duration=audio.getnframes()/audio.getframerate()
        if duration<=0:
            raise RuntimeError("Empty speech output")
        return duration

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--text",required=True)
    args=parser.parse_args()
    print(synthesize(args.text,args.model,args.output))
