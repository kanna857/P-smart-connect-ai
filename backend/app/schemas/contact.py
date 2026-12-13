"""Pydantic schemas for Phase 3.3 saved contacts, duplicate checking, merging & VCF export."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ContactSource = Literal["card_scan", "manual_entry", "exchange"]
DuplicateAction = Literal["check", "create_new", "update_existing", "merge_existing"]


class SavedContactCreateRequest(BaseModel):
    """Payload for confirming & saving a verified contact into SmartConnect AI."""

    extracted_contact_id: str | None = None
    scanned_card_id: str | None = None
    full_name: str = Field(min_length=1, max_length=160)
    first_name: str | None = Field(default=None, max_length=80)
    last_name: str | None = Field(default=None, max_length=80)
    job_title: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    company_tagline: str | None = Field(default=None, max_length=240)
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = Field(default=None, max_length=400)
    linkedin_url: str | None = Field(default=None, max_length=300)
    social_links: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=2000)
    tags: list[str] = Field(default_factory=list)
    source: ContactSource = "card_scan"
    native_contact_id: str | None = Field(default=None, max_length=120)
    confirmed_uncertain_fields: list[str] = Field(default_factory=list)
    duplicate_action: DuplicateAction = "check"
    target_contact_id: str | None = None
    merge_fields: list[str] = Field(default_factory=list)
    is_favorite: bool = False
    share_email_in_vcf: bool = True
    share_phone_in_vcf: bool = True
    share_company_in_vcf: bool = True
    share_address_in_vcf: bool = True
    share_notes_in_vcf: bool = False


class SavedContactUpdateRequest(BaseModel):
    """Editable fields on an owned saved contact."""

    full_name: str | None = Field(default=None, min_length=1, max_length=160)
    first_name: str | None = Field(default=None, max_length=80)
    last_name: str | None = Field(default=None, max_length=80)
    job_title: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    company_tagline: str | None = Field(default=None, max_length=240)
    emails: list[str] | None = None
    phones: list[str] | None = None
    websites: list[str] | None = None
    address: str | None = Field(default=None, max_length=400)
    linkedin_url: str | None = Field(default=None, max_length=300)
    social_links: list[str] | None = None
    notes: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = None
    native_contact_id: str | None = Field(default=None, max_length=120)
    is_favorite: bool | None = None
    share_email_in_vcf: bool | None = None
    share_phone_in_vcf: bool | None = None
    share_company_in_vcf: bool | None = None
    share_address_in_vcf: bool | None = None
    share_notes_in_vcf: bool | None = None


class SavedContactResponse(BaseModel):
    """Persisted user-owned contact record."""

    id: str
    user_id: str
    extracted_contact_id: str | None = None
    scanned_card_id: str | None = None
    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    job_title: str | None = None
    company_name: str | None = None
    company_tagline: str | None = None
    primary_email: str | None = None
    primary_phone: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    normalized_emails: list[str] = Field(default_factory=list)
    normalized_phones: list[str] = Field(default_factory=list)
    website_url: str | None = None
    websites: list[str] = Field(default_factory=list)
    address: str | None = None
    linkedin_url: str | None = None
    social_links: list[str] = Field(default_factory=list)
    notes: str | None = None
    tags: list[str] = Field(default_factory=list)
    source: ContactSource = "card_scan"
    native_contact_id: str | None = None
    confirmed_fields: dict[str, Any] = Field(default_factory=dict)
    share_email_in_vcf: bool = True
    share_phone_in_vcf: bool = True
    share_company_in_vcf: bool = True
    share_address_in_vcf: bool = True
    share_notes_in_vcf: bool = False
    is_favorite: bool = False
    has_front_image: bool = False
    has_back_image: bool = False
    created_at: datetime
    updated_at: datetime


class DuplicateCheckRequest(BaseModel):
    """Fields evaluated to find possible duplicate saved contacts."""

    full_name: str | None = None
    company_name: str | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    exclude_contact_id: str | None = None


class DuplicateMatchItem(BaseModel):
    """Candidate duplicate contact and matching field reasons."""

    contact: SavedContactResponse
    match_reasons: list[str] = Field(default_factory=list)
    score: float


class DuplicateCheckResponse(BaseModel):
    """Duplicate detection result returned before contact saving."""

    has_duplicates: bool
    matches: list[DuplicateMatchItem] = Field(default_factory=list)
