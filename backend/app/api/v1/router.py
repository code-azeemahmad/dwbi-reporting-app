from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    assistant,
    auth,
    dashboard,
    health,
    issues,
    maintenance,
    notifications,
    organization,
    signup,
    uploads,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(signup.router)
api_router.include_router(users.router)
api_router.include_router(organization.router)
api_router.include_router(issues.router)
api_router.include_router(maintenance.router)
api_router.include_router(uploads.router)
api_router.include_router(notifications.router)
api_router.include_router(dashboard.router)
api_router.include_router(analytics.router)
api_router.include_router(assistant.router)
