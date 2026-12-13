"""Phase 3.5.1 tests: preprocessing geometry/lighting, multi-pass RapidOCR, exact extraction & benchmark."""

import json

import httpx

from app.config import AIEngineSettings
from app.contracts import ImageInput, OCRResult, OCRTextBlock
from app.extraction import LLMContactExtractor, RuleBasedContactExtractor
from app.pipeline import CardExtractionOrchestrator
from app.preprocessing import PillowImagePreprocessor
from app.validation.confidence import score_to_level
from tests.ocr_benchmark import build_benchmark_dataset, evaluate_pipeline


def test_phase3_5_1_accuracy_benchmark_meets_exact_targets() -> None:
    report = evaluate_pipeline()
    assert report["total_cards"] == 12
    assert report["exact_name_accuracy"] == 1.0, report["cards"]
    assert report["exact_company_accuracy"] == 1.0, report["cards"]
    assert report["phone_accuracy"] == 1.0, report["cards"]
    assert report["email_accuracy"] == 1.0, report["cards"]
    assert report["avg_cer"] < 0.12


def test_preprocessing_detects_perspective_glare_lighting_and_preserves_original() -> None:
    dataset = {item.card_id: item for item in build_benchmark_dataset()}
    pre = PillowImagePreprocessor()

    persp = pre.preprocess(
        ImageInput(image_id="persp", payload_bytes=dataset["tilted-perspective"].image_bytes)
    )
    assert persp.original_bytes is not None
    assert persp.enhanced_bytes is not None
    assert "card_boundary_detect" in persp.applied_steps
    assert any(s in persp.applied_steps for s in ("perspective_warp", "min_area_crop"))

    glare = pre.preprocess(
        ImageInput(image_id="glare", payload_bytes=dataset["glare-spot"].image_bytes)
    )
    assert glare.glare_detected is True
    assert "illumination_glare_normalize" in glare.applied_steps

    low_light = pre.preprocess(
        ImageInput(image_id="low", payload_bytes=dataset["low-light"].image_bytes)
    )
    assert low_light.uneven_lighting is True
    assert "clahe_contrast" in low_light.applied_steps


def test_confidence_bands_and_ambiguous_candidate_surfacing() -> None:
    assert score_to_level(0.95) == "high"
    assert score_to_level(0.90) == "high"
    assert score_to_level(0.89) == "medium"
    assert score_to_level(0.70) == "medium"
    assert score_to_level(0.69) == "low"

    ocr = OCRResult(
        provider="test-ocr",
        raw_text="Jordan Lee\nTaylor Brooks\njordan@studiozero.io",
        lines=["Jordan Lee", "Taylor Brooks", "jordan@studiozero.io"],
        blocks=[
            OCRTextBlock(text="Jordan Lee", confidence=0.62, bounding_box=(40, 40, 300, 75)),
            OCRTextBlock(text="Taylor Brooks", confidence=0.61, bounding_box=(40, 90, 300, 125)),
            OCRTextBlock(text="jordan@studiozero.io", confidence=0.95, bounding_box=(40, 140, 380, 175)),
        ],
    )
    orch = CardExtractionOrchestrator(extractor=RuleBasedContactExtractor())
    out = orch.process_card(front_image=None, front_client_ocr_lines=ocr.lines)
    # Using direct extractor with boxes verifies candidate generation
    ext_res = RuleBasedContactExtractor().extract_with_evidence(ocr)
    assert "full_name" in ext_res.candidates
    assert len(ext_res.candidates["full_name"]) == 2
    assert out.confidence.fields["full_name"].level in ("high", "medium", "low")


def test_llm_extractor_enforces_digit_fidelity_and_sends_height_clues() -> None:
    captured: list[str] = []

    def _transport(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured.append(body["messages"][1]["content"])
        payload = {
            "full_name": "Kaito Taniguchi",
            "first_name": "Kaito",
            "last_name": "Taniguchi",
            "designation": "Staff Security Engineer",
            "company": "AetherWorks",
            "phones": ["+81 3 5550 1920", "+1 999 000 0000"],  # Second is fabricated!
            "emails": ["kaito@aetherworks.jp"],
            "evidence": {
                "full_name": ["Kaito Taniguchi"],
                "company": ["AetherWorks"],
            },
            "ambiguous_candidates": {
                "company": ["AetherWorks", "Aether Labs"]
            },
            "uncertain_flags": [],
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    client = httpx.Client(transport=httpx.MockTransport(_transport))
    settings = AIEngineSettings(
        ai_llm_provider="openai",
        openai_api_key="sk-fake-unit-key-123456",
        ai_llm_model="gpt-4o-mini",
    )
    ocr = OCRResult(
        provider="rapidocr-onnx",
        raw_text="AetherWorks\nKaito Taniguchi\nStaff Security Engineer\n+81 3 5550 1920\nkaito@aetherworks.jp",
        blocks=[
            OCRTextBlock(text="AetherWorks", confidence=0.97, bounding_box=(40, 30, 320, 78)),
            OCRTextBlock(text="Kaito Taniguchi", confidence=0.96, bounding_box=(40, 95, 340, 130)),
            OCRTextBlock(text="Staff Security Engineer", confidence=0.94, bounding_box=(40, 145, 380, 172)),
            OCRTextBlock(text="+81 3 5550 1920", confidence=0.95, bounding_box=(40, 185, 310, 212)),
            OCRTextBlock(text="kaito@aetherworks.jp", confidence=0.97, bounding_box=(40, 225, 360, 252)),
        ],
    )
    res = LLMContactExtractor(settings=settings, http_client=client).extract_with_evidence(ocr)
    assert "h=48" in captured[0]  # Typography height forwarded to LLM
    assert res.contact.full_name == "Kaito Taniguchi"
    assert res.contact.company == "AetherWorks"
    assert res.contact.phones == ["+81 3 5550 1920"]  # Fabricated digits rejected!
