from fastapi import APIRouter

from backend.api.v1 import (
    ai,
    analytics,
    auth,
    cameras,
    edge,
    incidents,
    models,
    reid,
    security,
    settings,
    spatial,
    system,
    zones,
)

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(cameras.router)
router.include_router(zones.router)
router.include_router(reid.router)
router.include_router(spatial.router)
router.include_router(models.router)
router.include_router(analytics.router)
router.include_router(ai.router)
router.include_router(settings.router)
router.include_router(auth.router)
router.include_router(incidents.router)
router.include_router(security.router)
router.include_router(edge.router)
