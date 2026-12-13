"""Abstract contracts for text extraction and structured AI contact parsing."""

from abc import ABC, abstractmethod

from app.contracts import ExtractedContactData, OCRResult


class TextExtractor(ABC):
    """Contract for normalizing raw OCR blocks into clean text lines."""

    @abstractmethod
    def extract_lines(self, ocr_result: OCRResult) -> list[str]:
        """Return ordered non-empty text lines from OCR output."""


class StructuredContactExtractor(ABC):
    """Provider-independent contract for LLM/NLP structured contact extraction."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier of the AI extraction provider."""

    @abstractmethod
    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        """Convert OCR text into structured contact fields."""


# Canonical alias expected by consumers referencing ContactExtractor.
ContactExtractor = StructuredContactExtractor


class BasicTextExtractor(TextExtractor):
    """Deterministic line-splitter over OCR results."""

    def extract_lines(self, ocr_result: OCRResult) -> list[str]:
        if ocr_result.raw_text.strip():
            return [line.strip() for line in ocr_result.raw_text.splitlines() if line.strip()]
        return [block.text.strip() for block in ocr_result.blocks if block.text.strip()]


class StubContactExtractor(StructuredContactExtractor):
    """Phase 1 placeholder extractor (no paid AI service integration)."""

    @property
    def provider_name(self) -> str:
        return "stub-extractor"

    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        return ExtractedContactData(
            notes="Phase 1 stub extraction; no external AI provider invoked.",
        )
