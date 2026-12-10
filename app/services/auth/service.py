"""Resolves the caller's identity from the verified Cognito JWT, and the single place permission
rules live (PDF §3, §12.6 — must be server-side, unbypassable).

API Gateway's HTTP API JWT authorizer validates the token before the Lambda ever runs — `get_current_user`
only *reads* the already-verified claims, it does not re-validate the token. Mangum exposes the raw
Lambda event on `request.scope["aws.event"]`.

Every route depends on `require(resource_type, action)`, never a per-route ad hoc role check. It
enforces the *role-shape* of the rule (who can even attempt this, regardless of which outlet); each
router is still responsible for checking that an employee's target outlet matches their own
`outlet_id` (this module doesn't see the request body/path, only the caller's identity).

Local dev fallback: when running via `uvicorn` directly (no API Gateway in front), there's no JWT
authorizer to populate claims. Set `LOCAL_AUTH_BYPASS=1` to use a hardcoded dev identity instead —
never set that in a deployed environment.

TODO (Phase 5): "correct" for employees currently always fails here — wire in a real lookup against
the AccessRequests table (an active, unexpired, unrevoked grant for this user/outlet/resource_type)
once that table exists. Until then, only an administrator can correct anything, which is a safe
default: it's stricter than the final rule, not looser.

NOTE on this file's shape: unlike the per-entity services (e.g. services/outlets/service.py), this is
plain functions rather than a class with methods. FastAPI's dependency injection expects a callable it
can resolve via `Depends(...)`, and `require(...)` is a dependency *factory* — wrapping it in a class
instance would add ceremony (`AuthService().require(...)`) without changing what it does. Domain
services that call a repository and hold no framework-specific wiring are still classes, per CLAUDE.md.
"""

import os

from fastapi import Depends, HTTPException, Request, status

from services.auth.types import (
    ADMIN_ONLY_RESOURCE_TYPES,
    GRANTABLE_RESOURCE_TYPES,
    OPEN_CREATE_RESOURCE_TYPES,
    Action,
    CurrentUser,
    ResourceType,
)
from services.auth.utils.claims import extract_jwt_claims


def _dev_user() -> CurrentUser:
    return CurrentUser(user_id="dev-admin", role="admin", outlet_id=None)


def get_current_user(request: Request) -> CurrentUser:
    event = request.scope.get("aws.event")

    if event is None:
        if os.environ.get("LOCAL_AUTH_BYPASS") == "1":
            return _dev_user()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No verified identity on this request (set LOCAL_AUTH_BYPASS=1 for local dev).",
        )

    claims = extract_jwt_claims(event)
    role = claims.get("custom:role")
    outlet_id = claims.get("custom:outlet_id") or None
    user_id = claims.get("sub")

    if not user_id or role not in ("admin", "employee", "data_entry"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is missing required role/outlet claims.",
        )

    return CurrentUser(user_id=user_id, role=role, outlet_id=outlet_id)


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
