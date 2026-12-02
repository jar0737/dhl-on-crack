import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models.package import Package


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def delivered_package(client):
    number = f"PUB-{uuid.uuid4().hex[:6].upper()}"
    created = client.post(
        "/api/packages",
        json={
            "tracking_number": number,
            "description": "secret gift",
            "origin": "Köln",
            "destination": "Bonn",
        },
    ).json()
    for _ in range(20):
        if client.post(f"/api/tracking/{created['id']}/simulate").status_code == 409:
            break
    yield number
    with SessionLocal() as db:
        db.query(Package).filter_by(id=created["id"]).delete()
        db.commit()


def test_public_view_hides_internal_fields(client, delivered_package):
    body = client.get(f"/api/track/{delivered_package}").json()
    assert "description" not in body and "id" not in body
    assert "secret gift" not in str(body)


def test_lookup_is_case_insensitive(client, delivered_package):
    assert client.get(f"/api/track/{delivered_package.lower()}").status_code == 200


def test_events_tell_the_journey(client, delivered_package):
    events = client.get(f"/api/track/{delivered_package}").json()["events"]
    assert events[0] == events[0] | {"kind": "PICKED_UP", "message": "Picked up in Köln"}
    assert any(e["message"] == "Arrived at sorting centre Köln/Bonn" for e in events)
    assert events[-1]["kind"] == "DELIVERED" and events[-1]["message"] == "Delivered in Bonn"


@pytest.mark.parametrize("path", ["/api/track/NOPE-404", "/api/track/NOPE-404/events"])
def test_unknown_number_is_404(client, path):
    assert client.get(path).status_code == 404
