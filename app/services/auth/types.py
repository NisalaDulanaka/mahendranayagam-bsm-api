"""Shared types for the auth/permissions service. See services/auth/service.py for the logic that
uses these."""

from dataclasses import dataclass
from typing import Literal

Role = Literal["admin", "employee", "data_entry"]


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    role: Role
    outlet_id: str | None  # set for employee, None for admin/data_entry


ResourceType = Literal[
    "outlet_mgmt",
    "user_mgmt",
    "item",
    "company",
    "stock",
    "empties",
    "day_book",
    "purchase",
    "access_request",
]
Action = Literal["create", "correct"]

# Resource types an access grant is permitted to ever cover (PDF §9.2) — item/company creation is
# already open to everyone (§4.5) and editing them is permanently admin-only (§3.4), so grants never
# apply there; outlet_mgmt/user_mgmt are permanently restricted (§3.4) and never grantable either.
GRANTABLE_RESOURCE_TYPES: set[ResourceType] = {"stock", "empties", "day_book", "purchase"}

# Any authenticated user may create these, per PDF §4.5 (resolving the §3.4/§4.5 contradiction in
# favour of §4.5 — see CLAUDE.md).
OPEN_CREATE_RESOURCE_TYPES: set[ResourceType] = {"item", "company"}

ADMIN_ONLY_RESOURCE_TYPES: set[ResourceType] = {"outlet_mgmt", "user_mgmt"}
