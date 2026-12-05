import secrets
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import StaffUser, UserSession
from app.services.auth import get_session
from app.services.status_service import utc_now

SESSION_COOKIE = "session"
CSRF_HEADER = "X-CSRF-Token"


def get_current_session(
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> tuple[StaffUser, UserSession]:
    """The logged-in user and session, or a 401 error."""
    if session_token is None:
        raise HTTPException(status_code=401, detail="Not logged in.")
    found = get_session(db, session_token, utc_now())
    if found is None:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    return found


CurrentSession = Annotated[tuple[StaffUser, UserSession], Depends(get_current_session)]


def require_csrf(
    current: CurrentSession,
    x_csrf_token: Annotated[str | None, Header()] = None,
) -> None:
    """Refuse the request unless it carries this session's secret CSRF token."""
    _, session = current
    sent = (x_csrf_token or "").encode()
    if not x_csrf_token or not secrets.compare_digest(sent, session.csrf_token.encode()):
        raise HTTPException(status_code=403, detail="Missing or invalid CSRF token.")


CsrfProtected = Annotated[None, Depends(require_csrf)]


def require_admin(current: CurrentSession) -> StaffUser:
    """The logged-in admin, or a 403 error."""
    user, _ = current
    if user.must_change_password:
        raise HTTPException(status_code=403, detail="You must change your password first.")
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access is required.")
    return user


AdminUser = Annotated[StaffUser, Depends(require_admin)]
