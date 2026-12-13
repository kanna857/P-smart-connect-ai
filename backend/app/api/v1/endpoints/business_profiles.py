"""Digital business profiles CRUD, customization, and VCF export endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.business_profile import (
    BusinessProfileCreateRequest,
    BusinessProfileResponse,
    BusinessProfileUpdateRequest,
)
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/business-profiles", tags=["Business Profiles"])


def _get_profile_service(request: Request) -> ProfileService:
    return request.app.state.profile_service


@router.get("", response_model=list[BusinessProfileResponse])
def list_business_profiles(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[BusinessProfileResponse]:
    return _get_profile_service(request).list_business_profiles(current_user)


@router.post("", response_model=BusinessProfileResponse, status_code=status.HTTP_201_CREATED)
def create_business_profile(
    payload: BusinessProfileCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    return _get_profile_service(request).create_business_profile(current_user, payload)


@router.get("/{profile_id}", response_model=BusinessProfileResponse)
def get_business_profile(
    profile_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    return _get_profile_service(request).get_business_profile(
        current_user, str(profile_id)
    )


@router.patch("/{profile_id}", response_model=BusinessProfileResponse)
def update_business_profile(
    profile_id: UUID,
    payload: BusinessProfileUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BusinessProfileResponse:
    return _get_profile_service(request).update_business_profile(
        current_user, str(profile_id), payload
    )


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_business_profile(
    profile_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    _get_profile_service(request).delete_business_profile(current_user, str(profile_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{profile_id}/vcf")
def download_business_profile_vcf(
    profile_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    vcf_text, filename = _get_profile_service(request).export_business_profile_vcf(
        current_user, str(profile_id)
    )
    return Response(
        content=vcf_text,
        media_type="text/vcard; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
