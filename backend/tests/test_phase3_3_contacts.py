"""Phase 3.3 isolated unit tests for saved contacts, duplicates, merges, RLS & VCF export."""

from datetime import UTC, datetime
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from main import create_app


class _FakeTable:
    """In-memory PostgREST query builder double for saved_contacts & scan tables."""

    def __init__(self, store: dict[str, list[dict]], table_name: str) -> None:
        self._store = store
        self._table = table_name
        self._op = "select"
        self._payload: dict | None = None
        self._filters: list[tuple[str, object]] = []
        self._limit: int | None = None
        self._desc = False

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

    def delete(self):
        self._op = "delete"
        return self

    def eq(self, col: str, val: object):
        self._filters.append((col, val))
        return self

    def order(self, _col: str, desc: bool = False):
        self._desc = desc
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
                "id": str(uuid4()),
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
        if self._desc:
            matched = list(reversed(matched))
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

        if self._op == "delete":
            ids_to_remove = {id(r) for r in matched}
            self._store[self._table] = [r for r in rows if id(r) not in ids_to_remove]
            return SimpleNamespace(data=[dict(r) for r in matched])

        return SimpleNamespace(data=[dict(row) for row in matched])


def _configured_app():
    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
        )
    )
    store: dict[str, list[dict]] = {
        "scanned_cards": [],
        "extracted_contacts": [],
        "saved_contacts": [],
        "scan_history": [],
    }
    anon_client = MagicMock()
    user_client = MagicMock()
    user_client.table.side_effect = lambda name: _FakeTable(store, name)

    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.return_value = user_client

    app.state.supabase_provider = provider
    app.state.contact_service._provider = provider
    app.state.scan_service._provider = provider
    return app, anon_client, store


def _auth_user(anon_client: MagicMock, user_id: str) -> None:
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=user_id,
            email="owner@example.com",
            email_confirmed_at="2026-12-13T10:00:00Z",
        )
    )


def test_contacts_endpoints_require_auth() -> None:
    app, _, _ = _configured_app()
    cid = "33333333-3333-3333-3333-333333333333"
    with TestClient(app) as client:
        assert client.get("/api/v1/contacts").status_code == 401
        assert client.post("/api/v1/contacts", json={"full_name": "A"}).status_code == 401
        assert client.post("/api/v1/contacts/check-duplicates", json={"full_name": "A"}).status_code == 401
        assert client.get(f"/api/v1/contacts/{cid}").status_code == 401
        assert client.patch(f"/api/v1/contacts/{cid}", json={"notes": "x"}).status_code == 401
        assert client.delete(f"/api/v1/contacts/{cid}").status_code == 401
        assert client.get(f"/api/v1/contacts/{cid}/vcf").status_code == 401


def test_confirmation_required_for_low_confidence_fields_and_audit_trail() -> None:
    app, anon_client, store = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    scan_id = "22222222-2222-2222-2222-222222222222"
    ext_id = "44444444-4444-4444-4444-444444444444"
    _auth_user(anon_client, user_id)

    store["scanned_cards"].append(
        {
            "id": scan_id,
            "user_id": user_id,
            "storage_path": f"{user_id}/{scan_id}/front.jpg",
            "back_storage_path": f"{user_id}/{scan_id}/back.jpg",
        }
    )
    store["extracted_contacts"].append(
        {
            "id": ext_id,
            "user_id": user_id,
            "scanned_card_id": scan_id,
            "review_status": "unreviewed",
            "field_confidence": {
                "full_name": {"level": "high", "needs_confirmation": False},
                "emails": {"level": "low", "needs_confirmation": True},
                "job_title": {"level": "medium", "needs_confirmation": True},
            },
        }
    )

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer valid"}
        # Attempt save WITHOUT confirming uncertain email & job_title -> rejected
        res_unconfirmed = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "extracted_contact_id": ext_id,
                "scanned_card_id": scan_id,
                "full_name": "Aarav Sharma",
                "job_title": "Principal AI Architect",
                "emails": ["aarav@smartconnect.ai"],
                "confirmed_uncertain_fields": [],
            },
        )
        assert res_unconfirmed.status_code == 400
        err = res_unconfirmed.json()["error"]
        assert err["code"] == "CONFIRMATION_REQUIRED"
        assert set(err["details"]["unconfirmed_fields"]) == {"emails", "job_title"}

        # Confirm emails & remove uncertain job_title (cleared to null) -> succeeds!
        res_ok = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "extracted_contact_id": ext_id,
                "scanned_card_id": scan_id,
                "full_name": "Aarav Sharma",
                "job_title": None,
                "company_name": "SmartConnect Labs",
                "emails": ["aarav@smartconnect.ai"],
                "phones": ["+91 98765 43210"],
                "notes": "Met at AI Summit",
                "tags": ["conference", "vip"],
                "confirmed_uncertain_fields": ["emails"],
            },
        )
        assert res_ok.status_code == 201
        saved = res_ok.json()
        assert saved["scanned_card_id"] == scan_id
        assert saved["has_front_image"] is True
        assert saved["has_back_image"] is True
        assert store["extracted_contacts"][0]["review_status"] == "confirmed"
        assert store["scan_history"][0]["event_type"] == "confirmed"


def test_duplicate_detection_update_merge_and_create_new() -> None:
    app, anon_client, store = _configured_app()
    user_id = "11111111-1111-1111-1111-111111111111"
    _auth_user(anon_client, user_id)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer valid"}
        first_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Priya Nair",
                "job_title": "Product Lead",
                "company_name": "Veloce Cloud",
                "emails": ["priya@velocecloud.io"],
                "phones": ["+1 415 555 0199"],
                "tags": ["cloud"],
                "notes": "Front card note",
                "source": "card_scan",
            },
        )
        assert first_res.status_code == 201
        existing_id = first_res.json()["id"]

        # Duplicate check matches normalized phone (without country code), email & name+company
        dup_check = client.post(
            "/api/v1/contacts/check-duplicates",
            headers=headers,
            json={
                "full_name": "priya  nair",
                "company_name": "veloce cloud",
                "emails": ["PRIYA@velocecloud.io"],
                "phones": ["(415) 555-0199"],
            },
        )
        assert dup_check.status_code == 200
        dup_body = dup_check.json()
        assert dup_body["has_duplicates"] is True
        assert set(dup_body["matches"][0]["match_reasons"]) == {"email", "phone", "name_company"}

        # Default action="check" blocks silent overwrite with 409 Conflict
        conflict_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Priya Nair",
                "emails": ["priya@velocecloud.io"],
            },
        )
        assert conflict_res.status_code == 409
        assert conflict_res.json()["error"]["code"] == "DUPLICATE_CONTACT_FOUND"

        # Merge selected fields (adds second email + second phone + note without erasing title)
        merge_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Priya Nair",
                "job_title": "Ignored Title Change",
                "emails": ["priya@velocecloud.io", "priya.nair@personal.org"],
                "phones": ["+1 650 555 0100"],
                "notes": "Follow up Monday",
                "tags": ["partner"],
                "duplicate_action": "merge_existing",
                "target_contact_id": existing_id,
                "merge_fields": ["emails", "phones", "notes", "tags"],
            },
        )
        assert merge_res.status_code == 201
        merged = merge_res.json()
        assert merged["id"] == existing_id
        assert merged["job_title"] == "Product Lead"  # Unselected field kept
        assert merged["emails"] == ["priya@velocecloud.io", "priya.nair@personal.org"]
        assert merged["phones"] == ["+1 415 555 0199", "+1 650 555 0100"]
        assert "Front card note" in merged["notes"] and "Follow up Monday" in merged["notes"]
        assert set(merged["tags"]) == {"cloud", "partner"}

        # Explicit "create_new" creates a separate copy
        copy_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Priya Nair",
                "emails": ["priya@velocecloud.io"],
                "duplicate_action": "create_new",
            },
        )
        assert copy_res.status_code == 201
        assert copy_res.json()["id"] != existing_id
        assert len(store["saved_contacts"]) == 2


def test_rls_isolation_search_edit_delete_and_vcf_privacy(caplog) -> None:
    app, anon_client, _ = _configured_app()
    user_a = "11111111-1111-1111-1111-111111111111"
    user_b = "99999999-9999-9999-9999-999999999999"
    _auth_user(anon_client, user_a)

    caplog.set_level(logging.DEBUG)
    with TestClient(app) as client:
        headers_a = {"Authorization": "Bearer token-a"}
        created = client.post(
            "/api/v1/contacts",
            headers=headers_a,
            json={
                "full_name": "田中 太郎",
                "job_title": "Director; R&D",
                "company_name": "Kuroda, Inc.",
                "emails": ["tanaka@kuroda.jp", "support@kuroda.jp"],
                "phones": ["+81 3-5550-1920", "+81 90-1111-2222"],
                "address": "1-1 Marunouchi, Tokyo",
                "websites": ["https://kuroda.jp"],
                "notes": "Private confidential negotiation note",
                "tags": ["japan", "robotics"],
                "share_notes_in_vcf": False,
            },
        )
        assert created.status_code == 201
        cid = created.json()["id"]

        # Search by Unicode name, email, phone digits, and tag
        assert len(client.get("/api/v1/contacts?search=kuroda", headers=headers_a).json()) == 1
        assert len(client.get("/api/v1/contacts?search=55501920", headers=headers_a).json()) == 1
        assert len(client.get("/api/v1/contacts?tag=robotics", headers=headers_a).json()) == 1

        # Cross-user access denied (RLS enforcement returns 404)
        _auth_user(anon_client, user_b)
        headers_b = {"Authorization": "Bearer token-b"}
        assert client.get("/api/v1/contacts", headers=headers_b).json() == []
        assert client.get(f"/api/v1/contacts/{cid}", headers=headers_b).status_code == 404
        assert client.patch(f"/api/v1/contacts/{cid}", headers=headers_b, json={"notes": "hack"}).status_code == 404
        assert client.delete(f"/api/v1/contacts/{cid}", headers=headers_b).status_code == 404
        assert client.get(f"/api/v1/contacts/{cid}/vcf", headers=headers_b).status_code == 404

        # Switch back to owner A and verify VCF escaping + explicit privacy filtering
        _auth_user(anon_client, user_a)
        vcf_default = client.get(f"/api/v1/contacts/{cid}/vcf", headers=headers_a)
        assert vcf_default.status_code == 200
        body = vcf_default.text
        assert "FN;CHARSET=UTF-8:田中 太郎" in body
        assert "TITLE;CHARSET=UTF-8:Director\\; R&D" in body
        assert "ORG;CHARSET=UTF-8:Kuroda\\, Inc." in body
        assert "TEL;TYPE=WORK,VOICE:+81 3-5550-1920" in body
        assert "TEL;TYPE=CELL,VOICE:+81 90-1111-2222" in body
        assert "EMAIL;TYPE=INTERNET,WORK:tanaka@kuroda.jp" in body
        assert "EMAIL;TYPE=INTERNET:support@kuroda.jp" in body
        assert "Private confidential negotiation note" not in body  # Default notes private!

        # Override privacy flags explicitly
        vcf_masked = client.get(
            f"/api/v1/contacts/{cid}/vcf?share_email=false&share_phone=false&share_company=false&share_address=false&share_notes=true",
            headers=headers_a,
        )
        assert vcf_masked.status_code == 200
        masked = vcf_masked.text
        assert "EMAIL;" not in masked
        assert "TEL;" not in masked
        assert "ORG;" not in masked
        assert "ADR;" not in masked
        assert "Private confidential negotiation note" in masked

        # Edit and delete
        patch_res = client.patch(
            f"/api/v1/contacts/{cid}",
            headers=headers_a,
            json={"is_favorite": True, "notes": "Updated note"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["is_favorite"] is True

        del_res = client.delete(f"/api/v1/contacts/{cid}", headers=headers_a)
        assert del_res.status_code == 200
        assert client.get(f"/api/v1/contacts/{cid}", headers=headers_a).status_code == 404

    log_blob = "\n".join(r.getMessage() for r in caplog.records)
    assert "tanaka@kuroda.jp" not in log_blob
    assert "+81 3-5550-1920" not in log_blob
    assert "Private confidential" not in log_blob
