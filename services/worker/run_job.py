import os
import sys
import time
import subprocess
from pathlib import Path
from app.worker_queue import claim, heartbeat, finish_failed
from app.project_store import connect
from assemble import assemble

def run(job):
    jid, attempt = job["id"], job["attempts"]
    root = Path(os.environ["PRIVATE_RENDER_ROOT"]) / str(jid) / str(attempt)
    root.mkdir(parents=True, exist_ok=True)
    renderer = Path(__file__).with_name("render.py")
    shots = [s for scene in job["snapshot"]["scenes"] for s in scene["shots"]]
    for index, shot in enumerate(shots):
        if not heartbeat(jid, attempt):
            raise RuntimeError("Job cancelled or lease lost")
        max_seconds = 12 if os.getenv("ENABLE_EXPERIMENTAL_LONG_SHOTS") == "true" else 5
        if shot["reference_ids"] or shot["duration_seconds"] > max_seconds or shot["dialogue"]:
            raise RuntimeError("Unsupported reference, shot duration or dialogue")
        output = root / f"{index+1:04d}.mp4"
        prompt = shot["action"] + "\nCamera: " + shot["camera"]
        cmd = [sys.executable, str(renderer), "--model", os.environ["WAN_T2V_MODEL"], "--prompt", prompt, "--output", str(output), "--seconds", str(shot["duration_seconds"])]
        with subprocess.Popen(cmd) as proc:
            try:
                while proc.poll() is None:
                    time.sleep(5)
                    if not heartbeat(jid, attempt):
                        raise RuntimeError("Job cancelled or lease lost")
                if proc.returncode != 0 or not output.is_file():
                    raise RuntimeError("Renderer failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        with connect() as conn:
            row = conn.execute("""UPDATE generation_jobs SET completed_shots=%s, updated_at=now()
                WHERE id=%s AND attempts=%s AND status='running' AND NOT cancel_requested AND lease_until>now()
                RETURNING id""",(index+1,jid,attempt)).fetchone()
            if not row:
                raise RuntimeError("Job cancelled or lease lost")
    if not heartbeat(jid, attempt):
        raise RuntimeError("Job cancelled or lease lost")
    assemble([root / f"{i+1:04d}.mp4" for i in range(len(shots))],
             [s["duration_seconds"] for s in shots], job["snapshot"]["aspect_ratio"], root / "final.mp4")
    with connect() as conn:
        row = conn.execute("""UPDATE generation_jobs SET status='succeeded', lease_until=NULL, updated_at=now()
            WHERE id=%s AND attempts=%s AND status='running' AND NOT cancel_requested AND lease_until>now()
            RETURNING id""", (jid, attempt)).fetchone()
        if not row:
            raise RuntimeError("Job cancelled or lease lost")

def main():
    while True:
        job = claim()
        if not job:
            time.sleep(5)
            continue
        try:
            run(job)
        except Exception as exc:
            print(f"Job {job['id']} stopped: {type(exc).__name__}", flush=True)
            finish_failed(job["id"], job["attempts"])

if __name__ == "__main__":
    main()
