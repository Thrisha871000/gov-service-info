from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import settings
from app.core.deps import SESSION_COOKIE, CsrfProtected, CurrentSession
from app.core.security import hash_password, verify_password
from app.db import get_db
from app.models import UserSession
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, UserOut
from app.services.auth import (
    ABSOLUTE_TIMEOUT,
    AccountLocked,
    authenticate,
    create_session,
    delete_session,
)
from app.services.status_service import utc_now

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]


def _cookie_settings() -> dict:
    return {
        "path": "/",
        "httponly": True,
        "samesite": "strict",
        "secure": settings.cookie_secure,
    }


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, response: Response, db: DbSession):
    now = utc_now()
    try:
        user = authenticate(db, body.email, body.password, now)
    except AccountLocked:
        raise HTTPException(
            status_code=423,
            detail="This account is temporarily locked. Please try again in 15 minutes.",
        ) from None
    if user is None:
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    raw_token, session = create_session(db, user, now)
    response.set_cookie(
        SESSION_COOKIE,
        raw_token,
        max_age=int(ABSOLUTE_TIMEOUT.total_seconds()),
        **_cookie_settings(),
    )
    return LoginResponse(user=UserOut.model_validate(user), csrf_token=session.csrf_token)


@router.get("/me", response_model=LoginResponse)
def me(current: CurrentSession):
    user, session = current
    return LoginResponse(user=UserOut.model_validate(user), csrf_token=session.csrf_token)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    db: DbSession,
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
):
    if session_token is not None:
        delete_session(db, session_token)
    response.delete_cookie(SESSION_COOKIE, **_cookie_settings())


@router.post("/change-password", status_code=204)
def change_password(
    body: ChangePasswordRequest,
    current: CurrentSession,
    _csrf: CsrfProtected,
    db: DbSession,
):
    user, session = current
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    if body.new_password == body.current_password:
        raise HTTPException(
            status_code=400, detail="The new password must be different from the current one."
        )
    try:
        new_hash = hash_password(body.new_password)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None

    user.password_hash = new_hash
    user.must_change_password = False
    db.execute(
        delete(UserSession).where(UserSession.user_id == user.id, UserSession.id != session.id)
    )
    db.commit()
