import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import api
from app.core.config import settings
from app.services.tegrastats_service import start_tegrastats_logger


def create_app() -> FastAPI:

    app = FastAPI(
        title="Fire & Smoke Detection API",
        description="VLM-based fire and smoke detection via RTSP streams on Jetson Orin",
        version="1.0.0",
    )

    app.include_router(api)

    # Serve snapshots folder as static files
    os.makedirs(settings.SNAPSHOT_DIR, exist_ok=True)
    app.mount(
        "/snapshots",
        StaticFiles(directory=settings.SNAPSHOT_DIR),
        name="snapshots"
    )

    start_tegrastats_logger()

    return app