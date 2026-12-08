"""The single place permission rules live (PDF §3, §12.6 — must be server-side, unbypassable).

Every route depends on `require(resource_type, action)`, never a per-route ad hoc role check. This
module enforces the *role-shape* of the rule (who can even attempt this, regardless of which outlet);
each router is still responsible for checking that an employee's target outlet matches their own
`outlet_id` (this module doesn't see the request body/path, only the caller's identity).

TODO (Phase 5): "correct" for employees currently always fails here — wire in a real lookup against the
AccessRequests table (an active, unexpired, unrevoked grant for this user/outlet/resource_type) once
that table exists. Until then, only an administrator can correct anything, which is a safe default: it's
stricter than the final rule, not looser.
"""

from typing import Literal

from fastapi import Depends, HTTPException, status

from auth import CurrentUser, get_current_user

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


def _has_active_grant(user: CurrentUser, resource_type: ResourceType) -> bool:
    # Phase 5: query AccessRequests for an approved, unexpired, unrevoked grant matching
    # (user.user_id, user.outlet_id, resource_type). Always False until that table/repo exists.
    return False


def require(resource_type: ResourceType, action: Action):
    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role == "admin":
            return user

        if resource_type in ADMIN_ONLY_RESOURCE_TYPES:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrator only.")

        if action == "create":
            if resource_type in OPEN_CREATE_RESOURCE_TYPES:
                return user  # any authenticated user, §4.5
            # stock / empties / day_book / purchase: employee (own outlet) or data_entry (any outlet).
            # Outlet-ownership and date-rule checks happen in the router, not here.
            return user

        if action == "correct":
            if user.role == "data_entry":
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Data entry users can never correct a saved record.")
            if resource_type in GRANTABLE_RESOURCE_TYPES and _has_active_grant(user, resource_type):
                return user
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only an administrator, or an employee with an active access grant, can correct this.",
            )

        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not permitted.")

    return dependency
