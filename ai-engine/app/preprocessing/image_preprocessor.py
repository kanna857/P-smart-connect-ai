"""OpenCV + Pillow adaptive image preprocessing for business card OCR (Phase 3.5.1)."""

import io
import logging
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.contracts import ImageInput, PreprocessedImage
from app.preprocessing.base import ImagePreprocessor

logger = logging.getLogger(__name__)


def _estimate_laplacian_blur_score(gray_array: np.ndarray) -> float:
    """Compute Laplacian variance as a sharp-vs-blurry image quality metric."""
    if gray_array.shape[0] < 3 or gray_array.shape[1] < 3:
        return 0.0
    lap = cv2.Laplacian(gray_array, cv2.CV_32F)
    return float(np.var(lap))


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 corner coordinates as [top-left, top-right, bottom-right, bottom-left]."""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _warp_four_points(bgr: np.ndarray, pts: np.ndarray) -> np.ndarray | None:
    rect = _order_quad_points(pts.astype(np.float32))
    tl, tr, br, bl = rect
    width_top = float(np.linalg.norm(tr - tl))
    width_bot = float(np.linalg.norm(br - bl))
    max_w = int(round(max(width_top, width_bot)))

    height_right = float(np.linalg.norm(tr - br))
    height_left = float(np.linalg.norm(tl - bl))
    max_h = int(round(max(height_right, height_left)))

    if max_w < 120 or max_h < 120:
        return None
    aspect = max_w / max(1, max_h)
    if not (1.15 <= aspect <= 2.7 or 0.37 <= aspect <= 0.87):
        return None

    dst = np.array(
        [[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(rect, dst)
    return cv2.warpPerspective(bgr, matrix, (max_w, max_h), flags=cv2.INTER_CUBIC)


def _detect_and_crop_card(bgr: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Detect business card quadrilateral/desk boundary and warp flat when surrounded by background."""
    h, w = bgr.shape[:2]
    frame_area = float(h * w)
    if frame_area <= 0 or min(h, w) < 160:
        return bgr, []

    # Run contour search on a lightweight proxy (max 1200px) so 12MP+ photos finish in <20ms
    proxy_scale = 1.0
    max_dim = max(h, w)
    if max_dim > 1200:
        proxy_scale = 1200.0 / max_dim
        pw, ph = max(1, int(round(w * proxy_scale))), max(1, int(round(h * proxy_scale)))
        proxy = cv2.resize(bgr, (pw, ph), interpolation=cv2.INTER_AREA)
    else:
        proxy = bgr

    ph, pw = proxy.shape[:2]
    proxy_area = float(ph * pw)
    gray = cv2.cvtColor(proxy, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 40, 130)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:8]

    for cnt in contours:
        area = float(cv2.contourArea(cnt))
        ratio = area / proxy_area
        if not (0.16 <= ratio <= 0.92):
            continue

        peri = cv2.arcLength(cnt, True)
        for eps in (0.02, 0.035, 0.05):
            approx = cv2.approxPolyDP(cnt, eps * peri, True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                full_pts = (approx.reshape(4, 2).astype(np.float32) / proxy_scale)
                warped = _warp_four_points(bgr, full_pts)
                if warped is not None:
                    return warped, ["card_boundary_detect", "perspective_warp"]

        # Fallback: rotated bounding box when corners are slightly rounded/clipped
        rect = cv2.minAreaRect(cnt)
        (_cx, _cy), (rw, rh), _ang = rect
        rect_area = float(rw * rh)
        if rect_area > 0 and (area / rect_area) >= 0.72 and (0.16 <= rect_area / proxy_area <= 0.92):
            box = (cv2.boxPoints(rect).astype(np.float32) / proxy_scale)
            warped = _warp_four_points(bgr, box)
            if warped is not None:
                return warped, ["card_boundary_detect", "min_area_crop"]

    return bgr, []


def _estimate_small_skew_angle(gray: np.ndarray) -> float:
    """Detect modest residual tilt (1.2° to 12°) from foreground ink components without disturbing 90° flips."""
    # Run adaptive threshold to find text strokes against background
    inv = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 11
    )
    # Connect horizontal glyphs slightly to form line segments
    horiz_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 2))
    dilated = cv2.dilate(inv, horiz_kernel, iterations=1)
    contours, _ = cv2.findContours(dilated, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    angles: list[float] = []
    for cnt in contours:
        if len(cnt) < 5:
            continue
        _center, (rw, rh), ang = cv2.minAreaRect(cnt)
        long_s, short_s = max(rw, rh), min(rw, rh)
        if long_s < 40 or short_s < 4 or (long_s / max(1.0, short_s)) < 2.2:
            continue
        # Normalize angle to (-45, 45)
        if rw < rh:
            ang += 90.0
        while ang > 45.0:
            ang -= 90.0
        while ang <= -45.0:
            ang += 90.0
        if 1.0 <= abs(ang) <= 12.0:
            angles.append(float(ang))

    if len(angles) < 3:
        return 0.0
    median_angle = float(np.median(angles))
    # Require consistent skew sign across lines
    same_sign = sum(1 for a in angles if (a > 0) == (median_angle > 0))
    if same_sign < len(angles) * 0.65:
        return 0.0
    return median_angle


def _deskew_small_angle(bgr: np.ndarray) -> tuple[np.ndarray, bool]:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    angle = _estimate_small_skew_angle(gray)
    if abs(angle) < 1.2:
        return bgr, False
    h, w = bgr.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), angle, 1.0)
    rotated = cv2.warpAffine(
        bgr,
        matrix,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return rotated, True


def _analyze_lighting(bgr: np.ndarray) -> tuple[bool, bool, float, float]:
    """Detect uneven shadows/glare, low-light captures, macro illumination variance, and contrast."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    l_ch = lab[:, :, 0].astype(np.float32)

    # Localized clipped-white highlight bloom (excludes uniform 255 digital white & uniform off-white paper)
    clipped_mask = (bgr[:, :, 0] >= 254) & (bgr[:, :, 1] >= 254) & (bgr[:, :, 2] >= 254)
    clipped_ratio = float(np.mean(clipped_mask))
    glare_detected = 0.015 <= clipped_ratio <= 0.65

    h, w = l_ch.shape
    grid_means: list[float] = []
    gh, gw = max(1, h // 4), max(1, w // 4)
    for r in range(4):
        for c in range(4):
            patch = l_ch[r * gh : min(h, (r + 1) * gh), c * gw : min(w, (c + 1) * gw)]
            if patch.size:
                grid_means.append(float(np.mean(patch)))
    macro_std = float(np.std(grid_means)) if grid_means else 0.0
    mean_l = float(np.mean(l_ch))
    std_l = float(np.std(l_ch))
    uneven_lighting = macro_std > 22.0 or mean_l < 115.0 or glare_detected
    return glare_detected, uneven_lighting, mean_l, std_l


def _build_enhanced_bgr(
    bgr: np.ndarray,
    *,
    glare_detected: bool,
    uneven_lighting: bool,
    is_blurry: bool,
    mean_l: float,
    std_l: float,
) -> tuple[np.ndarray, list[str]]:
    """Build non-destructive denoised, illumination-normalized, contrast+sharpness-enhanced variant."""
    steps: list[str] = []
    work = bgr.copy()

    # Estimate high-frequency noise on grayscale Laplacian vs local texture
    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    noise_est = float(np.median(np.abs(cv2.Laplacian(gray, cv2.CV_32F))))
    if noise_est > 14.0 or is_blurry:
        # Edge-preserving denoise keeps crisp glyph edges intact
        work = cv2.bilateralFilter(work, d=5, sigmaColor=24, sigmaSpace=24)
        steps.append("bilateral_denoise")

    lab = cv2.cvtColor(work, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)

    # Smooth background illumination normalization computed on 0.5x proxy (6x faster on high-res photos)
    if uneven_lighting or glare_detected:
        lh, lw = l_ch.shape
        small_w, small_h = max(32, lw // 2), max(32, lh // 2)
        l_small = cv2.resize(l_ch, (small_w, small_h), interpolation=cv2.INTER_AREA)
        ksize = max(21, (min(small_h, small_w) // 10) | 1)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
        bg_small = cv2.morphologyEx(l_small, cv2.MORPH_CLOSE, kernel).astype(np.float32)
        bg_small = cv2.GaussianBlur(bg_small, (0, 0), sigmaX=max(4.0, ksize * 0.25))
        bg_full = cv2.resize(bg_small, (lw, lh), interpolation=cv2.INTER_LINEAR)
        bg_safe = np.maximum(bg_full, 30.0)
        norm_l = np.clip((l_ch.astype(np.float32) / bg_safe) * 220.0, 0, 255).astype(np.uint8)
        # Blend normalized luminance safely so dark-ink vs colored headers don't invert or clip
        l_ch = cv2.addWeighted(norm_l, 0.72, l_ch, 0.28, 0)
        steps.append("illumination_glare_normalize")

    if std_l < 42.0 or mean_l < 130.0 or uneven_lighting:
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        l_ch = clahe.apply(l_ch)
        steps.append("clahe_contrast")

    merged = cv2.cvtColor(cv2.merge([l_ch, a_ch, b_ch]), cv2.COLOR_LAB2BGR)

    # Gentle unsharp mask to improve small-character & blurred-edge legibility without halos
    gaussian = cv2.GaussianBlur(merged, (0, 0), sigmaX=1.1)
    sharpened = cv2.addWeighted(merged, 1.24, gaussian, -0.24, 0)
    steps.append("gentle_unsharp_mask")
    return sharpened, steps


def _bgr_to_png_bytes(bgr: np.ndarray) -> bytes:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="PNG")
    return buf.getvalue()


class PillowImagePreprocessor(ImagePreprocessor):
    """Adaptive OpenCV + Pillow preprocessor with card crop, glare/lighting fix & non-destructive variants."""

    MIN_LONG_EDGE_PX = 1000
    MAX_LONG_EDGE_PX = 1800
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

        # Keep clean EXIF-corrected original RGB bytes before any cropping/enhancement
        orig_buf = io.BytesIO()
        rgb_img.save(orig_buf, format="PNG")
        original_bytes = orig_buf.getvalue()

        bgr = cv2.cvtColor(np.asarray(rgb_img), cv2.COLOR_RGB2BGR)

        # 1. Detect business card boundaries & correct perspective when card rests on a desk
        cropped_bgr, crop_steps = _detect_and_crop_card(bgr)
        if crop_steps:
            bgr = cropped_bgr
            steps.extend(crop_steps)

        # 2. Resolution-aware scaling (upscale <1000px; downscale >1800px phone photos for fast crisp OCR)
        h, w = bgr.shape[:2]
        long_edge = max(w, h)
        if long_edge > self.MAX_LONG_EDGE_PX:
            scale = self.MAX_LONG_EDGE_PX / long_edge
            new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
            pil_tmp = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).resize(
                (new_w, new_h), Image.Resampling.LANCZOS
            )
            bgr = cv2.cvtColor(np.asarray(pil_tmp), cv2.COLOR_RGB2BGR)
            h, w = bgr.shape[:2]
            steps.append("lanczos_downscale")
        elif 0 < long_edge < self.MIN_LONG_EDGE_PX:
            scale = self.MIN_LONG_EDGE_PX / long_edge
            new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
            pil_tmp = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).resize(
                (new_w, new_h), Image.Resampling.LANCZOS
            )
            bgr = cv2.cvtColor(np.asarray(pil_tmp), cv2.COLOR_RGB2BGR)
            h, w = bgr.shape[:2]
            steps.append("lanczos_upscale")

        if not crop_steps:
            deskewed_bgr, did_deskew = _deskew_small_angle(bgr)
            if did_deskew:
                bgr = deskewed_bgr
                was_rotated = True
                steps.append("deskew_tilt")

        # 3. Blur, glare & illumination quality analysis
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        blur_score = round(_estimate_laplacian_blur_score(gray), 2)
        is_blurry = blur_score < self.BLUR_VARIANCE_THRESHOLD
        glare_detected, uneven_lighting, mean_l, std_l = _analyze_lighting(bgr)

        if glare_detected:
            steps.append("glare_detected")
        if uneven_lighting:
            steps.append("uneven_lighting_detected")

        # 4. Build gentle enhanced variant alongside clean base image
        enhanced_bgr, enh_steps = _build_enhanced_bgr(
            bgr,
            glare_detected=glare_detected,
            uneven_lighting=uneven_lighting,
            is_blurry=is_blurry,
            mean_l=mean_l,
            std_l=std_l,
        )
        steps.extend(enh_steps)

        processed_bytes = _bgr_to_png_bytes(bgr)
        enhanced_bytes = _bgr_to_png_bytes(enhanced_bgr)

        res_factor = min(1.0, max(w, h) / 1200.0)
        sharpness_factor = min(1.0, blur_score / 150.0)
        contrast_factor = min(1.0, std_l / 50.0)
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
            original_bytes=original_bytes,
            enhanced_bytes=enhanced_bytes,
            width_px=w,
            height_px=h,
            blur_score=blur_score,
            is_blurry=is_blurry,
            was_rotated=was_rotated,
            glare_detected=glare_detected,
            uneven_lighting=uneven_lighting,
        )
