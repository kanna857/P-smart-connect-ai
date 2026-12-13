"""Pydantic schemas for Phase 4.2 connection requests and mutual profile sharing."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.business_profile import (
    BusinessProfileResponse,
    PublicBusinessProfileResponse,
)

RawConnectionStatus = Literal["pending", "accepted", "rejected", "cancelled"]
RelationshipStatus = Literal[
    "not_connected",
    "request_sent",
    "request_received",
    "connected",
    "request_rejected",
    "request_cancelled",
]
ConnectionDirection = Literal["incoming", "outgoing"]
ConnectionBox = Literal["incoming", "outgoing", "accepted", "all"]


class ConnectionCreateRequest(BaseModel):
    """Request payload to send a connection invitation to an eligible discoverable profile.

    Forged `user_id` or `requester_id` properties are ignored cleanly; the acting
    requester identity is derived exclusively from the verified Supabase JWT.
    """

    model_config = ConfigDict(extra="ignore")

    recipient_profile_id: UUID
    shared_profile_id: UUID | None = None
    note: str | None = Field(default=None, max_length=300)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        return trimmed or None


class ConnectionAcceptRequest(BaseModel):
    """Optional shared business profile attached when accepting an incoming request."""

    model_config = ConfigDict(extra="ignore")

    shared_profile_id: UUID | None = None


class ConnectionSharedProfileUpdateRequest(BaseModel):
    """Payload allowing an authenticated participant to choose or clear their own shared profile."""

    model_config = ConfigDict(extra="ignore")

    shared_profile_id: UUID | None = None


class ProfileConnectionStatusResponse(BaseModel):
    """Current authenticated relationship state relative to a discoverable profile."""

    profile_id: str
    connection_id: str | None = None
    relationship_status: RelationshipStatus = "not_connected"
    raw_status: RawConnectionStatus | None = None
    direction: ConnectionDirection | None = None
    can_connect: bool = False


class ConnectionSummaryItem(BaseModel):
    """Privacy-masked connection list/card item (never exposes raw peer user_id or private fields)."""

    id: str
    status: RawConnectionStatus
    relationship_status: RelationshipStatus
    direction: ConnectionDirection
    note: str | None = None
    my_shared_profile_id: str | None = None
    peer_shared_profile_id: str | None = None
    peer_discover_profile_id: str | None = None
    peer_display_name: str
    peer_headline: str | None = None
    peer_job_title: str | None = None
    peer_company_name: str | None = None
    peer_industry: str | None = None
    peer_avatar_url: str | None = None
    responded_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ConnectionListResponse(BaseModel):
    """Paginated connection list response."""

    items: list[ConnectionSummaryItem] = Field(default_factory=list)
    total_count: int = 0
    limit: int = 20
    offset: int = 0
    has_more: bool = False


class ConnectionDetailResponse(BaseModel):
    """Full participant-authorized connection detail including privacy-masked shared cards."""

    connection: ConnectionSummaryItem
    peer_shared_profile: PublicBusinessProfileResponse | None = None
    my_shared_profile: BusinessProfileResponse | None = None
