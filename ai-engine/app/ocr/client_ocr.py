"""Adapter converting on-device mobile OCR output (ML Kit / Apple Vision) to OCRResult."""

from app.contracts import OCRResult, OCRTextBlock, PreprocessedImage
from app.ocr.base import OCRProvider


class ClientOCRProvider(OCRProvider):
    """Wraps OCR text blocks already recognized on-device (e.g. Google ML Kit)."""

    def __init__(
        self,
        source_name: str,
        lines: list[str],
        default_confidence: float = 0.85,
    ) -> None:
        self._source_name = source_name
        self._lines = [line.strip() for line in lines if line.strip()]
        self._default_confidence = default_confidence

    @property
    def provider_name(self) -> str:
        return self._source_name

    def recognize(self, image: PreprocessedImage) -> OCRResult:
        blocks = [
            OCRTextBlock(
                text=line,
                confidence=self._default_confidence,
                line_index=idx,
                block_index=idx,
            )
            for idx, line in enumerate(self._lines)
        ]
        return OCRResult(
            provider=self.provider_name,
            raw_text="\n".join(self._lines),
            lines=list(self._lines),
            blocks=blocks,
            languages_detected=["en"] if self._lines else [],
        )
