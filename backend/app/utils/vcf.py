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
    if show_company:
        company = profile.get("company_name")
        department = profile.get("department")
        if company:
            org_value = _escape_vcf_value(str(company))
            if department:
                org_value = f"{org_value};{_escape_vcf_value(str(department))}"
            lines.append(f"ORG:{org_value}")
        office = profile.get("office_location")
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
