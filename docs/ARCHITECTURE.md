# Architecture decisions

## Product boundary
This is a new, independent product. Do not connect it to, overwrite, or deploy through the existing OBITREND Fashion Creator project.

## Release 1
African Cinema is the first fully implemented studio. Other studio categories are represented as product modules and will share project, asset, job, and export services.

## Service boundaries
1. Web/mobile client: project creation, reference management, progress, editing and export UX.
2. Application API: authentication, authorization, projects, credits, metadata and admin operations.
3. Orchestrator: validates requests, estimates compute cost, reserves credits, creates durable jobs and handles retries.
4. Model gateway: selects a registered model based on task, license, hardware and quality policy.
5. GPU workers: isolated inference processes; workers pull jobs and write outputs to object storage.
6. Media pipeline: FFmpeg validation, audio mixing, subtitles, concatenation and export.
7. PostgreSQL: authoritative metadata and transaction ledger.
8. Redis: queue/cache only; never the sole source of truth for credits or jobs.
9. Object storage: source references, generated assets and exports.

## Long-form film pipeline
A target runtime is a project specification, not one model call. The director planner creates a screenplay, scene plan, shot list, reference pack and dependency graph. Shots are rendered as individual jobs, reviewed, retried and assembled. A 60-minute film at 12 seconds per shot is 300 shots before additional inserts or retakes.

## Model independence
Initially self-host approved open-weight models. Keep adapters behind the model gateway. Maintain a model registry with version, license, commercial-use approval, hardware profile, task support, safety evaluation and provenance. Do not claim the platform has trained a foundation model until that is true.

## Reliability
Use durable job records, idempotency keys, bounded retries, worker heartbeats, dead-letter handling, resumable projects and export verification. Charge credits only through a server-side ledger after a valid reservation and settle/refund according to actual completed work.

## Security
Private media by default; signed short-lived upload/download URLs; ownership checks on every resource; admin MFA; secret manager; rate limits; audit logs; retention/deletion controls; malware and file-type validation.
