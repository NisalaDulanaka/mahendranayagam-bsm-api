"""Request/response schemas for the outlets service."""

from pydantic import BaseModel


class OutletOut(BaseModel):
    outletId: str
    name: str
    active: bool


class OutletCreate(BaseModel):
    name: str
