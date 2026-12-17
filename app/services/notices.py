from datetime import datetime

from sqlalchemy import case, or_, select

from app.models import Department, Notice, Service

SEVERITY_ORDER = case(
    (Notice.severity == "closure", 0),
    (Notice.severity == "warning", 1),
    else_=2,
)


def active_notice_rows(now: datetime):
    """Notices that citizens may see at this moment, with their department and service."""
    return (
        select(Notice, Department, Service)
        .join(Department, Department.id == Notice.department_id)
        .outerjoin(Service, Service.id == Notice.service_id)
        .where(
            Notice.is_archived.is_(False),
            Notice.starts_at <= now,
            Notice.expires_at > now,
            Department.is_active.is_(True),
            or_(Notice.service_id.is_(None), Service.is_active.is_(True)),
        )
        .order_by(SEVERITY_ORDER, Notice.starts_at.desc(), Notice.id.desc())
    )
