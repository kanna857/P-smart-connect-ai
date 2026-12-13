"""Pydantic response schemas for system health, status, and config endpoints."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class DependencyCheck(BaseModel):
    """Status of an external dependency or integration."""

    configured: bool
    status: str
    detail: str


class HealthResponse(BaseModel):
    """Response model for GET /api/v1/health."""

    status: Literal["healthy", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    uptime_seconds: float
    checks: dict[str, DependencyCheck]


class StatusResponse(BaseModel):
    """Response model for GET /api/v1/status."""

    service: str
    version: str
    environment: str
    phase: str
    python_version: str
    ready: bool
    capabilities: dict[str, bool]


class PublicConfigResponse(BaseModel):
    """Response model for GET /api/v1/config (strictly non-secret values)."""

    app_name: str
    app_version: str
    environment: str
    api_v1_prefix: str
    integrations: dict[str, bool]
    features: dict[str, Any]
