"""Pydantic schemas for Phase 3.3 & 3.5 saved contacts, enrichment, tags & interaction history."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ContactSource = Literal["card_scan", "manual_entry", "exchange"]
DuplicateAction = Literal["check", "create_new", "update_existing", "merge_existing"]
ContactCategory = Literal[
    "Clients",
    "Investors",
    "Developers",
    "Colleagues",
    "Suppliers",
    "Friends",
]
CONTACT_CATEGORIES: tuple[ContactCategory, ...] = (
    "Clients",
    "Investors",
    "Developers",
    "Colleagues",
    "Suppliers",
    "Friends",
)
ContactSortBy = Literal["recent", "alphabetical_asc", "alphabetical_desc", "updated"]
InteractionType = Literal[
    "meeting",
    "call",
    "email",
    "conference",
    "coffee",
    "follow_up",
    "other",
]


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
    category: ContactCategory | None = None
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
    enrichment_metadata: dict[str, Any] = Field(default_factory=dict)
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
    category: ContactCategory | None = None
    emails: list[str] | None = None
    phones: list[str] | None = None
    websites: list[str] | None = None
    address: str | None = Field(default=None, max_length=400)
    linkedin_url: str | None = Field(default=None, max_length=300)
    social_links: list[str] | None = None
    notes: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = None
    native_contact_id: str | None = Field(default=None, max_length=120)
    enrichment_metadata: dict[str, Any] | None = None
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
    category: ContactCategory | None = None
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
    enrichment_metadata: dict[str, Any] = Field(default_factory=dict)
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
    match_details: list[str] = Field(default_factory=list)
    score: float


class DuplicateCheckResponse(BaseModel):
    """Duplicate detection result returned before contact saving."""

    has_duplicates: bool
    matches: list[DuplicateMatchItem] = Field(default_factory=list)


class ContactEnrichmentRequest(BaseModel):
    """Input facts submitted to organize & enrich without inventing missing values."""

    contact_id: str | None = None
    full_name: str | None = Field(default=None, max_length=160)
    job_title: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    company_tagline: str | None = Field(default=None, max_length=240)
    category: ContactCategory | None = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = Field(default=None, max_length=400)
    linkedin_url: str | None = Field(default=None, max_length=300)
    social_links: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=2000)


class EnrichmentFactItem(BaseModel):
    """Verified input fact present before AI enrichment suggestions."""

    field: str
    label: str
    value: Any
    source: Literal["extracted_or_user"] = "extracted_or_user"


class EnrichmentSuggestionItem(BaseModel):
    """AI-generated suggestion derived strictly from verified facts (requires confirmation)."""

    id: str
    field: str
    label: str
    current_value: Any = None
    suggested_value: Any
    rationale: str
    suggestion_type: Literal["formatting", "classification", "categorization"]
    confidence: Literal["high", "medium"]
    requires_confirmation: bool = True


class ContactEnrichmentResponse(BaseModel):
    """Structured separation between verified facts and confirmable AI suggestions."""

    provider: str
    facts: list[EnrichmentFactItem] = Field(default_factory=list)
    suggestions: list[EnrichmentSuggestionItem] = Field(default_factory=list)
    suggested_category: ContactCategory | None = None
    suggested_tags: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    requires_user_confirmation: bool = True


class FacetCountItem(BaseModel):
    """Category or custom tag with matching contact count."""

    name: str
    count: int


class ContactFacetsResponse(BaseModel):
    """Available categories and custom tags for filtering."""

    predefined_categories: list[FacetCountItem] = Field(default_factory=list)
    custom_tags: list[FacetCountItem] = Field(default_factory=list)
    total_contacts: int = 0


class ContactInteractionCreateRequest(BaseModel):
    """Payload to record a meeting or professional interaction with an owned contact."""

    interaction_type: InteractionType = "meeting"
    interaction_date: datetime | None = None
    location: str | None = Field(default=None, max_length=240)
    notes: str = Field(default="", max_length=2000)


class ContactInteractionUpdateRequest(BaseModel):
    """Editable fields on an owned contact interaction."""

    interaction_type: InteractionType | None = None
    interaction_date: datetime | None = None
    location: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=2000)


class ContactInteractionResponse(BaseModel):
    """Owner-private meeting/interaction record."""

    id: str
    user_id: str
    contact_id: str
    interaction_type: InteractionType
    interaction_date: datetime
    location: str | None = None
    notes: str = ""
    created_at: datetime
    updated_at: datetime
