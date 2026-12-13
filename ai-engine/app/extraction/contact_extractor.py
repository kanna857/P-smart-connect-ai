"""Deterministic NLP/regex structured business-card contact extractor (fallback).

Upgraded with layout-aware column ordering, international phone spacing
cleanup, damaged URL/email recovery candidates, and cautious AI/Al flagging.
Never fabricates missing fields or silently finalizes uncertain OCR repairs.
"""

from dataclasses import dataclass, field
import re
from urllib.parse import urlparse

from app.contracts import ExtractedContactData, OCRResult
from app.extraction.base import StructuredContactExtractor
from app.extraction.ocr_normalizer import (
    OCRAnomalyFlag,
    detect_ai_al_confusion,
    detect_email_anomaly,
    detect_url_anomaly,
    normalize_phone_spacing,
    order_lines_with_layout,
)

_EMAIL_CANDIDATE_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+"
)
_URL_RE = re.compile(
    r"(?:https?(?::?//|/|:/)?)?(?:www\.)?[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+(?:/[^\s,|]*)?"
    r"|https?(?::?//|/)[^\s,|]+",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"(?:\(\s*)?(?:\+|00)?[\d\s().\-]{6,22}\d")

_SOCIAL_HOSTS = (
    "linkedin.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "github.com",
    "facebook.com",
    "youtube.com",
)

_JOB_TITLE_KEYWORDS = (
    "ceo",
    "cto",
    "cfo",
    "coo",
    "cio",
    "founder",
    "co-founder",
    "president",
    "vice president",
    "vp",
    "director",
    "manager",
    "head of",
    "lead",
    "architect",
    "engineer",
    "developer",
    "designer",
    "consultant",
    "specialist",
    "analyst",
    "officer",
    "partner",
    "associate",
    "executive",
    "coordinator",
    "supervisor",
    "professor",
    "doctor",
    "dr.",
    "advocate",
)

_COMPANY_SUFFIXES = (
    "inc",
    "inc.",
    "llc",
    "ltd",
    "ltd.",
    "pvt",
    "pvt.",
    "corp",
    "corp.",
    "corporation",
    "technologies",
    "technology",
    "solutions",
    "systems",
    "labs",
    "studio",
    "studios",
    "group",
    "consulting",
    "services",
    "enterprises",
    "ventures",
    "gmbh",
    "llp",
)

_ADDRESS_KEYWORDS = (
    "street",
    "st.",
    "road",
    "rd.",
    "ave",
    "avenue",
    "blvd",
    "boulevard",
    "lane",
    "suite",
    "ste",
    "floor",
    "fl ",
    "building",
    "tower",
    "park",
    "plaza",
    "sector",
    "nagar",
    "colony",
    "city",
    "state",
    "pin",
    "zip",
    "po box",
)


@dataclass
class ExtractionWithEvidence:
    contact: ExtractedContactData
    evidence: dict[str, list[str]] = field(default_factory=dict)
    anomalies: list[OCRAnomalyFlag] = field(default_factory=list)
    provider_used: str = "rule-based-extractor"
    used_fallback: bool = False
    layout_mode: str = "single-column"


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        norm = item.strip()
        key = norm.lower()
        if norm and key not in seen:
            seen.add(key)
            out.append(norm)
    return out


def _normalize_url_candidate(raw: str) -> str:
    candidate = raw.strip(" .,;)|")
    if not candidate.lower().startswith(("http://", "https://")):
        candidate = f"https://{candidate}"
    return candidate


def _is_likely_address(line: str) -> bool:
    lowered = line.lower()
    if any(kw in lowered for kw in _ADDRESS_KEYWORDS):
        return True
    if "," in line and re.search(r"\b\d{5,6}\b", line):
        return True
    return False


def _is_likely_company(line: str) -> bool:
    tokens = re.split(r"[\s,&]+", line.lower().strip(".,"))
    return any(tok in _COMPANY_SUFFIXES for tok in tokens)


def _is_likely_job_title(line: str) -> bool:
    lowered = line.lower()
    return any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in _JOB_TITLE_KEYWORDS)


def _is_likely_tagline(line: str) -> bool:
    lowered = line.lower()
    words = line.split()
    if len(words) < 3 or len(words) > 12:
        return False
    if re.search(r"\d", line):
        return False
    return (
        line.endswith((".", "!"))
        or any(
            starter in lowered
            for starter in (
                "your ",
                "empowering",
                "building ",
                "connecting",
                "one scan",
                "trusted ",
                "innovating",
            )
        )
    )


def _is_likely_person_name(line: str) -> bool:
    if any(ch.isdigit() for ch in line) or "@" in line or "http" in line.lower():
        return False
    if _is_likely_company(line) or _is_likely_job_title(line) or _is_likely_address(line):
        return False
    cleaned = re.sub(
        r"^(?:dr\.|mr\.|ms\.|mrs\.|prof\.)\s+", "", line.strip(), flags=re.IGNORECASE
    )
    parts = [p for p in cleaned.split() if p]
    if not (1 <= len(parts) <= 4):
        return False
    for part in parts:
        stripped = part.replace("-", "").replace("'", "").replace(".", "")
        if not stripped or not any(ch.isalpha() for ch in stripped):
            return False
    return True


class RuleBasedContactExtractor(StructuredContactExtractor):
    """Provider-independent deterministic contact extractor & LLM fallback."""

    @property
    def provider_name(self) -> str:
        return "rule-based-extractor"

    def extract_with_evidence(self, ocr_result: OCRResult) -> ExtractionWithEvidence:
        layout = order_lines_with_layout(ocr_result)
        lines = layout.lines
        evidence: dict[str, list[str]] = {}
        anomalies: list[OCRAnomalyFlag] = []

        emails: list[str] = []
        phones: list[str] = []
        websites: list[str] = []
        social_links: list[str] = []
        linkedin: str | None = None
        address_parts: list[str] = []
        remaining_lines: list[str] = []

        for line in lines:
            matched_contact_entity = False

            # 1. Emails (exact + damaged-dot detection)
            line_for_urls = line
            for raw_email in _EMAIL_CANDIDATE_RE.findall(line):
                email_val, email_flag = detect_email_anomaly(raw_email)
                if email_val:
                    emails.append(email_val)
                    evidence.setdefault("emails", []).append(line)
                    matched_contact_entity = True
                    if email_flag:
                        anomalies.append(email_flag)
                    line_for_urls = line_for_urls.replace(raw_email, " ")

            # 2. URLs / LinkedIn / Social links (including damaged https/ syntax)
            line_for_phones = line_for_urls
            for raw_url in _URL_RE.findall(line_for_urls):
                repaired_url, url_flag = detect_url_anomaly(raw_url)
                if repaired_url:
                    normalized = repaired_url
                    if url_flag:
                        anomalies.append(url_flag)
                else:
                    if not re.search(r"[A-Za-z]{2,}\.[A-Za-z]{2,}", raw_url):
                        if url_flag:
                            anomalies.append(url_flag)
                        continue
                    normalized = _normalize_url_candidate(raw_url)

                host = (urlparse(normalized).hostname or "").lower()
                if "linkedin.com" in host:
                    if linkedin is None:
                        linkedin = normalized
                    evidence.setdefault("linkedin", []).append(line)
                    matched_contact_entity = True
                elif any(s in host for s in _SOCIAL_HOSTS):
                    social_links.append(normalized)
                    evidence.setdefault("social_links", []).append(line)
                    matched_contact_entity = True
                else:
                    websites.append(normalized)
                    evidence.setdefault("websites", []).append(line)
                    matched_contact_entity = True
                line_for_phones = line_for_phones.replace(raw_url, " ")

            # 3. Phone numbers (ignore pure street-address lines unless explicitly labeled)
            has_phone_label = bool(
                re.search(
                    r"\b(?:tel|t|ph|phone|mob|m|mobile|cell|fax|whatsapp)\b",
                    line_for_phones,
                    re.IGNORECASE,
                )
            )
            if has_phone_label or not _is_likely_address(line):
                for raw_phone in _PHONE_RE.findall(line_for_phones):
                    digits = re.sub(r"\D", "", raw_phone)
                    if 7 <= len(digits) <= 15:
                        cleaned_phone, spacing_changed = normalize_phone_spacing(raw_phone)
                        phones.append(cleaned_phone)
                        evidence.setdefault("phones", []).append(line)
                        matched_contact_entity = True
                        if spacing_changed and raw_phone.strip().startswith("+ "):
                            anomalies.append(
                                OCRAnomalyFlag(
                                    field="phones",
                                    severity="info",
                                    original_text=raw_phone.strip(),
                                    suggested_value=cleaned_phone,
                                    message=(
                                        f"Normalized OCR phone spacing from '{raw_phone.strip()}' "
                                        f"to '{cleaned_phone}'."
                                    ),
                                )
                            )

            if not matched_contact_entity:
                remaining_lines.append(line)
            else:
                leftover = re.sub(
                    r"\b(?:tel|t|ph|phone|mob|m|mobile|cell|email|e|web|w)\s*[:\-]?\s*",
                    "",
                    line_for_phones,
                    flags=re.IGNORECASE,
                )
                leftover = _PHONE_RE.sub("", leftover).strip(" |,;•-")
                if leftover and len(leftover) > 3:
                    if _is_likely_address(leftover):
                        address_parts.append(leftover)
                        evidence.setdefault("address", []).append(line)
                    elif not leftover.replace(".", "").isdigit():
                        remaining_lines.append(leftover)

        full_name: str | None = None
        job_title: str | None = None
        company: str | None = None
        company_tagline: str | None = None
        additional_info: list[str] = []

        # Split combined pipe/bullet segments inside remaining descriptive lines
        expanded_remaining: list[str] = []
        for rem in remaining_lines:
            if "|" in rem:
                expanded_remaining.extend(p.strip() for p in rem.split("|") if p.strip())
            elif "•" in rem:
                expanded_remaining.extend(p.strip() for p in rem.split("•") if p.strip())
            else:
                expanded_remaining.append(rem)

        for line in expanded_remaining:
            if _is_likely_address(line):
                address_parts.append(line)
                evidence.setdefault("address", []).append(line)
                continue

            if job_title is None and _is_likely_job_title(line):
                if " - " in line:
                    left, right = [part.strip() for part in line.split(" - ", 1)]
                    suggested_title, title_flag = detect_ai_al_confusion(left, "job_title")
                    job_title = suggested_title if title_flag else left
                    if title_flag:
                        anomalies.append(title_flag)
                    evidence.setdefault("job_title", []).append(line)
                    if company is None and right:
                        suggested_co, co_flag = detect_ai_al_confusion(right, "company")
                        company = suggested_co if co_flag else right
                        if co_flag:
                            anomalies.append(co_flag)
                        evidence.setdefault("company", []).append(line)
                else:
                    suggested_title, title_flag = detect_ai_al_confusion(line, "job_title")
                    job_title = suggested_title if title_flag else line
                    if title_flag:
                        anomalies.append(title_flag)
                    evidence.setdefault("job_title", []).append(line)
                continue

            if company is None and _is_likely_company(line):
                suggested_co, co_flag = detect_ai_al_confusion(line, "company")
                company = suggested_co if co_flag else line
                if co_flag:
                    anomalies.append(co_flag)
                evidence.setdefault("company", []).append(line)
                continue

            if full_name is None and _is_likely_person_name(line):
                full_name = line
                evidence.setdefault("full_name", []).append(line)
                continue

            if company_tagline is None and _is_likely_tagline(line):
                company_tagline = line
                evidence.setdefault("company_tagline", []).append(line)
                continue

            if (
                company is None
                and full_name is not None
                and len(line.split()) <= 5
                and not any(ch.isdigit() for ch in line)
            ):
                suggested_co, co_flag = detect_ai_al_confusion(line, "company")
                company = suggested_co if co_flag else line
                if co_flag:
                    anomalies.append(co_flag)
                evidence.setdefault("company", []).append(line)
                continue

            additional_info.append(line)
            evidence.setdefault("additional_info", []).append(line)

        first_name: str | None = None
        last_name: str | None = None
        if full_name:
            name_parts = full_name.split()
            if len(name_parts) >= 2:
                first_name = " ".join(name_parts[:-1])
                last_name = name_parts[-1]
            else:
                first_name = full_name

        address = ", ".join(_dedupe_preserve(address_parts)) if address_parts else None

        contact = ExtractedContactData(
            full_name=full_name,
            first_name=first_name,
            last_name=last_name,
            job_title=job_title,
            company=company,
            company_tagline=company_tagline,
            emails=_dedupe_preserve(emails),
            phones=_dedupe_preserve(phones),
            websites=_dedupe_preserve(websites),
            address=address,
            linkedin=linkedin,
            social_links=_dedupe_preserve(social_links),
            additional_info=_dedupe_preserve(additional_info),
            raw_ocr_text=ocr_result.raw_text,
        )
        return ExtractionWithEvidence(
            contact=contact,
            evidence=evidence,
            anomalies=anomalies,
            provider_used=self.provider_name,
            used_fallback=False,
            layout_mode="multi-column" if layout.multi_column_detected else "single-column",
        )

    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        return self.extract_with_evidence(ocr_result).contact
