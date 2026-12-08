# bsm-api

Backend for the Bar Stock Management System — Phase 1. AWS CDK (Python) infra + a FastAPI application
deployed as a single Lambda behind API Gateway.

## Requirements reference

The authoritative, signed-off requirements are in
[`docs/Bar-Stock-Management-System-Requirements.pdf`](docs/Bar-Stock-Management-System-Requirements.pdf).
See `CLAUDE.md` for how this repo maps to that document's sections.

The planning history behind this project (legacy system analysis, requirements evolution, the demo
prototype) lives in the separate planning repo, `Bar-stock-management`, at
`D:\dev\Bar-stock-management\docs\`. That context doesn't need to travel with this repo day to day, but is
worth a look if a requirement seems to have come from nowhere.

## Layout

```
infra/   CDK app (Python) — DataStack, AuthStack, ApiStack, EmailStack
app/     FastAPI application (Python) — runs on Lambda via Mangum, or locally via uvicorn
```

## Getting started

```powershell
# Infra
cd infra
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cdk synth

# App (local dev loop)
cd ..\app
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
$env:LOCAL_AUTH_BYPASS="1"; $env:TABLE_OUTLETS="bsm-dev-outlets"  # see app/auth.py
uvicorn main:app --reload

# Tests (from app/, with the same venv active)
pytest
```

Deploying (`cdk deploy`) requires AWS credentials and provisions real, billable resources — see
`docs/architecture notes` in the planning repo for the staged rollout plan before running it.
