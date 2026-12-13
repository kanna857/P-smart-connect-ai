"""Zero-fabrication AI Contact Enrichment service (Phase 3.5).

Organizes verified contact details into structured fields and generates
reviewable suggestions strictly derived from supplied facts.
"""

import re
from typing import Any
from urllib.parse import urlparse

from app.schemas.contact import (
    CONTACT_CATEGORIES,
    ContactCategory,
    ContactEnrichmentRequest,
    ContactEnrichmentResponse,
    EnrichmentFactItem,
    EnrichmentSuggestionItem,
)

_SOCIAL_DOMAINS = (
    "github.com",
    "x.com",
    "twitter.com",
    "instagram.com",
    "facebook.com",
    "youtube.com",
    "medium.com",
    "behance.net",
    "dribbble.com",
)

_CATEGORY_KEYWORDS: dict[ContactCategory, tuple[str, ...]] = {
    "Investors": (
        "investor",
        "venture",
        "vc",
        "angel",
        "capital",
        "private equity",
        "seed fund",
        "managing partner",
        "general partner",
    ),
    "Developers": (
        "developer",
        "engineer",
        "architect",
        "programmer",
        "devops",
        "sre",
        "cto",
        "software",
        "fullstack",
        "backend",
        "frontend",
        "ml engineer",
        "ai engineer",
    ),
    "Suppliers": (
        "supplier",
        "vendor",
        "procurement",
        "wholesale",
        "logistics",
        "supply chain",
        "manufacturer",
        "distributor",
    ),
    "Clients": (
        "client",
        "customer",
        "buyer",
        "account executive",
        "business development",
        "enterprise sales",
    ),
    "Colleagues": (
        "colleague",
        "teammate",
        "coworker",
        "internal",
        "hr",
        "people ops",
    ),
    "Friends": (
        "friend",
        "alumni",
        "classmate",
        "personal",
    ),
}

_TAG_KEYWORDS: dict[str, tuple[str, ...]] = {
    "leadership": ("ceo", "founder", "co-founder", "cto", "cfo", "vp", "director", "head of", "principal"),
    "ai": ("artificial intelligence", "machine learning", "deep learning", "llm", "ai "),
    "cloud": ("cloud", "kubernetes", "aws", "azure", "gcp", "devops"),
    "fintech": ("fintech", "payments", "banking", "wealth"),
    "healthcare": ("health", "medical", "pharma", "clinic", "biotech"),
    "design": ("designer", "ux", "ui", "creative director"),
    "sales": ("sales", "account executive", "revenue", "partnerships"),
}


def _clean_whitespace(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def _smart_title_case(value: str) -> str:
    """Convert ALL-CAPS or all-lowercase Latin names into clean Title Case without mangling initials."""
    words = value.strip().split()
    out: list[str] = []
    for w in words:
        if any(ord(ch) > 127 for ch in w):
            out.append(w)
        elif w.isupper() and len(w) <= 3 and "." in w:
            out.append(w)
        elif w.isupper() or w.islower():
            out.append(w[:1].upper() + w[1:].lower())
        else:
            out.append(w)
    return " ".join(out)


def _normalize_url(raw: str) -> str:
    cleaned = raw.strip().rstrip(".,;")
    if not cleaned:
        return ""
    if not re.match(r"^https?://", cleaned, flags=re.IGNORECASE):
        return f"https://{cleaned}"
    parsed = urlparse(cleaned)
    host = parsed.netloc.lower()
    path = parsed.path
    return f"{parsed.scheme.lower()}://{host}{path}".rstrip("/") if path == "/" else f"{parsed.scheme.lower()}://{host}{path}"


def _domain_of(url_str: str) -> str:
    parsed = urlparse(_normalize_url(url_str))
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


class ContactEnrichmentService:
    """Generates non-fabricated, confirmable enrichment suggestions from verified contact facts."""

    PROVIDER_NAME = "smartconnect-rule-enrichment"

    def analyze(self, payload: ContactEnrichmentRequest) -> ContactEnrichmentResponse:
        facts: list[EnrichmentFactItem] = []
        suggestions: list[EnrichmentSuggestionItem] = []
        warnings: list[str] = []

        full_name = _clean_whitespace(payload.full_name)
        job_title = _clean_whitespace(payload.job_title)
        company_name = _clean_whitespace(payload.company_name)
        company_tagline = _clean_whitespace(payload.company_tagline)
        address = _clean_whitespace(payload.address)
        linkedin_url = _clean_whitespace(payload.linkedin_url)

        emails = [e.strip() for e in payload.emails if e and e.strip()]
        phones = [p.strip() for p in payload.phones if p and p.strip()]
        websites = [w.strip() for w in payload.websites if w and w.strip()]
        social_links = [s.strip() for s in payload.social_links if s and s.strip()]
        existing_tags = [t.strip() for t in payload.tags if t and t.strip()]

        # 1. Record verified input facts transparently
        fact_pairs: list[tuple[str, str, Any]] = [
            ("full_name", "Full Name", full_name),
            ("job_title", "Designation", job_title),
            ("company_name", "Company", company_name),
            ("phones", "Phone Numbers", phones or None),
            ("emails", "Email Addresses", emails or None),
            ("websites", "Websites", websites or None),
            ("address", "Address", address),
            ("linkedin_url", "LinkedIn", linkedin_url),
            ("social_links", "Social Links", social_links or None),
            ("category", "Category", payload.category),
        ]
        for field_key, label, value in fact_pairs:
            if value:
                facts.append(
                    EnrichmentFactItem(
                        field=field_key,
                        label=label,
                        value=value,
                    )
                )

        # 2. Name casing / whitespace normalization suggestion (never alters proper-noun identity automatically)
        if full_name:
            if full_name.isupper() or full_name.islower():
                normalized_name = _smart_title_case(full_name)
                if normalized_name != full_name:
                    suggestions.append(
                        EnrichmentSuggestionItem(
                            id="sug-full-name-case",
                            field="full_name",
                            label="Format Name Casing (Verify Spelling)",
                            current_value=full_name,
                            suggested_value=normalized_name,
                            rationale=(
                                "Optional casing formatting only — never treat casing as proof of "
                                "identity; verify printed spelling on physical card before confirming."
                            ),
                            suggestion_type="formatting",
                            confidence="medium",
                        )
                    )

        # 3. Designation / company cleanup
        if job_title:
            cleaned_title = re.sub(r"\s*[/|]+\s*", " / ", job_title).strip(" ,;-")
            if cleaned_title and cleaned_title != job_title:
                suggestions.append(
                    EnrichmentSuggestionItem(
                        id="sug-job-title-clean",
                        field="job_title",
                        label="Clean Designation Formatting",
                        current_value=job_title,
                        suggested_value=cleaned_title,
                        rationale="Normalize separators and trim trailing punctuation.",
                        suggestion_type="formatting",
                        confidence="high",
                    )
                )

        if company_name:
            cleaned_company = company_name.strip(" ,;-")
            if cleaned_company.isupper() and len(cleaned_company) > 5:
                cleaned_company = _smart_title_case(cleaned_company)
            if cleaned_company and cleaned_company != company_name:
                suggestions.append(
                    EnrichmentSuggestionItem(
                        id="sug-company-clean",
                        field="company_name",
                        label="Clean Company Formatting (Verify Identity)",
                        current_value=company_name,
                        suggested_value=cleaned_company,
                        rationale=(
                            "Trim trailing punctuation / uniform casing only — preserve official "
                            "brand capitalization and confirm before saving."
                        ),
                        suggestion_type="formatting",
                        confidence="medium",
                    )
                )

        # 4. Email normalization (lowercase & dedupe, never fabricating new emails)
        if emails:
            normalized_emails = list(dict.fromkeys(e.lower() for e in emails))
            if normalized_emails != emails:
                suggestions.append(
                    EnrichmentSuggestionItem(
                        id="sug-emails-norm",
                        field="emails",
                        label="Normalize Email Casing & Duplicates",
                        current_value=emails,
                        suggested_value=normalized_emails,
                        rationale="Lowercase email addresses and remove duplicates.",
                        suggestion_type="formatting",
                        confidence="high",
                    )
                )

        # 5. Phone whitespace standardization (preserving exact digits)
        if phones:
            formatted_phones: list[str] = []
            for p in phones:
                compact = re.sub(r"\s+", " ", p.strip())
                # Remove space right after '+' (e.g., '+ 1 415...' -> '+1 415...')
                compact = re.sub(r"^\+\s+", "+", compact)
                formatted_phones.append(compact)
            formatted_phones = list(dict.fromkeys(formatted_phones))
            if formatted_phones != phones:
                suggestions.append(
                    EnrichmentSuggestionItem(
                        id="sug-phones-clean",
                        field="phones",
                        label="Clean Phone Number Formatting",
                        current_value=phones,
                        suggested_value=formatted_phones,
                        rationale="Standardize spacing while keeping original digits intact.",
                        suggestion_type="formatting",
                        confidence="high",
                    )
                )

        # 6. Classify websites vs LinkedIn vs other social URLs (without inventing links)
        cleaned_websites: list[str] = []
        discovered_linkedin = _normalize_url(linkedin_url) if linkedin_url else None
        discovered_socials = [_normalize_url(s) for s in social_links if _normalize_url(s)]

        for site in websites:
            norm = _normalize_url(site)
            if not norm:
                continue
            domain = _domain_of(norm)
            if domain == "linkedin.com" or domain.endswith(".linkedin.com"):
                if not discovered_linkedin:
                    discovered_linkedin = norm
                continue
            if any(domain == sd or domain.endswith(f".{sd}") for sd in _SOCIAL_DOMAINS):
                if norm not in discovered_socials:
                    discovered_socials.append(norm)
                continue
            if norm not in cleaned_websites:
                cleaned_websites.append(norm)

        if discovered_linkedin and discovered_linkedin != (linkedin_url or ""):
            suggestions.append(
                EnrichmentSuggestionItem(
                    id="sug-linkedin-extract",
                    field="linkedin_url",
                    label="Move / Normalize LinkedIn Profile URL",
                    current_value=linkedin_url,
                    suggested_value=discovered_linkedin,
                    rationale="Normalize scheme and assign LinkedIn profile to its dedicated field.",
                    suggestion_type="classification",
                    confidence="high",
                )
            )

        if discovered_socials != social_links:
            suggestions.append(
                EnrichmentSuggestionItem(
                    id="sug-social-classify",
                    field="social_links",
                    label="Organize Social Profile Links",
                    current_value=social_links,
                    suggested_value=discovered_socials,
                    rationale="Normalize social URLs and separate them from primary company websites.",
                    suggestion_type="classification",
                    confidence="high",
                )
            )

        if cleaned_websites != websites:
            suggestions.append(
                EnrichmentSuggestionItem(
                    id="sug-websites-norm",
                    field="websites",
                    label="Format Website URLs (Unverified)",
                    current_value=websites,
                    suggested_value=cleaned_websites,
                    rationale=(
                        "Unverified URL formatting suggestion (adds HTTPS scheme / removes duplicates) "
                        "— verify domain on card before saving."
                    ),
                    suggestion_type="formatting",
                    confidence="medium",
                )
            )

        # 7. Infer suggested Category & Smart Tags strictly from supplied context
        searchable_context = " ".join(
            [
                job_title or "",
                company_name or "",
                company_tagline or "",
                payload.notes or "",
                " ".join(websites),
            ]
        ).lower()

        suggested_category: ContactCategory | None = None
        if not payload.category and searchable_context.strip():
            for cat in CONTACT_CATEGORIES:
                keywords = _CATEGORY_KEYWORDS.get(cat, ())
                if any(kw in searchable_context for kw in keywords):
                    suggested_category = cat
                    suggestions.append(
                        EnrichmentSuggestionItem(
                            id="sug-category",
                            field="category",
                            label="Suggest Contact Category",
                            current_value=payload.category,
                            suggested_value=cat,
                            rationale=f"Derived from role/company text matching '{cat}' signals.",
                            suggestion_type="categorization",
                            confidence="medium",
                        )
                    )
                    break

        existing_tags_low = {t.lower() for t in existing_tags}
        suggested_tags: list[str] = []
        if searchable_context.strip():
            for tag_name, keywords in _TAG_KEYWORDS.items():
                if tag_name not in existing_tags_low and any(
                    kw in searchable_context for kw in keywords
                ):
                    suggested_tags.append(tag_name)

        if suggested_tags:
            suggestions.append(
                EnrichmentSuggestionItem(
                    id="sug-tags",
                    field="tags",
                    label="Suggest Descriptive Tags",
                    current_value=existing_tags,
                    suggested_value=list(dict.fromkeys([*existing_tags, *suggested_tags])),
                    rationale="Tags inferred solely from verified title, company, and notes keywords.",
                    suggestion_type="categorization",
                    confidence="medium",
                )
            )

        if not facts:
            warnings.append("Supply at least one verified contact field to generate enrichment suggestions.")
        elif not suggestions:
            warnings.append("Contact fields are already cleanly organized; no changes suggested.")

        return ContactEnrichmentResponse(
            provider=self.PROVIDER_NAME,
            facts=facts,
            suggestions=suggestions,
            suggested_category=suggested_category,
            suggested_tags=suggested_tags,
            warnings=warnings,
            requires_user_confirmation=True,
        )
