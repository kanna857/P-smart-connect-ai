"""FastAPI health and Phase 3.2 OCR/extraction entrypoint for SmartConnect AI Engine."""

import base64
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.contracts import AIEngineHealth, FullExtractionResponse, ImageInput
from app.pipeline import CardExtractionOrchestrator, CardProcessingPipeline


class ExtractCardRequest(BaseModel):
    """Input payload for AI Engine OCR + structured contact extraction."""

    scan_id: str = "scan-001"
    front_image_base64: str | None = None
    front_content_type: str = "image/jpeg"
    back_image_base64: str | None = None
    back_content_type: str | None = None
    front_ocr_lines: list[str] | None = Field(default=None)
    back_ocr_lines: list[str] | None = Field(default=None)
    client_ocr_provider: str = "on-device-mlkit"


def _decode_b64(raw: str | None) -> bytes | None:
    if not raw:
        return None
    try:
        return base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid base64 image payload: {exc}") from exc


def create_ai_engine_app(
    pipeline: CardProcessingPipeline | None = None,
    orchestrator: CardExtractionOrchestrator | None = None,
) -> FastAPI:
    """Create the AI Engine FastAPI service."""
    active_pipeline = pipeline or CardProcessingPipeline()
    active_orchestrator = orchestrator or CardExtractionOrchestrator()

    app = FastAPI(
        title="SmartConnect AI Engine",
        version="0.2.0",
        description="Provider-independent OCR, extraction, validation, and confidence service.",
    )
    app.state.pipeline = active_pipeline
    app.state.orchestrator = active_orchestrator

    @app.get("/health", response_model=AIEngineHealth, tags=["Health"])
    def health() -> AIEngineHealth:
        return AIEngineHealth(
            status="healthy",
            service="smartconnect-ai-engine",
            version="0.2.0",
            timestamp=datetime.now(UTC),
            providers=active_orchestrator.describe_providers(),
            paid_integrations_active=active_orchestrator.settings.has_real_llm_config,
        )

    @app.post(
        "/api/v1/extract",
        response_model=FullExtractionResponse,
        tags=["Extraction"],
    )
    def extract_card(payload: ExtractCardRequest) -> FullExtractionResponse:
        front_bytes = _decode_b64(payload.front_image_base64)
        back_bytes = _decode_b64(payload.back_image_base64)

        if front_bytes is None and not payload.front_ocr_lines:
            raise HTTPException(
                status_code=422,
                detail="Provide front_image_base64 or front_ocr_lines.",
            )

        front_input = (
            ImageInput(
                image_id=f"{payload.scan_id}-front",
                content_type=payload.front_content_type,
                payload_bytes=front_bytes,
            )
            if front_bytes is not None
            else None
        )
        back_input = (
            ImageInput(
                image_id=f"{payload.scan_id}-back",
                content_type=payload.back_content_type or "image/jpeg",
                payload_bytes=back_bytes,
            )
            if back_bytes is not None
            else None
        )

        return active_orchestrator.process_card(
            front_image=front_input,
            back_image=back_input,
            front_client_ocr_lines=payload.front_ocr_lines,
            back_client_ocr_lines=payload.back_ocr_lines,
            client_ocr_provider_name=payload.client_ocr_provider,
        )

    return app


app = create_ai_engine_app()
