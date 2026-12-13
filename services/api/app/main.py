import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.health import router as health_router
from app.routes.projects import router as projects_router
from app.routes.generations import router as generations_router

app = FastAPI(title="OBITREND AI Video Studio API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("WEB_ORIGINS", "http://localhost:3000").split(",") if origin.strip() and origin.strip() != "*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(projects_router, prefix="/api")
app.include_router(generations_router, prefix="/api")

from app.routes.media import router as media_router
app.include_router(media_router, prefix="/api")

from app.routes.exports import router as exports_router
app.include_router(exports_router, prefix="/api")

from app.routes.soundtracks import router as soundtracks_router
app.include_router(soundtracks_router, prefix="/api")
