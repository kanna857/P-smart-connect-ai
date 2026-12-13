"""Phase 4.1 unit, privacy-masking, and migration-safety tests (isolated mocks + static SQL assertions)."""

from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.errors import BadRequestError, ConflictError, ForbiddenError
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.business_profile import BusinessProfileCreateRequest
from app.services.connection_policy import (
    assert_connection_hard_delete_forbidden,
    validate_connection_create,
    validate_connection_update,
)
from app.services.profile_service import ProfileService
from app.utils.vcf import generate_business_card_vcf
from main import create_app


REPO_ROOT = Path(__file__).resolve().parents[2]
USER_ID_A = "11111111-1111-1111-1111-111111111111"
PROFILE_ID_B = "22222222-2222-2222-2222-222222222222"


def _configured_app_with_mocks():
    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
            supabase_service_role_key="real-looking-service-role-key-for-unit-tests",
        )
    )
    anon_client = MagicMock()
    user_client = MagicMock()
    service_client = MagicMock()

    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.return_value = user_client
    provider.get_service_client.return_value = service_client

    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=USER_ID_A,
            email="viewer@example.com",
            user_metadata={"full_name": "Viewer User"},
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    app.state.supabase_provider = provider
    app.state.auth_service._provider = provider
    app.state.profile_service._provider = provider
    app.state.admin_service._provider = provider
    return app, anon_client, user_client, service_client


def test_discover_endpoints_require_authentication() -> None:
    app, _, _, _ = _configured_app_with_mocks()
    with TestClient(app) as client:
        assert client.get("/api/v1/discover").status_code == 401
        assert client.get(f"/api/v1/discover/profiles/{PROFILE_ID_B}").status_code == 401


def test_discoverable_requires_public_visibility_and_slug() -> None:
    app, _, user_client, _ = _configured_app_with_mocks()
    provider = app.state.supabase_provider
    service = ProfileService(provider)
    user = AuthenticatedUser(
        id=USER_ID_A,
        email="owner@example.com",
        access_token="token-a",
        email_verified=True,
    )

    # connections_only + is_discoverable=True is invalid in schema validation
    try:
        BusinessProfileCreateRequest(
            profile_label="Primary",
            display_name="Owner Name",
            public_slug="owner-name",
            visibility_scope="connections_only",
            is_discoverable=True,
        )
        raise AssertionError("Expected ValidationError for discoverable connections_only profile")
    except ValueError as exc:
        assert "public" in str(exc).lower()

    # is_discoverable=True without public_slug is rejected
    try:
        BusinessProfileCreateRequest(
            profile_label="Primary",
            display_name="Owner Name",
            visibility_scope="public",
            is_discoverable=True,
        )
        raise AssertionError("Expected ValidationError when public_slug missing")
    except ValueError as exc:
        assert "public_slug" in str(exc).lower()

    # Valid connections_only profile sets is_public=False and preserves backward compatibility
    payload = BusinessProfileCreateRequest(
        profile_label="Networking Card",
        display_name="Owner Name",
        visibility_scope="connections_only",
    )
    assert payload.is_public is False

    inserted_row = {
        "id": PROFILE_ID_B,
        "user_id": USER_ID_A,
        "profile_label": "Networking Card",
        "display_name": "Owner Name",
        "headline": None,
        "job_title": None,
        "company_name": None,
        "department": None,
        "office_location": None,
        "industry": None,
        "skills": [],
        "experience_summary": None,
        "work_email": None,
        "work_phone": None,
        "website_url": None,
        "linkedin_url": None,
        "bio": None,
        "is_default": False,
        "public_slug": None,
        "is_public": False,
        "visibility_scope": "connections_only",
        "is_discoverable": False,
        "card_theme": "navy",
        "accent_color": "#2563EB",
        "layout_style": "modern",
        "font_style": "modern_sans",
        "brand_tagline": None,
        "logo_url": None,
        "show_email": False,
        "show_phone": False,
        "show_website": True,
        "show_linkedin": True,
        "show_bio": True,
        "show_company": True,
        "show_location": True,
        "show_skills": True,
        "show_experience": True,
        "allow_vcf_download": True,
        "created_at": "2026-12-13T10:00:00Z",
        "updated_at": "2026-12-13T10:00:00Z",
    }
    user_client.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
        data=[inserted_row]
    )
    created = service.create_business_profile(user, payload)
    assert created.visibility_scope == "connections_only"
    assert created.is_public is False


def test_discover_search_pagination_and_private_field_stripping() -> None:
    app, _, user_client, _ = _configured_app_with_mocks()

    rpc_mock = user_client.rpc.return_value
    rpc_mock.execute.return_value = SimpleNamespace(
        data=[
            {
                "profile_id": PROFILE_ID_B,
                "public_slug": "priya-sharma",
                "display_name": "Priya Sharma",
                "headline": "Staff ML Engineer",
                "job_title": "Staff Engineer",
                "company_name": "VectorLabs",
                "industry": "Artificial Intelligence",
                "office_location": "Bengaluru",
                "skills": ["Python", "OCR"],
                "bio": "Building document vision systems.",
                "avatar_url": "https://cdn.example.com/a.png",
                "card_theme": "navy",
                "accent_color": "#2563EB",
                "total_count": 3,
                # Inject unexpected sensitive columns to prove backend whitelist strips them:
                "user_id": "99999999-9999-9999-9999-999999999999",
                "work_email": "private-leaked@vectorlabs.com",
                "work_phone": "+919999999999",
            }
        ]
    )

    with TestClient(app) as client:
        res = client.get(
            "/api/v1/discover",
            params={"q": "Vector", "skill": "OCR", "limit": 1, "offset": 0},
            headers={"Authorization": "Bearer valid-token"},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 0
    assert body["has_more"] is True
    assert len(body["items"]) == 1
    card = body["items"][0]
    assert card["display_name"] == "Priya Sharma"
    assert "user_id" not in card
    assert "work_email" not in card
    assert "work_phone" not in card

    user_client.rpc.assert_called_with(
        "search_discoverable_professionals",
        {
            "p_query": "Vector",
            "p_skill": "OCR",
            "p_industry": None,
            "p_location": None,
            "p_limit": 1,
            "p_offset": 0,
        },
    )


def test_discover_profile_detail_respects_blocked_or_private_404() -> None:
    app, _, user_client, _ = _configured_app_with_mocks()

    # Empty RPC result (private, non-connected connections_only, or blocked user)
    user_client.rpc.return_value.execute.return_value = SimpleNamespace(data=[])
    with TestClient(app) as client:
        res = client.get(
            f"/api/v1/discover/profiles/{PROFILE_ID_B}",
            headers={"Authorization": "Bearer valid-token"},
        )
    assert res.status_code == 404

    # Visible profile detail returns approved masked profile
    user_client.rpc.return_value.execute.return_value = SimpleNamespace(
        data=[
            {
                "id": PROFILE_ID_B,
                "public_slug": "priya-sharma",
                "display_name": "Priya Sharma",
                "headline": "Staff ML Engineer",
                "job_title": "Staff Engineer",
                "company_name": "VectorLabs",
                "department": "Vision",
                "office_location": None,  # Masked by show_location=False
                "industry": "Artificial Intelligence",
                "skills": ["Python", "OCR"],
                "experience_summary": "10+ years in CV",
                "work_email": None,  # Masked by show_email=False
                "work_phone": None,  # Masked by show_phone=False
                "website_url": "https://vectorlabs.example",
                "linkedin_url": "https://linkedin.com/in/priya",
                "bio": "Building document vision systems.",
                "avatar_url": None,
                "card_theme": "navy",
                "accent_color": "#2563EB",
                "layout_style": "modern",
                "font_style": "modern_sans",
                "brand_tagline": None,
                "logo_url": None,
                "allow_vcf_download": True,
                "updated_at": "2026-12-13T10:00:00Z",
            }
        ]
    )
    with TestClient(app) as client:
        ok_res = client.get(
            f"/api/v1/discover/profiles/{PROFILE_ID_B}",
            headers={"Authorization": "Bearer valid-token"},
        )
    assert ok_res.status_code == 200
    detail = ok_res.json()
    assert detail["work_email"] is None
    assert detail["office_location"] is None
    assert detail["skills"] == ["Python", "OCR"]


def test_vcf_export_masks_location_when_show_location_false() -> None:
    masked_vcf = generate_business_card_vcf(
        {
            "display_name": "Priya Sharma",
            "company_name": "VectorLabs",
            "office_location": "Secret Home Street 42",
            "work_email": "priya@vectorlabs.example",
            "show_company": True,
            "show_location": False,
            "show_email": False,
        },
        respect_privacy=True,
    )
    assert "Secret Home Street 42" not in masked_vcf
    assert "priya@vectorlabs.example" not in masked_vcf
    assert "ORG:VectorLabs" in masked_vcf


def test_migration_009_static_security_invariants() -> None:
    mig = REPO_ROOT / "database" / "migrations" / "009_phase4_networking_foundation.sql"
    ready = REPO_ROOT / "database" / "ready" / "009_phase4_networking_foundation.sql"
    assert mig.exists()
    assert ready.exists()
    sql = ready.read_text(encoding="utf-8")
    assert mig.read_text(encoding="utf-8") == sql

    # All new tables have FORCE ROW LEVEL SECURITY
    for tbl in (
        "user_blocks",
        "connections",
        "user_reports",
        "notifications",
        "connection_audit_logs",
    ):
        assert f"ALTER TABLE public.{tbl} ENABLE ROW LEVEL SECURITY;" in sql
        assert f"ALTER TABLE public.{tbl} FORCE ROW LEVEL SECURITY;" in sql

    # Refinement 1: active pair uniqueness only for pending/accepted
    assert "idx_connections_active_pair" in sql
    assert "WHERE status IN ('pending', 'accepted')" in sql

    # Refinement 2: blocking lives ONLY in user_blocks, never as a connection status
    conn_status_match = re.search(
        r"CHECK\s*\(\s*status\s+IN\s*\(([^)]+)\)", sql, flags=re.IGNORECASE
    )
    assert conn_status_match is not None
    assert "blocked" not in conn_status_match.group(1).lower()

    # Refinement 4: no authenticated INSERT on notifications or connection_audit_logs
    assert "REVOKE ALL ON TABLE public.notifications FROM PUBLIC;" in sql
    assert "REVOKE ALL ON TABLE public.notifications FROM anon;" in sql
    assert "GRANT SELECT, UPDATE (is_read), DELETE ON TABLE public.notifications TO authenticated;" in sql
    assert "REVOKE ALL ON TABLE public.connection_audit_logs FROM PUBLIC;" in sql
    assert "REVOKE ALL ON TABLE public.connection_audit_logs FROM anon;" in sql
    assert "GRANT SELECT ON TABLE public.connection_audit_logs TO authenticated;" in sql

    # Fix 1: No direct DELETE privilege or DELETE policy on public.connections
    assert "GRANT SELECT, INSERT, UPDATE ON TABLE public.connections TO authenticated;" in sql
    assert "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.connections TO authenticated;" not in sql
    assert 'CREATE POLICY "connections_delete_participant"' not in sql
    assert 'DROP POLICY IF EXISTS "connections_delete_participant" ON public.connections;' in sql

    # Fix 2: Profile-sharing authorization in RLS policies and triggers (zero auth.uid() IS NULL bypass)
    assert "AND recipient_shared_profile_id IS NULL" in sql
    assert "recipient_shared_profile_id must be NULL when creating a connection request." in sql
    assert "Only the authenticated requester can modify shared_profile_id." in sql
    assert "Only the authenticated recipient can modify recipient_shared_profile_id." in sql
    assert "Only the authenticated requester can modify the connection note." in sql

    # Fix 3 & Audit point 7: auth.uid() IS NULL cannot bypass enforce_connection_state_transition()
    enf_match = re.search(
        r"CREATE OR REPLACE FUNCTION public\.enforce_connection_state_transition\(\).*?\$\$;",
        sql,
        flags=re.DOTALL,
    )
    assert enf_match is not None
    enf_sql = enf_match.group(0)
    assert "v_actor IS NOT NULL" not in enf_sql
    assert "IF v_actor IS NULL OR v_actor <> NEW.requester_id THEN" in enf_sql
    assert "IF v_actor IS NULL OR v_actor <> OLD.requester_id THEN" in enf_sql
    assert "IF v_actor IS NULL OR v_actor <> OLD.recipient_id THEN" in enf_sql
    assert "IF v_actor IS NULL OR v_actor NOT IN (OLD.requester_id, OLD.recipient_id) THEN" in enf_sql
    assert "IF v_blocker_id IS NOT NULL AND (v_actor IS NULL OR v_actor = v_blocker_id) THEN" in enf_sql

    # Fix 3: Blocking audit (INSERT + DELETE) and non-destructive history-preserving block cleanup
    assert "'connection_terminated_by_block'" in sql
    assert "AFTER INSERT OR DELETE ON public.user_blocks" in sql
    assert "DELETE FROM public.connections" not in sql
    assert "SET status = 'cancelled'" in sql
    assert "trg_prevent_connection_audit_mutation" in sql
    assert "BEFORE UPDATE OR DELETE ON public.connection_audit_logs" in sql

    # SECURITY DEFINER functions (plus sync trigger) pin search_path
    sec_defs = sql.count("SECURITY DEFINER")
    pinned = len(re.findall(r"SET search_path = public(?:,\s*pg_catalog)?\b", sql))
    assert sec_defs >= 9
    assert pinned >= sec_defs


def test_connection_security_policy_guards_service_role_operations() -> None:
    req = USER_ID_A
    rec = "33333333-3333-3333-3333-333333333333"
    outsider = "44444444-4444-4444-4444-444444444444"
    req_profile = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    rec_profile = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"

    # 1. Requester cannot select recipient's business profile or set recipient_shared_profile_id on insert
    with pytest.raises(ForbiddenError):
        validate_connection_create(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            shared_profile_id=rec_profile,
            shared_profile_owner_id=rec,  # Owned by recipient, not requester
        )

    with pytest.raises(ForbiddenError):
        validate_connection_create(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            recipient_shared_profile_id=rec_profile,
        )

    # Valid insert with requester-owned profile passes
    validate_connection_create(
        actor_id=req,
        requester_id=req,
        recipient_id=rec,
        shared_profile_id=req_profile,
        shared_profile_owner_id=req,
    )

    # 2. Recipient cannot modify requester's selected profile or note; requester cannot modify recipient's profile
    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=rec,
            requester_id=req,
            recipient_id=rec,
            current_status="pending",
            current_shared_profile_id=req_profile,
            next_shared_profile_id=rec_profile,
            shared_profile_owner_id=rec,
        )

    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=rec,
            requester_id=req,
            recipient_id=rec,
            current_status="pending",
            current_note="Met at summit",
            next_note="Tampered note",
        )

    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            current_status="accepted",
            current_recipient_shared_profile_id=rec_profile,
            next_recipient_shared_profile_id=req_profile,
            recipient_shared_profile_owner_id=req,
        )

    # 3. Neither participant can hard-delete a connection
    with pytest.raises(ForbiddenError):
        assert_connection_hard_delete_forbidden()

    # 4. Lifecycle transitions restricted strictly by participant role & valid states
    # Requester cannot accept/reject own pending request
    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            current_status="pending",
            next_status="accepted",
        )

    # Recipient cannot cancel a pending request (must reject)
    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=rec,
            requester_id=req,
            recipient_id=rec,
            current_status="pending",
            next_status="cancelled",
        )

    # Recipient CAN accept and attach recipient_owned profile
    validate_connection_update(
        actor_id=rec,
        requester_id=req,
        recipient_id=rec,
        current_status="pending",
        next_status="accepted",
        current_recipient_shared_profile_id=None,
        next_recipient_shared_profile_id=rec_profile,
        recipient_shared_profile_owner_id=rec,
    )

    # Requester CAN cancel a pending request
    validate_connection_update(
        actor_id=req,
        requester_id=req,
        recipient_id=rec,
        current_status="pending",
        next_status="cancelled",
    )

    # Either participant can transition accepted -> cancelled; outsider cannot
    validate_connection_update(
        actor_id=rec,
        requester_id=req,
        recipient_id=rec,
        current_status="accepted",
        next_status="cancelled",
    )
    with pytest.raises(ForbiddenError):
        validate_connection_update(
            actor_id=outsider,
            requester_id=req,
            recipient_id=rec,
            current_status="accepted",
            next_status="cancelled",
        )

    # Closed states are immutable; accepted cannot transition backward to rejected
    with pytest.raises(ConflictError):
        validate_connection_update(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            current_status="rejected",
            next_status="pending",
        )
    with pytest.raises(BadRequestError):
        validate_connection_update(
            actor_id=rec,
            requester_id=req,
            recipient_id=rec,
            current_status="accepted",
            next_status="rejected",
        )

    # 5. Blocked pairs are refused at authorization layer
    with pytest.raises(ForbiddenError):
        validate_connection_create(
            actor_id=req,
            requester_id=req,
            recipient_id=rec,
            is_blocked=True,
        )


def test_two_user_endpoint_token_identity_isolation_and_no_service_role() -> None:
    """Actual backend endpoint test with two separate Bearer users and forged body checks."""
    user_a = "11111111-1111-1111-1111-111111111111"
    user_b = "33333333-3333-3333-3333-333333333333"
    card_a_public = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"

    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
            supabase_service_role_key="real-looking-service-role-key-for-unit-tests",
        )
    )
    anon_client = MagicMock()
    client_a = MagicMock()
    client_b = MagicMock()
    service_client = MagicMock()

    def _get_user(token: str):
        if token == "token-a":
            return SimpleNamespace(
                user=SimpleNamespace(
                    id=user_a,
                    email="usera@example.com",
                    user_metadata={"full_name": "User A"},
                    email_confirmed_at="2026-12-13T09:00:00Z",
                )
            )
        if token == "token-b":
            return SimpleNamespace(
                user=SimpleNamespace(
                    id=user_b,
                    email="userb@example.com",
                    user_metadata={"full_name": "User B"},
                    email_confirmed_at="2026-12-13T09:00:00Z",
                )
            )
        raise RuntimeError("Invalid token")

    anon_client.auth.get_user.side_effect = _get_user
    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.side_effect = lambda tok: client_a if tok == "token-a" else client_b
    provider.get_service_client.return_value = service_client

    app.state.supabase_provider = provider
    app.state.auth_service._provider = provider
    app.state.profile_service._provider = provider
    app.state.admin_service._provider = provider

    # User A creates a card (attempting to forge user_id=user_b in JSON body -> ignored)
    created_row = {
        "id": card_a_public,
        "user_id": user_a,
        "profile_label": "Primary",
        "display_name": "Alice Public",
        "headline": "Principal Architect",
        "job_title": "Architect",
        "company_name": "Acme",
        "department": None,
        "office_location": None,
        "industry": "Software",
        "skills": ["Python"],
        "experience_summary": None,
        "work_email": "alice@acme.example",
        "work_phone": None,
        "website_url": None,
        "linkedin_url": None,
        "bio": None,
        "is_default": False,
        "public_slug": "alice-public",
        "is_public": True,
        "visibility_scope": "public",
        "is_discoverable": True,
        "card_theme": "navy",
        "accent_color": "#2563EB",
        "layout_style": "modern",
        "font_style": "modern_sans",
        "brand_tagline": None,
        "logo_url": None,
        "show_email": False,
        "show_phone": False,
        "show_website": True,
        "show_linkedin": True,
        "show_bio": True,
        "show_company": True,
        "show_location": False,
        "show_skills": True,
        "show_experience": True,
        "allow_vcf_download": True,
        "created_at": "2026-12-13T10:00:00Z",
        "updated_at": "2026-12-13T10:00:00Z",
    }
    client_a.table.return_value.insert.return_value.execute.return_value = SimpleNamespace(
        data=[created_row]
    )
    # Cross-user lookup as User B finds nothing (RLS / .eq("user_id", user_b))
    (
        client_b.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value
    ) = SimpleNamespace(data=[])
    # User B discovery sees User A's discoverable card without private email/location
    client_b.rpc.return_value.execute.return_value = SimpleNamespace(
        data=[
            {
                "profile_id": card_a_public,
                "public_slug": "alice-public",
                "display_name": "Alice Public",
                "headline": "Principal Architect",
                "job_title": "Architect",
                "company_name": "Acme",
                "industry": "Software",
                "office_location": None,
                "skills": ["Python"],
                "bio": None,
                "avatar_url": None,
                "card_theme": "navy",
                "accent_color": "#2563EB",
                "total_count": 1,
            }
        ]
    )
    # Neither User A nor User B holds admin role
    (
        service_client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value
    ) = SimpleNamespace(data=[{"id": user_b, "role": "user", "account_status": "active"}])

    with TestClient(app) as client:
        res_create = client.post(
            "/api/v1/business-profiles",
            headers={"Authorization": "Bearer token-a"},
            json={
                "user_id": user_b,  # Spoofed user_id in body must NEVER be honored
                "display_name": "Alice Public",
                "public_slug": "alice-public",
                "visibility_scope": "public",
                "is_discoverable": True,
                "show_email": False,
                "show_location": False,
            },
        )
        assert res_create.status_code == 201
        inserted_payload = client_a.table.return_value.insert.call_args.args[0]
        assert inserted_payload["user_id"] == user_a
        assert res_create.json()["user_id"] == user_a

        # Discovery & profile endpoints never call service_role
        provider.get_service_client.assert_not_called()

        # User B cannot update or delete User A's profile
        res_cross_patch = client.patch(
            f"/api/v1/business-profiles/{card_a_public}",
            headers={"Authorization": "Bearer token-b"},
            json={"display_name": "Hijacked"},
        )
        assert res_cross_patch.status_code == 404

        res_cross_delete = client.delete(
            f"/api/v1/business-profiles/{card_a_public}",
            headers={"Authorization": "Bearer token-b"},
        )
        assert res_cross_delete.status_code == 404

        # User B can search User A via authenticated Discover endpoint
        res_discover = client.get(
            "/api/v1/discover",
            params={"q": "Alice"},
            headers={"Authorization": "Bearer token-b"},
        )
        assert res_discover.status_code == 200
        assert res_discover.json()["items"][0]["office_location"] is None
        provider.get_service_client.assert_not_called()

        # Non-admin users are blocked from all service_role admin endpoints
        assert (
            client.get(
                "/api/v1/admin/overview",
                headers={"Authorization": "Bearer token-b"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/admin/users",
                headers={"Authorization": "Bearer token-a"},
            ).status_code
            == 403
        )


_LIVE_SETTINGS = get_settings()
_HAS_LIVE_SUPABASE = (
    _LIVE_SETTINGS.has_supabase_config and _LIVE_SETTINGS.has_supabase_service_role
)


@pytest.mark.skipif(
    not _HAS_LIVE_SUPABASE,
    reason="Live Supabase integration tests require SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY.",
)
def test_live_supabase_two_user_phase4_1_isolation_and_service_role_rbac() -> None:
    """Two-user live FastAPI + Supabase integration test (pre-009 safe, ephemeral test accounts)."""
    run_id = uuid4().hex[:10]
    email_a = f"sc.p41.a.{run_id}@gmail.com"
    email_b = f"sc.p41.b.{run_id}@gmail.com"
    password = f"ScP41!{run_id}99"

    provider = SupabaseClientProvider(_LIVE_SETTINGS)
    service = provider.get_service_client()
    created_user_ids: list[str] = []

    try:
        user_a_id = str(
            service.auth.admin.create_user(
                {
                    "email": email_a,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": f"P41 User A {run_id}"},
                }
            ).user.id
        )
        created_user_ids.append(user_a_id)

        user_b_id = str(
            service.auth.admin.create_user(
                {
                    "email": email_b,
                    "password": password,
                    "email_confirm": True,
                    "user_metadata": {"full_name": f"P41 User B {run_id}"},
                }
            ).user.id
        )
        created_user_ids.append(user_b_id)

        live_app = create_app(
            custom_settings=Settings(
                app_env="test",
                supabase_url=_LIVE_SETTINGS.supabase_url,
                supabase_anon_key=_LIVE_SETTINGS.supabase_anon_key.get_secret_value(),
                supabase_service_role_key=_LIVE_SETTINGS.supabase_service_role_key.get_secret_value(),
            )
        )

        with TestClient(live_app) as client:
            token_a = client.post(
                "/api/v1/auth/login",
                json={"email": email_a, "password": password},
            ).json()["session"]["access_token"]
            token_b = client.post(
                "/api/v1/auth/login",
                json={"email": email_b, "password": password},
            ).json()["session"]["access_token"]
            headers_a = {"Authorization": f"Bearer {token_a}"}
            headers_b = {"Authorization": f"Bearer {token_b}"}

            # Forged user_id in profile creation body cannot override verified JWT user_id
            slug = f"p41-{run_id}"
            bp_create = client.post(
                "/api/v1/business-profiles",
                headers=headers_a,
                json={
                    "user_id": user_b_id,
                    "display_name": "User A Card",
                    "company_name": "Northstar Systems",
                    "work_email": "hidden-email@northstar.example",
                    "public_slug": slug,
                    "is_public": True,
                    "show_email": False,
                    "show_company": True,
                    "allow_vcf_download": True,
                },
            )
            assert bp_create.status_code == 201, bp_create.text
            card_id = bp_create.json()["id"]
            assert bp_create.json()["user_id"] == user_a_id

            # Cross-user mutation / deletion blocked by RLS + ownership query
            assert (
                client.patch(
                    f"/api/v1/business-profiles/{card_id}",
                    headers=headers_b,
                    json={"display_name": "Tampered By B"},
                ).status_code
                == 404
            )
            assert (
                client.delete(
                    f"/api/v1/business-profiles/{card_id}",
                    headers=headers_b,
                ).status_code
                == 404
            )

            # Public profile masking verified from live Supabase RPC
            pub = client.get(f"/api/v1/public/profiles/{slug}")
            assert pub.status_code == 200
            assert pub.json()["work_email"] is None
            assert pub.json()["company_name"] == "Northstar Systems"

            # Standard authenticated users cannot reach any service_role admin endpoint
            assert client.get("/api/v1/admin/overview", headers=headers_a).status_code == 403
            assert client.get("/api/v1/admin/users", headers=headers_b).status_code == 403
    finally:
        for uid in created_user_ids:
            try:
                service.auth.admin.delete_user(uid)
            except Exception:
                pass


