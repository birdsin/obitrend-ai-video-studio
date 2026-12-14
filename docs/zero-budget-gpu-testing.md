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
