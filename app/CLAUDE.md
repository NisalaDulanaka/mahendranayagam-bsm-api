# app/ — code organization guidance

This file governs the FastAPI application specifically (`bsm-api/app/`). Read the root `CLAUDE.md` first
for the business rules (RBAC, calculation integrity, data model, PDF section references) — this file is
about *where code goes*, not what it must do.

## Layers: router → service → repository

Every domain (outlets, and everything added after it — items, purchases, daily stock, empties, day book,
access requests, audit) follows the same three-layer shape:

```
routers/<domain>.py              HTTP wiring only: path, status codes, Depends(...). No business logic,
                                  no repository calls. Calls exactly one service's methods.

services/<domain>/
  service.py                     The <Domain>Service class — business logic, calls the repository,
                                  returns plain dicts/models. Knows nothing about HTTP (no status codes,
                                  no FastAPI exceptions — see the one exception below).
  types.py                       Pydantic request/response schemas and any dataclasses for this domain.
                                  Never define these inline in the router file.
  utils/                         Helper functions used only by this domain's service. Create this folder
                                  only when such a helper actually exists — don't pre-create empty ones.

repositories/<domain>.py         One class per DynamoDB table (not nested under services/ — repositories
                                  are their own layer, parallel to services/, since a future service could
                                  in principle read more than one table).

services/utils/                  Helpers shared by *more than one* service. Don't put something here
                                  preemptively — move it here the moment a second service needs it, not
                                  before (see its own docstring).
```

`services/outlets/` is the reference implementation of this pattern — copy its shape for the next domain
rather than re-deriving it. `services/auth/` is also real code to copy for *auth/permission* concerns
specifically, but read its one deliberate deviation below before assuming every service looks like it.

## The one deliberate exception: `services/auth/service.py` is functions, not a class

Every other service is a class the router instantiates (`OutletsService()`) and calls methods on. Auth is
different: `get_current_user` and `require(resource_type, action)` are consumed via FastAPI's
`Depends(...)`, which wants a plain callable — wrapping them in a class instance
(`Depends(AuthService().require(...))`) would add ceremony without changing behavior, since auth has no
repository and holds no state between calls. If a genuinely stateful auth concern shows up later (e.g. a
real `AccessRequests` lookup needing a repository — see the `TODO (Phase 5)` in that file), it's fine for
`_has_active_grant` to become a method on a small class; the dependency *factory* (`require(...)`) can
still return a plain function.

Don't generalize from this exception: every other service (outlets and everything that follows) is a
class, full stop.

## Import style — root-relative, no leading dots

Imports are written as if `app/` is the import root (`from services.auth.service import require`, not
`from .services.auth.service import require` or `from ..auth import ...`). This isn't a style
preference — it's required for this app to behave identically under `uvicorn` (run from inside `app/`)
and under Lambda (where `PythonFunction` bundles `app/`'s *contents* as the deployment root, with no
parent package named `app` at all). See `lambda_handler.py`'s docstring and `conftest.py` for the two
places this matters for running locally vs. testing.

## Worked example: adding a new domain (e.g. "items")

1. `repositories/items.py` — `ItemsRepository`, one method per access pattern, boto3 resource API.
2. `services/items/types.py` — `ItemOut`, `ItemCreate`, etc.
3. `services/items/service.py` — `ItemsService(repo: ItemsRepository | None = None)`, methods like
   `list_items()`, `create_item(data: ItemCreate)`, calling `self._repo`.
4. `routers/items.py` — thin: `APIRouter`, a `get_service()` factory, routes that call
   `service.<method>(...)` and depend on `require(...)` from `services.auth.service`.
5. Register the router in `main.py`.
6. Tests in `tests/` (see "Suggested, not yet done" below for how this should probably evolve).

## Suggested refinements (not applied — flagging for a decision, not doing them unasked)

- **Services currently raise `HTTPException` only inside `services/auth/service.py`** (it has to — it's
  inherently request-bound, reading claims off the Lambda event). Every other service should return
  plain data and let the *router* decide what a missing/invalid result means in HTTP terms. If a domain
  service ever needs to signal "not found" or "conflict," prefer raising a plain Python exception (e.g. a
  shared `NotFoundError` in `services/utils/`) and registering a FastAPI exception handler in `main.py` to
  translate it — keeps services importable/testable without pulling in FastAPI's status codes.
- **Env var access is ad hoc** (`os.environ["TABLE_OUTLETS"]` inline in the repository). Worth a small
  `config.py` (e.g. via `pydantic-settings`) that declares every required env var once, so a missing one
  fails fast and clearly at startup instead of as a `KeyError` deep in a repository constructor — valuable
  once there are several tables' worth of env vars to track, not critical yet with just one.
- **`tests/` is currently flat.** As more domains get services, consider mirroring the source layout
  (`tests/services/outlets/test_service.py`, `tests/routers/test_outlets.py`) rather than one growing flat
  folder — easier to find the test for a given file, and keeps unit tests (service, mocked repository)
  separate from the current style of integration test (through the router via `TestClient`).
- **Naming note, not a suggestion to change anything**: FastAPI community convention often calls this
  file `schemas.py` rather than `types.py`, to distinguish Pydantic request/response models from plain
  internal types. Using `types.py` here because that's what was asked for — flagging only so it's a
  deliberate choice, not an oversight, if this code is ever compared against other FastAPI projects.
