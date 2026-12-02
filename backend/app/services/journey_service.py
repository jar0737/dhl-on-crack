"""Splits a package's route into vehicle legs and stores each leg's road in PostGIS."""

import json
import random

from geoalchemy2.shape import from_shape, to_shape
from shapely.geometry import LineString
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.package import Package
from app.models.route_leg import RouteLeg
from app.schemas.package import LegGeometry, LegRead
from app.services import road_service, routing_service

VEHICLE_LABELS = {
    "PICKUP_VAN": "pickup van",
    "LINEHAUL_TRUCK": "linehaul truck",
    "DELIVERY_VAN": "delivery van",
}

# Registration prefixes for the (fictional) fleet: vehicles are based where their leg starts.
PLATE_CODES = {
    "Aachen": "AC", "Augsburg": "A", "Berlin": "B", "Bonn": "BN", "Bremen": "HB", "Dortmund": "DO",
    "Dresden": "DD", "Düsseldorf": "D", "Erfurt": "EF", "Frankfurt am Main": "F",
    "Freiburg im Breisgau": "FR", "Göttingen": "GÖ", "Hamburg": "HH", "Hannover": "H", "Karlsruhe": "KA",
    "Kiel": "KI", "Köln": "K", "Leipzig": "L", "Magdeburg": "MD", "Mainz": "MZ", "Mannheim": "MA",
    "München": "M", "Münster": "MS", "Nürnberg": "N", "Potsdam": "P", "Regensburg": "R",
    "Rostock": "HRO", "Saarbrücken": "SB", "Stuttgart": "S", "Würzburg": "WÜ",
    "Hub Hamburg": "HH", "Hub Berlin": "B", "Hub Hannover": "H", "Hub Leipzig/Halle": "L",
    "Hub Dortmund": "DO", "Hub Köln/Bonn": "K", "Hub Bad Hersfeld": "HEF", "Hub Frankfurt": "F",
    "Hub Nürnberg": "N", "Hub Stuttgart": "S", "Hub München": "M",
}  # fmt: skip


def _vehicle_type(seq: int, leg_count: int) -> str:
    if seq == 0:
        return "PICKUP_VAN"
    if seq == leg_count - 1:
        return "DELIVERY_VAN"
    return "LINEHAUL_TRUCK"


def _vehicle_id(base: str, vehicle_type: str) -> str:
    number = random.randint(1000, 9999) if vehicle_type == "LINEHAUL_TRUCK" else random.randint(100, 999)
    return f"{PLATE_CODES.get(base, 'PT')}-PT {number}"


def _road_between(db: Session, start: routing_service.Waypoint, end: routing_service.Waypoint):
    """Road geometry for a leg: reuse one already fetched for the same two places, else ask OSRM."""
    cached = db.scalar(
        select(RouteLeg)
        .where(RouteLeg.from_name == start.name, RouteLeg.to_name == end.name, RouteLeg.source == "osrm")
        .limit(1)
    )
    if cached is not None:
        return cached.geometry, cached.length_km, "osrm"
    path = road_service.fetch_road((start.lat, start.lng), (end.lat, end.lng))
    source = "osrm"
    if path is None:
        path, source = [(start.lat, start.lng), (end.lat, end.lng)], "straight"
    geometry = from_shape(LineString([(lng, lat) for lat, lng in path]), srid=4326)
    return geometry, road_service.path_length_km(path), source


def plan_journey(db: Session, package: Package) -> list[RouteLeg]:
    """Create the package's legs (once). The caller commits."""
    if package.legs:
        return package.legs
    stops = routing_service.plan_route(package.origin, package.destination)
    count = len(stops) - 1
    for seq, (start, end) in enumerate(zip(stops, stops[1:], strict=False)):
        geometry, length_km, source = _road_between(db, start, end)
        vehicle_type = _vehicle_type(seq, count)
        package.legs.append(
            RouteLeg(
                seq=seq,
                from_name=start.name,
                to_name=end.name,
                vehicle_type=vehicle_type,
                vehicle_id=_vehicle_id(start.name, vehicle_type),
                length_km=length_km,
                source=source,
                geometry=geometry,
            )
        )
    db.flush()
    return package.legs


_path_cache: dict[int, list[tuple[float, float]]] = {}


def leg_path(leg: RouteLeg) -> list[tuple[float, float]]:
    """The leg's road as (lat, lng) points. Cached per leg: a leg's geometry never changes."""
    if leg.id not in _path_cache:
        if len(_path_cache) > 2000:
            _path_cache.clear()
        _path_cache[leg.id] = [(lat, lng) for lng, lat in to_shape(leg.geometry).coords]
    return _path_cache[leg.id]


def vehicle_label(leg: RouteLeg) -> str:
    return f"{VEHICLE_LABELS[leg.vehicle_type]} {leg.vehicle_id}"


def legs_with_geometry(db: Session, package_id: int):
    """Each leg with its road as [lat, lng] points, lightly simplified by PostGIS for the browser."""
    # ~5 m tolerance: removes redundant points on straight stretches, keeps every bend visible.
    rows = db.execute(
        select(RouteLeg, func.ST_AsGeoJSON(func.ST_Simplify(RouteLeg.geometry, 0.00005)))
        .where(RouteLeg.package_id == package_id)
        .order_by(RouteLeg.seq)
    ).all()
    return [
        LegGeometry(
            **LegRead.model_validate(leg).model_dump(),
            coordinates=[(lat, lng) for lng, lat in json.loads(geojson)["coordinates"]],
        )
        for leg, geojson in rows
    ]
