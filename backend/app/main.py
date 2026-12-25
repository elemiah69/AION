"""Point d'entrée de l'API AION."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.modules.agents.router import conversations_router
from app.modules.agents.router import router as agents_router
from app.modules.ai.router import router as ai_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.connectors.router import router as connectors_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(json_output=settings.is_production)
    app = FastAPI(
        title="AION API",
        version="0.1.0",
        description="API de la plateforme multi-agents AION",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    register_error_handlers(app)
    app.include_router(auth_router)
    app.include_router(audit_router)
    app.include_router(ai_router)
    app.include_router(agents_router)
    app.include_router(conversations_router)
    app.include_router(connectors_router)

    @app.get("/health", tags=["système"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
