"""Optional server-side LLM contact extractor with strict JSON & automatic fallback.

Security & Privacy:
- Uses server-side API credentials from AIEngineSettings only.
- Never sends raw business-card images to the LLM when OCR lines suffice.
- Truncates prompts and never logs extracted personal information or API keys.
- Verifies LLM outputs against observed OCR tokens so missing fields stay null/[].
- Flags uncertain OCR repairs for user confirmation instead of silently editing.
"""

import json
import logging
import re
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.config import AIEngineSettings, get_ai_engine_settings
from app.contracts import ExtractedContactData, OCRResult
from app.extraction.base import StructuredContactExtractor
from app.extraction.contact_extractor import (
    ExtractionWithEvidence,
    RuleBasedContactExtractor,
)
from app.extraction.ocr_normalizer import (
    OCRAnomalyFlag,
    detect_ai_al_confusion,
    detect_email_anomaly,
    detect_url_anomaly,
    normalize_phone_spacing,
    order_lines_with_layout,
)

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a precision business-card entity parser for SmartConnect AI.
Convert the supplied layout- and height-annotated OCR text into strict JSON matching the schema below.

STRICT RULES:
1. NEVER invent or guess missing fields. Return null for missing strings and [] for missing arrays.
2. Preserve printed spelling and Unicode scripts (Hindi, Telugu, Japanese, Latin) verbatim. NEVER translate, rename, or substitute an unusual personal or company name with a more familiar name.
3. Preserve phone digits and email local parts accurately. Use height (h=...) and vertical position (y=...) to distinguish prominent brand headers (company) from taglines, designation (job_title), and personal names (full_name).
4. Return first_name and last_name split accurately when full_name is present.
5. If OCR evidence is ambiguous between multiple possible names or company strings, populate ambiguous_candidates and uncertain_flags instead of silently guessing.
6. Every populated field MUST cite exact matching source OCR lines in "evidence".

OUTPUT STRICT JSON ONLY:
{
  "full_name": string|null,
  "first_name": string|null,
  "last_name": string|null,
  "designation": string|null,
  "company": string|null,
  "company_tagline": string|null,
  "phones": string[],
  "emails": string[],
  "websites": string[],
  "address": string|null,
  "linkedin": string|null,
  "social_links": string[],
  "additional_info": string[],
  "evidence": { "<field_name>": string[] },
  "ambiguous_candidates": { "<field_name>": string[] },
  "uncertain_flags": [
    {
      "field": string,
      "original_ocr": string,
      "suggested_value": string|null,
      "reason": string
    }
  ]
}"""


class _UncertainFlagPayload(BaseModel):
    field: str
    original_ocr: str = ""
    suggested_value: str | None = None
    reason: str


class _LLMContactJSONPayload(BaseModel):
    full_name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    designation: str | None = None
    job_title: str | None = None
    company: str | None = None
    company_tagline: str | None = None
    phones: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)
    websites: list[str] = Field(default_factory=list)
    address: str | None = None
    linkedin: str | None = None
    social_links: list[str] = Field(default_factory=list)
    additional_info: list[str] = Field(default_factory=list)
    evidence: dict[str, list[str]] = Field(default_factory=dict)
    ambiguous_candidates: dict[str, list[str]] = Field(default_factory=dict)
    uncertain_flags: list[_UncertainFlagPayload] = Field(default_factory=list)


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _alnum_compact(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def _is_grounded_in_ocr(candidate: str, compact_ocr: str) -> bool:
    """Verify candidate shares meaningful token overlap with OCR text (anti-hallucination guard)."""
    cand_compact = _alnum_compact(candidate)
    if len(cand_compact) < 2:
        return False
    if cand_compact in compact_ocr:
        return True
    # Allow minor repairs (e.g., AI/Al or inserted dot inside host/email): check token overlap
    tokens = [t for t in re.split(r"[\W_]+", candidate.lower()) if len(t) >= 3]
    if not tokens:
        return cand_compact in compact_ocr
    hits = sum(1 for tok in tokens if tok in compact_ocr)
    return hits >= max(1, len(tokens) // 2)


def _is_phone_digits_grounded(phone_candidate: str, ocr_digits_blob: str) -> bool:
    digits = re.sub(r"\D", "", phone_candidate)
    return len(digits) >= 7 and digits in ocr_digits_blob


def _match_evidence_lines(value: str, lines: list[str]) -> list[str]:
    compact_val = _alnum_compact(value)
    matches = [ln for ln in lines if compact_val and (compact_val in _alnum_compact(ln) or _alnum_compact(ln) in compact_val)]
    if matches:
        return matches[:3]
    tokens = [t.lower() for t in re.split(r"\s+", value) if len(t) >= 3]
    token_matches = [ln for ln in lines if any(t in ln.lower() for t in tokens)]
    return token_matches[:3]


class LLMContactExtractor(StructuredContactExtractor):
    """Server-side LLM structured contact extractor with deterministic fallback."""

    def __init__(
        self,
        settings: AIEngineSettings | None = None,
        fallback: RuleBasedContactExtractor | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._settings = settings or get_ai_engine_settings()
        self._fallback = fallback or RuleBasedContactExtractor()
        self._http_client = http_client

    @property
    def provider_name(self) -> str:
        conn = self._settings.resolve_llm_connection()
        if not conn:
            return self._fallback.provider_name
        kind, _key, _url, model = conn
        return f"llm-{kind}:{model}"

    @property
    def is_llm_configured(self) -> bool:
        return self._settings.resolve_llm_connection() is not None

    def _invoke_provider_http(
        self,
        *,
        kind: str,
        api_key: str,
        base_url: str,
        model: str,
        user_prompt: str,
    ) -> str:
        timeout = max(2.0, min(self._settings.ai_extraction_timeout_seconds, 60.0))

        def _do_request(client: httpx.Client) -> str:
            if kind == "gemini":
                url = f"{base_url}/models/{model}:generateContent"
                headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
                body = {
                    "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": self._settings.ai_llm_temperature,
                        "responseMimeType": "application/json",
                    },
                }
                resp = client.post(url, headers=headers, json=body, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                parts = (candidates[0].get("content") or {}).get("parts") or []
                return str(parts[0].get("text") or "")

            url = f"{base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            body = {
                "model": model,
                "temperature": self._settings.ai_llm_temperature,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            }
            resp = client.post(url, headers=headers, json=body, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or []
            message = choices[0].get("message") or {}
            return str(message.get("content") or "")

        if self._http_client is not None:
            return _do_request(self._http_client)

        with httpx.Client() as client:
            return _do_request(client)

    def extract_with_evidence(self, ocr_result: OCRResult) -> ExtractionWithEvidence:
        conn = self._settings.resolve_llm_connection()
        if conn is None:
            return self._fallback.extract_with_evidence(ocr_result)

        kind, api_key, base_url, model = conn
        layout = order_lines_with_layout(ocr_result)
        prompt_lines = (
            layout.layout_annotated_lines
            if self._settings.ai_send_layout_boxes
            else layout.lines
        )
        ocr_block = "\n".join(prompt_lines)[: self._settings.ai_llm_max_chars]
        layout_label = "multi-column" if layout.multi_column_detected else "single-column"
        user_prompt = (
            f"Layout detected: {layout_label}\n"
            f"Languages hint: {', '.join(ocr_result.languages_detected) or 'unknown'}\n"
            f"OCR lines:\n{ocr_block}"
        )

        try:
            raw_json = self._invoke_provider_http(
                kind=kind,
                api_key=api_key,
                base_url=base_url,
                model=model,
                user_prompt=user_prompt,
            )
            parsed_dict = json.loads(_strip_json_fences(raw_json))
            llm_data = _LLMContactJSONPayload.model_validate(parsed_dict)
        except Exception as exc:
            # Never log raw OCR lines or personal details on provider failures.
            logger.warning(
                "LLM extraction provider (%s) failed (%s); falling back to rule-based extractor.",
                kind,
                type(exc).__name__,
            )
            fallback_result = self._fallback.extract_with_evidence(ocr_result)
            fallback_result.used_fallback = True
            return fallback_result

        compact_ocr = _alnum_compact(ocr_result.raw_text or " ".join(layout.lines))
        ocr_digits_blob = re.sub(r"\D", "", ocr_result.raw_text or " ".join(layout.lines))
        anomalies: list[OCRAnomalyFlag] = []
        evidence: dict[str, list[str]] = {}
        candidates: dict[str, list[str]] = {}

        def keep_grounded_scalar(val: str | None) -> str | None:
            if not val or not val.strip():
                return None
            cleaned = val.strip()
            return cleaned if _is_grounded_in_ocr(cleaned, compact_ocr) else None

        def keep_grounded_list(vals: list[str]) -> list[str]:
            out: list[str] = []
            seen: set[str] = set()
            for item in vals:
                cleaned = item.strip()
                if cleaned and _is_grounded_in_ocr(cleaned, compact_ocr):
                    key = cleaned.lower()
                    if key not in seen:
                        seen.add(key)
                        out.append(cleaned)
            return out

        full_name = keep_grounded_scalar(llm_data.full_name)
        first_name = keep_grounded_scalar(llm_data.first_name)
        last_name = keep_grounded_scalar(llm_data.last_name)
        if full_name and not first_name:
            parts = full_name.split()
            first_name = " ".join(parts[:-1]) if len(parts) >= 2 else full_name
            last_name = parts[-1] if len(parts) >= 2 else None

        job_title = keep_grounded_scalar(llm_data.designation or llm_data.job_title)
        company = keep_grounded_scalar(llm_data.company)
        company_tagline = keep_grounded_scalar(llm_data.company_tagline)
        address = keep_grounded_scalar(llm_data.address)
        linkedin = keep_grounded_scalar(llm_data.linkedin)

        phones = [
            normalize_phone_spacing(p)[0]
            for p in keep_grounded_list(llm_data.phones)
            if _is_phone_digits_grounded(p, ocr_digits_blob)
        ]
        emails = [e.lower() for e in keep_grounded_list(llm_data.emails)]
        websites = keep_grounded_list(llm_data.websites)
        social_links = keep_grounded_list(llm_data.social_links)
        additional_info = keep_grounded_list(llm_data.additional_info)

        # Preserve deterministic OCR anomaly detection even when LLM runs
        for raw_ln in layout.lines:
            if job_title:
                _, title_flag = detect_ai_al_confusion(raw_ln, "job_title")
                if title_flag and (raw_ln.lower() in job_title.lower() or _alnum_compact(job_title) == _alnum_compact(title_flag.suggested_value or "")):
                    anomalies.append(title_flag)
            if company:
                _, co_flag = detect_ai_al_confusion(raw_ln, "company")
                if co_flag and (raw_ln.lower() in company.lower() or _alnum_compact(company) == _alnum_compact(co_flag.suggested_value or "")):
                    anomalies.append(co_flag)
            for token in raw_ln.split():
                if "@" in token:
                    _, em_flag = detect_email_anomaly(token)
                    if em_flag:
                        anomalies.append(em_flag)
                elif token.lower().startswith(("http/", "https/", "http//", "https//")):
                    _, url_flag = detect_url_anomaly(token)
                    if url_flag:
                        anomalies.append(url_flag)

        for flag in llm_data.uncertain_flags:
            anomalies.append(
                OCRAnomalyFlag(
                    field="job_title" if flag.field == "designation" else flag.field,
                    severity="warning",
                    original_text=flag.original_ocr,
                    suggested_value=flag.suggested_value,
                    message=flag.reason,
                )
            )

        for cand_field, cand_vals in llm_data.ambiguous_candidates.items():
            norm_key = "job_title" if cand_field == "designation" else cand_field
            grounded_cands = keep_grounded_list(cand_vals)
            if len(grounded_cands) >= 2:
                candidates[norm_key] = grounded_cands[:4]

        # Populate grounded evidence per field
        field_values: dict[str, Any] = {
            "full_name": full_name,
            "job_title": job_title,
            "company": company,
            "company_tagline": company_tagline,
            "address": address,
            "linkedin": linkedin,
            "phones": phones,
            "emails": emails,
            "websites": websites,
            "social_links": social_links,
            "additional_info": additional_info,
        }
        for fname, val in field_values.items():
            if not val:
                continue
            llm_ev = llm_data.evidence.get(fname) or (
                llm_data.evidence.get("designation") if fname == "job_title" else []
            )
            valid_llm_ev = [e for e in (llm_ev or []) if e.strip() and _is_grounded_in_ocr(e, compact_ocr)]
            if valid_llm_ev:
                evidence[fname] = valid_llm_ev[:4]
            else:
                sample_vals = val if isinstance(val, list) else [val]
                matched: list[str] = []
                for sv in sample_vals:
                    matched.extend(_match_evidence_lines(str(sv), layout.lines))
                if matched:
                    evidence[fname] = matched[:4]

        contact = ExtractedContactData(
            full_name=full_name,
            first_name=first_name,
            last_name=last_name,
            job_title=job_title,
            company=company,
            company_tagline=company_tagline,
            emails=emails,
            phones=phones,
            websites=websites,
            address=address,
            linkedin=linkedin,
            social_links=social_links,
            additional_info=additional_info,
            raw_ocr_text=ocr_result.raw_text,
        )

        # Deduplicate anomaly flags by (field, message)
        deduped_anomalies: list[OCRAnomalyFlag] = []
        seen_anom: set[tuple[str, str]] = set()
        for a in anomalies:
            k = (a.field, a.message)
            if k not in seen_anom:
                seen_anom.add(k)
                deduped_anomalies.append(a)

        return ExtractionWithEvidence(
            contact=contact,
            evidence=evidence,
            anomalies=deduped_anomalies,
            candidates=candidates,
            provider_used=f"llm-{kind}:{model}",
            used_fallback=False,
            layout_mode=layout_label,
        )

    def extract(self, ocr_result: OCRResult) -> ExtractedContactData:
        return self.extract_with_evidence(ocr_result).contact
