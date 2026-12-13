"""Service layer for Phase 4.2 connection requests and mutual profile sharing.

Security invariants:
- Uses ONLY JWT-scoped `provider.get_user_client(user.access_token)` (NEVER `service_role`).
- Acting `user.id` comes exclusively from verified `AuthenticatedUser` (Supabase JWT).
- Enforces `connection_policy.py` validation alongside atomic Migration 010 RPCs and
  Migration 009 PostgreSQL RLS/triggers.
- Never hard-deletes connection rows or exposes unshared/private profile fields.
"""

from typing import Any

from app.core.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.core.security import AuthenticatedUser
from app.database.supabase_client import SupabaseClientProvider
from app.schemas.business_profile import (
    BusinessProfileResponse,
    PublicBusinessProfileResponse,
)
from app.schemas.connection import (
    ConnectionBox,
    ConnectionCreateRequest,
    ConnectionDetailResponse,
    ConnectionListResponse,
    ConnectionSummaryItem,
    ProfileConnectionStatusResponse,
)
from app.services.connection_policy import (
    ConnectionStatus,
    validate_connection_create,
    validate_connection_update,
)

_SHAREABLE_SCOPES = ("public", "connections_only")


def _raise_mapped_rpc_error(exc: Exception, default_message: str) -> None:
    msg = str(exc)
    upper = msg.upper()
    if (
        "TARGET_NOT_FOUND" in upper
        or "CONNECTION_NOT_FOUND" in upper
    ):
        raise NotFoundError(_extract_detail(msg, "Record not found.")) from exc
    if (
        "ALREADY_CONNECTED" in upper
        or "REQUEST_ALREADY_SENT" in upper
        or "INCOMING_REQUEST_EXISTS" in upper
        or "CONNECTION_CLOSED" in upper
        or "IDX_CONNECTIONS_ACTIVE_PAIR" in upper
        or "DUPLICATE KEY" in upper
        or "UNIQUE CONSTRAINT" in upper
        or "23505" in upper
    ):
        raise ConflictError(
            _extract_detail(msg, "Conflicting connection state."),
            code="CONNECTION_CONFLICT",
        ) from exc
    if (
        "CONNECTION_BLOCKED" in upper
        or "RECIPIENT_ONLY" in upper
        or "REQUESTER_ONLY" in upper
        or "PROFILE_OWNERSHIP_REQUIRED" in upper
        or "ONLY THE AUTHENTICATED" in upper
    ):
        raise ForbiddenError(
            _extract_detail(msg, "You are not authorized for this connection action."),
            code="CONNECTION_FORBIDDEN",
        ) from exc
    if (
        "SELF_CONNECTION_FORBIDDEN" in upper
        or "TARGET_NOT_ELIGIBLE" in upper
        or "INVALID_ACTION" in upper
        or "INVALID_TRANSITION" in upper
        or "PROFILE_NOT_SHAREABLE" in upper
        or "ACCEPT_FIRST" in upper
    ):
        raise BadRequestError(
            _extract_detail(msg, default_message),
            code="CONNECTION_BAD_REQUEST",
        ) from exc
    raise AppError(default_message, status_code=400, code="CONNECTION_ERROR") from exc


def _extract_detail(raw: str, fallback: str) -> str:
    # PostgREST wraps Postgres RAISE EXCEPTION strings inside dict/message payloads
    for marker in (
        "TARGET_NOT_FOUND:",
        "CONNECTION_NOT_FOUND:",
        "SELF_CONNECTION_FORBIDDEN:",
        "TARGET_NOT_ELIGIBLE:",
        "CONNECTION_BLOCKED:",
        "PROFILE_OWNERSHIP_REQUIRED:",
        "PROFILE_NOT_SHAREABLE:",
        "ALREADY_CONNECTED:",
        "REQUEST_ALREADY_SENT:",
        "INCOMING_REQUEST_EXISTS:",
        "CONNECTION_CLOSED:",
        "RECIPIENT_ONLY:",
        "REQUESTER_ONLY:",
        "INVALID_ACTION:",
        "INVALID_TRANSITION:",
        "ACCEPT_FIRST:",
    ):
        if marker in raw:
            tail = raw.split(marker, 1)[1]
            # Strip trailing serialized JSON/quote fragments cleanly
            for stop in ("',", '",', "'}", '"}', "\\n"):
                if stop in tail:
                    tail = tail.split(stop, 1)[0]
            clean = tail.strip(" '\"")
            if clean:
                return clean
    return fallback


def _extract_single_row(res: Any) -> dict[str, Any] | None:
    data = getattr(res, "data", None)
    if isinstance(data, list):
        return data[0] if data and isinstance(data[0], dict) else None
    if isinstance(data, dict):
        return data
    return None


def _to_summary(row: dict[str, Any]) -> ConnectionSummaryItem:
    clean = {k: v for k, v in row.items() if k in ConnectionSummaryItem.model_fields}
    return ConnectionSummaryItem(**clean)


class ConnectionService:
    """Manages connection invitations, status transitions, and mutual profile sharing."""

    def __init__(self, provider: SupabaseClientProvider) -> None:
        self._provider = provider

    def _validate_my_shareable_profile(
        self, client: Any, user_id: str, profile_id: str | None
    ) -> str | None:
        """Verify profile exists, is owned by user_id, and is public or connections_only."""
        if profile_id is None:
            return None
        res = (
            client.table("business_profiles")
            .select("id, user_id, visibility_scope, is_public")
            .eq("id", profile_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows:
            raise ForbiddenError(
                "Shared business profile must belong to the authenticated user.",
                code="PROFILE_OWNERSHIP_REQUIRED",
            )
        row = rows[0]
        scope = row.get("visibility_scope") or ("public" if row.get("is_public") else "private")
        if scope not in _SHAREABLE_SCOPES:
            raise BadRequestError(
                "Set your card visibility to Connections Only or Public before sharing it.",
                code="PROFILE_NOT_SHAREABLE",
            )
        return str(row["user_id"])

    def _hydrate_detail(
        self, client: Any, user: AuthenticatedUser, row: dict[str, Any]
    ) -> ConnectionDetailResponse:
        summary = _to_summary(row)
        peer_profile: PublicBusinessProfileResponse | None = None
        if summary.peer_shared_profile_id:
            rpc_res = client.rpc(
                "get_connection_visible_profile",
                {"p_profile_id": summary.peer_shared_profile_id},
            ).execute()
            p_rows = [r for r in (getattr(rpc_res, "data", None) or []) if isinstance(r, dict)]
            if p_rows:
                clean_peer = {
                    k: v
                    for k, v in p_rows[0].items()
                    if k in PublicBusinessProfileResponse.model_fields
                }
                peer_profile = PublicBusinessProfileResponse(**clean_peer)

        my_profile: BusinessProfileResponse | None = None
        if summary.my_shared_profile_id:
            bp_res = (
                client.table("business_profiles")
                .select("*")
                .eq("id", summary.my_shared_profile_id)
                .eq("user_id", user.id)
                .limit(1)
                .execute()
            )
            bp_rows = getattr(bp_res, "data", None) or []
            if bp_rows and isinstance(bp_rows[0], dict):
                my_profile = BusinessProfileResponse(**bp_rows[0])

        return ConnectionDetailResponse(
            connection=summary,
            peer_shared_profile=peer_profile,
            my_shared_profile=my_profile,
        )

    def get_status_for_profile(
        self, user: AuthenticatedUser, profile_id: str
    ) -> ProfileConnectionStatusResponse:
        client = self._provider.get_user_client(user.access_token)
        try:
            res = client.rpc(
                "get_profile_connection_status", {"p_profile_id": profile_id}
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to retrieve relationship status.")
            raise

        row = _extract_single_row(res)
        if not row:
            return ProfileConnectionStatusResponse(profile_id=profile_id)
        clean = {
            k: v for k, v in row.items() if k in ProfileConnectionStatusResponse.model_fields
        }
        return ProfileConnectionStatusResponse(**clean)

    def send_request(
        self, user: AuthenticatedUser, payload: ConnectionCreateRequest
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        shared_id = str(payload.shared_profile_id) if payload.shared_profile_id else None
        shared_owner = self._validate_my_shareable_profile(client, user.id, shared_id)

        # Defense-in-depth policy guard before DB write (using placeholder distinct recipient
        # until RPC resolves profile owner; RPC re-validates self/eligibility/block atomically).
        validate_connection_create(
            actor_id=user.id,
            requester_id=user.id,
            recipient_id="__pending_rpc_resolution__",
            shared_profile_id=shared_id,
            shared_profile_owner_id=shared_owner,
            recipient_shared_profile_id=None,
            is_blocked=False,
        )

        try:
            res = client.rpc(
                "send_connection_request",
                {
                    "p_recipient_profile_id": str(payload.recipient_profile_id),
                    "p_shared_profile_id": shared_id,
                    "p_note": payload.note,
                },
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to send connection request.")
            raise

        row = _extract_single_row(res)
        if not row:
            raise BadRequestError("Unable to create connection request.")
        return self._hydrate_detail(client, user, row)

    def list_connections(
        self,
        user: AuthenticatedUser,
        *,
        box: ConnectionBox = "accepted",
        query: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> ConnectionListResponse:
        client = self._provider.get_user_client(user.access_token)
        safe_limit = max(1, min(limit, 50))
        safe_offset = max(0, offset)
        res = client.rpc(
            "list_my_connections",
            {
                "p_box": box,
                "p_query": query.strip() if query and query.strip() else None,
                "p_limit": safe_limit,
                "p_offset": safe_offset,
            },
        ).execute()
        rows = [r for r in (getattr(res, "data", None) or []) if isinstance(r, dict)]
        total_count = int(rows[0].get("total_count") or len(rows)) if rows else 0
        items = [_to_summary(row) for row in rows]
        return ConnectionListResponse(
            items=items,
            total_count=total_count,
            limit=safe_limit,
            offset=safe_offset,
            has_more=(safe_offset + len(items)) < total_count,
        )

    def get_detail(
        self, user: AuthenticatedUser, connection_id: str
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        res = client.rpc(
            "get_connection_detail", {"p_connection_id": connection_id}
        ).execute()
        row = _extract_single_row(res)
        if not row:
            raise NotFoundError("Connection not found.")
        return self._hydrate_detail(client, user, row)

    def _get_owned_connection_row_for_policy(
        self, client: Any, user: AuthenticatedUser, connection_id: str
    ) -> dict[str, Any]:
        """Fetch caller-scoped connection metadata via user_client (RLS participant-only)."""
        res = (
            client.table("connections")
            .select(
                "id, requester_id, recipient_id, status, shared_profile_id, "
                "recipient_shared_profile_id, note"
            )
            .eq("id", connection_id)
            .limit(1)
            .execute()
        )
        rows = getattr(res, "data", None) or []
        if not rows or not isinstance(rows[0], dict):
            raise NotFoundError("Connection not found.")
        return rows[0]

    def accept_request(
        self,
        user: AuthenticatedUser,
        connection_id: str,
        shared_profile_id: str | None = None,
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        shared_owner = self._validate_my_shareable_profile(client, user.id, shared_profile_id)
        conn = self._get_owned_connection_row_for_policy(client, user, connection_id)

        validate_connection_update(
            actor_id=user.id,
            requester_id=str(conn["requester_id"]),
            recipient_id=str(conn["recipient_id"]),
            current_status=conn["status"],
            next_status="accepted",
            current_shared_profile_id=conn.get("shared_profile_id"),
            next_shared_profile_id=conn.get("shared_profile_id"),
            current_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            next_recipient_shared_profile_id=(
                shared_profile_id
                if shared_profile_id is not None
                else conn.get("recipient_shared_profile_id")
            ),
            recipient_shared_profile_owner_id=shared_owner,
            current_note=conn.get("note"),
            next_note=conn.get("note"),
        )

        try:
            res = client.rpc(
                "transition_connection_status",
                {
                    "p_connection_id": connection_id,
                    "p_action": "accept",
                    "p_shared_profile_id": shared_profile_id,
                },
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to accept connection request.")
            raise

        row = _extract_single_row(res)
        if not row:
            raise NotFoundError("Connection not found.")
        return self._hydrate_detail(client, user, row)

    def reject_request(
        self, user: AuthenticatedUser, connection_id: str
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        conn = self._get_owned_connection_row_for_policy(client, user, connection_id)

        validate_connection_update(
            actor_id=user.id,
            requester_id=str(conn["requester_id"]),
            recipient_id=str(conn["recipient_id"]),
            current_status=conn["status"],
            next_status="rejected",
            current_shared_profile_id=conn.get("shared_profile_id"),
            next_shared_profile_id=conn.get("shared_profile_id"),
            current_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            next_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            current_note=conn.get("note"),
            next_note=conn.get("note"),
        )

        try:
            res = client.rpc(
                "transition_connection_status",
                {
                    "p_connection_id": connection_id,
                    "p_action": "reject",
                    "p_shared_profile_id": None,
                },
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to reject connection request.")
            raise

        row = _extract_single_row(res)
        if not row:
            raise NotFoundError("Connection not found.")
        return self._hydrate_detail(client, user, row)

    def cancel_connection(
        self, user: AuthenticatedUser, connection_id: str
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        conn = self._get_owned_connection_row_for_policy(client, user, connection_id)

        validate_connection_update(
            actor_id=user.id,
            requester_id=str(conn["requester_id"]),
            recipient_id=str(conn["recipient_id"]),
            current_status=conn["status"],
            next_status="cancelled",
            current_shared_profile_id=conn.get("shared_profile_id"),
            next_shared_profile_id=conn.get("shared_profile_id"),
            current_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            next_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            current_note=conn.get("note"),
            next_note=conn.get("note"),
        )

        try:
            res = client.rpc(
                "transition_connection_status",
                {
                    "p_connection_id": connection_id,
                    "p_action": "cancel",
                    "p_shared_profile_id": None,
                },
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to cancel connection.")
            raise

        row = _extract_single_row(res)
        if not row:
            raise NotFoundError("Connection not found.")
        return self._hydrate_detail(client, user, row)

    def update_shared_profile(
        self,
        user: AuthenticatedUser,
        connection_id: str,
        shared_profile_id: str | None,
    ) -> ConnectionDetailResponse:
        client = self._provider.get_user_client(user.access_token)
        shared_owner = self._validate_my_shareable_profile(client, user.id, shared_profile_id)
        conn = self._get_owned_connection_row_for_policy(client, user, connection_id)

        req_id = str(conn["requester_id"])
        rec_id = str(conn["recipient_id"])
        status_val: ConnectionStatus = conn["status"]

        if user.id == rec_id and status_val != "accepted":
            raise BadRequestError(
                "Accept the connection request before sharing your profile.",
                code="ACCEPT_FIRST",
            )

        validate_connection_update(
            actor_id=user.id,
            requester_id=req_id,
            recipient_id=rec_id,
            current_status=status_val,
            next_status=status_val,
            current_shared_profile_id=conn.get("shared_profile_id"),
            next_shared_profile_id=(
                shared_profile_id if user.id == req_id else conn.get("shared_profile_id")
            ),
            shared_profile_owner_id=shared_owner if user.id == req_id else None,
            current_recipient_shared_profile_id=conn.get("recipient_shared_profile_id"),
            next_recipient_shared_profile_id=(
                shared_profile_id
                if user.id == rec_id
                else conn.get("recipient_shared_profile_id")
            ),
            recipient_shared_profile_owner_id=shared_owner if user.id == rec_id else None,
            current_note=conn.get("note"),
            next_note=conn.get("note"),
        )

        try:
            res = client.rpc(
                "update_connection_shared_profile",
                {
                    "p_connection_id": connection_id,
                    "p_shared_profile_id": shared_profile_id,
                },
            ).execute()
        except Exception as exc:
            _raise_mapped_rpc_error(exc, "Unable to update shared profile.")
            raise

        row = _extract_single_row(res)
        if not row:
            raise NotFoundError("Connection not found.")
        return self._hydrate_detail(client, user, row)
