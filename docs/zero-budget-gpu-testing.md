# Zero-budget GPU testing

Budget: NGN 0. Do not rent hardware, activate paid APIs, or enable billing without explicit approval.

Use an existing NVIDIA GPU or an authorized free GPU session only. Free capacity is not guaranteed. Never attach a public repository's persistent self-hosted runner to a personal machine.

## Test sequence
1. Check available GPU and memory with nvidia-smi.
2. Use a disposable environment with no production credentials.
3. Install the worker dependencies and obtain compatible, licensed local Wan model weights only if storage and network access are already available at no additional cost.
4. Set WAN_T2V_MODEL and WAN_I2V_MODEL to compatible local checkpoint directories as required by worker preflight.
5. From services/worker run python preflight.py and python smoke_render.py.
6. Record elapsed time, GPU model, peak memory if measured, output dimensions, duration and decode result. Do not claim success without a real output.
7. Keep GENERATION_QUEUE_ENABLED=false in production until rendering and deployment gates pass.

If no free compatible GPU is available, stop hardware testing. CPU-only tests do not establish GPU rendering readiness. No paid fallback is authorized.

### Verify each generation mode separately

On an available, already-authorized CUDA host with local model weights and FFmpeg:

```sh
python services/worker/smoke_render.py --output /tmp/obitrend-text-smoke.mp4
python services/worker/smoke_render.py --image /path/to/approved-reference.png \
  --prompt "The subject turns towards the doorway once. A steady medium shot." \
  --output /tmp/obitrend-image-smoke.mp4
```

Each command checks its own model, runs the real worker for a five-second clip,
then validates dimensions, duration and full decoding before retaining the MP4.
Use fresh output paths. An image-mode pass does not certify visual identity:
watch the saved video against the source still, checking the face, wardrobe
and movement. Passing both standalone commands is not proof of a live
deployment; also submit and play both jobs through the authenticated Studio
before releasing it. Do not buy GPU time to run these checks without approval.
