"""Local persistent renderer. No network listener or external API."""
import argparse
import json
import os
import time
from pathlib import Path
from render import render

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", required=True)
    root = Path(parser.parse_args().queue).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    while True:
        request = root / "request.json"
        if not request.exists():
            time.sleep(0.2)
            continue
        active = root / "active.json"
        request.replace(active)
        try:
            data = json.loads(active.read_text())
            render(argparse.Namespace(**data))
            result = {"ok": True}
        except Exception as exc:
            result = {"ok": False, "error": type(exc).__name__}
        finally:
            active.unlink(missing_ok=True)
        temp = root / "result.tmp"
        temp.write_text(json.dumps(result))
        temp.replace(root / "result.json")
        if not result["ok"]:
            # Discard potentially unhealthy CUDA state after a failed render.
            return

if __name__ == "__main__":
    main()
