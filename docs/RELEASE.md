# Release checklist

Keep development in the independent Video Studio repository. Public commits must contain only source code, test fixtures and documentation. Keep uploads, model weights, databases, secrets and local environment files private.

| Capability | Current scope | Acceptance before calling it ready |
| --- | --- | --- |
| Private creator workspace | Draft history, saved screenplays, and project-owned image references | Sign in with the deployed identity provider as two accounts. Create, reopen, and download from one; verify the other cannot see it. |
| Independent preview rendering | Optional local Wan adapter, PostgreSQL queue and owner-only MP4 downloads | Isolated CUDA host, reviewed pinned weights and dependencies, measured text-to-video and image-to-video smoke tests, configured storage and quota monitoring. |
| Final cut | CPU-only ordered export of up to 24 completed five-second clips with up to four optional timed WAV layers | Exercise the deployed export worker and confirm order, duration and playback on web and Android. |
| Long form | Film planner supports up to 120-minute targets; this does not render or export that duration | Per-shot planning and approvals, resumable render graph, a timed audio/caption track, chunked upload/download and long assembly with progress. Test a multi-scene short first. |
| Dialogue and sound | Dialogue stored as screenplay text, SRT downloads, and up to four optional user-supplied WAV layers per cut; generated clips are silent | Self-hosted voice and licensed audio sources, consent for any cloned voices, lip-sync and audio timing tests. |
| Studios | Categories can create draft projects using shared tools | Verify separate animation, football, international and commercial workflows and appropriate media rights. |
| Android | Installable web app assets; no APK or store release yet | Deployed HTTPS app, physical Android sign-in/install/playback test. Package and sign a native release separately if required. |
| Public service | Not deployed from this branch | Dedicated database, storage, identity provider, HTTPS, backups, abuse controls, cost limits and deployment approval. Never share infrastructure with Fashion Creator by default. |

## Order of release

1. Run the draft PR checks and test synthetic media locally.
2. Validate any identity provider and database on a private staging deployment.
3. Get one neutral five-second local GPU render and one image-based render before enabling public jobs; then test CPU assembly.
4. Run timed, repeatable checks before increasing clip length, concurrency or film length.
5. Keep open-weight self-hosting distinct from training an OBITREND-owned foundation model. A proprietary model requires a separate licensed dataset, training budget and quality/safety evaluation.

No paid video API, GPU hosting purchase, Play Store publication or production cutover is required for repository development.
