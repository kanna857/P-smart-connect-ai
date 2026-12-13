"""Genuine Supabase client factory (anon, user-scoped RLS, and server-only)."""

from supabase import Client, ClientOptions, create_client

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError


class SupabaseClientProvider:
    """Provides real Supabase clients configured from environment settings.

    Raises ServiceUnavailableError (HTTP 503) if required Supabase credentials
    are not configured, rather than returning fake responses.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _ensure_anon_config(self) -> tuple[str, str]:
        if not self._settings.has_supabase_config or self._settings.supabase_anon_key is None:
            raise ServiceUnavailableError(
                "Supabase Auth/API is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY.",
                code="SUPABASE_NOT_CONFIGURED",
            )
        return (
            self._settings.supabase_url.strip(),
            self._settings.supabase_anon_key.get_secret_value().strip(),
        )

    def get_anon_client(self) -> Client:
        """Create a Supabase client with the public anon key (for auth flows & public RPC)."""
        url, anon_key = self._ensure_anon_config()
        return create_client(
            url,
            anon_key,
            options=ClientOptions(
                auto_refresh_token=False,
                persist_session=False,
            ),
        )

    def get_user_client(self, access_token: str) -> Client:
        """Create a Supabase client authenticated as the user so RLS (auth.uid()) applies."""
        url, anon_key = self._ensure_anon_config()
        return create_client(
            url,
            anon_key,
            options=ClientOptions(
                auto_refresh_token=False,
                persist_session=False,
                headers={"Authorization": f"Bearer {access_token}"},
            ),
        )

    def get_service_client(self) -> Client:
        """Create a privileged server-side Supabase client (service_role only)."""
        if (
            not self._settings.has_supabase_service_role
            or self._settings.supabase_service_role_key is None
        ):
            raise ServiceUnavailableError(
                "Supabase service role key is not configured.",
                code="SUPABASE_SERVICE_ROLE_NOT_CONFIGURED",
            )
        return create_client(
            self._settings.supabase_url.strip(),
            self._settings.supabase_service_role_key.get_secret_value().strip(),
            options=ClientOptions(
                auto_refresh_token=False,
                persist_session=False,
            ),
        )
