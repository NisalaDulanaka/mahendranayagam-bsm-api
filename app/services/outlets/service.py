"""Business logic for outlet management (PDF §3.4 — administrator-only for both create and edit,
always). The router calls this service; this service calls the repository. Keep HTTP concerns
(status codes, request parsing) out of this file — that's the router's job.
"""

import uuid

from repositories.outlets import OutletsRepository
from services.outlets.types import OutletCreate


class OutletsService:
    def __init__(self, repo: OutletsRepository | None = None) -> None:
        self._repo = repo or OutletsRepository()

    def list_outlets(self) -> list[dict]:
        return self._repo.list_all()

    def create_outlet(self, data: OutletCreate) -> dict:
        outlet_id = str(uuid.uuid4())
        return self._repo.create(outlet_id=outlet_id, name=data.name)
        # TODO (Phase 5): write an AuditLog entry for this create (PDF §10.1) once that repository exists.
