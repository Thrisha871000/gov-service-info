from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import StaffUser, UserSession
from app.services.auth import get_session
from app.services.status_service import utc_now

SESSION_COOKIE = "session"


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
