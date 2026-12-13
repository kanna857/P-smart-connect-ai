"""Pydantic schemas for Phase 3.2 OCR processing and structured extraction."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ConfidenceLevel = Literal["high", "medium", "low"]
ReviewStatus = Literal["unreviewed", "confirmed", "discarded"]


class ProcessScanRequest(BaseModel):
    """Optional client-supplied on-device OCR lines or force reprocess flag."""

    front_ocr_lines: list[str] | None = None
    back_ocr_lines: list[str] | None = None
    client_ocr_provider: str = "on-device-mlkit"
    force_reprocess: bool = False


class UpdateExtractedContactRequest(BaseModel):
    """Allows user editing of extracted contact fields prior to saving."""

    full_name: str | None = Field(default=None, max_length=160)
    first_name: str | None = Field(default=None, max_length=80)
    last_name: str | None = Field(default=None, max_length=80)
    job_title: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    company_tagline: str | None = Field(default=None, max_length=240)
    emails: list[str] | None = None
    phones: list[str] | None = None
    websites: list[str] | None = None
    address: str | None = Field(default=None, max_length=400)
    linkedin_url: str | None = Field(default=None, max_length=300)
    social_links: list[str] | None = None
    additional_info: list[str] | None = None
    review_status: ReviewStatus | None = None


class OCRResultsResponse(BaseModel):
    """Raw OCR blocks, lines, warnings, and status for a scanned card."""

    scan_id: str
    processing_status: Literal["pending", "processing", "completed", "failed"]
    ocr_provider: str | None = None
    raw_ocr_text: str | None = None
    ocr_blocks: list[dict[str, Any]] = Field(default_factory=list)
    ocr_warnings: list[str] = Field(default_factory=list)
    error_message: str | None = None
    last_processed_at: datetime | None = None


class ExtractedContactResponse(BaseModel):
    """Full structured extraction payload persisted in extracted_contacts."""

    id: str
    user_id: str
    scanned_card_id: str
    full_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    job_title: str | None = None
    company_name: str | None = None
    company_tagline: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = None
    linkedin_url: str | None = None
    social_links: list[str] = Field(default_factory=list)
    additional_info: list[str] = Field(default_factory=list)
    raw_ocr_text: str | None = None
    ocr_blocks: list[dict[str, Any]] = Field(default_factory=list)
    ocr_warnings: list[str] = Field(default_factory=list)
    validation_issues: list[dict[str, Any]] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    field_confidence: dict[str, Any] = Field(default_factory=dict)
    overall_confidence: float | None = None
    overall_confidence_level: ConfidenceLevel = "low"
    ocr_provider: str | None = None
    extraction_provider: str | None = None
    review_status: ReviewStatus = "unreviewed"
    created_at: datetime
    updated_at: datetime
