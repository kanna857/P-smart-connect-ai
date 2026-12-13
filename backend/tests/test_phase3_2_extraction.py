"""Phase 3.2 isolated unit tests for OCR orchestration, persistence, retry, edits, and security."""

from datetime import UTC, datetime
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import httpx

from app.core.config import Settings
from main import create_app

_VALID_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01"


class _FakeTable:
    """In-memory PostgREST table query chain double supporting select/insert/update/eq/is_/limit."""

    def __init__(self, store: dict[str, list[dict]], table_name: str) -> None:
        self._store = store
        self._table = table_name
        self._op = "select"
        self._payload: dict | None = None
        self._filters: list[tuple[str, object]] = []
        self._limit: int | None = None

    def select(self, *_args, **_kwargs):
        self._op = "select"
        return self

    def insert(self, payload: dict):
        self._op = "insert"
        self._payload = payload
        return self

    def update(self, payload: dict):
        self._op = "update"
        self._payload = payload
        return self

    def eq(self, col: str, val: object):
        self._filters.append((col, val))
        return self

    def is_(self, col: str, val: object):
        expected = None if val == "null" else val
        self._filters.append((col, expected))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, count: int):
        self._limit = count
        return self

    def execute(self):
        rows = self._store.setdefault(self._table, [])
        now = datetime.now(UTC).isoformat()

        if self._op == "insert":
            assert self._payload is not None
            new_row = {
                "id": self._payload.get("id", f"{self._table}-{len(rows) + 1}"),
                "created_at": now,
                "updated_at": now,
                **self._payload,
            }
            rows.append(new_row)
            return SimpleNamespace(data=[dict(new_row)])

        matched = [
            row
            for row in rows
            if all(row.get(col) == val for col, val in self._filters)
        ]
        if self._limit is not None:
            matched = matched[: self._limit]

        if self._op == "update":
            assert self._payload is not None
            updated: list[dict] = []
            for row in matched:
                row.update(self._payload)
                row["updated_at"] = now
                updated.append(dict(row))
            return SimpleNamespace(data=updated)

        return SimpleNamespace(data=[dict(row) for row in matched])


def _configured_app():
    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
            ai_engine_url="http://ai-engine.test:8001",
        )
    )
    store: dict[str, list[dict]] = {
        "scanned_cards": [],
        "extracted_contacts": [],
        "scan_history": [],
    }
    anon_client = MagicMock()
    user_client = MagicMock()
    user_client.table.side_effect = lambda name: _FakeTable(store, name)

    bucket = MagicMock()
    bucket.download.return_value = _VALID_JPEG
    bucket.create_signed_url.return_value = {
        "signedURL": "https://example-test-project.supabase.co/storage/v1/object/sign/scanned-cards/front.jpg?token=signed"
    }
    user_client.storage.from_.return_value = bucket

    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.return_value = user_client

    app.state.supabase_provider = provider
    app.state.scan_service._provider = provider
    app.state.extraction_service._provider = provider
    return app, anon_client, user_client, store, bucket


def _auth_user(anon_client: MagicMock, user_id: str) -> None:
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=user_id,
            email="tester@example.com",
            email_confirmed_at="2026-12-13T10:00:00Z",
        )
    )


def _sample_ai_response() -> dict:
    return {
        "ocr_provider": "rapidocr-onnx",
        "extraction_provider": "rule-based-v1",
        "sides": [
            {
                "side": "front",
                "preprocessing": {
                    "image_id": "scan-front",
                    "width": 1200,
                    "height": 700,
                    "processed_bytes": len(_VALID_JPEG),
                    "blur_score": 180.5,
                    "is_blurry": False,
                    "was_rotated": False,
                    "quality_score": 0.92,
                },
                "ocr": {
                    "provider": "rapidocr-onnx",
                    "full_text": "Jane Doe\nVP Engineering\nAcme Cloud Inc\njane.doe@acmecloud.io\n+1 415-555-0199",
                    "lines": [
                        "Jane Doe",
                        "VP Engineering",
                        "Acme Cloud Inc",
                        "jane.doe@acmecloud.io",
                        "+1 415-555-0199",
                    ],
                    "blocks": [
                        {
                            "text": "Jane Doe",
                            "confidence": 0.96,
                            "bounding_box": [10.0, 10.0, 220.0, 48.0],
                            "polygon": [[10.0, 10.0], [220.0, 10.0], [220.0, 48.0], [10.0, 48.0]],
                            "line_index": 0,
                            "block_index": 0,
                        }
                    ],
                    "languages_detected": ["en"],
                    "warnings": [],
                },
            }
        ],
        "raw_ocr_text": "Jane Doe\nVP Engineering\nAcme Cloud Inc\njane.doe@acmecloud.io\n+1 415-555-0199",
        "contact": {
            "full_name": "Jane Doe",
            "first_name": "Jane",
            "last_name": "Doe",
            "job_title": "VP Engineering",
            "company": "Acme Cloud Inc",
            "company_tagline": "Cloud native scale",
            "emails": ["jane.doe@acmecloud.io"],
            "phones": ["+14155550199"],
            "websites": ["https://acmecloud.io"],
            "address": "100 Market St, San Francisco, CA",
            "linkedin": "https://www.linkedin.com/in/janedoe",
            "social_links": ["https://x.com/janedoe"],
            "additional_info": [],
            "raw_ocr_text": "Jane Doe\nVP Engineering\nAcme Cloud Inc",
        },
        "conflicts": [],
        "validation": {
            "is_valid": True,
            "issues": [],
            "normalized_phones": ["+14155550199"],
            "normalized_websites": ["https://acmecloud.io"],
        },
        "confidence": {
            "overall_score": 0.91,
            "overall_level": "high",
            "field_scores": {"full_name": 0.93, "emails": 0.95},
            "fields": {
                "full_name": {
                    "score": 0.93,
                    "level": "high",
                    "evidence": ["Jane Doe"],
                    "source_side": "front",
                },
                "emails": {
                    "score": 0.95,
                    "level": "high",
                    "evidence": ["jane.doe@acmecloud.io"],
                    "source_side": "front",
                },
            },
        },
    }


def _seed_scan(store: dict[str, list[dict]], scan_id: str, user_id: str, status: str = "pending") -> None:
    now = datetime.now(UTC).isoformat()
    store["scanned_cards"].append(
        {
            "id": scan_id,
            "user_id": user_id,
            "storage_bucket": "scanned-cards",
            "storage_path": f"{user_id}/{scan_id}/front.jpg",
            "mime_type": "image/jpeg",
            "file_size_bytes": len(_VALID_JPEG),
            "back_storage_path": None,
            "back_mime_type": None,
            "back_file_size_bytes": None,
            "capture_source": "camera",
            "processing_status": status,
            "retry_count": 0,
            "error_message": None,
            "last_processed_at": None,
            "created_at": now,
            "updated_at": now,
        }
    )


def test_extraction_endpoints_require_auth() -> None:
    app, *_ = _configured_app()
    scan_id = "22222222-2222-2222-2222-222222222222"
    with TestClient(app) as client:
        assert client.post(f"/api/v1/scans/{scan_id}/process").status_code == 401
        assert client.post(f"/api/v1/scans/{scan_id}/retry").status_code == 401
        assert client.get(f"/api/v1/scans/{scan_id}/ocr").status_code == 401
        assert client.get(f"/api/v1/scans/{scan_id}/extraction").status_code == 401
        assert client.patch(f"/api/v1/scans/{scan_id}/extraction", json={"full_name": "X"}).status_code == 401
        assert client.get(f"/api/v1/scans/{scan_id}/image/front").status_code == 401


def test_cross_user_scan_access_is_denied() -> None:
    app, anon_client, _, store, _ = _configured_app()
    owner_id = "11111111-1111-1111-1111-111111111111"
    other_id = "99999999-9999-9999-9999-999999999999"
    scan_id = "22222222-2222-2222-2222-222222222222"
    _seed_scan(store, scan_id, owner_id)
    _auth_user(anon_client, other_id)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer other-token"}
        assert client.post(f"/api/v1/scans/{scan_id}/process", headers=headers).status_code == 404
        assert client.get(f"/api/v1/scans/{scan_id}/ocr", headers=headers).status_code == 404
        assert client.get(f"/api/v1/scans/{scan_id}/extraction", headers=headers).status_code == 404
        assert client.get(f"/api/v1/scans/{scan_id}/image/front", headers=headers).status_code == 404


def test_process_scan_persists_extraction_and_omits_pii_from_logs(monkeypatch, caplog) -> None:
    app, anon_client, _, store, bucket = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    scan_id = "22222222-2222-2222-2222-222222222222"
    _seed_scan(store, scan_id, user_id)
    _auth_user(anon_client, user_id)

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = _sample_ai_response()
    post_mock = MagicMock(return_value=mock_response)
    monkeypatch.setattr(httpx, "post", post_mock)

    caplog.set_level(logging.DEBUG)
    with TestClient(app) as client:
        res = client.post(
            f"/api/v1/scans/{scan_id}/process",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["full_name"] == "Jane Doe"
        assert body["company_name"] == "Acme Cloud Inc"
        assert body["emails"] == ["jane.doe@acmecloud.io"]
        assert body["overall_confidence_level"] == "high"
        assert body["ocr_provider"] == "rapidocr-onnx"

        assert store["scanned_cards"][0]["processing_status"] == "completed"
        assert len(store["scan_history"]) == 1
        assert store["scan_history"][0]["event_type"] == "ai_extracted"

        # Cost optimization: second call without force_reprocess returns cached extraction.
        post_mock.reset_mock()
        bucket.download.reset_mock()
        cached_res = client.post(
            f"/api/v1/scans/{scan_id}/process",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert cached_res.status_code == 200
        post_mock.assert_not_called()
        bucket.download.assert_not_called()

        # Verify GET /ocr and GET /extraction work.
        ocr_res = client.get(f"/api/v1/scans/{scan_id}/ocr", headers={"Authorization": "Bearer valid-token"})
        assert ocr_res.status_code == 200
        assert ocr_res.json()["processing_status"] == "completed"
        assert len(ocr_res.json()["ocr_blocks"]) == 1

    log_blob = "\n".join(record.getMessage() for record in caplog.records)
    assert "jane.doe@acmecloud.io" not in log_blob
    assert "+14155550199" not in log_blob
    assert "Jane Doe" not in log_blob


def test_in_progress_scan_returns_409_conflict() -> None:
    app, anon_client, _, store, _ = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    scan_id = "22222222-2222-2222-2222-222222222222"
    _seed_scan(store, scan_id, user_id, status="processing")
    _auth_user(anon_client, user_id)

    with TestClient(app) as client:
        res = client.post(
            f"/api/v1/scans/{scan_id}/process",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert res.status_code == 409


def test_failure_marks_failed_and_retry_recovers(monkeypatch) -> None:
    app, anon_client, _, store, _ = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    scan_id = "22222222-2222-2222-2222-222222222222"
    _seed_scan(store, scan_id, user_id)
    _auth_user(anon_client, user_id)

    def _fail_post(*_args, **_kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "post", _fail_post)

    with TestClient(app) as client:
        fail_res = client.post(
            f"/api/v1/scans/{scan_id}/process",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert fail_res.status_code == 503
        assert store["scanned_cards"][0]["processing_status"] == "failed"
        assert "failed to connect" in (store["scanned_cards"][0]["error_message"] or "").lower()

        # Retry succeeds when AI Engine becomes healthy.
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = _sample_ai_response()
        monkeypatch.setattr(httpx, "post", lambda *_a, **_kw: mock_response)

        retry_res = client.post(
            f"/api/v1/scans/{scan_id}/retry",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert retry_res.status_code == 200
        assert store["scanned_cards"][0]["processing_status"] == "completed"
        assert store["scanned_cards"][0]["retry_count"] == 1


def test_manual_edit_and_signed_image_url(monkeypatch) -> None:
    app, anon_client, _, store, _ = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    scan_id = "22222222-2222-2222-2222-222222222222"
    _seed_scan(store, scan_id, user_id)
    _auth_user(anon_client, user_id)

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = _sample_ai_response()
    monkeypatch.setattr(httpx, "post", lambda *_a, **_kw: mock_response)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer valid-token"}
        assert client.post(f"/api/v1/scans/{scan_id}/process", headers=headers).status_code == 200

        patch_res = client.patch(
            f"/api/v1/scans/{scan_id}/extraction",
            headers=headers,
            json={"full_name": "Jane M. Doe", "review_status": "confirmed"},
        )
        assert patch_res.status_code == 200
        edited = patch_res.json()
        assert edited["full_name"] == "Jane M. Doe"
        assert edited["first_name"] == "Jane"
        assert edited["last_name"] == "M. Doe"
        assert edited["review_status"] == "confirmed"

        front_url = client.get(f"/api/v1/scans/{scan_id}/image/front", headers=headers)
        assert front_url.status_code == 200
        assert "scanned-cards/front.jpg" in front_url.json()["signed_url"]

        back_url = client.get(f"/api/v1/scans/{scan_id}/image/back", headers=headers)
        assert back_url.status_code == 404


def test_upload_deduplication_reuses_identical_image() -> None:
    app, anon_client, _, store, bucket = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    _auth_user(anon_client, user_id)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer valid-token"}
        first = client.post(
            "/api/v1/scans/upload",
            headers=headers,
            files={"front_image": ("front.jpg", _VALID_JPEG, "image/jpeg")},
        )
        assert first.status_code == 201
        first_id = first.json()["id"]

        second = client.post(
            "/api/v1/scans/upload",
            headers=headers,
            files={"front_image": ("front.jpg", _VALID_JPEG, "image/jpeg")},
        )
        assert second.status_code == 201
        assert second.json()["id"] == first_id
        assert bucket.upload.call_count == 1
