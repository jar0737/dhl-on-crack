from datetime import UTC, datetime, timedelta

import pytest

from app.core.database import SessionLocal
from app.models.user import UserSession
from app.services import auth_service

DASHBOARD_ENDPOINTS = [
    ("GET", "/api/packages"),
    ("POST", "/api/packages"),
    ("GET", "/api/cities"),
    ("POST", "/api/tracking/1/simulate"),
    ("GET", "/api/tracking/1/locations"),
    ("GET", "/api/packages/1/route"),
    ("GET", "/api/simulation"),
    ("PUT", "/api/simulation"),
    ("GET", "/api/events"),
    ("GET", "/api/auth/me"),
]


@pytest.mark.parametrize(("method", "path"), DASHBOARD_ENDPOINTS)
def test_dashboard_endpoints_require_sign_in(client, method, path):
    assert client.request(method, path).status_code == 401


def test_login_sets_an_httponly_session_cookie(client, staff_user):
    username, password = staff_user
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200 and response.json() == {"username": username}
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{auth_service.SESSION_COOKIE}=")
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert client.get("/api/auth/me").json() == {"username": username}


@pytest.mark.parametrize("wrong", [("nobody", "whatever"), (None, "wrong password")])
def test_wrong_credentials_get_the_same_answer(client, staff_user, wrong):
    username = wrong[0] or staff_user[0]
    response = client.post("/api/auth/login", json={"username": username, "password": wrong[1]})
    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong username or password"


def test_logout_ends_the_session(auth_client):
    assert auth_client.get("/api/auth/me").status_code == 200
    assert auth_client.post("/api/auth/logout").status_code == 204
    auth_client.cookies.clear()
    assert auth_client.get("/api/auth/me").status_code == 401


def test_stolen_cookie_is_useless_after_logout(client, staff_user):
    username, password = staff_user
    client.post("/api/auth/login", json={"username": username, "password": password})
    token = client.cookies[auth_service.SESSION_COOKIE]
    client.post("/api/auth/logout")
    client.cookies.set(auth_service.SESSION_COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


def test_expired_session_is_rejected(auth_client):
    with SessionLocal() as db:
        db.query(UserSession).update({UserSession.expires_at: datetime.now(UTC) - timedelta(seconds=1)})
        db.commit()
    assert auth_client.get("/api/auth/me").status_code == 401


def test_only_a_hash_of_the_token_is_stored(auth_client):
    token = auth_client.cookies[auth_service.SESSION_COOKIE]
    with SessionLocal() as db:
        stored = [s.token_hash for s in db.query(UserSession)]
    assert token not in stored and len(stored[0]) == 64


def test_repeated_failures_lock_the_account_for_a_while(client, staff_user):
    username, password = staff_user
    for _ in range(auth_service.MAX_FAILED_ATTEMPTS):
        client.post("/api/auth/login", json={"username": username, "password": "nope"})
    # Even the right password is refused while locked
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 429
    auth_service.throttle.reset(username)
