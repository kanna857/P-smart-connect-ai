"""Abstract contract and stub implementation for image preprocessing."""

from abc import ABC, abstractmethod

from app.contracts import ImageInput, PreprocessedImage


class ImagePreprocessor(ABC):
    """Contract for business card image preprocessing providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Identifier of the preprocessing implementation."""

    @abstractmethod
    def preprocess(self, image: ImageInput) -> PreprocessedImage:
        """Normalize orientation, contrast, and resolution before OCR."""


class StubImagePreprocessor(ImagePreprocessor):
    """Phase 1 placeholder preprocessor returning contract-compliant metadata."""

    @property
    def name(self) -> str:
        return "stub-preprocessor"

    def preprocess(self, image: ImageInput) -> PreprocessedImage:
        return PreprocessedImage(
            image_id=image.image_id,
            normalized_format="image/png",
            applied_steps=["contract_stub_noop"],
            quality_score=1.0,
        )
