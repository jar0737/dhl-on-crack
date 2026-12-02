from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.services import auth_service

router = APIRouter()


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class Me(BaseModel):
    username: str


@router.post("/login", response_model=Me)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    if auth_service.throttle.is_blocked(payload.username):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again later.")
    user = auth_service.authenticate(db, payload.username, payload.password)
    if user is None:
        auth_service.throttle.record_failure(payload.username)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    auth_service.throttle.reset(payload.username)
    token = auth_service.create_session(db, user)
    db.commit()
    response.set_cookie(
        auth_service.SESSION_COOKIE,
        token,
        max_age=settings.session_days * 24 * 3600,
        httponly=True,  # not readable from JavaScript
        samesite="lax",  # not sent on cross-site POSTs (CSRF protection)
        secure=settings.session_cookie_secure,
        path="/",
    )
    return Me(username=user.username)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    db: Session = Depends(get_db),
    token: str | None = Cookie(default=None, alias=auth_service.SESSION_COOKIE),
):
    auth_service.end_session(db, token)
    db.commit()
    response.delete_cookie(auth_service.SESSION_COOKIE, path="/")


@router.get("/me", response_model=Me)
def me(user: User = Depends(require_user)):
    return Me(username=user.username)
