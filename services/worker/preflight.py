import argparse
import os
import shutil
from pathlib import Path
import torch

def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--text-only', action='store_true')
    modes.add_argument('--image-only', action='store_true')
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU unavailable")
    if torch.cuda.get_device_capability()[0] < 8 and os.getenv("WAN_EXPERIMENTAL_FP16") != "true":
        raise SystemExit("GPU lacks required BF16 support")
    keys = ("WAN_T2V_MODEL",) if args.text_only else ("WAN_I2V_MODEL",) if args.image_only else ("WAN_T2V_MODEL", "WAN_I2V_MODEL")
    for key in keys:
        value = os.getenv(key)
        if not value or not (Path(value) / "model_index.json").is_file():
            raise SystemExit(f"{key}: local Diffusers model required")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise SystemExit("FFmpeg and FFprobe required")
    print("GPU:", torch.cuda.get_device_name(0))
    print("VRAM GiB:", round(torch.cuda.get_device_properties(0).total_memory / 2**30, 2))
    print("Basic preflight passed; actual model inference must still be tested.")

if __name__ == "__main__":
    main()
