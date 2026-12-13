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
    DiscoverableProfileCard,
    DiscoverProfessionalsResponse,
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
        updates = payload.model_dump(exclude_unset=True)
        if "skills" in updates and isinstance(updates["skills"], list):
            seen_skills: set[str] = set()
            cleaned_skills: list[str] = []
            for sk in updates["skills"]:
                val = str(sk).strip()
                if val and val.lower() not in seen_skills:
                    seen_skills.add(val.lower())
                    cleaned_skills.append(val)
            updates["skills"] = cleaned_skills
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
        # Keep Phase 4-only columns omitted if not supplied/non-default so pre-009 schemas stay compatible
        phase4_only_fields = {
            "visibility_scope",
            "is_discoverable",
            "headline",
            "industry",
            "skills",
            "experience_summary",
            "show_location",
            "show_skills",
            "show_experience",
        }
        data: dict[str, Any] = payload.model_dump()
        for f in phase4_only_fields:
            if f not in payload.model_fields_set and not (
                f == "visibility_scope" and payload.visibility_scope == "connections_only"
            ):
                data.pop(f, None)
        if "skills" in data and isinstance(data["skills"], list):
            data["skills"] = [str(s).strip() for s in data["skills"] if str(s).strip()]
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

        if "skills" in updates and isinstance(updates["skills"], list):
            seen_sk: set[str] = set()
            clean_sk: list[str] = []
            for s in updates["skills"]:
                v = str(s).strip()
                if v and v.lower() not in seen_sk:
                    seen_sk.add(v.lower())
                    clean_sk.append(v)
            updates["skills"] = clean_sk

        if "visibility_scope" in updates:
            updates["is_public"] = updates["visibility_scope"] == "public"

        next_visibility = updates.get(
            "visibility_scope",
            "public"
            if updates.get("is_public", existing.is_public)
            else existing.visibility_scope,
        )
        next_is_public = updates.get("is_public", existing.is_public)
        next_discoverable = updates.get("is_discoverable", existing.is_discoverable)
        next_slug = updates.get("public_slug", existing.public_slug)

        if (next_is_public or next_visibility == "public" or next_discoverable) and not next_slug:
            raise BadRequestError(
                "A public_slug is required before publishing or enabling discovery on a profile.",
                code="PUBLIC_SLUG_REQUIRED",
            )
        if next_discoverable and next_visibility != "public":
            raise BadRequestError(
                "Discoverable profiles must have public visibility enabled.",
                code="DISCOVERABLE_REQUIRES_PUBLIC",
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

    # -------------------------------------------------------------------------
    # Phase 4.1: Registered Professional Discovery
    # -------------------------------------------------------------------------

    def discover_professionals(
        self,
        user: AuthenticatedUser,
        *,
        query: str | None = None,
        skill: str | None = None,
        industry: str | None = None,
        location: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> DiscoverProfessionalsResponse:
        client = self._provider.get_user_client(user.access_token)
        safe_limit = max(1, min(limit, 50))
        safe_offset = max(0, offset)
        rpc_params = {
            "p_query": query.strip() if query and query.strip() else None,
            "p_skill": skill.strip() if skill and skill.strip() else None,
            "p_industry": industry.strip() if industry and industry.strip() else None,
            "p_location": location.strip() if location and location.strip() else None,
            "p_limit": safe_limit,
            "p_offset": safe_offset,
        }
        res = client.rpc("search_discoverable_professionals", rpc_params).execute()
        rows = [r for r in (getattr(res, "data", None) or []) if isinstance(r, dict)]

        total_count = int(rows[0].get("total_count") or len(rows)) if rows else 0
        cards: list[DiscoverableProfileCard] = []
        for row in rows:
            # Strip total_count and never pass any unapproved private account fields
            clean_row = {
                k: v
                for k, v in row.items()
                if k in DiscoverableProfileCard.model_fields
            }
            cards.append(DiscoverableProfileCard(**clean_row))

        return DiscoverProfessionalsResponse(
            items=cards,
            total_count=total_count,
            limit=safe_limit,
            offset=safe_offset,
            has_more=(safe_offset + len(cards)) < total_count,
        )

    def get_discover_profile_detail(
        self, user: AuthenticatedUser, profile_id: str
    ) -> PublicBusinessProfileResponse:
        client = self._provider.get_user_client(user.access_token)
        res = client.rpc(
            "get_connection_visible_profile", {"p_profile_id": profile_id}
        ).execute()
        rows = [r for r in (getattr(res, "data", None) or []) if isinstance(r, dict)]
        if not rows:
            raise NotFoundError("Professional profile not found or restricted.")
        clean_row = {
            k: v
            for k, v in rows[0].items()
            if k in PublicBusinessProfileResponse.model_fields
        }
        return PublicBusinessProfileResponse(**clean_row)
