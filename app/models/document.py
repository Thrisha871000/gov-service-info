from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ServiceDocument(Base):
    """One document a citizen should bring for a service."""

    __tablename__ = "service_documents"
    __table_args__ = (
        UniqueConstraint("service_id", "name_en", name="uq_document_service_name"),
        Index("ix_document_service_order", "service_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    name_en: Mapped[str] = mapped_column(String(150))
    name_kn: Mapped[str | None] = mapped_column(String(150))
    note_en: Mapped[str | None] = mapped_column(String(300))
    note_kn: Mapped[str | None] = mapped_column(String(300))
    is_required: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")
    reviewed_on: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
