"""Provider-independent business card processing pipeline orchestrator."""

from app.contracts import ImageInput, PipelineResult
from app.extraction import StubContactExtractor, StructuredContactExtractor
from app.ocr import MockOCRProvider, OCRProvider
from app.preprocessing import ImagePreprocessor, StubImagePreprocessor
from app.validation import (
    BasicContactValidator,
    ConfidenceScorer,
    ContactValidator,
    WeightedConfidenceScorer,
)


class CardProcessingPipeline:
    """Coordinates preprocessing -> OCR -> extraction -> validation -> scoring.

    All stages accept abstract provider interfaces so OCR and AI implementations
    can be swapped independently without changing callers.
    """

    def __init__(
        self,
        preprocessor: ImagePreprocessor | None = None,
        ocr_provider: OCRProvider | None = None,
        extractor: StructuredContactExtractor | None = None,
        validator: ContactValidator | None = None,
        scorer: ConfidenceScorer | None = None,
    ) -> None:
        self.preprocessor = preprocessor or StubImagePreprocessor()
        self.ocr_provider = ocr_provider or MockOCRProvider()
        self.extractor = extractor or StubContactExtractor()
        self.validator = validator or BasicContactValidator()
        self.scorer = scorer or WeightedConfidenceScorer()

    def describe_providers(self) -> dict[str, str]:
        """Return registered provider identifiers."""
        return {
            "preprocessing": self.preprocessor.name,
            "ocr": self.ocr_provider.provider_name,
            "extraction": self.extractor.provider_name,
            "validation": type(self.validator).__name__,
            "confidence": type(self.scorer).__name__,
        }

    def process(self, image: ImageInput) -> PipelineResult:
        """Execute the full Phase 1 contract pipeline."""
        preprocessed = self.preprocessor.preprocess(image)
        ocr_result = self.ocr_provider.recognize(preprocessed)
        contact = self.extractor.extract(ocr_result)
        validation = self.validator.validate(contact)
        confidence = self.scorer.score(ocr_result, contact, validation)

        return PipelineResult(
            image_id=image.image_id,
            mode="stub",
            preprocessing=preprocessed,
            ocr=ocr_result,
            contact=contact,
            validation=validation,
            confidence=confidence,
        )
