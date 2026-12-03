from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models import StaffUser, UserSession

EMAIL = "priya@example.com"
PHRASE = "correct horse battery"
WRONG = "wrong horse battery"


@pytest.fixture
def user(db):
    account = StaffUser(
        email=EMAIL,
        full_name="Priya",
        password_hash=hash_password(PHRASE),
        role="admin",
    )
    db.add(account)
    db.commit()
    return account


def login(client, password=PHRASE, email=EMAIL):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_login_succeeds_and_returns_user_and_csrf_token(client, user):
    response = login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == EMAIL
    assert body["user"]["role"] == "admin"
    assert len(body["csrf_token"]) > 20
    assert "password_hash" not in body["user"]


def test_session_cookie_is_httponly_and_samesite_strict(client, user):
    header = login(client).headers["set-cookie"].lower()
    assert header.startswith("session=")
    assert "httponly" in header
    assert "samesite=strict" in header


def test_wrong_password_gives_a_generic_401_and_no_cookie(client, user):
    response = login(client, password=WRONG)
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password."
    assert "set-cookie" not in response.headers


def test_unknown_email_gives_the_same_401_message(client, user):
    known = login(client, password=WRONG).json()
    unknown = login(client, email="nobody@example.com").json()
    assert known == unknown


def test_five_wrong_passwords_then_the_right_one_is_locked(client, user):
    for _ in range(5):
        assert login(client, password=WRONG).status_code == 401
    assert login(client).status_code == 423


def test_me_requires_login(client, user):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_the_logged_in_user(client, user):
    login(client)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.json()["user"]["email"] == EMAIL


def test_logout_ends_the_session(client, user, db):
    login(client)
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    assert db.scalar(select(UserSession)) is None


def test_logout_without_login_is_harmless(client, user):
    assert client.post("/api/v1/auth/logout").status_code == 204


def test_idle_session_is_rejected(client, user, db):
    login(client)
    session = db.scalar(select(UserSession))
    session.last_seen_at -= timedelta(hours=2)
    db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_deactivated_user_loses_access_immediately(client, user, db):
    login(client)
    user.is_active = False
    db.commit()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_oversized_password_is_rejected(client, user):
    assert login(client, password="x" * 129).status_code == 422


def test_missing_fields_are_rejected(client, user):
    response = client.post("/api/v1/auth/login", json={"email": EMAIL})
    assert response.status_code == 422
