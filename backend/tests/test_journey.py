import pytest

from app.core.database import SessionLocal
from app.models.package import Package
from app.services import journey_service, road_service
from app.services.routing_service import haversine_km

KIEL, HAMBURG_HUB = (54.3233, 10.1228), (53.6304, 10.0060)


def test_point_along_walks_the_path():
    path = [(50.0, 8.0), (50.0, 9.0), (51.0, 9.0)]
    first = haversine_km(path[0], path[1])
    assert road_service.point_along(path, 0) == path[0]
    assert road_service.point_along(path, first) == pytest.approx(path[1])
    assert road_service.point_along(path, first + 10)[1] == pytest.approx(9.0)  # turned the corner
    assert road_service.point_along(path, 10_000) == path[-1]


def test_osrm_response_is_parsed_and_joined_to_exact_endpoints(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"code": "Ok", "routes": [{"geometry": {"coordinates": [[10.12, 54.32], [10.0, 53.63]]}}]}

    monkeypatch.setattr(road_service.settings, "osrm_base_url", "https://osrm.invalid")
    monkeypatch.setattr(road_service.httpx, "get", lambda *a, **k: FakeResponse())
    assert road_service.fetch_road(KIEL, HAMBURG_HUB) == [KIEL, (54.32, 10.12), (53.63, 10.0), HAMBURG_HUB]


def test_unreachable_osrm_means_none(monkeypatch):
    def boom(*a, **k):
        raise road_service.httpx.ConnectError("offline")

    monkeypatch.setattr(road_service.settings, "osrm_base_url", "https://osrm.invalid")
    monkeypatch.setattr(road_service.httpx, "get", boom)
    assert road_service.fetch_road(KIEL, HAMBURG_HUB) is None


def test_road_geometry_is_fetched_once_and_reused(monkeypatch):
    calls = []

    def fake_road(start, end):
        calls.append((start, end))
        mid = ((start[0] + end[0]) / 2 + 0.05, (start[1] + end[1]) / 2)  # a bend in the road
        return [start, mid, end]

    monkeypatch.setattr(road_service, "fetch_road", fake_road)
    with SessionLocal() as db:
        db.query(Package).delete()
        a = Package(tracking_number="ROAD-A", origin="Kiel", destination="München")
        b = Package(tracking_number="ROAD-B", origin="Kiel", destination="München")
        db.add_all([a, b])
        db.flush()
        legs_a = journey_service.plan_journey(db, a)
        assert len(calls) == 3 and {leg.source for leg in legs_a} == {"osrm"}
        legs_b = journey_service.plan_journey(db, b)
        assert len(calls) == 3  # same places: served from the stored legs
        assert [leg.length_km for leg in legs_b] == [leg.length_km for leg in legs_a]
        # The van follows the bend instead of cutting the corner
        assert len(journey_service.leg_path(legs_a[0])) == 3
        db.rollback()
