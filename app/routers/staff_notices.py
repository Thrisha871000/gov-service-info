from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CsrfProtected, CurrentSession
from app.db import get_db
from app.models import Department, Notice, Service, StaffUser
from app.routers.staff import require_ready
from app.schemas.service import DepartmentOut
from app.schemas.staff_notice import NoticeCreate, NoticeUpdate, StaffNoticeOut
from app.services import audit
from app.services.permissions import can_manage_department
from app.services.status_service import utc_now

MAX_NOTICE_LENGTH = timedelta(days=366)

router = APIRouter(
    prefix="/api/v1/staff/notices",
    tags=["staff"],
    dependencies=[Depends(require_ready)],
)

DbSession = Annotated[Session, Depends(get_db)]


def _aware(moment: datetime) -> datetime:
    return moment.replace(tzinfo=UTC)


def _naive_utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None)


def _state(notice: Notice, now: datetime) -> str:
    if notice.is_archived:
        return "archived"
    if now < notice.starts_at:
        return "scheduled"
    if now < notice.expires_at:
        return "active"
    return "expired"


def _build(notice, department, service, author, now) -> StaffNoticeOut:
    return StaffNoticeOut(
        id=notice.id,
        department=DepartmentOut.model_validate(department),
        service_id=notice.service_id,
        service_name_en=service.name_en if service else None,
        title_en=notice.title_en,
        title_kn=notice.title_kn,
        body_en=notice.body_en,
        body_kn=notice.body_kn,
        severity=notice.severity,
        starts_at=_aware(notice.starts_at),
        expires_at=_aware(notice.expires_at),
        is_archived=notice.is_archived,
        state=_state(notice, now),
        created_by_name=author.full_name,
    )


def _present(db: Session, notice: Notice, now: datetime) -> StaffNoticeOut:
    department = db.get(Department, notice.department_id)
    service = db.get(Service, notice.service_id) if notice.service_id else None
    author = db.get(StaffUser, notice.created_by)
    return _build(notice, department, service, author, now)


def _load(db: Session, notice_id: int, user: StaffUser) -> Notice:
    notice = db.get(Notice, notice_id)
    if notice is None:
        raise HTTPException(status_code=404, detail="Notice not found.")
    if not can_manage_department(user, notice.department_id):
        raise HTTPException(
            status_code=403,
            detail="You can only manage notices of your own department.",
        )
    return notice


def _check_window(starts: datetime, ends: datetime, now: datetime) -> None:
    if ends <= starts:
        raise HTTPException(status_code=422, detail="The expiry must be after the start time.")
    if ends <= now:
        raise HTTPException(status_code=422, detail="The expiry must be in the future.")
    if ends - starts > MAX_NOTICE_LENGTH:
        raise HTTPException(status_code=422, detail="A notice can last at most one year.")


def _check_service(db: Session, department_id: int, service_id: int | None) -> None:
    if service_id is None:
        return
    service = db.get(Service, service_id)
    if service is None or not service.is_active or service.department_id != department_id:
        raise HTTPException(
            status_code=422,
            detail="That service does not belong to the notice's department.",
        )


@router.get("", response_model=list[StaffNoticeOut])
def list_notices(current: CurrentSession, db: DbSession):
    user, _ = current
    query = (
        select(Notice, Department, Service, StaffUser)
        .join(Department, Department.id == Notice.department_id)
        .outerjoin(Service, Service.id == Notice.service_id)
        .join(StaffUser, StaffUser.id == Notice.created_by)
        .order_by(Notice.starts_at.desc(), Notice.id.desc())
        .limit(200)
    )
    if user.role != "admin":
        query = query.where(Notice.department_id == user.department_id)
    now = utc_now()
    return [
        _build(notice, department, service, author, now)
        for notice, department, service, author in db.execute(query).all()
    ]


@router.post("", response_model=StaffNoticeOut, status_code=201)
def create_notice(
    body: NoticeCreate,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    if user.role == "admin":
        if body.department_id is None:
            raise HTTPException(status_code=422, detail="Please choose a department.")
        department_id = body.department_id
    else:
        if body.department_id not in (None, user.department_id):
            raise HTTPException(
                status_code=403,
                detail="You can only post notices for your own department.",
            )
        department_id = user.department_id

    department = db.get(Department, department_id)
    if department is None or not department.is_active:
        raise HTTPException(status_code=422, detail="Unknown department.")
    if not can_manage_department(user, department.id):
        raise HTTPException(status_code=403, detail="You cannot manage this department.")

    now = utc_now()
    starts = max(_naive_utc(body.starts_at), now) if body.starts_at else now
    ends = _naive_utc(body.expires_at)
    _check_window(starts, ends, now)
    _check_service(db, department.id, body.service_id)

    notice = Notice(
        department_id=department.id,
        service_id=body.service_id,
        title_en=body.title_en,
        title_kn=body.title_kn or None,
        body_en=body.body_en,
        body_kn=body.body_kn or None,
        severity=body.severity,
        starts_at=starts,
        expires_at=ends,
        created_by=user.id,
    )
    db.add(notice)
    db.flush()
    audit.record(
        db,
        user,
        "notice.create",
        "notice",
        notice.id,
        {
            "department_id": department.id,
            "service_id": body.service_id,
            "severity": body.severity,
            "starts_at": starts.isoformat(),
            "expires_at": ends.isoformat(),
        },
        now=now,
    )
    db.commit()
    return _present(db, notice, now)


@router.patch("/{notice_id}", response_model=StaffNoticeOut)
def update_notice(
    notice_id: int,
    body: NoticeUpdate,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    notice = _load(db, notice_id, user)
    now = utc_now()
    fields = body.model_fields_set

    if not fields:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    for name in ("title_en", "body_en", "severity", "starts_at", "expires_at"):
        if name in fields and getattr(body, name) is None:
            raise HTTPException(status_code=422, detail=f"{name} cannot be empty.")
    if notice.is_archived:
        raise HTTPException(status_code=409, detail="This notice is archived. Create a new one.")
    if notice.expires_at <= now:
        raise HTTPException(status_code=409, detail="This notice has expired. Create a new one.")

    starts = notice.starts_at
    ends = notice.expires_at
    if "starts_at" in fields:
        requested = _naive_utc(body.starts_at)
        if requested != notice.starts_at:
            if notice.starts_at <= now:
                raise HTTPException(
                    status_code=409,
                    detail="This notice has already started. Its start time cannot be changed.",
                )
            starts = max(requested, now)
    if "expires_at" in fields:
        ends = _naive_utc(body.expires_at)
    _check_window(starts, ends, now)
    if "service_id" in fields:
        _check_service(db, notice.department_id, body.service_id)

    new_values = {"starts_at": starts, "expires_at": ends}
    for name in ("title_en", "title_kn", "body_en", "body_kn", "severity"):
        if name in fields:
            value = getattr(body, name)
            new_values[name] = (value or None) if name.endswith("_kn") else value
    if "service_id" in fields:
        new_values["service_id"] = body.service_id

    changed = sorted(name for name, value in new_values.items() if getattr(notice, name) != value)
    for name in changed:
        setattr(notice, name, new_values[name])
    if changed:
        audit.record(db, user, "notice.update", "notice", notice.id, {"fields": changed}, now=now)
    db.commit()
    return _present(db, notice, now)


@router.post("/{notice_id}/archive", response_model=StaffNoticeOut)
def archive_notice(
    notice_id: int,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, _ = current
    notice = _load(db, notice_id, user)
    if notice.is_archived:
        raise HTTPException(status_code=409, detail="This notice is already archived.")
    now = utc_now()
    notice.is_archived = True
    audit.record(db, user, "notice.archive", "notice", notice.id, now=now)
    db.commit()
    return _present(db, notice, now)
