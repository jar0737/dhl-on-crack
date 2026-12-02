from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.location import Location
from app.models.package import Package
from app.schemas.location import LocationRead
from app.schemas.package import PackageRead, SimulationResult
from app.services import routing_service

router = APIRouter()


@router.get("/{package_id}/locations", response_model=list[LocationRead])
def get_locations(package_id: int, db: Session = Depends(get_db)):
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    return db.scalars(
        select(Location).where(Location.package_id == package_id).order_by(Location.recorded_at.asc())
    ).all()


@router.post("/{package_id}/simulate", response_model=SimulationResult, status_code=201)
def simulate_location(package_id: int, db: Session = Depends(get_db)):
    """Record the package's next GPS fix: pickup at the origin, then ~50 km steps along its route."""
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    if package.status == "DELIVERED":
        raise HTTPException(status_code=409, detail="Package already delivered")

    route = routing_service.plan_route(package.origin, package.destination)
    if package.status == "CREATED":
        start = route[0]
        lat, lng, label, status = start.lat, start.lng, start.name, "PICKED_UP"
    else:
        pos = routing_service.advance(route, package.route_progress_km)
        package.route_progress_km = pos.progress_km
        label = pos.at_waypoint.name if pos.at_waypoint else None
        if pos.at_waypoint is route[-1]:
            lat, lng, status = pos.lat, pos.lng, "DELIVERED"
        elif pos.at_waypoint and pos.at_waypoint.is_hub:
            lat, lng, status = pos.lat, pos.lng, "AT_HUB"
        else:
            lat, lng = routing_service.with_gps_noise(pos.lat, pos.lng)
            status = "IN_TRANSIT"

    location = Location(
        package_id=package_id,
        latitude=lat,
        longitude=lng,
        label=label,
        point=f"SRID=4326;POINT({lng} {lat})",
        recorded_at=datetime.now(UTC),
    )
    db.add(location)
    package.status = status
    db.commit()
    db.refresh(location)
    db.refresh(package)
    return SimulationResult(
        package=PackageRead.model_validate(package), location=LocationRead.model_validate(location)
    )
