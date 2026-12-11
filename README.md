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
Requirements: Node.js 20+, Python 3.11+, Docker Compose.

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
