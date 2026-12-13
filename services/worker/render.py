"""Standalone GPU renderer; uses locally provisioned Diffusers model weights."""
import argparse
import os
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--image")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--seconds", type=int, choices=range(1,13), default=5)
    args = p.parse_args()
    import torch
    from diffusers import WanPipeline, WanImageToVideoPipeline
    from diffusers.utils import export_to_video, load_image
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("CUDA BF16 support required")
    steps = int(os.getenv("WAN_INFERENCE_STEPS", "30"))
    if not 15 <= steps <= 50:
        raise ValueError("WAN_INFERENCE_STEPS must be between 15 and 50")
    model = Path(args.model)
    if not model.is_dir():
        raise RuntimeError("Local model weights required")
    cls = WanImageToVideoPipeline if args.image else WanPipeline
    pipe = cls.from_pretrained(str(model), torch_dtype=torch.bfloat16, local_files_only=True)
    pipe.enable_model_cpu_offload()
    if os.getenv("WAN_VAE_TILING", "true") == "true":
        enable_tiling = getattr(pipe.vae, "enable_tiling", None)
        if callable(enable_tiling):
            enable_tiling()
    kwargs = dict(prompt=args.prompt, height=480, width=832, num_frames=4 * ((args.seconds * 16 + 3) // 4) + 1,
                  num_inference_steps=steps, generator=torch.Generator(device="cuda").manual_seed(args.seed))
    if args.image:
        kwargs["image"] = load_image(args.image).resize((832,480))
    with torch.inference_mode():
        frames = pipe(**kwargs).frames[0]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, str(output), fps=16)

if __name__ == "__main__":
    main()
