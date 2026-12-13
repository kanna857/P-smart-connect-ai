"""Authenticated contact vault, duplicate detection, merging & VCF service (Phase 3.3)."""

from datetime import UTC, datetime
import logging
import re
from typing import Any

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.contact import (
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    DuplicateMatchItem,
    SavedContactCreateRequest,
    SavedContactResponse,
    SavedContactUpdateRequest,
)
from app.utils.vcf import generate_saved_contact_vcf, sanitize_vcf_filename

logger = logging.getLogger(__name__)

# Maps AI Engine confidence keys <-> SavedContact field names
_EXTRACTION_TO_CONTACT_FIELD: dict[str, str] = {
    "full_name": "full_name",
    "job_title": "job_title",
    "company": "company_name",
    "company_tagline": "company_tagline",
    "emails": "emails",
    "phones": "phones",
    "websites": "websites",
    "address": "address",
    "linkedin": "linkedin_url",
    "social_links": "social_links",
}


def _clean_str(val: str | None) -> str | None:
    if val is None:
        return None
    stripped = val.strip()
    return stripped or None


def _dedupe_list(items: list[str], *, lower: bool = False) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        cleaned = item.strip()
        if not cleaned:
            continue
        if lower:
            cleaned = cleaned.lower()
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            out.append(cleaned)
    return out


def _normalize_phone_digits(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("00") and len(digits) > 4:
        digits = digits[2:]
    return digits


def _phones_match(left_raw: str, right_raw: str) -> bool:
    l_digits = _normalize_phone_digits(left_raw)
    r_digits = _normalize_phone_digits(right_raw)
    if not l_digits or not r_digits:
        return False
    if l_digits == r_digits:
        return True
    # Match national core when one includes country code and the other omits it (>=10 digits)
    if len(l_digits) >= 10 and len(r_digits) >= 10:
        return l_digits[-10:] == r_digits[-10:]
    return False


def _normalize_text(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"\s+", " ", raw.strip().lower())


def _split_name_parts(full_name: str) -> tuple[str | None, str | None]:
    parts = [p for p in full_name.strip().split() if p]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    return " ".join(parts[:-1]), parts[-1]


class ContactService:
    """Manages user-owned verified contacts, duplicates, merges, and VCF exports."""

    def __init__(self, provider: SupabaseClientProvider) -> None:
        self._provider = provider

    def _hydrate_scan_flags(
        self, client: Any, user_id: str, rows: list[dict[str, Any]]
    ) -> list[SavedContactResponse]:
        scan_ids = [
            str(r["scanned_card_id"])
            for r in rows
            if r.get("scanned_card_id")
        ]
        scan_map: dict[str, dict[str, Any]] = {}
        if scan_ids:
            for sid in set(scan_ids):
                scan_res = (
                    client.table("scanned_cards")
                    .select("id, storage_path, back_storage_path")
                    .eq("id", sid)
                    .eq("user_id", user_id)
                    .limit(1)
                    .execute()
                )
                s_rows = getattr(scan_res, "data", None) or []
                if isinstance(s_rows, list) and s_rows and isinstance(s_rows[0], dict):
                    scan_map[sid] = s_rows[0]

        results: list[SavedContactResponse] = []
        for row in rows:
            sid = str(row.get("scanned_card_id") or "")
            scan_meta = scan_map.get(sid)
            hydrated = {
                **row,
                "has_front_image": bool(scan_meta and scan_meta.get("storage_path")),
                "has_back_image": bool(scan_meta and scan_meta.get("back_storage_path")),
            }
            results.append(SavedContactResponse(**hydrated))
        return results

    def _get_owned_contact_row(
        self, client: Any, user_id: str, contact_id: str
    ) -> dict[str, Any]:
        res = (
            client.table("saved_contacts")
            .select("*")
            .eq("id", contact_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows or not isinstance(rows[0], dict):
            raise NotFoundError("Saved contact not found.")
        return rows[0]

    def _verify_extraction_and_confirmations(
        self,
        client: Any,
        user_id: str,
        payload: SavedContactCreateRequest,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        if not payload.extracted_contact_id:
            if payload.scanned_card_id:
                s_res = (
                    client.table("scanned_cards")
                    .select("id")
                    .eq("id", payload.scanned_card_id)
                    .eq("user_id", user_id)
                    .limit(1)
                    .execute()
                )
                s_rows = getattr(s_res, "data", None) or []
                if not s_rows:
                    raise NotFoundError("Linked scanned card not found.")
            return None, {}

        ec_res = (
            client.table("extracted_contacts")
            .select("*")
            .eq("id", payload.extracted_contact_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        ec_rows = getattr(ec_res, "data", None) or []
        if not ec_rows or not isinstance(ec_rows[0], dict):
            raise NotFoundError("Linked extraction record not found.")

        extraction = ec_rows[0]
        field_confidence: dict[str, Any] = extraction.get("field_confidence") or {}
        acknowledged = set(payload.confirmed_uncertain_fields)
        unconfirmed: list[str] = []

        for ext_key, detail in field_confidence.items():
            if not isinstance(detail, dict):
                continue
            needs_confirm = bool(detail.get("needs_confirmation")) or detail.get("level") == "low"
            if not needs_confirm:
                continue

            contact_key = _EXTRACTION_TO_CONTACT_FIELD.get(ext_key, ext_key)
            current_val = getattr(payload, contact_key, None)
            has_populated_value = (
                len(current_val) > 0 if isinstance(current_val, list) else bool(_clean_str(current_val))
            )
            if not has_populated_value:
                # User intentionally removed the uncertain field
                continue

            if ext_key not in acknowledged and contact_key not in acknowledged:
                unconfirmed.append(ext_key)

        if unconfirmed:
            raise BadRequestError(
                "Explicit confirmation is required for low-confidence or uncertain fields before saving.",
                code="CONFIRMATION_REQUIRED",
                details={"unconfirmed_fields": sorted(unconfirmed)},
            )

        confirmed_snapshot = {
            "confirmed_at": datetime.now(UTC).isoformat(),
            "confirmed_uncertain_fields": sorted(acknowledged),
        }
        return extraction, confirmed_snapshot

    def check_duplicates(
        self, user: AuthenticatedUser, payload: DuplicateCheckRequest
    ) -> DuplicateCheckResponse:
        """Compare normalized emails, normalized phones, and name+company against owned contacts."""
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("saved_contacts")
            .select("*")
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []

        cand_emails = {_normalize_text(e) for e in payload.emails if _normalize_text(e)}
        cand_phones = [p.strip() for p in payload.phones if _normalize_phone_digits(p)]
        cand_name = _normalize_text(payload.full_name)
        cand_company = _normalize_text(payload.company_name)

        matched_rows: list[tuple[dict[str, Any], list[str], float]] = []

        for row in rows:
            if not isinstance(row, dict):
                continue
            if payload.exclude_contact_id and str(row.get("id")) == payload.exclude_contact_id:
                continue

            reasons: list[str] = []
            score = 0.0

            existing_emails = {
                _normalize_text(e)
                for e in (list(row.get("normalized_emails") or []) + list(row.get("emails") or []) + [row.get("primary_email") or ""])
                if _normalize_text(e)
            }
            if cand_emails and (cand_emails & existing_emails):
                reasons.append("email")
                score += 0.55

            existing_phones = [
                str(p)
                for p in (list(row.get("normalized_phones") or []) + list(row.get("phones") or []) + [row.get("primary_phone") or ""])
                if str(p).strip()
            ]
            if cand_phones and any(
                _phones_match(cp, ep) for cp in cand_phones for ep in existing_phones
            ):
                reasons.append("phone")
                score += 0.55

            ex_name = _normalize_text(row.get("full_name"))
            ex_company = _normalize_text(row.get("company_name"))
            if cand_name and ex_name and cand_name == ex_name:
                if cand_company and ex_company and cand_company == ex_company:
                    reasons.append("name_company")
                    score += 0.45
                elif not cand_company or not ex_company:
                    reasons.append("name")
                    score += 0.30

            if reasons:
                matched_rows.append((row, reasons, round(min(score, 1.0), 2)))

        matched_rows.sort(key=lambda item: item[2], reverse=True)
        hydrated = self._hydrate_scan_flags(client, user.id, [m[0] for m in matched_rows])
        matches = [
            DuplicateMatchItem(contact=hydrated[idx], match_reasons=reasons, score=score)
            for idx, (_r, reasons, score) in enumerate(matched_rows)
        ]
        return DuplicateCheckResponse(has_duplicates=len(matches) > 0, matches=matches)

    def _build_contact_fields(self, payload: SavedContactCreateRequest) -> dict[str, Any]:
        full_name = payload.full_name.strip()
        first_name = _clean_str(payload.first_name)
        last_name = _clean_str(payload.last_name)
        if not first_name and not last_name:
            first_name, last_name = _split_name_parts(full_name)

        emails = _dedupe_list(payload.emails, lower=True)
        phones = _dedupe_list(payload.phones)
        websites = _dedupe_list(payload.websites)
        social_links = _dedupe_list(payload.social_links)
        tags = _dedupe_list(payload.tags)

        normalized_emails = _dedupe_list(emails, lower=True)
        normalized_phones = _dedupe_list(
            [_normalize_phone_digits(p) for p in phones if _normalize_phone_digits(p)]
        )

        return {
            "full_name": full_name,
            "first_name": first_name,
            "last_name": last_name,
            "job_title": _clean_str(payload.job_title),
            "company_name": _clean_str(payload.company_name),
            "company_tagline": _clean_str(payload.company_tagline),
            "primary_email": emails[0] if emails else None,
            "primary_phone": phones[0] if phones else None,
            "emails": emails,
            "phones": phones,
            "normalized_emails": normalized_emails,
            "normalized_phones": normalized_phones,
            "website_url": websites[0] if websites else None,
            "websites": websites,
            "address": _clean_str(payload.address),
            "linkedin_url": _clean_str(payload.linkedin_url),
            "social_links": social_links,
            "notes": _clean_str(payload.notes),
            "tags": tags,
            "source": payload.source,
            "native_contact_id": _clean_str(payload.native_contact_id),
            "is_favorite": payload.is_favorite,
            "share_email_in_vcf": payload.share_email_in_vcf,
            "share_phone_in_vcf": payload.share_phone_in_vcf,
            "share_company_in_vcf": payload.share_company_in_vcf,
            "share_address_in_vcf": payload.share_address_in_vcf,
            "share_notes_in_vcf": payload.share_notes_in_vcf,
        }

    def save_contact(
        self, user: AuthenticatedUser, payload: SavedContactCreateRequest
    ) -> SavedContactResponse:
        """Save a reviewed contact with duplicate handling, confirmation check & audit trail."""
        client = self._provider.get_user_client(user.access_token)
        extraction, confirmed_snapshot = self._verify_extraction_and_confirmations(
            client, user.id, payload
        )

        scanned_card_id = payload.scanned_card_id or (
            extraction.get("scanned_card_id") if extraction else None
        )

        if payload.duplicate_action == "check":
            dup_result = self.check_duplicates(
                user,
                DuplicateCheckRequest(
                    full_name=payload.full_name,
                    company_name=payload.company_name,
                    emails=payload.emails,
                    phones=payload.phones,
                ),
            )
            if dup_result.has_duplicates:
                raise ConflictError(
                    "Matching contact(s) already exist. Choose save as new, update existing, merge, or cancel.",
                    code="DUPLICATE_CONTACT_FOUND",
                    details={"matches": [m.model_dump(mode="json") for m in dup_result.matches]},
                )

        fields = self._build_contact_fields(payload)

        if payload.duplicate_action in ("update_existing", "merge_existing"):
            if not payload.target_contact_id:
                raise BadRequestError(
                    "target_contact_id is required when updating or merging an existing contact."
                )
            existing_row = self._get_owned_contact_row(client, user.id, payload.target_contact_id)

            if payload.duplicate_action == "update_existing":
                update_data: dict[str, Any] = {
                    **fields,
                    "scanned_card_id": scanned_card_id or existing_row.get("scanned_card_id"),
                    "confirmed_fields": confirmed_snapshot or existing_row.get("confirmed_fields") or {},
                }
            else:
                # merge_existing: merge ONLY selected fields or non-empty additions cleanly
                selected = set(payload.merge_fields or [])
                if not selected:
                    raise BadRequestError(
                        "Specify at least one field in merge_fields when merging contacts."
                    )
                update_data = {}
                scalar_mergeable = (
                    "full_name",
                    "first_name",
                    "last_name",
                    "job_title",
                    "company_name",
                    "company_tagline",
                    "address",
                    "linkedin_url",
                    "notes",
                )
                for key in scalar_mergeable:
                    if key in selected and fields.get(key) is not None:
                        if key == "notes" and existing_row.get("notes") and fields["notes"]:
                            if fields["notes"] not in existing_row["notes"]:
                                update_data["notes"] = f"{existing_row['notes']}\n\n{fields['notes']}"
                        else:
                            update_data[key] = fields[key]
                            if key == "full_name":
                                update_data["first_name"] = fields.get("first_name")
                                update_data["last_name"] = fields.get("last_name")

                for list_key in ("emails", "phones", "websites", "social_links", "tags"):
                    if list_key in selected:
                        combined = _dedupe_list(
                            list(existing_row.get(list_key) or []) + list(fields.get(list_key) or []),
                            lower=(list_key == "emails"),
                        )
                        update_data[list_key] = combined
                        if list_key == "emails":
                            update_data["primary_email"] = combined[0] if combined else None
                            update_data["normalized_emails"] = combined
                        elif list_key == "phones":
                            update_data["primary_phone"] = combined[0] if combined else None
                            update_data["normalized_phones"] = _dedupe_list(
                                [_normalize_phone_digits(p) for p in combined if _normalize_phone_digits(p)]
                            )
                        elif list_key == "websites":
                            update_data["website_url"] = combined[0] if combined else None

                if scanned_card_id:
                    update_data["scanned_card_id"] = scanned_card_id
                if fields.get("native_contact_id"):
                    update_data["native_contact_id"] = fields["native_contact_id"]

            save_res = (
                client.table("saved_contacts")
                .update(update_data)
                .eq("id", payload.target_contact_id)
                .eq("user_id", user.id)
                .execute()
            )
            saved_rows = getattr(save_res, "data", None) or []
            if not saved_rows:
                raise NotFoundError("Unable to update saved contact.")
            persisted = saved_rows[0]
        else:
            # Avoid conflicting unique extraction link if creating an explicit copy
            extracted_link_id = payload.extracted_contact_id
            if extracted_link_id:
                existing_link = (
                    client.table("saved_contacts")
                    .select("id")
                    .eq("user_id", user.id)
                    .eq("extracted_contact_id", extracted_link_id)
                    .limit(1)
                    .execute()
                )
                if getattr(existing_link, "data", None):
                    if payload.duplicate_action == "create_new":
                        extracted_link_id = None
                    else:
                        raise ConflictError(
                            "This extraction was already saved.",
                            code="DUPLICATE_CONTACT_FOUND",
                        )

            insert_row: dict[str, Any] = {
                "user_id": user.id,
                "extracted_contact_id": extracted_link_id,
                "scanned_card_id": scanned_card_id,
                "confirmed_fields": confirmed_snapshot,
                **fields,
            }
            save_res = client.table("saved_contacts").insert(insert_row).execute()
            saved_rows = getattr(save_res, "data", None) or []
            if not saved_rows:
                raise BadRequestError("Unable to save contact.")
            persisted = saved_rows[0]

        if payload.extracted_contact_id:
            (
                client.table("extracted_contacts")
                .update({"review_status": "confirmed"})
                .eq("id", payload.extracted_contact_id)
                .eq("user_id", user.id)
                .execute()
            )

        if scanned_card_id:
            client.table("scan_history").insert(
                {
                    "user_id": user.id,
                    "scanned_card_id": scanned_card_id,
                    "event_type": "confirmed",
                    "metadata": {
                        "saved_contact_id": persisted.get("id"),
                        "duplicate_action": payload.duplicate_action,
                        "saved_to_native": bool(payload.native_contact_id),
                    },
                }
            ).execute()

        logger.info(
            "Saved verified contact %s (action=%s)",
            persisted.get("id"),
            payload.duplicate_action,
        )
        return self._hydrate_scan_flags(client, user.id, [persisted])[0]

    def list_contacts(
        self,
        user: AuthenticatedUser,
        *,
        search: str | None = None,
        tag: str | None = None,
        recent_only: bool = False,
    ) -> list[SavedContactResponse]:
        client = self._provider.get_user_client(user.access_token)
        res = (
            client.table("saved_contacts")
            .select("*")
            .eq("user_id", user.id)
            .order("created_at", desc=True)
            .limit(10 if recent_only else 200)
            .execute()
        )
        rows = [r for r in (getattr(res, "data", None) or []) if isinstance(r, dict)]

        if search:
            q = search.strip().lower()
            q_digits = _normalize_phone_digits(q)
            filtered: list[dict[str, Any]] = []
            for row in rows:
                haystack = " ".join(
                    [
                        str(row.get("full_name") or ""),
                        str(row.get("company_name") or ""),
                        str(row.get("job_title") or ""),
                        str(row.get("primary_email") or ""),
                        " ".join(row.get("emails") or []),
                        str(row.get("primary_phone") or ""),
                        " ".join(row.get("phones") or []),
                        " ".join(row.get("tags") or []),
                    ]
                ).lower()
                if q in haystack:
                    filtered.append(row)
                    continue
                if q_digits and len(q_digits) >= 3:
                    norm_phones = row.get("normalized_phones") or []
                    if any(q_digits in str(np) for np in norm_phones):
                        filtered.append(row)
            rows = filtered

        if tag:
            t_low = tag.strip().lower()
            rows = [
                row
                for row in rows
                if any(str(t).strip().lower() == t_low for t in (row.get("tags") or []))
            ]

        return self._hydrate_scan_flags(client, user.id, rows)

    def get_contact(self, user: AuthenticatedUser, contact_id: str) -> SavedContactResponse:
        client = self._provider.get_user_client(user.access_token)
        row = self._get_owned_contact_row(client, user.id, contact_id)
        return self._hydrate_scan_flags(client, user.id, [row])[0]

    def update_contact(
        self,
        user: AuthenticatedUser,
        contact_id: str,
        payload: SavedContactUpdateRequest,
    ) -> SavedContactResponse:
        client = self._provider.get_user_client(user.access_token)
        self._get_owned_contact_row(client, user.id, contact_id)

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise BadRequestError("No fields provided for contact update.")

        for scalar in (
            "full_name",
            "first_name",
            "last_name",
            "job_title",
            "company_name",
            "company_tagline",
            "address",
            "linkedin_url",
            "notes",
            "native_contact_id",
        ):
            if scalar in updates and isinstance(updates[scalar], str):
                cleaned = updates[scalar].strip()
                if scalar == "full_name" and not cleaned:
                    raise BadRequestError("Full name cannot be blank.")
                updates[scalar] = cleaned or None

        if "full_name" in updates and "first_name" not in updates and "last_name" not in updates:
            first, last = _split_name_parts(str(updates["full_name"]))
            updates["first_name"] = first
            updates["last_name"] = last

        if "emails" in updates and updates["emails"] is not None:
            emails = _dedupe_list(updates["emails"], lower=True)
            updates["emails"] = emails
            updates["primary_email"] = emails[0] if emails else None
            updates["normalized_emails"] = emails

        if "phones" in updates and updates["phones"] is not None:
            phones = _dedupe_list(updates["phones"])
            updates["phones"] = phones
            updates["primary_phone"] = phones[0] if phones else None
            updates["normalized_phones"] = _dedupe_list(
                [_normalize_phone_digits(p) for p in phones if _normalize_phone_digits(p)]
            )

        if "websites" in updates and updates["websites"] is not None:
            sites = _dedupe_list(updates["websites"])
            updates["websites"] = sites
            updates["website_url"] = sites[0] if sites else None

        if "social_links" in updates and updates["social_links"] is not None:
            updates["social_links"] = _dedupe_list(updates["social_links"])

        if "tags" in updates and updates["tags"] is not None:
            updates["tags"] = _dedupe_list(updates["tags"])

        res = (
            client.table("saved_contacts")
            .update(updates)
            .eq("id", contact_id)
            .eq("user_id", user.id)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise NotFoundError("Saved contact not found.")
        return self._hydrate_scan_flags(client, user.id, [rows[0]])[0]

    def delete_contact(self, user: AuthenticatedUser, contact_id: str) -> dict[str, str]:
        client = self._provider.get_user_client(user.access_token)
        self._get_owned_contact_row(client, user.id, contact_id)
        (
            client.table("saved_contacts")
            .delete()
            .eq("id", contact_id)
            .eq("user_id", user.id)
            .execute()
        )
        logger.info("Deleted saved contact %s", contact_id)
        return {"message": "Saved contact deleted.", "id": contact_id}

    def export_contact_vcf(
        self,
        user: AuthenticatedUser,
        contact_id: str,
        *,
        share_email: bool | None = None,
        share_phone: bool | None = None,
        share_company: bool | None = None,
        share_address: bool | None = None,
        share_notes: bool | None = None,
    ) -> tuple[str, str]:
        client = self._provider.get_user_client(user.access_token)
        row = self._get_owned_contact_row(client, user.id, contact_id)
        vcf_text = generate_saved_contact_vcf(
            row,
            share_email=share_email,
            share_phone=share_phone,
            share_company=share_company,
            share_address=share_address,
            share_notes=share_notes,
        )
        filename = sanitize_vcf_filename(str(row.get("full_name") or "contact"))
        return vcf_text, filename
