# OBITREND AI Video Studio

Independent, mobile-first AI video production platform. Release 1 focuses on African Cinema while reserving a shared architecture for animation, international cinema, football, and commercial video.

## Current status
This is a foundation scaffold, not a production-ready video-generation service. It includes a Next.js creator shell, FastAPI backend, PostgreSQL/Redis/MinIO development services, and an explicit model-worker boundary. No external paid generation API is wired in.

## Architecture
- `apps/web`: Next.js + TypeScript creator interface
- `services/api`: FastAPI application API
- `infra`: local development services
- `docs`: architecture, roadmap, safety and model governance
- Future GPU workers: separate self-hosted inference processes consuming queued jobs

## Local development
Requirements: Node.js 20.9+ (22 recommended), Python 3.11+, Docker Compose.

1. Copy `.env.example` to `.env` and replace development secrets.
2. Start infrastructure: `docker compose -f infra/docker-compose.yml up -d`
3. API:
   ```bash
   cd services/api
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
4. Web:
   ```bash
   cd apps/web
   npm install
   npm run dev
   ```

The web app expects `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

## Safety
Never commit real API keys, database passwords, model weights, user uploads, or production credentials. Keep the Fashion Creator repository and deployment separate.

## Private creator workspace

Apply every SQL file in `infra/migrations/` in filename order to the Video Studio database. For local development, export the backend settings in `.env.example` before starting Uvicorn, or pass them with `--env-file`. Set `PRIVATE_MEDIA_ROOT` to a private writable directory outside any public web directory. Use a persistent volume for single-server tests; do not use ephemeral storage or multiple API replicas until production object storage is connected.

Configure a public OpenID Connect web client using authorization code + PKCE, with the Studio home URL as the exact registered redirect. The API expects an RS256 or ES256 access JWT with a UUID subject and the configured issuer and audience. Register the API audience in the identity provider; the access token, not the ID token, must contain it. Set `NEXT_PUBLIC_OIDC_AUTHORITY`, `NEXT_PUBLIC_OIDC_CLIENT_ID` and `NEXT_PUBLIC_API_BASE_URL` in the web build, and restrict `WEB_ORIGINS` to your web app. Run the web app over HTTPS outside localhost.

A signed-in creator can create a private draft, save and reopen a screenplay, upload and lock reference images, and assign them to scenes or shots. The 12-second planner allocates timing only. The locked reference list records which images a shot should use; it does not generate or preserve faces in a render.

`cd services/api && python -m unittest discover -v` runs standalone tests. Set `OBITREND_TEST_DATABASE_URL` to a dedicated disposable database to also run the PostgreSQL, signed JWT, private media and screenplay integration tests. Do not point tests at production. Keep a request body limit at the production reverse proxy (allow about 12 MB for current Studio requests).

## Optional self-hosted rendering

Generation is off by default. The initial worker aims to produce a **silent five-second clip** in landscape or portrait from a prompt and, optionally, one private image. This is not multi-shot rendering, voice, lip-sync, visual identity guarantees or long-film export.

1. Provision an isolated CUDA host separately. Review the [Wan 2.2 source](https://github.com/Wan-Video/Wan2.2) and [TI2V-5B model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B), license and hardware requirements before choosing a machine. Pin and review the exact upstream revision and install its dependencies and local weights separately. No weights or paid API credentials belong in this repository.
2. Install FFmpeg and ffprobe, mount the same private media volume used by the API, and apply migration `003_renders.sql`. Configure a restricted DB login, `WAN_REPO_DIR`, `WAN_CHECKPOINT_DIR`, and optionally `WAN_PYTHON`. Isolate worker networking and set runtime resource limits before accepting public prompts.
3. In a private test environment, set `ENABLE_SELF_HOSTED_RENDER=true` on the API and the worker, and run `python -m app.workers.wan` from `services/api`. The API accepts new jobs only when it sees a recent worker heartbeat. One worker claims each job; the API releases a download only after an MP4 passes validation. Failed jobs don't retry automatically.
4. Render one neutral text clip and one image clip, then verify content, five-second duration, playback and private access. The queue and media checks do not substitute for this GPU test. Set global usage and infrastructure limits before enabling public access.

## Android web install

An HTTPS production build includes a Web App Manifest, icons and an offline message. In supported Android browsers, use **Install Studio** when it appears, or the browser’s **Add to Home screen** menu. The service worker does not cache login responses or private projects. This is an installable web app, not an Android APK or a Play Store release. Test sign-in and installation against the deployed HTTPS origin before distribution.

## Assemble and download a cut

Apply migration `004_exports.sql`, set `ENABLE_CPU_EXPORT=true` for the API and CPU worker, and run `python -m app.workers.assemble` from `services/api` on a server with FFmpeg and the shared private media volume. This worker needs no GPU. Select, reorder and join up to 60 completed clips from a single project, with a five-minute and 192 MiB maximum MP4. Imports can be five or ten seconds; AI previews are five seconds. Imported clips and AI previews can be mixed in the same cut. There is no full-length film assembly in this version. The output is private and available only after a duration and format check.

Assign completed previews to shots in the screenplay, then save it. **Use saved shot order** copies those selections into the assembly list. Unassigned shots are reported and skipped; the preview cut uses the actual clip lengths, even if the screenplay calls for longer shots.

## Download subtitles

Save a screenplay with dialogue, then choose **Download screenplay SRT** for your planned timeline or **Download saved preview SRT** for the available assigned clips in saved shot order. Preview subtitles only match a cut using **Use saved shot order** without reordering or trimming. Both files preserve the written dialogue and use one estimated cue per speaking shot. They do not transcribe, translate, generate speech or match it to recorded audio.


### Optional audio timeline

Apply migrations `005_soundtracks.sql` and `006_audio_layers.sql`. From **Assemble a cut → Audio timeline**, upload 16-bit PCM WAV files you have permission to use (mono or stereo, up to 8 MB and 60 seconds per file). Add up to four layers, label each as music, dialogue or a sound effect, and set its **Start time** and **Volume**. Each start is entered in seconds to three decimals; the worker mixes the selected layers into one AAC track at their selected timings. The mix is trimmed or padded at the end of the cut and peak-limited when layers overlap. Export with no layers and no clips with retained audio for a silent cut. Existing one-soundtrack exports remain available. The audio type is a label, not speech generation, audio separation, or lip-sync.


### Import your own footage (no GPU)

In a private test environment set `ENABLE_MP4_IMPORT=true` on the API, install FFmpeg with libx264 and ffprobe, and mount the same private media path as for export. No new database migration is needed. For an Internet-facing deployment, isolate the media processing runtime, keep FFmpeg patched, and use a reverse proxy with a 20 MiB request body limit and CPU/memory/process limits on the service. Imports default to off; each API process allows two concurrent uploads, and each account can save up to 24 imports per day.

In a landscape or portrait project choose **Import your own MP4**. Use footage you have permission to upload: an H.264 MP4 of 5–30 seconds, at most 20 MiB, 1920 pixels on either edge, 2,073,600 pixels total and 60 fps. Set **Trim start** (in seconds, with up to three decimals) to choose which five or ten seconds to keep. Leaving trim start at zero keeps the start of the source. The local preview does not upload the file; the API checks that the whole range fits before saving it at 24 fps. Studio fits the picture with bars if needed instead of cropping it. Source audio is off by default; uploaded metadata is never copied. The result stays private, can be played or downloaded, and works for shot assignments and ordered cuts just like an AI preview. Add dialogue, music or effects through the separate WAV audio timeline.


### Save an unfinished cut

Apply migration `007_cut_drafts.sql`. **Save cut draft** stores the clip order (including repeats) and up to four audio layers with their timing and volume in the private project. It does not export a video or edit the screenplay. After reopening the project, choose **Load saved cut**. You can keep one cut draft per project; if it changed elsewhere, Studio asks you to load that version before overwriting it.


### Mixed clip lengths

Stop the API and workers before applying migration `008_mixed_clip_lengths.sql`, then restart them from the same revision. Existing five-second clips, cut drafts and export records are preserved. The import form defaults to five seconds and can keep ten when enough footage remains after the trim start. The assembled cut and preview subtitles use the actual clip lengths, without changing the planned screenplay runtime. Apply migration `009_five_minute_cuts.sql` for the five-minute limit. Existing exports and cut drafts are kept. This is editing and export only; AI previews are still five seconds. If an export is too large, shorten the cut or use smaller clips.


### Original sound from imported footage

Apply migration `010_import_audio.sql`. During MP4 import, turn on **Keep original sound in cuts** to retain the selected segment of the first AAC audio track (mono or stereo). The imported video download stays silent; **Listen to original sound** opens the private retained audio. In assembled MP4s, that sound follows the clip and mixes with up to four added WAV layers. Existing imports and AI previews stay silent. This uses local CPU processing only.
