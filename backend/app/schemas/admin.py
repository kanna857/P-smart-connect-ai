"""Pydantic schemas for role-protected admin operations."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

UserRole = Literal["user", "admin"]
AccountStatus = Literal["active", "suspended", "deleted"]


class AdminUserSummary(BaseModel):
    id: str
    email: str | None = None
    role: UserRole
    account_status: AccountStatus
    full_name: str | None = None
    onboarding_completed: bool = False
    business_profile_count: int = 0
    created_at: datetime
    updated_at: datetime


class AdminUserUpdateRequest(BaseModel):
    role: UserRole | None = None
    account_status: AccountStatus | None = None


class AdminOverviewResponse(BaseModel):
    total_users: int
    active_users: int
    total_business_profiles: int
    public_business_profiles: int
