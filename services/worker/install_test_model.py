"""Download public model weights into an existing free test environment."""
import argparse
import os
import shutil
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True)
    parser.add_argument("--revision", required=True, help="Verified model repository commit SHA")
    parser.add_argument("--allow-download", action="store_true")
    args = parser.parse_args()
    if not args.allow_download:
        parser.error("Explicit download approval required; network usage may incur charges")
    if len(args.revision)!=40 or any(c not in "0123456789abcdef" for c in args.revision):
        parser.error("Use a pinned 40-character commit SHA")
    import torch
    if not torch.cuda.is_available() or (torch.cuda.get_device_capability()[0] < 8 and os.getenv("WAN_EXPERIMENTAL_FP16") != "true"):
        raise SystemExit("Compatible CUDA BF16 GPU required before download")
    target = Path(args.destination).expanduser().resolve()
    target.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(target).free < 30*1024**3:
        raise SystemExit("At least 30 GiB free disk required for this test")
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id="Wan-AI/Wan2.1-T2V-1.3B-Diffusers",
                      revision=args.revision,local_dir=str(target),token=False)
    if not (target/"model_index.json").is_file():
        raise SystemExit("Missing Diffusers model manifest")
    print("Model downloaded:",target)
    print("Set WAN_T2V_MODEL to this directory and run smoke_render.py")

if __name__ == "__main__":
    main()
