"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints.admin import router as admin_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.business_profiles import router as business_profiles_router
from app.api.v1.endpoints.connections import router as connections_router
from app.api.v1.endpoints.contacts import router as contacts_router
from app.api.v1.endpoints.discover import router as discover_router
from app.api.v1.endpoints.profiles import router as profiles_router
from app.api.v1.endpoints.public_profiles import router as public_profiles_router
from app.api.v1.endpoints.scans import router as scans_router
from app.api.v1.endpoints.system import router as system_router

api_v1_router = APIRouter()
api_v1_router.include_router(system_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(profiles_router)
api_v1_router.include_router(business_profiles_router)
api_v1_router.include_router(discover_router)
api_v1_router.include_router(connections_router)
api_v1_router.include_router(public_profiles_router)
api_v1_router.include_router(scans_router)
api_v1_router.include_router(contacts_router)
api_v1_router.include_router(admin_router)
