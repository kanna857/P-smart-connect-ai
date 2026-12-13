"""Authenticated privacy-masked professional discovery endpoints (Phase 4.1)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.business_profile import (
    DiscoverProfessionalsResponse,
    PublicBusinessProfileResponse,
)
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/discover", tags=["Professional Discovery"])


def _get_profile_service(request: Request) -> ProfileService:
    return request.app.state.profile_service


@router.get("", response_model=DiscoverProfessionalsResponse)
def search_discoverable_professionals(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    skill: str | None = Query(default=None, max_length=80),
    industry: str | None = Query(default=None, max_length=80),
    location: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DiscoverProfessionalsResponse:
    return _get_profile_service(request).discover_professionals(
        current_user,
        query=q,
        skill=skill,
        industry=industry,
        location=location,
        limit=limit,
        offset=offset,
    )


@router.get("/profiles/{profile_id}", response_model=PublicBusinessProfileResponse)
def get_discoverable_profile_detail(
    profile_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PublicBusinessProfileResponse:
    return _get_profile_service(request).get_discover_profile_detail(
        current_user, str(profile_id)
    )
