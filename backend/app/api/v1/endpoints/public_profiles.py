"""Public business card lookup and privacy-filtered VCF download endpoints."""

from fastapi import APIRouter, Request, Response

from app.schemas.business_profile import PublicBusinessProfileResponse
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/public/profiles", tags=["Public Business Profiles"])


def _get_profile_service(request: Request) -> ProfileService:
    return request.app.state.profile_service


@router.get("/{slug}", response_model=PublicBusinessProfileResponse)
def get_public_profile(slug: str, request: Request) -> PublicBusinessProfileResponse:
    return _get_profile_service(request).get_public_profile_by_slug(slug)


@router.get("/{slug}/vcf")
def download_public_profile_vcf(slug: str, request: Request) -> Response:
    vcf_text, filename = _get_profile_service(request).export_public_profile_vcf(slug)
    return Response(
        content=vcf_text,
        media_type="text/vcard; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
