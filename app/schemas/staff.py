from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.schemas.service import DepartmentOut
from app.services.status import Status

Reason = Literal["server_down", "power_cut", "staff_meeting", "maintenance", "other"]


class InterruptionCreate(BaseModel):
    reason: Reason
    details: str | None = Field(default=None, max_length=300)
    expected_end_at: AwareDatetime | None = None


class InterruptionOut(BaseModel):
    id: int
    service_id: int
    reason: str
    details: str | None
    started_at: datetime
    expected_end_at: datetime | None
    resolved_at: datetime | None


class ConfirmOut(BaseModel):
    service_id: int
    confirmed_at: datetime
    status: Status


class StaffServiceOut(BaseModel):
    id: int
    name_en: str
    department: DepartmentOut
    status: Status
    last_confirmed_at: datetime | None
    active_interruption: InterruptionOut | None
