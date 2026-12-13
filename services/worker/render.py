"""Standalone GPU renderer; uses locally provisioned Diffusers model weights."""
import argparse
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
    model = Path(args.model)
    if not model.is_dir():
        raise RuntimeError("Local model weights required")
    cls = WanImageToVideoPipeline if args.image else WanPipeline
    pipe = cls.from_pretrained(str(model), torch_dtype=torch.bfloat16, local_files_only=True)
    pipe.enable_model_cpu_offload()
    kwargs = dict(prompt=args.prompt, height=480, width=832, num_frames=4 * ((args.seconds * 16 + 3) // 4) + 1,
                  num_inference_steps=30, generator=torch.Generator(device="cuda").manual_seed(args.seed))
    if args.image:
        kwargs["image"] = load_image(args.image).resize((832,480))
    frames = pipe(**kwargs).frames[0]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, str(output), fps=16)

if __name__ == "__main__":
    main()
