"""Phase 2 isolated unit tests (mocking only the external Supabase SDK boundary)
and skipped live integration test stubs when Supabase credentials are absent.
"""

from datetime import UTC, datetime
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.utils.vcf import generate_business_card_vcf
from main import create_app


def _unconfigured_client() -> TestClient:
    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://your-project-id.supabase.co",
            supabase_anon_key="your-supabase-anon-key-placeholder",
        )
    )
    return TestClient(app)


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

    app.state.supabase_provider = provider
    app.state.auth_service._provider = provider
    app.state.profile_service._provider = provider
    app.state.admin_service._provider = provider
    return app, anon_client, user_client, service_client


# -----------------------------------------------------------------------------
# 1. Honest unconfigured / unauthenticated guards (no fake auth or DB responses)
# -----------------------------------------------------------------------------


def test_register_returns_503_when_supabase_not_configured() -> None:
    with _unconfigured_client() as client:
        res = client.post(
            "/api/v1/auth/register",
            json={
                "email": "user@example.com",
                "password": "Password123!",
                "full_name": "Alex Mercer",
            },
        )
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "SUPABASE_NOT_CONFIGURED"


def test_protected_endpoints_require_bearer_token() -> None:
    app, _, _, _ = _configured_app_with_mocks()
    with TestClient(app) as client:
        assert client.get("/api/v1/auth/me").status_code == 401
        assert client.get("/api/v1/profiles/me").status_code == 401
        assert client.get("/api/v1/business-profiles").status_code == 401
        assert client.get("/api/v1/admin/users").status_code == 401


# -----------------------------------------------------------------------------
# 2. Supabase Auth flows (mocking external SDK network calls)
# -----------------------------------------------------------------------------


def test_register_login_and_error_mapping() -> None:
    app, anon_client, _, _ = _configured_app_with_mocks()

    anon_client.auth.sign_up.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            user_metadata={"full_name": "Alex Mercer"},
            email_confirmed_at=None,
        ),
        session=None,
    )

    with TestClient(app) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "alex@example.com",
                "password": "Password123!",
                "full_name": "Alex Mercer",
            },
        )
        assert reg.status_code == 201
        reg_json = reg.json()
        assert reg_json["requires_email_verification"] is True
        assert reg_json["session"] is None

        anon_client.auth.sign_in_with_password.side_effect = Exception(
            "Email not confirmed"
        )
        unverified = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@example.com", "password": "Password123!"},
        )
        assert unverified.status_code == 403
        assert unverified.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

        anon_client.auth.sign_in_with_password.side_effect = None
        anon_client.auth.sign_in_with_password.return_value = SimpleNamespace(
            user=SimpleNamespace(
                id="11111111-1111-1111-1111-111111111111",
                email="alex@example.com",
                user_metadata={"full_name": "Alex Mercer"},
                email_confirmed_at="2026-12-13T09:00:00Z",
            ),
            session=SimpleNamespace(
                access_token="jwt-access-token",
                refresh_token="jwt-refresh-token",
                token_type="bearer",
                expires_in=3600,
                expires_at=1893456000,
            ),
        )
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "alex@example.com", "password": "Password123!"},
        )
        assert login.status_code == 200
        assert login.json()["session"]["access_token"] == "jwt-access-token"


def test_verification_logout_and_password_recovery_endpoints() -> None:
    app, anon_client, _, _ = _configured_app_with_mocks()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    with TestClient(app) as client:
        resend = client.post(
            "/api/v1/auth/resend-verification",
            json={"email": "alex@example.com"},
        )
        assert resend.status_code == 200

        forgot = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "alex@example.com"},
        )
        assert forgot.status_code == 200

        with patch("app.services.auth_service.httpx.put") as mock_put:
            mock_put.return_value = SimpleNamespace(status_code=200, text="{}")
            reset = client.post(
                "/api/v1/auth/reset-password",
                headers={"Authorization": "Bearer valid-token"},
                json={"new_password": "NewStrongPassword123!"},
            )
            assert reset.status_code == 200
            mock_put.assert_called_once()
            assert mock_put.call_args.kwargs["headers"]["Authorization"] == "Bearer valid-token"

        with patch("app.services.auth_service.httpx.post") as mock_post:
            mock_post.return_value = SimpleNamespace(status_code=204, text="")
            logout = client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": "Bearer valid-token"},
            )
            assert logout.status_code == 200
            mock_post.assert_called_once()
            assert mock_post.call_args.kwargs["headers"]["Authorization"] == "Bearer valid-token"


# -----------------------------------------------------------------------------
# 3. Profiles, Onboarding, Privacy, Public Cards & VCF Export
# -----------------------------------------------------------------------------


def test_personal_profile_onboarding_and_privacy() -> None:
    app, anon_client, user_client, _ = _configured_app_with_mocks()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    now = datetime.now(UTC).isoformat()
    base_row = {
        "id": "22222222-2222-2222-2222-222222222222",
        "user_id": "11111111-1111-1111-1111-111111111111",
        "full_name": "Alex Mercer",
        "avatar_url": None,
        "phone": None,
        "bio": None,
        "locale": "en",
        "timezone": "UTC",
        "device_contacts_consent": False,
        "device_contacts_consent_at": None,
        "onboarding_completed": False,
        "onboarding_step": "welcome",
        "onboarding_completed_at": None,
        "marketing_opt_in": False,
        "analytics_consent": False,
        "profile_visibility_default": "private",
        "created_at": now,
        "updated_at": now,
    }
    updated_row = {
        **base_row,
        "onboarding_completed": True,
        "onboarding_step": "completed",
        "onboarding_completed_at": now,
    }

    select_chain = user_client.table.return_value.select.return_value.eq.return_value.limit.return_value
    select_chain.execute.return_value = SimpleNamespace(data=[base_row])

    update_chain = user_client.table.return_value.update.return_value.eq.return_value
    update_chain.execute.return_value = SimpleNamespace(data=[updated_row])

    with TestClient(app) as client:
        res = client.patch(
            "/api/v1/profiles/me/onboarding",
            headers={"Authorization": "Bearer valid-token"},
            json={"onboarding_step": "completed", "onboarding_completed": True},
        )

    assert res.status_code == 200
    assert res.json()["onboarding_completed"] is True
    assert res.json()["onboarding_step"] == "completed"


def test_business_profile_validation_and_public_vcf_privacy() -> None:
    app, anon_client, user_client, _ = _configured_app_with_mocks()
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id="11111111-1111-1111-1111-111111111111",
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    with TestClient(app) as client:
        # Malformed UUID path parameter returns clean 422 instead of DB 500
        malformed = client.get(
            "/api/v1/business-profiles/not-a-uuid",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert malformed.status_code == 422

        # is_public=True without public_slug must fail validation (422)
        bad = client.post(
            "/api/v1/business-profiles",
            headers={"Authorization": "Bearer valid-token"},
            json={
                "display_name": "Alex Mercer",
                "is_public": True,
            },
        )
        assert bad.status_code == 422

        # Public profile RPC lookup + VCF download
        now = datetime.now(UTC).isoformat()
        anon_client.rpc.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    "id": "33333333-3333-3333-3333-333333333333",
                    "public_slug": "alex-mercer",
                    "display_name": "Alex Mercer",
                    "job_title": "Principal Architect",
                    "company_name": "SmartConnect Labs",
                    "department": "Engineering",
                    "office_location": "San Francisco, CA",
                    "work_email": None,  # Masked by show_email = FALSE in PostgreSQL RPC
                    "work_phone": "+1-555-0100",
                    "website_url": "https://smartconnect.ai",
                    "linkedin_url": None,
                    "bio": "Building intelligent contact tools.",
                    "card_theme": "navy",
                    "accent_color": "#2563EB",
                    "layout_style": "modern",
                    "allow_vcf_download": True,
                    "updated_at": now,
                }
            ]
        )

        pub = client.get("/api/v1/public/profiles/alex-mercer")
        assert pub.status_code == 200
        assert pub.json()["work_email"] is None
        assert "user_id" not in pub.json()

        vcf = client.get("/api/v1/public/profiles/alex-mercer/vcf")
        assert vcf.status_code == 200
        assert vcf.headers["content-type"].startswith("text/vcard")
        assert "BEGIN:VCARD" in vcf.text
        assert "FN:Alex Mercer" in vcf.text
        assert "EMAIL;" not in vcf.text
        assert "TEL;TYPE=WORK,VOICE:+1-555-0100" in vcf.text

        # When owner disables VCF download, public VCF endpoint returns 403
        anon_client.rpc.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    **pub.json(),
                    "allow_vcf_download": False,
                }
            ]
        )
        blocked_vcf = client.get("/api/v1/public/profiles/alex-mercer/vcf")
        assert blocked_vcf.status_code == 403
        assert blocked_vcf.json()["error"]["code"] == "VCF_DOWNLOAD_DISABLED"


def test_vcf_generator_escapes_special_characters_and_privacy() -> None:
    vcf = generate_business_card_vcf(
        {
            "display_name": "Jane Doe",
            "company_name": "Acme, Inc.; Global",
            "job_title": "VP, Product",
            "work_email": "jane@acme.com",
            "work_phone": "+1 555 0199",
            "show_email": False,
            "show_phone": True,
        },
        respect_privacy=True,
    )
    assert "N:Doe;Jane;;;" in vcf
    assert "ORG:Acme\\, Inc.\\; Global" in vcf
    assert "EMAIL" not in vcf
    assert "TEL;TYPE=WORK,VOICE:+1 555 0199" in vcf


def test_avatar_upload_validation_and_storage_folder() -> None:
    app, anon_client, user_client, _ = _configured_app_with_mocks()
    user_id = "11111111-1111-1111-1111-111111111111"
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=user_id,
            email="alex@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    now = datetime.now(UTC).isoformat()
    profile_row = {
        "id": "22222222-2222-2222-2222-222222222222",
        "user_id": user_id,
        "full_name": "Alex Mercer",
        "avatar_url": f"https://example-test-project.supabase.co/storage/v1/object/public/avatars/{user_id}/avatar.png",
        "phone": None,
        "bio": None,
        "locale": "en",
        "timezone": "UTC",
        "device_contacts_consent": False,
        "device_contacts_consent_at": None,
        "onboarding_completed": False,
        "onboarding_step": "welcome",
        "onboarding_completed_at": None,
        "marketing_opt_in": False,
        "analytics_consent": False,
        "profile_visibility_default": "private",
        "created_at": now,
        "updated_at": now,
    }
    user_client.storage.from_.return_value.get_public_url.return_value = profile_row["avatar_url"]
    user_client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
        data=[profile_row]
    )
    user_client.table.return_value.update.return_value.eq.return_value.execute.return_value = SimpleNamespace(
        data=[profile_row]
    )

    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/profiles/me/avatar",
            headers={"Authorization": "Bearer valid-token"},
            files={"file": ("script.txt", b"not-an-image", "text/plain")},
        )
        assert bad.status_code == 400
        assert bad.json()["error"]["code"] == "INVALID_IMAGE_TYPE"

        ok = client.post(
            "/api/v1/profiles/me/avatar",
            headers={"Authorization": "Bearer valid-token"},
            files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        )
        assert ok.status_code == 200
        assert ok.json()["avatar_url"].endswith(f"/{user_id}/avatar.png")
        upload_kwargs = user_client.storage.from_.return_value.upload.call_args.kwargs
        assert upload_kwargs["path"] == f"{user_id}/avatar.png"


def test_admin_rbac_blocks_standard_users_and_allows_admins() -> None:
    app, anon_client, _, service_client = _configured_app_with_mocks()
    admin_id = "11111111-1111-1111-1111-111111111111"
    other_id = "99999999-9999-9999-9999-999999999999"
    anon_client.auth.get_user.return_value = SimpleNamespace(
        user=SimpleNamespace(
            id=admin_id,
            email="user@example.com",
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )

    with TestClient(app) as client:
        # Standard user role='user' must receive 403
        service_client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": admin_id, "role": "user", "account_status": "active"}]
        )
        denied = client.get(
            "/api/v1/admin/users",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "ADMIN_REQUIRED"

        # Active admin succeeds and cannot self-demote
        service_client.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": admin_id, "role": "admin", "account_status": "active"}]
        )
        now = datetime.now(UTC).isoformat()
        service_client.table.return_value.select.return_value.order.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    "id": admin_id,
                    "email": "admin@example.com",
                    "role": "admin",
                    "account_status": "active",
                    "created_at": now,
                    "updated_at": now,
                }
            ]
        )
        service_client.table.return_value.select.return_value.execute.return_value = SimpleNamespace(
            data=[]
        )

        allowed = client.get(
            "/api/v1/admin/users",
            headers={"Authorization": "Bearer valid-token"},
        )
        assert allowed.status_code == 200
        assert allowed.json()[0]["role"] == "admin"

        self_demote = client.patch(
            f"/api/v1/admin/users/{admin_id}",
            headers={"Authorization": "Bearer valid-token"},
            json={"role": "user"},
        )
        assert self_demote.status_code == 400
        assert self_demote.json()["error"]["code"] == "SELF_MODIFICATION_BLOCKED"

        # Updating another user succeeds when target row returned
        service_client.table.return_value.update.return_value.eq.return_value.execute.return_value = SimpleNamespace(
            data=[{"id": other_id}]
        )
        service_client.table.return_value.select.return_value.order.return_value.execute.return_value = SimpleNamespace(
            data=[
                {
                    "id": other_id,
                    "email": "member@example.com",
                    "role": "user",
                    "account_status": "suspended",
                    "created_at": now,
                    "updated_at": now,
                }
            ]
        )
        updated = client.patch(
            f"/api/v1/admin/users/{other_id}",
            headers={"Authorization": "Bearer valid-token"},
            json={"account_status": "suspended"},
        )
        assert updated.status_code == 200
        assert updated.json()["account_status"] == "suspended"


# -----------------------------------------------------------------------------
# 4. Live Supabase Integration Tests (Pending live project credentials)
# -----------------------------------------------------------------------------


@pytest.mark.skipif(
    not (os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY")),
    reason="Live Supabase integration test pending SUPABASE_URL and SUPABASE_ANON_KEY.",
)
def test_live_supabase_public_profile_rpc_connectivity() -> None:
    app = create_app()
    with TestClient(app) as client:
        res = client.get("/api/v1/public/profiles/non-existent-integration-slug")
    assert res.status_code in (404, 200)
