import uuid

import pytest

from app.core.database import SessionLocal
from app.models.package import Package


def _cleanup(tracking_number):
    with SessionLocal() as db:
        db.query(Package).filter_by(tracking_number=tracking_number).delete()
        db.commit()


def test_cities_are_listed(auth_client):
    cities = auth_client.get("/api/cities").json()
    assert "Berlin" in cities and cities == sorted(cities)


def test_invalid_city_is_rejected(auth_client):
    response = auth_client.post(
        "/api/packages", json={"tracking_number": "BAD-CITY", "origin": "Berlin", "destination": "Paris"}
    )
    assert response.status_code == 422


def test_new_package_gets_vehicle_legs(auth_client):
    tracking_number = f"TEST-{uuid.uuid4().hex[:8]}"
    try:
        created = auth_client.post(
            "/api/packages",
            json={"tracking_number": tracking_number, "origin": "Kiel", "destination": "München"},
        ).json()
        legs = created["legs"]
        assert [leg["vehicle_type"] for leg in legs] == ["PICKUP_VAN", "LINEHAUL_TRUCK", "DELIVERY_VAN"]
        assert [(leg["from_name"], leg["to_name"]) for leg in legs] == [
            ("Kiel", "Hub Hamburg"),
            ("Hub Hamburg", "Hub München"),
            ("Hub München", "München"),
        ]
        assert legs[0]["vehicle_id"].startswith("KI-PT ") and legs[1]["vehicle_id"].startswith("HH-PT ")
        assert created["route_length_km"] == round(sum(leg["length_km"] for leg in legs), 1)

        route = auth_client.get(f"/api/packages/{created['id']}/route").json()
        assert [leg["seq"] for leg in route] == [0, 1, 2]
        assert route[0]["coordinates"][0] == [54.3233, 10.1228]  # starts exactly in Kiel
    finally:
        _cleanup(tracking_number)


def test_package_travels_through_the_full_handling_chain(auth_client):
    tracking_number = f"TEST-{uuid.uuid4().hex[:8]}"
    try:
        created = auth_client.post(
            "/api/packages",
            json={"tracking_number": tracking_number, "origin": "Köln", "destination": "Bonn"},
        ).json()
        statuses, kinds = [], []
        for _ in range(40):
            result = auth_client.post(f"/api/tracking/{created['id']}/simulate").json()
            statuses.append(result["package"]["status"])
            kinds.append(result["location"]["kind"])
            if statuses[-1] == "DELIVERED":
                break
        at_hub = kinds.index("ARRIVED_FACILITY")
        assert kinds[0] == "PICKED_UP" and kinds[1] == "IN_TRANSIT"
        assert kinds[at_hub : at_hub + 4] == ["ARRIVED_FACILITY", "SORTED", "LOADED", "DEPARTED"]
        assert "OUT_FOR_DELIVERY" in statuses
        assert kinds[-1] == "DELIVERED" and result["location"]["label"] == "Bonn"
        assert result["package"]["route_progress_km"] == pytest.approx(
            result["package"]["route_length_km"], abs=0.1
        )
        # The delivery van, not the pickup van, delivers it
        assert result["location"]["vehicle_id"] == created["legs"][-1]["vehicle_id"]

        assert auth_client.post(f"/api/tracking/{created['id']}/simulate").status_code == 409
        locations = auth_client.get(f"/api/tracking/{created['id']}/locations").json()
        assert len(locations) == len(statuses)
    finally:
        _cleanup(tracking_number)
