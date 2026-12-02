"""Builds the public, customer-facing view of a package."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.location import Location
from app.models.package import Package
from app.schemas.package import PackageRead
from app.schemas.tracking import PublicTracking, TrackingEvent
from app.services.routing_service import CITIES, HUBS, haversine_km


def find_package(db: Session, tracking_number: str) -> Package | None:
    """Case-insensitive lookup, so 'demo-001' finds 'DEMO-001'."""
    return db.scalar(
        select(Package)
        .where(func.upper(Package.tracking_number) == tracking_number.strip().upper())
        .options(selectinload(Package.locations))
        .order_by(Package.id)
        .limit(1)
    )


def _nearest_city(lat: float, lng: float) -> str:
    return min(CITIES, key=lambda name: haversine_km((lat, lng), CITIES[name]))


def to_event(package: Package | PackageRead, location: Location, is_first: bool) -> TrackingEvent:
    lat, lng = location.latitude, location.longitude
    if is_first and location.label == package.origin:
        kind, message = "PICKED_UP", f"Picked up in {package.origin}"
    elif location.label == package.destination:
        kind, message = "DELIVERED", f"Delivered in {package.destination}"
    elif location.label in HUBS:
        kind, message = "AT_HUB", f"Arrived at sorting centre {location.label.removeprefix('Hub ')}"
    else:
        kind, message = "IN_TRANSIT", f"In transit near {_nearest_city(lat, lng)}"
    return TrackingEvent(
        kind=kind, message=message, latitude=lat, longitude=lng, recorded_at=location.recorded_at
    )


def to_public(package: Package) -> PublicTracking:
    read = PackageRead.model_validate(package)
    locations = sorted(package.locations, key=lambda loc: loc.recorded_at)
    return PublicTracking(
        tracking_number=read.tracking_number,
        status=read.status,
        origin=read.origin,
        destination=read.destination,
        route_progress_km=read.route_progress_km,
        route_length_km=read.route_length_km,
        planned_route=read.planned_route,
        events=[to_event(package, loc, i == 0) for i, loc in enumerate(locations)],
    )
