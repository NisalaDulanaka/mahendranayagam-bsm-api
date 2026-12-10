"""Outlet management routes.

This is the Phase 1/3 "hello world" route proving the full stack end to end: Cognito-authenticated
request -> API Gateway JWT authorizer -> Lambda -> FastAPI -> service -> repository -> DynamoDB.
Later modules (Items, Purchases, ...) follow the same router -> service -> repository pattern
established here (see CLAUDE.md). Routers stay thin: no business logic, no repository calls directly —
only request/response wiring and the permission dependency.
"""

from fastapi import APIRouter, Depends

from services.auth.service import require
from services.auth.types import CurrentUser
from services.outlets.service import OutletsService
from services.outlets.types import OutletCreate, OutletOut

router = APIRouter(prefix="/outlets", tags=["outlets"])


def get_service() -> OutletsService:
    return OutletsService()


@router.get("", response_model=list[OutletOut])
def list_outlets(
    service: OutletsService = Depends(get_service),
    _user: CurrentUser = Depends(require("outlet_mgmt", "create")),
    # NOTE: listing outlets is read-only and arguably shouldn't require admin — loosen this once
    # a dedicated "view" action exists in services/auth/types.py. Left admin-only for now to keep
    # the Phase 1 skeleton's permission surface minimal and obviously correct.
) -> list[dict]:
    return service.list_outlets()


@router.post("", response_model=OutletOut, status_code=201)
def create_outlet(
    body: OutletCreate,
    service: OutletsService = Depends(get_service),
    _user: CurrentUser = Depends(require("outlet_mgmt", "create")),
) -> dict:
    return service.create_outlet(body)
