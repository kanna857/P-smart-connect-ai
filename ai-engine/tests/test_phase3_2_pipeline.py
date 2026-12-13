"""Phase 3.2 tests for preprocessing, RapidOCR, extraction, merging, validation & scoring."""

import base64
import io

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.contracts import ImageInput, OCRResult, OCRTextBlock
from app.extraction import RuleBasedContactExtractor, merge_front_and_back_contacts
from app.ocr import RapidOCRProvider
from app.pipeline import CardExtractionOrchestrator
from app.preprocessing import PillowImagePreprocessor
from app.validation import EvidenceConfidenceScorer, InternationalContactValidator
from main import create_ai_engine_app


def _render_synthetic_card_png(lines: list[str], rotate_deg: int = 0) -> bytes:
    img = Image.new("RGB", (1000, 560), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 45
    for line in lines:
        draw.text((48, y), line, fill=(10, 10, 10))
        y += 72
    if rotate_deg:
        img = img.rotate(rotate_deg, expand=True)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_pillow_preprocessor_handles_upscale_and_blur_detection() -> None:
    small_png = _render_synthetic_card_png(["Alex Mercer"])
    # Create a tiny low-res blurry image
    tiny = Image.new("RGB", (300, 150), color=(200, 200, 200))
    buf = io.BytesIO()
    tiny.save(buf, format="PNG")

    pre = PillowImagePreprocessor()
    out_small = pre.preprocess(ImageInput(image_id="tiny", payload_bytes=buf.getvalue()))
    out_sharp = pre.preprocess(ImageInput(image_id="sharp", payload_bytes=small_png))

    assert "lanczos_upscale" in out_small.applied_steps
    assert out_small.is_blurry is True
    assert out_sharp.width_px == 1000
    assert out_sharp.processed_bytes is not None


def test_real_rapidocr_extracts_blocks_bboxes_and_handles_rotation() -> None:
    png_bytes = _render_synthetic_card_png(
        [
            "Alex Mercer",
            "Principal Architect",
            "SmartConnect Labs Inc.",
            "alex@smartconnect.ai",
            "+1 415 555 0199",
        ],
        rotate_deg=90,
    )
    pre = PillowImagePreprocessor().preprocess(
        ImageInput(image_id="rot-card", payload_bytes=png_bytes)
    )
    ocr = RapidOCRProvider().recognize(pre)

    assert ocr.provider == "rapidocr-onnx"
    assert len(ocr.blocks) >= 3
    assert all(b.bounding_box is not None for b in ocr.blocks)
    assert any("Alex" in line or "Principal" in line for line in ocr.lines)


def test_extractor_parses_all_fields_without_fabricating_missing_ones() -> None:
    ocr = OCRResult(
        provider="synthetic-ocr",
        raw_text="\n".join(
            [
                "Dr. Elena Rostova",
                "VP of Engineering",
                "Horizon Robotics Inc.",
                "Empowering autonomous logistics.",
                "Tel: +44 20 7946 0958",
                "elena.rostova@horizonrobotics.io",
                "https://horizonrobotics.io",
                "https://www.linkedin.com/in/elenarostova",
                "https://github.com/erostova",
                "Suite 400, 221B Baker Street, London",
                "Booth #14 - TechCrunch Disrupt",
            ]
        ),
        lines=[
            "Dr. Elena Rostova",
            "VP of Engineering",
            "Horizon Robotics Inc.",
            "Empowering autonomous logistics.",
            "Tel: +44 20 7946 0958",
            "elena.rostova@horizonrobotics.io",
            "https://horizonrobotics.io",
            "https://www.linkedin.com/in/elenarostova",
            "https://github.com/erostova",
            "Suite 400, 221B Baker Street, London",
            "Booth #14 - TechCrunch Disrupt",
        ],
    )
    extracted = RuleBasedContactExtractor().extract_with_evidence(ocr)
    c = extracted.contact

    assert c.full_name == "Dr. Elena Rostova"
    assert c.job_title == "VP of Engineering"
    assert c.company == "Horizon Robotics Inc."
    assert c.company_tagline == "Empowering autonomous logistics."
    assert "+44 20 7946 0958" in c.phones
    assert c.emails == ["elena.rostova@horizonrobotics.io"]
    assert "https://horizonrobotics.io" in c.websites
    assert c.linkedin == "https://www.linkedin.com/in/elenarostova"
    assert "https://github.com/erostova" in c.social_links
    assert c.address and "Baker Street" in c.address
    assert "Booth #14 - TechCrunch Disrupt" in c.additional_info
    assert "Dr. Elena Rostova" in c.raw_ocr_text

    # Sparse card: missing fields must remain None/[]
    sparse_ocr = OCRResult(provider="synthetic-ocr", raw_text="Samira Khan", lines=["Samira Khan"])
    sparse = RuleBasedContactExtractor().extract(sparse_ocr)
    assert sparse.full_name == "Samira Khan"
    assert sparse.company is None
    assert sparse.emails == []
    assert sparse.phones == []
    assert sparse.linkedin is None


def test_extractor_preserves_unicode_hindi_japanese_telugu_text() -> None:
    ocr = OCRResult(
        provider="synthetic-ocr",
        raw_text="田中 太郎\nSenior Manager\n+81 3-5550-1920\nनमस्ते इंडिया\nతెలుగు టెక్",
        lines=[
            "田中 太郎",
            "Senior Manager",
            "+81 3-5550-1920",
            "नमस्ते इंडिया",
            "తెలుగు టెక్",
        ],
    )
    c = RuleBasedContactExtractor().extract(ocr)
    assert c.full_name == "田中 太郎"
    assert "नमस्ते इंडिया" in c.raw_ocr_text
    assert "తెలుగు టెక్" in c.raw_ocr_text


def test_front_back_merge_detects_conflicts_and_combines_lists() -> None:
    extractor = RuleBasedContactExtractor()
    front = extractor.extract(
        OCRResult(
            provider="test",
            raw_text="Alex Mercer\nPrincipal Architect\nSmartConnect Labs\nalex@smartconnect.ai",
            lines=["Alex Mercer", "Principal Architect", "SmartConnect Labs", "alex@smartconnect.ai"],
        )
    )
    back = extractor.extract(
        OCRResult(
            provider="test",
            raw_text="Alex Mercer\nManaging Partner\n+1 415 555 0199\nhttps://smartconnect.ai",
            lines=["Alex Mercer", "Managing Partner", "+1 415 555 0199", "https://smartconnect.ai"],
        )
    )

    merged, conflicts, sources = merge_front_and_back_contacts(front, back)
    assert merged.full_name == "Alex Mercer"
    assert merged.job_title == "Principal Architect"
    assert "+1 415 555 0199" in merged.phones
    assert "alex@smartconnect.ai" in merged.emails
    assert len(conflicts) == 1
    assert conflicts[0].field == "job_title"
    assert conflicts[0].front_value == "Principal Architect"
    assert conflicts[0].back_value == "Managing Partner"
    assert sources["phones"] == "back"
    assert sources["emails"] == "front"


def test_international_validation_and_evidence_confidence_scoring() -> None:
    ocr = OCRResult(
        provider="test-ocr",
        raw_text="Alex Mercer\n+1 415-555-0199\n+49 30 901820\nbad-email",
        lines=["Alex Mercer", "+1 415-555-0199", "+49 30 901820", "bad-email"],
        blocks=[
            OCRTextBlock(text="Alex Mercer", confidence=0.96),
            OCRTextBlock(text="+1 415-555-0199", confidence=0.94),
            OCRTextBlock(text="+49 30 901820", confidence=0.91),
            OCRTextBlock(text="bad-email", confidence=0.55),
        ],
    )
    extracted = RuleBasedContactExtractor().extract_with_evidence(ocr)
    extracted.contact.emails.append("bad-email")
    extracted.evidence["emails"] = ["bad-email"]

    val = InternationalContactValidator().validate(extracted.contact)
    assert "+14155550199" in val.normalized_phones or "+4930901820" in val.normalized_phones
    assert any(issue.field == "emails" for issue in val.issues)

    conf = EvidenceConfidenceScorer().score_with_evidence(
        ocr_results=[ocr],
        contact=extracted.contact,
        validation=val,
        evidence_map=extracted.evidence,
        image_quality=0.95,
        is_blurry=False,
    )
    assert conf.fields["full_name"].level in ("high", "medium")
    assert conf.fields["emails"].level == "low"
    assert conf.fields["full_name"].evidence == ["Alex Mercer"]


def test_ai_engine_extract_endpoint_with_client_ocr_and_real_image() -> None:
    app = create_ai_engine_app(orchestrator=CardExtractionOrchestrator())
    client = TestClient(app)

    # 1. Client-supplied ML Kit OCR lines
    res_lines = client.post(
        "/api/v1/extract",
        json={
            "scan_id": "scan-123",
            "front_ocr_lines": [
                "Maya Lin",
                "Product Director",
                "Nova Systems LLC",
                "maya@novasystems.io",
                "+1 650 555 0142",
            ],
        },
    )
    assert res_lines.status_code == 200
    body = res_lines.json()
    assert body["ocr_provider"] == "on-device-mlkit"
    assert body["contact"]["full_name"] == "Maya Lin"
    assert body["contact"]["emails"] == ["maya@novasystems.io"]

    # 2. Real base64 PNG image through RapidOCR
    png_b64 = base64.b64encode(
        _render_synthetic_card_png(
            [
                "Liam Vance",
                "Managing Director",
                "Vance Advisory Ltd",
                "liam@vanceadvisory.com",
            ]
        )
    ).decode("ascii")
    res_img = client.post(
        "/api/v1/extract",
        json={
            "scan_id": "scan-456",
            "front_image_base64": png_b64,
            "front_content_type": "image/png",
        },
    )
    assert res_img.status_code == 200
    img_body = res_img.json()
    assert img_body["ocr_provider"] == "rapidocr-onnx"
    assert len(img_body["raw_ocr_text"]) > 0
