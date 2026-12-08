"""Outlet management (PDF §3.4 — administrator-only for both create and edit, always).

This is the Phase 1/3 "hello world" route proving the full stack end to end: Cognito-authenticated
request -> API Gateway JWT authorizer -> Lambda -> FastAPI -> DynamoDB. Later modules (Items, Purchases,
...) follow the same repository -> router -> `require(...)` pattern established here.
"""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from auth import CurrentUser
from permissions import require
from repositories.outlets import OutletsRepository

router = APIRouter(prefix="/outlets", tags=["outlets"])


class OutletOut(BaseModel):
    outletId: str
    name: str
    active: bool


class OutletCreate(BaseModel):
    name: str


def get_repository() -> OutletsRepository:
    return OutletsRepository()


@router.get("", response_model=list[OutletOut])
def list_outlets(
    repo: OutletsRepository = Depends(get_repository),
    _user: CurrentUser = Depends(require("outlet_mgmt", "create")),
    # NOTE: listing outlets is read-only and arguably shouldn't require admin — loosen this once
    # a dedicated "view" action exists in permissions.py. Left admin-only for now to keep the
    # Phase 1 skeleton's permission surface minimal and obviously correct.
) -> list[dict]:
    return repo.list_all()


@router.post("", response_model=OutletOut, status_code=201)
def create_outlet(
    body: OutletCreate,
    repo: OutletsRepository = Depends(get_repository),
    _user: CurrentUser = Depends(require("outlet_mgmt", "create")),
) -> dict:
    outlet_id = str(uuid.uuid4())
    return repo.create(outlet_id=outlet_id, name=body.name)
    # TODO (Phase 5): write an AuditLog entry for this create (PDF §10.1) once that repository exists.
