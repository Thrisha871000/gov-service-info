from datetime import datetime

import pytest

from app.core.security import hash_password
from app.models import StaffUser
from app.services import auth

EMAIL = "priya@example.com"
OLD = "correct horse battery"
NEW = "another long passphrase"
URL = "/api/v1/auth/change-password"


@pytest.fixture
def user(db):
    account = StaffUser(
        email=EMAIL,
        full_name="Priya",
        password_hash=hash_password(OLD),
        role="admin",
        must_change_password=True,
    )
    db.add(account)
    db.commit()
    return account


def login(client, password=OLD):
    return client.post("/api/v1/auth/login", json={"email": EMAIL, "password": password})


def logged_in_token(client):
    return login(client).json()["csrf_token"]


def change(client, token, current=OLD, new=NEW):
    return client.post(
        URL,
        json={"current_password": current, "new_password": new},
        headers={"X-CSRF-Token": token} if token else {},
    )


def test_change_password_without_csrf_token_is_refused(client, user):
    logged_in_token(client)
    assert change(client, token=None).status_code == 403
    assert login(client, OLD).status_code == 200


def test_change_password_with_wrong_csrf_token_is_refused(client, user):
    logged_in_token(client)
    assert change(client, token="not-the-real-token").status_code == 403
    assert login(client, OLD).status_code == 200


def test_change_password_works_with_the_right_token(client, user):
    token = logged_in_token(client)
    assert change(client, token).status_code == 204
    assert login(client, OLD).status_code == 401
    assert login(client, NEW).status_code == 200


def test_change_password_clears_the_must_change_flag(client, user, db):
    token = logged_in_token(client)
    assert user.must_change_password is True
    change(client, token)
    db.refresh(user)
    assert user.must_change_password is False


def test_wrong_current_password_is_refused(client, user):
    token = logged_in_token(client)
    response = change(client, token, current="wrong horse battery")
    assert response.status_code == 400
    assert login(client, OLD).status_code == 200


def test_new_password_must_differ_from_the_current_one(client, user):
    token = logged_in_token(client)
    assert change(client, token, new=OLD).status_code == 400


def test_too_short_new_password_is_refused(client, user):
    token = logged_in_token(client)
    assert change(client, token, new="short").status_code == 422
    assert login(client, OLD).status_code == 200


def test_change_password_requires_login(client, user):
    assert change(client, token="anything").status_code == 401


def test_other_sessions_are_ended_but_the_current_one_survives(client, user, db):
    now = datetime.now()
    other_token, _ = auth.create_session(db, user, now)
    assert auth.get_session(db, other_token, now) is not None

    token = logged_in_token(client)
    assert change(client, token).status_code == 204

    assert auth.get_session(db, other_token, now) is None
    assert client.get("/api/v1/auth/me").status_code == 200
