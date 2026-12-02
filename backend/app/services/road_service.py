"""Real road geometry from OSRM (https://project-osrm.org), with a straight-line fallback.

Coordinates in this module are (lat, lng) tuples, like the rest of the routing code.
"""

import logging

import httpx

from app.core.config import settings
from app.services.routing_service import haversine_km

logger = logging.getLogger(__name__)

LatLng = tuple[float, float]


def fetch_road(start: LatLng, end: LatLng) -> list[LatLng] | None:
    """Driving route between two points, or None if OSRM is disabled or unreachable."""
    if not settings.osrm_base_url:
        return None
    coords = f"{start[1]},{start[0]};{end[1]},{end[0]}"  # OSRM wants lng,lat
    url = f"{settings.osrm_base_url}/route/v1/driving/{coords}"
    try:
        response = httpx.get(
            url,
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": "package-tracker-learning-project"},
            timeout=15,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("code") != "Ok" or not body.get("routes"):
            raise ValueError(body.get("message") or body.get("code"))
        points = [(lat, lng) for lng, lat in body["routes"][0]["geometry"]["coordinates"]]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning("OSRM route %s failed (%s); using a straight line", coords, exc)
        return None
    # OSRM snaps to the nearest road; add the exact endpoints so consecutive legs join up.
    return [start, *points, end]


def path_length_km(path: list[LatLng]) -> float:
    return sum(haversine_km(a, b) for a, b in zip(path, path[1:], strict=False))


def point_along(path: list[LatLng], km: float) -> LatLng:
    """The point `km` kilometres along the path (clamped to its ends)."""
    if km <= 0:
        return path[0]
    walked = 0.0
    for a, b in zip(path, path[1:], strict=False):
        segment = haversine_km(a, b)
        if segment > 0 and walked + segment >= km:
            f = (km - walked) / segment
            return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        walked += segment
    return path[-1]
