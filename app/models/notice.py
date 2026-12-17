from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Notice(Base):
    """An announcement shown to citizens between starts_at and expires_at (UTC)."""

    __tablename__ = "notices"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'warning', 'closure')", name="ck_notice_severity"),
        CheckConstraint("expires_at > starts_at", name="ck_notice_window"),
        Index("ix_notice_department_window", "department_id", "starts_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    service_id: Mapped[int | None] = mapped_column(ForeignKey("services.id"))
    title_en: Mapped[str] = mapped_column(String(100))
    title_kn: Mapped[str | None] = mapped_column(String(100))
    body_en: Mapped[str] = mapped_column(String(500))
    body_kn: Mapped[str | None] = mapped_column(String(500))
    severity: Mapped[str] = mapped_column(String(10))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_by: Mapped[int] = mapped_column(ForeignKey("staff_users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utc_now)
