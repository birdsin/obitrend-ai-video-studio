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
