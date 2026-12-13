"""Authentication endpoints backed by Supabase Auth."""

from fastapi import APIRouter, Depends, Request

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.auth import (
    AuthResponse,
    AuthUserSummary,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshSessionRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


@router.post("/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, request: Request) -> AuthResponse:
    return _get_auth_service(request).register(payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request) -> AuthResponse:
    return _get_auth_service(request).login(payload)


@router.post("/refresh", response_model=AuthResponse)
def refresh_session(payload: RefreshSessionRequest, request: Request) -> AuthResponse:
    return _get_auth_service(request).refresh_session(payload)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    return _get_auth_service(request).logout(current_user)


@router.get("/me", response_model=AuthUserSummary)
def get_me(current_user: AuthenticatedUser = Depends(get_current_user)) -> AuthUserSummary:
    return AuthUserSummary(
        id=current_user.id,
        email=current_user.email,
        email_verified=current_user.email_verified,
    )


@router.post("/resend-verification", response_model=MessageResponse)
def resend_verification(
    payload: ResendVerificationRequest, request: Request
) -> MessageResponse:
    return _get_auth_service(request).resend_verification(payload)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, request: Request) -> MessageResponse:
    return _get_auth_service(request).forgot_password(payload)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    return _get_auth_service(request).reset_password(current_user, payload)
