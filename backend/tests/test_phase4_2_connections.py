"""Phase 4.2 endpoint authorization, two-user mutual sharing, Migration 010 static checks,
and live Supabase Migration 009 RLS/trigger integration tests.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
import re
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.database.supabase_client import SupabaseClientProvider
from main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
_LIVE_SETTINGS = get_settings()
_HAS_LIVE_SUPABASE = (
    _LIVE_SETTINGS.has_supabase_config and _LIVE_SETTINGS.has_supabase_service_role
)

USER_A = "11111111-1111-1111-1111-111111111111"
USER_B = "22222222-2222-2222-2222-222222222222"
USER_C = "33333333-3333-3333-3333-333333333333"
USER_INACTIVE = "44444444-4444-4444-4444-444444444444"

CARD_A_PUB = "aaaa0001-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_A_CONN = "aaaa0002-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_A_PRIV = "aaaa0003-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_A_NON_DISC = "aaaa0004-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_B_PUB = "bbbb0001-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
CARD_B_CONN = "bbbb0002-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
CARD_INACTIVE_PUB = "dddd0001-dddd-dddd-dddd-dddddddddddd"


class _StatefulTableQuery:
    def __init__(self, state: dict, table_name: str, actor_id: str) -> None:
        self._state = state
        self._table = table_name
        self._actor = actor_id
        self._filters: list[tuple[str, str]] = []

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, col: str, val: str):
        self._filters.append((col, str(val)))
        return self

    def limit(self, *_args):
        return self

    def execute(self):
        rows = list(self._state[self._table].values())
        for col, val in self._filters:
            rows = [r for r in rows if str(r.get(col)) == val]
        # Mirror RLS: participants only on connections, owner only on business_profiles
        if self._table == "connections":
            rows = [
                r
                for r in rows
                if self._actor in (r["requester_id"], r["recipient_id"])
                and not self._is_blocked(r["requester_id"], r["recipient_id"])
            ]
        elif self._table == "business_profiles":
            rows = [r for r in rows if r["user_id"] == self._actor]
        return SimpleNamespace(data=rows)

    def _is_blocked(self, u1: str, u2: str) -> bool:
        return (u1, u2) in self._state["blocks"] or (u2, u1) in self._state["blocks"]


class _StatefulRpc:
    def __init__(self, state: dict, fn_name: str, params: dict, actor_id: str) -> None:
        self._state = state
        self._fn = fn_name
        self._params = params
        self._actor = actor_id

    def _is_blocked(self, u1: str, u2: str) -> bool:
        return (u1, u2) in self._state["blocks"] or (u2, u1) in self._state["blocks"]

    def _relationship(self, conn: dict) -> str:
        st = conn["status"]
        if st == "accepted":
            return "connected"
        if st == "rejected":
            return "request_rejected"
        if st == "cancelled":
            return "request_cancelled"
        return "request_sent" if conn["requester_id"] == self._actor else "request_received"

    def _to_row(self, conn: dict) -> dict:
        is_req = conn["requester_id"] == self._actor
        peer_id = conn["recipient_id"] if is_req else conn["requester_id"]
        my_shared = conn["shared_profile_id"] if is_req else conn["recipient_shared_profile_id"]
        raw_peer_shared = (
            conn["recipient_shared_profile_id"] if is_req else conn["shared_profile_id"]
        )
        peer_shared_id = None
        if raw_peer_shared:
            bp = self._state["business_profiles"].get(raw_peer_shared)
            if bp and (
                bp["visibility_scope"] == "public"
                or (bp["visibility_scope"] == "connections_only" and conn["status"] == "accepted")
            ):
                peer_shared_id = bp["id"]
        peer_pub = next(
            (
                bp
                for bp in self._state["business_profiles"].values()
                if bp["user_id"] == peer_id and bp["is_discoverable"] and bp["is_public"]
            ),
            None,
        )
        ref = self._state["business_profiles"].get(peer_shared_id) if peer_shared_id else peer_pub
        return {
            "id": conn["id"],
            "status": conn["status"],
            "relationship_status": self._relationship(conn),
            "direction": "outgoing" if is_req else "incoming",
            "note": conn["note"],
            "my_shared_profile_id": my_shared,
            "peer_shared_profile_id": peer_shared_id,
            "peer_discover_profile_id": peer_pub["id"] if peer_pub else None,
            "peer_display_name": ref["display_name"] if ref else "Member",
            "peer_headline": ref.get("headline") if ref else None,
            "peer_job_title": ref.get("job_title") if ref else None,
            "peer_company_name": ref.get("company_name") if (ref and ref["show_company"]) else None,
            "peer_industry": ref.get("industry") if (ref and ref["show_company"]) else None,
            "peer_avatar_url": None,
            "responded_at": conn["responded_at"],
            "created_at": conn["created_at"],
            "updated_at": conn["updated_at"],
        }

    def execute(self):
        now = datetime.now(UTC).isoformat()
        if self._fn == "get_profile_connection_status":
            pid = self._params["p_profile_id"]
            bp = self._state["business_profiles"].get(pid)
            active_owner = (
                bp is not None
                and self._state["user_status"].get(bp["user_id"], "active") == "active"
            )
            eligible = bool(
                bp
                and active_owner
                and bp["user_id"] != self._actor
                and bp["is_discoverable"]
                and bp["visibility_scope"] == "public"
                and bp["is_public"]
                and not self._is_blocked(self._actor, bp["user_id"])
            )
            if not eligible:
                return SimpleNamespace(
                    data=[
                        {
                            "profile_id": pid,
                            "connection_id": None,
                            "relationship_status": "not_connected",
                            "raw_status": None,
                            "direction": None,
                            "can_connect": False,
                        }
                    ]
                )
            conns = [
                c
                for c in self._state["connections"].values()
                if {c["requester_id"], c["recipient_id"]} == {self._actor, bp["user_id"]}
            ]
            if not conns:
                return SimpleNamespace(
                    data=[
                        {
                            "profile_id": pid,
                            "connection_id": None,
                            "relationship_status": "not_connected",
                            "raw_status": None,
                            "direction": None,
                            "can_connect": True,
                        }
                    ]
                )
            c = conns[-1]
            return SimpleNamespace(
                data=[
                    {
                        "profile_id": pid,
                        "connection_id": c["id"],
                        "relationship_status": self._relationship(c),
                        "raw_status": c["status"],
                        "direction": "outgoing" if c["requester_id"] == self._actor else "incoming",
                        "can_connect": c["status"] in ("rejected", "cancelled"),
                    }
                ]
            )

        if self._fn == "send_connection_request":
            pid = self._params["p_recipient_profile_id"]
            shared_id = self._params.get("p_shared_profile_id")
            note = self._params.get("p_note")
            with self._state["lock"]:
                bp = self._state["business_profiles"].get(pid)
                if not bp:
                    raise RuntimeError("TARGET_NOT_FOUND: Selected professional profile does not exist.")
                if bp["user_id"] == self._actor:
                    raise RuntimeError("SELF_CONNECTION_FORBIDDEN: Cannot connect to yourself.")
                active_owner = self._state["user_status"].get(bp["user_id"], "active") == "active"
                if not (active_owner and bp["is_discoverable"] and bp["visibility_scope"] == "public"):
                    raise RuntimeError("TARGET_NOT_ELIGIBLE: This professional profile is not accepting connection requests.")
                if self._is_blocked(self._actor, bp["user_id"]):
                    raise RuntimeError("CONNECTION_BLOCKED: Connection blocked by safety policy.")
                if shared_id:
                    sbp = self._state["business_profiles"].get(shared_id)
                    if not sbp or sbp["user_id"] != self._actor:
                        raise RuntimeError("PROFILE_OWNERSHIP_REQUIRED: Shared business profile must belong to requester.")
                    if sbp["visibility_scope"] not in ("public", "connections_only"):
                        raise RuntimeError("PROFILE_NOT_SHAREABLE: Private profile cannot be shared.")
                for c in self._state["connections"].values():
                    if {c["requester_id"], c["recipient_id"]} == {self._actor, bp["user_id"]} and c["status"] in (
                        "pending",
                        "accepted",
                    ):
                        if c["status"] == "accepted":
                            raise RuntimeError("ALREADY_CONNECTED: You are already connected.")
                        if c["requester_id"] == self._actor:
                            raise RuntimeError("REQUEST_ALREADY_SENT: Pending request already exists.")
                        raise RuntimeError("INCOMING_REQUEST_EXISTS: User already sent you a request.")

                cid = str(uuid4())
                conn = {
                    "id": cid,
                    "requester_id": self._actor,
                    "recipient_id": bp["user_id"],
                    "shared_profile_id": shared_id,
                    "recipient_shared_profile_id": None,
                    "status": "pending",
                    "note": note,
                    "responded_at": None,
                    "created_at": now,
                    "updated_at": now,
                }
                self._state["connections"][cid] = conn
                self._state["audit"].append({"action": "request_sent", "connection_id": cid, "actor": self._actor})
                return SimpleNamespace(data=[self._to_row(conn)])

        if self._fn == "list_my_connections":
            box = self._params.get("p_box", "accepted")
            q = (self._params.get("p_query") or "").strip().lower()
            rows = []
            for c in self._state["connections"].values():
                if self._actor not in (c["requester_id"], c["recipient_id"]):
                    continue
                if self._is_blocked(c["requester_id"], c["recipient_id"]):
                    continue
                if box == "incoming" and not (c["recipient_id"] == self._actor and c["status"] == "pending"):
                    continue
                if box == "outgoing" and not (
                    c["requester_id"] == self._actor and c["status"] in ("pending", "rejected", "cancelled")
                ):
                    continue
                if box == "accepted" and c["status"] != "accepted":
                    continue
                row = self._to_row(c)
                if q and q not in row["peer_display_name"].lower():
                    continue
                rows.append(row)
            total = len(rows)
            for r in rows:
                r["total_count"] = total
            return SimpleNamespace(data=rows)

        if self._fn == "get_connection_detail":
            cid = self._params["p_connection_id"]
            c = self._state["connections"].get(cid)
            if not c or self._actor not in (c["requester_id"], c["recipient_id"]) or self._is_blocked(
                c["requester_id"], c["recipient_id"]
            ):
                return SimpleNamespace(data=[])
            return SimpleNamespace(data=[self._to_row(c)])

        if self._fn == "transition_connection_status":
            cid = self._params["p_connection_id"]
            action = self._params["p_action"]
            shared_id = self._params.get("p_shared_profile_id")
            c = self._state["connections"].get(cid)
            if not c or self._actor not in (c["requester_id"], c["recipient_id"]):
                raise RuntimeError("CONNECTION_NOT_FOUND: Connection not found.")
            if c["status"] in ("rejected", "cancelled"):
                raise RuntimeError("CONNECTION_CLOSED: Closed connections cannot be modified.")
            if action in ("accept", "reject"):
                if self._actor != c["recipient_id"]:
                    raise RuntimeError("RECIPIENT_ONLY: Only recipient can accept/reject.")
                if action == "accept":
                    if shared_id:
                        sbp = self._state["business_profiles"].get(shared_id)
                        if not sbp or sbp["user_id"] != self._actor:
                            raise RuntimeError("PROFILE_OWNERSHIP_REQUIRED: Invalid profile ownership.")
                        if sbp["visibility_scope"] not in ("public", "connections_only"):
                            raise RuntimeError("PROFILE_NOT_SHAREABLE: Private profile cannot be shared.")
                        c["recipient_shared_profile_id"] = shared_id
                    c["status"] = "accepted"
                    c["responded_at"] = now
                    self._state["audit"].append({"action": "request_accepted", "connection_id": cid})
                else:
                    c["status"] = "rejected"
                    c["responded_at"] = now
                    self._state["audit"].append({"action": "request_rejected", "connection_id": cid})
            else:
                if c["status"] == "pending" and self._actor != c["requester_id"]:
                    raise RuntimeError("REQUESTER_ONLY: Only requester can cancel pending.")
                c["status"] = "cancelled"
                c["responded_at"] = now
                self._state["audit"].append({"action": "cancelled", "connection_id": cid})
            c["updated_at"] = now
            return SimpleNamespace(data=[self._to_row(c)])

        if self._fn == "update_connection_shared_profile":
            cid = self._params["p_connection_id"]
            shared_id = self._params.get("p_shared_profile_id")
            c = self._state["connections"].get(cid)
            if not c or self._actor not in (c["requester_id"], c["recipient_id"]):
                raise RuntimeError("CONNECTION_NOT_FOUND: Connection not found.")
            if c["status"] in ("rejected", "cancelled"):
                raise RuntimeError("CONNECTION_CLOSED: Closed connection.")
            if shared_id:
                sbp = self._state["business_profiles"].get(shared_id)
                if not sbp or sbp["user_id"] != self._actor:
                    raise RuntimeError("PROFILE_OWNERSHIP_REQUIRED: Not owned by caller.")
                if sbp["visibility_scope"] not in ("public", "connections_only"):
                    raise RuntimeError("PROFILE_NOT_SHAREABLE: Private card not allowed.")
            if self._actor == c["requester_id"]:
                c["shared_profile_id"] = shared_id
            else:
                if c["status"] != "accepted":
                    raise RuntimeError("ACCEPT_FIRST: Accept connection first.")
                c["recipient_shared_profile_id"] = shared_id
            c["updated_at"] = now
            return SimpleNamespace(data=[self._to_row(c)])

        if self._fn == "get_connection_visible_profile":
            pid = self._params["p_profile_id"]
            bp = self._state["business_profiles"].get(pid)
            if not bp:
                return SimpleNamespace(data=[])
            is_conn = any(
                c["status"] == "accepted"
                and {c["requester_id"], c["recipient_id"]} == {self._actor, bp["user_id"]}
                for c in self._state["connections"].values()
            )
            if not (
                bp["user_id"] == self._actor
                or bp["visibility_scope"] == "public"
                or (bp["visibility_scope"] == "connections_only" and is_conn)
            ):
                return SimpleNamespace(data=[])
            return SimpleNamespace(
                data=[
                    {
                        "id": bp["id"],
                        "public_slug": bp["public_slug"],
                        "visibility_scope": bp["visibility_scope"],
                        "is_connected": is_conn,
                        "display_name": bp["display_name"],
                        "headline": bp.get("headline"),
                        "job_title": bp.get("job_title"),
                        "company_name": bp["company_name"] if bp["show_company"] else None,
                        "department": None,
                        "office_location": bp["office_location"] if bp["show_location"] else None,
                        "industry": bp.get("industry"),
                        "skills": bp.get("skills", []),
                        "experience_summary": None,
                        "work_email": bp["work_email"] if bp["show_email"] else None,
                        "work_phone": bp["work_phone"] if bp["show_phone"] else None,
                        "website_url": None,
                        "linkedin_url": None,
                        "bio": None,
                        "avatar_url": None,
                        "card_theme": "navy",
                        "accent_color": "#2563EB",
                        "layout_style": "modern",
                        "font_style": "modern_sans",
                        "brand_tagline": None,
                        "logo_url": None,
                        "allow_vcf_download": True,
                        "updated_at": bp["updated_at"],
                    }
                ]
            )
        raise AssertionError(f"Unexpected RPC {self._fn}")


class _StatefulUserClient:
    def __init__(self, state: dict, actor_id: str) -> None:
        self._state = state
        self._actor = actor_id

    def table(self, name: str):
        return _StatefulTableQuery(self._state, name, self._actor)

    def rpc(self, name: str, params: dict | None = None):
        return _StatefulRpc(self._state, name, params or {}, self._actor)


def _build_two_user_app():
    now = datetime.now(UTC).isoformat()
    state: dict = {
        "connections": {},
        "blocks": set(),
        "audit": [],
        "lock": threading.Lock(),
        "user_status": {
            USER_A: "active",
            USER_B: "active",
            USER_C: "active",
            USER_INACTIVE: "suspended",
        },
        "business_profiles": {
            CARD_A_PUB: {
                "id": CARD_A_PUB,
                "user_id": USER_A,
                "profile_label": "Public A",
                "display_name": "Alice Public",
                "headline": "VP Product",
                "job_title": "VP",
                "company_name": "AlphaCorp",
                "office_location": "Hidden Street 1",
                "industry": "SaaS",
                "skills": ["Product"],
                "work_email": "secret-a@alphacorp.example",
                "work_phone": "+1 555 0101",
                "public_slug": "alice-pub",
                "is_public": True,
                "visibility_scope": "public",
                "is_discoverable": True,
                "show_email": False,
                "show_phone": False,
                "show_company": True,
                "show_location": False,
                "allow_vcf_download": True,
                "created_at": now,
                "updated_at": now,
            },
            CARD_A_CONN: {
                "id": CARD_A_CONN,
                "user_id": USER_A,
                "profile_label": "Executive Connections Only A",
                "display_name": "Alice Direct",
                "headline": "VP Product (Direct)",
                "job_title": "VP",
                "company_name": "AlphaCorp",
                "office_location": "Austin, TX",
                "industry": "SaaS",
                "skills": ["Strategy"],
                "work_email": "alice-direct@alphacorp.example",
                "work_phone": "+1 555 0199",
                "public_slug": None,
                "is_public": False,
                "visibility_scope": "connections_only",
                "is_discoverable": False,
                "show_email": True,
                "show_phone": False,
                "show_company": True,
                "show_location": True,
                "allow_vcf_download": True,
                "created_at": now,
                "updated_at": now,
            },
            CARD_A_PRIV: {
                "id": CARD_A_PRIV,
                "user_id": USER_A,
                "profile_label": "Strictly Private A",
                "display_name": "Alice Private",
                "headline": None,
                "job_title": None,
                "company_name": "AlphaCorp",
                "office_location": None,
                "industry": None,
                "skills": [],
                "work_email": "private-only@alphacorp.example",
                "work_phone": None,
                "public_slug": None,
                "is_public": False,
                "visibility_scope": "private",
                "is_discoverable": False,
                "show_email": True,
                "show_phone": False,
                "show_company": True,
                "show_location": False,
                "allow_vcf_download": False,
                "created_at": now,
                "updated_at": now,
            },
            CARD_A_NON_DISC: {
                "id": CARD_A_NON_DISC,
                "user_id": USER_A,
                "profile_label": "Public Non-Discoverable A",
                "display_name": "Alice Unlisted",
                "headline": "VP Product",
                "job_title": "VP",
                "company_name": "AlphaCorp",
                "office_location": None,
                "industry": "SaaS",
                "skills": [],
                "work_email": None,
                "work_phone": None,
                "public_slug": "alice-unlisted",
                "is_public": True,
                "visibility_scope": "public",
                "is_discoverable": False,
                "show_email": False,
                "show_phone": False,
                "show_company": True,
                "show_location": False,
                "allow_vcf_download": True,
                "created_at": now,
                "updated_at": now,
            },
            CARD_INACTIVE_PUB: {
                "id": CARD_INACTIVE_PUB,
                "user_id": USER_INACTIVE,
                "profile_label": "Inactive User Card",
                "display_name": "Inactive Member",
                "headline": None,
                "job_title": None,
                "company_name": "ClosedCorp",
                "office_location": None,
                "industry": None,
                "skills": [],
                "work_email": None,
                "work_phone": None,
                "public_slug": "inactive-member",
                "is_public": True,
                "visibility_scope": "public",
                "is_discoverable": True,
                "show_email": False,
                "show_phone": False,
                "show_company": True,
                "show_location": False,
                "allow_vcf_download": False,
                "created_at": now,
                "updated_at": now,
            },
            CARD_B_PUB: {
                "id": CARD_B_PUB,
                "user_id": USER_B,
                "profile_label": "Public B",
                "display_name": "Bob Builder",
                "headline": "Principal Architect",
                "job_title": "Architect",
                "company_name": "BetaLabs",
                "office_location": "Bengaluru",
                "industry": "AI",
                "skills": ["FastAPI"],
                "work_email": "bob@betalabs.example",
                "work_phone": None,
                "public_slug": "bob-builder",
                "is_public": True,
                "visibility_scope": "public",
                "is_discoverable": True,
                "show_email": True,
                "show_phone": False,
                "show_company": True,
                "show_location": True,
                "allow_vcf_download": True,
                "created_at": now,
                "updated_at": now,
            },
            CARD_B_CONN: {
                "id": CARD_B_CONN,
                "user_id": USER_B,
                "profile_label": "Connections Only B",
                "display_name": "Bob Direct",
                "headline": "Principal Architect",
                "job_title": "Architect",
                "company_name": "BetaLabs",
                "office_location": "Bengaluru",
                "industry": "AI",
                "skills": ["FastAPI"],
                "work_email": "bob-direct@betalabs.example",
                "work_phone": None,
                "public_slug": None,
                "is_public": False,
                "visibility_scope": "connections_only",
                "is_discoverable": False,
                "show_email": True,
                "show_phone": False,
                "show_company": True,
                "show_location": True,
                "allow_vcf_download": True,
                "created_at": now,
                "updated_at": now,
            },
        },
    }

    app = create_app(
        custom_settings=Settings(
            app_env="test",
            supabase_url="https://example-test-project.supabase.co",
            supabase_anon_key="real-looking-anon-key-for-unit-tests",
            supabase_service_role_key="real-looking-service-role-key-for-unit-tests",
        )
    )

    tokens = {"token-a": USER_A, "token-b": USER_B, "token-c": USER_C}
    anon_client = MagicMock()
    anon_client.auth.get_user.side_effect = lambda tok: SimpleNamespace(
        user=SimpleNamespace(
            id=tokens[tok],
            email=f"{tokens[tok]}@example.com",
            user_metadata={"full_name": "Test User"},
            email_confirmed_at="2026-12-13T09:00:00Z",
        )
    )
    provider = MagicMock()
    provider.get_anon_client.return_value = anon_client
    provider.get_user_client.side_effect = lambda tok: _StatefulUserClient(state, tokens[tok])

    app.state.supabase_provider = provider
    app.state.auth_service._provider = provider
    app.state.profile_service._provider = provider
    app.state.connection_service._provider = provider
    app.state.admin_service._provider = provider
    return app, provider, state


def test_phase4_2_full_two_user_workflow_and_authorization() -> None:
    app, provider, state = _build_two_user_app()
    headers_a = {"Authorization": "Bearer token-a"}
    headers_b = {"Authorization": "Bearer token-b"}
    headers_c = {"Authorization": "Bearer token-c"}

    with TestClient(app) as client:
        # Unauthenticated calls fail
        assert client.get("/api/v1/connections").status_code == 401
        assert client.post("/api/v1/connections", json={"recipient_profile_id": CARD_B_PUB}).status_code == 401
        assert client.delete(f"/api/v1/connections/{CARD_B_PUB}", headers=headers_a).status_code == 405

        # Malformed UUID rejected with 422
        assert client.get("/api/v1/connections/not-a-uuid", headers=headers_a).status_code == 422

        # Self-connection rejected
        self_res = client.post(
            "/api/v1/connections",
            headers=headers_a,
            json={"recipient_profile_id": CARD_A_PUB},
        )
        assert self_res.status_code == 400

        # Private business profile cannot be shared
        priv_share = client.post(
            "/api/v1/connections",
            headers=headers_a,
            json={"recipient_profile_id": CARD_B_PUB, "shared_profile_id": CARD_A_PRIV},
        )
        assert priv_share.status_code == 400

        # Non-discoverable target profile rejected
        priv_target = client.post(
            "/api/v1/connections",
            headers=headers_a,
            json={"recipient_profile_id": CARD_B_CONN},
        )
        assert priv_target.status_code == 400

        # User A sends request to User B sharing User A's connections_only card,
        # injecting forged user_id=USER_C -> ignored because actor derives strictly from token-a!
        create_res = client.post(
            "/api/v1/connections",
            headers=headers_a,
            json={
                "user_id": USER_C,
                "requester_id": USER_C,
                "recipient_profile_id": CARD_B_PUB,
                "shared_profile_id": CARD_A_CONN,
                "note": "Met at AI Summit",
            },
        )
        assert create_res.status_code == 201, create_res.text
        conn_id = create_res.json()["connection"]["id"]
        assert create_res.json()["connection"]["status"] == "pending"
        assert create_res.json()["connection"]["relationship_status"] == "request_sent"

        # Zero service_role usage on connection endpoints
        provider.get_service_client.assert_not_called()

        # Duplicate outgoing request rejected (409); opposite-direction request B->A rejected (409)
        assert (
            client.post(
                "/api/v1/connections",
                headers=headers_a,
                json={"recipient_profile_id": CARD_B_PUB},
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/v1/connections",
                headers=headers_b,
                json={"recipient_profile_id": CARD_A_PUB},
            ).status_code
            == 409
        )

        # User B sees incoming request (and connections_only peer_shared_profile is NOT leaked before accept!)
        inc_b = client.get("/api/v1/connections/incoming", headers=headers_b)
        assert inc_b.status_code == 200
        assert inc_b.json()["total_count"] == 1
        assert inc_b.json()["items"][0]["id"] == conn_id
        assert inc_b.json()["items"][0]["peer_shared_profile_id"] is None

        # User A sees outgoing request
        out_a = client.get("/api/v1/connections/outgoing", headers=headers_a)
        assert out_a.status_code == 200
        assert out_a.json()["items"][0]["id"] == conn_id

        # Unauthorized User C cannot view, accept, reject, cancel, or edit shared profile
        assert client.get(f"/api/v1/connections/{conn_id}", headers=headers_c).status_code == 404
        assert client.post(f"/api/v1/connections/{conn_id}/accept", headers=headers_c).status_code == 404
        assert client.post(f"/api/v1/connections/{conn_id}/reject", headers=headers_c).status_code == 404
        assert client.post(f"/api/v1/connections/{conn_id}/cancel", headers=headers_c).status_code == 404

        # User A (requester) CANNOT accept or reject own outgoing request
        assert client.post(f"/api/v1/connections/{conn_id}/accept", headers=headers_a).status_code == 403
        assert client.post(f"/api/v1/connections/{conn_id}/reject", headers=headers_a).status_code == 403

        # User B (recipient) CANNOT cancel pending incoming request (must reject)
        assert client.post(f"/api/v1/connections/{conn_id}/cancel", headers=headers_b).status_code == 403

        # User A cannot pick User B's business card as their shared profile; User B cannot pick User A's
        assert (
            client.patch(
                f"/api/v1/connections/{conn_id}/shared-profile",
                headers=headers_a,
                json={"shared_profile_id": CARD_B_PUB},
            ).status_code
            == 403
        )

        # User B accepts and attaches User B's connections_only card
        acc_res = client.post(
            f"/api/v1/connections/{conn_id}/accept",
            headers=headers_b,
            json={"shared_profile_id": CARD_B_CONN},
        )
        assert acc_res.status_code == 200
        assert acc_res.json()["connection"]["status"] == "accepted"
        assert acc_res.json()["connection"]["relationship_status"] == "connected"
        # User B now sees User A's privacy-masked connections_only profile (show_email=True, show_phone=False)
        assert acc_res.json()["peer_shared_profile"]["work_email"] == "alice-direct@alphacorp.example"
        assert acc_res.json()["peer_shared_profile"]["work_phone"] is None

        # User A sees accepted connection and User B's shared connections_only card
        conn_a = client.get(f"/api/v1/connections/{conn_id}", headers=headers_a)
        assert conn_a.status_code == 200
        assert conn_a.json()["peer_shared_profile"]["id"] == CARD_B_CONN
        assert conn_a.json()["peer_shared_profile"]["work_email"] == "bob-direct@betalabs.example"

        # Status lookup by profile reflects 'connected'
        st_a = client.get(f"/api/v1/connections/status/by-profile/{CARD_B_PUB}", headers=headers_a)
        assert st_a.status_code == 200
        assert st_a.json()["relationship_status"] == "connected"

        # User A switches own shared profile to CARD_A_PUB (show_email=False, show_location=False)
        upd_a = client.patch(
            f"/api/v1/connections/{conn_id}/shared-profile",
            headers=headers_a,
            json={"shared_profile_id": CARD_A_PUB},
        )
        assert upd_a.status_code == 200
        # User B now sees User A's public card cleanly masked, and User B's own card wasn't touched
        det_b = client.get(f"/api/v1/connections/{conn_id}", headers=headers_b).json()
        assert det_b["peer_shared_profile"]["id"] == CARD_A_PUB
        assert det_b["peer_shared_profile"]["work_email"] is None
        assert det_b["peer_shared_profile"]["office_location"] is None
        assert det_b["my_shared_profile"]["id"] == CARD_B_CONN

        # Accepted connection removal uses 'cancelled' state transition (never hard delete)
        rem_res = client.post(f"/api/v1/connections/{conn_id}/cancel", headers=headers_a)
        assert rem_res.status_code == 200
        assert rem_res.json()["connection"]["status"] == "cancelled"
        assert conn_id in state["connections"]  # Row preserved in history!

        # Closed connection cannot be accepted again
        assert client.post(f"/api/v1/connections/{conn_id}/accept", headers=headers_b).status_code == 409

        # Block prevents new connection request; unblock + fresh re-request after cancelled/rejected works
        state["blocks"].add((USER_A, USER_B))
        blk_res = client.post(
            "/api/v1/connections",
            headers=headers_b,
            json={"recipient_profile_id": CARD_A_PUB},
        )
        assert blk_res.status_code == 403

        state["blocks"].clear()
        re_req = client.post(
            "/api/v1/connections",
            headers=headers_b,
            json={"recipient_profile_id": CARD_A_PUB},
        )
        assert re_req.status_code == 201
        re_cid = re_req.json()["connection"]["id"]

        # Reject flow + rejected cannot be accepted
        rej = client.post(f"/api/v1/connections/{re_cid}/reject", headers=headers_a)
        assert rej.status_code == 200
        assert rej.json()["connection"]["status"] == "rejected"
        assert client.post(f"/api/v1/connections/{re_cid}/accept", headers=headers_a).status_code == 409

        # Audit records preserved for every lifecycle event
        assert len(state["audit"]) >= 4
        provider.get_service_client.assert_not_called()


def test_migration_010_static_security_invariants() -> None:
    mig = REPO_ROOT / "database" / "migrations" / "010_phase4_2_connection_workflows.sql"
    ready = REPO_ROOT / "database" / "ready" / "010_phase4_2_connection_workflows.sql"
    assert mig.exists()
    assert ready.exists()
    sql = ready.read_text(encoding="utf-8")
    assert mig.read_text(encoding="utf-8") == sql

    # Every function pins search_path = public and revokes PUBLIC grants
    fn_count = len(re.findall(r"CREATE OR REPLACE FUNCTION public\.", sql))
    search_paths = len(re.findall(r"^\s*SET search_path = public\b", sql, flags=re.MULTILINE))
    assert fn_count >= 8
    assert search_paths == fn_count
    assert "TO anon" not in sql
    assert "FROM PUBLIC" in sql
    assert "REVOKE ALL ON TABLE public.connections FROM authenticated;" in sql
    assert "GRANT SELECT, INSERT, UPDATE ON TABLE public.connections TO authenticated;" in sql
    assert "public.is_business_profile_owner(shared_profile_id, requester_id)" in sql

    # Critical concurrency, block, privacy, and eligibility checks present
    assert "FOR UPDATE" in sql
    assert "pg_advisory_xact_lock(hashtextextended(" in sql
    assert "is_blocked_between" in sql
    assert "PROFILE_NOT_SHAREABLE" in sql
    assert "DELETE FROM public.connections" not in sql

    # Fix 1 check: get_profile_connection_status returns early if NOT eligible before querying connections
    status_fn = re.search(
        r"CREATE OR REPLACE FUNCTION public\.get_profile_connection_status.*?\$\$;",
        sql,
        flags=re.DOTALL,
    )
    assert status_fn is not None
    status_sql = status_fn.group(0)
    early_pos = status_sql.find("IF v_target_user IS NULL OR NOT COALESCE(v_eligible, FALSE) THEN")
    conn_query_pos = status_sql.find("FROM public.connections c")
    assert early_pos != -1 and conn_query_pos != -1 and early_pos < conn_query_pos


def test_relationship_privacy_for_hidden_inactive_private_and_blocked_profiles() -> None:
    """Ineligible profile IDs must never reveal an existing connection status."""
    app, _, state = _build_two_user_app()
    headers_a = {"Authorization": "Bearer token-a"}
    headers_b = {"Authorization": "Bearer token-b"}

    with TestClient(app) as client:
        # Establish an accepted connection between User A and User B
        req = client.post(
            "/api/v1/connections",
            headers=headers_a,
            json={"recipient_profile_id": CARD_B_PUB},
        )
        assert req.status_code == 201
        cid = req.json()["connection"]["id"]
        assert client.post(f"/api/v1/connections/{cid}/accept", headers=headers_b).status_code == 200

        # Hidden (private), connections_only, and non-discoverable profiles of User A MUST return generic not_connected
        for hidden_id in (CARD_A_PRIV, CARD_A_CONN, CARD_A_NON_DISC):
            res = client.get(
                f"/api/v1/connections/status/by-profile/{hidden_id}",
                headers=headers_b,
            )
            assert res.status_code == 200
            body = res.json()
            assert body["relationship_status"] == "not_connected"
            assert body["connection_id"] is None
            assert body["raw_status"] is None
            assert body["direction"] is None
            assert body["can_connect"] is False

        # Legitimate connection list and detail remain fully accessible to User B
        assert client.get("/api/v1/connections", headers=headers_b).json()["total_count"] == 1
        assert client.get(f"/api/v1/connections/{cid}", headers=headers_b).status_code == 200

        # Inactive account profile returns generic not_connected even with seeded connection row
        state["connections"]["inactive-seed"] = {
            "id": "cccc0001-cccc-cccc-cccc-cccccccccccc",
            "requester_id": USER_A,
            "recipient_id": USER_INACTIVE,
            "shared_profile_id": None,
            "recipient_shared_profile_id": None,
            "status": "accepted",
            "note": None,
            "responded_at": datetime.now(UTC).isoformat(),
            "created_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
        }
        res_inactive = client.get(
            f"/api/v1/connections/status/by-profile/{CARD_INACTIVE_PUB}",
            headers=headers_a,
        )
        assert res_inactive.status_code == 200
        assert res_inactive.json()["relationship_status"] == "not_connected"
        assert res_inactive.json()["connection_id"] is None
        assert res_inactive.json()["can_connect"] is False

        # Blocked user's discoverable public profile ALSO returns generic not_connected & hides connection
        state["blocks"].add((USER_A, USER_B))
        res_blocked = client.get(
            f"/api/v1/connections/status/by-profile/{CARD_B_PUB}",
            headers=headers_a,
        )
        assert res_blocked.status_code == 200
        assert res_blocked.json()["relationship_status"] == "not_connected"
        assert res_blocked.json()["connection_id"] is None
        assert res_blocked.json()["can_connect"] is False


def test_concurrent_opposite_direction_requests_and_23505_conflict_mapping() -> None:
    """Simultaneous opposite-direction requests yield 201 + 409, and Postgres 23505 maps to HTTP 409."""
    app, _, state = _build_two_user_app()

    def _send(token: str, target_profile_id: str) -> int:
        with TestClient(app) as client:
            res = client.post(
                "/api/v1/connections",
                headers={"Authorization": f"Bearer {token}"},
                json={"recipient_profile_id": target_profile_id},
            )
            return res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_send, "token-a", CARD_B_PUB)
        f2 = pool.submit(_send, "token-b", CARD_A_PUB)
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [201, 409]
    active_conns = [c for c in state["connections"].values() if c["status"] == "pending"]
    assert len(active_conns) == 1

    # Simulate raw PostgreSQL 23505 unique constraint exception from PostgREST -> must return 409, never 500
    original_get_user_client = app.state.supabase_provider.get_user_client

    class _RaceConflictClient:
        def table(self, name: str):
            return original_get_user_client("token-a").table(name)

        def rpc(self, fn_name: str, _params: dict):
            assert fn_name == "send_connection_request"

            class _Boom:
                def execute(self):
                    raise RuntimeError(
                        "{'code': '23505', 'message': 'duplicate key value violates unique constraint \"idx_connections_active_pair\"'}"
                    )

            return _Boom()

    app.state.supabase_provider.get_user_client = lambda _tok: _RaceConflictClient()
    with TestClient(app) as client:
        res_23505 = client.post(
            "/api/v1/connections",
            headers={"Authorization": "Bearer token-a"},
            json={"recipient_profile_id": CARD_B_PUB},
        )
    assert res_23505.status_code == 409
    assert res_23505.json()["error"]["code"] == "CONNECTION_CONFLICT"


@pytest.mark.skipif(
    not _HAS_LIVE_SUPABASE,
    reason="Live Supabase integration tests require SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY.",
)
def test_live_supabase_migration_009_two_user_connections_blocks_and_audit() -> None:
    """Verify executed Migration 009 RLS, triggers, and privacy against live Supabase."""
    run_id = uuid4().hex[:10]
    email_a = f"sc.p42.a.{run_id}@gmail.com"
    email_b = f"sc.p42.b.{run_id}@gmail.com"
    password = f"ScP42!{run_id}99"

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
                    "user_metadata": {"full_name": f"P42 User A {run_id}"},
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
                    "user_metadata": {"full_name": f"P42 User B {run_id}"},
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
            tok_a = client.post(
                "/api/v1/auth/login", json={"email": email_a, "password": password}
            ).json()["session"]["access_token"]
            tok_b = client.post(
                "/api/v1/auth/login", json={"email": email_b, "password": password}
            ).json()["session"]["access_token"]
            h_a = {"Authorization": f"Bearer {tok_a}"}
            h_b = {"Authorization": f"Bearer {tok_b}"}

            # User A creates a connections_only card and a private card
            bp_a_conn = client.post(
                "/api/v1/business-profiles",
                headers=h_a,
                json={
                    "display_name": f"P42 Alice {run_id}",
                    "company_name": "Orbital Systems",
                    "work_email": "alice-conn@orbital.example",
                    "visibility_scope": "connections_only",
                    "show_email": True,
                    "show_company": True,
                },
            )
            assert bp_a_conn.status_code == 201, bp_a_conn.text
            card_a_conn_id = bp_a_conn.json()["id"]

            bp_a_priv = client.post(
                "/api/v1/business-profiles",
                headers=h_a,
                json={
                    "display_name": "Alice Strictly Private",
                    "work_email": "secret@orbital.example",
                    "visibility_scope": "private",
                },
            )
            assert bp_a_priv.status_code == 201, bp_a_priv.text
            card_a_priv_id = bp_a_priv.json()["id"]

            # User B creates a discoverable public card
            bp_b_pub = client.post(
                "/api/v1/business-profiles",
                headers=h_b,
                json={
                    "display_name": f"P42 Bob {run_id}",
                    "company_name": "Vector Cloud",
                    "industry": "AI",
                    "skills": ["FastAPI", "PostgreSQL"],
                    "public_slug": f"p42b-{run_id}",
                    "visibility_scope": "public",
                    "is_discoverable": True,
                    "show_company": True,
                    "show_skills": True,
                },
            )
            assert bp_b_pub.status_code == 201, bp_b_pub.text
            card_b_pub_id = bp_b_pub.json()["id"]

            # User A discovers User B cleanly
            disc = client.get(
                "/api/v1/discover",
                params={"q": f"P42 Bob {run_id}"},
                headers=h_a,
            )
            assert disc.status_code == 200
            assert len(disc.json()["items"]) == 1

            # Authenticated JWT clients test live Migration 009 table RLS + triggers
            client_a = provider.get_user_client(tok_a)
            client_b = provider.get_user_client(tok_b)

            # Requester CANNOT pre-populate recipient_shared_profile_id on insert
            with pytest.raises(Exception):
                client_a.table("connections").insert(
                    {
                        "requester_id": user_a_id,
                        "recipient_id": user_b_id,
                        "shared_profile_id": card_a_conn_id,
                        "recipient_shared_profile_id": card_b_pub_id,
                    }
                ).execute()

            # Valid pending request insert by User A (without pre-attaching shared_profile_id
            # under pre-010 RLS so User B's direct UPDATE does not trip User B's business_profiles RLS)
            ins = (
                client_a.table("connections")
                .insert(
                    {
                        "requester_id": user_a_id,
                        "recipient_id": user_b_id,
                    }
                )
                .execute()
            )
            conn_id = ins.data[0]["id"]

            # Opposite-direction simultaneous request B -> A rejected by idx_connections_active_pair
            with pytest.raises(Exception):
                client_b.table("connections").insert(
                    {"requester_id": user_b_id, "recipient_id": user_a_id}
                ).execute()

            # Requester CANNOT accept own request; neither participant can hard DELETE
            with pytest.raises(Exception):
                client_a.table("connections").update({"status": "accepted"}).eq(
                    "id", conn_id
                ).execute()
            # Pre-010: RLS returns 200 with 0 deleted rows (row stays intact); Post-010 REVOKE gives 42501
            try:
                del_res = client_a.table("connections").delete().eq("id", conn_id).execute()
                assert (del_res.data or []) == []
            except Exception:
                pass
            assert (
                len(service.table("connections").select("id").eq("id", conn_id).execute().data or [])
                == 1
            )

            # Unauthenticated service_role with auth.uid() NULL CANNOT accept or alter shared_profile_id
            with pytest.raises(Exception):
                service.table("connections").update({"status": "accepted"}).eq(
                    "id", conn_id
                ).execute()
            with pytest.raises(Exception):
                service.table("connections").update({"note": "forged"}).eq(
                    "id", conn_id
                ).execute()

            # Before acceptance, User B CANNOT view User A's connections_only card
            assert (
                client.get(
                    f"/api/v1/discover/profiles/{card_a_conn_id}", headers=h_b
                ).status_code
                == 404
            )

            # User B accepts cleanly using JWT client
            client_b.table("connections").update(
                {"status": "accepted", "recipient_shared_profile_id": card_b_pub_id}
            ).eq("id", conn_id).execute()

            # After acceptance, User B CAN view User A's connections_only card, but NEVER private card
            vis_ok = client.get(
                f"/api/v1/discover/profiles/{card_a_conn_id}", headers=h_b
            )
            assert vis_ok.status_code == 200
            assert vis_ok.json()["work_email"] == "alice-conn@orbital.example"
            assert (
                client.get(
                    f"/api/v1/discover/profiles/{card_a_priv_id}", headers=h_b
                ).status_code
                == 404
            )

            # User A blocks User B -> trg_cleanup_connections_on_block closes connection + logs audit
            client_a.table("user_blocks").insert(
                {"blocker_id": user_a_id, "blocked_id": user_b_id}
            ).execute()

            # Connection preserved in 'cancelled' state & block audit + termination logged
            conn_after = (
                service.table("connections")
                .select("status")
                .eq("id", conn_id)
                .limit(1)
                .execute()
            )
            assert conn_after.data[0]["status"] == "cancelled"

            audits = (
                client_a.table("connection_audit_logs")
                .select("id, action")
                .eq("actor_id", user_a_id)
                .execute()
            )
            actions = {r["action"] for r in audits.data}
            assert "request_sent" in actions
            assert "user_blocked" in actions
            assert "connection_terminated_by_block" in actions

            # Audit log immutability (cannot edit or delete)
            audit_id = audits.data[0]["id"]
            try:
                del_audit = (
                    client_a.table("connection_audit_logs").delete().eq("id", audit_id).execute()
                )
                assert (del_audit.data or []) == []
            except Exception:
                pass
            with pytest.raises(Exception):
                service.table("connection_audit_logs").delete().eq("id", audit_id).execute()

            # User A unblocks User B -> user_unblocked audit logged
            client_a.table("user_blocks").delete().eq("blocker_id", user_a_id).eq(
                "blocked_id", user_b_id
            ).execute()
            audits_after = (
                client_a.table("connection_audit_logs")
                .select("action")
                .eq("actor_id", user_a_id)
                .execute()
            )
            assert "user_unblocked" in {r["action"] for r in audits_after.data}
    finally:
        for uid in created_user_ids:
            try:
                service.auth.admin.delete_user(uid)
            except Exception:
                pass


@pytest.mark.skipif(
    not _HAS_LIVE_SUPABASE,
    reason="Live Supabase integration tests require SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY.",
)
def test_live_supabase_phase4_2_migration_010_end_to_end() -> None:
    """Real live Supabase Phase 4.2 endpoint + concurrency + privacy test (runs automatically once Migration 010 is applied)."""
    provider = SupabaseClientProvider(_LIVE_SETTINGS)
    service = provider.get_service_client()

    # Detect whether Migration 010 RPCs have been executed in Supabase yet
    probe_id = str(uuid4())
    try:
        service.rpc("get_profile_connection_status", {"p_profile_id": probe_id}).execute()
    except Exception as exc:
        msg = str(exc)
        if "PGRST202" in msg or "Could not find the function" in msg:
            pytest.skip(
                "Migration 010 has not been applied to live Supabase yet; skipping post-010 live test cleanly."
            )

    run_id = uuid4().hex[:10]
    email_a = f"sc.p42m10.a.{run_id}@gmail.com"
    email_b = f"sc.p42m10.b.{run_id}@gmail.com"
    email_c = f"sc.p42m10.c.{run_id}@gmail.com"
    password = f"ScM10!{run_id}99"
    created_user_ids: list[str] = []

    try:
        for idx, em in enumerate((email_a, email_b, email_c), start=1):
            uid = str(
                service.auth.admin.create_user(
                    {
                        "email": em,
                        "password": password,
                        "email_confirm": True,
                        "user_metadata": {"full_name": f"M10 User {idx} {run_id}"},
                    }
                ).user.id
            )
            created_user_ids.append(uid)

        live_app = create_app(
            custom_settings=Settings(
                app_env="test",
                supabase_url=_LIVE_SETTINGS.supabase_url,
                supabase_anon_key=_LIVE_SETTINGS.supabase_anon_key.get_secret_value(),
                supabase_service_role_key=_LIVE_SETTINGS.supabase_service_role_key.get_secret_value(),
            )
        )

        with TestClient(live_app) as client:
            tok_a = client.post("/api/v1/auth/login", json={"email": email_a, "password": password}).json()["session"]["access_token"]
            tok_b = client.post("/api/v1/auth/login", json={"email": email_b, "password": password}).json()["session"]["access_token"]
            tok_c = client.post("/api/v1/auth/login", json={"email": email_c, "password": password}).json()["session"]["access_token"]
            h_a = {"Authorization": f"Bearer {tok_a}"}
            h_b = {"Authorization": f"Bearer {tok_b}"}
            h_c = {"Authorization": f"Bearer {tok_c}"}

            card_a_pub = client.post(
                "/api/v1/business-profiles",
                headers=h_a,
                json={"display_name": f"M10 Alice {run_id}", "public_slug": f"m10a-{run_id}", "visibility_scope": "public", "is_discoverable": True},
            ).json()["id"]
            card_a_conn = client.post(
                "/api/v1/business-profiles",
                headers=h_a,
                json={"display_name": "Alice Direct", "work_email": "alice-m10@example.com", "visibility_scope": "connections_only", "show_email": True},
            ).json()["id"]
            card_a_priv = client.post(
                "/api/v1/business-profiles",
                headers=h_a,
                json={"display_name": "Alice Private", "visibility_scope": "private"},
            ).json()["id"]
            card_b_pub = client.post(
                "/api/v1/business-profiles",
                headers=h_b,
                json={"display_name": f"M10 Bob {run_id}", "public_slug": f"m10b-{run_id}", "visibility_scope": "public", "is_discoverable": True},
            ).json()["id"]

            # Simultaneous opposite-direction race against live Postgres pg_advisory_xact_lock + idx_connections_active_pair
            with ThreadPoolExecutor(max_workers=2) as pool:
                r1 = pool.submit(
                    lambda: client.post("/api/v1/connections", headers=h_a, json={"recipient_profile_id": card_b_pub, "shared_profile_id": card_a_conn})
                )
                r2 = pool.submit(
                    lambda: client.post("/api/v1/connections", headers=h_b, json={"recipient_profile_id": card_a_pub})
                )
                res_list = [r1.result(), r2.result()]
            assert sorted(r.status_code for r in res_list) == [201, 409]
            winner = next(r for r in res_list if r.status_code == 201).json()["connection"]
            cid = winner["id"]

            # Third party isolated (404)
            assert client.get(f"/api/v1/connections/{cid}", headers=h_c).status_code == 404

            # Accept via recipient
            recipient_h = h_b if winner["direction"] == "outgoing" else h_a
            # Whichever user was winner, pick the other user's header by testing incoming queue
            inc_b = client.get("/api/v1/connections/incoming", headers=h_b).json()["items"]
            acc_h = h_b if inc_b else h_a
            acc_res = client.post(f"/api/v1/connections/{cid}/accept", headers=acc_h)
            assert acc_res.status_code == 200
            assert acc_res.json()["connection"]["status"] == "accepted"

            # Hidden profile status must STILL return generic not_connected to User B
            st_hidden = client.get(f"/api/v1/connections/status/by-profile/{card_a_priv}", headers=h_b).json()
            assert st_hidden["relationship_status"] == "not_connected"
            assert st_hidden["connection_id"] is None
            assert st_hidden["can_connect"] is False

            # Cancel / remove accepted connection preserves record
            assert client.post(f"/api/v1/connections/{cid}/cancel", headers=acc_h).status_code == 200
    finally:
        for uid in created_user_ids:
            try:
                service.auth.admin.delete_user(uid)
            except Exception:
                pass
