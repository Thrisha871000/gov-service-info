from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Office(Base):
    __tablename__ = "offices"

    id: Mapped[int] = mapped_column(primary_key=True)
    name_en: Mapped[str] = mapped_column(String(150), unique=True)
    name_kn: Mapped[str | None] = mapped_column(String(150))
    address: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    departments: Mapped[list["Department"]] = relationship(back_populates="office")


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("office_id", "name_en", name="uq_department_office_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    office_id: Mapped[int] = mapped_column(ForeignKey("offices.id"))
    name_en: Mapped[str] = mapped_column(String(150))
    name_kn: Mapped[str | None] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    office: Mapped["Office"] = relationship(back_populates="departments")
    services: Mapped[list["Service"]] = relationship(back_populates="department")


class Service(Base):
    __tablename__ = "services"
    __table_args__ = (UniqueConstraint("department_id", "name_en", name="uq_service_dept_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    name_en: Mapped[str] = mapped_column(String(150))
    name_kn: Mapped[str | None] = mapped_column(String(150))
    description_en: Mapped[str | None] = mapped_column(Text)
    description_kn: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    department: Mapped["Department"] = relationship(back_populates="services")
