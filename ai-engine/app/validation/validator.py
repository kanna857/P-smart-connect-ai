"""Contracts and validators for extracted contact fields."""

from abc import ABC, abstractmethod
import re
from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email
import phonenumbers

from app.contracts import ExtractedContactData, ValidationIssue, ValidationResult

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[\d\s\-().]{7,20}$")

# Diverse international regions evaluated when a phone number omits a country prefix.
_FALLBACK_PHONE_REGIONS = ("US", "GB", "DE", "JP", "SG", "AU", "CA", "AE", "IN")

_KNOWN_SOCIAL_DOMAINS = (
    "linkedin.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "github.com",
    "facebook.com",
    "youtube.com",
)


class ContactValidator(ABC):
    """Contract for validating extracted contact information."""

    @abstractmethod
    def validate(self, contact: ExtractedContactData) -> ValidationResult:
        """Validate extracted fields and return structured issues."""


class BasicContactValidator(ContactValidator):
    """Syntax-level baseline validator preserved for Phase 1 contract tests."""

    def validate(self, contact: ExtractedContactData) -> ValidationResult:
        issues: list[ValidationIssue] = []

        for email in contact.emails:
            if not _EMAIL_RE.match(email.strip()):
                issues.append(
                    ValidationIssue(
                        field="emails",
                        severity="warning",
                        message=f"Email format looks invalid: {email}",
                    )
                )

        for phone in contact.phones:
            if not _PHONE_RE.match(phone.strip()):
                issues.append(
                    ValidationIssue(
                        field="phones",
                        severity="warning",
                        message=f"Phone format looks invalid: {phone}",
                    )
                )

        has_error = any(issue.severity == "error" for issue in issues)
        return ValidationResult(is_valid=not has_error, issues=issues)


def _validate_international_phone(raw_phone: str) -> tuple[bool, str | None]:
    """Validate international phone numbers without assuming a single country."""
    cleaned = raw_phone.strip()
    if not cleaned:
        return False, None

    candidates: list[str | None] = [None] if cleaned.startswith(("+", "00")) else list(_FALLBACK_PHONE_REGIONS)
    normalized_input = f"+{cleaned[2:]}" if cleaned.startswith("00") else cleaned

    for region in candidates:
        try:
            parsed = phonenumbers.parse(normalized_input, region)
            if phonenumbers.is_valid_number(parsed):
                formatted = phonenumbers.format_number(
                    parsed, phonenumbers.PhoneNumberFormat.E164
                )
                return True, formatted
        except phonenumbers.NumberParseException:
            continue

    # Fallback check: accept valid-length international digit sequences with '+' as possible
    digits = re.sub(r"\D", "", cleaned)
    if cleaned.startswith("+") and 7 <= len(digits) <= 15:
        try:
            parsed = phonenumbers.parse(cleaned, None)
            if phonenumbers.is_possible_number(parsed):
                return True, f"+{digits}"
        except phonenumbers.NumberParseException:
            pass
    return False, None


def _validate_url(raw_url: str) -> tuple[bool, str]:
    candidate = raw_url.strip()
    if not candidate.lower().startswith(("http://", "https://")):
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    valid = (
        parsed.scheme in ("http", "https")
        and "." in host
        and not host.startswith(".")
        and not host.endswith(".")
        and " " not in candidate
    )
    return valid, candidate


class InternationalContactValidator(ContactValidator):
    """Comprehensive validator using email-validator, libphonenumber, and URL checks."""

    def validate(self, contact: ExtractedContactData) -> ValidationResult:
        issues: list[ValidationIssue] = []
        normalized_phones: list[str] = []
        normalized_websites: list[str] = []

        # 1. Incomplete extraction check
        if not (contact.full_name or contact.emails or contact.phones):
            issues.append(
                ValidationIssue(
                    field="contact",
                    severity="warning",
                    message="Extraction is incomplete: missing name, email, and phone.",
                )
            )

        # 2. Email validation + duplicate detection
        seen_emails: set[str] = set()
        for email in contact.emails:
            raw = email.strip()
            key = raw.lower()
            if key in seen_emails:
                issues.append(
                    ValidationIssue(
                        field="emails",
                        severity="info",
                        message=f"Duplicate email removed/flagged: {raw}",
                    )
                )
                continue
            seen_emails.add(key)
            try:
                validate_email(raw, check_deliverability=False)
            except EmailNotValidError:
                issues.append(
                    ValidationIssue(
                        field="emails",
                        severity="warning",
                        message=f"Invalid email format: {raw}",
                    )
                )

        # 3. International phone validation + duplicate detection
        seen_phones: set[str] = set()
        for phone in contact.phones:
            ok, e164 = _validate_international_phone(phone)
            dedupe_key = e164 or re.sub(r"\D", "", phone)
            if dedupe_key and dedupe_key in seen_phones:
                issues.append(
                    ValidationIssue(
                        field="phones",
                        severity="info",
                        message=f"Duplicate phone number flagged: {phone}",
                    )
                )
                continue
            if dedupe_key:
                seen_phones.add(dedupe_key)
            if ok and e164:
                normalized_phones.append(e164)
            else:
                issues.append(
                    ValidationIssue(
                        field="phones",
                        severity="warning",
                        message=f"Unverified or invalid international phone number: {phone}",
                    )
                )

        # 4. Website URL validation + duplicate detection
        seen_urls: set[str] = set()
        for url in contact.websites:
            ok, norm_url = _validate_url(url)
            key = norm_url.lower().rstrip("/")
            if key in seen_urls:
                issues.append(
                    ValidationIssue(
                        field="websites",
                        severity="info",
                        message=f"Duplicate website URL flagged: {url}",
                    )
                )
                continue
            seen_urls.add(key)
            if ok:
                normalized_websites.append(norm_url)
            else:
                issues.append(
                    ValidationIssue(
                        field="websites",
                        severity="warning",
                        message=f"Invalid website URL: {url}",
                    )
                )

        # 5. LinkedIn URL check
        if contact.linkedin:
            ok, norm_li = _validate_url(contact.linkedin)
            host = (urlparse(norm_li).hostname or "").lower()
            if not ok or "linkedin.com" not in host:
                issues.append(
                    ValidationIssue(
                        field="linkedin",
                        severity="warning",
                        message=f"Invalid LinkedIn profile URL: {contact.linkedin}",
                    )
                )

        # 6. Other social links validation
        seen_socials: set[str] = set()
        for social in contact.social_links:
            ok, norm_soc = _validate_url(social)
            host = (urlparse(norm_soc).hostname or "").lower()
            key = norm_soc.lower().rstrip("/")
            if key in seen_socials:
                issues.append(
                    ValidationIssue(
                        field="social_links",
                        severity="info",
                        message=f"Duplicate social link flagged: {social}",
                    )
                )
                continue
            seen_socials.add(key)
            if not ok or not any(dom in host for dom in _KNOWN_SOCIAL_DOMAINS):
                issues.append(
                    ValidationIssue(
                        field="social_links",
                        severity="warning",
                        message=f"Unrecognized or invalid social profile URL: {social}",
                    )
                )

        has_error = any(issue.severity == "error" for issue in issues)
        return ValidationResult(
            is_valid=not has_error,
            issues=issues,
            normalized_phones=normalized_phones,
            normalized_websites=normalized_websites,
        )
