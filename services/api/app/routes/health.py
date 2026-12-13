import os

import psycopg
from fastapi import APIRouter

from app.project_store import connect
from app.render_store import ready

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    generation_ready = False
    if os.getenv("ENABLE_SELF_HOSTED_RENDER", "").lower() == "true":
        try:
            with connect() as conn:
                generation_ready = ready(conn)
        except (KeyError, psycopg.Error):
            pass
    return {"status": "ok", "service": "obitrend-video-api", "generation_ready": generation_ready}
