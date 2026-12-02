import pytest

from app.services.routing_service import CITIES, HUBS, advance, haversine_km, plan_route, route_length_km


def test_haversine_berlin_munich_is_about_500_km():
    assert 500 < haversine_km(CITIES["Berlin"], CITIES["München"]) < 510


def test_route_goes_city_hub_hub_city():
    route = plan_route("Kiel", "Freiburg im Breisgau")
    assert [w.name for w in route] == ["Kiel", "Hub Hamburg", "Hub Stuttgart", "Freiburg im Breisgau"]
    assert [w.is_hub for w in route] == [False, True, True, False]


def test_route_with_shared_hub_has_single_hub():
    assert [w.name for w in plan_route("Köln", "Bonn")] == ["Köln", "Hub Köln/Bonn", "Bonn"]


@pytest.mark.parametrize(("origin", "destination"), [("Berlin", "Berlin"), ("Berlin", "Paris")])
def test_invalid_routes_are_rejected(origin, destination):
    with pytest.raises(ValueError):
        plan_route(origin, destination)


def test_advance_stops_at_every_waypoint_and_reaches_destination():
    route = plan_route("Rostock", "München")
    progress, stops = 0.0, []
    for _ in range(100):
        pos = advance(route, progress)
        assert pos.progress_km > progress  # always moves forward
        assert pos.progress_km - progress <= 50.0 + 1e-6
        progress = pos.progress_km
        if pos.at_waypoint:
            stops.append(pos.at_waypoint.name)
        if pos.at_waypoint is route[-1]:
            break
    assert stops == [w.name for w in route[1:]]
    assert progress == pytest.approx(route_length_km(route))


def test_all_hubs_are_in_germany():
    for lat, lng in HUBS.values():
        assert 47 < lat < 55.1 and 5.8 < lng < 15.1
