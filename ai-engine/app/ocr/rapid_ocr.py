"""Multi-pass RapidOCR (PP-OCR ONNX) provider with orientation correction & deduplication."""

from difflib import SequenceMatcher
import io
import logging
import re
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app.contracts import OCRResult, OCRTextBlock, PreprocessedImage
from app.ocr.base import OCRProvider

logger = logging.getLogger(__name__)


def _quad_to_bbox(quad: Any, scale: float = 1.0) -> tuple[float, float, float, float] | None:
    try:
        xs = [float(pt[0]) / scale for pt in quad]
        ys = [float(pt[1]) / scale for pt in quad]
        return (min(xs), min(ys), max(xs), max(ys))
    except Exception:
        return None


def _quad_to_polygon(quad: Any, scale: float = 1.0) -> list[list[float]] | None:
    try:
        return [[float(pt[0]) / scale, float(pt[1]) / scale] for pt in quad]
    except Exception:
        return None


def _bbox_iou(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / max(1.0, area_a + area_b - inter)


def _rotate_png_bytes(img_bytes: bytes, angle_ccw: int) -> bytes:
    if angle_ccw % 360 == 0:
        return img_bytes
    pil = Image.open(io.BytesIO(img_bytes)).rotate(angle_ccw, expand=True)
    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    return buf.getvalue()


def _upscale_for_small_text(img_bytes: bytes, scale: float = 1.8) -> bytes:
    pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    nw = max(1, int(round(pil.width * scale)))
    nh = max(1, int(round(pil.height * scale)))
    up = pil.resize((nw, nh), Image.Resampling.LANCZOS)
    bgr = cv2.cvtColor(np.asarray(up), cv2.COLOR_RGB2BGR)
    gauss = cv2.GaussianBlur(bgr, (0, 0), sigmaX=1.0)
    crisp = cv2.addWeighted(bgr, 1.18, gauss, -0.18, 0)
    buf = io.BytesIO()
    Image.fromarray(cv2.cvtColor(crisp, cv2.COLOR_BGR2RGB)).save(buf, format="PNG")
    return buf.getvalue()


def _reading_score(item: tuple[Any, str, float]) -> float:
    """Balance recognition confidence with natural word spacing on valid tokens."""
    _quad, text, conf = item
    stripped = text.strip()
    if not stripped:
        return 0.0
    # Slight bonus when words have spaces rather than fused PascalCase/CamelCase chunks
    spaces = stripped.count(" ")
    if spaces > 0 and conf >= 0.78:
        space_bonus = min(0.045, spaces * 0.015)
    else:
        space_bonus = 0.0
    # Extra preference when email/URL punctuation was read cleanly
    punct_bonus = 0.025 if ("@" in stripped and "." in stripped.split("@", 1)[-1]) else 0.0
    return conf + space_bonus + punct_bonus


def _normalize_items(raw_items: list[Any], scale: float = 1.0) -> list[OCRTextBlock]:
    blocks: list[OCRTextBlock] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue
        quad, text_raw, score_raw = item[0], str(item[1]).strip(), item[2]
        if not text_raw:
            continue
        try:
            conf = min(1.0, max(0.0, float(score_raw)))
        except (TypeError, ValueError):
            conf = 0.0
        blocks.append(
            OCRTextBlock(
                text=text_raw,
                confidence=round(conf, 4),
                bounding_box=_quad_to_bbox(quad, scale=scale),
                polygon=_quad_to_polygon(quad, scale=scale),
                line_index=idx,
                block_index=idx,
            )
        )
    return blocks


def _sort_blocks_reading_order(blocks: list[OCRTextBlock]) -> list[OCRTextBlock]:
    """Order blocks cleanly top-to-bottom within visual rows (left-to-right on same baseline)."""
    if not blocks:
        return []
    boxes = [b.bounding_box for b in blocks if b.bounding_box is not None]
    if not boxes:
        return blocks
    heights = [max(4.0, b[3] - b[1]) for b in boxes]
    row_tol = max(10.0, float(np.median(heights)) * 0.55)

    def sort_key(blk: OCRTextBlock) -> tuple[int, float]:
        if blk.bounding_box is None:
            return (999999, 0.0)
        x1, y1, _x2, y2 = blk.bounding_box
        cy = (y1 + y2) * 0.5
        return (int(cy // row_tol), x1)

    ordered = sorted(blocks, key=sort_key)
    for i, blk in enumerate(ordered):
        blk.line_index = i
        blk.block_index = i
    return ordered


def _merge_pass_blocks(
    primary: list[OCRTextBlock], secondary: list[OCRTextBlock]
) -> list[OCRTextBlock]:
    """Combine complementary multi-pass OCR blocks without duplicating lines."""
    merged = list(primary)

    for sec in secondary:
        sec_text_low = re.sub(r"\s+", " ", sec.text.strip().lower())
        best_idx: int | None = None
        best_iou = 0.0

        for idx, cur in enumerate(merged):
            if cur.bounding_box and sec.bounding_box:
                iou = _bbox_iou(cur.bounding_box, sec.bounding_box)
                if iou > best_iou and iou >= 0.35:
                    best_iou = iou
                    best_idx = idx
                    continue
            cur_text_low = re.sub(r"\s+", " ", cur.text.strip().lower())
            if sec_text_low == cur_text_low or (
                len(sec_text_low) >= 4
                and SequenceMatcher(None, cur_text_low, sec_text_low).ratio() >= 0.85
            ):
                best_idx = idx
                best_iou = max(best_iou, 0.85)
                break

        if best_idx is not None:
            cur = merged[best_idx]
            cur_compact = re.sub(r"\s+", "", cur.text).lower()
            sec_compact = re.sub(r"\s+", "", sec.text).lower()
            # When two OCR passes read the exact same characters, prefer natural word spacing if confident
            if (
                cur_compact == sec_compact
                and sec.text.count(" ") > cur.text.count(" ")
                and sec.confidence >= 0.82
            ):
                merged[best_idx] = sec
            else:
                cur_score = _reading_score((None, cur.text, cur.confidence))
                sec_score = _reading_score((None, sec.text, sec.confidence))
                if sec_score > cur_score + 0.005:
                    merged[best_idx] = sec
        else:
            merged.append(sec)

    return _sort_blocks_reading_order(merged)


class RapidOCRProvider(OCRProvider):
    """Multi-pass on-server RapidOCR provider with upright auto-orientation & spatial ordering."""

    def __init__(self) -> None:
        self._engine: Any = None

    @property
    def provider_name(self) -> str:
        return "rapidocr-onnx"

    def _get_engine(self) -> Any:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            self._engine = RapidOCR()
        return self._engine

    def _run_on_bytes(self, image_bytes: bytes) -> list[Any]:
        engine = self._get_engine()
        result, _ = engine(image_bytes)
        return result or []

    def _is_majority_upside_down(
        self, image_bytes: bytes, raw_items: list[Any]
    ) -> bool:
        """Use RapidOCR's angle classifier directly on horizontal text boxes to catch 180° inversion."""
        engine = self._get_engine()
        cls_fn = getattr(engine, "text_cls", None)
        if not callable(cls_fn) or not raw_items:
            return False

        bgr = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            return False
        h, w = bgr.shape[:2]

        crops: list[np.ndarray] = []
        for item in raw_items[:8]:
            if not isinstance(item, (list, tuple)) or len(item) < 3:
                continue
            bbox = _quad_to_bbox(item[0])
            if bbox is None:
                continue
            x1 = max(0, int(bbox[0]))
            y1 = max(0, int(bbox[1]))
            x2 = min(w, int(bbox[2]) + 1)
            y2 = min(h, int(bbox[3]) + 1)
            if (x2 - x1) >= 12 and (y2 - y1) >= 8 and (x2 - x1) >= (y2 - y1):
                crops.append(bgr[y1:y2, x1:x2])

        if not crops:
            return False

        try:
            cls_res = cls_fn(crops)
            labels = cls_res[1] if isinstance(cls_res, tuple) and len(cls_res) >= 2 else []
        except Exception:
            return False

        w_0 = 0.0
        w_180 = 0.0
        for entry in labels or []:
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                label = str(entry[0])
                conf = float(entry[1])
                if label == "180":
                    w_180 += conf
                elif label == "0":
                    w_0 += conf
        return w_180 > w_0 and (w_180 / max(1, len(labels))) >= 0.55

    def _orient_upright(
        self, image_bytes: bytes, warnings: list[str]
    ) -> tuple[bytes, list[Any], int]:
        """Detect 0°/90°/180°/270° card orientation cleanly and return upright image + items."""
        total_angle = 0
        working_bytes = image_bytes
        raw_items = self._run_on_bytes(working_bytes)

        if not raw_items:
            for angle in (90, 180, 270):
                rotated_b = _rotate_png_bytes(image_bytes, angle)
                candidate = self._run_on_bytes(rotated_b)
                if candidate:
                    working_bytes = rotated_b
                    raw_items = candidate
                    total_angle = angle
                    break

        if not raw_items:
            return working_bytes, [], total_angle

        # Check if boxes are predominantly vertical (sideways 90°/270° capture)
        horiz_count = 0
        total_boxes = 0
        for item in raw_items:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                bbox = _quad_to_bbox(item[0])
                if bbox:
                    total_boxes += 1
                    if (bbox[2] - bbox[0]) >= (bbox[3] - bbox[1]):
                        horiz_count += 1

        if total_boxes > 0 and horiz_count < (total_boxes * 0.5):
            rotated_90 = _rotate_png_bytes(working_bytes, 90)
            cand_90 = self._run_on_bytes(rotated_90)
            if cand_90:
                working_bytes = rotated_90
                raw_items = cand_90
                total_angle = (total_angle + 90) % 360

        # Check if horizontally oriented text is upside-down (180°) via text_cls
        if self._is_majority_upside_down(working_bytes, raw_items):
            rotated_180 = _rotate_png_bytes(working_bytes, 180)
            cand_180 = self._run_on_bytes(rotated_180)
            if cand_180:
                working_bytes = rotated_180
                raw_items = cand_180
                total_angle = (total_angle + 180) % 360

        if total_angle != 0:
            warnings.append(f"Auto-corrected card orientation by {total_angle} degrees.")

        return working_bytes, raw_items, total_angle

    def recognize(self, image: PreprocessedImage) -> OCRResult:
        if not image.processed_bytes:
            return OCRResult(
                provider=self.provider_name,
                raw_text="",
                warnings=["No preprocessed image bytes provided to OCR."],
            )

        warnings: list[str] = []
        if image.is_blurry:
            warnings.append(
                f"Low image sharpness detected (blur_score={image.blur_score}). OCR accuracy may be reduced."
            )
        if image.glare_detected:
            warnings.append(
                "Bright glare/highlight detected on card surface; ran illumination normalization pass."
            )
        if image.quality_score < 0.4:
            warnings.append(
                f"Low overall image quality ({image.quality_score}). Consider retaking in brighter light."
            )

        # Pass 1: Clean/cropped image with automatic upright orientation detection
        upright_bytes, pass1_items, upright_angle = self._orient_upright(
            image.processed_bytes, warnings
        )
        merged_blocks = _sort_blocks_reading_order(_normalize_items(pass1_items, scale=1.0))

        # Evaluate whether Pass 2 (illumination-enhanced and/or small-font upscaled) is helpful
        box_heights = [
            b.bounding_box[3] - b.bounding_box[1]
            for b in merged_blocks
            if b.bounding_box is not None
        ]
        median_h = float(np.median(box_heights)) if box_heights else 0.0
        avg_conf = (
            sum(b.confidence for b in merged_blocks) / len(merged_blocks)
            if merged_blocks
            else 0.0
        )

        # Enhanced pass for glare, uneven lighting, blurry images, or sub-90% Pass-1 confidence
        if image.enhanced_bytes and (
            image.glare_detected
            or image.uneven_lighting
            or image.is_blurry
            or avg_conf < 0.90
            or len(merged_blocks) < 3
        ):
            enh_upright = _rotate_png_bytes(image.enhanced_bytes, upright_angle)
            pass2_items = self._run_on_bytes(enh_upright)
            if pass2_items:
                pass2_blocks = _normalize_items(pass2_items, scale=1.0)
                merged_blocks = _merge_pass_blocks(merged_blocks, pass2_blocks)

        # Small-font upscaled pass (recovers space separation on <=24px fonts, skipping already high-res captures)
        img_w = image.width_px or 1000
        img_h = image.height_px or 600
        if merged_blocks and max(img_w, img_h) < 1500 and (
            img_w <= 1050 or (median_h > 0 and median_h < 25.0)
        ):
            base_for_upscale = (
                _rotate_png_bytes(image.enhanced_bytes, upright_angle)
                if (image.enhanced_bytes and (image.uneven_lighting or image.glare_detected))
                else upright_bytes
            )
            scale = 1.8
            up_bytes = _upscale_for_small_text(base_for_upscale, scale=scale)
            pass3_items = self._run_on_bytes(up_bytes)
            if pass3_items:
                pass3_blocks = _normalize_items(pass3_items, scale=scale)
                merged_blocks = _merge_pass_blocks(merged_blocks, pass3_blocks)

        lines = [blk.text for blk in merged_blocks if blk.text.strip()]
        return OCRResult(
            provider=self.provider_name,
            raw_text="\n".join(lines),
            lines=lines,
            blocks=merged_blocks,
            languages_detected=["en"] if lines else [],
            warnings=warnings,
        )
