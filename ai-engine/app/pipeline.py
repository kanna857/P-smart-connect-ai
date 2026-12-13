"""Provider-independent business card processing pipeline orchestrators."""

from app.config import AIEngineSettings, get_ai_engine_settings
from app.contracts import (
    FullExtractionResponse,
    ImageInput,
    OCRResult,
    PipelineResult,
    PreprocessedImage,
    SideProcessingResult,
    ValidationIssue,
)
from app.extraction import (
    ExtractionWithEvidence,
    LLMContactExtractor,
    RuleBasedContactExtractor,
    StubContactExtractor,
    StructuredContactExtractor,
    merge_front_and_back_contacts,
)
from app.ocr import ClientOCRProvider, MockOCRProvider, OCRProvider, RapidOCRProvider
from app.preprocessing import (
    ImagePreprocessor,
    PillowImagePreprocessor,
    StubImagePreprocessor,
)
from app.validation import (
    BasicContactValidator,
    ConfidenceScorer,
    ContactValidator,
    EvidenceConfidenceScorer,
    InternationalContactValidator,
    WeightedConfidenceScorer,
)


class CardProcessingPipeline:
    """Phase 1 single-image contract pipeline preserved for backward compatibility."""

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
        """Execute the single-image pipeline."""
        preprocessed = self.preprocessor.preprocess(image)
        ocr_result = self.ocr_provider.recognize(preprocessed)
        contact = self.extractor.extract(ocr_result)
        validation = self.validator.validate(contact)
        confidence = self.scorer.score(ocr_result, contact, validation)

        return PipelineResult(
            image_id=image.image_id,
            mode="stub" if isinstance(self.ocr_provider, MockOCRProvider) else "live",
            preprocessing=preprocessed,
            ocr=ocr_result,
            contact=contact,
            validation=validation,
            confidence=confidence,
        )


class CardExtractionOrchestrator:
    """Phase 3.2 production orchestrator for front + optional back card extraction."""

    def __init__(
        self,
        preprocessor: ImagePreprocessor | None = None,
        ocr_provider: OCRProvider | None = None,
        extractor: StructuredContactExtractor | None = None,
        validator: InternationalContactValidator | None = None,
        scorer: EvidenceConfidenceScorer | None = None,
        settings: AIEngineSettings | None = None,
    ) -> None:
        self.settings = settings or get_ai_engine_settings()
        self.preprocessor = preprocessor or PillowImagePreprocessor()
        self.ocr_provider = ocr_provider or RapidOCRProvider()
        self.extractor: StructuredContactExtractor = extractor or LLMContactExtractor(
            settings=self.settings,
            fallback=RuleBasedContactExtractor(),
        )
        self.validator = validator or InternationalContactValidator()
        self.scorer = scorer or EvidenceConfidenceScorer()

    def _run_extractor(self, ocr_result: OCRResult) -> ExtractionWithEvidence:
        extract_fn = getattr(self.extractor, "extract_with_evidence", None)
        if callable(extract_fn):
            return extract_fn(ocr_result)
        return ExtractionWithEvidence(
            contact=self.extractor.extract(ocr_result),
            provider_used=self.extractor.provider_name,
        )

    def describe_providers(self) -> dict[str, str]:
        return {
            "preprocessing": self.preprocessor.name,
            "ocr": self.ocr_provider.provider_name,
            "extraction": self.extractor.provider_name,
            "validation": type(self.validator).__name__,
            "confidence": type(self.scorer).__name__,
        }

    def process_card(
        self,
        *,
        front_image: ImageInput | None = None,
        back_image: ImageInput | None = None,
        front_client_ocr_lines: list[str] | None = None,
        back_client_ocr_lines: list[str] | None = None,
        client_ocr_provider_name: str = "on-device-mlkit",
    ) -> FullExtractionResponse:
        if front_image is None and not front_client_ocr_lines:
            raise ValueError("Front image bytes or front OCR lines must be provided.")

        sides: list[SideProcessingResult] = []

        # Front side
        if front_client_ocr_lines:
            front_pre = PreprocessedImage(
                image_id=front_image.image_id if front_image else "front",
                applied_steps=["on_device_ocr_supplied"],
                quality_score=0.9,
            )
            front_ocr = ClientOCRProvider(
                client_ocr_provider_name, front_client_ocr_lines
            ).recognize(front_pre)
        else:
            assert front_image is not None
            front_pre = self.preprocessor.preprocess(front_image)
            front_ocr = self.ocr_provider.recognize(front_pre)

        sides.append(SideProcessingResult(side="front", preprocessing=front_pre, ocr=front_ocr))
        front_extracted = self._run_extractor(front_ocr)
        if front_extracted.used_fallback:
            front_ocr.warnings.append(
                "Cloud LLM extractor unavailable; used deterministic rule-based fallback."
            )

        # Optional back side
        back_pre: PreprocessedImage | None = None
        back_ocr: OCRResult | None = None
        back_extracted: ExtractionWithEvidence | None = None

        if back_client_ocr_lines:
            back_pre = PreprocessedImage(
                image_id=back_image.image_id if back_image else "back",
                applied_steps=["on_device_ocr_supplied"],
                quality_score=0.9,
            )
            back_ocr = ClientOCRProvider(
                client_ocr_provider_name, back_client_ocr_lines
            ).recognize(back_pre)
            sides.append(SideProcessingResult(side="back", preprocessing=back_pre, ocr=back_ocr))
            back_extracted = self._run_extractor(back_ocr)
        elif back_image is not None and back_image.payload_bytes:
            back_pre = self.preprocessor.preprocess(back_image)
            back_ocr = self.ocr_provider.recognize(back_pre)
            sides.append(SideProcessingResult(side="back", preprocessing=back_pre, ocr=back_ocr))
            back_extracted = self._run_extractor(back_ocr)

        merged_contact, conflicts, source_sides = merge_front_and_back_contacts(
            front_extracted.contact,
            back_extracted.contact if back_extracted else None,
        )

        combined_evidence: dict[str, list[str]] = {}
        for k, vals in front_extracted.evidence.items():
            combined_evidence.setdefault(k, []).extend(vals)
        if back_extracted:
            for k, vals in back_extracted.evidence.items():
                combined_evidence.setdefault(k, []).extend(vals)

        combined_candidates: dict[str, list[str]] = {}
        for k, vals in front_extracted.candidates.items():
            combined_candidates.setdefault(k, [])
            for v in vals:
                if v not in combined_candidates[k]:
                    combined_candidates[k].append(v)
        if back_extracted:
            for k, vals in back_extracted.candidates.items():
                combined_candidates.setdefault(k, [])
                for v in vals:
                    if v not in combined_candidates[k]:
                        combined_candidates[k].append(v)

        all_anomalies = list(front_extracted.anomalies) + (
            list(back_extracted.anomalies) if back_extracted else []
        )
        anomaly_fields: set[str] = set()
        confirmation_reasons: dict[str, str] = {}

        validation = self.validator.validate(merged_contact)
        seen_issue_keys = {(iss.field, iss.message) for iss in validation.issues}
        for anomaly in all_anomalies:
            anomaly_fields.add(anomaly.field)
            confirmation_reasons.setdefault(anomaly.field, anomaly.message)
            key = (anomaly.field, anomaly.message)
            if key not in seen_issue_keys:
                seen_issue_keys.add(key)
                validation.issues.append(
                    ValidationIssue(
                        field=anomaly.field,
                        severity=anomaly.severity,
                        message=anomaly.message,
                        suggested_value=anomaly.suggested_value,
                    )
                )
        validation.is_valid = not any(i.severity == "error" for i in validation.issues)

        ocr_results = [s.ocr for s in sides]
        avg_quality = sum(s.preprocessing.quality_score for s in sides) / len(sides)
        any_blurry = any(s.preprocessing.is_blurry for s in sides)
        active_extraction_name = front_extracted.provider_used
        used_llm = active_extraction_name.startswith("llm-")

        confidence = self.scorer.score_with_evidence(
            ocr_results=ocr_results,
            contact=merged_contact,
            validation=validation,
            evidence_map=combined_evidence,
            source_sides=source_sides,
            conflicts=conflicts,
            image_quality=avg_quality,
            is_blurry=any_blurry,
            anomaly_fields=anomaly_fields,
            confirmation_reasons=confirmation_reasons,
            candidates_map=combined_candidates,
            used_llm=used_llm,
        )

        active_ocr_name = (
            client_ocr_provider_name if front_client_ocr_lines else self.ocr_provider.provider_name
        )

        return FullExtractionResponse(
            ocr_provider=active_ocr_name,
            extraction_provider=active_extraction_name,
            sides=sides,
            raw_ocr_text=merged_contact.raw_ocr_text,
            contact=merged_contact,
            conflicts=conflicts,
            validation=validation,
            confidence=confidence,
        )
