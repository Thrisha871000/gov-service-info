from datetime import datetime

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models import AuditLog, Department, Service, StaffUser, UserSession
from app.services import auth

PHRASE = "correct horse battery"
PASSWORD_HASH = hash_password(PHRASE)
ADMIN = "admin@example.com"
STAFF = "staff@example.com"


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
    closed = Department(office_id=revenue.office_id, name_en="Closed department", is_active=False)
    db.add_all([food, closed])
    db.flush()
    ration = Service(department_id=food.id, name_en="Ration card")
    db.add(ration)
    make_user(db, ADMIN, "admin")
    make_user(db, STAFF, "staff", revenue.id)
    make_user(db, "newadmin@example.com", "admin", must_change=True)
    db.commit()
    return {
        "revenue": revenue,
        "food": food,
        "closed": closed,
        "ration": ration,
        "income": data["income"],
    }


def login(client, email, password=PHRASE):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def login_as(client, email):
    response = login(client, email)
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def create(client, headers, world, **overrides):
    body = {"full_name": "Meena", "email": "meena@example.com", "department_id": world["food"].id}
    body.update(overrides)
    return client.post("/api/v1/admin/staff", json=body, headers=headers or {})


def user_by_email(db, email):
    return db.scalar(select(StaffUser).where(StaffUser.email == email))


def test_admin_endpoints_require_login(client, world):
    assert client.get("/api/v1/admin/staff").status_code == 401
    assert client.get("/api/v1/admin/departments").status_code == 401


def test_staff_member_cannot_use_admin_endpoints(client, world):
    headers = login_as(client, STAFF)
    assert client.get("/api/v1/admin/staff").status_code == 403
    assert client.get("/api/v1/admin/departments").status_code == 403
    assert create(client, headers, world).status_code == 403
    assert client.post("/api/v1/admin/staff/1/deactivate", headers=headers).status_code == 403
    assert client.post("/api/v1/admin/staff/1/reset-password", headers=headers).status_code == 403


def test_admin_who_must_change_password_is_blocked(client, world):
    login_as(client, "newadmin@example.com")
    assert client.get("/api/v1/admin/staff").status_code == 403


def test_list_staff_hides_secrets(client, world):
    login_as(client, ADMIN)
    items = client.get("/api/v1/admin/staff").json()
    assert {item["email"] for item in items} == {ADMIN, STAFF, "newadmin@example.com"}
    for item in items:
        assert set(item) == {
            "id",
            "email",
            "full_name",
            "role",
            "department",
            "is_active",
            "must_change_password",
            "last_login_at",
            "is_locked",
        }
    by_email = {item["email"]: item for item in items}
    assert by_email[STAFF]["department"]["name_en"] == "Revenue"
    assert by_email[ADMIN]["department"] is None


def test_list_departments_shows_only_active_ones(client, world):
    login_as(client, ADMIN)
    names = [item["name_en"] for item in client.get("/api/v1/admin/departments").json()]
    assert names == ["Revenue", "Food"]


def test_create_without_csrf_is_refused(client, db, world):
    login_as(client, ADMIN)
    assert create(client, None, world).status_code == 403
    assert user_by_email(db, "meena@example.com") is None


def test_create_staff_returns_the_temporary_password_once(client, db, world):
    headers = login_as(client, ADMIN)
    response = create(client, headers, world)
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert len(body["temporary_password"]) >= 10
    assert body["user"]["role"] == "staff"
    assert body["user"]["must_change_password"] is True
    assert body["user"]["department"]["name_en"] == "Food"
    stored = user_by_email(db, "meena@example.com")
    assert stored.password_hash.startswith("$argon2id$")
    assert body["temporary_password"] not in stored.password_hash
    assert body["temporary_password"] not in client.get("/api/v1/admin/staff").text


def test_created_staff_can_log_in_and_must_change_the_password(client, world):
    headers = login_as(client, ADMIN)
    temporary = create(client, headers, world).json()["temporary_password"]
    client.post("/api/v1/auth/logout")
    response = login(client, "meena@example.com", temporary)
    assert response.status_code == 200
    assert response.json()["user"]["must_change_password"] is True
    assert client.get("/api/v1/staff/services").status_code == 403


def test_duplicate_email_is_refused_even_with_different_capitals(client, db, world):
    headers = login_as(client, ADMIN)
    assert create(client, headers, world).status_code == 201
    assert create(client, headers, world, email="MEENA@example.com").status_code == 409
    assert len(db.scalars(select(StaffUser).where(StaffUser.full_name == "Meena")).all()) == 1


def test_invalid_emails_are_refused(client, world):
    headers = login_as(client, ADMIN)
    for email in ("not-an-email", "a@b", "@example.com", "a b@example.com"):
        assert create(client, headers, world, email=email).status_code == 422, email


def test_unknown_or_inactive_department_is_refused(client, world):
    headers = login_as(client, ADMIN)
    assert create(client, headers, world, department_id=9999).status_code == 422
    assert create(client, headers, world, department_id=world["closed"].id).status_code == 422


def test_email_is_stored_in_lowercase_without_spaces(client, world):
    headers = login_as(client, ADMIN)
    response = create(client, headers, world, email="  Meena@Example.COM ")
    assert response.status_code == 201
    assert response.json()["user"]["email"] == "meena@example.com"


def test_create_is_audited_without_secrets(client, db, world):
    headers = login_as(client, ADMIN)
    body = create(client, headers, world).json()
    entry = db.scalar(select(AuditLog))
    assert entry.action == "staff.create"
    assert entry.entity_type == "staff_user"
    assert entry.entity_id == body["user"]["id"]
    assert entry.details == {
        "email": "meena@example.com",
        "role": "staff",
        "department_id": world["food"].id,
    }
    assert body["temporary_password"] not in str(entry.details)


def test_deactivating_blocks_login_and_ends_sessions(client, db, world):
    headers = login_as(client, ADMIN)
    staff = user_by_email(db, STAFF)
    raw_token, _ = auth.create_session(db, staff, datetime.now())
    response = client.post(f"/api/v1/admin/staff/{staff.id}/deactivate", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert db.scalar(select(UserSession).where(UserSession.user_id == staff.id)) is None
    assert auth.get_session(db, raw_token, datetime.now()) is None
    assert db.scalar(select(AuditLog)).action == "staff.deactivate"
    client.post("/api/v1/auth/logout")
    assert login(client, STAFF).status_code == 401


def test_admin_cannot_deactivate_their_own_account(client, db, world):
    headers = login_as(client, ADMIN)
    admin = user_by_email(db, ADMIN)
    response = client.post(f"/api/v1/admin/staff/{admin.id}/deactivate", headers=headers)
    assert response.status_code == 409
    assert admin.is_active is True


def test_deactivating_an_unknown_account_is_404(client, world):
    headers = login_as(client, ADMIN)
    assert client.post("/api/v1/admin/staff/9999/deactivate", headers=headers).status_code == 404


def test_reactivating_restores_login(client, db, world):
    headers = login_as(client, ADMIN)
    staff = user_by_email(db, STAFF)
    client.post(f"/api/v1/admin/staff/{staff.id}/deactivate", headers=headers)
    response = client.post(f"/api/v1/admin/staff/{staff.id}/reactivate", headers=headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is True
    actions = [entry.action for entry in db.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert actions == ["staff.deactivate", "staff.reactivate"]
    client.post("/api/v1/auth/logout")
    assert login(client, STAFF).status_code == 200


def test_repeating_a_deactivate_or_reactivate_is_refused(client, db, world):
    headers = login_as(client, ADMIN)
    staff = user_by_email(db, STAFF)
    assert (
        client.post(f"/api/v1/admin/staff/{staff.id}/reactivate", headers=headers).status_code
        == 409
    )
    client.post(f"/api/v1/admin/staff/{staff.id}/deactivate", headers=headers)
    assert (
        client.post(f"/api/v1/admin/staff/{staff.id}/deactivate", headers=headers).status_code
        == 409
    )


def test_reset_password_gives_a_new_temporary_password(client, db, world):
    headers = login_as(client, ADMIN)
    staff = user_by_email(db, STAFF)
    staff.failed_login_count = 5
    staff.locked_until = datetime(2099, 1, 1)
    db.commit()
    raw_token, _ = auth.create_session(db, staff, datetime.now())

    response = client.post(f"/api/v1/admin/staff/{staff.id}/reset-password", headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    temporary = response.json()["temporary_password"]
    assert response.json()["user"]["is_locked"] is False

    db.refresh(staff)
    assert staff.must_change_password is True
    assert staff.failed_login_count == 0
    assert staff.locked_until is None
    assert auth.get_session(db, raw_token, datetime.now()) is None
    audit_details = [entry.details for entry in db.scalars(select(AuditLog))]
    assert temporary not in str(audit_details)

    client.post("/api/v1/auth/logout")
    assert login(client, STAFF, PHRASE).status_code == 401
    assert login(client, STAFF, temporary).status_code == 200


def test_admin_cannot_reset_their_own_password_here(client, db, world):
    headers = login_as(client, ADMIN)
    admin = user_by_email(db, ADMIN)
    response = client.post(f"/api/v1/admin/staff/{admin.id}/reset-password", headers=headers)
    assert response.status_code == 409


def test_reset_without_csrf_is_refused(client, db, world):
    login_as(client, ADMIN)
    staff = user_by_email(db, STAFF)
    assert client.post(f"/api/v1/admin/staff/{staff.id}/reset-password").status_code == 403
    assert staff.must_change_password is False


def test_new_staff_member_is_limited_to_their_own_department(client, world):
    headers = login_as(client, ADMIN)
    temporary = create(client, headers, world).json()["temporary_password"]
    client.post("/api/v1/auth/logout")

    token = login(client, "meena@example.com", temporary).json()["csrf_token"]
    headers = {"X-CSRF-Token": token}
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": temporary, "new_password": "a brand new passphrase"},
        headers=headers,
    )
    assert changed.status_code == 204

    own = client.post(f"/api/v1/staff/services/{world['ration'].id}/confirm", headers=headers)
    other = client.post(f"/api/v1/staff/services/{world['income'].id}/confirm", headers=headers)
    assert own.status_code == 201
    assert other.status_code == 403
