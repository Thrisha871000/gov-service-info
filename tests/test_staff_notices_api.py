from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models import AuditLog, Department, Notice, Service, StaffUser

PHRASE = "correct horse battery"
PASSWORD_HASH = hash_password(PHRASE)
HOUR = timedelta(hours=1)
URL = "/api/v1/staff/notices"
ADMIN = "admin@example.com"
STAFF = "staff@example.com"
OUTSIDER = "outsider@example.com"
NEWBIE = "newbie@example.com"


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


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


def user_by_email(db, email):
    return db.scalar(select(StaffUser).where(StaffUser.email == email))


@pytest.fixture
def now(monkeypatch, set_time):
    moment = set_time(1, 11)  # Tuesday, 11:00 Indian time
    monkeypatch.setattr("app.routers.staff_notices.utc_now", lambda: moment)
    return moment


@pytest.fixture
def world(db, data):
    revenue = db.get(Department, data["income"].department_id)
    food = Department(office_id=revenue.office_id, name_en="Food")
    db.add(food)
    db.flush()
    ration = Service(department_id=food.id, name_en="Ration card")
    db.add(ration)
    make_user(db, ADMIN, "admin")
    make_user(db, STAFF, "staff", revenue.id)
    make_user(db, OUTSIDER, "staff", food.id)
    make_user(db, NEWBIE, "staff", revenue.id, must_change=True)
    db.commit()
    return {
        "revenue": revenue,
        "food": food,
        "ration": ration,
        "income": data["income"],
        "hidden": data["hidden"],
    }


def login_as(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PHRASE})
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def create(client, headers, now, **overrides):
    body = {
        "title_en": "Counter moved",
        "body_en": "Use counter 3.",
        "severity": "info",
        "expires_at": iso(now + HOUR),
    }
    body.update(overrides)
    return client.post(URL, json=body, headers=headers or {})


def add_row(db, department_id, author_id, starts, ends, **values):
    fields = {
        "title_en": "Row",
        "body_en": "Body",
        "severity": "info",
        "service_id": None,
        "is_archived": False,
    }
    fields.update(values)
    notice = Notice(
        department_id=department_id,
        starts_at=starts,
        expires_at=ends,
        created_by=author_id,
        **fields,
    )
    db.add(notice)
    db.commit()
    return notice


def patch(client, headers, notice_id, **body):
    return client.patch(f"{URL}/{notice_id}", json=body, headers=headers or {})


def archive(client, headers, notice_id):
    return client.post(f"{URL}/{notice_id}/archive", headers=headers or {})


def test_list_requires_login(client, world, now):
    assert client.get(URL).status_code == 401


def test_staff_sees_only_own_department_notices_with_states(client, db, world, now):
    admin = user_by_email(db, ADMIN)
    dept = world["revenue"].id
    add_row(db, dept, admin.id, now - HOUR, now + HOUR, title_en="active")
    add_row(db, dept, admin.id, now + 2 * HOUR, now + 3 * HOUR, title_en="scheduled")
    add_row(db, dept, admin.id, now - 5 * HOUR, now - 4 * HOUR, title_en="expired")
    add_row(db, dept, admin.id, now - HOUR, now + HOUR, title_en="archived", is_archived=True)
    add_row(db, world["food"].id, admin.id, now - HOUR, now + HOUR, title_en="food")
    login_as(client, STAFF)
    states = {item["title_en"]: item["state"] for item in client.get(URL).json()}
    assert states == {
        "active": "active",
        "scheduled": "scheduled",
        "expired": "expired",
        "archived": "archived",
    }


def test_admin_sees_all_departments(client, db, world, now):
    admin = user_by_email(db, ADMIN)
    add_row(db, world["revenue"].id, admin.id, now - HOUR, now + HOUR, title_en="revenue")
    add_row(db, world["food"].id, admin.id, now - HOUR, now + HOUR, title_en="food")
    login_as(client, ADMIN)
    titles = {item["title_en"] for item in client.get(URL).json()}
    assert titles == {"revenue", "food"}


def test_create_without_csrf_is_refused(client, db, world, now):
    login_as(client, STAFF)
    assert create(client, None, now).status_code == 403
    assert db.scalar(select(Notice)) is None


def test_staff_creates_a_notice_for_their_own_department(client, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now)
    assert response.status_code == 201
    body = response.json()
    assert body["department"]["name_en"] == "Revenue"
    assert body["state"] == "active"
    assert body["starts_at"] == iso(now)
    assert body["expires_at"] == iso(now + HOUR)
    assert body["is_archived"] is False
    assert body["created_by_name"] == STAFF


def test_create_is_audited(client, db, world, now):
    headers = login_as(client, STAFF)
    body = create(client, headers, now).json()
    entry = db.scalar(select(AuditLog))
    assert entry.action == "notice.create"
    assert entry.entity_type == "notice"
    assert entry.entity_id == body["id"]
    assert entry.user_id == user_by_email(db, STAFF).id
    assert entry.details["severity"] == "info"
    assert entry.occurred_at == now


def test_created_notice_is_visible_to_citizens(client, world, now):
    headers = login_as(client, STAFF)
    create(client, headers, now, title_en="Visible to all")
    titles = [item["title_en"] for item in client.get("/api/v1/notices").json()]
    assert titles == ["Visible to all"]


def test_start_in_the_past_is_moved_to_now(client, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, starts_at=iso(now - 2 * HOUR))
    assert response.status_code == 201
    assert response.json()["starts_at"] == iso(now)


def test_future_start_is_scheduled_and_hidden_from_citizens(client, world, now):
    headers = login_as(client, STAFF)
    response = create(
        client, headers, now, starts_at=iso(now + HOUR), expires_at=iso(now + 3 * HOUR)
    )
    assert response.status_code == 201
    assert response.json()["state"] == "scheduled"
    assert client.get("/api/v1/notices").json() == []


def test_staff_cannot_create_for_another_department(client, db, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, department_id=world["food"].id)
    assert response.status_code == 403
    assert db.scalar(select(Notice)) is None


def test_admin_must_name_a_department(client, db, world, now):
    headers = login_as(client, ADMIN)
    assert create(client, headers, now).status_code == 422
    assert db.scalar(select(Notice)) is None


def test_admin_can_create_for_any_department(client, world, now):
    headers = login_as(client, ADMIN)
    response = create(client, headers, now, department_id=world["food"].id)
    assert response.status_code == 201
    assert response.json()["department"]["name_en"] == "Food"


def test_service_of_another_department_is_refused(client, db, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, service_id=world["ration"].id)
    assert response.status_code == 422
    assert db.scalar(select(Notice)) is None


def test_inactive_service_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    assert create(client, headers, now, service_id=world["hidden"].id).status_code == 422


def test_notice_can_name_a_service_of_its_department(client, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, service_id=world["income"].id)
    assert response.status_code == 201
    assert response.json()["service_name_en"] == "Income certificate"


def test_expiry_in_the_past_is_refused(client, db, world, now):
    headers = login_as(client, STAFF)
    assert create(client, headers, now, expires_at=iso(now - HOUR)).status_code == 422
    assert create(client, headers, now, expires_at=iso(now)).status_code == 422
    assert db.scalar(select(Notice)) is None


def test_expiry_before_the_start_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    response = create(
        client, headers, now, starts_at=iso(now + 2 * HOUR), expires_at=iso(now + HOUR)
    )
    assert response.status_code == 422


def test_notice_longer_than_a_year_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, expires_at=iso(now + timedelta(days=400)))
    assert response.status_code == 422


def test_time_without_a_time_zone_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    response = create(client, headers, now, expires_at="2026-12-01T09:00:00")
    assert response.status_code == 422


def test_unknown_severity_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    assert create(client, headers, now, severity="urgent").status_code == 422


def test_blank_title_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    assert create(client, headers, now, title_en="   ").status_code == 422


def test_too_long_title_or_body_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    assert create(client, headers, now, title_en="x" * 101).status_code == 422
    assert create(client, headers, now, body_en="x" * 501).status_code == 422


def test_user_who_must_change_the_password_is_blocked(client, world, now):
    headers = login_as(client, NEWBIE)
    assert create(client, headers, now).status_code == 403
    assert client.get(URL).status_code == 403


def test_edit_changes_fields_and_is_audited(client, db, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    response = patch(client, headers, notice_id, title_en="Counter moved again", severity="warning")
    assert response.status_code == 200
    assert response.json()["title_en"] == "Counter moved again"
    assert response.json()["severity"] == "warning"
    actions = [entry.action for entry in db.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert actions == ["notice.create", "notice.update"]
    update = db.scalars(select(AuditLog).order_by(AuditLog.id)).all()[1]
    assert update.details == {"fields": ["severity", "title_en"]}


def test_staff_cannot_edit_another_departments_notice(client, db, world, now):
    owner = login_as(client, STAFF)
    notice_id = create(client, owner, now).json()["id"]
    outsider = login_as(client, OUTSIDER)
    assert patch(client, outsider, notice_id, title_en="Hacked").status_code == 403
    db.expire_all()
    assert db.get(Notice, notice_id).title_en == "Counter moved"


def test_editing_an_unknown_notice_is_404(client, world, now):
    headers = login_as(client, STAFF)
    assert patch(client, headers, 9999, title_en="x").status_code == 404


def test_edit_without_csrf_is_refused(client, db, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert patch(client, None, notice_id, title_en="x").status_code == 403


def test_expired_notice_cannot_be_edited(client, db, world, now):
    admin = user_by_email(db, ADMIN)
    expired = add_row(db, world["revenue"].id, admin.id, now - 3 * HOUR, now - HOUR)
    headers = login_as(client, STAFF)
    assert patch(client, headers, expired.id, title_en="x").status_code == 409


def test_archived_notice_cannot_be_edited(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    archive(client, headers, notice_id)
    assert patch(client, headers, notice_id, title_en="x").status_code == 409


def test_start_time_cannot_change_after_the_notice_started(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    response = patch(client, headers, notice_id, starts_at=iso(now + HOUR))
    assert response.status_code == 409


def test_start_time_can_change_before_the_notice_starts(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(
        client, headers, now, starts_at=iso(now + HOUR), expires_at=iso(now + 3 * HOUR)
    ).json()["id"]
    response = patch(client, headers, notice_id, starts_at=iso(now + 2 * HOUR))
    assert response.status_code == 200
    assert response.json()["starts_at"] == iso(now + 2 * HOUR)


def test_required_fields_cannot_be_set_to_null(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert patch(client, headers, notice_id, title_en=None).status_code == 422
    assert patch(client, headers, notice_id, severity=None).status_code == 422


def test_service_and_kannada_text_can_be_cleared(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(
        client, headers, now, service_id=world["income"].id, title_kn="kn title"
    ).json()["id"]
    response = patch(client, headers, notice_id, service_id=None, title_kn="")
    assert response.status_code == 200
    assert response.json()["service_id"] is None
    assert response.json()["service_name_en"] is None
    assert response.json()["title_kn"] is None


def test_edit_with_no_fields_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert patch(client, headers, notice_id).status_code == 422


def test_edit_cannot_break_the_time_window(client, world, now):
    headers = login_as(client, STAFF)
    scheduled = create(
        client, headers, now, starts_at=iso(now + HOUR), expires_at=iso(now + 3 * HOUR)
    ).json()["id"]
    assert patch(client, headers, scheduled, expires_at=iso(now + HOUR // 2)).status_code == 422
    active = create(client, headers, now).json()["id"]
    assert patch(client, headers, active, expires_at=iso(now - HOUR)).status_code == 422


def test_archiving_hides_the_notice_from_citizens(client, db, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert len(client.get("/api/v1/notices").json()) == 1
    response = archive(client, headers, notice_id)
    assert response.status_code == 200
    assert response.json()["state"] == "archived"
    assert client.get("/api/v1/notices").json() == []
    assert db.scalars(select(AuditLog).order_by(AuditLog.id)).all()[-1].action == "notice.archive"


def test_archiving_twice_is_refused(client, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert archive(client, headers, notice_id).status_code == 200
    assert archive(client, headers, notice_id).status_code == 409


def test_staff_cannot_archive_another_departments_notice(client, db, world, now):
    owner = login_as(client, STAFF)
    notice_id = create(client, owner, now).json()["id"]
    outsider = login_as(client, OUTSIDER)
    assert archive(client, outsider, notice_id).status_code == 403
    db.expire_all()
    assert db.get(Notice, notice_id).is_archived is False


def test_archive_without_csrf_is_refused(client, db, world, now):
    headers = login_as(client, STAFF)
    notice_id = create(client, headers, now).json()["id"]
    assert archive(client, None, notice_id).status_code == 403
    db.expire_all()
    assert db.get(Notice, notice_id).is_archived is False
