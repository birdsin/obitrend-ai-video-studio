import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

class PersistentRenderer:
    def __enter__(self):
        self.proc = None
        self.temp = None
        return self

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait()
        self.proc = None
        if self.temp is not None:
            self.temp.cleanup()
            self.temp = None

    def __exit__(self, *args):
        self.stop()

    def submit(self, cmd, heartbeat):
        if self.proc is None or self.proc.poll() is not None:
            self.stop()
            self.temp = tempfile.TemporaryDirectory(prefix="obitrend-render-")
            self.proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("render_server.py")), "--queue", self.temp.name], start_new_session=True)
        root = Path(self.temp.name)
        data = {key: cmd[cmd.index("--"+key)+1] for key in ("model","prompt","output","seconds")}
        data["seconds"] = int(data["seconds"])
        data["image"] = cmd[cmd.index("--image")+1] if "--image" in cmd else None
        data["seed"] = 42
        result = root / "result.json"
        result.unlink(missing_ok=True)
        temp = root / "request.tmp"
        temp.write_text(json.dumps(data))
        temp.replace(root / "request.json")
        while True:
            if not heartbeat():
                self.stop()
                raise RuntimeError("Job cancelled or lease lost")
            if result.is_file():
                ok = json.loads(result.read_text())["ok"]
                result.unlink()
                if not ok:
                    self.stop()
                return ok
            if self.proc.poll() is not None:
                self.stop()
                return False
            time.sleep(5)
