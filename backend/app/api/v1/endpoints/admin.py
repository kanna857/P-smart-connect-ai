"""Role-protected administrative endpoints (requires active role='admin')."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.core.security import AdminUser, require_admin
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminUserSummary,
    AdminUserUpdateRequest,
)
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["Administration"])


def _get_admin_service(request: Request) -> AdminService:
    return request.app.state.admin_service


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    request: Request,
    _admin: AdminUser = Depends(require_admin),
) -> AdminOverviewResponse:
    return _get_admin_service(request).get_overview()


@router.get("/users", response_model=list[AdminUserSummary])
def list_admin_users(
    request: Request,
    _admin: AdminUser = Depends(require_admin),
) -> list[AdminUserSummary]:
    return _get_admin_service(request).list_users()


@router.patch("/users/{user_id}", response_model=AdminUserSummary)
def update_admin_user(
    user_id: UUID,
    payload: AdminUserUpdateRequest,
    request: Request,
    admin: AdminUser = Depends(require_admin),
) -> AdminUserSummary:
    return _get_admin_service(request).update_user(admin, str(user_id), payload)
