"""Optional Tesseract OCR provider adapter (supports eng/hin/tel/jpn when installed)."""

import io
import shutil
from typing import Iterable

from PIL import Image

from app.contracts import OCRResult, OCRTextBlock, PreprocessedImage
from app.ocr.base import OCRProvider


class TesseractOCRProvider(OCRProvider):
    """Provider adapter wrapping pytesseract with bounding-box extraction."""

    def __init__(self, languages: Iterable[str] = ("eng",)) -> None:
        self._languages = list(languages)

    @property
    def provider_name(self) -> str:
        return "tesseract-ocr"

    @staticmethod
    def is_available() -> bool:
        return shutil.which("tesseract") is not None

    def recognize(self, image: PreprocessedImage) -> OCRResult:
        if not self.is_available():
            raise RuntimeError(
                "Tesseract binary is not installed on this host."
            )
        if not image.processed_bytes:
            return OCRResult(
                provider=self.provider_name,
                raw_text="",
                warnings=["No image bytes available."],
            )

        import pytesseract

        pil_img = Image.open(io.BytesIO(image.processed_bytes))
        lang_arg = "+".join(self._languages)
        data = pytesseract.image_to_data(
            pil_img, lang=lang_arg, output_type=pytesseract.Output.DICT
        )

        grouped_lines: dict[tuple[int, int, int], list[tuple[str, float, tuple[float, float, float, float]]]] = {}
        count = len(data.get("text", []))
        for i in range(count):
            word = str(data["text"][i]).strip()
            if not word:
                continue
            conf_raw = float(data["conf"][i])
            conf = max(0.0, min(1.0, conf_raw / 100.0)) if conf_raw >= 0 else 0.0
            key = (
                int(data["block_num"][i]),
                int(data["par_num"][i]),
                int(data["line_num"][i]),
            )
            left = float(data["left"][i])
            top = float(data["top"][i])
            width = float(data["width"][i])
            height = float(data["height"][i])
            grouped_lines.setdefault(key, []).append(
                (word, conf, (left, top, left + width, top + height))
            )

        lines: list[str] = []
        blocks: list[OCRTextBlock] = []
        for idx, (key, words) in enumerate(grouped_lines.items()):
            line_text = " ".join(w[0] for w in words)
            avg_conf = sum(w[1] for w in words) / len(words)
            x1 = min(w[2][0] for w in words)
            y1 = min(w[2][1] for w in words)
            x2 = max(w[2][2] for w in words)
            y2 = max(w[2][3] for w in words)
            lines.append(line_text)
            blocks.append(
                OCRTextBlock(
                    text=line_text,
                    confidence=round(avg_conf, 4),
                    bounding_box=(x1, y1, x2, y2),
                    line_index=idx,
                    block_index=key[0],
                )
            )

        return OCRResult(
            provider=self.provider_name,
            raw_text="\n".join(lines),
            lines=lines,
            blocks=blocks,
            languages_detected=self._languages if lines else [],
        )
