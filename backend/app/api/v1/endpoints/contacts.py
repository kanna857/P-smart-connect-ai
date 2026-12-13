"""Authenticated saved contacts, duplicate check, enrichment, search & interactions API."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.auth import MessageResponse
from app.schemas.contact import (
    ContactCategory,
    ContactEnrichmentRequest,
    ContactEnrichmentResponse,
    ContactFacetsResponse,
    ContactInteractionCreateRequest,
    ContactInteractionResponse,
    ContactInteractionUpdateRequest,
    ContactSortBy,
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


@router.post("/enrich", response_model=ContactEnrichmentResponse)
def enrich_contact_draft(
    payload: ContactEnrichmentRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ContactEnrichmentResponse:
    return _get_contact_service(request).enrich_contact(current_user, payload)


@router.get("/facets", response_model=ContactFacetsResponse)
def get_contact_facets(
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ContactFacetsResponse:
    return _get_contact_service(request).get_facets(current_user)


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
    tags: list[str] | None = Query(default=None),
    category: ContactCategory | None = Query(default=None),
    favorites_only: bool = Query(default=False),
    recent_only: bool = Query(default=False),
    sort_by: ContactSortBy = Query(default="recent"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[SavedContactResponse]:
    return _get_contact_service(request).list_contacts(
        current_user,
        search=search,
        tag=tag,
        tags=tags,
        category=category,
        favorites_only=favorites_only,
        recent_only=recent_only,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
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


@router.get("/{contact_id}/interactions", response_model=list[ContactInteractionResponse])
def list_contact_interactions(
    contact_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[ContactInteractionResponse]:
    return _get_contact_service(request).list_interactions(current_user, str(contact_id))


@router.post(
    "/{contact_id}/interactions",
    response_model=ContactInteractionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_contact_interaction(
    contact_id: UUID,
    payload: ContactInteractionCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ContactInteractionResponse:
    return _get_contact_service(request).create_interaction(current_user, str(contact_id), payload)


@router.patch(
    "/{contact_id}/interactions/{interaction_id}",
    response_model=ContactInteractionResponse,
)
def update_contact_interaction(
    contact_id: UUID,
    interaction_id: UUID,
    payload: ContactInteractionUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ContactInteractionResponse:
    return _get_contact_service(request).update_interaction(
        current_user, str(contact_id), str(interaction_id), payload
    )


@router.delete(
    "/{contact_id}/interactions/{interaction_id}",
    response_model=MessageResponse,
)
def delete_contact_interaction(
    contact_id: UUID,
    interaction_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    res = _get_contact_service(request).delete_interaction(
        current_user, str(contact_id), str(interaction_id)
    )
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
