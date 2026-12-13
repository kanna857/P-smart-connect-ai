"""Provider-independent data contracts for the SmartConnect AI pipeline."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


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


class OCRTextBlock(BaseModel):
    """Single recognized text span from an OCR provider."""

    text: str
    confidence: float = Field(ge=0.0, le=1.0)
    bounding_box: tuple[float, float, float, float] | None = None


class OCRResult(BaseModel):
    """Output of an OCR provider."""

    provider: str
    raw_text: str
    blocks: list[OCRTextBlock] = Field(default_factory=list)


class ExtractedContactData(BaseModel):
    """Structured contact entities extracted from raw OCR text."""

    full_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    job_title: str | None = None
    company: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = None
    notes: str | None = None


class ValidationIssue(BaseModel):
    """Validation finding on extracted contact fields."""

    field: str
    severity: Literal["info", "warning", "error"]
    message: str


class ValidationResult(BaseModel):
    """Validation summary for extracted contact data."""

    is_valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)


class ConfidenceReport(BaseModel):
    """Field-level and overall confidence score summary."""

    overall_score: float = Field(ge=0.0, le=1.0)
    field_scores: dict[str, float] = Field(default_factory=dict)


class PipelineResult(BaseModel):
    """End-to-end contract output for card processing."""

    image_id: str
    mode: Literal["stub", "live"] = "stub"
    preprocessing: PreprocessedImage
    ocr: OCRResult
    contact: ExtractedContactData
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
