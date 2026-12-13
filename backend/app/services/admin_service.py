"""Role-protected administrative user & profile management service."""

from app.core.errors import BadRequestError, NotFoundError
from app.core.security import AdminUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminUserSummary,
    AdminUserUpdateRequest,
)


class AdminService:
    """Executes privileged server-side queries only after require_admin verification."""

    def __init__(self, provider: SupabaseClientProvider) -> None:
        self._provider = provider

    def get_overview(self) -> AdminOverviewResponse:
        client = self._provider.get_service_client()
        users_res = client.table("users").select("id, account_status").execute()
        users_rows = getattr(users_res, "data", None) or []

        bp_res = client.table("business_profiles").select("id, is_public").execute()
        bp_rows = getattr(bp_res, "data", None) or []

        return AdminOverviewResponse(
            total_users=len(users_rows),
            active_users=sum(1 for u in users_rows if u.get("account_status") == "active"),
            total_business_profiles=len(bp_rows),
            public_business_profiles=sum(1 for b in bp_rows if b.get("is_public")),
        )

    def list_users(self) -> list[AdminUserSummary]:
        client = self._provider.get_service_client()
        users_res = (
            client.table("users")
            .select("id, email, role, account_status, created_at, updated_at")
            .order("created_at", desc=True)
            .execute()
        )
        users_rows = getattr(users_res, "data", None) or []

        profiles_res = (
            client.table("user_profiles")
            .select("user_id, full_name, onboarding_completed")
            .execute()
        )
        profile_map = {
            row["user_id"]: row for row in (getattr(profiles_res, "data", None) or [])
        }

        bp_res = client.table("business_profiles").select("user_id").execute()
        bp_counts: dict[str, int] = {}
        for row in getattr(bp_res, "data", None) or []:
            uid = row.get("user_id")
            if uid:
                bp_counts[uid] = bp_counts.get(uid, 0) + 1

        result: list[AdminUserSummary] = []
        for u in users_rows:
            uid = str(u["id"])
            prof = profile_map.get(uid, {})
            result.append(
                AdminUserSummary(
                    id=uid,
                    email=u.get("email"),
                    role=u.get("role", "user"),
                    account_status=u.get("account_status", "active"),
                    full_name=prof.get("full_name"),
                    onboarding_completed=bool(prof.get("onboarding_completed", False)),
                    business_profile_count=bp_counts.get(uid, 0),
                    created_at=u["created_at"],
                    updated_at=u["updated_at"],
                )
            )
        return result

    def update_user(
        self,
        admin: AdminUser,
        target_user_id: str,
        payload: AdminUserUpdateRequest,
    ) -> AdminUserSummary:
        updates = payload.model_dump(exclude_none=True)
        if not updates:
            raise BadRequestError("Provide role or account_status to update.")
        if target_user_id == admin.id and (
            updates.get("role") == "user" or updates.get("account_status") in ("suspended", "deleted")
        ):
            raise BadRequestError(
                "Administrators cannot demote or suspend their own active account.",
                code="SELF_MODIFICATION_BLOCKED",
            )

        client = self._provider.get_service_client()
        res = (
            client.table("users")
            .update(updates)
            .eq("id", target_user_id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Target user not found.")

        matching = [u for u in self.list_users() if u.id == target_user_id]
        if not matching:
            raise NotFoundError("Target user not found.")
        return matching[0]
