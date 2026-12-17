from datetime import timedelta

import pytest

from app.models import Department, Notice, StaffUser

HOUR = timedelta(hours=1)


@pytest.fixture
def author(db):
    user = StaffUser(
        email="author@example.com", full_name="Author", password_hash="x", role="admin"
    )
    db.add(user)
    db.commit()
    return user


def add_notice(db, author, department_id, starts, ends, **overrides):
    values = {
        "title_en": "Counter moved",
        "body_en": "Please use counter 3.",
        "severity": "info",
        "service_id": None,
        "is_archived": False,
    }
    values.update(overrides)
    notice = Notice(
        department_id=department_id,
        starts_at=starts,
        expires_at=ends,
        created_by=author.id,
        **values,
    )
    db.add(notice)
    db.commit()
    return notice


def titles(response):
    return [item["title_en"] for item in response.json()]


def test_active_notice_is_listed(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now - HOUR, now + HOUR)
    response = client.get("/api/v1/notices")
    assert response.status_code == 200
    assert titles(response) == ["Counter moved"]


def test_notice_that_has_not_started_is_hidden(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now + HOUR, now + 2 * HOUR)
    assert client.get("/api/v1/notices").json() == []


def test_expired_notice_is_hidden(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now - 2 * HOUR, now - HOUR)
    assert client.get("/api/v1/notices").json() == []


def test_notice_is_visible_at_its_start_time(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now, now + HOUR)
    assert titles(client.get("/api/v1/notices")) == ["Counter moved"]


def test_notice_is_gone_at_its_expiry_time(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now - HOUR, now)
    assert client.get("/api/v1/notices").json() == []


def test_archived_notice_is_hidden(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now - HOUR, now + HOUR, is_archived=True)
    assert client.get("/api/v1/notices").json() == []


def test_closures_come_first_then_warnings_then_information(client, db, data, author, set_time):
    now = set_time(1, 11)
    dept = data["income"].department_id
    for severity in ("info", "closure", "warning"):
        add_notice(db, author, dept, now - HOUR, now + HOUR, title_en=severity, severity=severity)
    assert titles(client.get("/api/v1/notices")) == ["closure", "warning", "info"]


def test_times_are_sent_in_utc_with_a_z(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(db, author, data["income"].department_id, now - HOUR, now + HOUR)
    body = client.get("/api/v1/notices").json()[0]
    assert body["starts_at"] == "2026-12-01T04:30:00Z"
    assert body["expires_at"] == "2026-12-01T06:30:00Z"


def test_notice_names_its_department_and_service(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(
        db,
        author,
        data["income"].department_id,
        now - HOUR,
        now + HOUR,
        service_id=data["income"].id,
    )
    body = client.get("/api/v1/notices").json()[0]
    assert body["department"]["name_en"] == "Revenue"
    assert body["service_id"] == data["income"].id
    assert body["service_name_en"] == "Income certificate"


def test_service_notices_include_department_wide_and_service_specific(
    client, db, data, author, set_time
):
    now = set_time(1, 11)
    dept = data["income"].department_id
    add_notice(db, author, dept, now - HOUR, now + HOUR, title_en="For everyone")
    add_notice(
        db,
        author,
        dept,
        now - HOUR,
        now + HOUR,
        title_en="Income only",
        service_id=data["income"].id,
    )
    add_notice(
        db, author, dept, now - HOUR, now + HOUR, title_en="Caste only", service_id=data["caste"].id
    )
    response = client.get(f"/api/v1/services/{data['income'].id}/notices")
    assert response.status_code == 200
    assert sorted(titles(response)) == ["For everyone", "Income only"]


def test_service_notices_exclude_other_departments(client, db, data, author, set_time):
    now = set_time(1, 11)
    revenue = db.get(Department, data["income"].department_id)
    food = Department(office_id=revenue.office_id, name_en="Food")
    db.add(food)
    db.commit()
    add_notice(db, author, food.id, now - HOUR, now + HOUR, title_en="Food notice")
    response = client.get(f"/api/v1/services/{data['income'].id}/notices")
    assert response.json() == []
    assert titles(client.get("/api/v1/notices")) == ["Food notice"]


def test_notice_about_an_inactive_service_is_hidden(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(
        db,
        author,
        data["hidden"].department_id,
        now - HOUR,
        now + HOUR,
        service_id=data["hidden"].id,
    )
    assert client.get("/api/v1/notices").json() == []


def test_notice_from_an_inactive_department_is_hidden(client, db, data, author, set_time):
    now = set_time(1, 11)
    revenue = db.get(Department, data["income"].department_id)
    closed = Department(office_id=revenue.office_id, name_en="Closed", is_active=False)
    db.add(closed)
    db.commit()
    add_notice(db, author, closed.id, now - HOUR, now + HOUR)
    assert client.get("/api/v1/notices").json() == []


def test_notices_of_an_unknown_service_is_404(client, data, set_time):
    set_time(1, 11)
    assert client.get("/api/v1/services/9999/notices").status_code == 404


def test_notices_of_an_inactive_service_is_404(client, data, set_time):
    set_time(1, 11)
    assert client.get(f"/api/v1/services/{data['hidden'].id}/notices").status_code == 404


def test_a_notice_never_changes_the_computed_status(client, db, data, author, set_time):
    now = set_time(1, 11)
    add_notice(
        db,
        author,
        data["income"].department_id,
        now - HOUR,
        now + HOUR,
        severity="closure",
        service_id=data["income"].id,
    )
    items = {i["name_en"]: i["status"] for i in client.get("/api/v1/services").json()}
    assert items["Income certificate"] == "not_recently_confirmed"
