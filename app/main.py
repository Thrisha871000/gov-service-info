from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.routers.admin import router as admin_router
from app.routers.auth import router as auth_router
from app.routers.public import router as public_router
from app.routers.staff import router as staff_router
from app.routers.staff_notices import router as staff_notices_router

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title=settings.app_name, version="0.1.0")
app.include_router(public_router)
app.include_router(auth_router)
app.include_router(staff_router)
app.include_router(staff_notices_router)
app.include_router(admin_router)

DbSession = Annotated[Session, Depends(get_db)]


@app.get("/api/v1/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.environment}


@app.get("/api/v1/health/db", tags=["system"])
def health_db(db: DbSession) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"database": "ok"}


# Must be last: it serves the web page for every address the API does not use.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
