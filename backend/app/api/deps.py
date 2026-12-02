from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.services import auth_service


def require_user(
    db: Session = Depends(get_db),
    token: str | None = Cookie(default=None, alias=auth_service.SESSION_COOKIE),
) -> User:
    """Dashboard endpoints depend on this: 401 unless the request carries a valid session cookie."""
    user = auth_service.user_for_token(db, token)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not signed in")
    return user
