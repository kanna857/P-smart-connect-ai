"""Layout-aware OCR line ordering and cautious OCR anomaly detection.

Design rule: Never silently convert uncertain OCR readings (such as AI/Al
confusion or missing domain punctuation) into unflagged confident fields.
Flag repaired candidates explicitly for user confirmation.
"""

from dataclasses import dataclass, field
import re
from typing import Literal

from app.contracts import OCRResult, OCRTextBlock

_VALID_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_BROKEN_DOT_EMAIL_RE = re.compile(
    r"^([A-Za-z0-9._%+\-]+)@([A-Za-z0-9\-]+?)(com|net|org|io|ai|co|dev|tech|app|edu|gov|uk|in|de|jp|sg|au|ca)$",
    re.IGNORECASE,
)
_KNOWN_TLDS = (
    "com",
    "net",
    "org",
    "io",
    "ai",
    "co",
    "dev",
    "tech",
    "app",
    "edu",
    "gov",
    "uk",
    "in",
    "de",
    "jp",
    "sg",
    "au",
    "ca",
)

_TECH_AI_CONTEXT = (
    "architect",
    "engineer",
    "developer",
    "scientist",
    "research",
    "labs",
    "solutions",
    "systems",
    "technologies",
    "technology",
    "robotics",
    "platform",
    "studio",
    "smartconnect",
    "generative",
    "machine learning",
    "head of al",
    "director of al",
    "vp of al",
    "chief al",
)


@dataclass
class OCRAnomalyFlag:
    """Represents an uncertain OCR reading or suggested correction awaiting user review."""

    field: str
    severity: Literal["info", "warning", "error"]
    original_text: str
    suggested_value: str | None
    message: str


@dataclass
class LayoutOrderedOCR:
    """Layout-clustered text lines and annotated geometry clues."""

    lines: list[str]
    layout_annotated_lines: list[str]
    multi_column_detected: bool
    block_confidences: list[float] = field(default_factory=list)
    line_heights: list[float] = field(default_factory=list)
    line_y_ratios: list[float] = field(default_factory=list)


def order_lines_with_layout(ocr_result: OCRResult) -> LayoutOrderedOCR:
    """Order OCR lines top-to-bottom within columns when true 2-column geometry exists."""
    blocks_with_boxes: list[tuple[OCRTextBlock, tuple[float, float, float, float]]] = [
        (blk, blk.bounding_box)
        for blk in ocr_result.blocks
        if blk.text.strip() and blk.bounding_box is not None
    ]

    if len(blocks_with_boxes) < 4:
        lines = (
            [ln.strip() for ln in ocr_result.raw_text.splitlines() if ln.strip()]
            if ocr_result.raw_text.strip()
            else [blk.text.strip() for blk in ocr_result.blocks if blk.text.strip()]
        )
        annotated = [
            f"[conf={blk.confidence:.2f}] {blk.text.strip()}"
            for blk in ocr_result.blocks
            if blk.text.strip()
        ] or [f"[line] {ln}" for ln in lines]
        heights = [
            round(blk.bounding_box[3] - blk.bounding_box[1], 1)
            if blk.bounding_box
            else 0.0
            for blk in ocr_result.blocks
            if blk.text.strip()
        ] or [0.0 for _ in lines]
        y_ratios = [round(i / max(1, len(lines)), 2) for i in range(len(lines))]
        return LayoutOrderedOCR(
            lines=lines,
            layout_annotated_lines=annotated,
            multi_column_detected=False,
            block_confidences=[blk.confidence for blk in ocr_result.blocks if blk.text.strip()],
            line_heights=heights,
            line_y_ratios=y_ratios,
        )

    min_x = min(box[0] for _, box in blocks_with_boxes)
    max_x = max(box[2] for _, box in blocks_with_boxes)
    min_y = min(box[1] for _, box in blocks_with_boxes)
    max_y = max(box[3] for _, box in blocks_with_boxes)
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)
    mid_x = min_x + span_x * 0.50

    left_col: list[tuple[OCRTextBlock, tuple[float, float, float, float]]] = []
    right_col: list[tuple[OCRTextBlock, tuple[float, float, float, float]]] = []
    spanning_count = 0

    for blk, box in blocks_with_boxes:
        x1, _y1, x2, _y2 = box
        center_x = (x1 + x2) * 0.5
        width_ratio = (x2 - x1) / span_x
        if width_ratio > 0.65:
            spanning_count += 1
        if center_x < mid_x:
            left_col.append((blk, box))
        else:
            right_col.append((blk, box))

    # Multi-column layout requires clean separation with multiple items in both halves
    # and without dominant wide header lines spanning across the gutter.
    left_right_overlap = False
    if left_col and right_col:
        max_left_edge = max(box[2] for _, box in left_col)
        min_right_edge = min(box[0] for _, box in right_col)
        left_right_overlap = max_left_edge > (min_right_edge + span_x * 0.12)

    is_multi_column = (
        len(left_col) >= 2
        and len(right_col) >= 2
        and spanning_count == 0
        and not left_right_overlap
    )

    if is_multi_column:
        left_sorted = sorted(left_col, key=lambda item: (round(item[1][1], 1), item[1][0]))
        right_sorted = sorted(right_col, key=lambda item: (round(item[1][1], 1), item[1][0]))
        ordered = [(b, box, "L") for b, box in left_sorted] + [
            (b, box, "R") for b, box in right_sorted
        ]
    else:
        ordered_raw = sorted(blocks_with_boxes, key=lambda item: (round(item[1][1], 1), item[1][0]))
        ordered = [(b, box, "C") for b, box in ordered_raw]

    lines = [blk.text.strip() for blk, _, _ in ordered]
    heights = [round(max(1.0, box[3] - box[1]), 1) for _, box, _ in ordered]
    y_ratios = [round((box[1] - min_y) / span_y, 2) for _, box, _ in ordered]
    annotated = [
        f"[col={col} y={y_ratios[i]:.2f} h={heights[i]:.0f} conf={blk.confidence:.2f}] {blk.text.strip()}"
        for i, (blk, box, col) in enumerate(ordered)
    ]
    return LayoutOrderedOCR(
        lines=lines,
        layout_annotated_lines=annotated,
        multi_column_detected=is_multi_column,
        block_confidences=[blk.confidence for blk, _, _ in ordered],
        line_heights=heights,
        line_y_ratios=y_ratios,
    )


def normalize_phone_spacing(raw_phone: str) -> tuple[str, bool]:
    """Normalize irregular OCR spacing inside phone strings while reporting if altered."""
    trimmed = raw_phone.strip(" .,-|:/")
    # Repair spaces between country '+' and digits, e.g. "+ 1 415 555 0192" -> "+1 415 555 0192"
    step1 = re.sub(r"^\+\s+", "+", trimmed)
    step2 = re.sub(r"\(\s*\+\s*", "(+", step1)
    step3 = re.sub(r"\s+", " ", step2)
    # Collapse single-digit gaps inside local digit runs like "5 5 5 - 0 1 9 2"
    if re.search(r"(?:\d\s){4,}\d", step3):
        digits_only = re.sub(r"[^\d+]", "", step3)
        return digits_only, digits_only != trimmed
    return step3, step3 != trimmed


def detect_email_anomaly(token: str) -> tuple[str | None, OCRAnomalyFlag | None]:
    """Extract a clean email or propose a flagged repair when a domain dot was dropped."""
    cleaned = token.strip(" ,;|()<>[]")
    # Fix accidental spaces around '@' or '.' e.g. "jane @ acme . io"
    compact = re.sub(r"\s*@\s*", "@", cleaned)
    compact = re.sub(r"\s*\.\s*", ".", compact)

    if _VALID_EMAIL_RE.match(compact):
        if compact != cleaned:
            return compact.lower(), OCRAnomalyFlag(
                field="emails",
                severity="warning",
                original_text=token,
                suggested_value=compact.lower(),
                message=f"OCR email spacing repaired from '{token}' to '{compact.lower()}' — please confirm.",
            )
        return compact.lower(), None

    broken = _BROKEN_DOT_EMAIL_RE.match(compact)
    if broken:
        local, stem, tld = broken.groups()
        # Only split if stem is at least 3 chars so short domains like "@gmail" aren't mangled
        if len(stem) >= 3:
            suggested = f"{local.lower()}@{stem.lower()}.{tld.lower()}"
            return suggested, OCRAnomalyFlag(
                field="emails",
                severity="warning",
                original_text=token,
                suggested_value=suggested,
                message=(
                    f"OCR read email '{token}' without a domain dot; inferred candidate "
                    f"'{suggested}' — confirmation required."
                ),
            )

    return None, None


def _insert_missing_dot_in_host(host: str) -> tuple[str, bool]:
    if "." in host:
        return host, False
    lowered = host.lower()
    for tld in sorted(_KNOWN_TLDS, key=len, reverse=True):
        if lowered.endswith(tld) and len(lowered) > len(tld) + 2:
            stem = lowered[: -len(tld)]
            return f"{stem}.{tld}", True
    return host, False


def detect_url_anomaly(token: str) -> tuple[str | None, OCRAnomalyFlag | None]:
    """Detect damaged scheme punctuation ('https/', 'https//') or missing TLD dot in URLs."""
    cleaned = token.strip(" ,;|()<>[]")
    # 1. Explicit damaged scheme: "https/domain" or "https//domain" or "http/domain"
    damaged_scheme = re.match(r"^(https?)(?::?//|/|:/)([^\s]+)$", cleaned, flags=re.IGNORECASE)
    if damaged_scheme:
        scheme = damaged_scheme.group(1).lower()
        rest = damaged_scheme.group(2)
        if not cleaned.lower().startswith(("http://", "https://")):
            parts = rest.split("/", 1)
            host_raw = parts[0]
            path = f"/{parts[1]}" if len(parts) > 1 else ""
            host_fixed, dotted = _insert_missing_dot_in_host(host_raw)
            suggested = f"{scheme}://{host_fixed}{path}"
            if "." in host_fixed:
                return suggested, OCRAnomalyFlag(
                    field="linkedin" if "linkedin.com" in host_fixed.lower() else "websites",
                    severity="warning",
                    original_text=token,
                    suggested_value=suggested,
                    message=(
                        f"OCR read damaged URL '{token}'; suggested candidate "
                        f"'{suggested}' — confirmation required."
                        if dotted or ":/" not in cleaned.lower()
                        else f"URL punctuation repaired from '{token}' to '{suggested}'."
                    ),
                )
            return None, OCRAnomalyFlag(
                field="websites",
                severity="warning",
                original_text=token,
                suggested_value=None,
                message=f"Incomplete URL token detected in OCR ('{token}') — manual review needed.",
            )

    return None, None


def detect_ai_al_confusion(
    line: str, role_context: Literal["job_title", "company", "other"]
) -> tuple[str, OCRAnomalyFlag | None]:
    """Flag potential 'AI' vs 'Al' OCR confusion strictly in tech/company context without assuming names."""
    if not re.search(r"\bAl\b", line):
        return line, None

    lowered = line.lower()
    has_tech_context = role_context in ("job_title", "company") and any(
        kw in lowered for kw in _TECH_AI_CONTEXT
    )
    if not has_tech_context:
        return line, None

    suggested = re.sub(r"\bAl\b", "AI", line)
    if suggested == line:
        return line, None

    field_name = "company" if role_context == "company" else "job_title"
    return suggested, OCRAnomalyFlag(
        field=field_name,
        severity="warning",
        original_text=line,
        suggested_value=suggested,
        message=(
            f"OCR read 'Al' in '{line}'; possible AI/Al glyph confusion "
            f"(suggested '{suggested}') — please confirm."
        ),
    )
