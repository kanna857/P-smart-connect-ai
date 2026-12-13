"""Phase 1 tests for AI Engine contracts, swappable providers, and health endpoint."""

from fastapi.testclient import TestClient

from app.contracts import (
    ExtractedContactData,
    ImageInput,
    OCRResult,
    OCRTextBlock,
    PreprocessedImage,
)
from app.extraction import BasicTextExtractor, StructuredContactExtractor
from app.ocr import OCRProvider
from app.pipeline import CardProcessingPipeline
from main import create_ai_engine_app


class _CustomOCRProvider(OCRProvider):
    @property
    def provider_name(self) -> str:
        return "custom-test-ocr"

    def recognize(self, image: PreprocessedImage) -> OCRResult:
        return OCRResult(
            provider=self.provider_name,
            raw_text="Jane Doe\njane@acme.io\n+1 555-0199",
            blocks=[
                OCRTextBlock(text="Jane Doe", confidence=0.95),
                OCRTextBlock(text="jane@acme.io", confidence=0.90),
            ],
        )


class _CustomExtractor(StructuredContactExtractor):
    @property
    def provider_name(self) -> str:
        return "custom-test-extractor"

    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        lines = BasicTextExtractor().extract_lines(ocr_result)
        return ExtractedContactData(
            full_name=lines[0] if lines else None,
            emails=[lines[1]] if len(lines) > 1 else [],
            phones=[lines[2]] if len(lines) > 2 else [],
        )


def test_default_pipeline_runs_without_paid_services() -> None:
    pipeline = CardProcessingPipeline()
    result = pipeline.process(ImageInput(image_id="card-001"))

    assert result.image_id == "card-001"
    assert result.mode == "stub"
    assert result.ocr.provider == "mock-ocr"
    assert result.validation.is_valid is True
    assert result.confidence.overall_score == 0.0


def test_pipeline_supports_swappable_providers() -> None:
    pipeline = CardProcessingPipeline(
        ocr_provider=_CustomOCRProvider(),
        extractor=_CustomExtractor(),
    )
    result = pipeline.process(ImageInput(image_id="card-002"))

    assert result.ocr.provider == "custom-test-ocr"
    assert result.contact.full_name == "Jane Doe"
    assert result.contact.emails == ["jane@acme.io"]
    assert result.validation.is_valid is True
    assert result.confidence.overall_score > 0.8


def test_ai_engine_health_endpoint() -> None:
    app = create_ai_engine_app()
    client = TestClient(app)

    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["paid_integrations_active"] is False
    assert data["providers"]["ocr"] == "rapidocr-onnx"
