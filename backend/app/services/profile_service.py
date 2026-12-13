"""Profile, onboarding, privacy, business card, public card & VCF service."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.business_profile import (
    BusinessProfileCreateRequest,
    BusinessProfileResponse,
    BusinessProfileUpdateRequest,
    PublicBusinessProfileResponse,
)
from app.schemas.profile import (
    OnboardingUpdateRequest,
    PersonalProfileResponse,
    PersonalProfileUpdateRequest,
    PrivacySettingsUpdateRequest,
)
from app.utils.vcf import generate_business_card_vcf, sanitize_vcf_filename


class ProfileService:
    """Executes real PostgreSQL/PostgREST operations with user-scoped RLS."""

    def __init__(self, provider: SupabaseClientProvider) -> None:
        self._provider = provider

    # -------------------------------------------------------------------------
    # Personal Profile, Onboarding & Privacy
    # -------------------------------------------------------------------------

    def get_personal_profile(self, user: AuthenticatedUser) -> PersonalProfileResponse:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("user_profiles")
            .select("*")
            .eq("user_id", user.id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            # Ensure profile row exists for authenticated user if trigger had not run
            inserted = (
                client.table("user_profiles")
                .insert({"user_id": user.id})
                .execute()
            )
            inserted_rows = getattr(inserted, "data", None) or []
            if not inserted_rows:
                raise NotFoundError("Personal profile not found.")
            return PersonalProfileResponse(**inserted_rows[0])
        return PersonalProfileResponse(**rows[0])

    def update_personal_profile(
        self,
        user: AuthenticatedUser,
        payload: PersonalProfileUpdateRequest,
    ) -> PersonalProfileResponse:
        updates = payload.model_dump(exclude_none=True)
        if not updates:
            return self.get_personal_profile(user)

        client = self._provider.get_user_client(user.access_token)
        self.get_personal_profile(user)
        res = (
            client.table("user_profiles")
            .update(updates)
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Personal profile could not be updated.")
        return PersonalProfileResponse(**rows[0])

    def update_onboarding(
        self,
        user: AuthenticatedUser,
        payload: OnboardingUpdateRequest,
    ) -> PersonalProfileResponse:
        updates = payload.model_dump(exclude_none=True)
        if payload.onboarding_completed:
            updates["onboarding_step"] = "completed"
            updates["onboarding_completed_at"] = datetime.now(UTC).isoformat()
        else:
            updates["onboarding_completed_at"] = None

        client = self._provider.get_user_client(user.access_token)
        self.get_personal_profile(user)
        res = (
            client.table("user_profiles")
            .update(updates)
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Onboarding state could not be updated.")
        return PersonalProfileResponse(**rows[0])

    def update_privacy_settings(
        self,
        user: AuthenticatedUser,
        payload: PrivacySettingsUpdateRequest,
    ) -> PersonalProfileResponse:
        updates = payload.model_dump(exclude_none=True)
        if "device_contacts_consent" in updates:
            updates["device_contacts_consent_at"] = (
                datetime.now(UTC).isoformat() if updates["device_contacts_consent"] else None
            )

        if not updates:
            return self.get_personal_profile(user)

        client = self._provider.get_user_client(user.access_token)
        self.get_personal_profile(user)
        res = (
            client.table("user_profiles")
            .update(updates)
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Privacy settings could not be updated.")
        return PersonalProfileResponse(**rows[0])

    def upload_avatar(
        self,
        user: AuthenticatedUser,
        *,
        content: bytes,
        content_type: str | None,
    ) -> PersonalProfileResponse:
        allowed = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp",
        }
        mime = (content_type or "").split(";")[0].strip().lower()
        if mime not in allowed:
            raise BadRequestError(
                "Unsupported image format. Allowed types: image/jpeg, image/png, image/webp.",
                code="INVALID_IMAGE_TYPE",
            )
        if not content or len(content) > 5 * 1024 * 1024:
            raise BadRequestError(
                "Avatar image must be non-empty and at most 5 MB.",
                code="INVALID_IMAGE_SIZE",
            )

        ext = allowed[mime]
        object_path = f"{user.id}/avatar.{ext}"
        client = self._provider.get_user_client(user.access_token)
        bucket = client.storage.from_("avatars")
        try:
            bucket.upload(
                path=object_path,
                file=content,
                file_options={"content-type": mime, "upsert": "false"},
            )
        except Exception as upload_exc:
            msg = str(upload_exc).lower()
            if "already exists" in msg or "duplicate" in msg or "409" in msg:
                # Replace without relying on storage.objects SELECT-based upsert when listing is disabled
                object_path = f"{user.id}/avatar-{uuid4().hex[:8]}.{ext}"
                bucket.upload(
                    path=object_path,
                    file=content,
                    file_options={"content-type": mime, "upsert": "false"},
                )
            else:
                raise
        public_url = bucket.get_public_url(object_path)

        self.get_personal_profile(user)
        res = (
            client.table("user_profiles")
            .update({"avatar_url": public_url})
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Personal profile could not be updated with avatar URL.")
        return PersonalProfileResponse(**rows[0])

    # -------------------------------------------------------------------------
    # Business Profiles (User-Owned, RLS-Scoped)
    # -------------------------------------------------------------------------

    def list_business_profiles(
        self, user: AuthenticatedUser
    ) -> list[BusinessProfileResponse]:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("business_profiles")
            .select("*")
            .eq("user_id", user.id)
            .order("is_default", desc=True)
            .order("created_at", desc=False)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        return [BusinessProfileResponse(**row) for row in rows]

    def get_business_profile(
        self, user: AuthenticatedUser, profile_id: str
    ) -> BusinessProfileResponse:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("business_profiles")
            .select("*")
            .eq("id", profile_id)
            .eq("user_id", user.id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Business profile not found.")
        return BusinessProfileResponse(**rows[0])

    def create_business_profile(
        self,
        user: AuthenticatedUser,
        payload: BusinessProfileCreateRequest,
    ) -> BusinessProfileResponse:
        client = self._provider.get_user_client(user.access_token)
        data: dict[str, Any] = payload.model_dump()
        data["user_id"] = user.id

        if payload.is_default:
            client.table("business_profiles").update({"is_default": False}).eq(
                "user_id", user.id
            ).eq("is_default", True).execute()

        try:
            res = client.table("business_profiles").insert(data).execute()
        except Exception as exc:
            if "public_slug" in str(exc).lower() or "duplicate" in str(exc).lower():
                raise ConflictError("This public slug is already taken.", code="SLUG_TAKEN") from exc
            raise

        rows = getattr(res, "data", None) or []
        if not rows:
            raise BadRequestError("Unable to create business profile.")
        return BusinessProfileResponse(**rows[0])

    def update_business_profile(
        self,
        user: AuthenticatedUser,
        profile_id: str,
        payload: BusinessProfileUpdateRequest,
    ) -> BusinessProfileResponse:
        existing = self.get_business_profile(user, profile_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return existing

        next_is_public = updates.get("is_public", existing.is_public)
        next_slug = updates.get("public_slug", existing.public_slug)
        if next_is_public and not next_slug:
            raise BadRequestError(
                "A public_slug is required before publishing a business profile.",
                code="PUBLIC_SLUG_REQUIRED",
            )

        client = self._provider.get_user_client(user.access_token)
        if updates.get("is_default") is True:
            client.table("business_profiles").update({"is_default": False}).eq(
                "user_id", user.id
            ).neq("id", profile_id).eq("is_default", True).execute()

        try:
            res = (
                client.table("business_profiles")
                .update(updates)
                .eq("id", profile_id)
                .eq("user_id", user.id)
                .execute()
            )
        except Exception as exc:
            if "public_slug" in str(exc).lower() or "duplicate" in str(exc).lower():
                raise ConflictError("This public slug is already taken.", code="SLUG_TAKEN") from exc
            raise

        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Business profile not found.")
        return BusinessProfileResponse(**rows[0])

    def delete_business_profile(self, user: AuthenticatedUser, profile_id: str) -> None:
        self.get_business_profile(user, profile_id)
        client = self._provider.get_user_client(user.access_token)
        client.table("business_profiles").delete().eq("id", profile_id).eq(
            "user_id", user.id
        ).execute()

    def export_business_profile_vcf(
        self, user: AuthenticatedUser, profile_id: str
    ) -> tuple[str, str]:
        profile = self.get_business_profile(user, profile_id)
        vcf_text = generate_business_card_vcf(profile.model_dump(), respect_privacy=False)
        filename = sanitize_vcf_filename(profile.public_slug or profile.display_name)
        return vcf_text, filename

    # -------------------------------------------------------------------------
    # Public Profiles & Privacy-Filtered VCF Export
    # -------------------------------------------------------------------------

    def get_public_profile_by_slug(self, slug: str) -> PublicBusinessProfileResponse:
        normalized_slug = slug.strip().lower()
        if not normalized_slug:
            raise NotFoundError("Public business profile not found.")

        client = self._provider.get_anon_client()
        res = client.rpc(
            "get_public_business_profile", {"p_slug": normalized_slug}
        ).execute()
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Public business profile not found.")
        return PublicBusinessProfileResponse(**rows[0])

    def export_public_profile_vcf(self, slug: str) -> tuple[str, str]:
        profile = self.get_public_profile_by_slug(slug)
        if not profile.allow_vcf_download:
            raise ForbiddenError(
                "The owner of this business card has disabled VCF downloads.",
                code="VCF_DOWNLOAD_DISABLED",
            )
        # RPC already masked hidden fields to None; pass respect_privacy=False since None fields are skipped
        vcf_text = generate_business_card_vcf(profile.model_dump(), respect_privacy=False)
        filename = sanitize_vcf_filename(profile.public_slug or profile.display_name)
        return vcf_text, filename
