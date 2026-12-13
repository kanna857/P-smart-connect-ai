"""Pydantic schemas for personal profiles, onboarding, networking & privacy settings."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

OnboardingStep = Literal["welcome", "profile", "business_card", "privacy", "completed"]
ProfileVisibility = Literal["private", "connections_only", "public"]

_DEFAULT_NOTIFICATION_PREFS: dict[str, bool] = {
    "connection_requests": True,
    "connection_accepted": True,
    "connection_rejected": False,
    "connection_removed": True,
    "profile_activity": True,
}


class PersonalProfileResponse(BaseModel):
    id: str
    user_id: str
    full_name: str | None = None
    avatar_url: str | None = None
    phone: str | None = None
    bio: str | None = None
    headline: str | None = None
    industry: str | None = None
    location: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[dict[str, Any]] = Field(default_factory=list)
    locale: str = "en"
    timezone: str = "UTC"
    device_contacts_consent: bool = False
    device_contacts_consent_at: datetime | None = None
    onboarding_completed: bool = False
    onboarding_step: OnboardingStep = "welcome"
    onboarding_completed_at: datetime | None = None
    marketing_opt_in: bool = False
    analytics_consent: bool = False
    profile_visibility_default: ProfileVisibility = "private"
    is_discoverable: bool = False
    notification_preferences: dict[str, bool] = Field(
        default_factory=lambda: dict(_DEFAULT_NOTIFICATION_PREFS)
    )
    created_at: datetime
    updated_at: datetime


class PersonalProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=500)
    headline: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=160)
    skills: list[str] | None = None
    experience: list[dict[str, Any]] | None = None
    locale: str | None = Field(default=None, min_length=2, max_length=16)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)
    is_discoverable: bool | None = None


class OnboardingUpdateRequest(BaseModel):
    onboarding_step: OnboardingStep
    onboarding_completed: bool = False
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    locale: str | None = Field(default=None, min_length=2, max_length=16)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)


class PrivacySettingsUpdateRequest(BaseModel):
    device_contacts_consent: bool | None = None
    marketing_opt_in: bool | None = None
    analytics_consent: bool | None = None
    profile_visibility_default: ProfileVisibility | None = None
    is_discoverable: bool | None = None
    notification_preferences: dict[str, bool] | None = None
