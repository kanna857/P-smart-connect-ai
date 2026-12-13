"""Pydantic schemas for digital business profiles, customization, and public view."""

from datetime import datetime
import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

CardTheme = Literal["navy", "electric_blue", "slate", "light"]
LayoutStyle = Literal["modern", "classic", "minimal"]
FontStyle = Literal["modern_sans", "classic_serif", "mono_tech"]

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,48}[a-z0-9]$")
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def _validate_optional_url(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if not _URL_RE.match(trimmed):
        raise ValueError("URL must start with http:// or https://")
    return trimmed


class BusinessProfileBase(BaseModel):
    profile_label: str = Field(default="Primary", min_length=1, max_length=60)
    display_name: str = Field(min_length=2, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    company_name: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    office_location: str | None = Field(default=None, max_length=200)
    work_email: EmailStr | None = None
    work_phone: str | None = Field(default=None, max_length=40)
    website_url: str | None = Field(default=None, max_length=300)
    linkedin_url: str | None = Field(default=None, max_length=300)
    bio: str | None = Field(default=None, max_length=500)
    is_default: bool = False

    public_slug: str | None = Field(default=None, min_length=4, max_length=50)
    is_public: bool = False
    card_theme: CardTheme = "navy"
    accent_color: str = "#2563EB"
    layout_style: LayoutStyle = "modern"
    font_style: FontStyle = "modern_sans"
    brand_tagline: str | None = Field(default=None, max_length=120)
    logo_url: str | None = Field(default=None, max_length=500)

    show_email: bool = True
    show_phone: bool = True
    show_website: bool = True
    show_linkedin: bool = True
    show_bio: bool = True
    show_company: bool = True
    allow_vcf_download: bool = True

    @field_validator("public_slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if not _SLUG_RE.match(normalized):
            raise ValueError(
                "Slug must be 4-50 characters using lowercase letters, numbers, and hyphens."
            )
        return normalized

    @field_validator("accent_color")
    @classmethod
    def validate_accent_color(cls, value: str) -> str:
        if not _HEX_RE.match(value.strip()):
            raise ValueError("Accent color must be a 6-digit hex color like #2563EB.")
        return value.strip().upper()

    @field_validator("website_url", "linkedin_url", "logo_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_optional_url(value)


class BusinessProfileCreateRequest(BusinessProfileBase):
    @model_validator(mode="after")
    def validate_public_requires_slug(self) -> "BusinessProfileCreateRequest":
        if self.is_public and not self.public_slug:
            raise ValueError("A public_slug is required when is_public is enabled.")
        return self


class BusinessProfileUpdateRequest(BaseModel):
    profile_label: str | None = Field(default=None, min_length=1, max_length=60)
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    company_name: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    office_location: str | None = Field(default=None, max_length=200)
    work_email: EmailStr | None = None
    work_phone: str | None = Field(default=None, max_length=40)
    website_url: str | None = Field(default=None, max_length=300)
    linkedin_url: str | None = Field(default=None, max_length=300)
    bio: str | None = Field(default=None, max_length=500)
    is_default: bool | None = None

    public_slug: str | None = Field(default=None, min_length=4, max_length=50)
    is_public: bool | None = None
    card_theme: CardTheme | None = None
    accent_color: str | None = None
    layout_style: LayoutStyle | None = None
    font_style: FontStyle | None = None
    brand_tagline: str | None = Field(default=None, max_length=120)
    logo_url: str | None = Field(default=None, max_length=500)

    show_email: bool | None = None
    show_phone: bool | None = None
    show_website: bool | None = None
    show_linkedin: bool | None = None
    show_bio: bool | None = None
    show_company: bool | None = None
    allow_vcf_download: bool | None = None

    @field_validator("public_slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        return BusinessProfileBase.validate_slug(value)

    @field_validator("accent_color")
    @classmethod
    def validate_accent_color(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return BusinessProfileBase.validate_accent_color(value)

    @field_validator("website_url", "linkedin_url", "logo_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return _validate_optional_url(value)


class BusinessProfileResponse(BusinessProfileBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime


class PublicBusinessProfileResponse(BaseModel):
    """Privacy-filtered public view of a business card (excludes user_id)."""

    id: str
    public_slug: str
    display_name: str
    job_title: str | None = None
    company_name: str | None = None
    department: str | None = None
    office_location: str | None = None
    work_email: str | None = None
    work_phone: str | None = None
    website_url: str | None = None
    linkedin_url: str | None = None
    bio: str | None = None
    card_theme: CardTheme = "navy"
    accent_color: str = "#2563EB"
    layout_style: LayoutStyle = "modern"
    font_style: FontStyle = "modern_sans"
    brand_tagline: str | None = None
    logo_url: str | None = None
    allow_vcf_download: bool = True
    updated_at: datetime
