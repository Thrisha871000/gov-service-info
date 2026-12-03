import hashlib
import secrets
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, needs_rehash, verify_password
from app.models import StaffUser, UserSession

IDLE_TIMEOUT = timedelta(minutes=60)
ABSOLUTE_TIMEOUT = timedelta(hours=10)
MAX_FAILED_LOGINS = 5
LOCK_DURATION = timedelta(minutes=15)

# Used to spend the same time on unknown emails as on real ones.
_DUMMY_HASH = hash_password("not-a-real-password")


class AccountLocked(Exception):
    """The password was correct, but the account is temporarily locked."""


def normalise_email(email: str) -> str:
    return email.strip().lower()


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(db: Session, email: str, password: str, now: datetime) -> StaffUser | None:
    """Return the user if the login is correct, otherwise None.

    Raises AccountLocked only when the password is right but the account is locked.
    """
    user = db.scalar(select(StaffUser).where(StaffUser.email == normalise_email(email)))
    if user is None or not user.is_active:
        verify_password(_DUMMY_HASH, password)
        return None

    password_ok = verify_password(user.password_hash, password)
    locked = user.locked_until is not None and user.locked_until > now

    if locked:
        if password_ok:
            raise AccountLocked
        return None

    if not password_ok:
        user.failed_login_count += 1
        if user.failed_login_count >= MAX_FAILED_LOGINS:
            user.locked_until = now + LOCK_DURATION
        db.commit()
        return None

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    db.commit()
    return user


def create_session(db: Session, user: StaffUser, now: datetime) -> tuple[str, UserSession]:
    """Start a session. Returns the secret code (for the cookie) and the stored row."""
    raw_token = secrets.token_urlsafe(32)
    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=secrets.token_urlsafe(32),
        created_at=now,
        last_seen_at=now,
        expires_at=now + ABSOLUTE_TIMEOUT,
    )
    db.add(session)
    db.commit()
    return raw_token, session


def get_session(db: Session, raw_token: str, now: datetime) -> tuple[StaffUser, UserSession] | None:
    """Find a valid session from the cookie code, and mark it as just used."""
    session = db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    if session is None:
        return None

    user = db.get(StaffUser, session.user_id)
    expired = now >= session.expires_at or now - session.last_seen_at > IDLE_TIMEOUT
    if expired or user is None or not user.is_active:
        db.delete(session)
        db.commit()
        return None

    session.last_seen_at = now
    db.commit()
    return user, session


def delete_session(db: Session, raw_token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(raw_token)))
    db.commit()
