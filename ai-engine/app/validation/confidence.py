"""Contracts and evidence-based confidence scorers."""

from abc import ABC, abstractmethod

from app.contracts import (
    ConfidenceLevel,
    ConfidenceReport,
    ExtractedContactData,
    FieldConfidenceDetail,
    FieldConflict,
    OCRResult,
    ValidationResult,
)


def score_to_level(score: float) -> ConfidenceLevel:
    """Phase 3.5.1 calibrated confidence bands: High 90-100%, Medium 70-89%, Low <70%."""
    if score >= 0.90:
        return "high"
    if score >= 0.70:
        return "medium"
    return "low"


class ConfidenceScorer(ABC):
    """Contract for computing field-level and overall extraction confidence."""

    @abstractmethod
    def score(
        self,
        ocr: OCRResult,
        contact: ExtractedContactData,
        validation: ValidationResult,
    ) -> ConfidenceReport:
        """Produce normalized confidence scores in [0.0, 1.0]."""


class WeightedConfidenceScorer(ConfidenceScorer):
    """Baseline Phase 1 deterministic confidence scorer."""

    def score(
        self,
        ocr: OCRResult,
        contact: ExtractedContactData,
        validation: ValidationResult,
    ) -> ConfidenceReport:
        ocr_avg = (
            sum(block.confidence for block in ocr.blocks) / len(ocr.blocks)
            if ocr.blocks
            else 0.0
        )
        field_scores: dict[str, float] = {
            "full_name": round(ocr_avg, 3) if contact.full_name else 0.0,
            "company": round(ocr_avg, 3) if contact.company else 0.0,
            "emails": round(ocr_avg, 3) if contact.emails else 0.0,
            "phones": round(ocr_avg, 3) if contact.phones else 0.0,
        }
        populated = [v for v in field_scores.values() if v > 0.0]
        overall = sum(populated) / len(populated) if populated else 0.0
        if not validation.is_valid:
            overall *= 0.5

        clamped = round(min(max(overall, 0.0), 1.0), 3)
        return ConfidenceReport(
            overall_score=clamped,
            overall_level=score_to_level(clamped),
            field_scores=field_scores,
        )


class EvidenceConfidenceScorer(ConfidenceScorer):
    """Scores each field from matching OCR blocks, image quality, validation & conflicts."""

    def score_with_evidence(
        self,
        *,
        ocr_results: list[OCRResult],
        contact: ExtractedContactData,
        validation: ValidationResult,
        evidence_map: dict[str, list[str]],
        source_sides: dict[str, str] | None = None,
        conflicts: list[FieldConflict] | None = None,
        image_quality: float = 1.0,
        is_blurry: bool = False,
        anomaly_fields: set[str] | None = None,
        confirmation_reasons: dict[str, str] | None = None,
        candidates_map: dict[str, list[str]] | None = None,
        used_llm: bool = False,
    ) -> ConfidenceReport:
        all_blocks = [block for ocr in ocr_results for block in ocr.blocks]
        issues_by_field: dict[str, list] = {}
        for issue in validation.issues:
            issues_by_field.setdefault(issue.field, []).append(issue)

        warn_fields = {
            issue.field for issue in validation.issues if issue.severity in ("warning", "error")
        }
        error_fields = {
            issue.field for issue in validation.issues if issue.severity == "error"
        }
        conflict_map = {c.field: c for c in (conflicts or [])}
        anomaly_set = set(anomaly_fields or set())
        reasons_map = dict(confirmation_reasons or {})
        cands_map = dict(candidates_map or {})

        def block_conf_for_evidence(lines: list[str]) -> float:
            if not lines or not all_blocks:
                return 0.0
            matched_scores: list[float] = []
            for ev in lines:
                ev_low = ev.lower()
                for blk in all_blocks:
                    if blk.text.strip().lower() in ev_low or ev_low in blk.text.strip().lower():
                        matched_scores.append(blk.confidence)
            if matched_scores:
                return sum(matched_scores) / len(matched_scores)
            return sum(b.confidence for b in all_blocks) / len(all_blocks)

        trackable_fields = (
            "full_name",
            "first_name",
            "last_name",
            "job_title",
            "company",
            "phones",
            "emails",
            "websites",
            "address",
            "linkedin",
            "social_links",
            "company_tagline",
            "additional_info",
        )

        # Extractor reliability multiplier (contextual LLM has modest semantic edge on ambiguous roles)
        rule_reliability = {
            "emails": 0.98,
            "websites": 0.95,
            "linkedin": 0.96,
            "social_links": 0.92,
            "phones": 0.93,
            "full_name": 0.90 if used_llm else 0.86,
            "first_name": 0.90 if used_llm else 0.86,
            "last_name": 0.90 if used_llm else 0.86,
            "job_title": 0.91 if used_llm else 0.85,
            "company": 0.90 if used_llm else 0.84,
            "address": 0.89 if used_llm else 0.82,
            "company_tagline": 0.85 if used_llm else 0.78,
            "additional_info": 0.72,
        }

        field_scores: dict[str, float] = {}
        fields_detail: dict[str, FieldConfidenceDetail] = {}

        for field_name in trackable_fields:
            val = getattr(contact, field_name)
            has_value = bool(val) if not isinstance(val, list) else len(val) > 0
            if not has_value:
                continue

            ev_lines = evidence_map.get(field_name) or (
                evidence_map.get("full_name", [])
                if field_name in ("first_name", "last_name")
                else []
            )
            ocr_conf = block_conf_for_evidence(ev_lines)
            quality_factor = 0.70 + 0.30 * max(0.0, min(1.0, image_quality))
            raw_score = ocr_conf * rule_reliability.get(field_name, 0.85) * quality_factor

            has_conflict = field_name in conflict_map
            has_warning = field_name in warn_fields
            has_error = field_name in error_fields
            has_anomaly = field_name in anomaly_set
            needs_confirm = has_conflict or has_warning or has_anomaly

            if is_blurry:
                raw_score *= 0.88
            if has_warning:
                raw_score *= 0.65
            if has_conflict:
                raw_score *= 0.60
            if needs_confirm:
                # Uncertain repairs or conflicts never present false High confidence.
                raw_score = min(raw_score, 0.65)

            clamped = round(max(0.05, min(1.0, raw_score)), 3)
            level = score_to_level(clamped)
            if level == "low" and field_name in ("full_name", "company", "phones", "address"):
                needs_confirm = True
            side = (source_sides or {}).get(
                field_name,
                (source_sides or {}).get("full_name", "front")
                if field_name in ("first_name", "last_name")
                else "front",
            )
            if side not in ("front", "back", "both", "none"):
                side = "front"

            field_issues = issues_by_field.get(field_name, [])
            if has_error:
                v_status = "error"
            elif has_warning or has_conflict or has_anomaly:
                v_status = "warning"
            else:
                v_status = "valid"

            v_msgs = [iss.message for iss in field_issues]
            if has_conflict:
                v_msgs.append(conflict_map[field_name].reason)
            v_message = " ".join(v_msgs) if v_msgs else None

            confirm_reason = reasons_map.get(field_name)
            if not confirm_reason and has_conflict:
                confirm_reason = conflict_map[field_name].reason
            elif not confirm_reason and v_msgs:
                confirm_reason = v_msgs[0]
            elif not confirm_reason and level == "low":
                confirm_reason = "Below 70% confidence — please verify against the card image."

            field_scores[field_name] = clamped
            fields_detail[field_name] = FieldConfidenceDetail(
                value=val,
                score=clamped,
                level=level,
                evidence=ev_lines[:5],
                source_side=side,  # type: ignore[arg-type]
                validation_status=v_status,  # type: ignore[arg-type]
                validation_message=v_message,
                needs_confirmation=needs_confirm,
                confirmation_reason=confirm_reason,
                candidates=cands_map.get(field_name, [])[:4],
            )

        core_weights = [
            field_scores[k]
            for k in ("full_name", "phones", "emails", "company", "job_title")
            if k in field_scores
        ]
        if core_weights:
            overall = sum(core_weights) / len(core_weights)
        elif field_scores:
            overall = sum(field_scores.values()) / len(field_scores)
        else:
            overall = 0.0

        overall_clamped = round(max(0.0, min(1.0, overall)), 3)
        return ConfidenceReport(
            overall_score=overall_clamped,
            overall_level=score_to_level(overall_clamped),
            field_scores=field_scores,
            fields=fields_detail,
        )

    def score(
        self,
        ocr: OCRResult,
        contact: ExtractedContactData,
        validation: ValidationResult,
    ) -> ConfidenceReport:
        return self.score_with_evidence(
            ocr_results=[ocr],
            contact=contact,
            validation=validation,
            evidence_map={},
        )
