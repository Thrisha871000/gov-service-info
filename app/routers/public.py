from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Notice, Service, ServiceDocument
from app.schemas.document import DocumentOut, ServiceDocuments
from app.schemas.notice import NoticeOut
from app.schemas.service import DepartmentOut, ServiceDetail, ServiceSummary
from app.services.notices import active_notice_rows
from app.services.status import Status, evaluate_status
from app.services.status_service import load_facts, utc_now

router = APIRouter(prefix="/api/v1", tags=["public"])

DbSession = Annotated[Session, Depends(get_db)]


def _aware(moment: datetime | None) -> datetime | None:
    """Mark a database time as UTC, so it is sent with a Z."""
    return None if moment is None else moment.replace(tzinfo=UTC)


def _summary(service: Service, status: Status) -> ServiceSummary:
    return ServiceSummary(
        id=service.id,
        name_en=service.name_en,
        name_kn=service.name_kn,
        department=DepartmentOut.model_validate(service.department),
        status=status,
    )


def _notice_out(notice: Notice, department, service: Service | None) -> NoticeOut:
    return NoticeOut(
        id=notice.id,
        title_en=notice.title_en,
        title_kn=notice.title_kn,
        body_en=notice.body_en,
        body_kn=notice.body_kn,
        severity=notice.severity,
        starts_at=_aware(notice.starts_at),
        expires_at=_aware(notice.expires_at),
        department=DepartmentOut.model_validate(department),
        service_id=notice.service_id,
        service_name_en=service.name_en if service else None,
    )


@router.get("/services", response_model=list[ServiceSummary])
def list_services(db: DbSession, q: Annotated[str | None, Query(max_length=100)] = None):
    query = select(Service).where(Service.is_active.is_(True)).order_by(Service.id)
    if q:
        query = query.where(Service.name_en.icontains(q, autoescape=True))
    now = utc_now()
    return [
        _summary(service, evaluate_status(load_facts(db, service, now)))
        for service in db.scalars(query).all()
    ]


@router.get("/services/{service_id}", response_model=ServiceDetail)
def get_service(service_id: int, db: DbSession):
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="Service not found")
    now = utc_now()
    facts = load_facts(db, service, now)
    summary = _summary(service, evaluate_status(facts))
    return ServiceDetail(
        **summary.model_dump(),
        description_en=service.description_en,
        description_kn=service.description_kn,
        last_confirmed_at=_aware(facts.last_confirmed_at),
        checked_at=_aware(now),
    )


@router.get("/services/{service_id}/documents", response_model=ServiceDocuments)
def get_service_documents(service_id: int, db: DbSession):
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="Service not found")
    documents = db.scalars(
        select(ServiceDocument)
        .where(ServiceDocument.service_id == service_id, ServiceDocument.is_active.is_(True))
        .order_by(ServiceDocument.sort_order, ServiceDocument.id)
    ).all()
    review_dates = [document.reviewed_on for document in documents]
    reviewed_on = None if not review_dates or None in review_dates else min(review_dates)
    return ServiceDocuments(
        service_id=service_id,
        reviewed_on=reviewed_on,
        documents=[DocumentOut.model_validate(document) for document in documents],
    )


@router.get("/notices", response_model=list[NoticeOut])
def list_notices(db: DbSession):
    rows = db.execute(active_notice_rows(utc_now())).all()
    return [_notice_out(notice, department, service) for notice, department, service in rows]


@router.get("/services/{service_id}/notices", response_model=list[NoticeOut])
def get_service_notices(service_id: int, db: DbSession):
    service = db.get(Service, service_id)
    if service is None or not service.is_active:
        raise HTTPException(status_code=404, detail="Service not found")
    query = active_notice_rows(utc_now()).where(
        Notice.department_id == service.department_id,
        or_(Notice.service_id.is_(None), Notice.service_id == service.id),
    )
    rows = db.execute(query).all()
    return [_notice_out(notice, department, svc) for notice, department, svc in rows]
