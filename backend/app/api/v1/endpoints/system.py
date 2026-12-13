"""System health, status, and public configuration endpoints."""

from fastapi import APIRouter, Request

from app.schemas.system import HealthResponse, PublicConfigResponse, StatusResponse
from app.services.system_service import SystemService

router = APIRouter(tags=["System"])


def _get_system_service(request: Request) -> SystemService:
    """Resolve SystemService from FastAPI app state."""
    return request.app.state.system_service


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application health check",
    description="Returns live FastAPI application health, uptime, and dependency status.",
)
def get_health(request: Request) -> HealthResponse:
    """Return actual application health status."""
    return _get_system_service(request).get_health()


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="Runtime and phase status",
    description="Returns backend readiness, runtime details, and Phase 1 capability flags.",
)
def get_status(request: Request) -> StatusResponse:
    """Return runtime status and active capabilities."""
    return _get_system_service(request).get_status()


@router.get(
    "/config",
    response_model=PublicConfigResponse,
    summary="Public client-safe configuration",
    description="Returns non-secret environment metadata safe for client consumption.",
)
def get_config(request: Request) -> PublicConfigResponse:
    """Return strictly non-secret application configuration."""
    return _get_system_service(request).get_public_config()
