"""Card scan image upload, retrieval, and OCR extraction endpoints (Phase 3.1 + 3.2)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Body, Depends, File, Form, Request, UploadFile, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.extraction import (
    ExtractedContactResponse,
    OCRResultsResponse,
    ProcessScanRequest,
    UpdateExtractedContactRequest,
)
from app.schemas.scan import CaptureSource, ScannedCardResponse
from app.services.extraction_service import ExtractionService
from app.services.scan_service import ScanService

router = APIRouter(prefix="/scans", tags=["Card Scans"])


def _get_scan_service(request: Request) -> ScanService:
    return request.app.state.scan_service


def _get_extraction_service(request: Request) -> ExtractionService:
    return request.app.state.extraction_service


@router.post("/upload", response_model=ScannedCardResponse, status_code=status.HTTP_201_CREATED)
async def upload_card_scan(
    request: Request,
    front_image: UploadFile = File(...),
    back_image: UploadFile | None = File(default=None),
    capture_source: CaptureSource = Form(default="camera"),
    front_width_px: int | None = Form(default=None, ge=1),
    front_height_px: int | None = Form(default=None, ge=1),
    back_width_px: int | None = Form(default=None, ge=1),
    back_height_px: int | None = Form(default=None, ge=1),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ScannedCardResponse:
    front_bytes = await front_image.read()
    back_bytes = await back_image.read() if back_image is not None else None

    return _get_scan_service(request).upload_card_scan(
        current_user,
        front_bytes=front_bytes,
        front_content_type=front_image.content_type,
        back_bytes=back_bytes,
        back_content_type=back_image.content_type if back_image is not None else None,
        capture_source=capture_source,
        front_width_px=front_width_px,
        front_height_px=front_height_px,
        back_width_px=back_width_px,
        back_height_px=back_height_px,
    )


@router.get("", response_model=list[ScannedCardResponse])
def list_card_scans(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[ScannedCardResponse]:
    return _get_scan_service(request).list_scans(current_user)


@router.get("/{scan_id}", response_model=ScannedCardResponse)
def get_card_scan(
    scan_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ScannedCardResponse:
    return _get_scan_service(request).get_scan(current_user, str(scan_id))


@router.post("/{scan_id}/process", response_model=ExtractedContactResponse)
def process_card_scan(
    scan_id: UUID,
    request: Request,
    payload: ProcessScanRequest | None = Body(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractedContactResponse:
    return _get_extraction_service(request).start_processing(
        current_user,
        str(scan_id),
        payload or ProcessScanRequest(),
    )


@router.post("/{scan_id}/retry", response_model=ExtractedContactResponse)
def retry_card_scan_processing(
    scan_id: UUID,
    request: Request,
    payload: ProcessScanRequest | None = Body(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractedContactResponse:
    return _get_extraction_service(request).retry_processing(
        current_user,
        str(scan_id),
        payload or ProcessScanRequest(),
    )


@router.get("/{scan_id}/ocr", response_model=OCRResultsResponse)
def get_card_scan_ocr_results(
    scan_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> OCRResultsResponse:
    return _get_extraction_service(request).get_ocr_results(current_user, str(scan_id))


@router.get("/{scan_id}/extraction", response_model=ExtractedContactResponse)
def get_card_scan_extraction(
    scan_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractedContactResponse:
    return _get_extraction_service(request).get_extraction_results(current_user, str(scan_id))


@router.patch("/{scan_id}/extraction", response_model=ExtractedContactResponse)
def update_card_scan_extraction(
    scan_id: UUID,
    payload: UpdateExtractedContactRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ExtractedContactResponse:
    return _get_extraction_service(request).update_extracted_contact(
        current_user, str(scan_id), payload
    )


@router.get("/{scan_id}/image/{side}")
def get_card_scan_signed_image_url(
    scan_id: UUID,
    side: Literal["front", "back"],
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    return _get_extraction_service(request).get_signed_card_image_url(
        current_user, str(scan_id), side
    )
