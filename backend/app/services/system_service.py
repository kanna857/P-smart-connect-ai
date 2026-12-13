"""System introspection service for health, status, and safe config."""

from datetime import UTC, datetime
import platform
import time

from app.core.config import Settings
from app.database.connection import DatabaseManager
from app.schemas.system import (
    DependencyCheck,
    HealthResponse,
    PublicConfigResponse,
    StatusResponse,
)


class SystemService:
    """Computes live application health, status, and public configuration."""

    def __init__(
        self,
        settings: Settings,
        db_manager: DatabaseManager,
        started_at: float | None = None,
    ) -> None:
        self._settings = settings
        self._db_manager = db_manager
        self._started_at = started_at if started_at is not None else time.monotonic()

    def get_health(self) -> HealthResponse:
        """Return actual application health and dependency configuration state."""
        db_status = self._db_manager.check_connection()
        ai_configured = bool(self._settings.ai_engine_url.strip())

        overall_status = "degraded" if db_status.status == "error" else "healthy"
        uptime = round(max(0.0, time.monotonic() - self._started_at), 3)

        return HealthResponse(
            status=overall_status,
            service="smartconnect-backend",
            version=self._settings.app_version,
            environment=self._settings.app_env,
            timestamp=datetime.now(UTC),
            uptime_seconds=uptime,
            checks={
                "api": DependencyCheck(
                    configured=True,
                    status="ok",
                    detail="FastAPI service is running.",
                ),
                "database": DependencyCheck(
                    configured=db_status.configured,
                    status=db_status.status,
                    detail=db_status.detail,
                ),
                "ai_engine": DependencyCheck(
                    configured=ai_configured,
                    status="configured" if ai_configured else "not_configured",
                    detail=(
                        f"AI engine target configured ({self._settings.ai_engine_url})."
                        if ai_configured
                        else "AI_ENGINE_URL is not configured."
                    ),
                ),
            },
        )

    def get_status(self) -> StatusResponse:
        """Return runtime status and active capability availability."""
        return StatusResponse(
            service="smartconnect-backend",
            version=self._settings.app_version,
            environment=self._settings.app_env,
            phase="phase-2-auth-profiles",
            python_version=platform.python_version(),
            ready=True,
            capabilities={
                "health_check": True,
                "swagger_docs": True,
                "authentication": self._settings.has_supabase_config,
                "profiles_and_vcf": True,
                "card_scanning": False,
                "database_connected": self._db_manager.check_connection().status == "connected",
            },
        )

    def get_public_config(self) -> PublicConfigResponse:
        """Return strictly non-secret configuration."""
        return PublicConfigResponse(**self._settings.get_public_config())
