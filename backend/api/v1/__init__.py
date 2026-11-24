from fastapi import APIRouter

from backend.api.v1 import cameras, system

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(cameras.router)
