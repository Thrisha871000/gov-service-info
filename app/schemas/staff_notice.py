from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.service import DepartmentOut

Severity = Literal["info", "warning", "closure"]
State = Literal["scheduled", "active", "expired", "archived"]


class NoticeCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title_en: str = Field(min_length=1, max_length=100)
    title_kn: str | None = Field(default=None, max_length=100)
    body_en: str = Field(min_length=1, max_length=500)
    body_kn: str | None = Field(default=None, max_length=500)
    severity: Severity
    expires_at: AwareDatetime
    starts_at: AwareDatetime | None = None
    department_id: int | None = None
    service_id: int | None = None


class NoticeUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title_en: str | None = Field(default=None, min_length=1, max_length=100)
    title_kn: str | None = Field(default=None, max_length=100)
    body_en: str | None = Field(default=None, min_length=1, max_length=500)
    body_kn: str | None = Field(default=None, max_length=500)
    severity: Severity | None = None
    starts_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None
    service_id: int | None = None


class StaffNoticeOut(BaseModel):
    id: int
    department: DepartmentOut
    service_id: int | None
    service_name_en: str | None
    title_en: str
    title_kn: str | None
    body_en: str
    body_kn: str | None
    severity: Severity
    starts_at: datetime
    expires_at: datetime
    is_archived: bool
    state: State
    created_by_name: str
