"""Authenticated saved contacts, duplicate check, merge & VCF export endpoints (Phase 3.3)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.auth import MessageResponse
from app.schemas.contact import (
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    SavedContactCreateRequest,
    SavedContactResponse,
    SavedContactUpdateRequest,
)
from app.services.contact_service import ContactService

router = APIRouter(prefix="/contacts", tags=["Saved Contacts"])


def _get_contact_service(request: Request) -> ContactService:
    return request.app.state.contact_service


@router.post("/check-duplicates", response_model=DuplicateCheckResponse)
def check_duplicate_contacts(
    payload: DuplicateCheckRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DuplicateCheckResponse:
    return _get_contact_service(request).check_duplicates(current_user, payload)


@router.post("", response_model=SavedContactResponse, status_code=status.HTTP_201_CREATED)
def save_verified_contact(
    payload: SavedContactCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SavedContactResponse:
    return _get_contact_service(request).save_contact(current_user, payload)


@router.get("", response_model=list[SavedContactResponse])
def list_saved_contacts(
    request: Request,
    search: str | None = Query(default=None, max_length=120),
    tag: str | None = Query(default=None, max_length=60),
    recent_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[SavedContactResponse]:
    return _get_contact_service(request).list_contacts(
        current_user,
        search=search,
        tag=tag,
        recent_only=recent_only,
    )


@router.get("/{contact_id}", response_model=SavedContactResponse)
def get_saved_contact(
    contact_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SavedContactResponse:
    return _get_contact_service(request).get_contact(current_user, str(contact_id))


@router.patch("/{contact_id}", response_model=SavedContactResponse)
def update_saved_contact(
    contact_id: UUID,
    payload: SavedContactUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SavedContactResponse:
    return _get_contact_service(request).update_contact(current_user, str(contact_id), payload)


@router.delete("/{contact_id}", response_model=MessageResponse)
def delete_saved_contact(
    contact_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    res = _get_contact_service(request).delete_contact(current_user, str(contact_id))
    return MessageResponse(message=res["message"])


@router.get("/{contact_id}/vcf")
def download_saved_contact_vcf(
    contact_id: UUID,
    request: Request,
    share_email: bool | None = Query(default=None),
    share_phone: bool | None = Query(default=None),
    share_company: bool | None = Query(default=None),
    share_address: bool | None = Query(default=None),
    share_notes: bool | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Response:
    vcf_text, filename = _get_contact_service(request).export_contact_vcf(
        current_user,
        str(contact_id),
        share_email=share_email,
        share_phone=share_phone,
        share_company=share_company,
        share_address=share_address,
        share_notes=share_notes,
    )
    return Response(
        content=vcf_text,
        media_type="text/vcard; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
