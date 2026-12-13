"""Authentication service delegating all identity operations to Supabase Auth."""

import logging
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import (
    AppError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    ServiceUnavailableError,
)
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.auth import (
    AuthResponse,
    AuthSessionTokens,
    AuthUserSummary,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshSessionRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
)

logger = logging.getLogger(__name__)


def _extract_user_summary(user: Any) -> AuthUserSummary:
    metadata = getattr(user, "user_metadata", None) or {}
    return AuthUserSummary(
        id=str(getattr(user, "id", "")),
        email=getattr(user, "email", None),
        full_name=metadata.get("full_name") if isinstance(metadata, dict) else None,
        email_verified=bool(getattr(user, "email_confirmed_at", None)),
    )


def _extract_session_tokens(session: Any) -> AuthSessionTokens | None:
    if session is None:
        return None
    access_token = getattr(session, "access_token", None)
    refresh_token = getattr(session, "refresh_token", None)
    if not access_token or not refresh_token:
        return None
    return AuthSessionTokens(
        access_token=str(access_token),
        refresh_token=str(refresh_token),
        token_type=str(getattr(session, "token_type", "bearer") or "bearer"),
        expires_in=getattr(session, "expires_in", None),
        expires_at=getattr(session, "expires_at", None),
    )


def _map_supabase_auth_error(exc: Exception) -> AppError:
    if isinstance(exc, AppError):
        return exc
    msg = str(exc) or "Authentication service error."
    lowered = msg.lower()
    if "already registered" in lowered or "already exists" in lowered:
        return ConflictError("An account with this email already exists.", code="EMAIL_EXISTS")
    if "email not confirmed" in lowered:
        return ForbiddenError(
            "Please verify your email address before signing in.",
            code="EMAIL_NOT_VERIFIED",
        )
    if "invalid login credentials" in lowered or "invalid grant" in lowered:
        return AuthenticationError("Invalid email or password.", code="INVALID_CREDENTIALS")
    if "rate limit" in lowered or "too many requests" in lowered:
        return AppError(
            "Too many authentication attempts. Please try again shortly.",
            code="RATE_LIMITED",
            status_code=429,
        )
    return BadRequestError(msg, code="AUTH_ERROR")


class AuthService:
    """Handles Supabase Auth registration, login, verification, recovery & sessions."""

    def __init__(self, settings: Settings, provider: SupabaseClientProvider) -> None:
        self._settings = settings
        self._provider = provider

    def register(self, payload: RegisterRequest) -> AuthResponse:
        client = self._provider.get_anon_client()
        redirect = payload.email_redirect_to or self._settings.mobile_redirect_url

        try:
            res = client.auth.sign_up(
                {
                    "email": payload.email,
                    "password": payload.password,
                    "options": {
                        "data": {"full_name": payload.full_name.strip()},
                        "email_redirect_to": redirect,
                    },
                }
            )
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            raise _map_supabase_auth_error(exc) from exc

        user = getattr(res, "user", None)
        if user is None:
            raise BadRequestError("Supabase did not return a user record.", code="SIGNUP_FAILED")

        session = _extract_session_tokens(getattr(res, "session", None))
        requires_verification = session is None or not bool(getattr(user, "email_confirmed_at", None))
        return AuthResponse(
            user=_extract_user_summary(user),
            session=session,
            requires_email_verification=requires_verification,
            message=(
                "Account created. Check your email to verify your address."
                if requires_verification
                else "Account created and verified."
            ),
        )

    def login(self, payload: LoginRequest) -> AuthResponse:
        client = self._provider.get_anon_client()
        try:
            res = client.auth.sign_in_with_password(
                {"email": payload.email, "password": payload.password}
            )
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            raise _map_supabase_auth_error(exc) from exc

        user = getattr(res, "user", None)
        session = _extract_session_tokens(getattr(res, "session", None))
        if user is None or session is None:
            raise AuthenticationError("Invalid credentials or unverified session.", code="LOGIN_FAILED")

        return AuthResponse(
            user=_extract_user_summary(user),
            session=session,
            requires_email_verification=not bool(getattr(user, "email_confirmed_at", None)),
            message="Signed in successfully.",
        )

    def refresh_session(self, payload: RefreshSessionRequest) -> AuthResponse:
        client = self._provider.get_anon_client()
        try:
            res = client.auth.refresh_session(payload.refresh_token)
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            raise AuthenticationError(f"Unable to refresh session: {exc}") from exc

        user = getattr(res, "user", None)
        session = _extract_session_tokens(getattr(res, "session", None))
        if user is None or session is None:
            raise AuthenticationError("Refresh token expired or invalid.")

        return AuthResponse(
            user=_extract_user_summary(user),
            session=session,
            requires_email_verification=not bool(getattr(user, "email_confirmed_at", None)),
            message="Session refreshed.",
        )

    def logout(self, current_user: AuthenticatedUser) -> MessageResponse:
        # Ensure Supabase is configured and revoke the session statelessly via GoTrue REST API.
        self._provider.get_anon_client()
        url = self._settings.supabase_url.strip().rstrip("/")
        anon_key = (
            self._settings.supabase_anon_key.get_secret_value().strip()
            if self._settings.supabase_anon_key
            else ""
        )
        try:
            response = httpx.post(
                f"{url}/auth/v1/logout?scope=global",
                headers={
                    "apikey": anon_key,
                    "Authorization": f"Bearer {current_user.access_token}",
                },
                timeout=10.0,
            )
            if response.status_code >= 400 and response.status_code not in (401, 403, 404):
                logger.warning(
                    "Supabase logout returned status %s for user %s",
                    response.status_code,
                    current_user.id,
                )
        except Exception as exc:
            logger.warning("Supabase logout request failed for user %s: %s", current_user.id, exc)
        return MessageResponse(message="Signed out successfully.")

    def resend_verification(self, payload: ResendVerificationRequest) -> MessageResponse:
        client = self._provider.get_anon_client()
        redirect = payload.email_redirect_to or self._settings.mobile_redirect_url
        try:
            client.auth.resend(
                {
                    "type": "signup",
                    "email": payload.email,
                    "options": {"email_redirect_to": redirect},
                }
            )
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            raise _map_supabase_auth_error(exc) from exc

        return MessageResponse(
            message="If the account exists and is unverified, a verification email has been sent."
        )

    def forgot_password(self, payload: ForgotPasswordRequest) -> MessageResponse:
        client = self._provider.get_anon_client()
        redirect = payload.redirect_to or self._settings.mobile_redirect_url
        try:
            client.auth.reset_password_for_email(
                payload.email,
                {"redirect_to": redirect},
            )
        except ServiceUnavailableError:
            raise
        except Exception as exc:
            raise _map_supabase_auth_error(exc) from exc

        return MessageResponse(
            message="If an account matches that email, a password reset link has been sent."
        )

    def reset_password(
        self,
        current_user: AuthenticatedUser,
        payload: ResetPasswordRequest,
    ) -> MessageResponse:
        # Stateless GoTrue PUT /auth/v1/user using the verified recovery Bearer JWT.
        self._provider.get_anon_client()
        url = self._settings.supabase_url.strip().rstrip("/")
        anon_key = (
            self._settings.supabase_anon_key.get_secret_value().strip()
            if self._settings.supabase_anon_key
            else ""
        )
        try:
            response = httpx.put(
                f"{url}/auth/v1/user",
                headers={
                    "apikey": anon_key,
                    "Authorization": f"Bearer {current_user.access_token}",
                    "Content-Type": "application/json",
                },
                json={"password": payload.new_password},
                timeout=10.0,
            )
        except Exception as exc:
            raise BadRequestError(f"Unable to reach Supabase Auth: {exc}", code="AUTH_ERROR") from exc

        if response.status_code == 401:
            raise AuthenticationError("Recovery session expired or invalid.")
        if response.status_code >= 400:
            detail = response.text
            try:
                parsed = response.json()
                detail = parsed.get("msg") or parsed.get("error_description") or detail
            except Exception:
                pass
            raise BadRequestError(detail or "Unable to update password.", code="AUTH_ERROR")

        return MessageResponse(message="Password updated successfully.")
