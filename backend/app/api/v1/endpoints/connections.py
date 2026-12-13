"""Authenticated Phase 4.2 endpoints for connection requests and mutual profile sharing."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.connection import (
    ConnectionAcceptRequest,
    ConnectionCreateRequest,
    ConnectionDetailResponse,
    ConnectionListResponse,
    ConnectionSharedProfileUpdateRequest,
    ProfileConnectionStatusResponse,
)
from app.services.connection_service import ConnectionService

router = APIRouter(prefix="/connections", tags=["Connections"])


def _get_connection_service(request: Request) -> ConnectionService:
    return request.app.state.connection_service


@router.get("/status/by-profile/{profile_id}", response_model=ProfileConnectionStatusResponse)
def get_connection_status_for_profile(
    profile_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ProfileConnectionStatusResponse:
    return _get_connection_service(request).get_status_for_profile(
        current_user, str(profile_id)
    )


@router.post("", response_model=ConnectionDetailResponse, status_code=201)
def send_connection_request(
    payload: ConnectionCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    return _get_connection_service(request).send_request(current_user, payload)


@router.get("/incoming", response_model=ConnectionListResponse)
def list_incoming_connection_requests(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionListResponse:
    return _get_connection_service(request).list_connections(
        current_user, box="incoming", query=q, limit=limit, offset=offset
    )


@router.get("/outgoing", response_model=ConnectionListResponse)
def list_outgoing_connection_requests(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionListResponse:
    return _get_connection_service(request).list_connections(
        current_user, box="outgoing", query=q, limit=limit, offset=offset
    )


@router.get("", response_model=ConnectionListResponse)
def list_accepted_connections(
    request: Request,
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionListResponse:
    return _get_connection_service(request).list_connections(
        current_user, box="accepted", query=q, limit=limit, offset=offset
    )


@router.get("/{connection_id}", response_model=ConnectionDetailResponse)
def get_connection_detail(
    connection_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    return _get_connection_service(request).get_detail(current_user, str(connection_id))


@router.post("/{connection_id}/accept", response_model=ConnectionDetailResponse)
def accept_connection_request(
    connection_id: UUID,
    request: Request,
    payload: ConnectionAcceptRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    shared_id = (
        str(payload.shared_profile_id)
        if payload and payload.shared_profile_id is not None
        else None
    )
    return _get_connection_service(request).accept_request(
        current_user, str(connection_id), shared_profile_id=shared_id
    )


@router.post("/{connection_id}/reject", response_model=ConnectionDetailResponse)
def reject_connection_request(
    connection_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    return _get_connection_service(request).reject_request(
        current_user, str(connection_id)
    )


@router.post("/{connection_id}/cancel", response_model=ConnectionDetailResponse)
def cancel_connection_or_request(
    connection_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    return _get_connection_service(request).cancel_connection(
        current_user, str(connection_id)
    )


@router.patch("/{connection_id}/shared-profile", response_model=ConnectionDetailResponse)
def update_connection_shared_profile(
    connection_id: UUID,
    payload: ConnectionSharedProfileUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ConnectionDetailResponse:
    shared_id = str(payload.shared_profile_id) if payload.shared_profile_id else None
    return _get_connection_service(request).update_shared_profile(
        current_user, str(connection_id), shared_profile_id=shared_id
    )
