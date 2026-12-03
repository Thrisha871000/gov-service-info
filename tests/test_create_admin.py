from datetime import datetime

import pytest

from app.create_admin import create_admin
from app.services.auth import authenticate

PHRASE = "correct horse battery"
NOW = datetime(2026, 12, 1, 5, 0)


def test_admin_is_created_with_a_hashed_password(db):
    user = create_admin(db, "Priya@Example.com", "Priya", PHRASE)
    assert user.role == "admin"
    assert user.department_id is None
    assert user.password_hash != PHRASE
    assert user.password_hash.startswith("$argon2id$")


def test_email_is_stored_in_lowercase(db):
    assert create_admin(db, "  Priya@Example.com ", "Priya", PHRASE).email == "priya@example.com"


def test_new_admin_can_log_in(db):
    create_admin(db, "priya@example.com", "Priya", PHRASE)
    assert authenticate(db, "priya@example.com", PHRASE, NOW) is not None


def test_duplicate_email_is_refused(db):
    create_admin(db, "priya@example.com", "Priya", PHRASE)
    with pytest.raises(ValueError):
        create_admin(db, "PRIYA@example.com", "Someone else", PHRASE)


def test_invalid_email_is_refused(db):
    with pytest.raises(ValueError):
        create_admin(db, "not-an-email", "Priya", PHRASE)


def test_empty_name_is_refused(db):
    with pytest.raises(ValueError):
        create_admin(db, "priya@example.com", "   ", PHRASE)


def test_short_password_is_refused(db):
    with pytest.raises(ValueError):
        create_admin(db, "priya@example.com", "Priya", "short")
