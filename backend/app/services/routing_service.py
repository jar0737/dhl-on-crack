"""Route planning and movement simulation for parcels across Germany.

A parcel travels hub-and-spoke style:
    origin city -> nearest sorting hub -> hub nearest the destination -> destination city

Each simulation step moves the parcel up to STEP_KM along that path (straight lines
between waypoints) and always stops exactly at a waypoint, so a parcel visibly
"arrives" at each hub before moving on.
"""

import math
import random
from dataclasses import dataclass
from itertools import pairwise

STEP_KM = 50.0
# Reported GPS fixes wobble a little around the true position, like a real device.
GPS_JITTER_KM = 0.8
EARTH_RADIUS_KM = 6371.0

# (latitude, longitude)
CITIES: dict[str, tuple[float, float]] = {
    "Aachen": (50.7753, 6.0839),
    "Augsburg": (48.3705, 10.8978),
    "Berlin": (52.5200, 13.4050),
    "Bonn": (50.7374, 7.0982),
    "Bremen": (53.0793, 8.8017),
    "Dortmund": (51.5136, 7.4653),
    "Dresden": (51.0504, 13.7373),
    "Düsseldorf": (51.2277, 6.7735),
    "Erfurt": (50.9848, 11.0299),
    "Frankfurt am Main": (50.1109, 8.6821),
    "Freiburg im Breisgau": (47.9990, 7.8421),
    "Göttingen": (51.5413, 9.9158),
    "Hamburg": (53.5511, 9.9937),
    "Hannover": (52.3759, 9.7320),
    "Karlsruhe": (49.0069, 8.4037),
    "Kiel": (54.3233, 10.1228),
    "Köln": (50.9375, 6.9603),
    "Leipzig": (51.3397, 12.3731),
    "Magdeburg": (52.1205, 11.6276),
    "Mainz": (49.9929, 8.2473),
    "Mannheim": (49.4875, 8.4660),
    "München": (48.1351, 11.5820),
    "Münster": (51.9607, 7.6261),
    "Nürnberg": (49.4521, 11.0767),
    "Potsdam": (52.3906, 13.0645),
    "Regensburg": (49.0134, 12.1016),
    "Rostock": (54.0924, 12.0991),
    "Saarbrücken": (49.2402, 6.9969),
    "Stuttgart": (48.7758, 9.1829),
    "Würzburg": (49.7913, 9.9534),
}

# Sorting hubs sit on the outskirts (airports, motorway junctions), not in city centres.
HUBS: dict[str, tuple[float, float]] = {
    "Hub Hamburg": (53.6304, 10.0060),
    "Hub Berlin": (52.3667, 13.5033),
    "Hub Hannover": (52.4611, 9.6850),
    "Hub Leipzig/Halle": (51.4239, 12.2364),
    "Hub Dortmund": (51.5183, 7.6122),
    "Hub Köln/Bonn": (50.8659, 7.1427),
    "Hub Bad Hersfeld": (50.8686, 9.7069),
    "Hub Frankfurt": (50.0379, 8.5622),
    "Hub Nürnberg": (49.4987, 11.0780),
    "Hub Stuttgart": (48.6899, 9.2220),
    "Hub München": (48.3538, 11.7861),
}


@dataclass(frozen=True)
class Waypoint:
    name: str
    lat: float
    lng: float
    is_hub: bool = False


@dataclass(frozen=True)
class Position:
    lat: float
    lng: float
    progress_km: float
    at_waypoint: Waypoint | None  # set when the step ended exactly on a waypoint


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _nearest_hub(point: tuple[float, float]) -> str:
    return min(HUBS, key=lambda name: haversine_km(point, HUBS[name]))


def plan_route(origin: str, destination: str) -> list[Waypoint]:
    if origin not in CITIES or destination not in CITIES:
        raise ValueError("Unknown city")
    if origin == destination:
        raise ValueError("Origin and destination must differ")
    names = [origin, _nearest_hub(CITIES[origin]), _nearest_hub(CITIES[destination]), destination]
    route: list[Waypoint] = []
    for name in names:
        if route and route[-1].name == name:
            continue  # both cities share one hub
        is_hub = name in HUBS
        lat, lng = HUBS[name] if is_hub else CITIES[name]
        route.append(Waypoint(name, lat, lng, is_hub))
    return route


def route_length_km(route: list[Waypoint]) -> float:
    return sum(haversine_km((a.lat, a.lng), (b.lat, b.lng)) for a, b in pairwise(route))


def advance(route: list[Waypoint], progress_km: float, step_km: float = STEP_KM) -> Position:
    """Move from progress_km along the route by up to step_km, stopping at the next waypoint."""
    travelled = 0.0
    for start, end in pairwise(route):
        leg = haversine_km((start.lat, start.lng), (end.lat, end.lng))
        if progress_km < travelled + leg - 1e-6:
            into_leg = progress_km - travelled
            if into_leg + step_km >= leg:
                return Position(end.lat, end.lng, travelled + leg, end)
            f = (into_leg + step_km) / leg
            return Position(
                start.lat + (end.lat - start.lat) * f,
                start.lng + (end.lng - start.lng) * f,
                progress_km + step_km,
                None,
            )
        travelled += leg
    last = route[-1]
    return Position(last.lat, last.lng, travelled, last)


def with_gps_noise(lat: float, lng: float) -> tuple[float, float]:
    d_lat = random.uniform(-GPS_JITTER_KM, GPS_JITTER_KM) / 111.0
    d_lng = random.uniform(-GPS_JITTER_KM, GPS_JITTER_KM) / (111.0 * math.cos(math.radians(lat)))
    return lat + d_lat, lng + d_lng
