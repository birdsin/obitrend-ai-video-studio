"""Read-only GPU diagnostic. Does not install packages or download models."""
import json
import shutil
import subprocess

def probe():
    result = {"gpu_available": False, "gpus": [], "ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe"))}
    if shutil.which("nvidia-smi"):
        p = subprocess.run(["nvidia-smi","--query-gpu=name,memory.total,memory.free","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=15)
        if p.returncode == 0:
            for line in p.stdout.splitlines():
                name,total,free = line.rsplit(",",2)
                result["gpus"].append({"name":name.strip(),"total_mib":int(total),"free_mib":int(free)})
            result["gpu_available"] = bool(result["gpus"])
    try:
        import torch
        result["cuda_available"] = torch.cuda.is_available()
        result["bf16_supported"] = bool(result["cuda_available"] and torch.cuda.is_bf16_supported())
    except ImportError:
        result["cuda_available"] = None
        result["bf16_supported"] = None
    return result

if __name__ == "__main__":
    print(json.dumps(probe(),indent=2))
