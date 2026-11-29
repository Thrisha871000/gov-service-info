from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ServiceInterruption(Base):
    """A reported problem with a service. All times are stored in UTC."""

    __tablename__ = "service_interruptions"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('server_down', 'power_cut', 'staff_meeting', 'maintenance', 'other')",
            name="ck_interruption_reason",
        ),
        CheckConstraint(
            "expected_end_at IS NULL OR expected_end_at > started_at",
            name="ck_interruption_expected_end",
        ),
        CheckConstraint(
            "resolved_at IS NULL OR resolved_at >= started_at",
            name="ck_interruption_resolved",
        ),
        Index("ix_interruption_service_started", "service_id", "started_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    reason: Mapped[str] = mapped_column(String(30))
    details: Mapped[str | None] = mapped_column(String(300))
    started_at: Mapped[datetime] = mapped_column(DateTime)
    expected_end_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class ServiceConfirmation(Base):
    """Staff confirmed the service is operating normally. Time stored in UTC."""

    __tablename__ = "service_confirmations"
    __table_args__ = (Index("ix_confirmation_service_time", "service_id", "confirmed_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime)
