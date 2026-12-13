"""OCR provider contracts and concrete implementations."""

from app.ocr.base import MockOCRProvider, OCRProvider
from app.ocr.client_ocr import ClientOCRProvider
from app.ocr.rapid_ocr import RapidOCRProvider
from app.ocr.tesseract_ocr import TesseractOCRProvider

__all__ = [
    "ClientOCRProvider",
    "MockOCRProvider",
    "OCRProvider",
    "RapidOCRProvider",
    "TesseractOCRProvider",
]
