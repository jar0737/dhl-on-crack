from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200


def test_list_packages_returns_a_list():
    with TestClient(app) as client:
        response = client.get("/api/packages")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
