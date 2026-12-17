from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.service import DepartmentOut


class NoticeOut(BaseModel):
    id: int
    title_en: str
    title_kn: str | None
    body_en: str
    body_kn: str | None
    severity: Literal["info", "warning", "closure"]
    starts_at: datetime
    expires_at: datetime
    department: DepartmentOut
    service_id: int | None
    service_name_en: str | None
