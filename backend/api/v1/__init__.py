from fastapi import APIRouter

from backend.api.v1 import cameras, reid, spatial, system, zones

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(cameras.router)
router.include_router(zones.router)
router.include_router(reid.router)
router.include_router(spatial.router)
