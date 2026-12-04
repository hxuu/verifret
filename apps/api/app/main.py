from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import Base, engine
from .pilot import acknowledgments, reports, review_routes, router as pilot


def create_app(*, legacy: bool = False) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if legacy:
            Base.metadata.create_all(engine)
            settings.storage_dir.mkdir(parents=True, exist_ok=True)
        yield

    app = FastAPI(title="Verifret API", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"],
    )
    app.include_router(pilot.router, prefix="/api")
    app.include_router(review_routes.router, prefix="/api")
    app.include_router(acknowledgments.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    if legacy:
        from .routers import checks, core

        app.include_router(core.router, prefix="/api")
        app.include_router(checks.router, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_class": settings.data_class}

    return app


app = create_app(legacy=settings.enable_legacy_api and not settings.supabase_url)
