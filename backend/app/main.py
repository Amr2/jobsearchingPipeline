"""FastAPI application entrypoint serving the REST API and built React UI."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import init_db
from app.routers import (
    applications,
    artifacts,
    health,
    jobs,
    network,
    pipeline,
    profiles,
    providers,
    settings as settings_router,
    skills,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize PostgreSQL tables cleanly on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(
        title="JobSearchingPipeline API",
        version="0.1.0",
        description="Hybrid job search, PostgreSQL tracker, and Gemini ATS CV evaluation pipeline.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for router in (
        health.router,
        providers.router,
        settings_router.router,
        profiles.router,
        pipeline.router,
        jobs.router,
        artifacts.router,
        applications.router,
        network.router,
        skills.router,
    ):
        app.include_router(router)

    dist_dir: Path = cfg.frontend_dist_dir
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    if dist_dir.exists() and (dist_dir / "index.html").exists():

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API route not found")
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
