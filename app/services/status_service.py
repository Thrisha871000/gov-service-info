from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    DepartmentClosure,
    DepartmentSchedule,
    Service,
    ServiceConfirmation,
    ServiceInterruption,
)
from app.services.status import (
    Closure,
    DayHours,
    Interruption,
    Status,
    StatusFacts,
    evaluate_status,
)


def utc_now() -> datetime:
    """The current time in UTC, in whole seconds, without a time zone attached.

    MySQL DATETIME columns round fractions of a second, which could store a time
    that is later than "now". Working in whole seconds avoids that.
    """
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def load_facts(db: Session, service: Service, now: datetime) -> StatusFacts:
    schedules = db.scalars(
        select(DepartmentSchedule).where(DepartmentSchedule.department_id == service.department_id)
    ).all()
    closures = db.scalars(
        select(DepartmentClosure).where(DepartmentClosure.department_id == service.department_id)
    ).all()
    interruptions = db.scalars(
        select(ServiceInterruption).where(ServiceInterruption.service_id == service.id)
    ).all()
    last_confirmed_at = db.scalar(
        select(func.max(ServiceConfirmation.confirmed_at)).where(
            ServiceConfirmation.service_id == service.id
        )
    )
    return StatusFacts(
        now=now,
        weekly_hours={
            s.weekday: DayHours(opens_at=s.opens_at, closes_at=s.closes_at, is_closed=s.is_closed)
            for s in schedules
        },
        closures=[Closure(starts_on=c.starts_on, ends_on=c.ends_on) for c in closures],
        interruptions=[
            Interruption(
                started_at=i.started_at,
                expected_end_at=i.expected_end_at,
                resolved_at=i.resolved_at,
            )
            for i in interruptions
        ],
        last_confirmed_at=last_confirmed_at,
        freshness_hours=settings.freshness_hours,
    )


def get_service_status(db: Session, service: Service, now: datetime) -> Status:
    return evaluate_status(load_facts(db, service, now))
