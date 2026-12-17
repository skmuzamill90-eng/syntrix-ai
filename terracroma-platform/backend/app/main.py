"""SYNTRIX FastAPI Application Entrypoint."""
import logging
from contextlib import asynccontextmanager
import logging
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, auth, documents, intelligence, mines, notifications, rag, reports, users
from app.core.config import settings
from app.core.database import get_raw_conn, init_db
from app.core.security import hash_password
from app.services.document_service import resume_pending_document_processing
from app.services.embedding_service import initialize_embedding_model

logger = logging.getLogger(__name__)


def seed_defaults():
    conn = get_raw_conn()
    try:
        now = datetime.utcnow().isoformat()
        for role_name, desc in [
            ("admin", "Platform Administrator with full RBAC & Groq configuration access"),
            ("officer", "CMPDI/CIL Officer with document upload, RAG, and reporting access"),
            ("geologist", "Geological Analyst with data validation & conflict verification"),
            ("viewer", "Read-only access to reports and analytics"),
        ]:
            conn.execute(
                "INSERT OR IGNORE INTO roles (name, description, permissions_json) VALUES (?, ?, '[]')",
                (role_name, desc),
            )

        admin = conn.execute("SELECT id FROM users WHERE email = 'admin@syntrix.ai'").fetchone()
        if not admin:
            role_row = conn.execute("SELECT id FROM roles WHERE name = 'admin'").fetchone()
            conn.execute(
                """
                INSERT INTO users (email, full_name, hashed_password, role_id, role_name, department, is_active, created_at)
                VALUES (?, ?, ?, ?, 'admin', 'CMPDI Headquarters', 1, ?)
                """,
                ("admin@syntrix.ai", "System Administrator", hash_password("Admin@123"), role_row["id"] if role_row else None, now),
            )

        for mine_name, code, sub, state in [
            ("Mine A (Gevra OCP)", "MIN-A", "SECL / CMPDI", "Chhattisgarh"),
            ("Mine B (Dipka OCP)", "MIN-B", "SECL / CMPDI", "Chhattisgarh"),
            ("Mine C (Kusmunda OCP)", "MIN-C", "SECL / CMPDI", "Chhattisgarh"),
            ("Jharia Block II", "JHR-02", "BCCL / CMPDI", "Jharkhand"),
        ]:
            conn.execute(
                "INSERT OR IGNORE INTO mines (name, code, subsidiary, state, mineral_type, status, created_at) VALUES (?, ?, ?, ?, 'Coal', 'Active', ?)",
                (mine_name, code, sub, state, now),
            )
        conn.commit()
    finally:
        conn.close()


def create_app() -> FastAPI:
    init_db()
    seed_defaults()

    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        try:
            initialize_embedding_model()
        except Exception:
            logger.exception("Could not preload the configured embedding model.")
        resume_pending_document_processing()
        yield

    application = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = settings.API_V1_PREFIX
    application.include_router(auth.router, prefix=prefix)
    application.include_router(documents.router, prefix=prefix)
    application.include_router(rag.router, prefix=prefix)
    application.include_router(intelligence.router, prefix=prefix)
    application.include_router(analytics.router, prefix=prefix)
    application.include_router(reports.router, prefix=prefix)
    application.include_router(notifications.router, prefix=prefix)
    application.include_router(users.router, prefix=prefix)
    application.include_router(mines.router, prefix=prefix)

    @application.get("/health")
    def health():
        return {"status": "ok", "service": "SYNTRIX RAG Backend", "groq_configured": settings.is_groq_configured}

    return application


app = create_app()
