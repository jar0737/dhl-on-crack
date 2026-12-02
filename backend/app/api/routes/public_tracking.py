import asyncio
from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.models.package import Package
from app.schemas.package import LegGeometry
from app.schemas.tracking import PublicTracking
from app.services import journey_service, tracking_service
from app.services.events import broker

router = APIRouter()


@router.get("/{tracking_number}", response_model=PublicTracking)
def track(tracking_number: str, db: Session = Depends(get_db)):
    """Public view of one package, looked up by tracking number (case-insensitive)."""
    package = tracking_service.find_package(db, tracking_number)
    if package is None:
        raise HTTPException(status_code=404, detail="No package with this tracking number")
    return tracking_service.to_public(package)


@router.get("/{tracking_number}/route", response_model=list[LegGeometry])
def track_route(tracking_number: str, db: Session = Depends(get_db)):
    """The roads the package drives (empty for packages created before road journeys)."""
    package = tracking_service.find_package(db, tracking_number)
    if package is None:
        raise HTTPException(status_code=404, detail="No package with this tracking number")
    return journey_service.legs_with_geometry(db, package.id)


def _package_id(tracking_number: str, db: Session = Depends(get_db)) -> int:
    # A dependency, so an unknown number gets a proper 404 before the event stream starts.
    package = tracking_service.find_package(db, tracking_number)
    if package is None:
        raise HTTPException(status_code=404, detail="No package with this tracking number")
    return package.id


def _load_public(package_id: int) -> PublicTracking | None:
    with SessionLocal() as db:
        package = db.get(Package, package_id)
        return tracking_service.to_public(package) if package else None


@router.get("/{tracking_number}/events", response_class=EventSourceResponse)
async def track_events(package_id: int = Depends(_package_id)) -> AsyncIterable[ServerSentEvent]:
    """Live updates for one package only, as fresh `tracking` snapshots.

    Unlike /api/events this never sends other packages' data.
    """
    queue = broker.subscribe()
    try:
        yield ServerSentEvent(comment="connected", retry=2000)
        while True:
            event = await queue.get()
            if event.type != "location" or event.data.package.id != package_id:
                continue
            public = await asyncio.to_thread(_load_public, package_id)
            if public is not None:
                yield ServerSentEvent(event="tracking", data=public)
    finally:
        broker.unsubscribe(queue)
