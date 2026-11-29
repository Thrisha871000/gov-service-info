from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.routers.public import router as public_router

app = FastAPI(title=settings.app_name, version="0.1.0")
app.include_router(public_router)

DbSession = Annotated[Session, Depends(get_db)]


@app.get("/api/v1/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.get("/api/v1/health/db", tags=["system"])
def health_db(db: DbSession) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"database": "ok"}
