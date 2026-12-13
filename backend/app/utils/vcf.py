"""vCard (VCF 3.0) contact card generator with RFC escaping and privacy masking."""

from datetime import UTC, datetime
import re
from typing import Any


def _escape_vcf_value(value: str) -> str:
    """Escape backslashes, semicolons, commas, and newlines per RFC 2426/6350."""
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def _split_name(display_name: str) -> tuple[str, str]:
    parts = [part for part in display_name.strip().split() if part]
    if not parts:
        return ("", "")
    if len(parts) == 1:
        return ("", parts[0])
    return (parts[-1], " ".join(parts[:-1]))


def sanitize_vcf_filename(name: str) -> str:
    """Create a safe ASCII filename for Content-Disposition headers."""
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-").lower()
    return f"{slug or 'contact'}.vcf"


def generate_business_card_vcf(
    profile: dict[str, Any],
    *,
    respect_privacy: bool = False,
) -> str:
    """Generate a vCard 3.0 string from a business profile dictionary.

    When respect_privacy is True, hidden fields (show_* == False) are omitted.
    """
    display_name = str(profile.get("display_name") or "SmartConnect Contact").strip()
    last_name, first_name = _split_name(display_name)

    lines: list[str] = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{_escape_vcf_value(display_name)}",
        f"N:{_escape_vcf_value(last_name)};{_escape_vcf_value(first_name)};;;",
    ]

    show_company = (not respect_privacy) or bool(profile.get("show_company", True))
    show_location = (not respect_privacy) or bool(profile.get("show_location", True))
    if show_company:
        company = profile.get("company_name")
        department = profile.get("department")
        if company:
            org_value = _escape_vcf_value(str(company))
            if department:
                org_value = f"{org_value};{_escape_vcf_value(str(department))}"
            lines.append(f"ORG:{org_value}")
        office = profile.get("office_location") if show_location else None
        if office:
            lines.append(f"ADR;TYPE=WORK:;;{_escape_vcf_value(str(office))};;;;")

    if profile.get("job_title"):
        lines.append(f"TITLE:{_escape_vcf_value(str(profile['job_title']))}")

    if ((not respect_privacy) or bool(profile.get("show_email", True))) and profile.get("work_email"):
        lines.append(f"EMAIL;TYPE=INTERNET,WORK:{_escape_vcf_value(str(profile['work_email']))}")

    if ((not respect_privacy) or bool(profile.get("show_phone", True))) and profile.get("work_phone"):
        lines.append(f"TEL;TYPE=WORK,VOICE:{_escape_vcf_value(str(profile['work_phone']))}")

    if ((not respect_privacy) or bool(profile.get("show_website", True))) and profile.get("website_url"):
        lines.append(f"URL:{_escape_vcf_value(str(profile['website_url']))}")

    notes: list[str] = []
    if ((not respect_privacy) or bool(profile.get("show_bio", True))) and profile.get("bio"):
        notes.append(str(profile["bio"]))
    if ((not respect_privacy) or bool(profile.get("show_linkedin", True))) and profile.get("linkedin_url"):
        notes.append(f"LinkedIn: {profile['linkedin_url']}")
    if notes:
        lines.append(f"NOTE:{_escape_vcf_value(' | '.join(notes))}")

    rev = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines.append(f"REV:{rev}")
    lines.append("PRODID:-//SmartConnect AI//Business Card//EN")
    lines.append("END:VCARD")

    return "\r\n".join(lines) + "\r\n"


def generate_saved_contact_vcf(
    contact: dict[str, Any],
    *,
    share_email: bool | None = None,
    share_phone: bool | None = None,
    share_company: bool | None = None,
    share_address: bool | None = None,
    share_notes: bool | None = None,
) -> str:
    """Generate a UTF-8 vCard 3.0 payload for a saved contact with explicit privacy filtering."""
    full_name = str(contact.get("full_name") or "SmartConnect Contact").strip()
    first_name = str(contact.get("first_name") or "").strip()
    last_name = str(contact.get("last_name") or "").strip()
    if not first_name and not last_name:
        last_name, first_name = _split_name(full_name)

    include_email = (
        bool(contact.get("share_email_in_vcf", True))
        if share_email is None
        else share_email
    )
    include_phone = (
        bool(contact.get("share_phone_in_vcf", True))
        if share_phone is None
        else share_phone
    )
    include_company = (
        bool(contact.get("share_company_in_vcf", True))
        if share_company is None
        else share_company
    )
    include_address = (
        bool(contact.get("share_address_in_vcf", True))
        if share_address is None
        else share_address
    )
    include_notes = (
        bool(contact.get("share_notes_in_vcf", False))
        if share_notes is None
        else share_notes
    )

    lines: list[str] = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN;CHARSET=UTF-8:{_escape_vcf_value(full_name)}",
        f"N;CHARSET=UTF-8:{_escape_vcf_value(last_name)};{_escape_vcf_value(first_name)};;;",
    ]

    if include_company:
        company = str(contact.get("company_name") or "").strip()
        if company:
            lines.append(f"ORG;CHARSET=UTF-8:{_escape_vcf_value(company)}")
        job_title = str(contact.get("job_title") or "").strip()
        if job_title:
            lines.append(f"TITLE;CHARSET=UTF-8:{_escape_vcf_value(job_title)}")

    if include_phone:
        raw_phones = list(contact.get("phones") or [])
        if not raw_phones and contact.get("primary_phone"):
            raw_phones = [str(contact["primary_phone"])]
        for idx, phone in enumerate(raw_phones):
            cleaned = str(phone).strip()
            if cleaned:
                tel_type = "WORK,VOICE" if idx == 0 else "CELL,VOICE"
                lines.append(f"TEL;TYPE={tel_type}:{_escape_vcf_value(cleaned)}")

    if include_email:
        raw_emails = list(contact.get("emails") or [])
        if not raw_emails and contact.get("primary_email"):
            raw_emails = [str(contact["primary_email"])]
        for idx, email in enumerate(raw_emails):
            cleaned = str(email).strip()
            if cleaned:
                email_type = "INTERNET,WORK" if idx == 0 else "INTERNET"
                lines.append(f"EMAIL;TYPE={email_type}:{_escape_vcf_value(cleaned)}")

    if include_address and contact.get("address"):
        lines.append(
            f"ADR;TYPE=WORK;CHARSET=UTF-8:;;{_escape_vcf_value(str(contact['address']).strip())};;;;"
        )

    websites = list(contact.get("websites") or [])
    if not websites and contact.get("website_url"):
        websites = [str(contact["website_url"])]
    for site in websites:
        cleaned = str(site).strip()
        if cleaned:
            lines.append(f"URL:{_escape_vcf_value(cleaned)}")

    linkedin_url = str(contact.get("linkedin_url") or "").strip()
    if linkedin_url:
        lines.append(f"URL;TYPE=LinkedIn:{_escape_vcf_value(linkedin_url)}")

    if include_notes:
        note_parts: list[str] = []
        if contact.get("notes"):
            note_parts.append(str(contact["notes"]).strip())
        if contact.get("tags"):
            tags_str = ", ".join(str(t).strip() for t in contact["tags"] if str(t).strip())
            if tags_str:
                note_parts.append(f"Tags: {tags_str}")
        if note_parts:
            lines.append(f"NOTE;CHARSET=UTF-8:{_escape_vcf_value(' | '.join(note_parts))}")

    rev = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines.append(f"REV:{rev}")
    lines.append("PRODID:-//SmartConnect AI//Saved Contact Vault//EN")
    lines.append("END:VCARD")

    return "\r\n".join(lines) + "\r\n"
