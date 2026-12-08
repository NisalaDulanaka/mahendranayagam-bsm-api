"""Lambda entry point. Kept separate from main.py so `uvicorn main:app` works unchanged for local dev
without ever importing Mangum (which has no reason to be a local-dev dependency path)."""

from mangum import Mangum

from main import app

handler = Mangum(app)
