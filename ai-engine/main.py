"""FastAPI health and contract entrypoint for SmartConnect AI Engine."""

from datetime import UTC, datetime

from fastapi import FastAPI

from app.contracts import AIEngineHealth
from app.pipeline import CardProcessingPipeline


def create_ai_engine_app(pipeline: CardProcessingPipeline | None = None) -> FastAPI:
    """Create the AI Engine FastAPI service."""
    active_pipeline = pipeline or CardProcessingPipeline()

    app = FastAPI(
        title="SmartConnect AI Engine",
        version="0.1.0",
        description="Provider-independent OCR & AI extraction contracts (Phase 1).",
    )
    app.state.pipeline = active_pipeline

    @app.get("/health", response_model=AIEngineHealth, tags=["Health"])
    def health() -> AIEngineHealth:
        return AIEngineHealth(
            status="healthy",
            service="smartconnect-ai-engine",
            version="0.1.0",
            timestamp=datetime.now(UTC),
            providers=active_pipeline.describe_providers(),
            paid_integrations_active=False,
        )

    return app


app = create_ai_engine_app()
