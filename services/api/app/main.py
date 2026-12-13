from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.health import router as health_router
from app.routes.projects import router as projects_router
from app.routes.generations import router as generations_router

app = FastAPI(title="OBITREND AI Video Studio API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(projects_router, prefix="/api")
app.include_router(generations_router, prefix="/api")

from app.routes.media import router as media_router
app.include_router(media_router, prefix="/api")

from app.routes.references import router as references_router
app.include_router(references_router, prefix="/api")

from app.routes.screenplays import router as screenplays_router
app.include_router(screenplays_router, prefix="/api")

from app.routes.jobs import router as jobs_router
app.include_router(jobs_router, prefix="/api")

from app.routes.payments import router as payments_router
app.include_router(payments_router, prefix="/api")
