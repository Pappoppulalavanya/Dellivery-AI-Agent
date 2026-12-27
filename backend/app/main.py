"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.database import init_database, make_engine, make_session_factory
from app.logging_utils import setup_logging
from app.services.catalog import seed_brands
from app.tms.client import TmsClient


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    init_database(engine)
    with session_factory() as db:
        seed_brands(db)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield

    app = FastAPI(title="Dellivery AI Delivery Recovery", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.get("/health")
    def root_health():
        return {
            "status": "ok",
            "service": "dellivery-recovery-agent",
            "tms_configured": bool(settings.tms_api_key),
            "llm_provider": settings.llm_provider,
            "gemini_configured": bool(settings.gemini_api_key),
            "eval_api_enabled": bool(settings.enable_eval_api),
            "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
        }

    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.sync_status = {"running": False, "imported": 0, "error": ""}
    # In-memory store for eval caller keys only (never written to DB or logged).
    app.state.eval_keys = {}

    def tms_factory(api_key: str) -> TmsClient:
        return TmsClient(
            api_key=api_key,
            base_url=settings.tms_base_url,
            max_retries=settings.tms_max_retries,
            limit=settings.tms_rate_limit,
            window_seconds=settings.tms_rate_window_seconds,
        )

    app.state.tms_factory = tms_factory
    return app


app = create_app()
