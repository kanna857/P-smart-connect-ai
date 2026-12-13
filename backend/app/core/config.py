"""Application settings loaded from environment variables via Pydantic."""

from functools import lru_cache
from typing import Annotated, Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized backend configuration.

    Secret fields use SecretStr and are never included in public config responses.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "SmartConnect AI API"
    app_version: str = "0.1.0"
    app_env: str = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:8081",
            "http://localhost:19006",
        ]
    )

    # Server-side Supabase & database credentials (never expose publicly)
    supabase_url: str = ""
    supabase_anon_key: SecretStr | None = None
    supabase_service_role_key: SecretStr | None = None
    database_url: SecretStr | None = None

    # Auth & public URLs
    app_public_url: str = "http://localhost:3000"
    mobile_redirect_url: str = "smartconnect://auth/callback"

    # Downstream AI Engine (use explicit IPv4 loopback on Windows to avoid IPv6 localhost resolution delay)
    ai_engine_url: str = "http://127.0.0.1:8001"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Accept either a comma-separated string or a list of origins."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        return []

    @staticmethod
    def _is_real_secret(secret: SecretStr | None) -> bool:
        if not secret:
            return False
        raw = secret.get_secret_value().strip()
        if not raw:
            return False
        placeholders = ("placeholder", "your-supabase", "your-db-password", "your-project-id")
        return not any(token in raw for token in placeholders)

    @property
    def has_database_url(self) -> bool:
        """Return True if a non-placeholder database URL is configured."""
        return self._is_real_secret(self.database_url)

    @property
    def has_supabase_config(self) -> bool:
        """Return True if non-placeholder Supabase URL and anon key are configured."""
        url = self.supabase_url.strip()
        if not url or "your-project-id" in url:
            return False
        return self._is_real_secret(self.supabase_anon_key)

    @property
    def has_supabase_service_role(self) -> bool:
        """Return True if a non-placeholder Supabase service role key is configured."""
        return self.has_supabase_config and self._is_real_secret(self.supabase_service_role_key)

    def get_public_config(self) -> dict[str, Any]:
        """Return strictly non-secret configuration safe for public inspection."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "environment": self.app_env,
            "api_v1_prefix": self.api_v1_prefix,
            "integrations": {
                "database_configured": self.has_database_url,
                "supabase_configured": self.has_supabase_config,
                "ai_engine_configured": bool(self.ai_engine_url.strip()),
            },
            "features": {
                "auth_enabled": self.has_supabase_config,
                "ai_scanning_enabled": False,
                "phase": "phase-2-auth-profiles",
            },
        }


@lru_cache
def get_settings() -> Settings:
    """Cached settings accessor."""
    return Settings()
