from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.service import DepartmentOut

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class StaffCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)
    department_id: int


class StaffOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    department: DepartmentOut | None
    is_active: bool
    must_change_password: bool
    last_login_at: datetime | None
    is_locked: bool


class StaffCreated(BaseModel):
    user: StaffOut
    temporary_password: str
