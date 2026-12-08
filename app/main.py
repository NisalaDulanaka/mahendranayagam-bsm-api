from fastapi import FastAPI

from routers import outlets

app = FastAPI(title="Bar Stock Management System API")

app.include_router(outlets.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
