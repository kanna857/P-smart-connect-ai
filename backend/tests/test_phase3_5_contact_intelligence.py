"""Phase 3.5 unit & integration-ready tests for smart duplicate detection, AI enrichment,
advanced search, categories/tags, sorting, and RLS-enforced interaction history.
"""

from datetime import UTC, datetime, timedelta
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from main import create_app


class _Phase35FakeTable:
    """In-memory PostgREST query builder supporting Phase 3.5 queries & RLS."""

    def __init__(self, store: dict[str, list[dict]], table_name: str) -> None:
        self._store = store
        self._table = table_name
        self._op = "select"
        self._payload: dict | None = None
        self._filters: list[tuple[str, object]] = []
        self._limit: int | None = None
        self._range: tuple[int, int] | None = None
        self._order_col: str | None = None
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

    def order(self, col: str, desc: bool = False):
        self._order_col = col
        self._desc = desc
        return self

    def limit(self, count: int):
        self._limit = count
        return self

    def range(self, start: int, end: int):
        self._range = (start, end)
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

        if self._order_col:
            matched.sort(
                key=lambda r: str(r.get(self._order_col) or "").lower(),
                reverse=self._desc,
            )

        if self._range is not None:
            start, end = self._range
            matched = matched[start : end + 1]
        elif self._limit is not None:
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
        "contact_interactions": [],
    }
    anon_client = MagicMock()
    user_client = MagicMock()
    user_client.table.side_effect = lambda name: _Phase35FakeTable(store, name)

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
            email=f"{user_id[:6]}@example.com",
            email_confirmed_at="2026-12-13T10:00:00Z",
        )
    )


def test_smart_duplicate_detection_company_suffix_swapped_name_and_merge() -> None:
    app, anon_client, _store = _configured_app()
    owner = "11111111-1111-1111-1111-111111111111"
    other = "99999999-9999-9999-9999-999999999999"
    _auth_user(anon_client, owner)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer owner-tok"}
        create_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Elena Vance",
                "job_title": "Principal Systems Architect",
                "company_name": "Orbital Cloud Inc.",
                "category": "Developers",
                "emails": ["elena@orbitalcloud.io", "evance@backup.org"],
                "phones": ["+1 415 555 0188", "+1 650 555 0122"],
                "tags": ["cloud", "architecture"],
            },
        )
        assert create_res.status_code == 201
        cid = create_res.json()["id"]

        # Match via swapped name + company suffix variation + second normalized phone/email
        dup_res = client.post(
            "/api/v1/contacts/check-duplicates",
            headers=headers,
            json={
                "full_name": "Vance Elena",
                "company_name": "Orbital Cloud LLC",
                "emails": ["EVANCE@BACKUP.ORG"],
                "phones": ["(650) 555-0122"],
            },
        )
        assert dup_res.status_code == 200
        body = dup_res.json()
        assert body["has_duplicates"] is True
        match = body["matches"][0]
        assert set(match["match_reasons"]) == {"email", "phone", "name_company"}
        assert any("Matched email:" in d for d in match["match_details"])
        assert any("Matched normalized phone:" in d for d in match["match_details"])

        # Cross-user check sees zero duplicates from another owner's vault
        _auth_user(anon_client, other)
        other_dup = client.post(
            "/api/v1/contacts/check-duplicates",
            headers={"Authorization": "Bearer other-tok"},
            json={"emails": ["elena@orbitalcloud.io"], "phones": ["4155550188"]},
        )
        assert other_dup.status_code == 200
        assert other_dup.json()["has_duplicates"] is False

        # Merge new category & third email cleanly while preserving untouched fields
        _auth_user(anon_client, owner)
        merge_res = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={
                "full_name": "Ignored Overwrite",
                "category": "Clients",
                "emails": ["elena.personal@gmail.com"],
                "duplicate_action": "merge_existing",
                "target_contact_id": cid,
                "merge_fields": ["emails", "category"],
            },
        )
        assert merge_res.status_code == 201
        merged = merge_res.json()
        assert merged["full_name"] == "Elena Vance"
        assert merged["category"] == "Clients"
        assert len(merged["emails"]) == 3


def test_ai_contact_enrichment_separates_facts_from_suggestions_no_hallucination() -> None:
    app, anon_client, _store = _configured_app()
    owner = "11111111-1111-1111-1111-111111111111"
    other = "99999999-9999-9999-9999-999999999999"
    _auth_user(anon_client, owner)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer owner-tok"}
        enrich_res = client.post(
            "/api/v1/contacts/enrich",
            headers=headers,
            json={
                "full_name": "ROHAN MEHTA",
                "job_title": "Managing Partner / Venture Capital,",
                "company_name": "APEX VENTURES,",
                "emails": ["ROHAN@APEXVC.COM"],
                "phones": ["+ 91 98201 11223"],
                "websites": ["apexvc.com", "linkedin.com/in/rohanmehta", "x.com/rohanvc"],
            },
        )
        assert enrich_res.status_code == 200
        data = enrich_res.json()
        assert data["requires_user_confirmation"] is True
        assert len(data["facts"]) >= 5
        assert all(s["requires_confirmation"] is True for s in data["suggestions"])

        by_field = {s["field"]: s for s in data["suggestions"]}
        assert by_field["full_name"]["suggested_value"] == "Rohan Mehta"
        assert by_field["emails"]["suggested_value"] == ["rohan@apexvc.com"]
        assert by_field["phones"]["suggested_value"] == ["+91 98201 11223"]
        assert by_field["linkedin_url"]["suggested_value"] == "https://linkedin.com/in/rohanmehta"
        assert by_field["social_links"]["suggested_value"] == ["https://x.com/rohanvc"]
        assert by_field["websites"]["suggested_value"] == ["https://apexvc.com"]
        assert data["suggested_category"] == "Investors"
        # Address was missing in input -> must NEVER be fabricated!
        assert "address" not in by_field

        # Saved contact owned by owner cannot be enriched by another user
        saved = client.post(
            "/api/v1/contacts",
            headers=headers,
            json={"full_name": "Private Contact", "duplicate_action": "create_new"},
        ).json()
        _auth_user(anon_client, other)
        denied = client.post(
            "/api/v1/contacts/enrich",
            headers={"Authorization": "Bearer other-tok"},
            json={"contact_id": saved["id"]},
        )
        assert denied.status_code == 404


def test_advanced_search_categories_multi_tags_sorting_and_facets() -> None:
    app, anon_client, store = _configured_app()
    owner = "11111111-1111-1111-1111-111111111111"
    _auth_user(anon_client, owner)

    with TestClient(app) as client:
        headers = {"Authorization": "Bearer owner-tok"}
        contacts_to_seed = [
            {
                "full_name": "Zara Ali",
                "job_title": "Seed Investor",
                "company_name": "Horizon Capital",
                "category": "Investors",
                "emails": ["zara@horizon.vc"],
                "phones": ["+1 415 555 0101"],
                "tags": ["fintech", "series-a"],
                "is_favorite": True,
                "duplicate_action": "create_new",
            },
            {
                "full_name": "Arjun Rao",
                "job_title": "Staff Backend Engineer",
                "company_name": "CloudGrid",
                "category": "Developers",
                "emails": ["arjun@cloudgrid.dev"],
                "phones": ["+91 98800 55443"],
                "tags": ["fintech", "cloud", "rust"],
                "is_favorite": False,
                "duplicate_action": "create_new",
            },
            {
                "full_name": "Maya Chen",
                "job_title": "VP Procurement",
                "company_name": "FabSupply Co",
                "category": "Suppliers",
                "emails": ["maya@fabsupply.com"],
                "phones": ["+1 212 555 0190"],
                "tags": ["hardware"],
                "is_favorite": False,
                "duplicate_action": "create_new",
            },
        ]
        for idx, payload in enumerate(contacts_to_seed):
            r = client.post("/api/v1/contacts", headers=headers, json=payload)
            assert r.status_code == 201
            # Spread timestamps deterministically
            store["saved_contacts"][idx]["created_at"] = (
                datetime.now(UTC) - timedelta(minutes=10 - idx)
            ).isoformat()

        # Search by designation, phone digits, email, and multi-term company+name
        assert len(client.get("/api/v1/contacts?search=Procurement", headers=headers).json()) == 1
        assert len(client.get("/api/v1/contacts?search=9880055443", headers=headers).json()) == 1
        assert len(client.get("/api/v1/contacts?search=arjun cloudgrid", headers=headers).json()) == 1

        # Category filter + favorites filter
        dev_res = client.get("/api/v1/contacts?category=Developers", headers=headers).json()
        assert [c["full_name"] for c in dev_res] == ["Arjun Rao"]

        fav_res = client.get("/api/v1/contacts?favorites_only=true", headers=headers).json()
        assert [c["full_name"] for c in fav_res] == ["Zara Ali"]

        # Multi-tag filtering requires all selected tags
        multi_tag_res = client.get("/api/v1/contacts?tags=fintech&tags=rust", headers=headers).json()
        assert [c["full_name"] for c in multi_tag_res] == ["Arjun Rao"]

        # Sorting: alphabetical ascending vs descending vs recently added
        alpha_asc = client.get("/api/v1/contacts?sort_by=alphabetical_asc", headers=headers).json()
        assert [c["full_name"] for c in alpha_asc] == ["Arjun Rao", "Maya Chen", "Zara Ali"]

        alpha_desc = client.get("/api/v1/contacts?sort_by=alphabetical_desc", headers=headers).json()
        assert [c["full_name"] for c in alpha_desc] == ["Zara Ali", "Maya Chen", "Arjun Rao"]

        recent = client.get("/api/v1/contacts?sort_by=recent", headers=headers).json()
        assert [c["full_name"] for c in recent] == ["Maya Chen", "Arjun Rao", "Zara Ali"]

        # Pagination
        paged = client.get("/api/v1/contacts?sort_by=alphabetical_asc&limit=1&offset=1", headers=headers).json()
        assert [c["full_name"] for c in paged] == ["Maya Chen"]

        # Facets counts
        facets = client.get("/api/v1/contacts/facets", headers=headers).json()
        assert facets["total_contacts"] == 3
        cat_map = {item["name"]: item["count"] for item in facets["predefined_categories"]}
        assert cat_map["Investors"] == 1
        assert cat_map["Developers"] == 1
        assert cat_map["Clients"] == 0
        tag_map = {item["name"]: item["count"] for item in facets["custom_tags"]}
        assert tag_map["fintech"] == 2


def test_interaction_history_crud_and_rls_isolation(caplog) -> None:
    app, anon_client, _store = _configured_app()
    user_a = "11111111-1111-1111-1111-111111111111"
    user_b = "99999999-9999-9999-9999-999999999999"
    _auth_user(anon_client, user_a)

    caplog.set_level(logging.DEBUG)
    with TestClient(app) as client:
        headers_a = {"Authorization": "Bearer token-a"}
        headers_b = {"Authorization": "Bearer token-b"}

        # Unauthenticated calls fail cleanly
        fake_id = "33333333-3333-3333-3333-333333333333"
        assert client.get(f"/api/v1/contacts/{fake_id}/interactions").status_code == 401

        contact = client.post(
            "/api/v1/contacts",
            headers=headers_a,
            json={"full_name": "Nadia Patel", "category": "Clients", "duplicate_action": "create_new"},
        ).json()
        cid = contact["id"]

        # Create interaction
        created = client.post(
            f"/api/v1/contacts/{cid}/interactions",
            headers=headers_a,
            json={
                "interaction_type": "coffee",
                "interaction_date": "2026-12-10T10:30:00Z",
                "location": "Blue Bottle Coffee, SF",
                "notes": "Discussed Q1 enterprise rollout contract",
            },
        )
        assert created.status_code == 201
        iid = created.json()["id"]
        assert created.json()["interaction_type"] == "coffee"
        assert created.json()["location"] == "Blue Bottle Coffee, SF"

        # Cross-user access denied (RLS returns 404)
        _auth_user(anon_client, user_b)
        assert client.get(f"/api/v1/contacts/{cid}/interactions", headers=headers_b).status_code == 404
        assert (
            client.post(
                f"/api/v1/contacts/{cid}/interactions",
                headers=headers_b,
                json={"interaction_type": "call", "notes": "hijack"},
            ).status_code
            == 404
        )
        assert (
            client.patch(
                f"/api/v1/contacts/{cid}/interactions/{iid}",
                headers=headers_b,
                json={"notes": "tampered"},
            ).status_code
            == 404
        )
        assert client.delete(f"/api/v1/contacts/{cid}/interactions/{iid}", headers=headers_b).status_code == 404

        # Owner lists, edits, and deletes entry
        _auth_user(anon_client, user_a)
        listed = client.get(f"/api/v1/contacts/{cid}/interactions", headers=headers_a)
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        edited = client.patch(
            f"/api/v1/contacts/{cid}/interactions/{iid}",
            headers=headers_a,
            json={
                "interaction_type": "follow_up",
                "location": "Zoom Call",
                "notes": "Sent signed proposal",
            },
        )
        assert edited.status_code == 200
        assert edited.json()["interaction_type"] == "follow_up"
        assert edited.json()["location"] == "Zoom Call"
        assert edited.json()["notes"] == "Sent signed proposal"

        deleted = client.delete(f"/api/v1/contacts/{cid}/interactions/{iid}", headers=headers_a)
        assert deleted.status_code == 200
        assert client.get(f"/api/v1/contacts/{cid}/interactions", headers=headers_a).json() == []

    log_blob = "\n".join(r.getMessage() for r in caplog.records)
    assert "Discussed Q1 enterprise rollout" not in log_blob
    assert "Blue Bottle Coffee" not in log_blob
    assert "Sent signed proposal" not in log_blob
