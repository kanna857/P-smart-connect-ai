"""Conflict-aware front and back business card extraction merger."""

from app.contracts import ExtractedContactData, FieldConflict


def _dedupe_list(front_items: list[str], back_items: list[str]) -> tuple[list[str], str]:
    seen: set[str] = set()
    merged: list[str] = []
    has_front = False
    has_back = False

    for item in front_items:
        norm = item.strip()
        key = norm.lower()
        if norm and key not in seen:
            seen.add(key)
            merged.append(norm)
            has_front = True

    for item in back_items:
        norm = item.strip()
        key = norm.lower()
        if norm and key not in seen:
            seen.add(key)
            merged.append(norm)
            has_back = True

    if has_front and has_back:
        return merged, "both"
    if has_front:
        return merged, "front"
    if has_back:
        return merged, "back"
    return merged, "none"


def merge_front_and_back_contacts(
    front: ExtractedContactData,
    back: ExtractedContactData | None,
) -> tuple[ExtractedContactData, list[FieldConflict], dict[str, str]]:
    """Merge front and optional back extracted contacts without silently dropping conflicts."""
    if back is None:
        sources: dict[str, str] = {}
        for field_name in (
            "full_name",
            "job_title",
            "company",
            "company_tagline",
            "address",
            "linkedin",
        ):
            sources[field_name] = "front" if getattr(front, field_name) else "none"
        for list_field in ("emails", "phones", "websites", "social_links", "additional_info"):
            sources[list_field] = "front" if getattr(front, list_field) else "none"
        return front, [], sources

    conflicts: list[FieldConflict] = []
    sources: dict[str, str] = {}

    def merge_scalar(field_name: str) -> str | None:
        f_val = getattr(front, field_name)
        b_val = getattr(back, field_name)
        if f_val and b_val:
            if f_val.strip().lower() == b_val.strip().lower():
                sources[field_name] = "both"
                return f_val
            conflicts.append(
                FieldConflict(
                    field=field_name,
                    front_value=f_val,
                    back_value=b_val,
                    chosen_value=f_val,
                    reason="Front and back sides contained different values; kept front value and preserved back value in conflicts.",
                )
            )
            sources[field_name] = "both"
            return f_val
        if f_val:
            sources[field_name] = "front"
            return f_val
        if b_val:
            sources[field_name] = "back"
            return b_val
        sources[field_name] = "none"
        return None

    full_name = merge_scalar("full_name")
    first_name = front.first_name if full_name == front.full_name else back.first_name
    last_name = front.last_name if full_name == front.full_name else back.last_name

    job_title = merge_scalar("job_title")
    company = merge_scalar("company")
    company_tagline = merge_scalar("company_tagline")
    address = merge_scalar("address")
    linkedin = merge_scalar("linkedin")

    emails, sources["emails"] = _dedupe_list(front.emails, back.emails)
    phones, sources["phones"] = _dedupe_list(front.phones, back.phones)
    websites, sources["websites"] = _dedupe_list(front.websites, back.websites)
    social_links, sources["social_links"] = _dedupe_list(
        front.social_links, back.social_links
    )
    additional_info, sources["additional_info"] = _dedupe_list(
        front.additional_info, back.additional_info
    )

    combined_raw = "\n\n".join(
        part
        for part in (
            f"[FRONT]\n{front.raw_ocr_text}" if front.raw_ocr_text.strip() else "",
            f"[BACK]\n{back.raw_ocr_text}" if back.raw_ocr_text.strip() else "",
        )
        if part
    )

    merged = ExtractedContactData(
        full_name=full_name,
        first_name=first_name,
        last_name=last_name,
        job_title=job_title,
        company=company,
        company_tagline=company_tagline,
        emails=emails,
        phones=phones,
        websites=websites,
        address=address,
        linkedin=linkedin,
        social_links=social_links,
        additional_info=additional_info,
        raw_ocr_text=combined_raw,
    )
    return merged, conflicts, sources
