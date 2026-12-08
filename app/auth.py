"""Resolves the caller's identity from the verified Cognito JWT.

API Gateway's HTTP API JWT authorizer validates the token before the Lambda ever runs — this module
only *reads* the already-verified claims, it does not re-validate the token. Mangum exposes the raw
Lambda event on `request.scope["aws.event"]`.

Local dev fallback: when running via `uvicorn` directly (no API Gateway in front), there's no JWT
authorizer to populate claims. Set `LOCAL_AUTH_BYPASS=1` to use a hardcoded dev identity instead —
never set that in a deployed environment.
"""

import os
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException, Request, status

Role = Literal["admin", "employee", "data_entry"]


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    role: Role
    outlet_id: str | None  # set for employee, None for admin/data_entry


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

    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
    role = claims.get("custom:role")
    outlet_id = claims.get("custom:outlet_id") or None
    user_id = claims.get("sub")

    if not user_id or role not in ("admin", "employee", "data_entry"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is missing required role/outlet claims.",
        )

    return CurrentUser(user_id=user_id, role=role, outlet_id=outlet_id)
