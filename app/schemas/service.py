from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.services.status import Status


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name_en: str
    name_kn: str | None


class ServiceSummary(BaseModel):
    id: int
    name_en: str
    name_kn: str | None
    department: DepartmentOut
    status: Status


class ServiceDetail(ServiceSummary):
    description_en: str | None
    description_kn: str | None
    last_confirmed_at: datetime | None
    checked_at: datetime
