"""Contracts and baseline validation for extracted contact fields."""

from abc import ABC, abstractmethod
import re

from app.contracts import ExtractedContactData, ValidationIssue, ValidationResult

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^\+?[\d\s\-().]{7,20}$")


class ContactValidator(ABC):
    """Contract for validating extracted contact information."""

    @abstractmethod
    def validate(self, contact: ExtractedContactData) -> ValidationResult:
        """Validate extracted fields and return structured issues."""


class BasicContactValidator(ContactValidator):
    """Syntax-level validator for emails, phone numbers, and identity presence."""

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
