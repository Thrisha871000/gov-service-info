from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.deps import CsrfProtected, CurrentSession
from app.db import get_db
from app.models import Service, ServiceConfirmation, ServiceInterruption
from app.schemas.service import DepartmentOut
from app.schemas.staff import ConfirmOut, InterruptionCreate, InterruptionOut, StaffServiceOut
from app.services import audit
from app.services.permissions import PermissionDenied, ensure_can_manage_service
from app.services.status import evaluate_status
from app.services.status_service import load_facts, utc_now

DbSession = Annotated[Session, Depends(get_db)]


def require_ready(current: CurrentSession) -> None:
    """Block everything except changing the password until the temporary one is replaced."""
    user, _ = current
    if user.must_change_password:
        raise HTTPException(status_code=403, detail="You must change your password first.")


router = APIRouter(
    prefix="/api/v1/staff",
    tags=["staff"],
    dependencies=[Depends(require_ready)],
)


def _aware(moment: datetime | None) -> datetime | None:
    return None if moment is None else moment.replace(tzinfo=UTC)


def _naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None)


def _load_service(db: Session, service_id: int, user) -> Service:
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="Service not found.")
    try:
        ensure_can_manage_service(user, service)
    except PermissionDenied:
        raise HTTPException(
            status_code=403,
            detail="You can only manage services in your own department.",
        ) from None
    return service


def _active_interruption(db: Session, service_id: int, now: datetime):
    """A reported problem that has not been resolved and has not passed its expected end."""
    return db.scalar(
        select(ServiceInterruption)
        .where(
            ServiceInterruption.service_id == service_id,
            ServiceInterruption.started_at <= now,
            ServiceInterruption.resolved_at.is_(None),
            or_(
                ServiceInterruption.expected_end_at.is_(None),
                ServiceInterruption.expected_end_at > now,
            ),
        )
        .limit(1)
    )


def _interruption_out(item: ServiceInterruption) -> InterruptionOut:
    return InterruptionOut(
        id=item.id,
        service_id=item.service_id,
        reason=item.reason,
        details=item.details,
        started_at=_aware(item.started_at),
        expected_end_at=_aware(item.expected_end_at),
        resolved_at=_aware(item.resolved_at),
    )


@router.post("/services/{service_id}/confirm", response_model=ConfirmOut, status_code=201)
def confirm_service(
    service_id: int,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    service = _load_service(db, service_id, user)
    now = utc_now()
    if _active_interruption(db, service.id, now) is not None:
        raise HTTPException(
            status_code=409,
            detail="A problem is still reported for this service. Mark it resolved first.",
        )
    db.add(ServiceConfirmation(service_id=service.id, confirmed_at=now))
    audit.record(db, user, "service.confirm", "service", service.id, now=now)
    db.commit()
    status = evaluate_status(load_facts(db, service, now))
    return ConfirmOut(service_id=service.id, confirmed_at=_aware(now), status=status)


@router.post(
    "/services/{service_id}/interruptions",
    response_model=InterruptionOut,
    status_code=201,
)
def report_interruption(
    service_id: int,
    body: InterruptionCreate,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    service = _load_service(db, service_id, user)
    now = utc_now()

    expected_end = None
    if body.expected_end_at is not None:
        expected_end = _naive_utc(body.expected_end_at)
        if expected_end <= now:
            raise HTTPException(status_code=422, detail="Expected end time must be in the future.")

    if _active_interruption(db, service.id, now) is not None:
        raise HTTPException(
            status_code=409,
            detail="A problem is already reported for this service.",
        )

    interruption = ServiceInterruption(
        service_id=service.id,
        reason=body.reason,
        details=body.details,
        started_at=now,
        expected_end_at=expected_end,
    )
    db.add(interruption)
    db.flush()
    audit.record(
        db,
        user,
        "interruption.report",
        "service",
        service.id,
        {
            "interruption_id": interruption.id,
            "reason": body.reason,
            "expected_end_at": expected_end.isoformat() if expected_end else None,
        },
        now=now,
    )
    db.commit()
    return _interruption_out(interruption)


@router.post("/interruptions/{interruption_id}/resolve", response_model=InterruptionOut)
def resolve_interruption(
    interruption_id: int,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    interruption = db.get(ServiceInterruption, interruption_id)
    if interruption is None:
        raise HTTPException(status_code=404, detail="Problem report not found.")
    service = _load_service(db, interruption.service_id, user)
    if interruption.resolved_at is not None:
        raise HTTPException(status_code=409, detail="This problem is already marked resolved.")

    now = utc_now()
    interruption.resolved_at = max(now, interruption.started_at)
    audit.record(
        db,
        user,
        "interruption.resolve",
        "service",
        service.id,
        {"interruption_id": interruption.id},
        now=now,
    )
    db.commit()
    return _interruption_out(interruption)


@router.get("/services", response_model=list[StaffServiceOut])
def list_my_services(current: CurrentSession, db: DbSession):
    user, _ = current
    query = select(Service).where(Service.is_active.is_(True)).order_by(Service.id)
    if user.role != "admin":
        query = query.where(Service.department_id == user.department_id)
    now = utc_now()
    items = []
    for service in db.scalars(query).all():
        facts = load_facts(db, service, now)
        active = _active_interruption(db, service.id, now)
        items.append(
            StaffServiceOut(
                id=service.id,
                name_en=service.name_en,
                department=DepartmentOut.model_validate(service.department),
                status=evaluate_status(facts),
                last_confirmed_at=_aware(facts.last_confirmed_at),
                active_interruption=_interruption_out(active) if active else None,
            )
        )
    return items
