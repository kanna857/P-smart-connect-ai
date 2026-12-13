"""Provider-independent data contracts for the SmartConnect AI pipeline."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ConfidenceLevel = Literal["high", "medium", "low"]
CardSide = Literal["front", "back"]


class ImageInput(BaseModel):
    """Raw input descriptor for a business card image."""

    image_id: str
    content_type: str = "image/jpeg"
    width_px: int | None = Field(default=None, ge=1)
    height_px: int | None = Field(default=None, ge=1)
    payload_bytes: bytes | None = None


class PreprocessedImage(BaseModel):
    """Normalized image output produced by an ImagePreprocessor."""

    image_id: str
    normalized_format: str = "image/png"
    applied_steps: list[str] = Field(default_factory=list)
    quality_score: float = Field(default=1.0, ge=0.0, le=1.0)
    processed_bytes: bytes | None = Field(default=None, exclude=True)
    original_bytes: bytes | None = Field(default=None, exclude=True)
    enhanced_bytes: bytes | None = Field(default=None, exclude=True)
    width_px: int | None = None
    height_px: int | None = None
    blur_score: float | None = None
    is_blurry: bool = False
    was_rotated: bool = False
    glare_detected: bool = False
    uneven_lighting: bool = False


class OCRTextBlock(BaseModel):
    """Single recognized text span from an OCR provider."""

    text: str
    confidence: float = Field(ge=0.0, le=1.0)
    bounding_box: tuple[float, float, float, float] | None = None
    polygon: list[list[float]] | None = None
    line_index: int | None = None
    block_index: int | None = None


class OCRResult(BaseModel):
    """Output of an OCR provider."""

    provider: str
    raw_text: str
    lines: list[str] = Field(default_factory=list)
    blocks: list[OCRTextBlock] = Field(default_factory=list)
    languages_detected: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExtractedContactData(BaseModel):
    """Structured contact entities extracted from raw OCR text."""

    full_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    job_title: str | None = None
    company: str | None = None
    company_tagline: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = None
    linkedin: str | None = None
    social_links: list[str] = Field(default_factory=list)
    additional_info: list[str] = Field(default_factory=list)
    raw_ocr_text: str = ""
    notes: str | None = None


class FieldConflict(BaseModel):
    """Records conflicting values discovered between front and back card images."""

    field: str
    front_value: str | None = None
    back_value: str | None = None
    chosen_value: str | None = None
    reason: str


class ValidationIssue(BaseModel):
    """Validation finding on extracted contact fields."""

    field: str
    severity: Literal["info", "warning", "error"]
    message: str
    suggested_value: str | None = None


class ValidationResult(BaseModel):
    """Validation summary for extracted contact data."""

    is_valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    normalized_phones: list[str] = Field(default_factory=list)
    normalized_websites: list[str] = Field(default_factory=list)


class FieldConfidenceDetail(BaseModel):
    """Per-field value, OCR evidence, score, level, and validation metadata."""

    value: str | list[str] | None = None
    score: float = Field(ge=0.0, le=1.0)
    level: ConfidenceLevel
    evidence: list[str] = Field(default_factory=list)
    source_side: Literal["front", "back", "both", "none"] = "none"
    validation_status: Literal["valid", "warning", "error", "unverified"] = "valid"
    validation_message: str | None = None
    needs_confirmation: bool = False
    confirmation_reason: str | None = None
    candidates: list[str] = Field(default_factory=list)


class ConfidenceReport(BaseModel):
    """Field-level and overall confidence score summary."""

    overall_score: float = Field(ge=0.0, le=1.0)
    overall_level: ConfidenceLevel = "low"
    field_scores: dict[str, float] = Field(default_factory=dict)
    fields: dict[str, FieldConfidenceDetail] = Field(default_factory=dict)


class PipelineResult(BaseModel):
    """End-to-end contract output for single-image card processing."""

    image_id: str
    mode: Literal["stub", "live"] = "stub"
    preprocessing: PreprocessedImage
    ocr: OCRResult
    contact: ExtractedContactData
    validation: ValidationResult
    confidence: ConfidenceReport


class SideProcessingResult(BaseModel):
    """Per-side (front or back) preprocessing and OCR summary."""

    side: CardSide
    preprocessing: PreprocessedImage
    ocr: OCRResult


class FullExtractionResponse(BaseModel):
    """Complete front + optional back extraction, validation, and confidence response."""

    ocr_provider: str
    extraction_provider: str
    sides: list[SideProcessingResult] = Field(default_factory=list)
    raw_ocr_text: str
    contact: ExtractedContactData
    conflicts: list[FieldConflict] = Field(default_factory=list)
    validation: ValidationResult
    confidence: ConfidenceReport


class AIEngineHealth(BaseModel):
    """Health response for the AI engine service."""

    status: Literal["healthy", "degraded"]
    service: str
    version: str
    timestamp: datetime
    providers: dict[str, str]
    paid_integrations_active: bool = False
