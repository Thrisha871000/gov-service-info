from datetime import date, time

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, String, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class DepartmentSchedule(Base):
    """Normal weekly hours. weekday: 0 = Monday ... 6 = Sunday."""

    __tablename__ = "department_schedules"
    __table_args__ = (
        UniqueConstraint("department_id", "weekday", name="uq_schedule_dept_weekday"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_schedule_weekday"),
        CheckConstraint(
            "is_closed = 1 OR (opens_at IS NOT NULL AND closes_at IS NOT NULL "
            "AND closes_at > opens_at)",
            name="ck_schedule_times",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    weekday: Mapped[int]
    opens_at: Mapped[time | None] = mapped_column(Time)
    closes_at: Mapped[time | None] = mapped_column(Time)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


class DepartmentClosure(Base):
    """A holiday or special closure covering whole days, from starts_on to ends_on."""

    __tablename__ = "department_closures"
    __table_args__ = (CheckConstraint("ends_on >= starts_on", name="ck_closure_dates"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(String(200))
