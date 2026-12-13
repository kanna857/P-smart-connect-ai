"""Database configuration and connection verification helpers."""

from dataclasses import dataclass
import logging
from typing import Literal

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatabaseStatus:
    """Represents real database configuration and connectivity state."""

    configured: bool
    status: Literal["connected", "not_configured", "error"]
    detail: str


class DatabaseManager:
    """Manages SQLAlchemy engine lifecycle and honest connectivity checks."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine: Engine | None = None

    @property
    def is_configured(self) -> bool:
        """Return True if a non-placeholder database URL is available."""
        return self._settings.has_database_url

    def get_engine(self) -> Engine | None:
        """Lazily create a SQLAlchemy engine only when a real database URL is set."""
        if not self.is_configured or self._settings.database_url is None:
            return None
        if self._engine is None:
            url = self._settings.database_url.get_secret_value()
            self._engine = create_engine(url, pool_pre_ping=True, future=True)
        return self._engine

    def check_connection(self) -> DatabaseStatus:
        """Perform an honest database connectivity check without fabricating results."""
        if not self.is_configured:
            return DatabaseStatus(
                configured=False,
                status="not_configured",
                detail="DATABASE_URL is not configured or uses placeholder values.",
            )

        try:
            engine = self.get_engine()
            if engine is None:
                return DatabaseStatus(
                    configured=False,
                    status="not_configured",
                    detail="Database engine could not be initialized.",
                )
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return DatabaseStatus(
                configured=True,
                status="connected",
                detail="Database connection verified.",
            )
        except Exception as exc:
            logger.warning("Database connectivity check failed: %s", exc)
            return DatabaseStatus(
                configured=True,
                status="error",
                detail=f"Database connection failed: {type(exc).__name__}",
            )

    def dispose(self) -> None:
        """Dispose pooled database connections on shutdown."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
