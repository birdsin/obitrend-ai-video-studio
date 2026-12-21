import os
import sys
import time
import subprocess
import shutil
from pathlib import Path
from app.worker_queue import claim, heartbeat, finish_failed
from app.project_store import connect
from assemble import assemble
from shot_input import extract_last_frame, visual_prompt

def check_disk(root):
    minimum = int(os.getenv("MIN_RENDER_FREE_BYTES", str(5 * 1024**3)))
    if minimum < 0:
        raise ValueError("Invalid minimum render free space")
    if shutil.disk_usage(root).free < minimum:
        raise RuntimeError("Insufficient render storage")

def run(job):
    from persistent_client import PersistentRenderer
    with PersistentRenderer() as client:
        return run_inner(job, client if os.getenv('ENABLE_PERSISTENT_RENDERER') == 'true' else None)

def run_inner(job, persistent):
    jid, attempt = job["id"], job["attempts"]
    root = Path(os.environ["PRIVATE_RENDER_ROOT"]).resolve() / str(jid) / str(attempt)
    root.mkdir(parents=True, exist_ok=True)
    check_disk(root)
    renderer = Path(__file__).with_name("render.py")
    shot_scenes = [(shot, scene) for scene in job["snapshot"]["scenes"] for shot in scene["shots"]]
    shots = [shot for shot, _ in shot_scenes]
    locations = {}
    restored_prefix = 0
    for index, (shot, scene) in enumerate(shot_scenes):
        weather = scene.get("weather", "")
        check_disk(root)
        if not heartbeat(jid, attempt):
            raise RuntimeError("Job cancelled or lease lost")
        location_id = scene.get("location_id")
        location = None
        if location_id:
            if location_id not in locations:
                with connect() as conn:
                    locations[location_id] = conn.execute(
                        """SELECT name, description FROM project_references
                           WHERE asset_id=%s AND project_id=%s AND owner_id=%s AND kind='location'""",
                        (location_id, job["project_id"], job["owner_id"]),
                    ).fetchone()
            location = locations[location_id]
            if location is None:
                raise RuntimeError("Approved scene location unavailable")
        max_seconds = 12 if os.getenv("ENABLE_EXPERIMENTAL_LONG_SHOTS") == "true" else 5
        if len(shot["reference_ids"]) > 1 or shot["duration_seconds"] > max_seconds or (shot["dialogue"] and os.getenv("ENABLE_DIALOGUE") != "true"):
            raise RuntimeError("Unsupported reference, shot duration or dialogue")
        voice = None
        if shot["dialogue"]:
            language = shot.get("speech_language", "").strip()
            if language and not shot.get("speaker_id"):
                raise RuntimeError("Language-locked dialogue requires a named character")
            voice = None if language else os.environ.get("DEFAULT_VOICE_MODEL")
            if shot.get("speaker_id"):
                from voice_registry import resolve_voice
                with connect() as conn:
                    speaker = conn.execute("""SELECT id FROM project_references
                        WHERE id=%s AND project_id=%s AND owner_id=%s AND kind='character'""",
                        (shot["speaker_id"], job["project_id"], job["owner_id"])).fetchone()
                if not speaker:
                    raise RuntimeError("Speaker is not a project character")
                voice = str(resolve_voice(Path(os.environ["VOICE_REGISTRY_PATH"]),
                    Path(os.environ["VOICE_MODEL_ROOT"]), str(job["project_id"]), str(shot["speaker_id"]), language=language))
            if not voice:
                raise RuntimeError("No voice configured")
        output = root / f"{index+1:04d}.mp4"
        checkpoint = output.with_suffix(".complete")
        # Restore only a contiguous, verified prefix from a previous attempt.
        if attempt > 1 and (index == 0 or restored_prefix == index):
            import hashlib
            import shutil
            for previous_attempt in range(attempt - 1, 0, -1):
                previous = root.parent / str(previous_attempt) / output.name
                marker = previous.with_suffix(".complete")
                if not previous.is_file() or not marker.is_file():
                    continue
                expected = marker.read_text(encoding="ascii").strip()
                digest = hashlib.sha256()
                with previous.open("rb") as source, output.open("wb") as destination:
                    for chunk in iter(lambda: source.read(1024 * 1024), b""):
                        digest.update(chunk)
                        destination.write(chunk)
                if digest.hexdigest() != expected or not output.stat().st_size:
                    output.unlink(missing_ok=True)
                    continue
                if not heartbeat(jid, attempt):
                    raise RuntimeError("Job cancelled or lease lost")
                with connect() as conn:
                    row = conn.execute("""UPDATE generation_jobs SET completed_shots=%s, updated_at=now()
                        WHERE id=%s AND attempts=%s AND status='running' AND NOT cancel_requested AND lease_until>now()
                        RETURNING id""", (index+1,jid,attempt)).fetchone()
                    if not row:
                        raise RuntimeError("Job cancelled or lease lost")
                temporary = checkpoint.with_suffix(".tmp")
                temporary.write_text(expected, encoding="ascii")
                temporary.replace(checkpoint)
                restored_prefix += 1
                break
            if restored_prefix == index + 1:
                continue
        # A marker is published only after all shot processing and database progress succeed.
        prompt = visual_prompt(shot, weather=weather, location=location)
        cmd = [sys.executable, str(renderer), "--model", os.environ["WAN_T2V_MODEL"], "--prompt", prompt, "--output", str(output), "--seconds", str(shot["duration_seconds"])]
        if shot["reference_ids"]:
            if os.getenv("ENABLE_IMAGE_TO_VIDEO") != "true":
                raise RuntimeError("Image rendering not enabled")
            from uuid import UUID
            asset = UUID(str(shot["reference_ids"][0]))
            with connect() as conn:
                ref = conn.execute("""SELECT m.id, r.kind, r.name, r.description, r.locked FROM media_assets m JOIN project_references r
                    ON r.asset_id=m.id AND r.project_id=m.project_id AND r.owner_id=m.owner_id
                    WHERE m.id=%s AND m.project_id=%s AND m.owner_id=%s""",
                    (asset, job["project_id"], job["owner_id"])).fetchone()
            image = Path(os.environ["PRIVATE_MEDIA_ROOT"]) / str(asset)
            if not ref or not image.is_file():
                raise RuntimeError("Approved reference unavailable")
            cmd[cmd.index("--prompt")+1] = visual_prompt(shot, reference=ref, weather=weather, location=location)
            cmd[cmd.index("--model")+1] = os.environ["WAN_I2V_MODEL"]
            cmd.extend(["--image", str(image)])
        elif index > 0 and os.getenv("ENABLE_CONTINUITY_FRAMES") == "true":
            if os.getenv("ENABLE_IMAGE_TO_VIDEO") != "true":
                raise RuntimeError("Continuity requires image-to-video")
            # Only bridge shots within the same scene, never across a scene cut.
            scene_start = index == 0 or any(
                index == sum(len(s["shots"]) for s in job["snapshot"]["scenes"][:n])
                for n in range(1, len(job["snapshot"]["scenes"]))
            )
            if not scene_start:
                previous = root / f"{index:04d}.mp4"
                frame = root / f"{index:04d}-continuity.png"
                extract_last_frame(previous, frame)
                cmd[cmd.index("--prompt")+1] = visual_prompt(shot, continuation=True, weather=weather, location=location)
                cmd[cmd.index("--model")+1] = os.environ["WAN_I2V_MODEL"]
                cmd.extend(["--image",str(frame)])
        # Retry renderer failures only; never retry cancellation or lease loss.
        for retry in range(3):
            output.unlink(missing_ok=True)
            if not heartbeat(jid, attempt):
                raise RuntimeError("Job cancelled or lease lost")
            started = time.monotonic()
            succeeded = False
            try:
                if persistent is not None:
                    if persistent.submit(cmd, lambda: heartbeat(jid, attempt)) and output.is_file() and output.stat().st_size > 0:
                        succeeded = True
                else:
                    with subprocess.Popen(cmd, start_new_session=True) as proc:
                        try:
                            while proc.poll() is None:
                                time.sleep(5)
                                if not heartbeat(jid, attempt):
                                    raise RuntimeError("Job cancelled or lease lost")
                            if proc.returncode == 0 and output.is_file() and output.stat().st_size > 0:
                                succeeded = True
                        finally:
                            if proc.poll() is None:
                                import signal
                                os.killpg(proc.pid, signal.SIGKILL)
                                proc.wait()
            finally:
                with connect() as conn:
                    conn.execute("""INSERT INTO render_usage
                        (job_id, job_attempt, shot_number, render_attempt, elapsed_ms, succeeded)
                        VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                        (jid, attempt, index+1, retry+1, int((time.monotonic()-started)*1000), succeeded))
            if succeeded:
                break
            if retry == 2:
                output.unlink(missing_ok=True)
                raise RuntimeError("Renderer failed after three attempts")
            time.sleep(5)
        if shot["dialogue"]:
            voiced = output.with_suffix(".voiced.mp4")
            script = Path(__file__).with_name("dialogue_audio.py")
            cmd = [sys.executable, "-c",
                   "import sys; from pathlib import Path; from dialogue_audio import render_dialogue; render_dialogue(Path(sys.argv[1]),sys.stdin.read(),Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))",
                   str(output), voice, str(voiced), str(shot["duration_seconds"])]
            with subprocess.Popen(cmd, cwd=script.parent, stdin=subprocess.PIPE, text=True) as proc:
                try:
                    proc.stdin.write(shot["dialogue"])
                    proc.stdin.close()
                    while proc.poll() is None:
                        time.sleep(5)
                        if not heartbeat(jid, attempt):
                            raise RuntimeError("Job cancelled or lease lost")
                    if proc.returncode or not voiced.is_file():
                        raise RuntimeError("Dialogue rendering failed")
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
            if os.getenv("ENABLE_LIP_SYNC") == "true":
                synced = output.with_suffix(".synced.mp4")
                audio = output.with_suffix(".sync.wav")
                subprocess.run(["ffmpeg","-nostdin","-y","-i",str(voiced),"-vn","-ac","1","-ar","16000",str(audio)],check=True,timeout=60)
                sync_cmd = [sys.executable,"-c",
                    "import sys; from pathlib import Path; from lip_sync import synchronize; synchronize(*map(Path,sys.argv[1:]))",
                    str(output),str(audio),str(synced)]
                with subprocess.Popen(sync_cmd,cwd=script.parent) as proc:
                    try:
                        while proc.poll() is None:
                            time.sleep(5)
                            if not heartbeat(jid, attempt):
                                raise RuntimeError("Job cancelled or lease lost")
                        if proc.returncode or not synced.is_file():
                            raise RuntimeError("Lip-sync failed")
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                            proc.wait()
                        audio.unlink(missing_ok=True)
                synced.replace(output)
                voiced.unlink(missing_ok=True)
            else:
                voiced.replace(output)
        with connect() as conn:
            row = conn.execute("""UPDATE generation_jobs SET completed_shots=%s, updated_at=now()
                WHERE id=%s AND attempts=%s AND status='running' AND NOT cancel_requested AND lease_until>now()
                RETURNING id""",(index+1,jid,attempt)).fetchone()
            if not row:
                raise RuntimeError("Job cancelled or lease lost")
        import hashlib
        digest = hashlib.sha256()
        with output.open("rb") as clip:
            for chunk in iter(lambda: clip.read(1024 * 1024), b""):
                digest.update(chunk)
        temporary = checkpoint.with_suffix(".tmp")
        temporary.write_text(digest.hexdigest(), encoding="ascii")
        temporary.replace(checkpoint)
    if not heartbeat(jid, attempt):
        raise RuntimeError("Job cancelled or lease lost")
    check_disk(root)
    # Keep the queue lease alive during potentially lengthy movie assembly.
    import json
    assembly_script = "import json,sys; from pathlib import Path; from assemble import assemble; d=json.loads(sys.stdin.read()); assemble(list(map(Path,d['clips'])),d['durations'],d['ratio'],Path(d['output']))"
    payload = json.dumps({"clips": [str(root / f"{i+1:04d}.mp4") for i in range(len(shots))],
                          "durations": [s["duration_seconds"] for s in shots],
                          "ratio": job["snapshot"]["aspect_ratio"], "output": str(root / "final.mp4")})
    with subprocess.Popen([sys.executable, "-c", assembly_script], cwd=Path(__file__).resolve().parent, stdin=subprocess.PIPE, text=True) as proc:
        try:
            proc.stdin.write(payload)
            proc.stdin.close()
            while proc.poll() is None:
                time.sleep(5)
                if not heartbeat(jid, attempt):
                    raise RuntimeError("Job cancelled or lease lost during assembly")
            if proc.returncode or not (root / "final.mp4").is_file():
                raise RuntimeError("Movie assembly failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if os.getenv("ENABLE_BACKGROUND_MUSIC") == "true":
        final = root / "final.mp4"
        mixed = root / "final-mixed.mp4"
        script = Path(__file__).with_name("final_soundtrack.py")
        with subprocess.Popen([sys.executable,str(script),str(final),os.environ["BACKGROUND_MUSIC_FILE"],str(mixed),str(sum(s["duration_seconds"] for s in shots))]) as proc:
            try:
                while proc.poll() is None:
                    time.sleep(5)
                    if not heartbeat(jid, attempt):
                        raise RuntimeError("Job cancelled or lease lost")
                if proc.returncode or not mixed.is_file():
                    raise RuntimeError("Soundtrack mixing failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        mixed.replace(final)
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
