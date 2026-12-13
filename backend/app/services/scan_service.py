"""Scanned card upload & retrieval service (Phase 3.1 — capture only, no OCR)."""

import hashlib
import logging
from typing import Any
from uuid import uuid4

from app.core.errors import BadRequestError, NotFoundError
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.scan import CaptureSource, ScannedCardResponse

logger = logging.getLogger(__name__)

MAX_CARD_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

_ALLOWED_MIME_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
}

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _validate_card_image(
    *,
    side: str,
    content: bytes,
    content_type: str | None,
) -> tuple[str, str]:
    """Validate declared MIME type, binary magic signature, and file size."""
    if not content or len(content) > MAX_CARD_IMAGE_BYTES:
        raise BadRequestError(
            f"{side} image must be non-empty and at most 10 MB.",
            code="INVALID_IMAGE_SIZE",
        )

    raw_mime = (content_type or "").split(";")[0].strip().lower()
    if raw_mime not in _ALLOWED_MIME_TYPES:
        raise BadRequestError(
            f"Unsupported {side} image MIME type '{raw_mime or 'unknown'}'. Allowed: image/jpeg, image/png.",
            code="INVALID_IMAGE_TYPE",
        )

    canonical_mime = "image/png" if raw_mime == "image/png" else "image/jpeg"
    ext = _ALLOWED_MIME_TYPES[raw_mime]

    if canonical_mime == "image/jpeg" and not content.startswith(_JPEG_MAGIC):
        raise BadRequestError(
            f"{side} file signature does not match JPEG.",
            code="INVALID_IMAGE_SIGNATURE",
        )
    if canonical_mime == "image/png" and not content.startswith(_PNG_MAGIC):
        raise BadRequestError(
            f"{side} file signature does not match PNG.",
            code="INVALID_IMAGE_SIGNATURE",
        )

    return canonical_mime, ext


class ScanService:
    """Handles authenticated card image storage & scanned_cards persistence."""

    def __init__(self, provider: SupabaseClientProvider) -> None:
        self._provider = provider

    def upload_card_scan(
        self,
        user: AuthenticatedUser,
        *,
        front_bytes: bytes,
        front_content_type: str | None,
        back_bytes: bytes | None = None,
        back_content_type: str | None = None,
        capture_source: CaptureSource = "camera",
        front_width_px: int | None = None,
        front_height_px: int | None = None,
        back_width_px: int | None = None,
        back_height_px: int | None = None,
    ) -> ScannedCardResponse:
        front_mime, front_ext = _validate_card_image(
            side="front",
            content=front_bytes,
            content_type=front_content_type,
        )

        back_mime: str | None = None
        back_ext: str | None = None
        if back_bytes is not None:
            back_mime, back_ext = _validate_card_image(
                side="back",
                content=back_bytes,
                content_type=back_content_type,
            )

        front_sha256 = hashlib.sha256(front_bytes).hexdigest()
        back_sha256 = hashlib.sha256(back_bytes).hexdigest() if back_bytes is not None else None

        scan_id = str(uuid4())
        front_path = f"{user.id}/{scan_id}/front.{front_ext}"
        back_path = (
            f"{user.id}/{scan_id}/back.{back_ext}" if back_bytes is not None and back_ext else None
        )

        client = self._provider.get_user_client(user.access_token)

        # Avoid re-uploading identical front+back card images for the same user.
        try:
            dup_query = (
                client.table("scanned_cards")
                .select("*")
                .eq("user_id", user.id)
                .eq("image_sha256", front_sha256)
            )
            if back_sha256 is not None:
                dup_query = dup_query.eq("back_image_sha256", back_sha256)
            else:
                dup_query = dup_query.is_("back_image_sha256", "null")
            dup_res = dup_query.limit(1).execute()
            dup_rows = getattr(dup_res, "data", None)
            if isinstance(dup_rows, list) and len(dup_rows) > 0 and isinstance(dup_rows[0], dict):
                logger.info("Reusing deduplicated scan %s for user %s", dup_rows[0].get("id"), user.id)
                return ScannedCardResponse(**dup_rows[0])
        except Exception as dup_exc:
            logger.debug("Duplicate scan check skipped: %s", dup_exc)

        bucket = client.storage.from_("scanned-cards")
        uploaded_paths: list[str] = []

        try:
            bucket.upload(
                path=front_path,
                file=front_bytes,
                file_options={"content-type": front_mime, "upsert": "false"},
            )
            uploaded_paths.append(front_path)

            if back_bytes is not None and back_path and back_mime:
                bucket.upload(
                    path=back_path,
                    file=back_bytes,
                    file_options={"content-type": back_mime, "upsert": "false"},
                )
                uploaded_paths.append(back_path)

            row_payload: dict[str, Any] = {
                "id": scan_id,
                "user_id": user.id,
                "storage_bucket": "scanned-cards",
                "storage_path": front_path,
                "mime_type": front_mime,
                "file_size_bytes": len(front_bytes),
                "back_storage_path": back_path,
                "back_mime_type": back_mime,
                "back_file_size_bytes": len(back_bytes) if back_bytes is not None else None,
                "capture_source": capture_source,
                "front_width_px": front_width_px,
                "front_height_px": front_height_px,
                "back_width_px": back_width_px,
                "back_height_px": back_height_px,
                "image_sha256": front_sha256,
                "back_image_sha256": back_sha256,
                "processing_status": "pending",
            }
            res = client.table("scanned_cards").insert(row_payload).execute()
            rows = getattr(res, "data", None) or []
            if not rows:
                raise BadRequestError("Unable to persist scanned card metadata.")

            client.table("scan_history").insert(
                {
                    "user_id": user.id,
                    "scanned_card_id": scan_id,
                    "event_type": "uploaded",
                    "metadata": {
                        "capture_source": capture_source,
                        "has_back_image": back_path is not None,
                    },
                }
            ).execute()

            return ScannedCardResponse(**rows[0])
        except Exception:
            if uploaded_paths:
                try:
                    bucket.remove(uploaded_paths)
                except Exception as cleanup_exc:
                    logger.warning("Failed to clean up uploaded paths %s: %s", uploaded_paths, cleanup_exc)
            raise

    def list_scans(self, user: AuthenticatedUser) -> list[ScannedCardResponse]:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("scanned_cards")
            .select("*")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        return [ScannedCardResponse(**row) for row in rows]

    def get_scan(self, user: AuthenticatedUser, scan_id: str) -> ScannedCardResponse:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("scanned_cards")
            .select("*")
            .eq("id", scan_id)
            .eq("user_id", user.id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Scanned card not found.")
        return ScannedCardResponse(**rows[0])
