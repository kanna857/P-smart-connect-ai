"""Typography, domain & layout-aware structured business-card contact extractor.

Upgrades:
- Strict word-boundary address detection (prevents matching 'ste' in 'Systems' or 'ave' in 'Wave').
- Joint scoring of candidate lines using typography height, position, domain/email stem
  similarity, business suffixes/nouns, and honorific/personal name structure so company
  names and personal names are never swapped.
- Surfaces multiple candidates when name/company assignment is ambiguous rather than guessing.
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

_EMAIL_CANDIDATE_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+")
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

_FREE_EMAIL_DOMAINS = {
    "gmail",
    "yahoo",
    "outlook",
    "hotmail",
    "icloud",
    "proton",
    "protonmail",
    "aol",
    "live",
    "msn",
    "zoho",
}

_JOB_TITLE_KEYWORDS = (
    "ceo",
    "cto",
    "cfo",
    "coo",
    "cio",
    "cmo",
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
    "advocate",
)

_LEGAL_COMPANY_SUFFIXES = {
    "inc",
    "llc",
    "ltd",
    "pvt",
    "corp",
    "corporation",
    "gmbh",
    "llp",
    "ab",
    "ag",
    "plc",
    "sa",
    "bv",
    "co",
}

_BUSINESS_NOUNS = {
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
    "capital",
    "advisors",
    "advisory",
    "holdings",
    "collective",
    "security",
    "health",
    "healthcare",
    "robotics",
    "automation",
    "grid",
    "networks",
    "software",
    "digital",
    "analytics",
    "media",
    "design",
    "cloud",
    "industries",
    "dynamics",
}

_ADDRESS_BOUNDARY_KEYWORDS = (
    "street",
    "st",
    "road",
    "rd",
    "ave",
    "avenue",
    "blvd",
    "boulevard",
    "lane",
    "ln",
    "suite",
    "ste",
    "floor",
    "fl",
    "building",
    "bldg",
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
    "box",
    "highway",
    "hwy",
    "dr",
    "drive",
)

_TAGLINE_MARKERS = (
    "your ",
    "empowering",
    "building ",
    "connecting",
    "one scan",
    "trusted ",
    "innovating",
    "without limits",
    "precision ",
    "beyond ",
    "redefining",
    "global reach",
    "future of",
    "powering ",
)


@dataclass
class ExtractionWithEvidence:
    contact: ExtractedContactData
    evidence: dict[str, list[str]] = field(default_factory=dict)
    anomalies: list[OCRAnomalyFlag] = field(default_factory=list)
    candidates: dict[str, list[str]] = field(default_factory=dict)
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


def _extract_domain_stems(emails: list[str], websites: list[str]) -> set[str]:
    stems: set[str] = set()
    for em in emails:
        if "@" not in em:
            continue
        domain = em.split("@", 1)[1].lower()
        host_parts = [p for p in domain.split(".") if p]
        if host_parts:
            stem = host_parts[0]
            if stem not in _FREE_EMAIL_DOMAINS and len(stem) >= 3:
                stems.add(re.sub(r"[^a-z0-9]", "", stem))
    for site in websites:
        host = (urlparse(_normalize_url_candidate(site)).hostname or "").lower()
        host = host.removeprefix("www.")
        host_parts = [p for p in host.split(".") if p]
        if host_parts and len(host_parts[0]) >= 3:
            stems.add(re.sub(r"[^a-z0-9]", "", host_parts[0]))
    return stems


def _is_likely_company(line: str) -> bool:
    tokens = [t for t in re.split(r"[\s,&.]+", line.lower()) if t]
    return any(tok in _LEGAL_COMPANY_SUFFIXES or tok in _BUSINESS_NOUNS for tok in tokens)


def _is_likely_address(line: str) -> bool:
    lowered = line.lower()
    has_comma_zip = bool("," in line and re.search(r"\b\d{4,6}\b", line))
    if has_comma_zip:
        return True
    has_street_num_or_unit = bool(
        re.search(r"(?:^|\s|,|#)\d{1,5}[A-Za-z]?(?:\s|,|$)", line)
        or re.search(r"\b(?:suite|ste|floor|fl|sector|po box|block|building)\s*[#:\-]?\s*\w+", lowered)
    )
    has_addr_word = any(
        re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in _ADDRESS_BOUNDARY_KEYWORDS
    )
    if not has_addr_word:
        return False
    # Never misclassify pure legal company names like "Atlas Park Technologies Inc." without street/ZIP clues
    if _is_likely_company(line) and not has_street_num_or_unit:
        return False
    return has_street_num_or_unit or "," in line


def _is_likely_job_title(line: str) -> bool:
    lowered = line.lower()
    return any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in _JOB_TITLE_KEYWORDS)


def _score_tagline(line: str) -> float:
    lowered = line.lower()
    words = line.split()
    if len(words) < 3 or len(words) > 14 or re.search(r"\d", line):
        return 0.0
    score = 0.0
    if line.endswith((".", "!")):
        score += 2.5
    if any(marker in lowered for marker in _TAGLINE_MARKERS):
        score += 2.5
    if any(ch in line for ch in ("—", "•")) and len(words) >= 4:
        score += 1.0
    if _is_likely_company(line) or _is_likely_job_title(line):
        score -= 2.0
    return score


def _score_company_candidate(
    line: str,
    *,
    domain_stems: set[str],
    height: float,
    max_height: float,
) -> float:
    tokens = [t for t in re.split(r"[\s,&.]+", line.lower()) if t]
    if not tokens:
        return -10.0

    score = 0.0
    if any(t in _LEGAL_COMPANY_SUFFIXES for t in tokens):
        score += 4.5
    if any(t in _BUSINESS_NOUNS for t in tokens):
        score += 3.0

    compact = re.sub(r"[^a-z0-9]", "", line.lower())
    if compact and any(
        (stem in compact or (len(compact) >= 4 and compact in stem))
        for stem in domain_stems
    ):
        score += 5.0

    letters_only = [ch for ch in line if ch.isalpha()]
    is_all_caps = bool(letters_only) and all(ch.isupper() for ch in letters_only)
    if is_all_caps and len(letters_only) >= 3:
        score += 2.5

    if len(tokens) == 1 and len(tokens[0]) >= 3:
        score += 1.5

    if max_height > 0 and height >= max_height * 0.92 and max_height >= 24.0:
        score += 1.0

    # Personal honorific strongly disfavors company
    if re.match(r"^(?:dr|mr|ms|mrs|prof)\.?\s+", line.strip(), re.IGNORECASE):
        score -= 4.5
    if _score_tagline(line) >= 2.0 and not any(t in _LEGAL_COMPANY_SUFFIXES for t in tokens):
        score -= 2.5
    return score


def _score_person_candidate(
    line: str,
    *,
    line_index: int,
    job_title_indices: list[int],
    domain_stems: set[str],
) -> float:
    if any(ch.isdigit() for ch in line) or "@" in line or "http" in line.lower():
        return -10.0
    if _is_likely_address(line) or _is_likely_job_title(line):
        return -10.0
    if _score_tagline(line) >= 2.0:
        return -5.0

    tokens = [t for t in re.split(r"[\s,&.]+", line.lower()) if t]
    if any(t in _LEGAL_COMPANY_SUFFIXES for t in tokens):
        return -6.0
    if any(t in _BUSINESS_NOUNS for t in tokens):
        return -3.5

    compact = re.sub(r"[^a-z0-9]", "", line.lower())
    if compact and any(
        (stem == compact or (len(stem) >= 5 and compact == stem))
        for stem in domain_stems
    ):
        return -4.5

    score = 0.0
    has_honorific = bool(
        re.match(r"^(?:dr|mr|ms|mrs|prof)\.?\s+", line.strip(), re.IGNORECASE)
    )
    if has_honorific:
        score += 4.5

    cleaned = re.sub(
        r"^(?:dr\.|mr\.|ms\.|mrs\.|prof\.)\s+", "", line.strip(), flags=re.IGNORECASE
    )
    parts = [p for p in cleaned.split() if p]
    if not (1 <= len(parts) <= 4):
        return -5.0
    for part in parts:
        stripped = part.replace("-", "").replace("'", "").replace(".", "")
        if not stripped or not any(ch.isalpha() for ch in stripped):
            return -5.0

    letters_only = [ch for ch in cleaned if ch.isalpha()]
    is_all_caps = bool(letters_only) and all(ch.isupper() for ch in letters_only)
    has_non_ascii = any(ord(ch) > 127 for ch in cleaned)

    if len(parts) in (2, 3):
        if has_non_ascii:
            score += 3.5
        elif not is_all_caps and all(p[:1].isupper() for p in parts if p[:1].isalpha()):
            score += 3.8
        elif is_all_caps:
            score += 0.8
        else:
            score += 2.0
    elif len(parts) == 1:
        score += 0.2 if not is_all_caps else -2.5

    if any(jt_idx == line_index + 1 or jt_idx == line_index - 1 for jt_idx in job_title_indices):
        score += 1.8

    return score


class RuleBasedContactExtractor(StructuredContactExtractor):
    """Provider-independent typography & domain-grounded contact extractor."""

    @property
    def provider_name(self) -> str:
        return "rule-based-extractor"

    def extract_with_evidence(self, ocr_result: OCRResult) -> ExtractionWithEvidence:
        layout = order_lines_with_layout(ocr_result)
        lines = layout.lines
        heights = layout.line_heights if len(layout.line_heights) == len(lines) else [0.0] * len(lines)
        evidence: dict[str, list[str]] = {}
        anomalies: list[OCRAnomalyFlag] = []
        candidates: dict[str, list[str]] = {}

        emails: list[str] = []
        phones: list[str] = []
        websites: list[str] = []
        social_links: list[str] = []
        linkedin: str | None = None
        address_parts: list[str] = []
        remaining_entries: list[tuple[str, float]] = []

        for idx, line in enumerate(lines):
            height = heights[idx]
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

            # 2. URLs / LinkedIn / Social links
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
                remaining_entries.append((line, height))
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
                        remaining_entries.append((leftover, height))

        # Split combined pipe/bullet segments inside remaining lines
        expanded_entries: list[tuple[str, float]] = []
        for rem, h in remaining_entries:
            if "|" in rem:
                expanded_entries.extend((p.strip(), h) for p in rem.split("|") if p.strip())
            elif "•" in rem:
                expanded_entries.extend((p.strip(), h) for p in rem.split("•") if p.strip())
            else:
                expanded_entries.append((rem, h))

        job_title: str | None = None
        preassigned_company: str | None = None
        company_tagline: str | None = None
        additional_info: list[str] = []

        # Pass 1 on descriptive lines: extract addresses and job titles, keep others scored cleanly
        unassigned: list[tuple[int, str, float]] = []
        job_title_indices: list[int] = []

        for idx, (line, h) in enumerate(expanded_entries):
            if _is_likely_address(line):
                address_parts.append(line)
                evidence.setdefault("address", []).append(line)
                continue

            if job_title is None and _is_likely_job_title(line):
                job_title_indices.append(idx)
                if " - " in line:
                    left, right = [part.strip() for part in line.split(" - ", 1)]
                    suggested_title, title_flag = detect_ai_al_confusion(left, "job_title")
                    job_title = suggested_title if title_flag else left
                    if title_flag:
                        anomalies.append(title_flag)
                    evidence.setdefault("job_title", []).append(line)
                    if preassigned_company is None and right:
                        suggested_co, co_flag = detect_ai_al_confusion(right, "company")
                        preassigned_company = suggested_co if co_flag else right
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

            unassigned.append((idx, line, h))

        # Pass 2: Classify unassigned descriptive lines jointly (company vs person vs tagline)
        domain_stems = _extract_domain_stems(emails, websites)
        max_h = max((h for _, _, h in unassigned), default=0.0)
        used_indices: set[int] = set()

        # 2a. Extract explicit high-signal tagline first (when unambiguous)
        tagline_scored = [
            (idx, line, _score_tagline(line))
            for idx, line, _h in unassigned
            if _score_tagline(line) >= 2.0
        ]
        if tagline_scored:
            tagline_scored.sort(key=lambda t: t[2], reverse=True)
            t_idx, t_line, _ = tagline_scored[0]
            company_tagline = t_line
            evidence.setdefault("company_tagline", []).append(t_line)
            used_indices.add(t_idx)

        # 2b. Score all remaining entries as Company vs Person
        comp_ranked: list[tuple[int, str, float]] = []
        person_ranked: list[tuple[int, str, float]] = []
        for idx, line, h in unassigned:
            if idx in used_indices:
                continue
            cs = _score_company_candidate(
                line, domain_stems=domain_stems, height=h, max_height=max_h
            )
            ps = _score_person_candidate(
                line,
                line_index=idx,
                job_title_indices=job_title_indices,
                domain_stems=domain_stems,
            )
            comp_ranked.append((idx, line, cs))
            person_ranked.append((idx, line, ps))

        comp_ranked.sort(key=lambda x: x[2], reverse=True)
        person_ranked.sort(key=lambda x: x[2], reverse=True)

        full_name: str | None = None
        company: str | None = preassigned_company

        # Resolve company vs person without stealing the same line
        if company is None and comp_ranked and comp_ranked[0][2] >= 2.0:
            best_c_idx, best_c_line, best_c_score = comp_ranked[0]
            best_p_for_same = next((ps for pi, _, ps in person_ranked if pi == best_c_idx), -10.0)
            if best_c_score > best_p_for_same:
                suggested_co, co_flag = detect_ai_al_confusion(best_c_line, "company")
                company = suggested_co if co_flag else best_c_line
                if co_flag:
                    anomalies.append(co_flag)
                    candidates["company"] = _dedupe_preserve([best_c_line, suggested_co])
                evidence.setdefault("company", []).append(best_c_line)
                used_indices.add(best_c_idx)

        # Select best person name from remaining candidates
        rem_person = [p for p in person_ranked if p[0] not in used_indices and p[2] >= 0.5]
        if rem_person:
            p_idx, p_line, p_score = rem_person[0]
            full_name = p_line
            evidence.setdefault("full_name", []).append(p_line)
            used_indices.add(p_idx)
            if len(rem_person) >= 2 and (p_score - rem_person[1][2]) < 1.2:
                candidates["full_name"] = _dedupe_preserve([p_line, rem_person[1][1]])
                anomalies.append(
                    OCRAnomalyFlag(
                        field="full_name",
                        severity="warning",
                        original_text=p_line,
                        suggested_value=p_line,
                        message=(
                            f"Ambiguous person name candidates detected: "
                            f"{', '.join(candidates['full_name'])} — please confirm printed name."
                        ),
                    )
                )

        # Second chance for company if not yet assigned and a remaining descriptive line exists
        if company is None:
            rem_comp = [c for c in comp_ranked if c[0] not in used_indices]
            if rem_comp:
                c_idx, c_line, c_score = rem_comp[0]
                if c_score >= 0.0 or (full_name is not None and len(c_line.split()) <= 5 and not any(ch.isdigit() for ch in c_line)):
                    suggested_co, co_flag = detect_ai_al_confusion(c_line, "company")
                    company = suggested_co if co_flag else c_line
                    if co_flag:
                        anomalies.append(co_flag)
                        candidates["company"] = _dedupe_preserve([c_line, suggested_co])
                    evidence.setdefault("company", []).append(c_line)
                    used_indices.add(c_idx)
                    if len(rem_comp) >= 2 and (c_score - rem_comp[1][2]) < 1.0:
                        candidates.setdefault("company", _dedupe_preserve([c_line, rem_comp[1][1]]))

        for idx, line, _h in unassigned:
            if idx not in used_indices:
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
            candidates=candidates,
            provider_used=self.provider_name,
            used_fallback=False,
            layout_mode="multi-column" if layout.multi_column_detected else "single-column",
        )

    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        return self.extract_with_evidence(ocr_result).contact
