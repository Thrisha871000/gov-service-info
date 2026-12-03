from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.models import StaffUser, UserSession
from app.services import auth

NOW = datetime(2026, 12, 1, 5, 0)
PHRASE = "correct horse battery"
EMAIL = "priya@example.com"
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


def wrong_attempts(db, count, now=NOW):
    for _ in range(count):
        assert auth.authenticate(db, EMAIL, WRONG, now) is None


def test_correct_password_logs_in(db, user):
    assert auth.authenticate(db, EMAIL, PHRASE, NOW) is user
    assert user.last_login_at == NOW


def test_email_is_case_and_space_insensitive(db, user):
    assert auth.authenticate(db, "  PRIYA@Example.com ", PHRASE, NOW) is user


def test_wrong_password_is_counted(db, user):
    wrong_attempts(db, 1)
    assert user.failed_login_count == 1


def test_unknown_email_is_rejected(db, user):
    assert auth.authenticate(db, "nobody@example.com", PHRASE, NOW) is None


def test_deactivated_account_cannot_log_in(db, user):
    user.is_active = False
    db.commit()
    assert auth.authenticate(db, EMAIL, PHRASE, NOW) is None


def test_five_wrong_passwords_lock_the_account(db, user):
    wrong_attempts(db, 5)
    assert user.locked_until == NOW + auth.LOCK_DURATION


def test_four_wrong_passwords_do_not_lock(db, user):
    wrong_attempts(db, 4)
    assert user.locked_until is None


def test_correct_password_on_locked_account_says_locked(db, user):
    wrong_attempts(db, 5)
    with pytest.raises(auth.AccountLocked):
        auth.authenticate(db, EMAIL, PHRASE, NOW + timedelta(minutes=1))


def test_wrong_password_on_locked_account_does_not_extend_the_lock(db, user):
    wrong_attempts(db, 5)
    locked_until = user.locked_until
    assert auth.authenticate(db, EMAIL, WRONG, NOW + timedelta(minutes=1)) is None
    assert user.locked_until == locked_until


def test_lock_expires_after_fifteen_minutes(db, user):
    wrong_attempts(db, 5)
    later = NOW + auth.LOCK_DURATION + timedelta(seconds=1)
    assert auth.authenticate(db, EMAIL, PHRASE, later) is user


def test_successful_login_resets_the_counter(db, user):
    wrong_attempts(db, 3)
    assert auth.authenticate(db, EMAIL, PHRASE, NOW) is user
    assert user.failed_login_count == 0


def test_wrong_password_after_lock_expiry_locks_again(db, user):
    wrong_attempts(db, 5)
    later = NOW + auth.LOCK_DURATION + timedelta(seconds=1)
    assert auth.authenticate(db, EMAIL, WRONG, later) is None
    assert user.locked_until == later + auth.LOCK_DURATION


def test_session_token_is_stored_only_as_a_hash(db, user):
    raw, session = auth.create_session(db, user, NOW)
    assert session.token_hash != raw
    assert session.token_hash == auth.hash_token(raw)
    assert db.scalar(select(UserSession).where(UserSession.token_hash == raw)) is None


def test_session_works_before_the_timeout(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    found = auth.get_session(db, raw, NOW + timedelta(minutes=30))
    assert found is not None
    assert found[0].id == user.id


def test_idle_session_expires_and_is_deleted(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    assert auth.get_session(db, raw, NOW + timedelta(minutes=61)) is None
    assert db.scalar(select(UserSession)) is None


def test_activity_keeps_the_session_alive(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    assert auth.get_session(db, raw, NOW + timedelta(minutes=50)) is not None
    assert auth.get_session(db, raw, NOW + timedelta(minutes=100)) is not None


def test_session_ends_after_ten_hours_even_if_active(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    for minutes in range(50, 600, 50):
        assert auth.get_session(db, raw, NOW + timedelta(minutes=minutes)) is not None
    assert auth.get_session(db, raw, NOW + timedelta(hours=10)) is None


def test_unknown_token_gives_nothing(db, user):
    assert auth.get_session(db, "not-a-real-token", NOW) is None


def test_logout_deletes_the_session(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    auth.delete_session(db, raw)
    assert auth.get_session(db, raw, NOW) is None


def test_deactivated_user_loses_the_session(db, user):
    raw, _ = auth.create_session(db, user, NOW)
    user.is_active = False
    db.commit()
    assert auth.get_session(db, raw, NOW) is None


def test_each_session_gets_its_own_random_codes(db, user):
    raw_one, one = auth.create_session(db, user, NOW)
    raw_two, two = auth.create_session(db, user, NOW)
    assert raw_one != raw_two
    assert one.csrf_token != two.csrf_token
