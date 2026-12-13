"""Local ONNX OCR provider using RapidOCR (PaddleOCR PP-OCR models)."""

import io
import logging
from typing import Any

from PIL import Image

from app.contracts import OCRResult, OCRTextBlock, PreprocessedImage
from app.ocr.base import OCRProvider

logger = logging.getLogger(__name__)


def _quad_to_bbox(quad: Any) -> tuple[float, float, float, float] | None:
    try:
        xs = [float(pt[0]) for pt in quad]
        ys = [float(pt[1]) for pt in quad]
        return (min(xs), min(ys), max(xs), max(ys))
    except Exception:
        return None


def _quad_to_polygon(quad: Any) -> list[list[float]] | None:
    try:
        return [[float(pt[0]), float(pt[1])] for pt in quad]
    except Exception:
        return None


class RapidOCRProvider(OCRProvider):
    """On-server local CPU OCR provider supporting Latin/English & CJK scripts.

    Note: RapidOCR's default bundled PP-OCR model supports Latin/English and
    Chinese/digits; Telugu/Hindi/Japanese multi-script cards require Tesseract
    traineddata or a dedicated cloud/multi-script engine.
    """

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
        if image.quality_score < 0.4:
            warnings.append(
                f"Low overall image quality ({image.quality_score}). Consider retaking in brighter light."
            )

        raw_items = self._run_on_bytes(image.processed_bytes)

        # Fallback rotation sweep (90/180/270) when card was captured sideways or upside-down
        if not raw_items:
            pil_img = Image.open(io.BytesIO(image.processed_bytes))
            for angle in (90, 180, 270):
                rotated = pil_img.rotate(angle, expand=True)
                buf = io.BytesIO()
                rotated.save(buf, format="PNG")
                candidate = self._run_on_bytes(buf.getvalue())
                if candidate:
                    raw_items = candidate
                    warnings.append(f"Recovered text after {angle}-degree rotation.")
                    break

        blocks: list[OCRTextBlock] = []
        lines: list[str] = []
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

            lines.append(text_raw)
            blocks.append(
                OCRTextBlock(
                    text=text_raw,
                    confidence=round(conf, 4),
                    bounding_box=_quad_to_bbox(quad),
                    polygon=_quad_to_polygon(quad),
                    line_index=idx,
                    block_index=idx,
                )
            )

        return OCRResult(
            provider=self.provider_name,
            raw_text="\n".join(lines),
            lines=lines,
            blocks=blocks,
            languages_detected=["en"] if lines else [],
            warnings=warnings,
        )
