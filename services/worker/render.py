"""Standalone GPU renderer; uses locally provisioned Diffusers model weights."""
import argparse
import os
import time
import json
from pathlib import Path
from shot_input import prepare_reference

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--image")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--seconds", type=int, choices=range(1,13), default=5)
    args = p.parse_args()
    render(args)

_cached_key = None
_cached_pipe = None

def render(args):
    global _cached_key, _cached_pipe
    import torch
    from diffusers import WanPipeline, WanImageToVideoPipeline
    from diffusers.utils import export_to_video
    from PIL import Image
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")
    native = torch.cuda.get_device_capability()[0] >= 8
    if not native and os.getenv("WAN_EXPERIMENTAL_FP16") != "true":
        raise RuntimeError("Native BF16 or explicit experimental FP16 required")
    dtype = torch.bfloat16 if native else torch.float16
    steps = int(os.getenv("WAN_INFERENCE_STEPS", "30"))
    if not 15 <= steps <= 50:
        raise ValueError("WAN_INFERENCE_STEPS must be between 15 and 50")
    model = Path(args.model)
    if not model.is_dir():
        raise RuntimeError("Local model weights required")
    cls = WanImageToVideoPipeline if args.image else WanPipeline
    started = time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    key = (str(model.resolve()), bool(args.image), str(dtype))
    cache_hit = _cached_key == key and _cached_pipe is not None
    if _cached_key != key or _cached_pipe is None:
        import gc
        _cached_pipe = None
        _cached_key = None
        gc.collect()
        torch.cuda.empty_cache()
        pipe = cls.from_pretrained(str(model), torch_dtype=dtype, local_files_only=True)
        pipe.enable_model_cpu_offload()
        if os.getenv("WAN_VAE_TILING", "true") == "true":
            enable_tiling = getattr(pipe.vae, "enable_tiling", None)
            if callable(enable_tiling):
                enable_tiling()
        _cached_pipe = pipe
        _cached_key = key
    pipe = _cached_pipe
    loaded = time.monotonic()
    kwargs = dict(prompt=args.prompt, height=480, width=832, num_frames=4 * ((args.seconds * 16 + 3) // 4) + 1,
                  num_inference_steps=steps, generator=torch.Generator(device="cuda").manual_seed(args.seed))
    if args.image:
        with Image.open(args.image) as reference:
            kwargs["image"] = prepare_reference(reference)
    with torch.inference_mode():
        frames = pipe(**kwargs).frames[0]
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, str(output), fps=16)
    torch.cuda.synchronize()
    print(json.dumps({"event": "render_metrics", "cache_hit": cache_hit,
        "model_setup_seconds": round(loaded-started, 3),
        "total_seconds": round(time.monotonic()-started, 3),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "shot_seconds": args.seconds, "inference_steps": steps,
        "output_bytes": output.stat().st_size}), flush=True)

if __name__ == "__main__":
    main()
