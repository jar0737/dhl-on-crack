"""Builds the public, customer-facing view of a package."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.location import Location
from app.models.package import Package
from app.models.route_leg import RouteLeg
from app.schemas.package import PackageRead
from app.schemas.tracking import PublicTracking, TrackingEvent
from app.services.journey_service import vehicle_label
from app.services.routing_service import CITIES, HUBS, haversine_km


def find_package(db: Session, tracking_number: str) -> Package | None:
    """Case-insensitive lookup, so 'demo-001' finds 'DEMO-001'."""
    return db.scalar(
        select(Package)
        .where(func.upper(Package.tracking_number) == tracking_number.strip().upper())
        .options(selectinload(Package.locations), selectinload(Package.legs))
        .order_by(Package.id)
        .limit(1)
    )


def place_name(name: str) -> str:
    """'Hub Frankfurt' -> 'sorting centre Frankfurt'; cities stay as they are."""
    return f"sorting centre {name.removeprefix('Hub ')}" if name in HUBS else name


def _nearest_city(lat: float, lng: float) -> str:
    return min(CITIES, key=lambda name: haversine_km((lat, lng), CITIES[name]))


def _message(package: Package, location: Location, legs: dict[int, RouteLeg], is_first: bool) -> str:
    kind, label = location.kind, location.label
    leg = legs.get(location.leg_seq)
    near = _nearest_city(location.latitude, location.longitude)
    match kind:
        case "PICKED_UP":
            return f"Picked up in {package.origin}"
        case "IN_TRANSIT":
            return f"In transit near {near}"
        case "OUT_FOR_DELIVERY":
            return f"Out for delivery near {near}"
        case "ARRIVED_FACILITY":
            return f"Arrived at {place_name(label)}"
        case "SORTED":
            return f"Sorted at {place_name(label)}"
        case "LOADED":
            target = f" to {place_name(leg.to_name)}" if leg else ""
            return f"Loaded onto {vehicle_label(leg) if leg else 'vehicle'}{target}"
        case "DEPARTED":
            return f"Departed {place_name(label)}"
        case "DELIVERED":
            return f"Delivered in {package.destination}"
    # GPS fixes recorded before handling events existed: infer from the label.
    if is_first and label == package.origin:
        return f"Picked up in {package.origin}"
    if label == package.destination:
        return f"Delivered in {package.destination}"
    if label in HUBS:
        return f"Arrived at {place_name(label)}"
    return f"In transit near {near}"


def _legacy_kind(package: Package, location: Location, is_first: bool) -> str:
    if is_first and location.label == package.origin:
        return "PICKED_UP"
    if location.label == package.destination:
        return "DELIVERED"
    return "ARRIVED_FACILITY" if location.label in HUBS else "IN_TRANSIT"


def to_event(
    package: Package, location: Location, legs: dict[int, RouteLeg], is_first: bool
) -> TrackingEvent:
    leg = legs.get(location.leg_seq)
    return TrackingEvent(
        kind=location.kind or _legacy_kind(package, location, is_first),
        message=_message(package, location, legs, is_first),
        vehicle=vehicle_label(leg) if leg else None,
        latitude=location.latitude,
        longitude=location.longitude,
        recorded_at=location.recorded_at,
    )


def _whereabouts(package: Package) -> tuple[str | None, str | None, float | None]:
    """(current vehicle, next stop, km to next stop) for the summary card."""
    legs = package.legs
    if not legs or package.stage == "DONE":
        return None, None, None
    leg = legs[package.current_leg]
    if package.stage in ("ARRIVED", "SORTED") and package.current_leg + 1 < len(legs):
        upcoming = legs[package.current_leg + 1]  # still at the hub, not on a vehicle
        return None, place_name(upcoming.to_name), round(upcoming.length_km, 1)
    vehicle = None if package.status == "CREATED" else vehicle_label(leg)
    return vehicle, place_name(leg.to_name), round(leg.length_km - package.leg_progress_km, 1)


def to_public(package: Package) -> PublicTracking:
    read = PackageRead.model_validate(package)
    legs = {leg.seq: leg for leg in package.legs}
    locations = sorted(package.locations, key=lambda loc: loc.recorded_at)
    vehicle, next_stop, km_to_next = _whereabouts(package)
    return PublicTracking(
        tracking_number=read.tracking_number,
        status=read.status,
        origin=read.origin,
        destination=read.destination,
        route_progress_km=read.route_progress_km,
        route_length_km=read.route_length_km,
        planned_route=read.planned_route,
        current_vehicle=vehicle,
        next_stop=next_stop,
        km_to_next_stop=km_to_next,
        events=[to_event(package, loc, legs, i == 0) for i, loc in enumerate(locations)],
    )
