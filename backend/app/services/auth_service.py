"""Passwords (Argon2) and server-side sessions for dashboard sign-in."""

import hashlib
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User, UserSession

SESSION_COOKIE = "pt_session"
_hasher = PasswordHash.recommended()  # Argon2id
# Checked when the username doesn't exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("not-a-real-password")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 15 * 60


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LoginThrottle:
    """Blocks a username for a while after repeated failed logins (in-memory, per process)."""

    def __init__(self) -> None:
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        return [t for t in self._failures.get(key, []) if now - t < LOCKOUT_SECONDS]

    def is_blocked(self, username: str) -> bool:
        with self._lock:
            return len(self._recent(username.lower(), time.monotonic())) >= MAX_FAILED_ATTEMPTS

    def record_failure(self, username: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._failures[username.lower()] = [*self._recent(username.lower(), now), now]

    def reset(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username.lower(), None)


throttle = LoginThrottle()


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        _hasher.verify(password, _DUMMY_HASH)
        return None
    valid, new_hash = _hasher.verify_and_update(password, user.password_hash)
    if not valid:
        return None
    if new_hash:  # parameters got stronger since this hash was made
        user.password_hash = new_hash
    return user


def create_session(db: Session, user: User) -> str:
    """Returns the raw token for the cookie; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)
    db.execute(delete(UserSession).where(UserSession.expires_at < now))  # housekeeping
    db.add(
        UserSession(
            token_hash=_token_hash(token), user=user, expires_at=now + timedelta(days=settings.session_days)
        )
    )
    return token


def user_for_token(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == _token_hash(token)))
    if session is None or session.expires_at <= datetime.now(UTC):
        return None
    return session.user


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
