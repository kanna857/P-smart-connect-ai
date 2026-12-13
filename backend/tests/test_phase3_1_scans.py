"""Phase 3.1 isolated unit tests for card scan upload, validation, and storage."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.core.config import Settings
from main import create_app

_VALID_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01"
_VALID_PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


def _configured_app():
    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
        )
    )
    anon_client = MagicMock()
    user_client = MagicMock()

    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.return_value = user_client

    app.state.supabase_provider = provider
    app.state.scan_service._provider = provider
    return app, anon_client, user_client


def test_scans_require_auth() -> None:
    app, _, _ = _configured_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/scans").status_code == 401
        assert (
            client.post(
                "/api/v1/scans/upload",
                files={"front_image": ("front.jpg", _VALID_JPEG, "image/jpeg")},
            ).status_code
            == 401
        )


def test_upload_front_and_optional_back_card_images() -> None:
    app, anon_client, user_client = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=user_id,
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    now = datetime.now(UTC).isoformat()

    def _insert_side_effect(payload):
        chain = MagicMock()
        if "storage_path" in payload:
            row = {
                **payload,
                "created_at": now,
                "updated_at": now,
            }
            chain.execute.return_value = SimpleNamespace(data=[row])
        else:
            chain.execute.return_value = SimpleNamespace(data=[payload])
        return chain

    user_client.table.return_value.insert.side_effect = _insert_side_effect

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/scans/upload",
            headers={"Authorization": "Bearer valid-token"},
            files={
                "front_image": ("front.png", _VALID_PNG, "image/png"),
                "back_image": ("back.jpg", _VALID_JPEG, "image/jpeg"),
            },
            data={
                "capture_source": "mixed",
                "front_width_px": "1600",
                "front_height_px": "1000",
                "back_width_px": "1600",
                "back_height_px": "1000",
            },
        )

    assert res.status_code == 201
    body = res.json()
    assert body["user_id"] == user_id
    assert body["storage_bucket"] == "scanned-cards"
    assert body["storage_path"].startswith(f"{user_id}/")
    assert body["storage_path"].endswith("/front.png")
    assert body["back_storage_path"].startswith(f"{user_id}/")
    assert body["back_storage_path"].endswith("/back.jpg")
    assert body["capture_source"] == "mixed"
    assert body["processing_status"] == "pending"

    user_client.storage.from_.assert_called_with("scanned-cards")
    assert user_client.storage.from_.return_value.upload.call_count == 2


def test_upload_rejects_invalid_type_spoofed_signature_and_oversize() -> None:
    app, anon_client, _ = _configured_app()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    with TestClient(app) as client:
        bad_mime = client.post(
            "/api/v1/scans/upload",
            headers={"Authorization": "Bearer valid-token"},
            files={"front_image": ("card.webp", b"RIFF....WEBP", "image/webp")},
        )
        assert bad_mime.status_code == 400
        assert bad_mime.json()["error"]["code"] == "INVALID_IMAGE_TYPE"

        spoofed = client.post(
            "/api/v1/scans/upload",
            headers={"Authorization": "Bearer valid-token"},
            files={"front_image": ("fake.jpg", b"not-a-real-jpeg", "image/jpeg")},
        )
        assert spoofed.status_code == 400
        assert spoofed.json()["error"]["code"] == "INVALID_IMAGE_SIGNATURE"

        oversize = client.post(
            "/api/v1/scans/upload",
            headers={"Authorization": "Bearer valid-token"},
            files={
                "front_image": (
                    "huge.jpg",
                    _VALID_JPEG + (b"\x00" * (10 * 1024 * 1024)),
                    "image/jpeg",
                )
            },
        )
        assert oversize.status_code == 400
        assert oversize.json()["error"]["code"] == "INVALID_IMAGE_SIZE"


def test_upload_cleans_up_storage_if_db_insert_fails() -> None:
    app, anon_client, user_client = _configured_app()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )
    user_client.table.return_value.insert.return_value.execute.side_effect = RuntimeError(
        "Database insert failed"
    )

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.post(
            "/api/v1/scans/upload",
            headers={"Authorization": "Bearer valid-token"},
            files={"front_image": ("front.jpg", _VALID_JPEG, "image/jpeg")},
        )

    assert res.status_code == 500
    assert res.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
    user_client.storage.from_.return_value.remove.assert_called_once()


def test_get_scan_rejects_malformed_uuid() -> None:
    app, anon_client, _ = _configured_app()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    with TestClient(app) as client:
        res = client.get(
            "/api/v1/scans/not-a-uuid",
            headers={"Authorization": "Bearer valid-token"},
        )
    assert res.status_code == 422
