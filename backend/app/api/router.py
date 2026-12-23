from fastapi import APIRouter, Depends

from app.api.activity import router as activity_router
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.exports import router as exports_router
from app.api.generate import router as generate_router
from app.api.health import router as health_router
from app.api.records import router as records_router
from app.api.notifications import router as notifications_router
from app.api.settings import router as settings_router
from app.api.templates_api import router as templates_router
from app.core.csrf import require_csrf

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"])
# State-changing endpoints require CSRF token + origin validation (defense-in-depth with SameSite cookies).
api_router.include_router(records_router, prefix="/records", tags=["records"], dependencies=[Depends(require_csrf)])
api_router.include_router(settings_router, prefix="/settings", tags=["settings"], dependencies=[Depends(require_csrf)])
api_router.include_router(notifications_router, prefix="/notifications", tags=["notifications"], dependencies=[Depends(require_csrf)])
api_router.include_router(activity_router, prefix="/activity", tags=["activity"], dependencies=[Depends(require_csrf)])
api_router.include_router(templates_router, prefix="/templates", tags=["templates"], dependencies=[Depends(require_csrf)])
api_router.include_router(exports_router, prefix="/exports", tags=["exports"], dependencies=[Depends(require_csrf)])
api_router.include_router(generate_router, prefix="/generate", tags=["generate"], dependencies=[Depends(require_csrf)])
