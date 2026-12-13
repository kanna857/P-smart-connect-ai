"""Contracts and baseline scorer for confidence estimation."""

from abc import ABC, abstractmethod

from app.contracts import (
    ConfidenceReport,
    ExtractedContactData,
    OCRResult,
    ValidationResult,
)


class ConfidenceScorer(ABC):
    """Contract for computing field-level and overall extraction confidence."""

    @abstractmethod
    def score(
        self,
        ocr: OCRResult,
        contact: ExtractedContactData,
        validation: ValidationResult,
    ) -> ConfidenceReport:
        """Produce normalized confidence scores in [0.0, 1.0]."""


class WeightedConfidenceScorer(ConfidenceScorer):
    """Provider-independent deterministic confidence scorer."""

    def score(
        self,
        ocr: OCRResult,
        contact: ExtractedContactData,
        validation: ValidationResult,
    ) -> ConfidenceReport:
        ocr_avg = (
            sum(block.confidence for block in ocr.blocks) / len(ocr.blocks)
            if ocr.blocks
            else 0.0
        )
        field_scores: dict[str, float] = {
            "full_name": round(ocr_avg, 3) if contact.full_name else 0.0,
            "company": round(ocr_avg, 3) if contact.company else 0.0,
            "emails": round(ocr_avg, 3) if contact.emails else 0.0,
            "phones": round(ocr_avg, 3) if contact.phones else 0.0,
        }
        populated = [v for v in field_scores.values() if v > 0.0]
        overall = sum(populated) / len(populated) if populated else 0.0
        if not validation.is_valid:
            overall *= 0.5

        return ConfidenceReport(
            overall_score=round(min(max(overall, 0.0), 1.0), 3),
            field_scores=field_scores,
        )
