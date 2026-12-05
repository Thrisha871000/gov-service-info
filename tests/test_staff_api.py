from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models import (
    AuditLog,
    Department,
    Service,
    ServiceConfirmation,
    ServiceInterruption,
    StaffUser,
)
from app.services.status import Status
from app.services.status_service import get_service_status

PHRASE = "correct horse battery"
PASSWORD_HASH = hash_password(PHRASE)
IST_OFFSET = timedelta(hours=5, minutes=30)
NOW = datetime(2026, 12, 1, 11, 0) - IST_OFFSET  # Tuesday, 11:00 Indian time
LATER = "2026-12-01T08:30:00Z"  # 14:00 Indian time


@pytest.fixture(autouse=True)
def frozen_time(monkeypatch):
    monkeypatch.setattr("app.routers.staff.utc_now", lambda: NOW)


def make_user(db, email, role, department_id=None, must_change=False):
    user = StaffUser(
        email=email,
        full_name=email,
        password_hash=PASSWORD_HASH,
        role=role,
        department_id=department_id,
        must_change_password=must_change,
    )
    db.add(user)
    return user


@pytest.fixture
def world(db, data):
    revenue = db.get(Department, data["income"].department_id)
    food = Department(office_id=revenue.office_id, name_en="Food")
    db.add(food)
    db.flush()
    ration = Service(department_id=food.id, name_en="Ration card")
    db.add(ration)
    make_user(db, "staff@example.com", "staff", revenue.id)
    make_user(db, "outsider@example.com", "staff", food.id)
    make_user(db, "admin@example.com", "admin")
    make_user(db, "newbie@example.com", "staff", revenue.id, must_change=True)
    db.commit()
    return {
        "income": data["income"],
        "caste": data["caste"],
        "hidden": data["hidden"],
        "ration": ration,
    }


def login_as(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PHRASE})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def confirm(client, service, headers=None):
    return client.post(f"/api/v1/staff/services/{service.id}/confirm", headers=headers or {})


def report(client, service, headers=None, **body):
    payload = {"reason": "server_down", **body}
    return client.post(
        f"/api/v1/staff/services/{service.id}/interruptions",
        json=payload,
        headers=headers or {},
    )


def resolve(client, interruption_id, headers=None):
    return client.post(
        f"/api/v1/staff/interruptions/{interruption_id}/resolve", headers=headers or {}
    )


def test_confirm_requires_login(client, world):
    assert confirm(client, world["income"]).status_code == 401


def test_confirm_without_csrf_header_is_refused(client, db, world):
    login_as(client, "staff@example.com")
    response = confirm(client, world["income"])
    assert response.status_code == 403
    assert "CSRF" in response.json()["detail"]
    assert db.scalar(select(ServiceConfirmation)) is None


def test_staff_can_confirm_their_own_service(client, db, world):
    headers = login_as(client, "staff@example.com")
    response = confirm(client, world["income"], headers)
    assert response.status_code == 201
    assert response.json()["status"] == "confirmed_operating"
    assert db.scalar(select(ServiceConfirmation)).confirmed_at == NOW
    entry = db.scalar(select(AuditLog))
    staff = db.scalar(select(StaffUser).where(StaffUser.email == "staff@example.com"))
    assert entry.action == "service.confirm"
    assert entry.entity_id == world["income"].id
    assert entry.user_id == staff.id


def test_staff_cannot_confirm_another_departments_service(client, db, world):
    headers = login_as(client, "outsider@example.com")
    assert confirm(client, world["income"], headers).status_code == 403
    assert db.scalar(select(ServiceConfirmation)) is None
    assert db.scalar(select(AuditLog)) is None


def test_admin_can_confirm_any_department(client, world):
    headers = login_as(client, "admin@example.com")
    assert confirm(client, world["ration"], headers).status_code == 201
    assert confirm(client, world["income"], headers).status_code == 201


def test_confirm_unknown_service_is_404(client, world):
    headers = login_as(client, "admin@example.com")
    response = client.post("/api/v1/staff/services/9999/confirm", headers=headers)
    assert response.status_code == 404


def test_confirm_inactive_service_is_404(client, world):
    headers = login_as(client, "admin@example.com")
    assert confirm(client, world["hidden"], headers).status_code == 404


def test_user_who_must_change_password_is_blocked(client, world):
    headers = login_as(client, "newbie@example.com")
    response = confirm(client, world["income"], headers)
    assert response.status_code == 403
    assert "password" in response.json()["detail"].lower()


def test_reported_problem_makes_the_service_unavailable(client, db, world):
    headers = login_as(client, "staff@example.com")
    response = report(client, world["income"], headers, details="Server is down")
    assert response.status_code == 201
    assert response.json()["started_at"] == "2026-12-01T05:30:00Z"
    assert get_service_status(db, world["income"], NOW) == Status.UNAVAILABLE


def test_report_with_expected_end_time(client, db, world):
    headers = login_as(client, "staff@example.com")
    response = report(client, world["income"], headers, expected_end_at=LATER)
    assert response.status_code == 201
    assert response.json()["expected_end_at"] == LATER
    assert db.scalar(select(ServiceInterruption)).expected_end_at == datetime(2026, 12, 1, 8, 30)


def test_expected_end_in_the_past_is_refused(client, db, world):
    headers = login_as(client, "staff@example.com")
    response = report(client, world["income"], headers, expected_end_at="2026-12-01T05:00:00Z")
    assert response.status_code == 422
    assert db.scalar(select(ServiceInterruption)) is None


def test_expected_end_without_time_zone_is_refused(client, world):
    headers = login_as(client, "staff@example.com")
    response = report(client, world["income"], headers, expected_end_at="2026-12-01T09:00:00")
    assert response.status_code == 422


def test_unknown_reason_is_refused(client, world):
    headers = login_as(client, "staff@example.com")
    assert report(client, world["income"], headers, reason="flood").status_code == 422


def test_details_longer_than_300_characters_are_refused(client, world):
    headers = login_as(client, "staff@example.com")
    assert report(client, world["income"], headers, details="x" * 301).status_code == 422


def test_second_report_while_a_problem_is_active_is_refused(client, db, world):
    headers = login_as(client, "staff@example.com")
    assert report(client, world["income"], headers).status_code == 201
    assert report(client, world["income"], headers).status_code == 409
    assert len(db.scalars(select(ServiceInterruption)).all()) == 1


def test_staff_cannot_report_a_problem_in_another_department(client, db, world):
    headers = login_as(client, "outsider@example.com")
    assert report(client, world["income"], headers).status_code == 403
    assert db.scalar(select(ServiceInterruption)) is None


def test_report_without_csrf_header_is_refused(client, db, world):
    login_as(client, "staff@example.com")
    assert report(client, world["income"]).status_code == 403
    assert db.scalar(select(ServiceInterruption)) is None


def test_confirm_is_refused_while_a_problem_is_active(client, db, world):
    headers = login_as(client, "staff@example.com")
    report(client, world["income"], headers)
    assert confirm(client, world["income"], headers).status_code == 409
    assert db.scalar(select(ServiceConfirmation)) is None


def test_report_is_audited_with_the_reason(client, db, world):
    headers = login_as(client, "staff@example.com")
    report(client, world["income"], headers, reason="power_cut")
    entry = db.scalar(select(AuditLog))
    assert entry.action == "interruption.report"
    assert entry.details["reason"] == "power_cut"
    assert entry.occurred_at == NOW


def test_resolving_ends_the_outage_but_stays_unconfirmed(client, db, world):
    headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], headers).json()
    response = resolve(client, created["id"], headers)
    assert response.status_code == 200
    assert response.json()["resolved_at"] == "2026-12-01T05:30:00Z"
    assert get_service_status(db, world["income"], NOW) == Status.OUTAGE_ENDED_UNCONFIRMED
    actions = [entry.action for entry in db.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert actions == ["interruption.report", "interruption.resolve"]


def test_confirming_after_resolving_gives_confirmed_operating(client, world):
    headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], headers).json()
    resolve(client, created["id"], headers)
    response = confirm(client, world["income"], headers)
    assert response.status_code == 201
    assert response.json()["status"] == "confirmed_operating"


def test_resolving_twice_is_refused(client, world):
    headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], headers).json()
    assert resolve(client, created["id"], headers).status_code == 200
    assert resolve(client, created["id"], headers).status_code == 409


def test_staff_cannot_resolve_another_departments_problem(client, db, world):
    staff_headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], staff_headers).json()
    outsider_headers = login_as(client, "outsider@example.com")
    assert resolve(client, created["id"], outsider_headers).status_code == 403
    db.expire_all()
    assert db.scalar(select(ServiceInterruption)).resolved_at is None


def test_resolving_an_unknown_problem_is_404(client, world):
    headers = login_as(client, "staff@example.com")
    assert resolve(client, 9999, headers).status_code == 404


def test_resolve_without_csrf_header_is_refused(client, db, world):
    headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], headers).json()
    assert resolve(client, created["id"]).status_code == 403
    db.expire_all()
    assert db.scalar(select(ServiceInterruption)).resolved_at is None


def test_a_problem_past_its_expected_end_does_not_block_a_new_report(client, db, world):
    db.add(
        ServiceInterruption(
            service_id=world["income"].id,
            reason="server_down",
            started_at=NOW - timedelta(hours=2),
            expected_end_at=NOW - timedelta(hours=1),
        )
    )
    db.commit()
    headers = login_as(client, "staff@example.com")
    assert report(client, world["income"], headers).status_code == 201


def list_services(client):
    return client.get("/api/v1/staff/services")


def test_service_list_requires_login(client, world):
    assert list_services(client).status_code == 401


def test_staff_sees_only_their_own_departments_active_services(client, world):
    login_as(client, "staff@example.com")
    names = [item["name_en"] for item in list_services(client).json()]
    assert names == ["Income certificate", "Caste certificate"]


def test_outsider_sees_only_their_own_departments_services(client, world):
    login_as(client, "outsider@example.com")
    names = [item["name_en"] for item in list_services(client).json()]
    assert names == ["Ration card"]


def test_admin_sees_every_active_service(client, world):
    login_as(client, "admin@example.com")
    names = [item["name_en"] for item in list_services(client).json()]
    assert names == ["Income certificate", "Caste certificate", "Ration card"]


def test_list_shows_status_and_last_confirmation(client, world):
    headers = login_as(client, "staff@example.com")
    confirm(client, world["income"], headers)
    items = {item["name_en"]: item for item in list_services(client).json()}
    assert items["Income certificate"]["status"] == "confirmed_operating"
    assert items["Income certificate"]["last_confirmed_at"] == "2026-12-01T05:30:00Z"
    assert items["Caste certificate"]["status"] == "not_recently_confirmed"
    assert items["Caste certificate"]["last_confirmed_at"] is None


def test_list_shows_the_active_problem_so_it_can_be_resolved(client, world):
    headers = login_as(client, "staff@example.com")
    created = report(client, world["income"], headers, details="Server is down").json()
    items = {item["name_en"]: item for item in list_services(client).json()}
    problem = items["Income certificate"]["active_interruption"]
    assert problem["id"] == created["id"]
    assert problem["reason"] == "server_down"
    assert items["Income certificate"]["status"] == "unavailable"
    assert items["Caste certificate"]["active_interruption"] is None


def test_a_problem_past_its_expected_end_is_not_listed_as_active(client, db, world):
    db.add(
        ServiceInterruption(
            service_id=world["income"].id,
            reason="server_down",
            started_at=NOW - timedelta(hours=2),
            expected_end_at=NOW - timedelta(hours=1),
        )
    )
    db.commit()
    login_as(client, "staff@example.com")
    items = {item["name_en"]: item for item in list_services(client).json()}
    assert items["Income certificate"]["active_interruption"] is None
    assert items["Income certificate"]["status"] == "outage_ended_unconfirmed"


def test_user_who_must_change_password_cannot_list_services(client, world):
    login_as(client, "newbie@example.com")
    assert list_services(client).status_code == 403
