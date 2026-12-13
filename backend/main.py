"""FastAPI application factory and entrypoint for SmartConnect AI."""

from contextlib import asynccontextmanager
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.database.connection import DatabaseManager
from app.database.supabase_client import SupabaseClientProvider
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService
from app.services.connection_service import ConnectionService
from app.services.contact_service import ContactService
from app.services.extraction_service import ExtractionService
from app.services.profile_service import ProfileService
from app.services.scan_service import ScanService
from app.services.system_service import SystemService

logger = logging.getLogger(__name__)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = custom_settings or get_settings()
    configure_logging(settings.log_level)

    db_manager = DatabaseManager(settings)
    supabase_provider = SupabaseClientProvider(settings)
    auth_service = AuthService(settings=settings, provider=supabase_provider)
    profile_service = ProfileService(provider=supabase_provider)
    scan_service = ScanService(provider=supabase_provider)
    extraction_service = ExtractionService(settings=settings, provider=supabase_provider)
    contact_service = ContactService(provider=supabase_provider)
    connection_service = ConnectionService(provider=supabase_provider)
    admin_service = AdminService(provider=supabase_provider)
    system_service = SystemService(
        settings=settings,
        db_manager=db_manager,
        started_at=time.monotonic(),
    )

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        logger.info(
            "Starting %s v%s (%s)",
            settings.app_name,
            settings.app_version,
            settings.app_env,
        )
        yield
        db_manager.dispose()
        logger.info("Shutting down %s", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Universal AI-powered business card recognition and contact exchange API.",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.db_manager = db_manager
    app.state.supabase_provider = supabase_provider
    app.state.auth_service = auth_service
    app.state.profile_service = profile_service
    app.state.scan_service = scan_service
    app.state.extraction_service = extraction_service
    app.state.contact_service = contact_service
    app.state.connection_service = connection_service
    app.state.admin_service = admin_service
    app.state.system_service = system_service

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health",
        }

    return app


app = create_app()
