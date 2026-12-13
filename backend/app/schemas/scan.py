"""Pydantic schemas for Phase 3.1 scanned business card capture and upload."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

CaptureSource = Literal["camera", "gallery", "mixed"]
ProcessingStatus = Literal["pending", "processing", "completed", "failed"]


class ScannedCardResponse(BaseModel):
    id: str
    user_id: str
    storage_bucket: str
    storage_path: str
    mime_type: str
    file_size_bytes: int | None = None
    back_storage_path: str | None = None
    back_mime_type: str | None = None
    back_file_size_bytes: int | None = None
    capture_source: CaptureSource = "camera"
    front_width_px: int | None = None
    front_height_px: int | None = None
    back_width_px: int | None = None
    back_height_px: int | None = None
    image_sha256: str | None = None
    back_image_sha256: str | None = None
    processing_status: ProcessingStatus = "pending"
    error_message: str | None = None
    retry_count: int = 0
    last_processed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
