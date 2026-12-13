"""Pillow + NumPy image preprocessing for business card OCR."""

import io
import logging

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

from app.contracts import ImageInput, PreprocessedImage
from app.preprocessing.base import ImagePreprocessor

logger = logging.getLogger(__name__)


def _estimate_laplacian_blur_score(gray_array: np.ndarray) -> float:
    """Compute Laplacian variance as a sharp-vs-blurry image quality metric."""
    if gray_array.shape[0] < 3 or gray_array.shape[1] < 3:
        return 0.0
    padded = gray_array.astype(np.float32)
    laplacian = (
        padded[:-2, 1:-1]
        + padded[2:, 1:-1]
        + padded[1:-1, :-2]
        + padded[1:-1, 2:]
        - 4.0 * padded[1:-1, 1:-1]
    )
    return float(np.var(laplacian))


class PillowImagePreprocessor(ImagePreprocessor):
    """Real image preprocessor: EXIF rotation, resolution check, blur detection & contrast."""

    MIN_LONG_EDGE_PX = 1000
    BLUR_VARIANCE_THRESHOLD = 45.0

    @property
    def name(self) -> str:
        return "pillow-preprocessor"

    def preprocess(self, image: ImageInput) -> PreprocessedImage:
        if not image.payload_bytes:
            return PreprocessedImage(
                image_id=image.image_id,
                normalized_format="image/png",
                applied_steps=["no_payload_bytes"],
                quality_score=0.0,
            )

        steps: list[str] = []
        raw_img = Image.open(io.BytesIO(image.payload_bytes))
        exif = raw_img.getexif()
        orientation = exif.get(274, 1) if exif else 1
        was_rotated = orientation != 1

        transposed = ImageOps.exif_transpose(raw_img)
        if was_rotated:
            steps.append(f"exif_transpose_{orientation}")

        rgb_img = transposed.convert("RGB")
        steps.append("rgb_normalize")

        width, height = rgb_img.size
        long_edge = max(width, height)
        if 0 < long_edge < self.MIN_LONG_EDGE_PX:
            scale = self.MIN_LONG_EDGE_PX / long_edge
            new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
            rgb_img = rgb_img.resize(new_size, Image.Resampling.LANCZOS)
            width, height = rgb_img.size
            steps.append("lanczos_upscale")

        gray = np.asarray(rgb_img.convert("L"))
        blur_score = round(_estimate_laplacian_blur_score(gray), 2)
        is_blurry = blur_score < self.BLUR_VARIANCE_THRESHOLD

        # Subtle contrast normalization for low-contrast captures without distorting text
        std_luma = float(np.std(gray))
        if std_luma < 35.0:
            rgb_img = ImageEnhance.Contrast(rgb_img).enhance(1.25)
            steps.append("adaptive_contrast_boost")

        out_buf = io.BytesIO()
        rgb_img.save(out_buf, format="PNG")
        processed_bytes = out_buf.getvalue()

        res_factor = min(1.0, max(width, height) / 1200.0)
        sharpness_factor = min(1.0, blur_score / 150.0)
        contrast_factor = min(1.0, std_luma / 50.0)
        quality_score = round(
            min(1.0, max(0.1, 0.45 * res_factor + 0.35 * sharpness_factor + 0.20 * contrast_factor)),
            3,
        )

        return PreprocessedImage(
            image_id=image.image_id,
            normalized_format="image/png",
            applied_steps=steps,
            quality_score=quality_score,
            processed_bytes=processed_bytes,
            width_px=width,
            height_px=height,
            blur_score=blur_score,
            is_blurry=is_blurry,
            was_rotated=was_rotated,
        )
