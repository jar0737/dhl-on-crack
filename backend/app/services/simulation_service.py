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
from app.models.route_leg import RouteLeg
from app.schemas.location import LocationRead
from app.schemas.package import PackageRead, SimulationResult
from app.services import journey_service, road_service
from app.services.events import Event, broker

logger = logging.getLogger(__name__)


# Distance a vehicle covers per simulation step. Small steps = precise positions on the road.
STEP_KM = {"PICKUP_VAN": 8.0, "LINEHAUL_TRUCK": 25.0, "DELIVERY_VAN": 8.0}


def _driving_status(leg: RouteLeg) -> str:
    return "OUT_FOR_DELIVERY" if leg.vehicle_type == "DELIVERY_VAN" else "IN_TRANSIT"


def advance_package(db: Session, package: Package) -> Location:
    """Move the package one step through its journey and record a GPS fix. The caller commits.

    Pickup -> drive the leg's road in small steps -> at a sorting centre: arrived, sorted,
    loaded onto the next vehicle, departed -> drive ... -> delivered.
    Raises ValueError if the package is already delivered.
    """
    if package.status == "DELIVERED":
        raise ValueError("Package already delivered")

    legs = journey_service.plan_journey(db, package)
    leg = legs[package.current_leg]
    path = journey_service.leg_path(leg)
    hub = path[-1]  # where the current leg ends
    label = None

    if package.status == "CREATED":
        (lat, lng), kind, label = path[0], "PICKED_UP", package.origin
        package.status, package.stage = "PICKED_UP", "DRIVING"
    elif package.stage == "DRIVING":
        package.leg_progress_km = min(package.leg_progress_km + STEP_KM[leg.vehicle_type], leg.length_km)
        if package.leg_progress_km >= leg.length_km - 1e-6:
            (lat, lng), label = hub, leg.to_name
            if leg.seq == len(legs) - 1:
                kind, package.status, package.stage = "DELIVERED", "DELIVERED", "DONE"
            else:
                kind, package.status, package.stage = "ARRIVED_FACILITY", "AT_HUB", "ARRIVED"
        else:
            lat, lng = road_service.point_along(path, package.leg_progress_km)
            kind = package.status = _driving_status(leg)
    elif package.stage == "ARRIVED":
        (lat, lng), label, kind = hub, leg.to_name, "SORTED"
        package.stage = "SORTED"
    elif package.stage == "SORTED":
        (lat, lng), label, kind = hub, leg.to_name, "LOADED"
        package.current_leg += 1
        package.leg_progress_km = 0.0
        leg = legs[package.current_leg]  # the vehicle it was just loaded onto
        package.stage = "LOADED"
    else:  # LOADED
        (lat, lng), label, kind = path[0], leg.from_name, "DEPARTED"
        package.stage = "DRIVING"
        package.status = _driving_status(leg)

    package.route_progress_km = (
        sum(done.length_km for done in legs[: package.current_leg]) + package.leg_progress_km
    )
    location = Location(
        package_id=package.id,
        latitude=lat,
        longitude=lng,
        label=label,
        kind=kind,
        leg_seq=leg.seq,
        vehicle_id=leg.vehicle_id,
        point=f"SRID=4326;POINT({lng} {lat})",
        recorded_at=datetime.now(UTC),
    )
    db.add(location)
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
