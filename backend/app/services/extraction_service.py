"""Authenticated OCR & AI business-card extraction orchestration service (Phase 3.2)."""

import base64
from datetime import UTC, datetime
import logging
from typing import Any, Literal

import httpx

from app.core.config import Settings
from app.core.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.extraction import (
    ExtractedContactResponse,
    OCRResultsResponse,
    ProcessScanRequest,
    UpdateExtractedContactRequest,
)

logger = logging.getLogger(__name__)


def _extract_signed_url(raw: Any) -> str:
    if isinstance(raw, dict):
        return str(raw.get("signedURL") or raw.get("signedUrl") or raw.get("signed_url") or "")
    return str(getattr(raw, "signed_url", "") or "")


def _split_name_parts(full_name: str | None) -> tuple[str | None, str | None]:
    if not full_name:
        return None, None
    parts = [part for part in full_name.strip().split() if part]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    return parts[0], " ".join(parts[1:])


def _safe_error_summary(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        return f"AI engine returned HTTP {exc.response.status_code}."
    if isinstance(exc, httpx.TimeoutException):
        return "AI engine OCR processing timed out under load. Please tap Retry."
    if isinstance(exc, httpx.ConnectError):
        return "AI engine failed to connect on port 8001. Verify the AI engine is running and tap Retry."
    if isinstance(exc, httpx.RequestError):
        return f"AI engine connection error ({type(exc).__name__})."
    if isinstance(exc, AppError):
        return exc.message
    return "Card OCR extraction failed unexpectedly."


class ExtractionService:
    """Orchestrates RLS-protected scan OCR extraction, persistence, and manual edits."""

    def __init__(self, settings: Settings, provider: SupabaseClientProvider) -> None:
        self._settings = settings
        self._provider = provider

    def _get_owned_scan(self, client: Any, user_id: str, scan_id: str) -> dict[str, Any]:
        res = (
            client.table("scanned_cards")
            .select("*")
            .eq("id", scan_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows or not isinstance(rows[0], dict):
            raise NotFoundError("Scanned card not found.")
        return rows[0]

    def _get_existing_extraction(
        self, client: Any, user_id: str, scan_id: str
    ) -> dict[str, Any] | None:
        res = (
            client.table("extracted_contacts")
            .select("*")
            .eq("scanned_card_id", scan_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if isinstance(rows, list) and len(rows) > 0 and isinstance(rows[0], dict):
            return rows[0]
        return None

    def _download_bucket_bytes(self, client: Any, bucket_name: str, path: str) -> bytes:
        raw = client.storage.from_(bucket_name).download(path)
        if not isinstance(raw, (bytes, bytearray)):
            raise ServiceUnavailableError(
                "Unable to retrieve card image from private storage.",
                code="STORAGE_DOWNLOAD_FAILED",
            )
        return bytes(raw)

    def _call_ai_engine(self, payload: dict[str, Any]) -> dict[str, Any]:
        endpoint = f"{self._settings.ai_engine_url.rstrip('/')}/api/v1/extract"
        timeout = httpx.Timeout(connect=5.0, read=120.0, write=30.0, pool=10.0)
        response = httpx.post(endpoint, json=payload, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or "contact" not in data:
            raise ServiceUnavailableError(
                "Malformed response from AI engine.",
                code="AI_ENGINE_INVALID_RESPONSE",
            )
        return data

    def start_processing(
        self,
        user: AuthenticatedUser,
        scan_id: str,
        payload: ProcessScanRequest,
        *,
        is_retry: bool = False,
    ) -> ExtractedContactResponse:
        """Start OCR + AI extraction for an owned scan, caching completed results unless forced."""
        client = self._provider.get_user_client(user.access_token)
        scan = self._get_owned_scan(client, user.id, scan_id)
        current_status = scan.get("processing_status")

        if current_status == "processing":
            raise ConflictError(
                "Scan OCR extraction is already in progress.",
                code="SCAN_PROCESSING_IN_PROGRESS",
            )

        if current_status == "completed" and not payload.force_reprocess and not is_retry:
            existing = self._get_existing_extraction(client, user.id, scan_id)
            if existing is not None:
                logger.info("Returning cached extraction for completed scan %s", scan_id)
                return ExtractedContactResponse(**existing)

        scan_update_start: dict[str, Any] = {
            "processing_status": "processing",
            "error_message": None,
        }
        if is_retry:
            scan_update_start["retry_count"] = int(scan.get("retry_count") or 0) + 1

        (
            client.table("scanned_cards")
            .update(scan_update_start)
            .eq("id", scan_id)
            .eq("user_id", user.id)
            .execute()
        )

        try:
            bucket_name = str(scan.get("storage_bucket") or "scanned-cards")
            front_b64: str | None = None
            back_b64: str | None = None

            if not payload.front_ocr_lines:
                front_path = scan.get("storage_path")
                if not front_path:
                    raise BadRequestError("Scan is missing front image path.")
                front_bytes = self._download_bucket_bytes(client, bucket_name, str(front_path))
                front_b64 = base64.b64encode(front_bytes).decode("ascii")

            back_path = scan.get("back_storage_path")
            if back_path and not payload.back_ocr_lines:
                back_bytes = self._download_bucket_bytes(client, bucket_name, str(back_path))
                back_b64 = base64.b64encode(back_bytes).decode("ascii")

            ai_request: dict[str, Any] = {
                "scan_id": scan_id,
                "front_image_base64": front_b64,
                "front_content_type": scan.get("mime_type") or "image/jpeg",
                "back_image_base64": back_b64,
                "back_content_type": scan.get("back_mime_type") or "image/jpeg",
                "front_ocr_lines": payload.front_ocr_lines,
                "back_ocr_lines": payload.back_ocr_lines,
                "client_ocr_provider": payload.client_ocr_provider,
            }

            ai_result = self._call_ai_engine(ai_request)
            contact = ai_result.get("contact") or {}
            sides = ai_result.get("sides") or []
            validation = ai_result.get("validation") or {}
            confidence = ai_result.get("confidence") or {}
            conflicts = ai_result.get("conflicts") or []

            ocr_blocks: list[dict[str, Any]] = []
            ocr_warnings: list[str] = []
            for side_item in sides:
                side_name = side_item.get("side", "front")
                ocr_info = side_item.get("ocr") or {}
                for block in ocr_info.get("blocks") or []:
                    ocr_blocks.append({"side": side_name, **block})
                for warning in ocr_info.get("warnings") or []:
                    ocr_warnings.append(f"[{side_name}] {warning}")

            full_name = contact.get("full_name")
            first_name = contact.get("first_name")
            last_name = contact.get("last_name")
            if not first_name and full_name:
                first_name, last_name = _split_name_parts(full_name)

            extraction_payload: dict[str, Any] = {
                "user_id": user.id,
                "scanned_card_id": scan_id,
                "full_name": full_name,
                "first_name": first_name,
                "last_name": last_name,
                "job_title": contact.get("job_title"),
                "company_name": contact.get("company"),
                "company_tagline": contact.get("company_tagline"),
                "emails": contact.get("emails") or [],
                "phones": contact.get("phones") or [],
                "websites": contact.get("websites") or [],
                "address": contact.get("address"),
                "linkedin_url": contact.get("linkedin"),
                "social_links": contact.get("social_links") or [],
                "additional_info": contact.get("additional_info") or [],
                "raw_ocr_text": ai_result.get("raw_ocr_text") or contact.get("raw_ocr_text") or "",
                "ocr_blocks": ocr_blocks,
                "ocr_warnings": ocr_warnings,
                "validation_issues": validation.get("issues") or [],
                "conflicts": conflicts,
                "field_confidence": confidence.get("fields") or {},
                "overall_confidence": confidence.get("overall_score"),
                "overall_confidence_level": confidence.get("overall_level") or "low",
                "ocr_provider": ai_result.get("ocr_provider"),
                "extraction_provider": ai_result.get("extraction_provider"),
                "review_status": "unreviewed",
            }

            existing = self._get_existing_extraction(client, user.id, scan_id)
            if existing is not None:
                save_res = (
                    client.table("extracted_contacts")
                    .update(extraction_payload)
                    .eq("id", existing["id"])
                    .eq("user_id", user.id)
                    .execute()
                )
            else:
                save_res = client.table("extracted_contacts").insert(extraction_payload).execute()

            saved_rows = getattr(save_res, "data", None) or []
            if not saved_rows or not isinstance(saved_rows[0], dict):
                raise ServiceUnavailableError(
                    "Unable to persist extracted contact results.",
                    code="EXTRACTION_PERSIST_FAILED",
                )

            now_iso = datetime.now(UTC).isoformat()
            (
                client.table("scanned_cards")
                .update(
                    {
                        "processing_status": "completed",
                        "error_message": None,
                        "last_processed_at": now_iso,
                    }
                )
                .eq("id", scan_id)
                .eq("user_id", user.id)
                .execute()
            )

            client.table("scan_history").insert(
                {
                    "user_id": user.id,
                    "scanned_card_id": scan_id,
                    "event_type": "ai_extracted",
                    "metadata": {
                        "ocr_provider": ai_result.get("ocr_provider"),
                        "extraction_provider": ai_result.get("extraction_provider"),
                        "overall_confidence_level": confidence.get("overall_level") or "low",
                        "conflict_count": len(conflicts),
                        "issue_count": len(validation.get("issues") or []),
                        "is_retry": is_retry,
                    },
                }
            ).execute()

            logger.info(
                "Completed OCR extraction for scan %s (status=completed, provider=%s)",
                scan_id,
                ai_result.get("ocr_provider"),
            )
            return ExtractedContactResponse(**saved_rows[0])

        except Exception as exc:
            err_summary = _safe_error_summary(exc)[:500]
            now_iso = datetime.now(UTC).isoformat()
            try:
                (
                    client.table("scanned_cards")
                    .update(
                        {
                            "processing_status": "failed",
                            "error_message": err_summary,
                            "last_processed_at": now_iso,
                        }
                    )
                    .eq("id", scan_id)
                    .eq("user_id", user.id)
                    .execute()
                )
            except Exception as update_exc:
                logger.warning("Failed updating error state for scan %s: %s", scan_id, type(update_exc).__name__)

            logger.warning("OCR extraction failed for scan %s: %s", scan_id, type(exc).__name__)
            if isinstance(exc, AppError):
                raise
            raise ServiceUnavailableError(err_summary, code="AI_ENGINE_FAILED") from exc

    def retry_processing(
        self,
        user: AuthenticatedUser,
        scan_id: str,
        payload: ProcessScanRequest,
    ) -> ExtractedContactResponse:
        """Retry OCR & extraction for an owned scan, incrementing retry_count."""
        retry_payload = payload.model_copy(update={"force_reprocess": True})
        return self.start_processing(user, scan_id, retry_payload, is_retry=True)

    def get_ocr_results(self, user: AuthenticatedUser, scan_id: str) -> OCRResultsResponse:
        """Return processing status and raw OCR blocks/warnings for an owned scan."""
        client = self._provider.get_user_client(user.access_token)
        scan = self._get_owned_scan(client, user.id, scan_id)
        extracted = self._get_existing_extraction(client, user.id, scan_id)

        return OCRResultsResponse(
            scan_id=scan_id,
            processing_status=scan.get("processing_status") or "pending",
            ocr_provider=extracted.get("ocr_provider") if extracted else None,
            raw_ocr_text=extracted.get("raw_ocr_text") if extracted else None,
            ocr_blocks=extracted.get("ocr_blocks") or [] if extracted else [],
            ocr_warnings=extracted.get("ocr_warnings") or [] if extracted else [],
            error_message=scan.get("error_message"),
            last_processed_at=scan.get("last_processed_at"),
        )

    def get_extraction_results(
        self, user: AuthenticatedUser, scan_id: str
    ) -> ExtractedContactResponse:
        """Return persisted structured contact extraction for an owned scan."""
        client = self._provider.get_user_client(user.access_token)
        self._get_owned_scan(client, user.id, scan_id)
        extracted = self._get_existing_extraction(client, user.id, scan_id)
        if extracted is None:
            raise NotFoundError("Extraction results not yet available for this scan.")
        return ExtractedContactResponse(**extracted)

    def update_extracted_contact(
        self,
        user: AuthenticatedUser,
        scan_id: str,
        payload: UpdateExtractedContactRequest,
    ) -> ExtractedContactResponse:
        """Allow the owning user to manually edit extracted fields before contact saving."""
        client = self._provider.get_user_client(user.access_token)
        self._get_owned_scan(client, user.id, scan_id)
        existing = self._get_existing_extraction(client, user.id, scan_id)
        if existing is None:
            raise NotFoundError("Extraction results not yet available for this scan.")

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise BadRequestError("No fields provided for extraction update.")

        for scalar_key in (
            "full_name",
            "first_name",
            "last_name",
            "job_title",
            "company_name",
            "company_tagline",
            "address",
            "linkedin_url",
        ):
            if scalar_key in updates and isinstance(updates[scalar_key], str):
                cleaned = updates[scalar_key].strip()
                updates[scalar_key] = cleaned or None

        if "full_name" in updates and "first_name" not in updates and "last_name" not in updates:
            first_name, last_name = _split_name_parts(updates.get("full_name"))
            updates["first_name"] = first_name
            updates["last_name"] = last_name

        res = (
            client.table("extracted_contacts")
            .update(updates)
            .eq("id", existing["id"])
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows or not isinstance(rows[0], dict):
            raise NotFoundError("Unable to update extracted contact.")
        return ExtractedContactResponse(**rows[0])

    def get_signed_card_image_url(
        self,
        user: AuthenticatedUser,
        scan_id: str,
        side: Literal["front", "back"],
    ) -> dict[str, Any]:
        """Create a short-lived signed URL for viewing the original front or back card image."""
        client = self._provider.get_user_client(user.access_token)
        scan = self._get_owned_scan(client, user.id, scan_id)
        bucket_name = str(scan.get("storage_bucket") or "scanned-cards")
        path = scan.get("storage_path") if side == "front" else scan.get("back_storage_path")
        if not path:
            raise NotFoundError(f"No {side} image found for this scan.")

        signed_raw = client.storage.from_(bucket_name).create_signed_url(str(path), 300)
        signed_url = _extract_signed_url(signed_raw)
        if not signed_url:
            raise ServiceUnavailableError(
                "Unable to create signed URL for scanned card image.",
                code="SIGNED_URL_FAILED",
            )
        return {
            "scan_id": scan_id,
            "side": side,
            "signed_url": signed_url,
            "expires_in_seconds": 300,
        }
