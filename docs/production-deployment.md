# Production deployment

Proposed public hostname: studio.obitrend.com (placeholder, ownership and DNS not verified).
Deploy web and API over HTTPS, preferably behind one origin routing /api to FastAPI. Do not modify the Fashion Creator deployment.

## Configuration
Web build: NEXT_PUBLIC_API_URL (empty for same-origin routing), NEXT_PUBLIC_AUTH_ISSUER, NEXT_PUBLIC_AUTH_CLIENT_ID.
API: DATABASE_URL, AUTH_ISSUER, AUTH_AUDIENCE, AUTH_JWKS_URL, PRIVATE_MEDIA_ROOT, PRIVATE_RENDER_ROOT, PLAYBACK_SIGNING_SECRET (at least 32 random characters).
Worker: DATABASE_URL, PRIVATE_MEDIA_ROOT, PRIVATE_RENDER_ROOT, WAN_T2V_MODEL, WAN_I2V_MODEL. Shared private storage must be mounted consistently. Never commit credentials or model weights.

Apply SQL migrations in order to a dedicated PostgreSQL database. Configure OIDC public client with PKCE and correct HTTPS redirect URI, API audience and UUID subject. Restrict CORS to the deployed frontend if cross-origin. Keep GENERATION_QUEUE_ENABLED=false until worker preflight and end-to-end smoke tests pass.

## Release gates
- Verify CI build and API tests.
- Verify private project ownership and invalid token rejection.
- Verify GPU capacity, local model licensing and worker preflight.
- Generate a short test movie, verify audio, duration, playback, range requests and download.
- Redact signed playback query strings from access logs.
- Configure backups, storage quotas, rate limits and monitoring.
- Verify Android domain association and signing before publishing.
- Enable generation only after operational approval.

No live domain, GPU host or identity provider is provisioned by this document.
