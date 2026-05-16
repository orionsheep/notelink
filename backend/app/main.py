from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import routes_auth, routes_documents, routes_graph, routes_kb, routes_qa, routes_share, routes_tasks, routes_wiki
from app.core.config import get_settings
from app.core.errors import install_error_handlers, ok
from app.db.session import SessionLocal, engine
from app.services.demo_seed import ensure_demo_user
from app.workers.local_batch import recover_stale_celery_document_tasks


def create_app() -> FastAPI:
    settings = get_settings()
    Path(settings.kb_data_dir).mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.app_env != "production":
            async with SessionLocal() as db:
                await ensure_demo_user(db, reset_password=True)
            await recover_stale_celery_document_tasks()
        yield

    app = FastAPI(title="NoteLink MVP API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)

    @app.get("/api/health")
    async def health():
        db_ok = False
        pgvector_ok = False
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_ok = True
            if conn.dialect.name == "postgresql":
                result = await conn.execute(text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"))
                pgvector_ok = bool(result.scalar_one())
            else:
                pgvector_ok = True
        return ok({"status": "ok", "database": db_ok, "pgvector": pgvector_ok})

    app.include_router(routes_auth.router, prefix="/api")
    app.include_router(routes_kb.router, prefix="/api")
    app.include_router(routes_documents.router, prefix="/api")
    app.include_router(routes_wiki.router, prefix="/api")
    app.include_router(routes_graph.router, prefix="/api")
    app.include_router(routes_qa.router, prefix="/api")
    app.include_router(routes_share.router, prefix="/api")
    app.include_router(routes_tasks.router, prefix="/api")
    return app


app = create_app()
