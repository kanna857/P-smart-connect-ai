"""Phase 1 tests for health, status, config, docs, CORS, and error handling."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from main import create_app


def _build_test_client() -> TestClient:
    settings = Settings(
        app_env="test",
        database_url="postgresql://postgres:your-db-password@db.your-project-id.supabase.co:5432/postgres",
        supabase_url="https://your-project-id.supabase.co",
        supabase_service_role_key="super-secret-service-role-key-do-not-leak",
        supabase_anon_key="anon-key-value",
    )
    app = create_app(custom_settings=settings)
    return TestClient(app)


def test_health_endpoint_returns_live_status() -> None:
    with _build_test_client() as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "smartconnect-backend"
    assert data["checks"]["api"]["status"] == "ok"
    assert data["checks"]["database"]["configured"] is False
    assert data["checks"]["database"]["status"] == "not_configured"
    assert "X-Request-ID" in response.headers


def test_status_endpoint_returns_phase_one_capabilities() -> None:
    with _build_test_client() as client:
        response = client.get("/api/v1/status")

    assert response.status_code == 200
    data = response.json()
    assert data["ready"] is True
    assert data["phase"] == "phase-2-auth-profiles"
    assert data["capabilities"]["health_check"] is True
    assert data["capabilities"]["authentication"] is False
    assert data["capabilities"]["profiles_and_vcf"] is True
    assert data["capabilities"]["card_scanning"] is False


def test_config_endpoint_excludes_secrets() -> None:
    with _build_test_client() as client:
        response = client.get("/api/v1/config")

    assert response.status_code == 200
    raw_text = response.text
    assert "super-secret-service-role-key-do-not-leak" not in raw_text
    assert "your-db-password" not in raw_text
    assert "anon-key-value" not in raw_text

    data = response.json()
    assert data["app_name"] == "SmartConnect AI API"
    assert data["integrations"]["database_configured"] is False
    assert data["integrations"]["supabase_configured"] is False


def test_placeholder_supabase_keys_not_treated_as_configured() -> None:
    settings = Settings(
        supabase_url="https://demo-project.supabase.co",
        supabase_anon_key="your-supabase-anon-key-placeholder",
        supabase_service_role_key="your-supabase-service-role-key-placeholder",
    )
    assert settings.has_supabase_config is False
    assert settings.has_supabase_service_role is False


def test_swagger_and_openapi_available() -> None:
    with _build_test_client() as client:
        docs_response = client.get("/docs")
        openapi_response = client.get("/api/v1/openapi.json")

    assert docs_response.status_code == 200
    assert openapi_response.status_code == 200
    assert "/api/v1/health" in openapi_response.json()["paths"]


def test_centralized_404_error_format() -> None:
    with _build_test_client() as client:
        response = client.get("/api/v1/non-existent-route")

    assert response.status_code == 404
    data = response.json()
    assert data["error"]["code"] == "HTTP_404"
    assert "request_id" in data


def test_cors_allows_configured_origin() -> None:
    with _build_test_client() as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
