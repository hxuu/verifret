from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import Base, engine
from .guard import GuardMiddleware
from .pilot import accounts, acknowledgments, auto_review, redactions, reports, review_routes, router as pilot


def create_app(*, legacy: bool = False) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if legacy:
            Base.metadata.create_all(engine)
            settings.storage_dir.mkdir(parents=True, exist_ok=True)
        yield

    app = FastAPI(
        title="Verifret API", lifespan=lifespan,
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    # Added first so CORS wraps the guard and even a 429 carries CORS headers.
    app.add_middleware(GuardMiddleware)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Document-Metadata"], max_age=600,
    )
    app.include_router(pilot.router, prefix="/api")
    app.include_router(review_routes.router, prefix="/api")
    app.include_router(acknowledgments.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(redactions.router, prefix="/api")
    app.include_router(accounts.router, prefix="/api")
    app.include_router(auto_review.router, prefix="/api")
    if legacy:
        from .routers import checks, core

        app.include_router(core.router, prefix="/api")
        app.include_router(checks.router, prefix="/api")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "data_class": settings.data_class}

    return app


app = create_app(legacy=settings.enable_legacy_api and not settings.supabase_url)
