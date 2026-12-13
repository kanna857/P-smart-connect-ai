"""Phase 3.4 live Supabase end-to-end integration tests with isolated synthetic users.

Security rules:
- Never print secrets, access tokens, or passwords.
- Never disable RLS.
- Create isolated synthetic test users and remove all test users & storage objects in cleanup.
"""

import json
import os
from pathlib import Path
import socket
import subprocess
import time
from uuid import uuid4

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.config import Settings, get_settings
from app.database.supabase_client import SupabaseClientProvider
from main import create_app

_LIVE_SETTINGS = get_settings()
_HAS_LIVE_SUPABASE = (
    _LIVE_SETTINGS.has_supabase_config and _LIVE_SETTINGS.has_supabase_service_role
)

# Minimal valid 1x1 RGB PNG (for avatar & spoof-free image upload checks)
_VALID_1X1_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _render_card_png_with_ai_venv() -> bytes:
    """Render a crisp synthetic business card PNG using ai-engine's Pillow without mutating workspace."""
    repo_root = Path(__file__).resolve().parents[2]
    ai_python = repo_root / "ai-engine" / ".venv" / "Scripts" / "python.exe"
    if not ai_python.exists():
        return _VALID_1X1_PNG
    script = (
        "import base64, io; from PIL import Image, ImageDraw; "
        "img = Image.new('RGB', (960, 540), 'white'); d = ImageDraw.Draw(img); "
        "lines = ['Elena Vance', 'Principal Systems Architect', 'Orbital Cloud Inc', "
        "'+1 415-555-0188', 'elena@orbitalcloud.io', 'https://orbitalcloud.io']; "
        "[d.text((48, 45 + i*65), t, fill='black') for i, t in enumerate(lines)]; "
        "b = io.BytesIO(); img.save(b, format='PNG'); print(base64.b64encode(b.getvalue()).decode())"
    )
    res = subprocess.run(
        [str(ai_python), "-c", script],
        capture_output=True,
        text=True,
        check=True,
    )
    import base64

    return base64.b64decode(res.stdout.strip())


@pytest.mark.skipif(
    not _HAS_LIVE_SUPABASE,
    reason="Live Supabase integration tests require SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY.",
)
def test_live_supabase_end_to_end_auth_rls_storage_ocr_and_contacts() -> None:
    run_id = uuid4().hex[:10]
    email_a = f"sc.phase34.a.{run_id}@gmail.com"
    email_b = f"sc.phase34.b.{run_id}@gmail.com"
    password = f"ScP@ss!{run_id}99"

    provider = SupabaseClientProvider(_LIVE_SETTINGS)
    service = provider.get_service_client()

    created_user_ids: list[str] = []
    avatar_paths: list[str] = []
    scan_paths: list[str] = []
    ai_proc: subprocess.Popen[str] | None = None

    try:
        # 1. Provision two isolated verified test accounts via admin API (fires on_auth_user_created trigger)
        user_a_res = service.auth.admin.create_user(
            {
                "email": email_a,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": f"Phase34 User A {run_id}"},
            }
        )
        user_a_id = str(user_a_res.user.id)
        created_user_ids.append(user_a_id)

        user_b_res = service.auth.admin.create_user(
            {
                "email": email_b,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": f"Phase34 User B {run_id}"},
            }
        )
        user_b_id = str(user_b_res.user.id)
        created_user_ids.append(user_b_id)

        # Start live AI Engine server if ai-engine venv is present
        repo_root = Path(__file__).resolve().parents[2]
        ai_dir = repo_root / "ai-engine"
        ai_python = ai_dir / ".venv" / "Scripts" / "python.exe"
        ai_port = _free_port()
        ai_url = f"http://127.0.0.1:{ai_port}"
        if ai_python.exists():
            ai_proc = subprocess.Popen(
                [
                    str(ai_python),
                    "-m",
                    "uvicorn",
                    "main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(ai_port),
                ],
                cwd=str(ai_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            deadline = time.monotonic() + 20.0
            healthy = False
            while time.monotonic() < deadline:
                try:
                    if httpx.get(f"{ai_url}/health", timeout=1.0).status_code == 200:
                        healthy = True
                        break
                except Exception:
                    time.sleep(0.3)
            assert healthy, "Live AI Engine subprocess failed to become healthy."

        live_app_settings = Settings(
            app_env="test",
            supabase_url=_LIVE_SETTINGS.supabase_url,
            supabase_anon_key=_LIVE_SETTINGS.supabase_anon_key.get_secret_value(),
            supabase_service_role_key=_LIVE_SETTINGS.supabase_service_role_key.get_secret_value(),
            ai_engine_url=ai_url,
        )
        app = create_app(custom_settings=live_app_settings)

        with TestClient(app) as client:
            # Verify public config & health never leak secrets
            cfg = client.get("/api/v1/config")
            assert cfg.status_code == 200
            assert cfg.json()["integrations"]["supabase_configured"] is True
            assert _LIVE_SETTINGS.supabase_service_role_key.get_secret_value() not in cfg.text
            assert _LIVE_SETTINGS.supabase_anon_key.get_secret_value() not in cfg.text

            # 2. Authenticate User A & User B via /api/v1/auth/login
            login_a = client.post(
                "/api/v1/auth/login",
                json={"email": email_a, "password": password},
            )
            assert login_a.status_code == 200, login_a.text
            token_a = login_a.json()["session"]["access_token"]
            refresh_a = login_a.json()["session"]["refresh_token"]
            headers_a = {"Authorization": f"Bearer {token_a}"}

            login_b = client.post(
                "/api/v1/auth/login",
                json={"email": email_b, "password": password},
            )
            assert login_b.status_code == 200, login_b.text
            token_b = login_b.json()["session"]["access_token"]
            headers_b = {"Authorization": f"Bearer {token_b}"}

            # Refresh token flow
            refreshed = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": refresh_a},
            )
            assert refreshed.status_code == 200
            token_a = refreshed.json()["session"]["access_token"]
            headers_a = {"Authorization": f"Bearer {token_a}"}

            # Unauthenticated & invalid tokens rejected
            assert client.get("/api/v1/profiles/me").status_code == 401
            assert (
                client.get(
                    "/api/v1/profiles/me",
                    headers={"Authorization": "Bearer invalid.jwt.token"},
                ).status_code
                == 401
            )

            # 3. Verify on_auth_user_created created profile & user identity propagates
            me_a = client.get("/api/v1/profiles/me", headers=headers_a)
            assert me_a.status_code == 200
            assert me_a.json()["user_id"] == user_a_id

            # 4. Upload avatar (public bucket, user-scoped folder, anonymous listing disabled)
            avatar_res = client.post(
                "/api/v1/profiles/me/avatar",
                headers=headers_a,
                files={"file": ("avatar.png", _VALID_1X1_PNG, "image/png")},
            )
            assert avatar_res.status_code == 200, avatar_res.text
            avatar_url = avatar_res.json()["avatar_url"]
            assert avatar_url and user_a_id in avatar_url
            avatar_rel_path = avatar_url.split("/avatars/")[-1].split("?")[0]
            avatar_paths.append(avatar_rel_path)

            # Direct public avatar URL resolves HTTP 200
            assert httpx.get(avatar_url, timeout=10.0).status_code == 200
            # Anonymous bucket listing returns empty due to removed avatars_public_read SELECT policy
            anon_list = provider.get_anon_client().storage.from_("avatars").list(user_a_id)
            assert anon_list == []

            # 5. Public business profile & field-level privacy masking
            slug = f"p34-{run_id}"
            bp_res = client.post(
                "/api/v1/business-profiles",
                headers=headers_a,
                json={
                    "display_name": "Elena Vance",
                    "job_title": "Systems Architect",
                    "company_name": "Orbital Cloud",
                    "work_email": "private-hidden@example.com",
                    "work_phone": "+1 415 555 0188",
                    "public_slug": slug,
                    "is_public": True,
                    "show_email": False,
                    "show_phone": True,
                    "show_company": True,
                    "allow_vcf_download": True,
                },
            )
            assert bp_res.status_code == 201, bp_res.text
            bp_id = bp_res.json()["id"]

            pub = client.get(f"/api/v1/public/profiles/{slug}")
            assert pub.status_code == 200
            assert pub.json()["work_email"] is None
            assert pub.json()["work_phone"] == "+1 415 555 0188"
            assert "user_id" not in pub.json()

            pub_vcf = client.get(f"/api/v1/public/profiles/{slug}/vcf")
            assert pub_vcf.status_code == 200
            assert "private-hidden@example.com" not in pub_vcf.text
            assert "+1 415 555 0188" in pub_vcf.text

            # Cross-user business profile mutation blocked by RLS
            assert (
                client.patch(
                    f"/api/v1/business-profiles/{bp_id}",
                    headers=headers_b,
                    json={"display_name": "Hijacked"},
                ).status_code
                == 404
            )

            # 6. Private scanned-card upload, deduplication, signed URL, and cross-user isolation
            card_png = _render_card_png_with_ai_venv()
            up_res = client.post(
                "/api/v1/scans/upload",
                headers=headers_a,
                files={
                    "front_image": ("front.png", card_png, "image/png"),
                    "back_image": ("back.png", _VALID_1X1_PNG, "image/png"),
                },
                data={"capture_source": "gallery"},
            )
            assert up_res.status_code == 201, up_res.text
            scan_data = up_res.json()
            scan_id = scan_data["id"]
            scan_paths.append(scan_data["storage_path"])
            if scan_data.get("back_storage_path"):
                scan_paths.append(scan_data["back_storage_path"])

            # Re-uploading same card reuses existing scan via SHA-256 deduplication
            dup_up = client.post(
                "/api/v1/scans/upload",
                headers=headers_a,
                files={
                    "front_image": ("front.png", card_png, "image/png"),
                    "back_image": ("back.png", _VALID_1X1_PNG, "image/png"),
                },
                data={"capture_source": "gallery"},
            )
            assert dup_up.status_code == 201
            assert dup_up.json()["id"] == scan_id

            # Signed URL works for User A; User B is denied by RLS
            signed_a = client.get(f"/api/v1/scans/{scan_id}/image/front", headers=headers_a)
            assert signed_a.status_code == 200
            assert httpx.get(signed_a.json()["signed_url"], timeout=10.0).status_code == 200

            assert client.get(f"/api/v1/scans/{scan_id}", headers=headers_b).status_code == 404
            assert client.get(f"/api/v1/scans/{scan_id}/image/front", headers=headers_b).status_code == 404

            # Direct bucket check: User B cannot download User A's private scan object
            with pytest.raises(Exception):
                provider.get_user_client(token_b).storage.from_("scanned-cards").download(
                    scan_data["storage_path"]
                )

            # 7. Real OCR + extraction persistence into extracted_contacts & scan_history
            if ai_proc is not None:
                proc_res = client.post(
                    f"/api/v1/scans/{scan_id}/process",
                    headers=headers_a,
                    json={},
                )
                assert proc_res.status_code == 200, proc_res.text
                ext = proc_res.json()
                ext_id = ext["id"]
                assert ext["scanned_card_id"] == scan_id
                assert len(ext["raw_ocr_text"] or "") > 0

                # Cache hit without force_reprocess returns persisted row
                assert (
                    client.post(
                        f"/api/v1/scans/{scan_id}/process",
                        headers=headers_a,
                        json={},
                    ).status_code
                    == 200
                )
            else:
                ext_id = None

            # 8. Saved Contacts: create, duplicate detection, merge/edit, VCF export, RLS isolation, delete
            # Collect any flagged uncertain fields from extraction to verify confirmation gate works
            confirmed_list: list[str] = []
            if ext_id is not None:
                ext_detail = client.get(f"/api/v1/scans/{scan_id}/extraction", headers=headers_a).json()
                confirmed_list = [
                    k
                    for k, v in (ext_detail.get("field_confidence") or {}).items()
                    if isinstance(v, dict) and (v.get("needs_confirmation") or v.get("level") == "low")
                ]

            save_res = client.post(
                "/api/v1/contacts",
                headers=headers_a,
                json={
                    "extracted_contact_id": ext_id,
                    "scanned_card_id": scan_id,
                    "full_name": "Elena Vance",
                    "job_title": "Principal Systems Architect",
                    "company_name": "Orbital Cloud Inc",
                    "emails": ["elena@orbitalcloud.io"],
                    "phones": ["+1 415-555-0188"],
                    "websites": ["https://orbitalcloud.io"],
                    "notes": "Live test private note",
                    "tags": ["phase34", "cloud"],
                    "confirmed_uncertain_fields": confirmed_list,
                },
            )
            assert save_res.status_code == 201, save_res.text
            saved = save_res.json()
            contact_id = saved["id"]
            assert saved["has_front_image"] is True
            assert saved["has_back_image"] is True

            # Duplicate check matches normalized phone/email/name+company
            dup_chk = client.post(
                "/api/v1/contacts/check-duplicates",
                headers=headers_a,
                json={
                    "full_name": "elena vance",
                    "company_name": "orbital cloud inc",
                    "emails": ["ELENA@orbitalcloud.io"],
                    "phones": ["(415) 555-0188"],
                },
            )
            assert dup_chk.status_code == 200
            assert dup_chk.json()["has_duplicates"] is True
            assert set(dup_chk.json()["matches"][0]["match_reasons"]) >= {"email", "phone"}

            # Default save conflicts cleanly (409) instead of duplicating/overwriting
            conflict = client.post(
                "/api/v1/contacts",
                headers=headers_a,
                json={"full_name": "Elena Vance", "emails": ["elena@orbitalcloud.io"]},
            )
            assert conflict.status_code == 409

            # Update & VCF privacy export
            patched = client.patch(
                f"/api/v1/contacts/{contact_id}",
                headers=headers_a,
                json={"is_favorite": True, "notes": "Updated private note"},
            )
            assert patched.status_code == 200
            assert patched.json()["is_favorite"] is True

            vcf_private = client.get(f"/api/v1/contacts/{contact_id}/vcf", headers=headers_a)
            assert vcf_private.status_code == 200
            assert "Updated private note" not in vcf_private.text

            # Cross-user contact isolation via RLS
            assert client.get("/api/v1/contacts", headers=headers_b).json() == []
            assert client.get(f"/api/v1/contacts/{contact_id}", headers=headers_b).status_code == 404
            assert client.delete(f"/api/v1/contacts/{contact_id}", headers=headers_b).status_code == 404

            # Delete owned contact & logout
            assert client.delete(f"/api/v1/contacts/{contact_id}", headers=headers_a).status_code == 200
            assert client.get(f"/api/v1/contacts/{contact_id}", headers=headers_a).status_code == 404
            assert client.post("/api/v1/auth/logout", headers=headers_a).status_code == 200

    finally:
        if ai_proc is not None:
            ai_proc.terminate()
            try:
                ai_proc.wait(timeout=5)
            except Exception:
                ai_proc.kill()
        if avatar_paths:
            try:
                service.storage.from_("avatars").remove(avatar_paths)
            except Exception:
                pass
        if scan_paths:
            try:
                service.storage.from_("scanned-cards").remove(scan_paths)
            except Exception:
                pass
        for uid in created_user_ids:
            try:
                service.auth.admin.delete_user(uid)
            except Exception:
                pass
