"""Personal profile, onboarding, and privacy settings endpoints."""

from fastapi import APIRouter, Depends, File, Request, UploadFile

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.profile import (
    OnboardingUpdateRequest,
    PersonalProfileResponse,
    PersonalProfileUpdateRequest,
    PrivacySettingsUpdateRequest,
)
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profiles", tags=["Personal Profiles & Privacy"])


def _get_profile_service(request: Request) -> ProfileService:
    return request.app.state.profile_service


@router.get("/me", response_model=PersonalProfileResponse)
def get_my_profile(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PersonalProfileResponse:
    return _get_profile_service(request).get_personal_profile(current_user)


@router.patch("/me", response_model=PersonalProfileResponse)
def update_my_profile(
    payload: PersonalProfileUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PersonalProfileResponse:
    return _get_profile_service(request).update_personal_profile(current_user, payload)


@router.patch("/me/onboarding", response_model=PersonalProfileResponse)
def update_my_onboarding(
    payload: OnboardingUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PersonalProfileResponse:
    return _get_profile_service(request).update_onboarding(current_user, payload)


@router.patch("/me/privacy", response_model=PersonalProfileResponse)
def update_my_privacy_settings(
    payload: PrivacySettingsUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PersonalProfileResponse:
    return _get_profile_service(request).update_privacy_settings(current_user, payload)


@router.post("/me/avatar", response_model=PersonalProfileResponse)
async def upload_my_avatar(
    request: Request,
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PersonalProfileResponse:
    content = await file.read()
    return _get_profile_service(request).upload_avatar(
        current_user,
        content=content,
        content_type=file.content_type,
    )
