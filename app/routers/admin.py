from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import AdminUser, CsrfProtected
from app.core.security import generate_temporary_password, hash_password
from app.db import get_db
from app.models import Department, StaffUser, UserSession
from app.schemas.admin import StaffCreate, StaffCreated, StaffOut
from app.schemas.service import DepartmentOut
from app.services import audit
from app.services.auth import normalise_email
from app.services.status_service import utc_now

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

DbSession = Annotated[Session, Depends(get_db)]


def _aware(moment: datetime | None) -> datetime | None:
    return None if moment is None else moment.replace(tzinfo=UTC)


def _staff_out(user: StaffUser, department: Department | None, now: datetime) -> StaffOut:
    return StaffOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        department=DepartmentOut.model_validate(department) if department else None,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        last_login_at=_aware(user.last_login_at),
        is_locked=user.locked_until is not None and user.locked_until > now,
    )


def _department_of(db: Session, user: StaffUser) -> Department | None:
    return db.get(Department, user.department_id) if user.department_id else None


def _get_staff(db: Session, staff_id: int) -> StaffUser:
    user = db.get(StaffUser, staff_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Staff account not found.")
    return user


def _never_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(admin: AdminUser, db: DbSession):
    query = select(Department).where(Department.is_active.is_(True)).order_by(Department.id)
    return db.scalars(query).all()


@router.get("/staff", response_model=list[StaffOut])
def list_staff(admin: AdminUser, db: DbSession):
    now = utc_now()
    rows = db.execute(
        select(StaffUser, Department)
        .outerjoin(Department, Department.id == StaffUser.department_id)
        .order_by(StaffUser.id)
    ).all()
    return [_staff_out(user, department, now) for user, department in rows]


@router.post("/staff", response_model=StaffCreated, status_code=201)
def create_staff(
    body: StaffCreate,
    admin: AdminUser,
    _csrf: CsrfProtected,
    response: Response,
    db: DbSession,
):
    email = normalise_email(body.email)
    department = db.get(Department, body.department_id)
    if department is None or not department.is_active:
        raise HTTPException(status_code=422, detail="Unknown department.")
    if db.scalar(select(StaffUser).where(StaffUser.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    temporary = generate_temporary_password()
    user = StaffUser(
        email=email,
        full_name=body.full_name,
        password_hash=hash_password(temporary),
        role="staff",
        department_id=department.id,
        must_change_password=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from None
    audit.record(
        db,
        admin,
        "staff.create",
        "staff_user",
        user.id,
        {"email": email, "role": "staff", "department_id": department.id},
    )
    db.commit()
    _never_cache(response)
    return StaffCreated(user=_staff_out(user, department, utc_now()), temporary_password=temporary)


@router.post("/staff/{staff_id}/deactivate", response_model=StaffOut)
def deactivate_staff(staff_id: int, admin: AdminUser, _csrf: CsrfProtected, db: DbSession):
    user = _get_staff(db, staff_id)
    if user.id == admin.id:
        raise HTTPException(status_code=409, detail="You cannot deactivate your own account.")
    if not user.is_active:
        raise HTTPException(status_code=409, detail="This account is already deactivated.")
    user.is_active = False
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    audit.record(db, admin, "staff.deactivate", "staff_user", user.id)
    db.commit()
    return _staff_out(user, _department_of(db, user), utc_now())


@router.post("/staff/{staff_id}/reactivate", response_model=StaffOut)
def reactivate_staff(staff_id: int, admin: AdminUser, _csrf: CsrfProtected, db: DbSession):
    user = _get_staff(db, staff_id)
    if user.is_active:
        raise HTTPException(status_code=409, detail="This account is already active.")
    user.is_active = True
    audit.record(db, admin, "staff.reactivate", "staff_user", user.id)
    db.commit()
    return _staff_out(user, _department_of(db, user), utc_now())


@router.post("/staff/{staff_id}/reset-password", response_model=StaffCreated)
def reset_staff_password(
    staff_id: int,
    admin: AdminUser,
    _csrf: CsrfProtected,
    response: Response,
    db: DbSession,
):
    user = _get_staff(db, staff_id)
    if user.id == admin.id:
        raise HTTPException(status_code=409, detail="Use 'change password' for your own account.")
    if not user.is_active:
        raise HTTPException(status_code=409, detail="Reactivate the account first.")

    temporary = generate_temporary_password()
    user.password_hash = hash_password(temporary)
    user.must_change_password = True
    user.failed_login_count = 0
    user.locked_until = None
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    audit.record(db, admin, "staff.reset_password", "staff_user", user.id)
    db.commit()
    _never_cache(response)
    return StaffCreated(
        user=_staff_out(user, _department_of(db, user), utc_now()),
        temporary_password=temporary,
    )
