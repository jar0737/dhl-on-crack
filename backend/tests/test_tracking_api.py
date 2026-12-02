import uuid

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models.package import Package


def _cleanup(tracking_number):
    with SessionLocal() as db:
        pkg = db.query(Package).filter_by(tracking_number=tracking_number).one_or_none()
        if pkg:
            db.delete(pkg)
            db.commit()


def test_cities_are_listed():
    with TestClient(app) as client:
        cities = client.get("/api/cities").json()
    assert "Berlin" in cities and cities == sorted(cities)


def test_invalid_city_is_rejected():
    with TestClient(app) as client:
        response = client.post(
            "/api/packages", json={"tracking_number": "BAD-CITY", "origin": "Berlin", "destination": "Paris"}
        )
    assert response.status_code == 422


def test_package_travels_from_pickup_to_delivery():
    tracking_number = f"TEST-{uuid.uuid4().hex[:8]}"
    try:
        with TestClient(app) as client:
            created = client.post(
                "/api/packages",
                json={"tracking_number": tracking_number, "origin": "Köln", "destination": "Bonn"},
            ).json()
            assert created["status"] == "CREATED"
            assert [w["name"] for w in created["planned_route"]] == ["Köln", "Hub Köln/Bonn", "Bonn"]

            statuses = []
            for _ in range(20):
                result = client.post(f"/api/tracking/{created['id']}/simulate").json()
                statuses.append(result["package"]["status"])
                if statuses[-1] == "DELIVERED":
                    break
            assert statuses[0] == "PICKED_UP"
            assert "AT_HUB" in statuses
            assert statuses[-1] == "DELIVERED"
            assert result["location"]["label"] == "Bonn"

            again = client.post(f"/api/tracking/{created['id']}/simulate")
            assert again.status_code == 409

            locations = client.get(f"/api/tracking/{created['id']}/locations").json()
            assert len(locations) == len(statuses)
    finally:
        _cleanup(tracking_number)
