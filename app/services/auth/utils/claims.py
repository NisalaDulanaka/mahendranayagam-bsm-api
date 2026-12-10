"""Pure helpers for pulling identity claims out of the raw Lambda/API Gateway event.

No FastAPI, no exceptions, no decisions about what a missing claim *means* — that's the service's job
(services/auth/service.py). This file only knows how to find the claims dict inside the event shape
API Gateway's HTTP API JWT authorizer produces.
"""


def extract_jwt_claims(event: dict) -> dict:
    return event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims", {})
