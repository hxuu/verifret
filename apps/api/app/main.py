from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import Base, engine
from .routers import checks, core


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Development convenience. Production schema changes go through migrations (increment 2, DR-011).
    Base.metadata.create_all(engine)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="Import Control API",
    version="0.1.0",
    description="Increment 1: operations, documents, Stage 1 bank-dossier rules, supplier directives with approval, micro-import rules, audit log.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])
app.include_router(core.router, prefix="/api")
app.include_router(checks.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "data_class": settings.data_class}
