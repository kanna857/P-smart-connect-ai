"""FastAPI security dependencies verifying live Supabase Auth JWT sessions and RBAC."""

from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import AuthenticationError, ForbiddenError, ServiceUnavailableError
from app.database.supabase_client import SupabaseClientProvider

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified Supabase user context derived from a valid Bearer access token."""

    id: str
    email: str | None
    email_verified: bool
    access_token: str


@dataclass(frozen=True)
class AdminUser(AuthenticatedUser):
    """Authenticated user verified to hold an active admin role in public.users."""

    role: str


def get_supabase_provider(request: Request) -> SupabaseClientProvider:
    """Resolve SupabaseClientProvider from FastAPI app state."""
    return request.app.state.supabase_provider


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    provider: SupabaseClientProvider = Depends(get_supabase_provider),
) -> AuthenticatedUser:
    """Validate Bearer token against Supabase Auth and return the verified user."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AuthenticationError("Missing or invalid Bearer authorization header.")

    token = credentials.credentials.strip()
    try:
        client = provider.get_anon_client()
        user_response = client.auth.get_user(token)
    except ServiceUnavailableError:
        raise
    except Exception as exc:
        raise AuthenticationError(f"Invalid or expired session token: {exc}") from exc

    user = getattr(user_response, "user", None)
    if user is None or not getattr(user, "id", None):
        raise AuthenticationError("Unable to verify authenticated Supabase user.")

    return AuthenticatedUser(
        id=str(user.id),
        email=getattr(user, "email", None),
        email_verified=bool(getattr(user, "email_confirmed_at", None)),
        access_token=token,
    )


def require_admin(
    current_user: AuthenticatedUser = Depends(get_current_user),
    provider: SupabaseClientProvider = Depends(get_supabase_provider),
) -> AdminUser:
    """Verify the authenticated user has role='admin' and account_status='active'."""
    service_client = provider.get_service_client()
    res = (
        service_client.table("users")
        .select("id, role, account_status")
        .eq("id", current_user.id)
        .limit(1)
        .execute()
    )
    rows = getattr(res, "data", None) or []
    if not rows:
        raise ForbiddenError("Administrator privileges required.", code="ADMIN_REQUIRED")

    record = rows[0]
    if record.get("account_status") != "active":
        raise ForbiddenError("Account is not active.", code="ACCOUNT_INACTIVE")
    if record.get("role") != "admin":
        raise ForbiddenError("Administrator privileges required.", code="ADMIN_REQUIRED")

    return AdminUser(
        id=current_user.id,
        email=current_user.email,
        email_verified=current_user.email_verified,
        access_token=current_user.access_token,
        role="admin",
    )
