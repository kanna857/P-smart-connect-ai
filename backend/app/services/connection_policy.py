"""Independent backend authorization & state-transition guards for connections.

Even if a privileged service_role client is used for connection operations, callers
MUST pass actor_id and verify every participant ownership rule, profile-sharing rule,
and lifecycle transition independently of PostgreSQL RLS.
"""

from typing import Literal

from app.core.errors import BadRequestError, ConflictError, ForbiddenError

ConnectionStatus = Literal["pending", "accepted", "rejected", "cancelled"]


def validate_connection_create(
    *,
    actor_id: str,
    requester_id: str,
    recipient_id: str,
    shared_profile_id: str | None = None,
    shared_profile_owner_id: str | None = None,
    recipient_shared_profile_id: str | None = None,
    is_blocked: bool = False,
) -> None:
    """Validate authorization and field invariants before inserting a connection row."""
    if actor_id != requester_id:
        raise ForbiddenError(
            "Only the authenticated requester can initiate a connection request.",
            code="CONNECTION_ACTOR_MISMATCH",
        )
    if requester_id == recipient_id:
        raise BadRequestError(
            "Cannot send a connection request to yourself.",
            code="CONNECTION_SELF_FORBIDDEN",
        )
    if recipient_shared_profile_id is not None:
        raise ForbiddenError(
            "Requester cannot select a recipient's shared business profile.",
            code="RECIPIENT_PROFILE_FORBIDDEN",
        )
    if is_blocked:
        raise ForbiddenError(
            "Connection request blocked by user safety settings.",
            code="CONNECTION_BLOCKED",
        )
    if shared_profile_id is not None and shared_profile_owner_id != requester_id:
        raise ForbiddenError(
            "Shared business profile must belong to the requester.",
            code="PROFILE_OWNERSHIP_REQUIRED",
        )


def validate_connection_update(
    *,
    actor_id: str,
    requester_id: str,
    recipient_id: str,
    current_status: ConnectionStatus,
    next_status: ConnectionStatus | None = None,
    current_shared_profile_id: str | None = None,
    next_shared_profile_id: str | None = None,
    shared_profile_owner_id: str | None = None,
    current_recipient_shared_profile_id: str | None = None,
    next_recipient_shared_profile_id: str | None = None,
    recipient_shared_profile_owner_id: str | None = None,
    current_note: str | None = None,
    next_note: str | None = None,
    is_blocked: bool = False,
) -> None:
    """Independently enforce participant field ownership and state machine transitions."""
    if actor_id not in (requester_id, recipient_id):
        raise ForbiddenError(
            "Only participants in this connection may modify it.",
            code="CONNECTION_NOT_PARTICIPANT",
        )
    if is_blocked:
        raise ForbiddenError(
            "Cannot modify connection while a user block exists.",
            code="CONNECTION_BLOCKED",
        )
    if current_status in ("rejected", "cancelled"):
        raise ConflictError(
            "Closed connection records are immutable; create a new request instead.",
            code="CONNECTION_CLOSED_IMMUTABLE",
        )

    if next_shared_profile_id != current_shared_profile_id:
        if actor_id != requester_id:
            raise ForbiddenError(
                "Only the requester can modify shared_profile_id.",
                code="REQUESTER_PROFILE_PROTECTED",
            )
        if next_shared_profile_id is not None and shared_profile_owner_id != requester_id:
            raise ForbiddenError(
                "shared_profile_id must belong to requester_id.",
                code="PROFILE_OWNERSHIP_REQUIRED",
            )

    if next_recipient_shared_profile_id != current_recipient_shared_profile_id:
        if actor_id != recipient_id:
            raise ForbiddenError(
                "Only the recipient can modify recipient_shared_profile_id.",
                code="RECIPIENT_PROFILE_PROTECTED",
            )
        if (
            next_recipient_shared_profile_id is not None
            and recipient_shared_profile_owner_id != recipient_id
        ):
            raise ForbiddenError(
                "recipient_shared_profile_id must belong to recipient_id.",
                code="PROFILE_OWNERSHIP_REQUIRED",
            )

    if next_note != current_note:
        if actor_id != requester_id or current_status != "pending":
            raise ForbiddenError(
                "Only the requester may modify the request note while pending.",
                code="CONNECTION_NOTE_PROTECTED",
            )

    target_status = next_status or current_status
    if target_status == current_status:
        return

    if current_status == "pending" and target_status in ("accepted", "rejected"):
        if actor_id != recipient_id:
            raise ForbiddenError(
                "Only the recipient can accept or reject a pending request.",
                code="RECIPIENT_ACTION_REQUIRED",
            )
        return

    if current_status == "pending" and target_status == "cancelled":
        if actor_id != requester_id:
            raise ForbiddenError(
                "Only the requester can cancel a pending request.",
                code="REQUESTER_ACTION_REQUIRED",
            )
        return

    if current_status == "accepted" and target_status == "cancelled":
        return

    raise BadRequestError(
        f"Invalid connection transition from '{current_status}' to '{target_status}'.",
        code="INVALID_CONNECTION_TRANSITION",
    )


def assert_connection_hard_delete_forbidden() -> None:
    """Explicitly reject hard-deletion of connection records; callers must use 'cancelled'."""
    raise ForbiddenError(
        "Direct deletion of connections is prohibited; transition status to 'cancelled'.",
        code="CONNECTION_DELETE_FORBIDDEN",
    )
