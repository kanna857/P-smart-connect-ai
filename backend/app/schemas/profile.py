"""Pydantic schemas for personal profiles, onboarding, and privacy settings."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

OnboardingStep = Literal["welcome", "profile", "business_card", "privacy", "completed"]
ProfileVisibility = Literal["private", "public"]


class PersonalProfileResponse(BaseModel):
    id: str
    user_id: str
    full_name: str | None = None
    avatar_url: str | None = None
    phone: str | None = None
    bio: str | None = None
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
    created_at: datetime
    updated_at: datetime


class PersonalProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=500)
    locale: str | None = Field(default=None, min_length=2, max_length=16)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)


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
