import io
import math
import struct
import wave
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt
import psycopg
from PIL import Image
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from app.main import app
from app import clip_import, render_store, export_store
from app.workers.wan import Config, infer_command, verify_output
from app.workers.assemble import assemble
from app.soundtrack_store import canonical_wav
from app.render_store import RenderError


def waveform_bytes(seconds=1, sampwidth=2, frequency=440):
    buf = io.BytesIO()
    rate = 16000
    with wave.open(buf, "wb") as stream:
        stream.setparams((1, sampwidth, rate, 0, "NONE", "not compressed"))
        samples = [int(14000 * math.sin(2 * math.pi * frequency * n / rate)) for n in range(int(seconds * rate))]
        data = struct.pack("<" + "h"*len(samples), *samples) if sampwidth == 2 else bytes([128])*len(samples)
        stream.writeframes(data)
    return buf.getvalue()


class PublicRoutes(unittest.TestCase):
    def test_plan_uses_partial_final_shot(self):
        response = TestClient(app).post("/api/projects/plan", json={"duration_seconds": 25})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r["duration_seconds"] for r in response.json()["shots"]], [12, 12, 1])

    def test_private_routes_require_configuration(self):
        with patch.dict(os.environ, {"AUTH_ISSUER": "", "AUTH_AUDIENCE": "", "AUTH_JWKS_URL": ""}):
            response = TestClient(app).get("/api/projects")
        self.assertEqual(response.status_code, 503)


@unittest.skipUnless(os.getenv("OBITREND_TEST_DATABASE_URL"), "requires disposable PostgreSQL")
class PostgresWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = os.environ["OBITREND_TEST_DATABASE_URL"]
        with psycopg.connect(cls.database, autocommit=True) as conn:
            for sql in sorted((Path(__file__).resolve().parents[2] / "infra/migrations").glob("*.sql")):
                conn.execute(sql.read_text())
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.issuer = "https://identity.example.test"
        cls.audience = "obitrend-test"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        config = patch.dict(os.environ, {
            "DATABASE_URL": self.database, "PRIVATE_MEDIA_ROOT": tmp.name,
            "AUTH_ISSUER": self.issuer, "AUTH_AUDIENCE": self.audience,
            "AUTH_JWKS_URL": self.issuer + "/keys",
        })
        config.start()
        self.addCleanup(config.stop)
        jwks = patch("app.auth.jwks_client", return_value=SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=self.key.public_key())
        ))
        jwks.start()
        self.addCleanup(jwks.stop)
        self.owner_id = uuid4()
        self.other_id = uuid4()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.owner = self.bearer(self.owner_id)
        self.other = self.bearer(self.other_id)
        self.addCleanup(self.delete_test_rows)

    def delete_test_rows(self):
        with psycopg.connect(self.database) as conn:
            conn.execute("DELETE FROM projects WHERE owner_id IN (%s,%s)", (self.owner_id, self.other_id))

    def bearer(self, owner, expires=30):
        token = jwt.encode({"sub": str(owner), "iss": self.issuer, "aud": self.audience,
                            "exp": int(time.time()) + expires}, self.key, algorithm="RS256")
        return {"Authorization": "Bearer " + token}

    def project(self, headers=None):
        res = self.client.post("/api/projects", headers=headers or self.owner, json={
            "title": "Test film", "prompt": "A quiet morning", "target_duration_seconds": 24,
        })
        self.assertEqual(res.status_code, 200, res.text)
        return "/api/projects/" + res.json()["id"]

    def upload(self, project, data, headers=None):
        return self.client.post(project + "/media", headers=headers or self.owner, content=data)

    def test_owner_only_saved_screenplay_and_references(self):
        self.assertEqual(self.client.get("/api/projects").status_code, 401)
        self.assertEqual(self.client.get("/api/projects", headers=self.bearer(self.owner_id, -1)).status_code, 401)
        project = self.project()
        other_project = self.project(self.other)
        self.assertEqual(self.client.get(project, headers=self.other).status_code, 404)
        self.assertEqual(len(self.client.get("/api/projects", headers=self.owner).json()), 1)
        data = io.BytesIO()
        Image.new("RGB", (8, 8), (60, 80, 90)).save(data, "PNG")
        self.assertEqual(self.upload(project, data.getvalue()[:8]).status_code, 415)
        self.assertEqual(self.upload(project, data.getvalue(), self.other).status_code, 404)
        upload = self.upload(project, data.getvalue())
        self.assertEqual(upload.status_code, 200, upload.text)
        asset = upload.json()["id"]
        ref_input = {"asset_id": asset, "name": "Lobby", "kind": "location"}
        self.assertEqual(self.client.post(other_project + "/references", headers=self.other, json=ref_input).status_code, 422)
        ref = self.client.post(project + "/references", headers=self.owner, json=ref_input)
        self.assertEqual(ref.status_code, 201, ref.text)
        ref_id = ref.json()["id"]
        self.assertEqual(self.client.post(project + "/references", headers=self.owner, json=ref_input).status_code, 422)
        self.assertEqual(self.client.get(project + "/references", headers=self.owner).json()[0]["id"], ref_id)
        self.assertEqual(self.client.get(project + "/references", headers=self.other).status_code, 404)
        download = self.client.get(project + "/media/" + asset, headers=self.owner)
        self.assertEqual(download.content, data.getvalue())
        self.assertEqual(download.headers["Cache-Control"], "private, no-store")
        self.assertEqual(self.client.get(project + "/media/" + asset, headers=self.other).status_code, 404)

        shots = [{"action":"Enter the room", "duration_seconds":12, "reference_ids":[ref_id]},
                 {"action":"Look out the window", "duration_seconds":12}]
        screenplay = {"project_id": project.rsplit("/",1)[1], "title":"Test film",
                      "target_duration_seconds":24,
                      "scenes":[{"title":"Morning", "location_id":ref_id, "shots":shots}]}
        self.assertEqual(self.client.put(project + "/screenplay", headers=self.other, json=screenplay).status_code, 404)
        shots[1]["reference_ids"] = [str(uuid4())]
        self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 422)
        shots[1]["reference_ids"] = []
        shots[1]["duration_seconds"] = 11
        self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 422)
        shots[1]["duration_seconds"] = 12
        self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 200)
        saved = self.client.get(project, headers=self.owner).json()
        self.assertEqual(saved["prompt"], "A quiet morning")
        self.assertEqual([s["action"] for s in saved["screenplay"]["scenes"][0]["shots"]],
                         ["Enter the room", "Look out the window"])
        self.assertEqual(saved["screenplay"]["scenes"][0]["location_id"], ref_id)


    def test_private_render_queue_and_idempotency(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        headers = {**self.owner, "Idempotency-Key": str(uuid4())}
        payload = {"project_id": pid, "prompt": "A quiet garden", "duration_seconds":5}
        worker = uuid4()
        with patch.dict(os.environ, {"ENABLE_SELF_HOSTED_RENDER":"false"}):
            self.assertEqual(self.client.post("/api/generations", headers=headers, json=payload).status_code, 503)
        with patch.dict(os.environ, {"ENABLE_SELF_HOSTED_RENDER":"true"}):
            render_store.heartbeat(worker)
            self.addCleanup(self.delete_worker, worker)
            response = self.client.post("/api/generations", headers=headers, json=payload)
            self.assertEqual(response.status_code, 202, response.text)
            job_id = response.json()["id"]
            again = self.client.post("/api/generations", headers=headers, json=payload)
            self.assertEqual(again.json()["id"], job_id)
            self.assertEqual(self.client.post("/api/generations", headers=headers,
                                             json={**payload,"prompt":"Different"}).status_code, 409)
            foreign = {**self.other, "Idempotency-Key": str(uuid4())}
            self.assertEqual(self.client.post("/api/generations", headers=foreign, json=payload).status_code, 404)
            self.assertEqual(self.client.get("/api/generations", headers=self.other,
                                            params={"project_id": pid}).status_code, 404)
        url = "/api/generations/" + job_id
        self.assertEqual(self.client.get(url, headers=self.other).status_code, 404)
        self.assertEqual(self.client.get(url + "/download", headers=self.owner).status_code, 404)
        claimed = render_store.claim(worker)
        self.assertEqual(str(claimed["id"]), job_id)
        self.assertIsNone(render_store.claim(uuid4()))
        self.assertFalse(render_store.finish(uuid4(), claimed["id"]))
        self.assertTrue(render_store.finish(worker, claimed["id"], "Test worker ended"))
        self.assertEqual(self.client.get(url, headers=self.owner).json()["status"], "failed")
        self.assertEqual(self.client.get(url + "/download", headers=self.owner).status_code, 404)

    def test_cpu_export_checks_clip_and_export_ownership(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        clip_id, worker = uuid4(), uuid4()
        params = {"project_id": pid, "clip_ids": [str(clip_id)]}
        with psycopg.connect(self.database) as conn:
            conn.execute(
                """INSERT INTO render_jobs
                   (id, project_id, owner_id, model_id, prompt, aspect_ratio, duration_seconds, request_id, status)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (clip_id,pid,self.owner_id,render_store.MODEL_ID,"Synthetic test clip","16:9",5,uuid4(),"completed"),
            )
        with patch.dict(os.environ, {"ENABLE_CPU_EXPORT":"false"}):
            self.assertEqual(self.client.post("/api/exports", headers=self.owner, json=params).status_code, 503)
        with patch.dict(os.environ, {"ENABLE_CPU_EXPORT":"true"}):
            self.assertEqual(self.client.post("/api/exports", headers=self.other, json=params).status_code, 404)
            self.assertEqual(self.client.post("/api/exports", headers=self.owner,
                              json={**params,"clip_ids":[str(uuid4())]}).status_code, 422)
            response = self.client.post("/api/exports", headers=self.owner, json=params)
            self.assertEqual(response.status_code, 202, response.text)
            export_id = response.json()["id"]
            again = self.client.post("/api/exports", headers=self.owner, json=params)
            self.assertEqual(again.json()["id"], export_id)
        claimed = export_store.claim(worker)
        self.assertEqual(str(claimed["id"]), export_id)
        self.assertEqual(claimed["clip_ids"], [clip_id])
        self.assertTrue(export_store.finish(worker, claimed["id"], "Synthetic check"))
        listed = self.client.get("/api/exports", headers=self.owner, params={"project_id":pid})
        self.assertEqual(listed.json()[0]["status"], "failed")
        self.assertEqual(self.client.get("/api/exports", headers=self.other,
                         params={"project_id":pid}).status_code, 404)
        self.assertEqual(self.client.get("/api/exports/"+export_id+"/download",
                         headers=self.other).status_code, 404)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_imported_mp4_is_private_and_works_in_real_export(self):
        pid = self.project().rsplit("/", 1)[1]
        endpoint = "/api/generations/import?project_id=" + pid
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
        source = root / "camera.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi",
                        "-i", "color=c=blue:s=180x320:r=30:d=7", "-f", "lavfi",
                        "-i", "sine=frequency=500:duration=7", "-c:a", "aac", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-threads", "1", str(source)], check=True, timeout=30)
        data = source.read_bytes()
        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT": "false"}):
            self.assertEqual(self.client.post(endpoint, headers=self.owner, content=data).status_code, 503)
        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT": "true", "ENABLE_CPU_EXPORT": "true",
                                     "ENABLE_SELF_HOSTED_RENDER": "false"}):
            self.assertEqual(self.client.post(endpoint, headers=self.other, content=data).status_code, 404)
            self.assertEqual(self.client.post(endpoint, headers=self.owner, content=b"not MP4").status_code, 422)
            with patch.object(clip_import, "MAX_BYTES", 10):
                self.assertEqual(self.client.post(endpoint, headers=self.owner, content=data).status_code, 413)
            result = self.client.post(endpoint, headers=self.owner, content=data)
            self.assertEqual(result.status_code, 201, result.text)
            clip = result.json()
            self.assertEqual((clip["model_id"], clip["status"], clip["duration_seconds"]),
                             ("imported-mp4", "completed", 5))
            listing = self.client.get("/api/generations", params={"project_id": pid}, headers=self.owner)
            self.assertEqual([row["id"] for row in listing.json()], [clip["id"]])
            self.assertEqual(len(list((root / "renders").iterdir())), 1)
            download = "/api/generations/" + clip["id"] + "/download"
            self.assertEqual(self.client.get(download, headers=self.other).status_code, 404)
            response = self.client.get(download, headers=self.owner)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "private, no-store")
            render_path = root / "renders" / (clip["id"] + ".mp4")
            self.assertEqual(response.content, render_path.read_bytes())
            audio = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a",
                                             "-show_entries", "stream=index", "-of", "csv=p=0", str(render_path)],
                                            timeout=10)
            self.assertEqual(audio, b"")
            queued = self.client.post("/api/exports", headers=self.owner,
                                      json={"project_id": pid, "clip_ids": [clip["id"]]})
            self.assertEqual(queued.status_code, 202, queued.text)
            job = queued.json()
            worker = uuid4()
            claimed = export_store.claim(worker)
            path = assemble(root, claimed["id"], claimed["clip_ids"], claimed["aspect_ratio"])
            verify_output(Config(root, root, root, "python", "ffmpeg", "ffprobe"), path, 1280, 720)
            self.assertTrue(export_store.finish(worker, claimed["id"]))
            final = self.client.get("/api/exports/" + job["id"] + "/download", headers=self.owner)
            self.assertEqual(final.status_code, 200)
            self.assertEqual(final.content, path.read_bytes())

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_mp4_trim_selects_later_frames_and_rejects_ranges_past_end(self):
        pid = self.project().rsplit("/", 1)[1]
        endpoint = "/api/generations/import?project_id=" + pid
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
        source = root / "two-colors.mp4"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=c=red:s=320x180:r=30:d=2", "-f", "lavfi", "-i",
                        "color=c=blue:s=320x180:r=30:d=6", "-filter_complex", "concat=n=2:v=1:a=0",
                        "-an", "-c:v", "libx264", "-g", "240", "-threads", "1", str(source)],
                       check=True, timeout=30)
        data = source.read_bytes()

        def open_clip(start):
            return self.client.post(endpoint + f"&trim_start_ms={start}", headers=self.owner, content=data)

        def first_pixel(clip_id):
            return subprocess.check_output([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(root / "renders" / f"{clip_id}.mp4"),
                "-frames:v", "1", "-vf", "scale=2:2", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-",
            ], timeout=10)[:3]

        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT": "true"}):
            for start in (-1, 3001, 25001):
                self.assertEqual(open_clip(start).status_code, 422)
            self.assertEqual(list((root / "renders").glob("*.mp4")), [])
            opening = open_clip(0)
            self.assertEqual(opening.status_code, 201, opening.text)
            red = first_pixel(opening.json()["id"])
            self.assertGreater(red[0], red[2] * 2)
            for start in (2125, 3000):
                trimmed = open_clip(start)
                self.assertEqual(trimmed.status_code, 201, trimmed.text)
                blue = first_pixel(trimmed.json()["id"])
                self.assertGreater(blue[2], blue[0] * 2)
                self.assertEqual(trimmed.json()["duration_seconds"], 5)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_mixed_import_lengths_align_cut_audio_and_subtitles(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
        endpoint = "/api/generations/import?project_id=" + pid
        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT": "true", "ENABLE_CPU_EXPORT": "true"}):
            clips = []
            for duration, color in ((10, "blue"), (5, "red")):
                source = root / f"{color}.mp4"
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=30:d={duration+1}",
                    "-c:v", "libx264", "-threads", "1", str(source)
                ], check=True, timeout=30)
                response = self.client.post(endpoint + f"&duration_seconds={duration}",
                                            headers=self.owner, content=source.read_bytes())
                self.assertEqual(response.status_code, 201, response.text)
                self.assertEqual(response.json()["duration_seconds"], duration)
                clips.append(response.json()["id"])
            screenplay = {"project_id": pid, "title": "Test film", "target_duration_seconds": 24,
                          "scenes": [{"title": "Opening", "shots": [
                              {"action": "First clip", "duration_seconds": 12, "clip_id": clips[0], "dialogue": "I don reach."},
                              {"action": "Second clip", "duration_seconds": 12, "clip_id": clips[1], "dialogue": "Abeg wait."},
                          ]}]}
            self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 200)
            order = self.client.get(project + "/preview-order", headers=self.owner).json()
            self.assertEqual((order["clip_ids"], order["preview_seconds"], order["planned_seconds"]), (clips, 15, 24))
            subtitles = self.client.get(project + "/subtitles.srt", params={"timeline":"preview"}, headers=self.owner)
            self.assertIn("00:00:10,000 --> 00:00:15,000\nAbeg wait.", subtitles.text)
            wav = io.BytesIO()
            with wave.open(wav, "wb") as audio:
                audio.setparams((1,2,48000,0,"NONE","not compressed"))
                audio.writeframes(b"".join(struct.pack("<h", int(10000*math.sin(i*math.pi/10))) for i in range(96000)))
            track = self.client.post(project + "/soundtracks?name=Tone", headers=self.owner, content=wav.getvalue())
            self.assertEqual(track.status_code, 201, track.text)
            layers = [{"soundtrack_id":track.json()["id"], "start_ms":12500, "volume_percent":50}]
            draft = self.client.put("/api/exports/draft?project_id=" + pid, headers=self.owner,
                                    json={"revision":0,"clip_ids":clips,"audio_layers":layers})
            self.assertEqual(draft.status_code, 200, draft.text)
            self.assertEqual(draft.json()["clip_lengths"], dict(zip(clips, (10, 5))))
            payload = {"project_id":pid,"clip_ids":clips,"audio_layers":layers}
            self.assertEqual(self.client.post("/api/exports", headers=self.owner,
                             json={**payload,"audio_layers":[{**layers[0],"start_ms":15000}]}).status_code, 422)
            self.assertEqual(self.client.post("/api/exports", headers=self.owner,
                             json={**payload,"clip_ids":[clips[0]]*31}).status_code, 422)
            queued = self.client.post("/api/exports", headers=self.owner, json=payload)
            self.assertEqual(queued.status_code, 202, queued.text)
            self.assertEqual(queued.json()["duration_seconds"], 15)
            worker = uuid4()
            job = export_store.claim(worker)
            path = assemble(root, job["id"], job["clip_ids"], job["aspect_ratio"],
                            audio_layers=job["audio_layers"], duration_seconds=job["duration_seconds"])
            self.assertEqual(str(job["id"]), queued.json()["id"])
            self.assertTrue(export_store.finish(worker, job["id"]))
            frames = []
            levels = []
            for moment in (9.5, 13):
                frames.append(subprocess.check_output([
                    "ffmpeg", "-v", "error", "-ss", str(moment), "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=2:2", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-"
                ], timeout=10)[:3])
                pcm = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-ss", str(moment), "-i", str(path), "-t", "0.250",
                    "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"
                ], timeout=10)
                levels.append(max(abs(sample[0]) for sample in struct.iter_unpack("<h", pcm)))
            self.assertGreater(frames[0][2], frames[0][0])
            self.assertGreater(frames[1][0], frames[1][2])
            self.assertLess(levels[0], 10)
            self.assertGreater(levels[1], 1000)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_five_minute_cut_reaches_its_last_subtitle_and_audio(self):
        created = self.client.post("/api/projects", headers=self.owner, json={
            "title": "Five-minute cut", "target_duration_seconds": 300,
        })
        self.assertEqual(created.status_code, 200, created.text)
        pid = created.json()["id"]
        project = "/api/projects/" + pid
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
        clip = root / "source.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=320x180:r=24:d=5",
                        "-c:v", "libx264", "-threads", "1", str(clip)], check=True, timeout=30)
        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT": "true", "ENABLE_CPU_EXPORT": "true"}):
            upload = self.client.post("/api/generations/import?project_id=" + pid, headers=self.owner, content=clip.read_bytes())
            self.assertEqual(upload.status_code, 201, upload.text)
            clip_id = upload.json()["id"]
            scene = [{"action": "Synthetic shot", "duration_seconds": 5, "clip_id": clip_id}
                     for _ in range(60)]
            scene[-1]["dialogue"] = "We don finish."
            screenplay = {"project_id": pid, "title": "Five-minute cut", "target_duration_seconds": 300,
                          "scenes": [{"title": "Sequence", "shots": scene}]}
            saved = self.client.put(project + "/screenplay", headers=self.owner, json=screenplay)
            self.assertEqual(saved.status_code, 200, saved.text)
            subtitles = self.client.get(project + "/subtitles.srt", params={"timeline":"preview"}, headers=self.owner)
            self.assertIn("00:04:55,000 --> 00:05:00,000\nWe don finish.", subtitles.text)

            wav = io.BytesIO()
            with wave.open(wav, "wb") as audio:
                audio.setparams((1,2,48000,0,"NONE","not compressed"))
                audio.writeframes(b"".join(struct.pack("<h", int(10000*math.sin(i*math.pi/10))) for i in range(48000)))
            track = self.client.post(project + "/soundtracks?name=End+tone", headers=self.owner, content=wav.getvalue())
            self.assertEqual(track.status_code, 201, track.text)
            layers = [{"soundtrack_id":track.json()["id"], "start_ms":298000, "volume_percent":60}]
            selection = {"clip_ids": [clip_id]*60, "audio_layers": layers}
            draft = self.client.put("/api/exports/draft?project_id=" + pid, headers=self.owner,
                                    json={**selection,"revision":0})
            self.assertEqual(draft.status_code, 200, draft.text)
            self.assertEqual(len(draft.json()["clip_ids"]), 60)
            bad = self.client.post("/api/exports", headers=self.owner,
                                   json={"project_id":pid, **selection, "clip_ids":[clip_id]*61})
            self.assertEqual(bad.status_code, 422)
            queued = self.client.post("/api/exports", headers=self.owner, json={"project_id":pid, **selection})
            self.assertEqual(queued.status_code, 202, queued.text)
            self.assertEqual(queued.json()["duration_seconds"], 300)
            worker = uuid4()
            job = export_store.claim(worker)
            output = assemble(root, job["id"], job["clip_ids"], job["aspect_ratio"],
                              audio_layers=job["audio_layers"], duration_seconds=job["duration_seconds"])
            self.assertTrue(export_store.finish(worker, job["id"]))
            self.assertEqual(self.client.get("/api/exports/" + queued.json()["id"] + "/download",
                                             headers=self.owner).content, output.read_bytes())
            seconds = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                               "-of", "csv=p=0", str(output)], timeout=10)
            self.assertEqual(float(seconds), 300)
            peaks = []
            for t in (297, 298.3):
                pcm = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-ss", str(t), "-i", str(output), "-t", "0.2", "-vn",
                    "-ac", "1", "-ar", "8000", "-f", "s16le", "-",
                ], timeout=10)
                peaks.append(max(abs(n[0]) for n in struct.iter_unpack("<h", pcm)))
            self.assertLess(peaks[0], 10)
            self.assertGreater(peaks[1], 1000)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_opted_in_import_sound_follows_trim_and_mixes_with_wav(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        root = Path(os.environ["PRIVATE_MEDIA_ROOT"])
        source = root / "camera.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=320x180:r=24:d=8",
            "-f", "lavfi", "-i", "sine=frequency=1000:sample_rate=48000:duration=5",
            "-af", "adelay=3000", "-c:a", "aac", "-c:v", "libx264", "-threads", "1", str(source),
        ], check=True, timeout=30)
        path = "/api/generations/import?project_id=" + pid + "&trim_start_ms=2500"
        with patch.dict(os.environ, {"ENABLE_MP4_IMPORT":"true", "ENABLE_CPU_EXPORT":"true"}):
            silent = self.client.post(path, headers=self.owner, content=source.read_bytes())
            audible = self.client.post(path + "&keep_source_audio=true", headers=self.owner, content=source.read_bytes())
            self.assertEqual(silent.status_code, 201, silent.text)
            self.assertEqual(audible.status_code, 201, audible.text)
            self.assertFalse(silent.json()["has_source_audio"])
            self.assertTrue(audible.json()["has_source_audio"])
            first, second = silent.json()["id"], audible.json()["id"]
            preview = "/api/generations/" + second + "/source-audio"
            self.assertEqual(self.client.get(preview, headers=self.other).status_code, 404)
            self.assertEqual(self.client.get(preview, headers=self.owner).status_code, 200)
            self.assertEqual(self.client.get("/api/generations/" + first + "/source-audio",
                                             headers=self.owner).status_code, 404)
            silent_file = root / "renders" / (first + ".mp4")
            no_audio = self.client.post("/api/generations/import?project_id=" + pid + "&keep_source_audio=true",
                                         headers=self.owner, content=silent_file.read_bytes())
            self.assertEqual(no_audio.status_code, 422, no_audio.text)
            wav = io.BytesIO()
            with wave.open(wav, "wb") as track:
                track.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                track.writeframes(b"".join(struct.pack("<h", int(10000*math.sin(i*2*math.pi*440/48000))) for i in range(96000)))
            track = self.client.post(project + "/soundtracks?name=Separate+WAV", headers=self.owner, content=wav.getvalue())
            self.assertEqual(track.status_code, 201, track.text)
            request = {"project_id":pid,"clip_ids":[first, second],"audio_layers":[
                {"soundtrack_id":track.json()["id"],"start_ms":4500,"volume_percent":50}
            ]}
            queued = self.client.post("/api/exports", headers=self.owner, json=request)
            self.assertEqual(queued.status_code, 202, queued.text)
            self.assertTrue(queued.json()["has_source_audio"])
            worker = uuid4()
            job = export_store.claim(worker)
            self.assertEqual(job["source_audio_segments"], [
                {"clip_id":second,"start_seconds":5,"duration_seconds":5}
            ])
            output = assemble(root, job["id"], job["clip_ids"], job["aspect_ratio"],
                              audio_layers=job["audio_layers"], duration_seconds=job["duration_seconds"],
                              source_audio_segments=job["source_audio_segments"])
            self.assertTrue(export_store.finish(worker, job["id"]))
            self.assertEqual(self.client.get("/api/exports/" + queued.json()["id"] + "/download",
                                             headers=self.owner).status_code, 200)
            def band(moment, frequency):
                pcm = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-ss", str(moment), "-i", str(output), "-t", "0.2", "-vn",
                    "-ac", "1", "-ar", "8000", "-f", "s16le", "-",
                ], timeout=10)
                samples = [sample[0] for sample in struct.iter_unpack("<h", pcm)]
                angle = 2*math.pi*frequency/8000
                return 2*math.hypot(sum(n*math.cos(i*angle) for i,n in enumerate(samples)),
                                   sum(n*math.sin(i*angle) for i,n in enumerate(samples))) / len(samples)
            self.assertLess(band(2, 1000), 50)      # First clip was opted out.
            self.assertLess(band(5.1, 1000), 50)    # Camera sound starts at 5.5s after trimming.
            self.assertGreater(band(5.8, 1000), 500)
            self.assertGreater(band(5.8, 440), 1000)  # Added layer overlaps the camera sound.
            self.assertGreater(band(7, 1000), 500)
            self.assertLess(band(7, 440), 50)

    def test_cut_draft_restores_order_audio_and_protects_revisions(self):
        pid = self.project().rsplit("/", 1)[1]
        other_project = self.project(self.other).rsplit("/", 1)[1]
        second_owned = self.project().rsplit("/", 1)[1]
        a, b, unready, foreign, other_owned, track, foreign_track = [uuid4() for _ in range(7)]
        with psycopg.connect(self.database) as conn:
            for job, owner, project, status in (
                (a, self.owner_id, pid, "completed"), (b, self.owner_id, pid, "completed"),
                (unready, self.owner_id, pid, "queued"), (foreign, self.other_id, other_project, "completed"),
                (other_owned, self.owner_id, second_owned, "completed"),
            ):
                conn.execute(
                    """INSERT INTO render_jobs
                       (id,project_id,owner_id,model_id,prompt,aspect_ratio,duration_seconds,request_id,status)
                       VALUES (%s,%s,%s,%s,'Draft test','16:9',5,%s,%s)""",
                    (job, project, owner, render_store.MODEL_ID, uuid4(), status),
                )
            conn.execute(
                """INSERT INTO soundtracks (id,project_id,owner_id,name,duration_ms,size_bytes)
                   VALUES (%s,%s,%s,'Sound',2000,100),(%s,%s,%s,'Outside',2000,100)""",
                (track, pid, self.owner_id, foreign_track, other_project, self.other_id),
            )
        endpoint = "/api/exports/draft?project_id=" + pid
        draft = {"revision": 0, "clip_ids": [str(b), str(a), str(b)], "audio_layers": [
            {"soundtrack_id": str(track), "kind": "effect", "start_ms": 1250, "volume_percent": 40}
        ]}
        get = lambda: self.client.get(endpoint, headers=self.owner)
        put = lambda value: self.client.put(endpoint, headers=self.owner, json=value)
        self.assertEqual(get().json()["revision"], 0)
        self.assertEqual(self.client.get(endpoint, headers=self.other).status_code, 404)
        self.assertEqual(self.client.put(endpoint, headers=self.other, json=draft).status_code, 404)
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        for clip in (unready, foreign, other_owned):
            self.assertEqual(put({**draft, "clip_ids": [str(clip)]}).status_code, 422)
        self.assertEqual(put({**draft, "audio_layers": [
            {**draft["audio_layers"][0], "soundtrack_id": str(foreign_track)}
        ]}).status_code, 422)
        self.assertEqual(put({**draft, "audio_layers": [
            {**draft["audio_layers"][0], "start_ms": 15000}
        ]}).status_code, 422)
        self.assertEqual(put({**draft, "clip_ids": [str(a)] * 61}).status_code, 422)
        response = put(draft)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["revision"], 1)
        opened = get().json()
        self.assertEqual(opened["clip_ids"], draft["clip_ids"])
        self.assertEqual(opened["audio_layers"], draft["audio_layers"])
        self.assertIsNone(opened["warning"])
        self.assertEqual(put({**draft, "clip_ids": []}).status_code, 409)
        self.assertEqual(get().json()["clip_ids"], draft["clip_ids"])
        with psycopg.connect(self.database) as conn:
            conn.execute("DELETE FROM render_jobs WHERE id=%s", (a,))
            self.assertEqual(conn.execute("SELECT count(*) FROM video_exports WHERE project_id=%s",
                                          (pid,)).fetchone()[0], 0)
        self.assertIn("Choose only completed clips", get().json()["warning"])
        trimmed = put({**draft, "revision": 1, "clip_ids": [str(b)]})
        self.assertEqual(trimmed.status_code, 200, trimmed.text)
        self.assertEqual(trimmed.json()["revision"], 2)
        self.assertEqual(get().json()["clip_ids"], [str(b)])
        self.assertEqual(put({"revision": 2, "clip_ids": [], "audio_layers": []}).json()["revision"], 3)
        self.assertEqual(get().json()["clip_ids"], [])

    def test_saved_shot_previews_restore_in_screenplay_order(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        other_project = self.project(self.other)
        other_pid = other_project.rsplit("/", 1)[1]
        first, second, queued, foreign = [uuid4() for _ in range(4)]
        order_endpoint = project + "/preview-order"
        self.assertEqual(self.client.get(order_endpoint, headers=self.owner).status_code, 409)
        subtitle_endpoint = project + "/subtitles.srt"
        self.assertEqual(self.client.get(subtitle_endpoint, headers=self.owner).status_code, 409)
        with psycopg.connect(self.database) as conn:
            for clip, parent, owner, status in (
                (first, pid, self.owner_id, "completed"),
                (second, pid, self.owner_id, "completed"),
                (queued, pid, self.owner_id, "queued"),
                (foreign, other_pid, self.other_id, "completed"),
            ):
                conn.execute(
                    """INSERT INTO render_jobs
                       (id,project_id,owner_id,model_id,prompt,aspect_ratio,duration_seconds,request_id,status)
                       VALUES (%s,%s,%s,%s,'Synthetic','16:9',5,%s,%s)""",
                    (clip,parent,owner,render_store.MODEL_ID,uuid4(),status),
                )
        shots = [
            {"action":"Exterior", "duration_seconds":8, "clip_id":str(second), "dialogue":"I don reach."},
            {"action":"Interior", "duration_seconds":8, "clip_id":str(first)},
            {"action":"Cutaway", "duration_seconds":8, "dialogue":"You dey hear me?"},
        ]
        screenplay = {"project_id":pid, "title":"Test film", "target_duration_seconds":24,
                      "scenes":[{"title":"Opening", "shots":shots[:1]},
                                {"title":"Next scene", "shots":shots[1:]}]}
        for invalid in (foreign, queued, uuid4()):
            shots[0]["clip_id"] = str(invalid)
            self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 422)
        shots[0]["clip_id"] = str(second)
        self.assertEqual(self.client.put(project + "/screenplay", headers=self.owner, json=screenplay).status_code, 200)
        saved = self.client.get(project, headers=self.owner).json()["screenplay"]
        self.assertEqual(saved["scenes"][0]["shots"][0]["clip_id"], str(second))
        self.assertEqual(saved["scenes"][1]["shots"][0]["clip_id"], str(first))
        self.assertEqual(self.client.get(order_endpoint, headers=self.owner).json(), {
            "clip_ids":[str(second),str(first)], "missing_shots":1,
            "clip_lengths": {str(second): 5, str(first): 5},
            "planned_seconds":24, "preview_seconds":10,
        })
        self.assertEqual(self.client.get(order_endpoint, headers=self.other).status_code, 404)
        planned = self.client.get(subtitle_endpoint, headers=self.owner)
        self.assertEqual(planned.status_code, 200, planned.text)
        self.assertEqual(planned.headers["cache-control"], "private, no-store")
        self.assertIn('screenplay.srt"', planned.headers["content-disposition"])
        self.assertIn("00:00:16,000 --> 00:00:24,000\nYou dey hear me?", planned.text)
        preview = self.client.get(subtitle_endpoint, headers=self.owner, params={"timeline":"preview"})
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.text, "1\n00:00:00,000 --> 00:00:05,000\nI don reach.\n")
        self.assertEqual(self.client.get(subtitle_endpoint, headers=self.other).status_code, 404)


    def test_soundtracks_are_private_and_export_settings_are_persisted(self):
        project = self.project()
        pid = project.rsplit("/", 1)[1]
        mine = project + "/soundtracks"
        other_project = self.project(self.other)
        other = other_project + "/soundtracks"
        wav = waveform_bytes()
        self.assertEqual(self.client.post(mine, params={"name":"Broken"}, headers=self.owner,
                                          content=b"not audio").status_code, 415)
        self.assertEqual(self.client.post(mine, params={"name":"No access"}, headers=self.other,
                                          content=wav).status_code, 404)
        own = self.client.post(mine, params={"name":"Synthetic tone"}, headers=self.owner, content=wav)
        self.assertEqual(own.status_code, 201, own.text)
        track = own.json()
        self.assertEqual(track["duration_ms"], 1000)
        tid = track["id"]
        self.assertEqual(self.client.get(mine, headers=self.owner).json()[0]["id"], tid)
        self.assertEqual(self.client.get(mine, headers=self.other).status_code, 404)
        preview = self.client.get(mine + "/" + tid, headers=self.owner)
        self.assertEqual(preview.content, wav)
        self.assertEqual(preview.headers["Cache-Control"], "private, no-store")
        self.assertEqual(self.client.get(mine + "/" + tid, headers=self.other).status_code, 404)
        foreign = self.client.post(other, params={"name":"Other tone"}, headers=self.other, content=wav)
        self.assertEqual(foreign.status_code, 201, foreign.text)
        clip = uuid4()
        with psycopg.connect(self.database) as conn:
            conn.execute("""INSERT INTO render_jobs
                         (id,project_id,owner_id,model_id,prompt,aspect_ratio,duration_seconds,request_id,status)
                         VALUES (%s,%s,%s,'wan2.2-ti2v-5b','Synthetic','16:9',5,%s,'completed')""",
                         (clip,pid,self.owner_id,uuid4()))
        payload = {"project_id":pid, "clip_ids":[str(clip)], "soundtrack_id":tid,
                   "audio_start_ms":2500, "audio_volume_percent":37}
        with patch.dict(os.environ, {"ENABLE_CPU_EXPORT":"true"}):
            res = self.client.post("/api/exports", headers=self.owner,
                                   json={**payload,"soundtrack_id":foreign.json()["id"]})
            self.assertEqual(res.status_code, 422)
            res = self.client.post("/api/exports", headers=self.owner, json={**payload,"audio_start_ms":5000})
            self.assertEqual(res.status_code, 422)
            res = self.client.post("/api/exports", headers=self.owner, json=payload)
            self.assertEqual(res.status_code, 202, res.text)
            same = self.client.post("/api/exports", headers=self.owner, json=payload)
            diff = self.client.post("/api/exports", headers=self.owner, json={**payload,"audio_volume_percent":80})
            self.assertEqual(res.json()["id"], same.json()["id"])
            self.assertNotEqual(res.json()["id"], diff.json()["id"])
        layered = {"project_id":pid,"clip_ids":[str(clip)],"audio_layers":[
            {"soundtrack_id":tid,"kind":"music","start_ms":500,"volume_percent":30},
            {"soundtrack_id":tid,"kind":"effect","start_ms":1200,"volume_percent":70},
        ]}
        with patch.dict(os.environ, {"ENABLE_CPU_EXPORT":"true"}):
            copy = self.client.post("/api/exports", headers=self.owner, json=layered)
            self.assertEqual(copy.status_code, 202, copy.text)
            self.assertEqual(copy.json()["audio_layers"], layered["audio_layers"])
            self.assertEqual(self.client.post("/api/exports",headers=self.owner,json=layered).json()["id"],copy.json()["id"])
            layers = [dict(item) for item in layered["audio_layers"]]
            layers[-1]["soundtrack_id"] = foreign.json()["id"]
            self.assertEqual(self.client.post("/api/exports",headers=self.owner,
                                             json={**layered,"audio_layers":layers}).status_code,422)
            self.assertEqual(self.client.post("/api/exports",headers=self.owner,
                                             json={**layered,"audio_layers":layered["audio_layers"]*3}).status_code,422)
            self.assertEqual(self.client.post("/api/exports",headers=self.owner,
                                             json={**layered,"soundtrack_id":tid}).status_code,422)
        last = self.client.get("/api/exports",headers=self.owner,params={"project_id":pid}).json()[0]
        self.assertEqual(last["audio_layers"],layered["audio_layers"])
        job = export_store.claim(uuid4())
        self.assertEqual((str(job["soundtrack_id"]), job["audio_start_ms"], job["audio_volume_percent"]),
                         (tid,2500,37))

    def delete_worker(self, worker):
        with psycopg.connect(self.database) as conn:
            conn.execute("DELETE FROM render_workers WHERE id=%s", (worker,))


class RenderOutput(unittest.TestCase):
    def test_inference_arguments_treat_prompt_as_data(self):
        root = Path("/tmp")
        cfg = Config(root, root, root, "python", "ffmpeg", "ffprobe")
        args = infer_command(cfg, {"aspect_ratio":"9:16","prompt":"Morning in the garden",
                                  "image_asset_id":None}, root / "test.mp4")
        self.assertIn("--prompt=Morning in the garden", args)
        self.assertIn("704*1280", args)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_ffprobe_validates_duration_resolution_and_codec(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "synthetic.mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi",
                            "-i", "color=c=blue:s=1280x720:r=24:d=5", "-an", "-threads", "2",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True, timeout=30)
            cfg = Config(root, root, root, "python", "ffmpeg", "ffprobe")
            verify_output(cfg, path, 1280, 720)
            with self.assertRaises(ValueError):
                verify_output(cfg, path, 720, 1280)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_assemble_real_mp4_in_selected_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            renders = root / "renders"
            renders.mkdir()
            red, blue = uuid4(), uuid4()
            for clip, color in [(red,"red"),(blue,"blue")]:
                subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi",
                                "-i", f"color=c={color}:s=1280x720:r=24:d=5", "-an",
                                "-threads", "2", "-c:v", "libx264", "-pix_fmt",
                                "yuv420p", str(renders / f"{clip}.mp4")], check=True, timeout=30)
            cut = assemble(root, uuid4(), [blue,red], "16:9")
            frames = []
            for timestamp in ("1","6"):
                pixel = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", timestamp,
                                        "-i", str(cut), "-frames:v", "1", "-vf", "scale=2:2",
                                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"],
                                       check=True, capture_output=True, timeout=30).stdout
                frames.append(pixel[:3])
            self.assertGreater(frames[0][2], frames[0][0])
            self.assertGreater(frames[1][0], frames[1][2])

    def test_pcm_wav_validation(self):
        valid = waveform_bytes(seconds=0.2)
        raw, duration = canonical_wav(valid)
        self.assertEqual((raw, duration), (valid, 200))
        for data in (b"not a WAV", valid[:-6], waveform_bytes(sampwidth=1), waveform_bytes(seconds=0.005)):
            with self.assertRaises(RenderError):
                canonical_wav(data)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_audio_starts_at_requested_time_and_preserves_cut_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            render_dir, sound_dir = root / "renders", root / "soundtracks"
            render_dir.mkdir()
            sound_dir.mkdir()
            clip, track = uuid4(), uuid4()
            (sound_dir / f"{track}.wav").write_bytes(waveform_bytes())
            subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-f","lavfi","-i",
                            "color=c=blue:s=1280x720:r=24:d=5","-an","-threads","2","-c:v",
                            "libx264","-pix_fmt","yuv420p", str(render_dir / f"{clip}.mp4")],
                           check=True, timeout=30)
            half = assemble(root,uuid4(),[clip],"16:9",track,2250,50)
            full = assemble(root,uuid4(),[clip],"16:9",track,2250,100)

            def rms(path, time):
                raw = subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-ss",str(time),"-i",str(path),
                                      "-t","0.12","-map","0:a:0","-f","s16le","-acodec","pcm_s16le","-"],
                                     check=True, capture_output=True, timeout=30).stdout
                values = [v[0] for v in struct.iter_unpack("<h",raw)]
                self.assertTrue(values)
                return math.sqrt(sum(x*x for x in values) / len(values))

            self.assertLess(rms(half,2.0),10)
            self.assertGreater(rms(half,2.30),4000)
            self.assertLess(rms(half,3.5),10)
            self.assertAlmostEqual(rms(half,2.55)/rms(full,2.55),0.5,delta=0.04)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_two_layers_overlap_at_their_independent_starts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            render_dir, sound_dir = root / "renders", root / "soundtracks"
            render_dir.mkdir()
            sound_dir.mkdir()
            clip, music, effect = uuid4(), uuid4(), uuid4()
            (sound_dir / f"{music}.wav").write_bytes(waveform_bytes(seconds=2,frequency=440))
            (sound_dir / f"{effect}.wav").write_bytes(waveform_bytes(seconds=2,frequency=880))
            subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-f","lavfi","-i",
                            "color=c=blue:s=1280x720:r=24:d=5","-an","-threads","2","-c:v",
                            "libx264","-pix_fmt","yuv420p",str(render_dir / f"{clip}.mp4")],
                           check=True,timeout=30)
            mixed = assemble(root,uuid4(),[clip],"16:9",audio_layers=[
                {"soundtrack_id":str(music),"kind":"music","start_ms":500,"volume_percent":50},
                {"soundtrack_id":str(effect),"kind":"effect","start_ms":1500,"volume_percent":25},
            ])

            def amplitudes(time):
                data = subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-ss",str(time),"-i",str(mixed),
                                       "-t","0.2","-map","0:a:0","-ac","1","-f","s16le","-"],
                                      check=True,capture_output=True,timeout=30).stdout
                a = [x[0] for x in struct.iter_unpack("<h",data)]
                self.assertTrue(a)
                def strength(hz):
                    radians = 2*math.pi*hz/48000
                    left = sum(v*math.sin(i*radians) for i,v in enumerate(a))
                    right = sum(v*math.cos(i*radians) for i,v in enumerate(a))
                    return 2*math.hypot(left,right)/len(a)
                return [strength(440),strength(880)]

            self.assertLess(max(amplitudes(0.1)),25)
            music_only = amplitudes(0.85)
            self.assertGreater(music_only[0],3000)
            self.assertLess(music_only[1],25)
            both = amplitudes(1.8)
            self.assertAlmostEqual(both[1]/both[0],0.5,delta=0.08)
            effect_only = amplitudes(2.8)
            self.assertLess(effect_only[0],25)
            self.assertGreater(effect_only[1],1300)
