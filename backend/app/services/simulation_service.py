"""Moving packages along their routes, by hand (one package) or automatically (all packages)."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.location import Location
from app.models.package import Package
from app.schemas.location import LocationRead
from app.schemas.package import PackageRead, SimulationResult
from app.services import routing_service
from app.services.events import Event, broker

logger = logging.getLogger(__name__)


def advance_package(db: Session, package: Package) -> Location:
    """Record the package's next GPS fix: pickup at the origin, then ~50 km steps along its route.

    The caller commits. Raises ValueError if the package is already delivered.
    """
    if package.status == "DELIVERED":
        raise ValueError("Package already delivered")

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
        package_id=package.id,
        latitude=lat,
        longitude=lng,
        label=label,
        point=f"SRID=4326;POINT({lng} {lat})",
        recorded_at=datetime.now(UTC),
    )
    db.add(location)
    package.status = status
    return location


def to_result(db: Session, package: Package, location: Location) -> SimulationResult:
    db.refresh(location)
    db.refresh(package)
    return SimulationResult(
        package=PackageRead.model_validate(package), location=LocationRead.model_validate(location)
    )


def publish_result(result: SimulationResult) -> None:
    broker.publish(Event("location", result))


def run_tick() -> list[SimulationResult]:
    """Advance every undelivered package by one step, in one transaction."""
    with SessionLocal() as db:
        # Row locks keep a simultaneous manual "Simulate GPS" click from double-moving a package.
        packages = db.scalars(
            select(Package)
            .where(Package.status != "DELIVERED")
            .order_by(Package.id)
            .with_for_update(skip_locked=True)
        ).all()
        moved = [(package, advance_package(db, package)) for package in packages]
        db.commit()
        return [to_result(db, package, location) for package, location in moved]


@dataclass
class SimulationState:
    running: bool
    interval_seconds: float

    def snapshot(self) -> dict:
        return {"running": self.running, "interval_seconds": self.interval_seconds}


state = SimulationState(
    running=settings.simulation_autostart, interval_seconds=settings.simulation_interval_seconds
)


def set_running(running: bool) -> dict:
    state.running = running
    broker.publish(Event("simulation", state.snapshot()))
    return state.snapshot()


async def simulation_loop() -> None:
    """Background task started with the app; does work only while state.running is true."""
    while True:
        await asyncio.sleep(state.interval_seconds)
        if not state.running:
            continue
        try:
            # SQLAlchemy here is synchronous, so run it off the event loop.
            for result in await asyncio.to_thread(run_tick):
                publish_result(result)
        except Exception:
            logger.exception("Auto-simulation step failed; retrying next tick")
