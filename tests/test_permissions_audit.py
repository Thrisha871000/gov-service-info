from datetime import datetime

import pytest
from sqlalchemy import select

from app.models import AuditLog, Department, StaffUser
from app.services import audit
from app.services.permissions import (
    PermissionDenied,
    can_manage_department,
    ensure_can_manage_service,
)

NOW = datetime(2026, 12, 1, 5, 0)


def make_user(db, email, role, department_id=None):
    user = StaffUser(
        email=email,
        full_name=email,
        password_hash="not-a-real-hash",
        role=role,
        department_id=department_id,
    )
    db.add(user)
    return user


@pytest.fixture
def people(db, data):
    revenue_id = data["income"].department_id
    other = Department(office_id=db.get(Department, revenue_id).office_id, name_en="Food")
    db.add(other)
    db.flush()
    staff = make_user(db, "staff@example.com", "staff", revenue_id)
    outsider = make_user(db, "outsider@example.com", "staff", other.id)
    admin = make_user(db, "admin@example.com", "admin")
    db.commit()
    return {
        "staff": staff,
        "outsider": outsider,
        "admin": admin,
        "revenue_id": revenue_id,
        "other_id": other.id,
    }


def test_admin_can_manage_any_department(people):
    assert can_manage_department(people["admin"], people["revenue_id"]) is True
    assert can_manage_department(people["admin"], people["other_id"]) is True


def test_staff_can_manage_their_own_department(people):
    assert can_manage_department(people["staff"], people["revenue_id"]) is True


def test_staff_cannot_manage_another_department(people):
    assert can_manage_department(people["staff"], people["other_id"]) is False
    assert can_manage_department(people["outsider"], people["revenue_id"]) is False


def test_deactivated_user_cannot_manage_anything(people, db):
    people["admin"].is_active = False
    db.commit()
    assert can_manage_department(people["admin"], people["revenue_id"]) is False


def test_ensure_allows_the_staff_members_own_service(people, data):
    ensure_can_manage_service(people["staff"], data["income"])


def test_ensure_refuses_another_departments_service(people, data):
    with pytest.raises(PermissionDenied):
        ensure_can_manage_service(people["outsider"], data["income"])


def test_audit_entry_is_saved_with_who_what_and_when(db, people):
    audit.record(
        db,
        people["staff"],
        "interruption.report",
        "service",
        7,
        {"reason": "server_down"},
        now=NOW,
    )
    db.commit()
    entry = db.scalar(select(AuditLog))
    assert entry.user_id == people["staff"].id
    assert entry.action == "interruption.report"
    assert entry.entity_type == "service"
    assert entry.entity_id == 7
    assert entry.details == {"reason": "server_down"}
    assert entry.occurred_at == NOW


def test_audit_entry_disappears_if_the_change_is_rolled_back(db, people):
    audit.record(db, people["staff"], "service.confirm", "service", 1)
    db.rollback()
    assert db.scalar(select(AuditLog)) is None


def test_details_that_look_like_secrets_are_refused(db, people):
    for key in ("password", "new_password", "csrf_token", "api_secret", "password_hash"):
        with pytest.raises(ValueError):
            audit.record(db, people["staff"], "x.y", "service", 1, {key: "value"})


def test_audit_entries_cannot_be_changed(db, people):
    entry = audit.record(db, people["staff"], "service.confirm", "service", 1)
    db.commit()
    entry.action = "something.else"
    with pytest.raises(RuntimeError):
        db.commit()
    db.rollback()


def test_audit_entries_cannot_be_deleted(db, people):
    entry = audit.record(db, people["staff"], "service.confirm", "service", 1)
    db.commit()
    db.delete(entry)
    with pytest.raises(RuntimeError):
        db.commit()
    db.rollback()


def test_audit_entry_without_a_time_gets_one_automatically(db, people):
    entry = audit.record(db, people["staff"], "service.confirm", "service", 1)
    db.commit()
    assert entry.occurred_at is not None
