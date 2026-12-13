"""Phase 3.2 Final Enhancement tests: LLM extraction, fallback, OCR repairs & synthetic cards."""

import io
import json
import logging

import httpx
from PIL import Image, ImageDraw, ImageFilter
import pytest

from app.config import AIEngineSettings
from app.contracts import ImageInput, OCRResult, OCRTextBlock
from app.extraction import LLMContactExtractor, RuleBasedContactExtractor
from app.ocr import RapidOCRProvider
from app.pipeline import CardExtractionOrchestrator
from app.preprocessing import PillowImagePreprocessor


def _render_decorative_card_png(lines: list[str], *, blurry: bool = False) -> bytes:
    img = Image.new("RGB", (1020, 580), color=(244, 247, 252))
    draw = ImageDraw.Draw(img)
    # Decorative left stripe
    draw.rectangle((0, 0, 28, 580), fill=(10, 22, 40))
    y = 55
    for idx, line in enumerate(lines):
        color = (37, 99, 235) if idx == 1 else (15, 23, 42)
        draw.text((64, y), line, fill=color)
        y += 74
    if blurry:
        img = img.filter(ImageFilter.GaussianBlur(radius=2.2))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_rule_based_multicolumn_layout_international_phones_and_multi_email() -> None:
    # Out-of-order interleaved blocks from a 2-column business card layout
    ocr = OCRResult(
        provider="rapidocr-onnx",
        raw_text="ignored-raw-order",
        blocks=[
            OCRTextBlock(text="Hanna Lindqvist", confidence=0.95, bounding_box=(40, 40, 340, 80)),
            OCRTextBlock(text="+ 44 20 7946 0958", confidence=0.92, bounding_box=(540, 45, 920, 80)),
            OCRTextBlock(text="Director of Operations", confidence=0.94, bounding_box=(40, 95, 360, 130)),
            OCRTextBlock(text="hanna@nordicgrid.se", confidence=0.96, bounding_box=(540, 100, 910, 135)),
            OCRTextBlock(text="NordicGrid AB", confidence=0.93, bounding_box=(40, 145, 300, 180)),
            OCRTextBlock(text="billing@nordicgrid.se", confidence=0.95, bounding_box=(540, 150, 910, 185)),
            OCRTextBlock(text="+49 30 901820", confidence=0.90, bounding_box=(540, 200, 860, 235)),
        ],
    )
    res = RuleBasedContactExtractor().extract_with_evidence(ocr)
    c = res.contact

    assert res.layout_mode == "multi-column"
    assert c.full_name == "Hanna Lindqvist"
    assert c.first_name == "Hanna"
    assert c.last_name == "Lindqvist"
    assert c.job_title == "Director of Operations"
    assert c.company == "NordicGrid AB"
    assert len(c.emails) == 2
    assert "hanna@nordicgrid.se" in c.emails
    assert "billing@nordicgrid.se" in c.emails
    assert any("44" in p for p in c.phones)
    assert any("49" in p for p in c.phones)


def test_ai_vs_al_confusion_and_missing_punctuation_flagged_for_confirmation() -> None:
    orchestrator = CardExtractionOrchestrator(
        extractor=RuleBasedContactExtractor(),
    )
    result = orchestrator.process_card(
        front_client_ocr_lines=[
            "Aarav Sharma",
            "Principal Al Architect",
            "SmartConnect Al Solutions",
            "aarav@smartconnectai",
            "https/smartconnectai",
            "+ 91 98765 43210",
        ]
    )

    c = result.contact
    # Candidates proposed safely without silently pretending 100% certainty
    assert c.job_title == "Principal AI Architect"
    assert c.company == "SmartConnect AI Solutions"
    assert "aarav@smartconnect.ai" in c.emails
    assert "https://smartconnect.ai" in c.websites

    # Every uncertain correction MUST be flagged for confirmation and capped below High
    fields = result.confidence.fields
    for fname in ("job_title", "company", "emails", "websites"):
        detail = fields[fname]
        assert detail.needs_confirmation is True
        assert detail.validation_status == "warning"
        assert detail.score <= 0.65
        assert detail.value is not None
        assert len(detail.evidence) >= 1


def test_personal_name_al_is_not_incorrectly_converted_to_ai() -> None:
    ocr = OCRResult(
        provider="test-ocr",
        raw_text="Al Pacino\nCreative Director\nCinema Studio LLC",
        lines=["Al Pacino", "Creative Director", "Cinema Studio LLC"],
    )
    res = RuleBasedContactExtractor().extract_with_evidence(ocr)
    assert res.contact.full_name == "Al Pacino"
    assert res.anomalies == []


def test_real_rapidocr_on_decorative_and_low_quality_blurry_images() -> None:
    sharp_png = _render_decorative_card_png(
        [
            "Kenji Takahashi",
            "Principal Robotics Engineer",
            "Kuroda Automation Corp",
            "+81 3-5550-1920",
            "kenji@kuroda-robotics.jp",
        ],
        blurry=False,
    )
    blurry_png = _render_decorative_card_png(
        [
            "Kenji Takahashi",
            "Principal Robotics Engineer",
            "Kuroda Automation Corp",
            "+81 3-5550-1920",
            "kenji@kuroda-robotics.jp",
        ],
        blurry=True,
    )

    orchestrator = CardExtractionOrchestrator(
        preprocessor=PillowImagePreprocessor(),
        ocr_provider=RapidOCRProvider(),
        extractor=RuleBasedContactExtractor(),
    )
    sharp_out = orchestrator.process_card(
        front_image=ImageInput(image_id="sharp-deco", content_type="image/png", payload_bytes=sharp_png)
    )
    blurry_out = orchestrator.process_card(
        front_image=ImageInput(image_id="blur-deco", content_type="image/png", payload_bytes=blurry_png)
    )

    assert sharp_out.sides[0].ocr.provider == "rapidocr-onnx"
    assert blurry_out.sides[0].preprocessing.blur_score is not None
    assert sharp_out.sides[0].preprocessing.blur_score is not None
    assert blurry_out.sides[0].preprocessing.blur_score < sharp_out.sides[0].preprocessing.blur_score


def test_mocked_llm_openai_strict_json_evidence_anti_hallucination_and_privacy(caplog) -> None:
    captured_payloads: list[dict] = []

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_payloads.append(body)
        user_msg = body["messages"][1]["content"]
        if "Director of Strategy" in user_msg:
            llm_json = {
                "full_name": "Priya Nair",
                "first_name": "Priya",
                "last_name": "Nair",
                "designation": "Director of Strategy",
                "emails": ["support@velocecloud.io"],
                "evidence": {
                    "full_name": ["Priya Nair"],
                    "designation": ["Director of Strategy"],
                    "emails": ["support@velocecloud.io"],
                },
                "uncertain_flags": [],
            }
        else:
            # Mocked LLM attempts one valid extraction + one hallucinated email that MUST be stripped
            llm_json = {
                "full_name": "Priya Nair",
                "first_name": "Priya",
                "last_name": "Nair",
                "designation": "VP of Product",
                "company": "Veloce Cloud Pvt Ltd",
                "company_tagline": "Edge Speed. Global Reach.",
                "phones": ["+1 415 555 0199"],
                "emails": ["priya@velocecloud.io", "invented@hallucination.org"],
                "websites": ["https://velocecloud.io"],
                "address": "450 Townsend St, San Francisco, CA 94107",
                "linkedin": "https://www.linkedin.com/in/priyanair",
                "social_links": ["https://x.com/priyanair"],
                "additional_info": ["Hall C Booth 42"],
                "evidence": {
                    "full_name": ["Priya Nair"],
                    "designation": ["VP of Product"],
                    "company": ["Veloce Cloud Pvt Ltd"],
                    "emails": ["priya@velocecloud.io"],
                },
                "uncertain_flags": [
                    {
                        "field": "designation",
                        "original_ocr": "VP of Product",
                        "suggested_value": "VP of Product",
                        "reason": "Multi-column line grouping confirmation",
                    }
                ],
            }
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(llm_json)}}]},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_transport))
    settings = AIEngineSettings(
        ai_llm_provider="openai",
        openai_api_key="sk-test-fake-unit-key-123456",
        ai_llm_model="gpt-4o-mini",
    )
    extractor = LLMContactExtractor(settings=settings, http_client=mock_client)
    orchestrator = CardExtractionOrchestrator(extractor=extractor)

    caplog.set_level(logging.DEBUG)
    result = orchestrator.process_card(
        front_client_ocr_lines=[
            "Priya Nair",
            "VP of Product",
            "Veloce Cloud Pvt Ltd",
            "Edge Speed. Global Reach.",
            "+ 1 415 555 0199",
            "priya@velocecloud.io",
            "https://velocecloud.io",
            "450 Townsend St, San Francisco, CA 94107",
            "https://www.linkedin.com/in/priyanair",
            "https://x.com/priyanair",
            "Hall C Booth 42",
        ],
        back_client_ocr_lines=[
            "Priya Nair",
            "Director of Strategy",
            "support@velocecloud.io",
        ],
    )

    assert len(captured_payloads) >= 1
    serialized_req = json.dumps(captured_payloads[0])
    assert "image_base64" not in serialized_req  # Raw images never sent to LLM
    assert result.extraction_provider == "llm-openai:gpt-4o-mini"
    assert result.contact.full_name == "Priya Nair"
    assert result.contact.first_name == "Priya"
    assert result.contact.last_name == "Nair"
    assert "priya@velocecloud.io" in result.contact.emails
    assert "invented@hallucination.org" not in result.contact.emails  # Stripped hallucination
    assert "support@velocecloud.io" in result.contact.emails  # Back card merged

    # Front vs Back designation conflict + LLM uncertain flag preserved
    assert any(cf.field == "job_title" for cf in result.conflicts)
    title_detail = result.confidence.fields["job_title"]
    assert title_detail.value == "VP of Product"
    assert title_detail.needs_confirmation is True
    assert title_detail.validation_status == "warning"
    assert len(title_detail.evidence) >= 1

    # No PII leaked into application logs
    log_text = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "Priya Nair" not in log_text
    assert "priya@velocecloud.io" not in log_text
    assert "sk-test-fake-unit-key" not in log_text


def test_mocked_llm_gemini_and_graceful_failure_fallback(caplog) -> None:
    # 1. Mocked Gemini success path
    def _gemini_ok(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-goog-api-key") == "AIzaFakeGeminiTestKey"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "full_name": "Claire Dubois",
                                            "designation": "Head of Design",
                                            "company": "Atelier Lyon",
                                            "phones": ["+33 1 42 68 55 00"],
                                            "emails": ["claire@atelierlyon.fr"],
                                            "evidence": {"full_name": ["Claire Dubois"]},
                                            "uncertain_flags": [],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    gemini_settings = AIEngineSettings(
        ai_llm_provider="gemini",
        gemini_api_key="AIzaFakeGeminiTestKey",
        ai_llm_model="gemini-2.0-flash",
    )
    gemini_ext = LLMContactExtractor(
        settings=gemini_settings,
        http_client=httpx.Client(transport=httpx.MockTransport(_gemini_ok)),
    )
    out = CardExtractionOrchestrator(extractor=gemini_ext).process_card(
        front_client_ocr_lines=[
            "Claire Dubois",
            "Head of Design",
            "Atelier Lyon",
            "+33 1 42 68 55 00",
            "claire@atelierlyon.fr",
        ]
    )
    assert out.extraction_provider == "llm-gemini:gemini-2.0-flash"
    assert out.contact.full_name == "Claire Dubois"
    assert out.contact.job_title == "Head of Design"

    # 2. LLM HTTP 503 failure falls back silently and safely without logging PII
    def _llm_503(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "upstream overloaded"})

    failing_ext = LLMContactExtractor(
        settings=AIEngineSettings(ai_llm_provider="openai", openai_api_key="sk-secret-key-999"),
        http_client=httpx.Client(transport=httpx.MockTransport(_llm_503)),
    )
    caplog.clear()
    caplog.set_level(logging.WARNING)
    fallback_out = CardExtractionOrchestrator(extractor=failing_ext).process_card(
        front_client_ocr_lines=[
            "Lucas Meyer",
            "Principal Engineer",
            "Berlin Cloud GmbH",
            "lucas@berlincloud.de",
        ]
    )
    assert fallback_out.extraction_provider == "rule-based-extractor"
    assert fallback_out.contact.full_name == "Lucas Meyer"
    assert any("fallback" in w.lower() for w in fallback_out.sides[0].ocr.warnings)

    log_text = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "Lucas Meyer" not in log_text
    assert "lucas@berlincloud.de" not in log_text
    assert "sk-secret-key-999" not in log_text


_LIVE_LLM_SETTINGS = AIEngineSettings()


@pytest.mark.skipif(
    not _LIVE_LLM_SETTINGS.has_real_llm_config,
    reason="No live server-side LLM API key configured (OPENAI_API_KEY / GEMINI_API_KEY / AI_PROVIDER_API_KEY).",
)
def test_real_configured_llm_extraction_optional() -> None:
    orchestrator = CardExtractionOrchestrator(settings=_LIVE_LLM_SETTINGS)
    res = orchestrator.process_card(
        front_client_ocr_lines=[
            "Rohan Kulkarni",
            "Senior Solutions Architect",
            "Indus Tech Systems",
            "rohan@industech.io",
            "+91 98201 11223",
        ]
    )
    assert res.extraction_provider.startswith("llm-")
    assert res.contact.full_name == "Rohan Kulkarni"
