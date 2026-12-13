# GPU provisioning and model acceptance

Do not attach a persistent production GPU runner to this public repository. Use a disposable isolated test runner with no customer data, production secrets, or access to production networks. Restrict workflow dispatch to trusted maintainers.

## Provisioning requirements
- Linux x86-64, NVIDIA CUDA GPU with BF16 support, compatible driver and container toolkit.
- Install the worker and API dependencies in an isolated environment, plus FFmpeg and FFprobe.
- Choose compatible Wan text-to-video and image-to-video Diffusers checkpoints. Review each checkpoint's license and commercial-use conditions before deployment.
- Download weights from the verified publisher, pin immutable revisions, record checksums, and mount weights read-only. Never commit weights or tokens to GitHub.
- Set WAN_T2V_MODEL and WAN_I2V_MODEL to local model directories containing model_index.json.
- Keep GENERATION_QUEUE_ENABLED=false until actual inference passes.

## Acceptance
Run services/worker/preflight.py and services/worker/smoke_render.py in the worker environment. Record GPU type, VRAM, wall time, output duration and peak memory. Then test image-to-video, continuity, assembly, cancellation and recovery before enabling real users. Do not promise 12-second shots or feature-length output until benchmarked.

No hardware size or provider is selected yet. Start with a short measured trial and estimate cost per generated second before committing to a hosting plan.
