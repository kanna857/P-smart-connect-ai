"""Abstract contract and mock implementation for OCR providers."""

from abc import ABC, abstractmethod

from app.contracts import OCRResult, OCRTextBlock, PreprocessedImage


class OCRProvider(ABC):
    """Provider-independent contract for optical character recognition."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique identifier for the OCR backend (e.g., tesseract, paddle, cloud)."""

    @abstractmethod
    def recognize(self, image: PreprocessedImage) -> OCRResult:
        """Extract raw text and text blocks from a preprocessed image."""


class MockOCRProvider(OCRProvider):
    """Phase 1 mock OCR provider for pipeline and contract testing."""

    @property
    def provider_name(self) -> str:
        return "mock-ocr"

    def recognize(self, image: PreprocessedImage) -> OCRResult:
        return OCRResult(
            provider=self.provider_name,
            raw_text="",
            blocks=[
                OCRTextBlock(
                    text="[Phase 1 placeholder OCR output]",
                    confidence=0.0,
                    bounding_box=None,
                )
            ],
        )
